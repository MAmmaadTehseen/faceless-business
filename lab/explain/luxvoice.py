"""lab/explain/luxvoice.py: the lux-storyteller narrator for the acting Shorts (round 4, 2026-12-11).

build_voice() has the same signature and output as lab/kit/audio.build_voice (24 kHz audio + per-paragraph word
timings), so lab/explain/build.py swaps it in when EXPLAIN_VOICE=lux. LuxTTS runs in its own venv (LUX_PYTHON,
default /tmp/luxenv/bin/python, lab/explain/lux_say.py); word timings come from faster-whisper per sentence, aligned
back to the SCRIPT words (captions and lip sync show/use the script). Numbers are spoken as words (LuxTTS reads text
literally). Any failure falls back to Kokoro and is recorded in voice_model.txt.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
REF = LAB / "assets/voices/storyteller.wav"
VOICES = LAB / "assets/voices"


def ref_for(channel: str | None) -> tuple[Path, str, float]:
    """The channel's own designed narrator (lab/assets/voices/channels.json, 2026-12-13: YouTube's inauthentic-content
    rule needs distinct channels), else the shared storyteller. Returns (reference wav, voice name, LuxTTS speed factor)."""
    try:
        c = json.loads((VOICES / "channels.json").read_text())["channels"].get(channel or "") or {}
    except Exception:   # noqa: BLE001
        c = {}
    ref = VOICES / c.get("ref", "-")
    if c and ref.exists():
        return ref, c.get("name", channel), float(c.get("speed", 1.0))
    return REF, "storyteller", 1.0


def ref_text_args(ref: Path) -> list[str]:
    """A channel reference ships with the exact words it says (<key>.txt); the storyteller keeps LuxTTS's own guess."""
    t = ref.with_suffix(".txt")
    return ["--ref-text", t.read_text().strip()] if ref != REF and t.exists() and t.read_text().strip() else []
TTS_RATE = 24000
LAST = {"model": "kokoro"}

UNITS = {"°C": " degrees Celsius", "°F": " degrees Fahrenheit", "%": " percent", "km/h": " kilometres an hour", "mph": " miles an hour",
         "km": " kilometres", "kg": " kilograms", "cm": " centimetres", "mm": " millimetres", "bn": " billion", "m": " metres"}


def _n2w(num: str, nxt: str = "") -> str:
    from num2words import num2words
    raw = num.replace(",", "")
    try:
        if re.fullmatch(r"(1[1-9]|20)\d\d", raw) and "," not in num and not nxt.startswith(("%", "km", "kg", "m ")):
            return num2words(int(raw), to="year")
        if "." in raw:
            return num2words(float(raw))
        return num2words(int(raw))
    except Exception:   # noqa: BLE001
        return num


def spoken(text: str) -> str:
    """'1,611 hours in 2023, about 30°C' -> words LuxTTS can read."""
    def unit(m):
        u = m.group(2) or ""
        return _n2w(m.group(1), u).replace(",", "") + UNITS.get(u, "")
    t = re.sub(r"((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(?:\s?(°C|°F|%|km/h|mph|km|kg|cm|mm|bn|m)(?![A-Za-z]))?", unit, text)
    t = re.sub(r"(\d+)(st|nd|rd|th)\b", lambda m: m.group(1), t)
    return re.sub(r"\s+", " ", t).strip()


def _norm(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


_ASR = None


def _asr_words(a24: np.ndarray) -> list:
    global _ASR
    from faster_whisper import WhisperModel
    import scipy.signal as ss
    if _ASR is None:
        _ASR = WhisperModel("small.en", device="cpu", compute_type="int8")
    segs, _ = _ASR.transcribe(ss.resample_poly(a24, 2, 3).astype(np.float32), word_timestamps=True, beam_size=5, language="en")
    return [w for s in segs for w in (s.words or [])]


def _align(words: list[str], spoken_words: list[str], hw: list, total: float) -> list[tuple[float, float]]:
    """Script words -> (start, end). ASR words are matched to the SPOKEN form; each spoken token maps back to the script
    word it came from; unmatched words are interpolated between known neighbours, never outside [0, total]."""
    # map spoken tokens to script word index (a number expands to several spoken tokens)
    owner = []
    for k, w in enumerate(words):
        n = max(1, len(spoken(w).split()))
        owner += [k] * n
    a = [_norm(w) for w in spoken_words]
    b = [_norm(w.word) for w in hw]
    times: list[tuple[float, float] | None] = [None] * len(words)
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for j in range(blk.size):
            k = owner[min(blk.a + j, len(owner) - 1)]
            w = hw[blk.b + j]
            s, e = float(w.start), float(w.end)
            times[k] = (min(s, times[k][0]), max(e, times[k][1])) if times[k] else (s, e)
    known = [k for k, t in enumerate(times) if t]
    for k, t in enumerate(times):
        if t:
            continue
        prev = max([j for j in known if j < k], default=None)
        nxt = min([j for j in known if j > k], default=None)
        s = times[prev][1] if prev is not None else 0.0
        e = times[nxt][0] if nxt is not None else total
        gap = [j for j in range(len(times)) if (prev is None or j > prev) and (nxt is None or j < nxt)]
        step = (e - s) / max(1, len(gap))
        pos = gap.index(k)
        times[k] = (s + pos * step, s + (pos + 1) * step)
    return times


def _bounds(a: np.ndarray, sr: int) -> tuple[int, int]:
    win = int(0.01 * sr)
    n = max(1, len(a) // win)
    rms = np.sqrt((a[: n * win].reshape(n, win) ** 2).mean(axis=1))
    loud = np.nonzero(rms > 0.03 * (rms.max() or 1))[0]
    return (int(loud[0] * win), int((loud[-1] + 1) * win)) if len(loud) else (0, len(a))


def _squeeze(a: np.ndarray, sr: int, keep: float = 0.3, longest: float = 0.42) -> np.ndarray:
    """Lux sometimes leaves a long breath inside a sentence (run5: 0.64-0.8 s, limit 0.6). Quiet runs longer than
    `longest` are cut to `keep` seconds before the timings are read, so word times stay true to the audio."""
    win = int(0.01 * sr)
    n = len(a) // win
    if n < 3:
        return a
    rms = np.sqrt((a[: n * win].reshape(n, win) ** 2).mean(axis=1))
    quiet = rms < 0.03 * (rms.max() or 1)
    out, i = [], 0
    while i < n:
        j = i
        while j < n and quiet[j] == quiet[i]:
            j += 1
        seg = a[i * win: j * win] if j < n else a[i * win:]
        if quiet[i] and (j - i) * 0.01 > longest:
            h = int(keep * sr / 2)
            seg = np.concatenate([seg[:h], seg[-h:]])
        out.append(seg)
        i = j
    return np.concatenate(out).astype(np.float32)


def build_voice(paragraphs: list[dict], voice: str, gap: float = 0.12, channel: str | None = None):
    """Same contract as audio.build_voice. Raises on failure (the caller falls back to Kokoro)."""
    import scipy.signal as ss
    import soundfile as sf
    wd = Path(tempfile.mkdtemp(prefix="lux-"))
    ref, name, sp = ref_for(channel)
    items = [{"text": spoken(p["text"]), "speed": float(p.get("speed", 1.0)) * sp} for p in paragraphs]
    (wd / "items.json").write_text(json.dumps(items))
    py = os.environ.get("LUX_PYTHON", "/tmp/luxenv/bin/python")
    r = subprocess.run([py, str(HERE / "lux_say.py"), "--ref", str(ref), "--items", str(wd / "items.json"), "--out", str(wd)] + ref_text_args(ref),
                       capture_output=True, text=True, timeout=2400)
    if r.returncode:
        raise RuntimeError(f"lux_say failed: {(r.stderr or r.stdout)[-1200:]}")
    pieces, timings, t0 = [], [], 0.0
    for i, p in enumerate(paragraphs):
        a48, sr = sf.read(wd / f"s{i}.wav", dtype="float32")
        a = ss.resample_poly(a48, 1, 2).astype(np.float32) if sr == 48000 else a48.astype(np.float32)
        b0, b1 = _bounds(a, TTS_RATE)
        a = a[max(0, b0 - int(0.04 * TTS_RATE)): min(len(a), b1 + int(0.08 * TTS_RATE))].copy()
        raw = a
        a = _squeeze(raw, TTS_RATE)
        words = p["text"].split()
        sp_words = " ".join(spoken(w) for w in words).split()
        tm = _align(words, sp_words, _asr_words(a), len(a) / TTS_RATE)
        # golive r3: a comma breath under the squeeze threshold still read as a 0.62-0.9 s word gap (pause check
        # <= 0.6 s failed cartoon + classic); squeeze that sentence harder once and re-read its timings
        if any(s2 - e1 > 0.45 for (_, e1), (s2, _) in zip(tm, tm[1:])):
            a = _squeeze(raw, TTS_RATE, keep=0.16, longest=0.24)
            tm = _align(words, sp_words, _asr_words(a), len(a) / TTS_RATE)
        k = min(len(a), int(0.03 * TTS_RATE))
        a[-k:] *= np.linspace(1, 0, k, dtype=np.float32)
        dur = len(a) / TTS_RATE
        lead = float(p.get("lead", 0.0)) if timings else 0.0
        if lead:
            pieces.append(np.zeros(int(lead * TTS_RATE), np.float32))
            t0 += lead
        timings.append({"id": p["id"], "text": p["text"], "start": t0, "end": t0 + dur,
                        "words": [{"text": w, "start": round(t0 + s, 3), "end": round(t0 + max(e, s + 0.05), 3)} for w, (s, e) in zip(words, tm)]})
        pieces.append(a)
        t0 += dur
        pieces.append(np.zeros(int(gap * TTS_RATE), np.float32))
        t0 += gap
    LAST["model"] = f"luxtts lux-{name} ({ref.relative_to(LAB.parent)}) + faster-whisper small.en timings"
    return np.concatenate(pieces), timings
