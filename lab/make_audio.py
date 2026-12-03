"""lab/make_audio.py — narration + synthesised SFX for a lab Short (voice.md).

Kokoro narration (bf_emma) with exact word timings, plus code-synthesised
sound effects (tick, whoosh, sweep, low hit) from a cue list. No music, ever.
Final mix targets about -14 LUFS integrated with peaks at or below -1 dBTP.

Output (in <outdir>):
  voice.wav       narration only, 24 kHz mono float32 -> 48k stereo
  sfx.wav         cue track (levels already applied)
  mix.wav         voice + sfx, loudnorm to -14 LUFS, limiter at -1 dBTP
  timings.json    [{index, start, end, text, words: [{text, start, end, para}]}]
  events.json     caption events built from word timings (2-3 words, spoken
                  word flagged) — ready for the kit's Captions component
  meta.json       duration, wpm, loudest sample

Usage:
  from lab.make_audio import build_audio
  info = build_audio(out_dir, paragraphs, cues, voice="bf_emma",
                     hook_speed=0.94, body_speed=1.0, seed="id")
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np

RATE = 48000
TTS_RATE = 24000

# ---------------------------------------------------------------- SFX synth
# voice.md s5 levels are dB relative to the voice; we bake them into sfx.wav
# and mix with amix normalize=0, so a "level" here is the peak of each sound.
SFX_LEVELS = {"tick": -24.0, "blip": -20.0, "whoosh": -17.0, "sweep": -20.0,
              "hit": -14.0, "door": -18.0, "rain": -30.0}


def _db(x: float) -> float:
    return 10 ** (x / 20)


def sfx_tick() -> np.ndarray:
    """15 ms 2.5 kHz sine click with a fast decay."""
    n = int(0.02 * RATE)
    t = np.arange(n) / RATE
    return np.sin(2 * np.pi * 2500 * t) * np.exp(-t * 250)


def sfx_blip(pitch: float = 880) -> np.ndarray:
    """50 ms pitched blip, pitch rises with value."""
    n = int(0.06 * RATE)
    t = np.arange(n) / RATE
    f = pitch * (1 + 0.6 * t / t[-1])
    return np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.exp(-t * 60)


def sfx_whoosh(seed: int = 0) -> np.ndarray:
    """Noise swept dark->bright->dark, 160 ms, peaks at the end (into a cut)."""
    rng = np.random.default_rng(seed)
    n = int(0.18 * RATE)
    noise = rng.standard_normal(n)
    t = np.linspace(0, 1, n)
    cutoff = 300 + 5200 * np.sin(np.pi * t) ** 2
    alpha = 1 - np.exp(-2 * np.pi * cutoff / RATE)
    out = np.empty(n)
    acc = 0.0
    for i in range(n):
        acc += alpha[i] * (noise[i] - acc)
        out[i] = acc
    return out * (np.sin(np.pi * t) ** 2)


def sfx_sweep() -> np.ndarray:
    """0.5 s rising sweep for the ▶▶ badge."""
    n = int(0.5 * RATE)
    t = np.arange(n) / RATE
    f = 220 * (2 ** (t * 2.2))
    return np.sin(2 * np.pi * np.cumsum(f) / RATE) * (t / t[-1]) ** 1.5 * 0.8


def sfx_hit() -> np.ndarray:
    """250 ms low hit: 70->45 Hz drop, fast decay, plus a click."""
    n = int(0.25 * RATE)
    t = np.arange(n) / RATE
    freq = 70 * np.exp(-t * 3) + 45
    body = np.sin(2 * np.pi * np.cumsum(freq) / RATE) * np.exp(-t * 9)
    click = np.random.default_rng(1).standard_normal(n) * np.exp(-t * 300) * 0.3
    return (body + click) * 0.9


def sfx_door() -> np.ndarray:
    """Soft door click: filtered thump + short click."""
    n = int(0.12 * RATE)
    t = np.arange(n) / RATE
    body = np.sin(2 * np.pi * 140 * t) * np.exp(-t * 40)
    click = np.random.default_rng(3).standard_normal(n) * np.exp(-t * 500) * 0.4
    return body + click


def sfx_rain(seconds: float) -> np.ndarray:
    """Quiet rain-noise bed: filtered noise, gentle amplitude wobble."""
    n = int(seconds * RATE)
    rng = np.random.default_rng(11)
    noise = rng.standard_normal(n)
    # one-pole lowpass ~4 kHz
    alpha = 1 - np.exp(-2 * np.pi * 4000 / RATE)
    out = np.empty(n)
    acc = 0.0
    for i in range(n):
        acc += alpha * (noise[i] - acc)
        out[i] = acc
    wob = 0.85 + 0.15 * np.sin(2 * np.pi * np.arange(n) / RATE / 3.7)
    return out * wob


SFX = {"tick": sfx_tick, "blip": sfx_blip, "whoosh": sfx_whoosh,
       "sweep": sfx_sweep, "hit": sfx_hit, "door": sfx_door}


def _norm(x: np.ndarray) -> np.ndarray:
    return x / (np.abs(x).max() or 1)


def sfx_track(cues: list[dict], total: float, out: Path) -> Path | None:
    """Cues: [{t: seconds, kind: tick|blip|whoosh|sweep|hit|door|rain, level_db?: float, seed?: int, dur?: float}]
    Levels are relative to the voice via SFX_LEVELS (voice.md s5), overridable per cue.
    Ducking under speech is done at mix time (see build_audio)."""
    if not cues:
        return None
    buf = np.zeros(int((total + 1.5) * RATE))
    for k, cue in enumerate(cues):
        kind = cue.get("kind", "tick")
        at = float(cue.get("t", 0))
        level = float(cue.get("level_db", SFX_LEVELS.get(kind, -20.0)))
        if kind == "rain":
            snd = sfx_rain(float(cue.get("dur", total - at)))
        elif kind == "whoosh":
            snd = sfx_whoosh(int(cue.get("seed", k)))
        elif kind == "blip":
            snd = sfx_blip(float(cue.get("pitch", 880)))
        else:
            snd = SFX[kind]()
        snd = _norm(snd) * _db(level)
        # whoosh peaks ON the cue time; others start at it
        start = int((at - (len(snd) / RATE / 2 if kind == "whoosh" else 0)) * RATE)
        start = max(0, start)
        end = min(len(buf), start + len(snd))
        if end > start:
            buf[start:end] += snd[: end - start]
    import soundfile as sf
    sf.write(out, buf.astype(np.float32), RATE)
    return out


# ---------------------------------------------------------------- narration
def _pipe_for(voice: str):
    from kokoro import KPipeline
    lang = "b" if voice.startswith(("bm_", "bf_")) else "a"
    return KPipeline(lang_code=lang, repo_id="hexgrad/Kokoro-82M")


_PIPE = {}


def kokoro_tts(text: str, voice: str, speed: float, out_wav: Path) -> list[dict]:
    """One Kokoro call; returns word timings [{text, start, end}] in seconds."""
    if voice not in _PIPE:
        _PIPE[voice] = _pipe_for(voice)
    pipe = _PIPE[voice]
    words: list[dict] = []
    chunks: list[np.ndarray] = []
    offset = 0.0
    for res in pipe(text, voice=voice, speed=speed, split_pattern=r"\n+"):
        audio = res.audio.numpy() if hasattr(res.audio, "numpy") else np.asarray(res.audio)
        for tk in (res.tokens or []):
            if tk.start_ts is None or tk.end_ts is None or not tk.text.strip():
                continue
            txt = str(tk.text).strip()
            if not any(ch.isalnum() for ch in txt):
                continue  # skip punctuation-only tokens
            words.append({"text": txt, "start": offset + float(tk.start_ts),
                          "end": offset + float(tk.end_ts)})
        chunks.append(audio)
        offset += len(audio) / TTS_RATE
    if not chunks:
        raise RuntimeError("kokoro produced no audio")
    wav = np.concatenate(chunks)
    import soundfile as sf
    sf.write(out_wav, wav.astype(np.float32), TTS_RATE)
    return words


def build_voice(paragraphs: list[dict], out_dir: Path, voice: str,
                hook_speed: float = 0.94, body_speed: float = 1.0,
                verdict_speed: float = 0.95, gap: float = 0.35) -> tuple[Path, list[dict], float]:
    """paragraphs: [{text, kind: hook|body|verdict|loop}]. The hook is
    synthesised together with the next paragraph (voice.md s3: never a
    3-word line alone) and cut at the word timing afterwards.

    Returns (voice.wav, timings, total_seconds). voice.wav is 48 kHz stereo
    with `gap` s of silence between paragraphs and optional leading silence
    per paragraph (p.lead).
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    import soundfile as sf

    # group: hook joins the next body paragraph in one synthesis call
    groups: list[list[int]] = []
    for i, p in enumerate(paragraphs):
        if p.get("kind") == "hook" and i + 1 < len(paragraphs):
            continue  # handled with the next one
        grp = [i]
        if i > 0 and paragraphs[i - 1].get("kind") == "hook":
            grp.insert(0, i - 1)
        groups.append(grp)

    all_timings: list[dict] = []
    pieces: list[np.ndarray] = []
    t0 = 0.0
    for gi, grp in enumerate(groups):
        text = "\n".join(paragraphs[i]["text"] for i in grp)
        # one speed per group: hooks are slow, verdicts slightly slow
        kinds = [paragraphs[i].get("kind", "body") for i in grp]
        speed = hook_speed if "hook" in kinds else (verdict_speed if "verdict" in kinds else body_speed)
        raw = out_dir / f"tts_{gi:02d}.wav"
        words = kokoro_tts(text, voice, speed, raw)
        audio, sr = sf.read(raw)
        assert sr == TTS_RATE
        raw.unlink(missing_ok=True)
        # split the group's words back per paragraph by text order
        idx = 0
        for i in grp:
            para = paragraphs[i]
            pwords: list[dict] = []
            want = [w for w in para["text"].split() if any(c.isalnum() for c in w)]
            consumed = 0
            while idx < len(words) and consumed < len(want):
                w = words[idx]
                if any(c.isalnum() for c in w["text"]) and _matches(w["text"], want[consumed]):
                    pwords.append(w)
                    idx += 1
                    consumed += 1
                elif any(c.isalnum() for c in w["text"]):
                    # token mismatch: attach to current word count (digits expand)
                    if pwords:
                        prev = pwords[-1]
                        prev["end"] = w["end"]
                        idx += 1
                    else:
                        idx += 1
                else:
                    idx += 1
            lead = float(para.get("lead", 0.0))
            start_abs = t0 + lead + (pwords[0]["start"] if pwords else 0.0)
            end_abs = t0 + (pwords[-1]["end"] if pwords else 0.0) + float(para.get("tail", 0.0))
            all_timings.append({
                "index": i, "kind": para.get("kind", "body"),
                "start": t0, "end": t0 + len(audio) / TTS_RATE,
                "voice_start": start_abs, "voice_end": end_abs,
                "text": para["text"], "words": [
                    {"text": w["text"], "start": t0 + lead + w["start"], "end": t0 + lead + w["end"]}
                    for w in pwords
                ],
            })
            pieces.append(np.zeros(int(lead * TTS_RATE), dtype=np.float32))
            pieces.append(audio)
            t0 += len(audio) / TTS_RATE + gap
    # trailing silence to the total length
    full = np.concatenate(pieces)
    out = out_dir / "voice.wav"
    # resample 24k -> 48k stereo via ffmpeg (quality linear is fine for speech)
    tmp = out_dir / "voice24.wav"
    sf.write(tmp, full.astype(np.float32), TTS_RATE)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp),
                    "-ar", str(RATE), "-ac", "2", str(out)], check=True)
    tmp.unlink(missing_ok=True)
    total = len(full) / TTS_RATE
    return out, all_timings, total


def _matches(a: str, b: str) -> bool:
    an = "".join(ch for ch in a.lower() if ch.isalnum())
    bn = "".join(ch for ch in b.lower() if ch.isalnum())
    if not an or not bn:
        return False
    return an.startswith(bn[:4]) or bn.startswith(an[:4])


# ---------------------------------------------------------------- captions
def caption_events(timings: list[dict], hi_rule=None) -> list[dict]:
    """Word timings -> 2-3 word caption events with the spoken word flagged.

    Greedy chunks of up to 3 words, breaking at sentence-ending punctuation.
    hi_rule(word_text) -> True marks the word #F0E442 (default: the longest
    word of each chunk, a stand-in for the spoken keyword; callers pass their
    own rule, e.g. every word while it is being spoken).
    """
    events: list[dict] = []
    for t in timings:
        words = [w for w in t.get("words", []) if w.get("text")]
        chunks: list[list[dict]] = []
        for w in words:
            if chunks and len(chunks[-1]) < 3 and not _ends_sent(chunks[-1][-1]["text"]):
                chunks[-1].append(w)
            else:
                chunks.append([w])
        for k, ch in enumerate(chunks):
            s = ch[0]["start"]
            e = ch[-1]["end"] if k < len(chunks) - 1 else ch[-1]["end"]
            # extend to the next chunk's start for continuous coverage
            nxt = None
            if k + 1 < len(chunks):
                nxt = chunks[k + 1][0]["start"]
            if nxt is not None and nxt > e:
                e = min(nxt, e + 0.6)
            hi_idx = _hi_index(ch, hi_rule)
            events.append({"s": s, "e": e, "w": [
                {"t": w["text"], "hi": i == hi_idx} for i, w in enumerate(ch)
            ]})
    return events


def _ends_sent(word: str) -> bool:
    return word.rstrip()[-1:] in ".!?" if word.strip() else False


def _hi_index(chunk: list[dict], hi_rule) -> int:
    if hi_rule is not None:
        for i, w in enumerate(chunk):
            if hi_rule(w["text"]):
                return i
    # default: longest word
    return max(range(len(chunk)), key=lambda i: len(chunk[i]["text"]))


# ---------------------------------------------------------------- final mix
def mix_final(voice: Path, sfx: Path | None, out: Path, duck_db: float = 6.0) -> Path:
    """voice + sfx -> mix.wav at ~-14 LUFS integrated, peaks <= -1 dBTP.

    SFX are ducked `duck_db` under speech with sidechaincompress. amix keeps
    normalize=0 (shipped fix); loudnorm lands -14 LUFS and alimiter caps
    peaks at about -1 dBTP. If loudnorm still overshoots (voice too quiet), a
    second pass with a plain volume trim keeps the peak under -1 dBTP.
    """
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(voice)]
    flt_post = "loudnorm=I=-14:TP=-1.0:LRA=11,alimiter=limit=0.891,amix_normalize=0"
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(voice)]
    if sfx is not None:
        cmd += ["-i", str(sfx)]
        # sidechaincompress ducks the SFX whenever the voice is present; its
        # sidechain input is the voice itself (split so amix still sees it).
        flt = ("[0:a]asplit=2[voice][key];"
               "[1:a][key]sidechaincompress=threshold=0.02:ratio=8:attack=5:release=200[duck];"
               "[duck]volume=" + f"{_db(duck_db):.4f}" + "[sfxd];"
               "[voice][sfxd]amix=inputs=2:duration=first:dropout_transition=2:normalize=0"
               ",loudnorm=I=-14:TP=-1.0:LRA=11,alimiter=limit=0.891[out]")
    else:
        flt = ("[0:a]anull[pre]"
               ",loudnorm=I=-14:TP=-1.0:LRA=11,alimiter=limit=0.891[out]")
    cmd += ["-filter_complex", flt, "-map", "[out]", "-ar", str(RATE), "-ac", "2", str(out)]
    subprocess.run(cmd, check=True)
    # guard: if the limiter was still pushed to full scale, trim to -1 dBTP
    a, _sr = _read_wav(out)
    peak = float(np.abs(a).max())
    if peak > _db(-1.0):
        tmp = out.with_suffix(".trim.wav")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(out),
                        "-af", "volume=-1.5dB", str(tmp)], check=True)
        tmp.replace(out)
    return out


def _read_wav(path: Path):
    import soundfile as sf
    return sf.read(path)


def loudness(path: Path) -> dict:
    """ffmpeg ebur128 summary -> {I (LUFS), max_tp (dBTP)}."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
                        "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    txt = p.stderr
    out = {}
    for line in txt.splitlines():
        if "I:" in line and "LUFS" in line and "I:" in line.split()[0]:
            parts = line.split()
            try:
                out["I"] = float(parts[parts.index("I:") + 1])
            except (ValueError, IndexError):
                pass
        if "Peak:" in line:
            parts = line.split()
            try:
                out["max_tp"] = float(parts[-2])
            except (ValueError, IndexError):
                pass
    return out


def wpm(timings: list[dict]) -> float:
    """Body wpm measured from word timings (voice.md s3: 150-190 target)."""
    body = [t for t in timings if t.get("kind") in ("body", "hook")]
    words = [w for t in body for w in t.get("words", [])]
    if not words:
        return 0.0
    # speaking time: last end - first start
    span = words[-1]["end"] - words[0]["start"]
    n = len(words)
    return n / span * 60 if span > 0 else 0.0


def build_audio(out_dir: Path, paragraphs: list[dict], cues: list[dict],
                voice: str = "bf_emma", hook_speed: float = 0.94,
                body_speed: float = 1.0, verdict_speed: float = 0.95,
                seed: str = "lab", hi_rule=None) -> dict:
    """Full audio build. Writes voice.wav, sfx.wav, mix.wav, timings.json,
    events.json, meta.json in out_dir; returns the meta dict."""
    out_dir.mkdir(parents=True, exist_ok=True)
    voice_wav, timings, tts_total = build_voice(
        paragraphs, out_dir, voice, hook_speed, body_speed, verdict_speed)
    total = tts_total
    sfx_wav = sfx_track(cues, total, out_dir / "sfx.wav")
    mix = mix_final(voice_wav, sfx_wav, out_dir / "mix.wav")
    ev = caption_events(timings, hi_rule)
    ln = loudness(mix)
    meta = {
        "voice": voice, "seed": seed, "duration": total,
        "wpm_body": round(wpm(timings), 1),
        "lufs": ln.get("I"), "max_tp": ln.get("max_tp"),
        "words": sum(len(t["words"]) for t in timings),
    }
    (out_dir / "timings.json").write_text(json.dumps(timings, indent=1))
    (out_dir / "events.json").write_text(json.dumps(ev, indent=1))
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=1))
    return meta


if __name__ == "__main__":  # a tiny self-test render
    import sys
    d = Path(sys.argv[1] if len(sys.argv) > 1 else "lab/out/audio-test")
    paras = [
        {"text": "Orange or blue: which panel catches more dots? Watch both counters.",
         "kind": "hook"},
        {"text": "Orange starts ahead, because most dots land early on the top panel.",
         "kind": "body"},
        {"text": "Then the blue panel speeds up, and the counters cross.",
         "kind": "body"},
        {"text": "Blue wins, thirty-one against twenty-four.",
         "kind": "verdict"},
        {"text": "So: orange, or blue?",
         "kind": "loop"},
    ]
    cues = [{"t": 0.0, "kind": "tick"}, {"t": 6.0, "kind": "sweep"},
            {"t": 17.0, "kind": "hit"}, {"t": 21.0, "kind": "hit"}]
    meta = build_audio(d, paras, cues)
    print(json.dumps(meta, indent=1))
