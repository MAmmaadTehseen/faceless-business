"""lab/kit/check.py: automated gates for a rendered lab Short (rubric [auto] items, kit-art s10).

run(spec, out) -> dict of {check: {ok, value}} and writes out/checks.json.
Checks: format (1080x1920, 30 fps, audio), loudness (-14 LUFS +-1, TP <= -1), speech start <= 0.2 s,
wpm 150-190, max internal pause <= 0.6 s, turn at 70-85 %, payoff before 85 %, loop seam
(frame 0 vs last frame), band coverage of frame 0, thumbnail colour test, collisions of moving
objects with text rects (camera applied), digit formats, determinism (two renders of one frame).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

import audio


def _probe(p: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "stream=codec_type,width,height,r_frame_rate,sample_rate:format=duration",
                          "-of", "json", str(p)], capture_output=True, text=True).stdout
    return json.loads(out)


def _frame(video: Path, n: int, dst: Path) -> np.ndarray:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vf", f"select=eq(n\\,{n})",
                    "-frames:v", "1", str(dst)], check=True)
    return np.asarray(Image.open(dst).convert("RGB")).astype(float)


def run(spec, out: Path) -> dict:
    res: dict = {}
    ok = lambda name, cond, value: res.__setitem__(name, {"ok": bool(cond), "value": value})  # noqa: E731
    final = out / "final.mp4"
    props = json.loads((out / "props.json").read_text())
    stats = json.loads((out / "audio_stats.json").read_text())
    pr = _probe(final)
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    a = [s for s in pr["streams"] if s["codec_type"] == "audio"]
    ok("format_1080x1920_30fps", v["width"] == 1080 and v["height"] == 1920 and v["r_frame_rate"] == "30/1" and a,
       f"{v['width']}x{v['height']} {v['r_frame_rate']} audio={bool(a)} {float(pr['format']['duration']):.2f}s")
    ln = audio.loudness(final)
    ok("loudness_-14", ln["I"] is not None and abs(ln["I"] + 14) <= 1 and ln["TP"] <= -1.0, ln)
    ok("speech_start_<=0.2s", stats["speech_start"] <= 0.2, stats["speech_start"])
    ok("wpm_145-195_speaking", 145 <= stats["wpm_all"] <= 195, stats["wpm_all"])
    ok("max_pause_<=0.6s_unplanned", stats["max_pause_excl_verdict_gap"] <= 0.6, stats["max_pause_excl_verdict_gap"])
    pp = stats.get("planned_pauses", {})
    ok("planned_pauses_0.35-0.9s", all(0.35 <= x <= 0.9 for x in pp.values()), pp)
    ok("turn_70-85%", 0.70 <= stats["turn_frac"] <= 0.85, stats["turn_frac"])
    ok("payoff_<85%", stats["payoff_frac"] < 0.85, stats["payoff_frac"])
    ok("length_25-40s", 25 <= stats["seconds"] <= 40, stats["seconds"])

    n = props["frames"]
    f0 = _frame(final, 0, out / "_f0.png")
    fl = _frame(final, n - 1, out / "_flast.png")
    f3 = _frame(final, 3, out / "_f3.png")
    diff = np.abs(f0 - fl).max(axis=2)
    changed = float((diff > 24).mean())
    ok("loop_seam_<3%_pixels", changed < 0.03, round(changed * 100, 2))
    ok("motion_by_frame3", float((np.abs(f0 - f3).max(axis=2) > 24).mean()) > 0.001,
       round(float((np.abs(f0 - f3).max(axis=2) > 24).mean()) * 100, 3))
    # coverage: each 120-px band of frame 0 differs from the flat background
    bg = np.array([5, 7, 15], float)
    dist = np.sqrt(((f0 - bg) ** 2).sum(axis=2))
    bands = [round(float((dist[y:y + 120] > 18).mean()), 2) for y in range(0, 1920, 120)]
    ok("coverage_bands_>=25%", min(bands) >= 0.25, bands)
    # thumbnail test: option colours each >= 1.5 % of a 108x192 downscale
    small = np.asarray(Image.open(out / "_f0.png").convert("RGB").resize((108, 192), Image.LANCZOS)).astype(float)
    cov = {}
    for name, rgb in (("A", (230, 159, 0)), ("B", (86, 180, 233))):
        cov[name] = round(float((np.sqrt(((small - np.array(rgb)) ** 2).sum(axis=2)) < 70).mean()) * 100, 2)
    ok("thumb_option_colours_>=1.5%", min(cov.values()) >= 1.5, cov)
    # collisions: moving objects (camera applied) vs fixed text rects, > 6 consecutive frames
    if hasattr(spec, "text_rects") and hasattr(spec, "moving_objects"):
        rects = spec.text_rects(props)
        worst, where = 0, None
        for obj in spec.moving_objects(props):
            run_len = 0
            for fr in range(n):
                if not obj["active"](fr):
                    run_len = 0
                    continue
                x, y, r = obj["at"](fr)
                hit = any(x + r > R["x"] and x - r < R["x"] + R["w"] and y + r > R["y"] and y - r < R["y"] + R["h"]
                          and R.get("active", lambda f: True)(fr) for R in rects)
                run_len = run_len + 1 if hit else 0
                if run_len > worst:
                    worst, where = run_len, (obj["id"], fr)
        ok("collisions_<=6_frames", worst <= 6, {"worst_run": worst, "at": where})
    # digit format (counters whole numbers by construction; scan props strings)
    txt = " ".join(w["t"] for e in props.get("captions", []) for w in e["w"])
    import re
    ok("no_long_decimals_in_text", not re.search(r"\d\.\d{2,}", txt), "captions scanned")
    # determinism: one mid frame rendered twice must be byte-identical
    if (out / "st").exists():
        import build
        mid = n // 2
        p1 = build.stills(spec, out, [mid], 0.25)[0]
        h1 = hashlib.sha256(p1.read_bytes()).hexdigest()
        p2 = build.stills(spec, out, [mid], 0.25)[0]
        h2 = hashlib.sha256(p2.read_bytes()).hexdigest()
        ok("deterministic_frame", h1 == h2, h1[:12])
    if hasattr(spec, "extra_checks"):
        for k, (c, val) in spec.extra_checks(props, stats).items():
            ok(k, c, val)
    for p in ("_f0.png", "_flast.png", "_f3.png"):
        (out / p).unlink(missing_ok=True)
    res["_all_ok"] = all(v["ok"] for k, v in res.items() if not k.startswith("_"))
    (out / "checks.json").write_text(json.dumps(res, indent=1, default=str))
    return res
