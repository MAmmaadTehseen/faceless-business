"""lab/kit/voice_say.py: runs INSIDE the human-voice venv (lab/kit/voice_human.ensure_env), never in the render env.

Chatterbox (MIT, Resemble AI) speaks each paragraph in the channel's designed voice (lab/assets/voices/<key>.wav: a
Qwen3-TTS VoiceDesign clip made from a text description, no real person). faster-whisper (MIT) reads the word times
back and they are aligned to the SCRIPT words (captions show the script, numbers as written).

  python voice_say.py --job job.json --out DIR
job.json: {"ref": path, "items": [{"text", "exaggeration", "cfg_weight", "seed", optional "ref"}], "whisper": "small.en"}
An item's own "ref" overrides the job's (cartoons: one designed voice per character). "whisper": null skips word times
(DIR/s<i>.json is then []).
DIR/s<i>.wav (24 kHz mono) + DIR/s<i>.json ([{text, start, end}] per script word) + DIR/done.json
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import time
from pathlib import Path

import numpy as np

UNITS = {"°C": " degrees Celsius", "°F": " degrees Fahrenheit", "%": " percent", "km/h": " kilometres an hour",
         "mph": " miles an hour", "km": " kilometres", "kg": " kilograms", "cm": " centimetres", "mm": " millimetres",
         "bn": " billion", "m": " metres"}
RATE = 24000
LANG = "en"   # job "lang": "hi" = Chatterbox Multilingual (Hindi twin channels, 2026-12-23)
PUNCT = re.compile(r"[\s.,!?\u0964\u0965'\"\u201c\u201d\u2018\u2019()\-:;\u2026]")


def _n2w(num: str, nxt: str = "") -> str:
    from num2words import num2words
    raw = num.replace(",", "")
    try:
        if re.fullmatch(r"(1[1-9]|20)\d\d", raw) and "," not in num and not nxt.startswith(("%", "km", "kg", "m")):
            return num2words(int(raw), to="year")
        if "." in raw:
            return num2words(float(raw))
        return num2words(int(raw))
    except Exception:   # noqa: BLE001
        return num


CURRENCY = {"$": "dollars", "£": "pounds", "€": "euros"}


def _ordinal(n: str) -> str:
    from num2words import num2words
    return num2words(int(n), to="ordinal")


def _decade(cent: str, ten: str) -> str:
    """1990s -> nineteen nineties; 1900s -> nineteen hundreds."""
    from num2words import num2words
    tens = ["hundreds", "tens", "twenties", "thirties", "forties", "fifties", "sixties", "seventies", "eighties", "nineties"]
    return f"{num2words(int(cent))} {tens[int(ten)]}"


def spoken(text: str) -> str:
    """'1,611 hours in 2023, about 30°C' -> words read the same way every time (no model guessing at digits).
    Non-English scripts are written with numbers as words already (the translator does it): unchanged."""
    if LANG != "en":
        return re.sub(r"\s+", " ", text).strip()
    def unit(m):
        u = m.group(2) or ""
        return _n2w(m.group(1), u).replace(",", "") + UNITS.get(u, "")
    def money(m):
        big = m.group(3) or ""
        return f"{m.group(2)}{big} {CURRENCY[m.group(1)]}"
    text = re.sub(r"([$£€])(\d[\d,]*(?:\.\d+)?)(\s(?:thousand|million|billion|trillion))?", money, text)
    text = re.sub(r"\b(\d+)(?:st|nd|rd|th)\b", lambda m: _ordinal(m.group(1)), text)
    text = re.sub(r"\b(1[1-9]|20)(\d)0s\b", lambda m: _decade(m.group(1), m.group(2)), text)
    t = re.sub(r"((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(?:\s?(°C|°F|%|km/h|mph|km|kg|cm|mm|bn|m)(?![A-Za-z]))?", unit, text)
    t = t.replace("—", ", ").replace("–", ", ").replace("-", " ")
    return re.sub(r"\s+", " ", t).strip()


def _norm(w: str) -> str:
    if LANG != "en":   # Devanagari: keep letters and vowel signs, drop spaces and punctuation
        return PUNCT.sub("", w.lower())
    return re.sub(r"[^a-z0-9]", "", w.lower())


def align(words: list[str], hw: list, total: float) -> list[tuple[float, float]]:
    """Script words -> (start, end). Whisper words are matched to the SPOKEN form; each spoken token maps back to the
    script word it came from; unmatched words are spread between known neighbours, never outside [0, total]."""
    owner, sp = [], []
    for k, w in enumerate(words):
        toks = spoken(w).split() or [w]
        owner += [k] * len(toks)
        sp += toks
    a = [_norm(w) for w in sp]
    b = [_norm(w.word) for w in hw]
    times: list = [None] * len(words)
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


def likeness(text: str, heard: str) -> float:
    """0-1: how much of the line a listener gets back (letters only, numbers as words; 'mum'/'mom' still scores high)."""
    a, b = ("".join(_norm(w) for w in spoken(s).split()) for s in (text, heard))
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else 0.0


def onset(a: np.ndarray, rel: float = 0.05) -> float:
    """First 10 ms window above `rel` of the peak: where speech really starts (whisper can be ~50 ms late)."""
    win = int(0.01 * RATE)
    n = max(1, len(a) // win)
    rms = np.sqrt((a[: n * win].reshape(n, win) ** 2).mean(axis=1))
    loud = np.nonzero(rms > rel * (rms.max() or 1))[0]
    return float(loud[0] * win / RATE) if len(loud) else 0.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    job = json.loads(a.job.read_text())
    global LANG
    LANG = job.get("lang") or "en"
    import scipy.signal as ss
    import soundfile as sf
    import torch
    from faster_whisper import WhisperModel
    t0 = time.time()
    if LANG == "en":
        from chatterbox.tts import ChatterboxTTS
        m = ChatterboxTTS.from_pretrained(device="cpu")
    else:
        real = torch.load

        def _cpu_load(*x, **k):   # the multilingual checkpoint was saved on a GPU
            if k.get("map_location") is None:
                k["map_location"] = "cpu"
            return real(*x, **k)
        torch.load = _cpu_load
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        m = ChatterboxMultilingualTTS.from_pretrained("cpu")
    asr = WhisperModel(job["whisper"], device="cpu", compute_type="int8") if job.get("whisper", "small.en") else None
    a.out.mkdir(parents=True, exist_ok=True)
    stats = []
    for i, it in enumerate(job["items"]):
        t = time.time()
        best = None
        # a misheard take (short shouts are the usual case) is said again with another seed; the best take is kept
        for k in range(int(job.get("tries", 3)) if asr is not None else 1):
            torch.manual_seed(int(it.get("seed", 7)) + 100 * k)
            kw = {} if LANG == "en" else {"language_id": LANG}
            wav = m.generate(spoken(it["text"]), audio_prompt_path=it.get("ref") or job.get("ref"),
                             exaggeration=float(it.get("exaggeration", 0.5)), cfg_weight=float(it.get("cfg_weight", 0.5)), **kw)
            x = wav.detach().cpu().numpy().reshape(-1).astype(np.float32)
            if m.sr != RATE:
                x = ss.resample_poly(x, RATE, m.sr).astype(np.float32)
            if asr is None:
                best = (1.0, x, [], k)
                break
            segs, _ = asr.transcribe(ss.resample_poly(x, 2, 3).astype(np.float32), word_timestamps=True, beam_size=5,
                                     language=LANG)
            hw = [w for s in segs for w in (s.words or [])]
            like = likeness(it["text"], " ".join(w.word for w in hw))
            if best is None or like > best[0]:
                best = (like, x, hw, k)
            if like >= 0.88:
                break
        like, x, hw, k = best
        sf.write(a.out / f"s{i}.wav", x, RATE)
        if asr is None:
            (a.out / f"s{i}.json").write_text("[]")
            stats.append({"i": i, "seconds": round(len(x) / RATE, 2), "compute_s": round(time.time() - t, 1)})
            print(json.dumps(stats[-1]), flush=True)
            continue
        words = it["text"].split()
        tm = align(words, hw, len(x) / RATE)
        if tm:
            on = onset(x)
            if on < tm[0][0]:
                tm[0] = (max(0.0, on - 0.01), tm[0][1])
        (a.out / f"s{i}.json").write_text(json.dumps(
            [{"text": w, "start": round(s, 3), "end": round(max(e, s + 0.05), 3)} for w, (s, e) in zip(words, tm)]))
        heard = " ".join(w.word.strip() for w in hw)
        stats.append({"i": i, "seconds": round(len(x) / RATE, 2), "compute_s": round(time.time() - t, 1), "heard": heard,
                      "take": k, "like": round(like, 2)})
        print(json.dumps(stats[-1]), flush=True)
    (a.out / "done.json").write_text(json.dumps({"total_s": round(time.time() - t0, 1), "items": stats}))


if __name__ == "__main__":
    main()
