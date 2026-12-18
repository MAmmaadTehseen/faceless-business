"""lab/toon/voices.py: spoken lines for the family cartoons (owner 2026-12-13: "what about voices").

A `react` action may carry "line": a short spoken line. Each character has a fixed free voice in the series JSON
("tts": Kokoro voice, pitch, speed). Kokoro-82M is Apache-2.0 and runs on the GitHub runner: no paid tool, no cloned
voice. Children and pets are the same adult voices pitched up by resampling (Kokoro has no child voices).
`voice_lines` fills engine.VOICED with the real length and a per-frame mouth opening, so the mouth, the timing and the
subtitle all follow the recording. Without Kokoro (local validation) the engine estimates the length from the text.

Opt-in human-sounding voices (2026-12-18): series "voice_engine": "human" speaks every line with Chatterbox (MIT) in a
designed voice per character (cast[actor]["human"]["ref"], a Qwen3-TTS VoiceDesign clip from a text description such
as "a real 6-year-old girl": a child voice from the start, no pitch-up, no real person). It runs in its own venv
(lab/kit/voice_human.py, voice_say.py). Any failure, or a character without a ref, keeps the Kokoro path below.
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


VOICES = Path(__file__).resolve().parents[1] / "assets" / "voices"


def _human_spec(actor: str, series: dict) -> dict | None:
    c = series["cast"].get(actor) or {}
    h = c.get("human") or (series.get("narrator", {}).get("human") if actor not in series["cast"] else None)
    if not h or not (VOICES / h["ref"]).exists():
        return None
    return h


def _tighten(y: np.ndarray, sr: int, tempo: float, max_pause: float = 0.22) -> np.ndarray:
    """Comic timing: pauses inside a line are cut to max_pause and the line is sped up a little (ffmpeg atempo keeps
    the pitch, so the voice does not turn into a chipmunk)."""
    import subprocess
    h = sr // 100
    n = len(y) // h
    if n < 10:
        return y
    r = np.sqrt((y[:n * h].reshape(n, h) ** 2).mean(1))
    quiet = r < 0.05 * np.percentile(r, 95)
    keep, run, lim = np.ones(n, bool), 0, int(max_pause * 100)
    for i in range(n + 1):
        if i < n and quiet[i]:
            run += 1
            continue
        if run > lim:   # drop the middle of the pause, keep its edges (no clicks, natural decay)
            a = i - run + lim // 2
            keep[a:a + run - lim] = False
        run = 0
    y = np.concatenate([y[:n * h].reshape(n, h)[keep].reshape(-1), y[n * h:]])
    if abs(tempo - 1) < 0.01:
        return y
    raw = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", "-af",
                          f"atempo={tempo}", "-f", "f32le", "-"], input=y.astype(np.float32).tobytes(),
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def _human_batch(lines: list[tuple[str, str]], series: dict) -> dict:
    """All human-voiced lines of an episode in one Chatterbox run: {(actor, text): 24 kHz float64 audio}."""
    import json
    import subprocess
    import sys
    import tempfile
    import soundfile as sf
    kit = Path(__file__).resolve().parents[1] / "kit"
    sys.path.insert(0, str(kit))
    import voice_human
    todo = []
    for actor, text in dict.fromkeys(lines):
        h = _human_spec(actor, series)
        if h:
            todo.append((actor, text, h))
    if not todo:
        raise RuntimeError("voice_engine human, but no character has a designed voice file")
    wd = Path(tempfile.mkdtemp(prefix="toonvoice-"))
    items = [{"text": text, "ref": str(VOICES / h["ref"]), "exaggeration": h.get("exaggeration", 0.6),
              "cfg_weight": h.get("cfg_weight", 0.4), "seed": h.get("seed", 7)} for actor, text, h in todo]
    (wd / "job.json").write_text(json.dumps({"items": items, "whisper": "small.en"}))
    py = voice_human.ensure_env()
    r = subprocess.run([py, str(kit / "voice_say.py"), "--job", str(wd / "job.json"), "--out", str(wd)],
                       capture_output=True, text=True, timeout=2400, env=voice_human.worker_env())
    print((r.stdout or "")[-1200:], flush=True)
    if r.returncode or not (wd / "done.json").exists():
        raise RuntimeError(f"voice_say failed: {(r.stderr or r.stdout)[-1200:]}")
    out = {}
    for i, (actor, text, h) in enumerate(todo):
        y, sr = sf.read(wd / f"s{i}.wav", dtype="float64")
        y = _tighten(_trim(y, sr), sr, float(h.get("tempo", 1.0)))
        out[(actor, text)] = y if sr == SRC else np.interp(np.linspace(0, len(y) - 1, int(len(y) * SRC / sr)), np.arange(len(y)), y)
    return out


def voice_lines(ep: dict, series: dict, out: Path) -> int:
    import soundfile as sf
    d = out / "voices"
    d.mkdir(parents=True, exist_ok=True)
    lines = lines_of(ep)
    human = {}
    import os
    if (os.environ.get("TOON_VOICE_ENGINE") or series.get("voice_engine")) == "human":   # env: tests only
        try:
            human = _human_batch(lines, series)
        except Exception as e:  # noqa: BLE001
            print(f"human voices failed, Kokoro fallback: {e!r}"[:1500], flush=True)
    for actor, text in lines:
        v = series["cast"][actor]["tts"] if actor in series["cast"] else series.get("narrator", {"voice": "bm_george", "speed": 1.2})
        if (actor, text) in human:   # designed voice: already the right age, no pitch-up
            pitch = 1.0
            y = _trim(human[(actor, text)], SRC)
        else:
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
