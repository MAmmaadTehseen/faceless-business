"""lab/motion3d/explain.py: the 3D style for production explain Shorts (contract: lab/explain/styles/threed.py on
claude/style-mix).

    render_style(job: dict) -> dict

job = {"id", "channel", "data" (checked Short: title, hook_title, beats[{say, visual}], facts, sources),
       "look" ({accent, bg, fonts, channel_name, voice}), "out" (scratch folder), "voice_wav" (24 kHz narration),
       "timings" ([{id, text, start, end, words: [{text, start, end}]}]), "mix_wav" (voice + classic SFX, 48 kHz),
       "max_usd", "fps": 30, "size": [1080, 1920]}

Steps (all inside job["out"]):
  1. suitability + scene plan: lab/explain3d/plan.py. 3D tells stories of THINGS (space, machines, nature, objects,
     amounts); there are no human characters. A topic whose beats cannot all be acted by the library raises NotFor3D at
     once (no render time spent), and the caller renders its other style. plan.suits_3d(script, channel) gives the same
     answer for free when a style is being picked. The plan itself uses the free LunaRoute model (step "plan3d",
     lab/kit/llm.Client(out), so every call logs to <out>/costs.json), or the rules alone without a key.
  2. timeline (lab/explain3d/make.py timeline): shots cut on the sentences, callouts on the spoken word, 2-3 word
     captions, the question hook (hidden once the question is spoken), the channel end card.
  3. sound: the channel sound kit under the shared voice (make.mix_sound, -14 LUFS). If that fails the video is
     returned silent and the caller muxes job["mix_wav"].
  4. assets (CC0/PD, pinned + checksummed fetchers) + Remotion bundle + one render of the Explain3D composition on
     CPU WebGL (--gl=swangle), concurrency = CPU count. The render gets what is left of job["timeout_s"] (2400 s).
Returns {"video": final.mp4} (or {"silent": silent.mp4}) and {"meta": {...}}.

Minutes per Short: meta["render_s"] and meta["total_s"].
Needs node 22 + `npm ci` in motion/ (done here if node_modules is missing) and ffmpeg.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
REPO = LAB.parent
E3D = LAB / "explain3d"
MOTION = REPO / "motion"
NPX = shutil.which("npx") or "npx"


def _make():
    """lab/explain3d/make.py as a module (it puts lab/kit and lab/explain3d on sys.path)."""
    if "explain3d_make" in sys.modules:
        return sys.modules["explain3d_make"]
    spec = importlib.util.spec_from_file_location("explain3d_make", E3D / "make.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["explain3d_make"] = mod
    spec.loader.exec_module(mod)
    return mod


def _run(cmd, cwd=None, timeout=3600, log: Path | None = None) -> float:
    t = time.time()
    p = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if log is not None:
        with log.open("a") as f:
            f.write(f"$ {' '.join(map(str, cmd))[:400]}\n{(p.stdout or '')[-4000:]}\n{(p.stderr or '')[-4000:]}\n")
    if p.returncode:
        raise RuntimeError(f"{' '.join(map(str, cmd))[:200]} failed ({p.returncode}): {(p.stderr or p.stdout)[-1200:]}")
    return time.time() - t


def ensure_runtime(props: dict, log: Path) -> None:
    """Node packages, the headless browser and the CC0/PD assets this plan needs (all idempotent)."""
    if not (MOTION / "node_modules" / "@remotion" / "three").exists():
        _run(["npm", "ci", "--no-audit", "--no-fund"], cwd=MOTION, timeout=1800, log=log)
    _run([NPX, "remotion", "browser", "ensure"], cwd=MOTION, timeout=900, log=log)
    kinds = {s["kind"] for s in props["shots"]}
    if "stage" in kinds:
        n = props["needs"]
        _run([sys.executable, E3D / "fetch.py", "--only", ",".join(n["models"] + n["tex"] + n["hdr"])], timeout=1800, log=log)
    if props["needs"].get("img"):         # NASA Earth and Moon maps
        _run([sys.executable, HERE / "assets.py"], timeout=1800, log=log)


def _duration(p: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def render_style(job: dict) -> dict:
    t0 = time.time()
    mk = _make()
    import plan as planner   # lab/explain3d/plan.py (on sys.path via make)
    import numpy as np
    import soundfile as sf

    out = Path(job["out"])
    out.mkdir(parents=True, exist_ok=True)
    log = out / "explain3d.log"
    channel = job["channel"]
    d = job["data"]
    timings = json.loads(json.dumps(job["timings"]))
    narration = [t["text"] for t in timings]
    script = {"id": job["id"], "title": d.get("title", ""), "hook": d.get("hook_title") or d.get("title", ""), "narration": narration}

    # 1. suitability + plan (raises planner.NotFor3D: the caller falls back to another style)
    use_llm = bool(os.environ.get("LUNAROUTE_API_KEY"))
    pl = None
    ok_f = Path(job.get("plan_ok") or "-")
    if ok_f.exists():      # the plan the script was accepted with (styles/threed.py acted), only for the same words
        c = json.loads(ok_f.read_text())
        if c["narration"] == narration and c["title"] == script["title"]:
            pl = c["plan"]
            (out / "plan.json").write_text(json.dumps(pl, indent=1))
    if pl is None:
        pl = planner.plan(script, channel, out, use_llm=use_llm, sample=False, max_usd=float(job.get("max_usd") or 0.0))

    # 2. timeline: as long as the shared mix (the classic video's length), never cutting the end card short
    speech_end = timings[-1]["end"]
    total = max(_duration(Path(job["mix_wav"])) if job.get("mix_wav") else 0.0, speech_end + 1.6)
    N = int(math.ceil(total * mk.FPS))
    accent = (job.get("look") or {}).get("accent")
    props, shots, callouts = mk.timeline(script, channel, timings, pl, N, accent=accent)
    (out / "props.json").write_text(json.dumps(props))

    # 3. sound kit under the shared voice
    mix = out / "mix3d.wav"
    sound_err = None
    try:
        v, sr = sf.read(job["voice_wav"], dtype="float32")
        if v.ndim > 1:
            v = v.mean(axis=1)
        if sr != mk.audio.TTS_RATE:
            n = int(round(len(v) * mk.audio.TTS_RATE / sr))
            v = np.interp(np.linspace(0, len(v) - 1, n), np.arange(len(v)), v).astype(np.float32)
        mk.mix_sound(shots, callouts, N / mk.FPS, channel, v, mix)
    except Exception as e:  # noqa: BLE001  the caller's mix still works
        sound_err = f"{type(e).__name__}: {str(e)[:300]}"
        mix = None
        if channel in __import__("soundkit").STRICT_NATURAL:      # never the caller's SFX on a natural-sound-only channel: voice alone
            mk.audio.mix(v, np.zeros(int(N / mk.FPS * mk.audio.RATE), np.float32), N / mk.FPS, out / "mix3d.wav")
            mix = out / "mix3d.wav"

    # 4. assets + bundle + render
    ensure_runtime(props, log)
    b = mk.bundle(out)
    gl = os.environ.get("REMOTION_GL", "swangle")
    silent = out / "silent.mp4"
    tr = time.time()
    _run([NPX, "remotion", "render", b, "Explain3D", silent, f"--props={out / 'props.json'}", f"--gl={gl}",
          f"--concurrency={max(1, min(4, os.cpu_count() or 2))}", "--codec=h264", "--crf=17", "--pixel-format=yuv420p",
          "--timeout=300000", "--log=error", "--overwrite"], cwd=MOTION, timeout=max(300.0, float(job.get("timeout_s") or 2400) - (time.time() - t0)), log=log)
    render_s = time.time() - tr
    meta = {"planner": pl["planner"], "plan_sources": [x["source"] for x in pl["beats"]], "plan_rejected": len(pl["rejected"]),
            "plan_error": pl.get("error"), "plan_missing": pl.get("missing"), "frames": N, "render_s": round(render_s, 1), "total_s": round(time.time() - t0, 1),
            "sound": f"voice only, natural-sound channel ({sound_err})" if mix and sound_err else "explain3d soundkit" if mix else f"caller mix ({sound_err})",
            "sound_files": sorted(__import__("soundkit").USED),
            "shots": [{k: x.get(k) for k in ("name", "kind", "shows", "from", "to")} for x in shots]}
    (out / "meta3d.json").write_text(json.dumps(meta, indent=1))
    if not mix:
        return {"silent": str(silent), "meta": meta}
    final = out / "final3d.mp4"
    _run(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", mix, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
          "-af", "alimiter=limit=0.79:level=false:attack=1:release=50", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
          "-shortest", "-movflags", "+faststart", final], log=log)
    return {"video": str(final), "meta": meta}
