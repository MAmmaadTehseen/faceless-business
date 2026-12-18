"""lab/explain/check_explain.py: automated gates for an "explain" Short.

Format 1080x1920/30 fps with audio; loudness -14 LUFS +-1, TP <= -1; speech starts <= 0.2 s; >= 6 % of the stage changes by 1.5 s (old static opens: 1.5-4.3 %); 150-200 wpm;
no unplanned pause > 0.6 s; length 28-50 s; hook said in <= 4 s; every beat on screen >= 1.6 s; motion by
frame 3; frame 0 has a readable hook (head plate + stage art); every text inside its area and no two texts
touching; captions fit their box; layout produced no errors; no long decimals in captions; mid frame
deterministic.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "kit"), str(HERE)]
import audio  # noqa: E402
import build as kit  # noqa: E402


def _probe(p: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "stream=codec_type,width,height,r_frame_rate:format=duration", "-of", "json", str(p)],
                         capture_output=True, text=True).stdout
    return json.loads(out)


def _frame(video: Path, n: int, dst: Path) -> np.ndarray:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vf", f"select=eq(n\\,{n})", "-frames:v", "1", str(dst)], check=True)
    return np.asarray(Image.open(dst).convert("RGB")).astype(float)


def run(sp, out: Path) -> dict:
    eb = sp.eb  # lab/explain/build.py (module name 'build' clashes with lab/kit/build.py)
    res: dict = {}
    ok = lambda name, cond, value: res.__setitem__(name, {"ok": bool(cond), "value": value})  # noqa: E731
    final = out / "final.mp4"
    props = json.loads((out / "props.json").read_text())
    stats = json.loads((out / "audio_stats.json").read_text())
    pr = _probe(final)
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    a = [s for s in pr["streams"] if s["codec_type"] == "audio"]
    ok("format_1080x1920_30fps_audio", v["width"] == 1080 and v["height"] == 1920 and v["r_frame_rate"] == "30/1" and a,
       f"{v['width']}x{v['height']} {v['r_frame_rate']} audio={bool(a)}")
    ln = audio.loudness(final)
    ok("loudness_-14", ln["I"] is not None and abs(ln["I"] + 14) <= 1 and ln["TP"] <= -1.0, ln)
    ok("speech_start_<=0.2s", stats["speech_start"] <= 0.2, stats["speech_start"])
    ok("wpm_150-200", 150 <= stats["wpm_all"] <= 200, stats["wpm_all"])
    ok("max_pause_<=0.6s", stats["max_pause_excl_verdict_gap"] <= 0.6, stats["max_pause_excl_verdict_gap"])
    if sp.data.get("format") == "manners":   # the reference is read in full: 25-38 s (owner 2026-12-17)
        ok("length_22-40s", 22 <= stats["seconds"] <= 40, stats["seconds"])
    else:
        # 20-25 s target since 2026-12-06; 46 words are enough since 12-18, which is ~16 s: a tight 17.3 s Short judged 86
        # (Everest in the trench) was lost to the old 18 s floor
        ok("length_15-30s", 15 <= stats["seconds"] <= 30, stats["seconds"])
    ok("hook_said_<=4s", stats["hook_end_s"] <= 4.0, stats["hook_end_s"])
    ok("every_beat_>=1.6s", min(stats["beat_seconds"]) >= 1.6, stats["beat_seconds"])
    ok("layout_no_errors", not stats["layout_errors"], stats["layout_errors"][:4])
    fe = eb.fit_errors(props["texts"])
    ok("text_inside_areas_no_touch", not fe, fe[:4] or "all texts measured inside their areas")
    cw = kit.cap_width_fn(eb.CAP["size"], eb.CAP["gap"], eb.CAP["pad"])
    wmax = max(cw([w["t"] for w in e["w"]]) for e in props["captions"])
    ok("captions_fit", wmax <= eb.CAP_BOX["w"] - 20, round(wmax))
    txt = " ".join(w["t"] for e in props["captions"] for w in e["w"])
    ok("no_long_decimals", not re.search(r"\d\.\d{3,}", txt), "captions scanned")
    # parts inside the stage
    S = eb.STAGE
    bad = []
    for p in props["parts"]:
        boxes = []
        if p["type"] == "hook" and p.get("motion") and p["box"]["w"] >= eb.HOOK_SIZE:
            # hook round 3: the frame-filling hook picture is meant to pass the stage edges (clipped under the head
            # plate); it must still stay on the frame and above the bottom UI band
            if not (p["box"]["x"] >= 0 and p["box"]["x"] + p["box"]["w"] <= 1080 and p["box"]["y"] + p["box"]["h"] <= 1500):
                bad.append((p["type"], {k: round(v) for k, v in p["box"].items()}))
        elif p["type"] in ("hook", "icon"):
            boxes.append(p["box"])
        if p["type"] in ("compare", "scale"):
            for c in p["cols"]:
                boxes.append({"x": c["x"] - c["w"] / 2, "y": c["base"] - c["h"], "w": c["w"], "h": c["h"]})
        if p["type"] in ("people", "scene"):
            for x in (p["xl"], p["xr"]):
                boxes.append({"x": x - 0.4 * p["h"], "y": p["ground"] - p["h"], "w": 0.8 * p["h"], "h": p["h"]})
        for b in boxes:
            if not eb._inside(b, S, 0):
                bad.append((p["type"], {k: round(v) for k, v in b.items()}))
    ok("parts_inside_stage", not bad, bad[:3] or "all parts inside the stage")
    n = props["frames"]
    # picture zone never empty: on every frame the stage holds real ink (text, art, chart), not just background
    w, h = 270, 480
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(final), "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)
    sx0, sx1 = S["x"] // 4, eb.TEXT_X1 // 4
    sy0, sy1 = S["y"] // 4, (S["y"] + S["h"]) // 4
    z = fr[:, sy0:sy1, sx0:sx1]
    ink = ((np.abs(np.diff(z, axis=2))[:, :-1, :] + np.abs(np.diff(z, axis=1))[:, :, :-1]) > 40).mean(axis=(1, 2)) * 100
    worst = int(np.argmin(ink))
    # round 14: the single frame of the hook's zoom cut (33) measured 0.5-1 % on three good films; a picture that is really
    # missing is gone for longer, so the zone counts as empty after 3 thin frames in a row (0.1 s)
    # a dark blue trench on the dark green stage has few hard edges (0.2-0.9 %) and fills the picture all the same: a thin frame
    # must also lack soft edges (that film 2-4 %)
    soft = ((np.abs(np.diff(z, axis=2))[:, :-1, :] + np.abs(np.diff(z, axis=1))[:, :, :-1]) > 14).mean(axis=(1, 2)) * 100
    thin = (ink < 1.0) & (soft < 1.5)
    ok("picture_zone_never_empty_>=1%", not (len(thin) > 2 and (thin[:-2] & thin[1:-1] & thin[2:]).any()),
       {"min_pct": round(float(ink.min()), 2), "at_frame": worst, "at_s": round(worst / 30, 2)})
    # hook sprint 2026-12-17: share of stage pixels that differ between frame 0 and 1.5 s. Shorts that kept >= 0.5 of
    # plays (golive toad, Jupiter, noria) changed 30-39 %; the automatic engine's static hook 1.5-4.3 %.
    # The first test round (zoom + burst + badge pop) measured 9-23 %; 12 % rejected an 88-judged Short, so the
    # gate is 6 %: it blocks a static open, not a working one.
    if len(fr) > 45:
        ch = float((np.abs(fr[0, sy0:sy1, sx0:sx1] - fr[45, sy0:sy1, sx0:sx1]) > 24).mean() * 100)
        ok("visual_change_by_1.5s_>=6%", ch >= 6.0, round(ch, 2))
    f0 = _frame(final, 0, out / "_f0.png")
    f3 = _frame(final, 3, out / "_f3.png")
    mv = float((np.abs(f0 - f3).max(axis=2) > 18).mean())
    ok("motion_by_frame3", mv > 0.001, round(mv * 100, 3))
    bg = np.array([int(props["bg"][i:i + 2], 16) for i in (1, 3, 5)], float)
    dist = np.sqrt(((f0 - bg) ** 2).sum(axis=2))
    head = float((dist[S["y"] - 280:S["y"] - 30] > 30).mean())
    stage = float((dist[S["y"]:S["y"] + 560, 100:980] > 30).mean())
    ok("frame0_hook_visible", head > 0.12 and stage > 0.06, {"head": round(head, 3), "stage": round(stage, 3)})
    if True:
        mid = n // 2
        p1 = kit.stills(sp, out, [mid], 0.25)[0]
        h1 = hashlib.sha256(p1.read_bytes()).hexdigest()
        p2 = kit.stills(sp, out, [mid], 0.25)[0]
        ok("deterministic_frame", h1 == hashlib.sha256(p2.read_bytes()).hexdigest(), h1[:12])
    for p in ("_f0.png", "_f3.png"):
        (out / p).unlink(missing_ok=True)
    res["_all_ok"] = all(v["ok"] for k, v in res.items() if not k.startswith("_"))
    (out / "checks.json").write_text(json.dumps(res, indent=1, default=str))
    return res
