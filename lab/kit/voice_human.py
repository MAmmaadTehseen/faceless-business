"""lab/kit/voice_human.py: human-sounding narration for the lab Shorts (opt-in per channel, 2026-12-17, branch claude/voice).

Switch: lab/explain/channels/<key>/channel.json "voice": {"engine": "human", ...}. Default (no engine / "kokoro") is
the old Kokoro path, unchanged. lab/explain/build.py then names the voice "human:<key>:<kokoro voice>", and
audio.build_voice hands the call here.

- Chatterbox (MIT) speaks each paragraph in the channel's own designed voice (lab/assets/voices/<key>.wav, a
  Qwen3-TTS VoiceDesign clip from a text description: no real person is copied; licences in lab/kit/VOICE_LICENCES.md).
- Hook (first paragraph) is a little more animated, the last paragraph calmer (voice block "hook_exaggeration",
  "exaggeration", "end_exaggeration", "cfg_weight").
- Word times come from faster-whisper, aligned to the script words. Each paragraph is cut with the SAME
  audio._trim as Kokoro and joined with the same lead/gap, so the hook still starts within 0.2 s.
- It runs in its own venv (Chatterbox pins torch 2.6, the render env uses 2.15): ensure_env() builds it on first use
  (~3 min on a runner), or set VOICE_PYTHON to an existing one.
- Any failure raises; audio.build_voice then falls back to Kokoro and records why in the timings ("engine").
- Never speaks Arabic script (Islam Heritage rule: no AI voice recites Quran Arabic).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
VOICES = LAB / "assets/voices"
TTS_RATE = 24000
ENV = Path(os.environ.get("VOICE_ENV", "/tmp/voicenv"))
ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
DEFAULTS = {"hook_exaggeration": 0.6, "exaggeration": 0.5, "end_exaggeration": 0.4, "cfg_weight": 0.5, "seed": 7,
            "whisper": "small.en"}


def channel_voice(channel: str) -> dict:
    p = LAB / "explain/channels" / channel / "channel.json"
    return (json.loads(p.read_text()).get("voice", {}).get("human") or {}) if p.exists() else {}


def python() -> str:
    return os.environ.get("VOICE_PYTHON") or str(ENV / "bin/python")


def worker_env() -> dict:
    """The lab job sets HF_HUB_OFFLINE=1 once Kokoro is cached; our models still have to download in their own venv."""
    return {k: v for k, v in os.environ.items() if k not in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "PYTHONPATH")}


def ensure_env() -> str:
    """Build the Chatterbox venv once (CPU torch first, so pip never pulls CUDA wheels)."""
    py = python()
    if Path(py).exists():
        return py
    pip = [str(ENV / "bin/pip"), "install", "-q"]
    cpu = ["--index-url", "https://download.pytorch.org/whl/cpu"]
    steps = [[sys.executable, "-m", "venv", str(ENV)],
             pip + ["torch==2.6.0", "torchaudio==2.6.0"] + cpu,
             pip + ["chatterbox-tts==0.1.7", "faster-whisper", "num2words", "soundfile", "scipy"],
             pip + ["--force-reinstall", "--no-deps", "torch==2.6.0", "torchaudio==2.6.0"] + cpu]
    for cmd in steps:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=1200)
        if r.returncode:
            raise RuntimeError(f"voice env: {' '.join(cmd[:4])} failed: {(r.stderr or r.stdout)[-800:]}")
    return py


def build_voice(paragraphs: list[dict], channel: str, gap: float = 0.12):
    """Same contract as audio.build_voice: (24 kHz float32 audio, [{id, text, start, end, words}])."""
    import soundfile as sf
    import audio  # same trim as Kokoro (lab/kit is on sys.path, as in kit/build.py)
    cfg = {**DEFAULTS, **channel_voice(channel)}
    ref = VOICES / cfg.get("ref", f"human/{channel}.wav")
    if not ref.exists():
        raise FileNotFoundError(f"no designed voice for {channel}: {ref}")
    if sf.info(str(ref)).duration <= 5.2:   # Chatterbox refuses prompts of 5 s or less
        raise ValueError(f"designed voice {ref.name} is {sf.info(str(ref)).duration:.1f} s; needs more than 5 s")
    for p in paragraphs:
        if ARABIC.search(p["text"]):
            raise ValueError("Arabic script in narration: never spoken by an AI voice")
    n = len(paragraphs)
    items = []
    for i, p in enumerate(paragraphs):
        ex = cfg["hook_exaggeration"] if i == 0 else cfg["end_exaggeration"] if i == n - 1 and n > 2 else cfg["exaggeration"]
        items.append({"text": p["text"], "exaggeration": ex, "cfg_weight": cfg["cfg_weight"], "seed": cfg["seed"] + i})
    wd = Path(tempfile.mkdtemp(prefix="voice-"))
    (wd / "job.json").write_text(json.dumps({"ref": str(ref), "items": items, "whisper": cfg["whisper"]}))
    py = ensure_env()
    r = subprocess.run([py, str(HERE / "voice_say.py"), "--job", str(wd / "job.json"), "--out", str(wd)],
                       capture_output=True, text=True, timeout=2400, env=worker_env())
    print((r.stdout or "")[-1500:], flush=True)
    if r.returncode or not (wd / "done.json").exists():
        raise RuntimeError(f"voice_say failed: {(r.stderr or r.stdout)[-1500:]}")
    pieces, timings, t0 = [], [], 0.0
    for i, p in enumerate(paragraphs):
        a, sr = sf.read(wd / f"s{i}.wav", dtype="float32")
        words = json.loads((wd / f"s{i}.json").read_text())
        a, words = audio._trim(np.asarray(a, np.float32), words)
        lead = float(p.get("lead", 0.0)) if timings else 0.0
        if lead:
            pieces.append(np.zeros(int(lead * TTS_RATE), np.float32))
            t0 += lead
        timings.append({"id": p["id"], "text": p["text"], "start": t0, "end": t0 + len(a) / TTS_RATE,
                        "engine": f"chatterbox:{ref.name}",
                        "words": [{"text": w["text"], "start": round(t0 + w["start"], 3), "end": round(t0 + w["end"], 3)}
                                  for w in words]})
        pieces.append(a)
        t0 += len(a) / TTS_RATE
        pieces.append(np.zeros(int(gap * TTS_RATE), np.float32))
        t0 += gap
    return np.concatenate(pieces), timings
