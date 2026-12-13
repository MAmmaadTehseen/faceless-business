"""Generic automatic gates for styles that do not use the Explain composition (pictures, 3d).

The classic/cartoon gates (lab/explain/check_explain.py) measure Explain's own layout boxes; a style with its own
pictures cannot be measured that way, so these are the subset that applies to ANY vertical explain Short, with the
same thresholds: 1080x1920 30 fps + audio; -14 LUFS +-1 and TP <= -1; speech starts <= 0.25 s; 150-200 wpm; no
unplanned pause > 0.6 s; length 18-30 s; hook said <= 4 s (the voice gates come from the shared narration in
audio_stats.json); motion by frame 3; no blank/black frame (2 frames a second); frame 0 not empty.
Also writes sheet.jpg (1 frame/s, 6 per row, timestamps), frame0.png and the judge's smaller copies.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

EXPLAIN = Path(__file__).resolve().parents[1]
LAB = EXPLAIN.parent
REPO = LAB.parent
sys.path[:0] = [str(LAB / "kit")]
FONT = REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf"


def _probe(p: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "stream=codec_type,width,height,r_frame_rate:format=duration", "-of", "json", str(p)],
                         capture_output=True, text=True).stdout
    return json.loads(out)


def _sh(cmd) -> None:
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(f"failed: {' '.join(map(str, cmd))}\n{(p.stderr or p.stdout)[-1500:]}")


def side_files(final: Path, out: Path) -> float:
    """sheet.jpg + frame0.png + sheet_judge.jpg + frame0_judge.jpg, like lab/explain/build.py video()."""
    secs = float(_probe(final)["format"]["duration"])
    cols, rows = 6, max(1, int(np.ceil(int(secs) / 6)))
    _sh(["ffmpeg", "-y", "-v", "error", "-i", final, "-vf",
         f"fps=1,scale=270:-1,drawtext=fontfile={FONT}:text='%{{pts\\:hms}}':x=8:y=8:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6,"
         f"tile={cols}x{rows}", "-frames:v", "1", "-q:v", "3", out / "sheet.jpg"])
    _sh(["ffmpeg", "-y", "-v", "error", "-i", final, "-vf", "select=eq(n\\,0)", "-frames:v", "1", out / "frame0.png"])
    sh = Image.open(out / "sheet.jpg").convert("RGB")
    k = 1400 / max(sh.size)
    if k < 1:
        sh = sh.resize((round(sh.width * k), round(sh.height * k)), Image.LANCZOS)
    sh.save(out / "sheet_judge.jpg", quality=85)
    Image.open(out / "frame0.png").convert("RGB").resize((540, 960), Image.LANCZOS).save(out / "frame0_judge.jpg", quality=88)
    return secs


def run(job, final: Path) -> dict:
    import audio   # lab/kit/audio.py
    out = job.out
    res: dict = {}
    ok = lambda name, cond, value: res.__setitem__(name, {"ok": bool(cond), "value": value})  # noqa: E731
    secs = side_files(final, out)
    pr = _probe(final)
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    a = [s for s in pr["streams"] if s["codec_type"] == "audio"]
    ok("format_1080x1920_30fps_audio", v["width"] == 1080 and v["height"] == 1920 and v["r_frame_rate"] == "30/1" and a,
       f"{v['width']}x{v['height']} {v['r_frame_rate']} audio={bool(a)}")
    ln = audio.loudness(final)
    ok("loudness_-14", ln["I"] is not None and abs(ln["I"] + 14) <= 1 and ln["TP"] <= -1.0, ln)
    st_p = out / "audio_stats.json"
    if st_p.exists():   # the shared narration (styles.Job.voice); a style with its own voice skips these
        st = json.loads(st_p.read_text())
        ok("speech_start_<=0.25s", st["speech_start"] <= 0.25, st["speech_start"])
        ok("wpm_150-200", 150 <= st["wpm_all"] <= 200, st["wpm_all"])
        ok("max_pause_<=0.6s", st["max_pause_excl_verdict_gap"] <= 0.6, st["max_pause_excl_verdict_gap"])
        ok("hook_said_<=4s", st["hook_end_s"] <= 4.0, st["hook_end_s"])
    ok("length_18-30s", 18 <= secs <= 30.5, round(secs, 2))   # the video adds a short tail after the last word
    w, h = 135, 240
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(final), "-vf", f"fps=2,scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)
    std = fr.reshape(len(fr), -1).std(axis=1)
    mean = fr.reshape(len(fr), -1).mean(axis=1)
    blank = [round(i / 2, 1) for i, (s, m) in enumerate(zip(std, mean)) if s < 6 or m < 8]
    ok("no_blank_frames", not blank, blank[:6] or "every half second has a picture")
    f0 = np.asarray(Image.open(out / "frame0.png").convert("RGB")).astype(float)
    _sh(["ffmpeg", "-y", "-v", "error", "-i", final, "-vf", "select=eq(n\\,3)", "-frames:v", "1", out / "_f3.png"])
    f3 = np.asarray(Image.open(out / "_f3.png").convert("RGB")).astype(float)
    (out / "_f3.png").unlink(missing_ok=True)
    mv = float((np.abs(f0 - f3).max(axis=2) > 18).mean())
    ok("motion_by_frame3", mv > 0.001, round(mv * 100, 3))
    ok("frame0_not_empty", float(f0.std()) > 12, round(float(f0.std()), 1))
    res["_all_ok"] = all(x["ok"] for k, x in res.items() if not k.startswith("_"))
    res["_generic"] = True
    (out / "checks.json").write_text(json.dumps(res, indent=1, default=str))
    return res
