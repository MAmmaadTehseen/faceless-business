"""lab/kit/audio.py: narration, synthesised SFX and the final mix for a lab Short (voice.md).

- Kokoro narration with word timings. Each paragraph is one synthesis call (never a 3-word
  line alone); `lead` adds silence before a paragraph (the pre-verdict gap).
- Captions: 2-3 word events built from word timings. `subs` maps spoken phrases to what the
  screen shows ("a hundred and fifty-six" -> "156"), keeping the phrase's timing.
- SFX are code-synthesised (no music, ever). The mix ducks SFX ~6 dB under speech, then
  loudnorm to -14 LUFS integrated with a -1 dBTP true-peak ceiling.

API: build_audio(out_dir, paragraphs, cues_fn) -> meta. cues_fn(timings) returns the cue list,
so SFX can be placed on words.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

RATE = 48000
TTS_RATE = 24000

# ------------------------------------------------------------------ SFX synthesis
# Peak levels in dBFS before the final loudness pass (voice peaks ~ -1 dBFS before it).
LEVELS = {"tick": -26.0, "blip": -21.0, "whoosh": -18.0, "sweep": -21.0, "hit": -13.0,
          "rewind": -22.0, "chime": -22.0}


def _db(x: float) -> float:
    return 10 ** (x / 20)


def _env(n: int, attack: float, decay: float) -> np.ndarray:
    t = np.arange(n) / RATE
    return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t * decay)


def _lowpass(x: np.ndarray, cutoff: np.ndarray | float) -> np.ndarray:
    """One-pole low-pass with a per-sample cutoff (vectorised in blocks)."""
    cut = np.broadcast_to(np.asarray(cutoff, dtype=float), x.shape)
    a = 1 - np.exp(-2 * np.pi * cut / RATE)
    out = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += a[i] * (x[i] - acc)
        out[i] = acc
    return out


def tick() -> np.ndarray:
    n = int(0.025 * RATE)
    t = np.arange(n) / RATE
    return np.sin(2 * np.pi * 2600 * t) * np.exp(-t * 240)


def blip(pitch: float = 880) -> np.ndarray:
    n = int(0.07 * RATE)
    t = np.arange(n) / RATE
    f = pitch * (1 + 0.5 * t / t[-1])
    return np.sin(2 * np.pi * np.cumsum(f) / RATE) * _env(n, 0.002, 45)


def whoosh(seed: int = 0, dur: float = 0.2) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur * RATE)
    t = np.linspace(0, 1, n)
    x = _lowpass(rng.standard_normal(n), 250 + 5000 * np.sin(np.pi * t) ** 2)
    return x * np.sin(np.pi * t) ** 2


def sweep(dur: float = 0.55, up: bool = True) -> np.ndarray:
    n = int(dur * RATE)
    t = np.arange(n) / RATE
    f = 200 * (2 ** ((t if up else (dur - t)) * 2.4))
    tone = np.sin(2 * np.pi * np.cumsum(f) / RATE)
    air = whoosh(7, dur) * 0.6
    shape = (t / t[-1]) ** 1.4 if up else (1 - t / t[-1]) ** 0.7
    return (tone * 0.7 + air) * shape


def hit() -> np.ndarray:
    n = int(0.45 * RATE)
    t = np.arange(n) / RATE
    f = 46 + 50 * np.exp(-t * 9)
    body = np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.exp(-t * 7)
    click = np.random.default_rng(1).standard_normal(n) * np.exp(-t * 260) * 0.35
    return body + click


def chime() -> np.ndarray:
    """Soft two-partial bell for the verdict number (not a melody: one pitch)."""
    n = int(0.9 * RATE)
    t = np.arange(n) / RATE
    return (np.sin(2 * np.pi * 660 * t) + 0.4 * np.sin(2 * np.pi * 1650 * t)) * _env(n, 0.004, 5)


def rewind(dur: float = 0.8) -> np.ndarray:
    return sweep(dur, up=False)


SYNTH = {"tick": tick, "blip": blip, "whoosh": whoosh, "sweep": sweep, "hit": hit,
         "chime": chime, "rewind": rewind}


def sfx_track(cues: list[dict], total: float) -> np.ndarray:
    """cues: [{t, kind, level?, pitch?, dur?, seed?}] -> mono float buffer of `total` s."""
    buf = np.zeros(int(total * RATE) + RATE)
    for k, c in enumerate(cues):
        kind = c["kind"]
        if kind == "blip":
            snd = blip(c.get("pitch", 880))
        elif kind == "whoosh":
            snd = whoosh(c.get("seed", k), c.get("dur", 0.2))
        elif kind in ("sweep", "rewind"):
            snd = SYNTH[kind](c.get("dur", 0.55 if kind == "sweep" else 0.8))
        else:
            snd = SYNTH[kind]()
        snd = snd / (np.abs(snd).max() or 1) * _db(c.get("level", LEVELS[kind]))
        # whooshes peak on the cue (into the cut); sweeps end on it; others start on it
        off = {"whoosh": len(snd) / 2, "sweep": len(snd) * 0.85}.get(kind, 0)
        s = max(0, int(c["t"] * RATE - off))
        e = min(len(buf), s + len(snd))
        buf[s:e] += snd[: e - s]
    return buf[: int(total * RATE)]


# ------------------------------------------------------------------ narration
_PIPES: dict = {}


def _pipe(voice: str):
    from kokoro import KPipeline
    lang = voice[0]  # a = American, b = British
    if lang not in _PIPES:
        _PIPES[lang] = KPipeline(lang_code=lang, repo_id="hexgrad/Kokoro-82M")
    return _PIPES[lang]


def tts(text: str, voice: str, speed: float) -> tuple[np.ndarray, list[dict]]:
    """One Kokoro call -> (24 kHz audio, word timings [{text, start, end}])."""
    words, chunks, off = [], [], 0.0
    for res in _pipe(voice)(text, voice=voice, speed=speed, split_pattern=r"\n+"):
        a = res.audio.numpy() if hasattr(res.audio, "numpy") else np.asarray(res.audio)
        for tk in res.tokens or []:
            if not re.search(r"\w", tk.text or ""):
                if words and (tk.text or "").strip() in {".", ",", "?", "!", ":", ";"}:
                    words[-1]["text"] += tk.text.strip()   # keep punctuation for caption breaks
                continue
            if tk.start_ts is None or tk.end_ts is None:
                continue
            words.append({"text": tk.text.strip(), "start": off + float(tk.start_ts),
                          "end": off + float(tk.end_ts), "ws": bool(tk.whitespace)})
        chunks.append(a)
        off += len(a) / TTS_RATE
    return np.concatenate(chunks).astype(np.float32), words


def _trim(a: np.ndarray, words: list[dict], pad: float = 0.06) -> tuple[np.ndarray, list[dict]]:
    """Cut leading/trailing silence around the spoken words (keeps `pad` s)."""
    s = max(0.0, words[0]["start"] - pad)
    # Kokoro's last token often ends at the end of the buffer (silence included): find the real
    # end of speech from the signal energy (last 10 ms window above 2 % of the peak).
    win = int(0.01 * TTS_RATE)
    n = len(a) // win
    rms = np.sqrt((a[: n * win].reshape(n, win) ** 2).mean(axis=1))
    loud = np.nonzero(rms > 0.02 * (rms.max() or 1))[0]
    speech_end = (loud[-1] + 1) * win / TTS_RATE if len(loud) else words[-1]["end"]
    speech_end = max(speech_end, words[-1]["start"] + 0.15)
    e = min(len(a) / TTS_RATE, speech_end + pad)
    seg = a[int(s * TTS_RATE): int(e * TTS_RATE)]
    # fade the last 30 ms so the cut never clicks
    k = min(len(seg), int(0.03 * TTS_RATE))
    seg = seg.copy()
    seg[-k:] *= np.linspace(1, 0, k, dtype=seg.dtype)
    return seg, [{**w, "start": w["start"] - s, "end": min(w["end"], e) - s} for w in words]


def build_voice(paragraphs: list[dict], voice: str, gap: float = 0.12):
    """paragraphs: [{id, text, speed, lead?, subs?}] -> (24k audio, timings per paragraph).
    voice "human:<channel>:<kokoro voice>" = the opt-in human-sounding engine (voice_human.py); any failure there
    falls back to the Kokoro voice after the last colon, and the reason is kept in each timing's "engine"."""
    if voice.startswith("human:"):
        _, channel, kvoice = voice.split(":", 2)
        try:
            import voice_human
            return voice_human.build_voice(paragraphs, channel, gap)
        except Exception as e:  # noqa: BLE001
            if any(re.search(r"[\u0900-\u097F]", p["text"]) for p in paragraphs):
                raise   # Hindi narration: an English Kokoro voice would read nonsense, so the Short fails instead
            print(f"human voice failed, Kokoro fallback: {e!r}"[:1500], flush=True)
            a, timings = build_voice(paragraphs, kvoice, gap)
            for t in timings:
                t["engine"] = f"kokoro:{kvoice} (human voice failed: {str(e)[-400:]})"
            return a, timings
    pieces, timings, t0 = [], [], 0.0
    for p in paragraphs:
        a, words = tts(p["text"], voice, p.get("speed", 1.0))
        a, words = _trim(a, words)
        lead = float(p.get("lead", 0.0)) if timings else 0.0
        if lead:
            pieces.append(np.zeros(int(lead * TTS_RATE), np.float32))
            t0 += lead
        timings.append({"id": p["id"], "text": p["text"], "start": t0, "end": t0 + len(a) / TTS_RATE,
                        "words": [{"text": w["text"], "start": round(t0 + w["start"], 3),
                                   "end": round(t0 + w["end"], 3)} for w in words]})
        pieces.append(a)
        t0 += len(a) / TTS_RATE
        pieces.append(np.zeros(int(gap * TTS_RATE), np.float32))
        t0 += gap
    return np.concatenate(pieces), timings


# ------------------------------------------------------------------ captions
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


FUNCTION_WORDS = {"a", "an", "the", "to", "of", "and", "or", "but", "in", "on", "at", "for", "so", "its",
                  "it's", "is", "it", "that", "than", "with", "by", "from", "round", "never", "watch"}


def _ends(t: dict) -> bool:
    return t["t"][-1] in ".!?:,;"


def chunk_phrases(toks: list[dict], max_words: int = 3, max_width: float = 810, width_fn=None) -> list[list[dict]]:
    """Split one paragraph's tokens into 2-3 word caption chunks.
    - break after sentence/clause punctuation;
    - never end a chunk on a function word ("to", "the", "and"...) unless punctuation follows it,
      so "to / 170" cannot happen: the function word moves to the next chunk;
    - never leave a single-word chunk if it can join a neighbour (max 4 words, width permitting);
    - width_fn(list_of_texts) must stay <= max_width."""
    fits = (lambda ws: width_fn([w["t"] for w in ws]) <= max_width) if width_fn else (lambda ws: True)
    chunks: list[list[dict]] = []
    cur: list[dict] = []
    for t in toks:
        if cur and not fits(cur + [t]):
            chunks.append(cur)
            cur = []
        cur.append(t)
        if _ends(t) or len(cur) >= max_words:
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    # move a trailing function word to the next chunk
    for i in range(len(chunks) - 1):
        c = chunks[i]
        while len(c) > 1 and not _ends(c[-1]) and c[-1]["t"].lower().strip(",.") in FUNCTION_WORDS \
                and fits([c[-1]] + chunks[i + 1]) and len(chunks[i + 1]) < max_words + 1:
            chunks[i + 1].insert(0, c.pop())
    # absorb single-word chunks into a neighbour within the same clause
    out: list[list[dict]] = []
    for c in chunks:
        if out and len(c) == 1 and not _ends(out[-1][-1]) and len(out[-1]) < max_words + 1 and fits(out[-1] + c):
            out[-1] = out[-1] + c
        elif out and len(out[-1]) == 1 and not _ends(out[-1][-1]) and len(c) < max_words + 1 and fits(out[-1] + c):
            out[-1] = out[-1] + c
        else:
            out.append(c)
    return [c for c in out if c]


def caption_events(timings: list[dict], subs: dict[str, str] | None = None, max_words: int = 3,
                   max_width: float = 810, width_fn=None) -> list[dict]:
    """Word timings -> [{s, e, w: [{t, s, e}]}]. Breaks at sentence ends and commas,
    merges `subs` phrases into one display token, and splits events wider than max_width."""
    subs = {tuple(_norm(x) for x in k.split()): v for k, v in (subs or {}).items()}
    events = []
    for para in timings:
        ws = para["words"]
        toks, i = [], 0
        while i < len(ws):
            hit_ = None
            for k, v in subs.items():
                if len(ws) - i >= len(k) and tuple(_norm(w["text"]) for w in ws[i:i + len(k)]) == k:
                    hit_ = (len(k), v)
                    break
            if hit_:
                n, v = hit_
                last = ws[i + n - 1]["text"]
                punct = last[-1] if last[-1] in ".,!?:;" else ""
                toks.append({"t": v + punct, "s": ws[i]["start"], "e": ws[i + n - 1]["end"]})
                i += n
            else:
                toks.append({"t": ws[i]["text"], "s": ws[i]["start"], "e": ws[i]["end"]})
                i += 1
        # glue punctuation-only tokens and contractions onto the previous word
        merged = []
        for t in toks:
            if merged and (not re.search(r"\w", t["t"]) or t["t"].startswith("'") or t["t"].startswith("’")):
                merged[-1]["t"] += t["t"]
                merged[-1]["e"] = t["e"]
            else:
                merged.append(dict(t))
        chunks = chunk_phrases(merged, max_words, max_width, width_fn)
        for c in chunks:
            events.append({"s": c[0]["s"], "e": c[-1]["e"], "w": c})
    # hold each event until the next one starts (at most 0.5 s), so captions do not flicker
    for a, b in zip(events, events[1:]):
        if b["s"] > a["e"]:
            a["e"] = min(b["s"], a["e"] + 0.5)
    for e in events:
        e["s"] = round(e["s"] - 0.03, 3)
    return events


# ------------------------------------------------------------------ mix + measure
def loudness(path: Path) -> dict:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-filter_complex",
                        "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    txt = p.stderr[p.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", txt)
    tp = re.search(r"Peak:\s+(-?[\d.]+) dBFS", txt)
    return {"I": float(i.group(1)) if i else None, "TP": float(tp.group(1)) if tp else None}


def mix(voice24: np.ndarray, sfx48: np.ndarray, total: float, out: Path, duck_db: float = 6.0) -> dict:
    """Voice + ducked SFX -> two-pass loudnorm at -14 LUFS, -1 dBTP. Returns loudness."""
    tmp = out.parent
    v = tmp / "voice.wav"
    sf.write(tmp / "voice24.wav", voice24, TTS_RATE)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp / "voice24.wav"), "-ar", str(RATE),
                    "-af", f"apad=whole_dur={total}", "-t", f"{total}", str(v)], check=True)
    (tmp / "voice24.wav").unlink()
    vv, _ = sf.read(v)
    # duck: envelope of the voice (20 ms RMS, 150 ms release) lowers SFX by duck_db
    win = int(0.02 * RATE)
    rms = np.sqrt(np.convolve(vv ** 2, np.ones(win) / win, "same"))
    speech = (rms > 0.01).astype(float)
    rel = int(0.15 * RATE)
    speech = np.convolve(speech, np.ones(rel) / rel, "same").clip(0, 1)
    n = min(len(vv), len(sfx48))
    gain = 1 - (1 - _db(-duck_db)) * speech[:n]
    m = vv[:n] + sfx48[:n] * gain
    raw = tmp / "mix_raw.wav"
    sf.write(raw, np.stack([m, m], 1).astype(np.float32), RATE)
    sf.write(tmp / "sfx.wav", sfx48[:n].astype(np.float32), RATE)
    # two-pass loudnorm (measured), linear where possible
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af",
                        "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    js = json.loads(p.stderr[p.stderr.rfind("{"):p.stderr.rfind("}") + 1])
    flt = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={js['input_i']}:measured_TP={js['input_tp']}"
           f":measured_LRA={js['input_lra']}:measured_thresh={js['input_thresh']}"
           f":offset={js['target_offset']}:linear=true,aresample={RATE}")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af", flt, "-ar", str(RATE), str(out)], check=True)
    raw.unlink()
    return loudness(out)


def wpm(timings: list[dict], ids: list[str]) -> float:
    ws = [w for t in timings if t["id"] in ids for w in t["words"]]
    speak = sum(t["end"] - t["start"] for t in timings if t["id"] in ids)
    return round(len(ws) / speak * 60, 1) if speak else 0.0


def max_pause(timings: list[dict], skip_before: tuple[str, ...] = ()) -> float:
    """Longest silence between consecutive words, ignoring gaps before paragraphs in skip_before."""
    worst = 0.0
    prev = None
    for t in timings:
        for j, w in enumerate(t["words"]):
            if prev is not None and not (j == 0 and t["id"] in skip_before):
                worst = max(worst, w["start"] - prev)
            prev = w["end"]
    return round(worst, 3)


def pauses_before(timings: list[dict], ids: tuple[str, ...]) -> dict:
    """Silence before the first word of each listed paragraph (planned pauses)."""
    out, prev = {}, None
    for t in timings:
        if prev is not None and t["id"] in ids:
            out[t["id"]] = round(t["words"][0]["start"] - prev, 3)
        prev = t["words"][-1]["end"]
    return out
