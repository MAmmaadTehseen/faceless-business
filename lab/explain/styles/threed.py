"""3d: Remotion + three.js scenes (branch claude/motion3d-explain, built from claude/motion3d-people and
claude/motion3d-rocket). Not merged yet: until it is, this adapter raises StyleUnavailable and the slot renders in
classic (logged in result.json style_log).

TODO(3d go-live): merge claude/motion3d-explain and provide in lab/motion3d/explain.py

    def render_style(job: dict) -> dict

  job = {"id", "channel", "data" (checked Short: title, hook_title, beats[{say, visual}], facts, sources),
         "look" ({accent, bg, fonts, channel_name, voice}), "out" (scratch folder, str), "voice_wav" (24 kHz narration),
         "timings" ([{id, text, start, end, words: [{text, start, end}]}]), "mix_wav" (voice + beat SFX, 48 kHz,
         -14 LUFS, same length as the classic video), "max_usd", "fps": 30, "size": [1080, 1920]}
  returns {"video": "<mp4 with audio>"} or {"silent": "<mp4 without audio>"} (muxed here with mix_wav),
  plus optional {"meta": {...}}. Model calls must use lab/kit/llm.Client(out) so they log to <out>/costs.json.

Runtime notes (from the showcases): Launch3D renders in three parallel slices to stay under ~20 min; People3D ~10-15
min; three.js needs `npx remotion browser ensure` and --gl=angle (or swangle) on runners; package.json gains three,
@react-three/fiber, @remotion/three (from motion3d-rocket's package-lock) and the GLB assets under lab/people3d/glb.
"""
from __future__ import annotations

import importlib.util
import subprocess
import time
from pathlib import Path

from styles import LAB, Job, Result, StyleFailed, StyleUnavailable, finish_from_video

NAME = "3d"
ENTRY = LAB / "motion3d" / "explain.py"
FUNC = "render_style"


def _module():
    if not ENTRY.exists():
        raise StyleUnavailable("lab/motion3d/explain.py is not on this branch yet (merge claude/motion3d-explain)")
    spec = importlib.util.spec_from_file_location("motion3d_explain", ENTRY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, FUNC):
        raise StyleUnavailable(f"lab/motion3d/explain.py has no {FUNC}(job) yet")
    return mod


def render(job: Job) -> Result:
    mod = _module()
    t0 = time.time()
    v = job.voice()
    work = job.work(NAME)
    r = getattr(mod, FUNC)({"id": job.id, "channel": job.channel, "data": job.data, "look": job.look(),
                            "out": str(work), "voice_wav": str(v["wav"]), "timings": v["timings"],
                            "mix_wav": str(v["mix"]), "max_usd": job.max_usd, "fps": 30, "size": [1080, 1920]})
    if r.get("video"):
        video = Path(r["video"])
    elif r.get("silent"):
        video = work / "final.mp4"
        p = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", r["silent"], "-i", str(v["mix"]), "-map", "0:v", "-map", "1:a",
                            "-c:v", "copy", "-af", "alimiter=limit=0.79:level=false:attack=1:release=50",
                            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(video)],
                           capture_output=True, text=True)
        if p.returncode:
            raise StyleFailed(f"mux failed: {p.stderr[-600:]}")
    else:
        raise StyleFailed(f"{FUNC} returned neither video nor silent: {r}")
    if not video.exists():
        raise StyleFailed(f"3d video missing: {video}")
    return finish_from_video(job, video, NAME, {"composition": "3d", **(r.get("meta") or {})}, t0)
