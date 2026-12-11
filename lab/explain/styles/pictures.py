"""pictures: AI pictures with depth-parallax camera moves (branch claude/ev-sprint, lab/broll/make_anim.py).

Per sentence 1-3 stills drawn by LunaRoute's free image model (qwen-image-2512), each checked by the vision model
against the checked facts (step anim_check; up to two redraws; no faces of real people), turned into 2.5D camera
moves (Depth Anything V2 Small on CPU) and cut in the Broll composition with callouts, captions and the end card.
This adapter feeds it the SHARED narration (channel Kokoro voice + timings from styles.Job.voice) instead of its own
LuxTTS narrator, so every style of a channel sounds the same and no LuxTTS/faster-whisper install is needed.
Runtime (ev-sprint anim runs): ~15-35 min, dominated by image generation (LunaRoute 504 back-off) and the CPU
parallax pass; needs torch (CPU) + transformers + opencv-python-headless + scipy (workflow step "Style extras").
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

from styles import LAB, Job, Result, StyleFailed, StyleUnavailable, finish_from_video

NAME = "pictures"
MAKE = LAB / "broll" / "make_anim.py"


def _deps_ok() -> str:
    missing = []
    for m in ("cv2", "transformers", "scipy", "torch"):
        try:
            __import__(m)
        except Exception:   # noqa: BLE001
            missing.append(m)
    return ", ".join(missing)


def render(job: Job) -> Result:
    if not MAKE.exists():
        raise StyleUnavailable("lab/broll/make_anim.py is not on this branch (merge claude/ev-sprint)")
    miss = _deps_ok()
    if miss:
        raise StyleUnavailable(f"python packages missing: {miss} (workflow step 'Style extras' installs them)")
    if not os.environ.get("LUNAROUTE_API_KEY"):
        raise StyleUnavailable("LUNAROUTE_API_KEY missing (pictures are drawn by LunaRoute)")
    t0 = time.time()
    v = job.voice()
    work = job.work(NAME)
    d = job.data
    inp = {"id": d["id"], "title": d["title"], "topic": d.get("topic", ""), "channel": job.channel,
           "narration": [t["text"] for t in v["timings"]],
           "facts": [{"claim": f["claim"]} for f in d.get("facts") or []],
           "screen_question": d.get("hook_title") or "",
           # Islam Heritage never reaches this style (no_people); the rest still never show a real person's face
           "do_not_show": ["a clearly visible human face", "text, letters or logos"]}
    (work / "input.json").write_text(json.dumps(inp, indent=1, ensure_ascii=False))
    (work / "timings_in.json").write_text(json.dumps(v["timings"]))
    cmd = [sys.executable, str(MAKE), "--input", str(work / "input.json"), "--out", str(work), "--channel", job.channel,
           "--voice-wav", str(v["wav"]), "--timings", str(work / "timings_in.json"), "--endcard"]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=job.timeout_s)
    (work / "make_anim.log").write_text((p.stdout or "")[-20000:] + "\n--- stderr ---\n" + (p.stderr or "")[-20000:])
    if p.returncode or not (work / "final.mp4").exists():
        raise StyleFailed(f"make_anim failed (exit {p.returncode}): {(p.stderr or p.stdout)[-1200:]}")
    rep = json.loads((work / "report.json").read_text()) if (work / "report.json").exists() else {}
    r = finish_from_video(job, work / "final.mp4", NAME, {"composition": "Broll", "report": rep}, t0)
    soft = rep.get("soft_or_blank_frames_s") or []
    r.checks["no_soft_or_blank_frames"] = {"ok": not soft, "value": soft[:6] or "none"}
    dropped = rep.get("dropped", 0)
    r.checks["pictures_passed_vision_check"] = {"ok": dropped <= max(1, rep.get("shots_drawn", 0) // 4),
                                                "value": f"{dropped} of {rep.get('shots_drawn')} dropped"}
    r.checks["_all_ok"] = all(x["ok"] for k, x in r.checks.items() if not k.startswith("_"))
    (job.out / "checks.json").write_text(json.dumps(r.checks, indent=1, default=str))
    return r
