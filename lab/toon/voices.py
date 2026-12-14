"""lab/toon/voices.py: spoken lines for the family cartoons (owner 2026-12-13: "what about voices").

A `react` action may carry "line": a short spoken line. Each character has a fixed free voice in the series JSON
("tts": Kokoro voice, pitch, speed). Kokoro-82M is Apache-2.0 and runs on the GitHub runner: no paid tool, no cloned
voice. Children and pets are the same adult voices pitched up by resampling (Kokoro has no child voices).
`voice_lines` fills engine.VOICED with the real length and a per-frame mouth opening, so the mouth, the timing and the
subtitle all follow the recording. Without Kokoro (local validation) the engine estimates the length from the text.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np

import director
import engine

SRC = 24000
_PIPE: dict = {}


def _synth(text: str, voice: str, speed: float) -> np.ndarray:
    from kokoro import KPipeline
    lang = voice[0]   # a = American, b = British
    if lang not in _PIPE:
        _PIPE[lang] = KPipeline(lang_code=lang, repo_id="hexgrad/Kokoro-82M")
    parts = [r.audio.numpy() if hasattr(r.audio, "numpy") else np.asarray(r.audio) for r in _PIPE[lang](text, voice=voice, speed=speed)]
    return np.concatenate(parts).astype(np.float64)


def _trim(y: np.ndarray, sr: int) -> np.ndarray:
    on = np.flatnonzero(np.abs(y) > 0.015 * (np.max(np.abs(y)) or 1))
    return y[max(0, on[0] - int(0.02 * sr)): on[-1] + int(0.08 * sr)] if len(on) else y


def lines_of(ep: dict) -> list[tuple[str, str]]:
    acts = [a for b in ep.get("beats", []) for a in b.get("actions", [])]
    return ([(a["actor"], a["line"]) for a in acts if a.get("line") and a.get("actor")]
            + [(director.NARRATOR, t) for a in acts for t in director.narration(a)])


def voice_lines(ep: dict, series: dict, out: Path) -> int:
    import soundfile as sf
    d = out / "voices"
    d.mkdir(parents=True, exist_ok=True)
    for actor, text in lines_of(ep):
        v = series["cast"][actor]["tts"] if actor in series["cast"] else series.get("narrator", {"voice": "bm_george", "speed": 1.05})
        pitch = v.get("pitch", 1.0)
        y = _trim(_synth(text, v["voice"], v.get("speed", 1.0) / pitch), SRC)   # slower first: the pitch-up speeds it up again
        sr = 48000
        n = int(len(y) / pitch * sr / SRC)
        y = np.interp(np.linspace(0, len(y) - 1, n), np.arange(len(y)), y)
        hop = sr // engine.FPS
        rms = np.array([np.sqrt(np.mean(y[i:i + hop] ** 2)) for i in range(0, len(y), hop)])
        env = np.clip(rms / (np.percentile(rms, 92) or 1), 0, 1)
        wav = d / (hashlib.md5(f"{actor}|{text}".encode()).hexdigest()[:10] + ".wav")
        sf.write(wav, y, sr)
        engine.VOICED[(actor, text)] = {"s": n / sr, "env": [round(float(e), 2) for e in env], "wav": str(wav)}
    return len(engine.VOICED)
