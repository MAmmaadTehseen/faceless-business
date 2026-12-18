"""lab/chant/build.py: build a Chant Short from lab/chant/<id>.json (no code edits per word).

Usage (node on PATH, e.g. via lab/nb.py-style wrapper below):
  .venv/bin/python lab/chant/build.py <id> audio          # voices on the beat, beat synth, mix, props
  .venv/bin/python lab/chant/build.py <id> stills 0 100   # PNG stills -> lab/out/chant-<id>/st/
  .venv/bin/python lab/chant/build.py <id> video          # render, mux, sheet, checks.json
  .venv/bin/python lab/chant/build.py <id> all
Data file path may also be given directly (anything ending .json).

Structure (32 beats at ~80 bpm = 24 s, loops): intro bar [EN word, -, "five", "ways"], five language bars
[language name (echoer), -, native (speaker), echo (echoer)]; speaker alternates B, A, B, A, B per bar;
relaxed roundup [5 natives on 5 beats, alternating], 3-beat fill.

Variant "guess3" (growth sprint A, 2026-12-11; data "variant": "guess3"): 16 beats (~12 s), 3 languages, no intro bar.
Each bar opens on the native word itself [native (speaker), echo (other), language name reveal (other), -]: the card
and the chip ask "GUESS THE LANGUAGE" and the name pill shows "?" until the reveal. Roundup [3 natives], then the
English word on the last beat, which loops straight back into the first native word. structure() holds both layouts.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

REPO = Path(__file__).resolve().parents[2]
LAB = REPO / "lab"
MOTION = REPO / "motion"
sys.path[:0] = [str(REPO), str(LAB / "kit")]
os.environ.setdefault("PYTHON_DOTENV_DISABLED", "1")
import audio  # noqa: E402  (lab kit: mix + loudness + chime)
from llm import validate  # noqa: E402

FPS = 30
OFFSET = 0.1  # first beat (and first word) at 0.1 s
BEATS = 32
SR = 24000
NARRATOR = {"backend": "kokoro", "lang": "a", "voice": "af_bella"}
VOICES = {  # brief: es ef_dora, fr ff_siwis, it if_sara, hi hf_alpha, ja jf_alpha
    "es": {"backend": "kokoro", "lang": "e", "voice": "ef_dora"},
    "fr": {"backend": "kokoro", "lang": "f", "voice": "ff_siwis"},
    "it": {"backend": "kokoro", "lang": "i", "voice": "if_sara"},
    "hi": {"backend": "kokoro", "lang": "h", "voice": "hf_alpha"},
    "ja": {"backend": "kokoro", "lang": "j", "voice": "jf_alpha"},
    # pool additions 2026-12-04 (licences: docs/language-channel.md; Piper voices are CC0 / MIT-compatible as listed there)
    "zh": {"backend": "kokoro", "lang": "z", "voice": "zf_xiaoxiao"},
    "pt": {"backend": "kokoro", "lang": "p", "voice": "pf_dora"},
    "de": {"backend": "piper", "voice": "de_DE-thorsten-medium"},
    # Piper ru_RU-denis mispronounced common words (viewer reports, confirmed 2026-12-18): lab/kit/voice_ru.py
    "ru": {"backend": "qwen-ru", "voice": "ru_f"},
    # Arabic (owner decision 2026-12-04): ClArTTS, CC BY 4.0 -> credit line in every description (LANG_LICENCES.md)
    "ar": {"backend": "piper", "voice": "ar_JO-clartts-medium"},
}
# character B (hat) uses second voices; French has only one Kokoro voice, so both characters share it
NARRATOR_B = {"backend": "kokoro", "lang": "a", "voice": "am_puck"}
VOICES_B = {**VOICES,
            "es": {"backend": "kokoro", "lang": "e", "voice": "em_alex"},
            "it": {"backend": "kokoro", "lang": "i", "voice": "im_nicola"},
            "hi": {"backend": "kokoro", "lang": "h", "voice": "hm_omega"},
            "ja": {"backend": "kokoro", "lang": "j", "voice": "jm_kumo"},
            "zh": {"backend": "kokoro", "lang": "z", "voice": "zm_yunxi"},
            "ru": {"backend": "qwen-ru", "voice": "ru_m"},
            "pt": {"backend": "kokoro", "lang": "p", "voice": "pm_alex"}}   # Piper languages have one voice: shared
NATIVE_BOX = (128, 356)  # native word must stay inside these y offsets of the card (chip above, guide pill below)
POP_MAX = 1.1            # echo pop scale
SCENES = {"es": "hills", "fr": "coast", "it": "vineyard", "hi": "river", "ja": "mountain",
          "zh": "mountain", "pt": "coast", "de": "hills", "ru": "river", "ar": "vineyard"}
def assign_scenes(codes: list[str]) -> dict[str, str]:
    """Five different scenes for the five languages of one Short: each keeps its own scene when free,
    a language whose scene is taken gets the first unused one (the pool has 10 languages, 5 scenes)."""
    out, free = {}, [x for x in ("hills", "coast", "vineyard", "river", "mountain")]
    for c in codes:
        if SCENES[c] in free:
            out[c] = SCENES[c]
            free.remove(SCENES[c])
    for c in codes:
        if c not in out:
            out[c] = free.pop(0)
    return out


COLORS = {"es": "#FF8A3D", "fr": "#4DA3FF", "it": "#3DDC84", "hi": "#FF5FA2", "ja": "#B48CFF",
          "zh": "#FF4D4D", "pt": "#00C2A8", "de": "#FFD23F", "ru": "#A3E635", "ar": "#E879F9"}
FONTS = {
    "latin": (REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf", 0, "'Poppins ExtraBold', sans-serif"),
    "deva": (Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"), 0, "'Noto Sans Devanagari', sans-serif"),
    "cjk": (Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"), 0, "'Noto Sans CJK JP', sans-serif"),
    "cjksc": (Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"), 2, "'Noto Sans CJK SC', sans-serif"),
    "cyrillic": (Path("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"), 0, "'Noto Sans', sans-serif"),
    "arabic": (Path("/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"), 0, "'Noto Sans Arabic', sans-serif"),
}
# the font each language's native word is drawn in (Chinese takes the simplified-Chinese glyph forms)
LANG_FONT = {"hi": "deva", "ja": "cjk", "zh": "cjksc", "ru": "cyrillic", "ar": "arabic"}
MAX_STRETCH = 1.15
ALIGN_MS = 40

# layout (px). Text: chip, card, pips. Art: picture, characters. Python checks overlaps.
L = {
    "chip": {"x": 240, "y": 132, "w": 600, "h": 62},
    "card": {"x": 70, "y": 214, "w": 940, "h": 500},
    "pips": {"x": 120, "y": 736, "w": 840, "h": 58},
    "pic": {"x": 340, "y": 850, "w": 400, "h": 400},
    "charA": {"x": 178, "y": 1730, "s": 0.94},
    "charB": {"x": 902, "y": 1730, "s": 0.94},
    "horizon": 1330,
    "ground": 1560,
}


def sh(cmd, cwd=None):
    p = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(f"failed: {' '.join(map(str, cmd))}\n{(p.stderr or p.stdout)[-3000:]}")
    return p.stdout


def node_path():
    nodes = sorted(glob.glob(os.path.expanduser("~/.nvm/versions/node/v22*/bin")))
    if nodes and nodes[-1] not in os.environ["PATH"]:
        os.environ["PATH"] = nodes[-1] + os.pathsep + os.environ["PATH"]
    return shutil.which("npx") or "npx"


# ---------------- data ----------------
def load(arg: str) -> tuple[dict, Path]:
    p = Path(arg) if arg.endswith(".json") else LAB / "chant" / f"{arg}.json"
    data = json.loads(p.read_text())
    schema = json.loads((LAB / "chant" / "schema.json").read_text())
    errs = validate(data, schema)
    codes = [x["code"] for x in data.get("languages", [])]
    if len(set(codes)) != len(codes):
        errs.append("duplicate language codes")
    if data.get("variant", "classic") not in VARIANTS:
        errs.append(f"variant must be one of {VARIANTS}")
    elif len(codes) != structure(data)["n"]:
        errs.append(f"variant {structure(data)['variant']} needs exactly {structure(data)['n']} languages, got {len(codes)}")
    if errs:
        raise SystemExit("data file invalid:\n- " + "\n- ".join(errs))
    out = LAB / "out" / f"chant-{data['id']}"
    out.mkdir(parents=True, exist_ok=True)
    return data, out


def script_of(s: str) -> str:
    """The writing system actually used in s (checks the model's output, not the expected one)."""
    if any("ऀ" <= ch <= "ॿ" for ch in s):
        return "deva"
    if any("぀" <= ch <= "ヿ" or "一" <= ch <= "鿿" for ch in s):
        return "cjk"
    if any("Ѐ" <= ch <= "ӿ" for ch in s):
        return "cyrillic"
    if any("؀" <= ch <= "ۿ" or "ݐ" <= ch <= "ݿ" for ch in s):
        return "arabic"
    return "latin"


def font_for(lg: dict) -> str:
    """FONTS key for a language card's native word."""
    return LANG_FONT.get(lg["code"], "latin")


def glyph_report(data: dict) -> dict:
    from fontTools.ttLib import TTFont
    cmaps = {}
    for k, (path, idx, _) in FONTS.items():
        f = TTFont(str(path), fontNumber=idx, lazy=True)
        cmaps[k] = f.getBestCmap()
    missing = []
    texts = [data["hook"], data["word"], structure(data)["chip"], "?"]
    for lg in data["languages"]:
        texts += [lg["name"].upper(), lg["guide"], lg["code"].upper()]
        sc = font_for(lg)
        for ch in lg["native"]:
            if ch.strip() and ord(ch) not in cmaps[sc]:
                missing.append(f"{lg['code']} native {ch!r} not in {sc}")
    for t in texts:
        for ch in t:
            if ch.strip() and ord(ch) not in cmaps["latin"]:
                missing.append(f"{ch!r} in {t!r} not in Poppins")
    return {"pass": not missing, "missing": missing}


def text_w(s: str, size: int, script: str = "latin") -> float:
    from PIL import ImageFont
    path, idx, _ = FONTS[script]
    font = ImageFont.truetype(str(path), size, index=idx, layout_engine=ImageFont.Layout.RAQM
                              if script not in ("latin", "cyrillic") else ImageFont.Layout.BASIC)
    return font.getlength(s)


def fit(s: str, maxw: float, start: int, lo: int = 40, script: str = "latin") -> int:
    size = start
    while size > lo and text_w(s, size, script) > maxw:
        size -= 2
    return size


def ink(s: str, size: int, script: str) -> tuple[int, int]:
    """Ink top/bottom relative to the baseline (negative = above)."""
    from PIL import ImageFont
    path, idx, _ = FONTS[script]
    font = ImageFont.truetype(str(path), size, index=idx, layout_engine=ImageFont.Layout.RAQM
                              if script not in ("latin", "cyrillic") else ImageFont.Layout.BASIC)
    b = font.getbbox(s, anchor="ls")
    return b[1], b[3]


def fit_native(s: str, maxw: float, start: int, script: str) -> tuple[int, int]:
    """(size, baseline offset in the card): ink centred in NATIVE_BOX, fits it even at the pop scale."""
    size = fit(s, maxw, start, 60, script)
    box = NATIVE_BOX[1] - NATIVE_BOX[0]
    while size > 60 and (lambda t: (t[1] - t[0]) * POP_MAX)(ink(s, size, script)) > box - 8:
        size -= 2
    t, b = ink(s, size, script)
    return size, int(round(sum(NATIVE_BOX) / 2 - (t + b) / 2))


# Intro card (Chant.tsx): the word's baseline sits INTRO_BASE below the card top, the yellow pill starts at INTRO_PILL.
# Its ink must end INTRO_GAP above the pill and start below INTRO_TOP (inside the card's 12 px border).
INTRO_BASE, INTRO_PILL, INTRO_GAP, INTRO_TOP = 210, 262, 8, 36


def fit_intro(s: str, maxw: float, start: int, lo: int = 80, script: str = "latin") -> tuple[int, int]:
    """(size, baseline offset in the card) for the big intro-card word. Run 49710660148: the Hindi 'कद्दू' at 160 px put
    its ू matra 64 px under the baseline, into the 'Guess the language?' pill 52 px below (Arabic 'خوخ' reaches 63 px).
    The baseline moves up just enough for the deepest descender and the size only shrinks when the ink cannot fit
    between the card top and the pill; Latin words keep 210."""
    size = fit(s, maxw, start, lo, script)
    while True:
        t, b = ink(s, size, script)
        base = min(INTRO_BASE, INTRO_PILL - INTRO_GAP - b)
        if base + t >= INTRO_TOP or size <= lo:
            return size, base
        size -= 2


def intro_ink_errors(s: str, size: int, base: int, script: str = "latin") -> list[str]:
    t, b = ink(s, size, script)
    errs = []
    if base + b > INTRO_PILL - INTRO_GAP:
        errs.append(f"'{s}' at {size}px reaches {base + b - INTRO_PILL:+d}px into the pill under it")
    if base + t < INTRO_TOP:
        errs.append(f"'{s}' at {size}px rises {INTRO_TOP - base - t}px into the card's top border")
    return errs


# ---------------- voices on the beat ----------------
def synth(text: str, spec: dict, cache: Path) -> np.ndarray:
    key = hashlib.sha256(json.dumps([text, spec, "v1"], ensure_ascii=False).encode()).hexdigest()[:16]
    wav = cache / f"{key}.wav"
    if not wav.exists() and spec.get("backend") == "qwen-ru":
        sys.path.insert(0, str(LAB / "kit"))
        import voice_ru
        raw = cache / f"{key}.raw.wav"
        try:
            voice_ru.say(text, {"ref": spec["voice"]}, raw)
        except voice_ru.MisheardWord as e:
            raise SystemExit(str(e)) from None   # daily.py drops this word and tries the next one
        sh(["ffmpeg", "-y", "-v", "error", "-i", raw, "-ac", "1", "-ar", SR, wav])
        raw.unlink()
    if not wav.exists():
        from pipeline.words_tts import synth_one  # reuse the channel's multilingual TTS
        mp3 = cache / f"{key}.mp3"
        synth_one(text, spec, mp3)
        sh(["ffmpeg", "-y", "-v", "error", "-i", mp3, "-ac", "1", "-ar", SR, wav])
        mp3.unlink()
    a, _ = sf.read(wav, dtype="float32")
    return a


def rms_env(a: np.ndarray, win: float = 0.005) -> np.ndarray:
    n = max(1, int(win * SR))
    m = len(a) // n
    return np.sqrt((a[: m * n].reshape(m, n) ** 2).mean(1)) if m else np.zeros(1)


def onset_s(a: np.ndarray, rel: float = 0.1) -> float:
    e = rms_env(a)
    th = rel * e.max()
    i = int(np.argmax(e > th))
    return i * 0.005


def trim(a: np.ndarray, off_rel: float = 0.04) -> np.ndarray:
    e = rms_env(a)
    th_on, th_off = 0.1 * e.max(), off_rel * e.max()
    on = int(np.argmax(e > th_on))
    off = len(e) - int(np.argmax(e[::-1] > th_off))
    s0 = max(0, on * 120 - int(0.015 * SR))
    s1 = min(len(a), off * 120 + int(0.05 * SR))
    b = a[s0:s1].copy()
    fade = int(0.008 * SR)
    b[:fade] *= np.linspace(0, 1, fade)
    b[-fade:] *= np.linspace(1, 0, fade)
    return b


VOICE_RMS = 0.15   # every spoken clip (all 10 languages and the English narrator) is matched to this active level


def level(a: np.ndarray) -> np.ndarray:
    """Match a clip's speech level (RMS of its active part) to VOICE_RMS, so no quieter voice (Piper, a soft Kokoro
    voice, a short English word) lets the beat sit close to it; boost at most 12 dB, peaks never above 0.95."""
    e = rms_env(a)
    act = e[e > 0.1 * e.max()] if e.max() > 0 else e
    r = float(np.sqrt((act ** 2).mean())) if len(act) else 0.0
    if r <= 1e-6:
        return a
    g = min(VOICE_RMS / r, 4.0, 0.95 / (float(np.abs(a).max()) + 1e-9))
    return (a * g).astype(np.float32)


def stretch(a: np.ndarray, factor: float, cache: Path) -> np.ndarray:
    src, dst = cache / "_st_in.wav", cache / "_st_out.wav"
    sf.write(src, a, SR)
    sh(["ffmpeg", "-y", "-v", "error", "-i", src, "-af", f"atempo={factor:.4f}", "-ar", SR, dst])
    b, _ = sf.read(dst, dtype="float32")
    return b


VARIANTS = ("classic", "guess3")
GUESS_END_QUESTION = "How many did you get?"


def structure(data: dict) -> dict:
    """Beat layout of a chant Short. classic = the production format (unchanged); guess3 = the A/B variant."""
    if data.get("variant") == "guess3":
        return {"variant": "guess3", "n": 3, "beats": 16, "bar0": 0, "round": 12, "drop": (10, 11), "roll": 15,
                "outro": 15, "fast_to": 15, "thumb": 8, "chip": "GUESS THE LANGUAGE", "seconds": (11, 14)}
    return {"variant": "classic", "n": 5, "beats": BEATS, "bar0": 4, "round": 24, "drop": DROP, "roll": 29,
            "outro": 30, "fast_to": 29, "thumb": 18, "chip": "1 WORD · 5 LANGUAGES", "seconds": (20, 26)}


def plan(data: dict) -> list[dict]:
    if data.get("variant") == "guess3":
        return plan_guess(data)
    w = data["word"].capitalize()
    ev = [{"beat": 0, "who": "A", "kind": "en", "text": w, "spec": NARRATOR},
          {"beat": 2, "who": "A", "kind": "en", "text": "Five", "spec": NARRATOR},
          {"beat": 3, "who": "A", "kind": "en", "text": "ways", "spec": NARRATOR}]
    for i, lg in enumerate(data["languages"]):
        b = 4 + 4 * i
        sp = "B" if i % 2 == 0 else "A"  # who teaches the native word alternates each bar
        ec = "A" if sp == "B" else "B"   # the other one announces the language and repeats after
        ev.append({"beat": b, "who": ec, "kind": "name", "li": i, "text": lg["name"], "spec": NARRATOR_B if ec == "B" else NARRATOR})
        ev.append({"beat": b + 2, "who": sp, "kind": "native", "li": i, "text": lg["tts_text"], "spec": (VOICES_B if sp == "B" else VOICES)[lg["code"]]})
        ev.append({"beat": b + 3, "who": ec, "kind": "echo", "li": i, "text": lg["tts_text"], "spec": (VOICES_B if ec == "B" else VOICES)[lg["code"]]})
    for i, lg in enumerate(data["languages"]):
        ev.append({"beat": 24 + i, "who": "B" if i % 2 == 0 else "A", "kind": "fast", "li": i,
                   "text": lg["tts_text"], "spec": (VOICES_B if i % 2 == 0 else VOICES)[lg["code"]]})
    return ev


def plan_guess(data: dict) -> list[dict]:
    """guess3: the native word is the first sound (0.1 s), heard twice before its language is named."""
    ev = []
    for i, lg in enumerate(data["languages"]):
        b = 4 * i
        sp = "B" if i % 2 == 0 else "A"
        ec = "A" if sp == "B" else "B"
        ev.append({"beat": b, "who": sp, "kind": "native", "li": i, "text": lg["tts_text"], "spec": (VOICES_B if sp == "B" else VOICES)[lg["code"]]})
        ev.append({"beat": b + 1, "who": ec, "kind": "echo", "li": i, "text": lg["tts_text"], "spec": (VOICES_B if ec == "B" else VOICES)[lg["code"]]})
        ev.append({"beat": b + 2, "who": ec, "kind": "name", "li": i, "text": lg["name"], "spec": NARRATOR_B if ec == "B" else NARRATOR})
    for i, lg in enumerate(data["languages"]):
        ev.append({"beat": 12 + i, "who": "B" if i % 2 == 0 else "A", "kind": "fast", "li": i,
                   "text": lg["tts_text"], "spec": (VOICES_B if i % 2 == 0 else VOICES)[lg["code"]]})
    ev.append({"beat": 15, "who": "A", "kind": "en", "text": data["word"].capitalize(), "spec": NARRATOR})
    return ev


def build_audio(data: dict, out: Path) -> dict:
    import song   # opt-in sung version (lab/chant/song.py, off by default); None = build the chant exactly as before
    if song.wanted(data) and (sung := song.build(data, out, sys.modules[__name__])) is not None:
        return sung
    bpm = float(data["bpm"])
    bl = 60.0 / bpm
    S = structure(data)
    T = S["beats"] * bl
    beat_t = [OFFSET + k * bl for k in range(S["beats"])]
    ev = plan(data)
    cache = out / "voice_cache"
    cache.mkdir(exist_ok=True)
    n = int(round(T * SR))
    stems = {"A": np.zeros(n, np.float32), "B": np.zeros(n, np.float32)}
    placed = []
    for j, e in enumerate(ev):
        raw = synth(e["text"], e["spec"], cache)
        clip = trim(raw)
        nxt = ev[j + 1]["beat"] if j + 1 < len(ev) else S["beats"]  # last word must end before loop point
        slot = (nxt - e["beat"]) * bl - 0.01  # ends 10 ms before the next word's pre-roll
        if j + 1 == len(ev):
            slot = min(slot, T - beat_t[e["beat"]] - 0.02)
        dur = len(clip) / SR
        factor = 1.0
        tail = 0.04
        for t_rel in (0.08, 0.15):  # cut the quiet vowel decay (below 8-15% of peak) before stretching
            if dur <= slot:
                break
            tail = t_rel
            clip = trim(raw, tail)
            dur = len(clip) / SR
        if dur > slot:
            factor = dur / slot
            if factor > MAX_STRETCH:
                raise SystemExit(f"'{e['text']}' is {dur:.2f}s for a {slot:.2f}s slot (needs {factor:.2f}x > {MAX_STRETCH})")
            clip = stretch(clip, factor, cache)
        clip = level(clip)
        on = onset_s(clip)
        start = int(round((beat_t[e["beat"]] - on) * SR))
        end = min(n, start + len(clip))
        stems[e["who"]][start:end] += clip[: end - start] * 0.95
        placed.append({**{k: v for k, v in e.items() if k != "spec"}, "voice": e["spec"]["voice"],
                       "beat_s": round(beat_t[e["beat"]], 4), "dur": round(len(clip) / SR, 3),
                       "stretch": round(factor, 3), "tail_cut_rel": tail})
    voice = stems["A"] + stems["B"]
    # measured, independent of placement: onset of each word in the final voice track
    errs = []
    for p in placed:
        bt = p["beat_s"]
        a0, a1 = int((bt - 0.15) * SR), int((bt + p["dur"]) * SR)
        seg = voice[max(0, a0):a1]
        e = rms_env(seg)
        th = 0.1 * e.max()
        rises = [i for i in range(1, len(e)) if e[i - 1] <= th < e[i]] or [0]
        i = min(rises, key=lambda r: abs(max(0, a0) / SR + r * 0.005 - bt))  # rising edge nearest the beat
        on = max(0, a0) / SR + i * 0.005
        p["onset_s"] = round(on, 4)
        p["err_ms"] = round((on - bt) * 1000, 1)
        errs.append(abs(p["err_ms"]))
    sf.write(out / "voice_stem.wav", voice, SR)
    music = beat_track(bpm, T, data)
    ln = audio.mix(voice, music, T, out / "mix.wav", duck_db=8.0)
    frames = int(round(T * FPS))
    mouth = {}
    for who, st in stems.items():
        per = SR // FPS
        e = np.sqrt((st[: frames * per].reshape(frames, per) ** 2).mean(1))
        e = np.clip(e / (np.percentile(e[e > 1e-4], 90) + 1e-9), 0, 1) if (e > 1e-4).any() else e
        mouth[who] = [round(float(x), 2) for x in e]
    speak = {}
    for who in ("A", "B"):
        s = np.zeros(frames)
        for p in placed:
            if p["who"] != who:
                continue
            f0, f1 = int(p["beat_s"] * FPS), int((p["beat_s"] + p["dur"]) * FPS)
            for f in range(max(0, f0 - 2), min(frames, f1 + 6)):
                s[f] = 1.0 if f0 <= f <= f1 else 0.5
        speak[who] = [round(float(x), 2) for x in s]
    gest = {}
    for who in ("A", "B"):  # 1 = native word (arm up), 2 = other words (arms open); ramps in/out
        g = np.zeros(frames)
        for p in placed:
            if p["who"] != who:
                continue
            val = 1.0 if p["kind"] in ("native", "fast", "echo") else 2.0
            f0, f1 = int(p["beat_s"] * FPS), int((p["beat_s"] + p["dur"]) * FPS)
            for f in range(max(0, f0 - 3), min(frames, f1 + 8)):
                g[f] = val
        gest[who] = [round(float(x), 1) for x in g]
    stats = {"bpm": bpm, "seconds": round(T, 3), "frames": frames, "lufs": ln["I"], "true_peak": ln["TP"],
             "first_word_s": placed[0]["onset_s"], "max_align_err_ms": round(max(errs), 1),
             "max_stretch": max(p["stretch"] for p in placed), "words": placed}
    (out / "audio_stats.json").write_text(json.dumps(stats, indent=1, ensure_ascii=False))
    props = make_props(data, frames, bpm, beat_t, placed, mouth, speak, gest)
    (out / "props.json").write_text(json.dumps(props, ensure_ascii=False))
    print(json.dumps({k: v for k, v in stats.items() if k != "words"}, indent=1))
    return stats


# ---------------- beat (made in code, loops seamlessly) ----------------
DROP = (22, 23)  # drums and bass drop out under the last native + echo, then the roundup lands


def beat_track(bpm: float, T: float, data: dict) -> np.ndarray:
    R = audio.RATE
    n = int(round(T * R))
    buf = np.zeros(n + R * 3, np.float32)
    bl = 60.0 / bpm
    S = structure(data)
    rnd, roll0, nb = S["round"], S["roll"], S["beats"]
    lang_bars = range(S["bar0"] // 4, S["bar0"] // 4 + S["n"])
    chime_pos = 1 if S["variant"] == "classic" else 3   # guess3: pos 1 is the echo; the chime marks the turn instead
    rng = np.random.default_rng(7)

    def add(t, x, g):
        i = int(round(t * R))
        if i < 0:
            x, i = x[-i:], 0
        buf[i:i + len(x)] += (x * g).astype(np.float32)

    def env(t, att, dec):
        return np.minimum(1, t / att) * np.exp(-t * dec)

    def kick():  # soft, round: low sweep, no click
        t = np.arange(int(0.4 * R)) / R
        f = 48 + 52 * np.exp(-t * 22)
        return np.tanh(1.4 * np.sin(2 * np.pi * np.cumsum(f) / R)) * env(t, 0.004, 7)

    def tom(f0):
        t = np.arange(int(0.25 * R)) / R
        f = f0 * (1 + 0.5 * np.exp(-t * 30))
        return np.sin(2 * np.pi * np.cumsum(f) / R) * env(t, 0.002, 14)

    def clap():
        t = np.arange(int(0.2 * R)) / R
        x = np.convolve(rng.standard_normal(len(t)), [0.5, 0, -0.5], "same")
        bursts = sum(np.exp(-((t - d) * 260) ** 2) for d in (0.0, 0.011, 0.022))
        return x * (0.6 * np.exp(-t * 24) + 0.5 * bursts) * 0.45

    def shaker(acc):
        t = np.arange(int(0.07 * R)) / R
        x = np.diff(np.diff(rng.standard_normal(len(t) + 2)))
        return x * np.minimum(1, t / 0.012) * np.exp(-t * 60) * (0.22 if acc else 0.13)

    def bass(freq, dur):
        t = np.arange(int(dur * R)) / R
        x = np.sin(2 * np.pi * freq * t) + 0.28 * np.sin(4 * np.pi * freq * t) + 0.08 * np.sin(6 * np.pi * freq * t)
        e = np.minimum(1, t / 0.006) * np.exp(-t * 2.2)
        e[-int(0.02 * R):] *= np.linspace(1, 0, int(0.02 * R))
        return x * e

    def pluck(freq, dur):  # warm plucked string: harmonics decay faster the higher they are
        t = np.arange(int(dur * R)) / R
        x = sum(np.sin(2 * np.pi * freq * m * t) * np.exp(-t * (4 + 3 * m)) / m for m in (1, 2, 3, 4))
        return x * np.minimum(1, t / 0.002)

    def pad(freqs, dur):
        t = np.arange(int(dur * R)) / R
        x = sum(np.sin(2 * np.pi * fq * d * t) for fq in freqs for d in (0.997, 1.003))
        e = np.minimum(1, t / 0.4) * np.minimum(1, (dur - t) / 0.4)
        return x * e

    roots = [110.0, 87.31, 130.81, 98.0]  # Am F C G, one chord per bar
    chords = {110.0: [220, 261.63, 329.63], 87.31: [174.61, 220, 261.63],
              130.81: [261.63, 329.63, 392.0], 98.0: [196.0, 246.94, 293.66]}
    fifth = 1.4983
    for k in range(nb):
        t = OFFSET + k * bl
        bar, pos = divmod(k, 4)
        r = roots[bar % 4]
        drop = k in S["drop"]
        roll = k >= roll0
        if pos == 0:
            add(t, pad(chords[r], 4 * bl), 0.018)
        if not drop:
            if pos in (0, 2) or rnd <= k < roll0:
                add(t, kick(), 0.75)
            if pos in (1, 3) and not roll:
                add(t, clap(), 0.5)
            for h in range(4):  # shaker in 16ths, accent on the off-beat 8th
                add(t + h * bl / 4, shaker(h == 2), 1.0)
            line = [r, r, r * fifth, r * 2][pos]  # bass line: root, root, fifth, octave
            add(t, bass(line / 2 if pos < 2 else line / 2, bl * 0.48), 0.5)
            if pos == 3:
                add(t + bl / 2, bass(r * fifth / 2, bl * 0.45), 0.4)
        # plucked chords on the off-beats (quietly through the drop too)
        for i, fq in enumerate(chords[r]):
            add(t + bl / 2 + i * 0.018, pluck(fq * 2, bl * 1.4), 0.05 if not drop else 0.035)
        if pos == chime_pos and bar in lang_bars:  # the picture beat: chime
            add(t, audio.chime(), 0.25)
        if bar % 2 == 1 and pos == 3 and not drop and bar < rnd // 4:  # small tom fill every 2 bars (classic: bars 1, 3, 5)
            add(t + bl / 2, tom(150), 0.35)
            add(t + 3 * bl / 4, tom(115), 0.35)
        if k == rnd:
            add(t, audio.sweep(0.5, up=False) if hasattr(audio, "sweep") else tom(90), 0.15)
        if roll:  # soft snare roll into the loop point
            for s in range(4):
                add(t + s * bl / 4, clap(), 0.12 + 0.05 * s + 0.06 * (k - roll0))
    if hasattr(audio, "sweep"):  # riser through the drop into the roundup
        sw = audio.sweep(1.4 * bl, up=True)
        add(OFFSET + rnd * bl - len(sw) / R, sw, 0.3)
    tail = buf[n:]
    buf[: len(tail)] += tail  # wrap past T into the start: the loop has no seam
    out = buf[:n]
    return out / (np.abs(out).max() + 1e-9) * 0.16  # r2: 6 dB under r1 so voices sit >= 8 dB above the beat


# ---------------- props + layout ----------------
def make_props(data, frames, bpm, beat_t, placed, mouth, speak, gest) -> dict:
    bf = [int(round(t * FPS)) for t in beat_t]
    langs = []
    inner = L["card"]["w"] - 140
    scene_of = assign_scenes([lg["code"] for lg in data["languages"]])
    for i, lg in enumerate(data["languages"]):
        sc = font_for(lg)
        start = 200 if sc in ("latin", "cyrillic") else 190
        langs.append({"code": lg["code"], "name": lg["name"], "native": lg["native"], "guide": lg["guide"],
                      "color": COLORS[lg["code"]], "font": FONTS[sc][2], "scene": scene_of[lg["code"]],
                      "nativeSize": fit_native(lg["native"], inner / POP_MAX, start, sc)[0],
                      "nativeBase": fit_native(lg["native"], inner / POP_MAX, start, sc)[1],
                      "guideSize": fit(lg["guide"], inner - 60, 64, 36),
                      "nameSize": fit(lg["name"].upper(), 440, 54, 30),
                      "rowNativeSize": fit(lg["native"], 430, 68, 30, sc),
                      "rowNameSize": fit(lg["name"].upper(), 300, 40, 24)})
        ns = langs[-1]["nameSize"]   # the name pill is measured here (not guessed in the TSX) so the word label can avoid it
        langs[-1]["chipW"] = round(min(480, text_w(lg["name"].upper(), ns) + 90), 1)
    hook = data["hook"]
    if hook.lower().startswith(data["word"].lower() + " "):
        ha, hb = hook[: len(data["word"])].upper(), hook[len(data["word"]) + 1:]
    else:
        ha, hb = data["word"].upper(), hook
    S = structure(data)
    n, rnd = S["n"], S["round"]
    guess = S["variant"] == "guess3"
    if guess:
        # frame 0: the first native word, huge, over "Guess the language?" (the quiz). The closing card is the same
        # layout with the English word, so the last frame flows back into frame 0. Language cards show a "?" name
        # pill until the name is said.
        lg0, sc0 = data["languages"][0], font_for(data["languages"][0])
        ha, hb = data["word"].upper(), "Guess the language?"
        size0, base0 = fit_intro(lg0["native"], L["card"]["w"] - 120, 160, 80, sc0)   # descenders clear the pill
        cards = [{"f": 0, "kind": "intro", "li": 0, "pop": False, "showNative": 0, "echo": 0, "text": lg0["native"],
                  "font": FONTS[sc0][2], "size": size0, "base": base0}]
        for i in range(n):
            b = 4 * i
            cards.append({"f": bf[b + 1] if i == 0 else bf[b], "kind": "lang", "li": i, "pop": True, "showNative": bf[b],
                          "echo": bf[b + 1], "reveal": bf[b + 2]})
    else:
        cards = [{"f": 0, "kind": "intro", "li": 0, "pop": False, "showNative": 0, "echo": 0}]
        for i in range(n):
            b = 4 + 4 * i
            cards.append({"f": bf[b], "kind": "lang", "li": i, "pop": True, "showNative": bf[b + 2], "echo": bf[b + 3]})
    cards.append({"f": bf[rnd], "kind": "round", "li": 0, "pop": True, "showNative": bf[rnd], "echo": 0})
    closing = {"f": bf[S["outro"]], "kind": "intro", "li": 0, "pop": True, "showNative": 0, "echo": 0}
    if guess:   # growth round 2026-12-17: the last card asks for the viewer's score (a comment), then loops to the quiz
        q = GUESS_END_QUESTION
        closing.update({"sub": q, "subSize": fit(q, L["card"]["w"] - 200, 72, 40)})
    cards.append(closing)
    first = scene_of[data["languages"][0]["code"]]
    lead = 14 if guess else 6   # guess3 speaks the native word on the bar's first beat: its scene is complete by then
    scenes = [{"f": 0, "scene": first if guess else "base"}] + \
        [{"f": bf[S["bar0"] + 4 * i] - lead, "scene": scene_of[lg["code"]]} for i, lg in enumerate(data["languages"]) if not (guess and i == 0)] + \
        [{"f": bf[rnd] - 6, "scene": "base"}] + ([{"f": bf[S["outro"]] - lead, "scene": first}] if guess else [])   # guess3: the loop returns to scene 1
    hits = [{"f": int(round(p["beat_s"] * FPS)), "li": p["li"]} for p in placed if p["kind"] in ("native", "echo", "fast")]
    thumb = bf[S["thumb"]] + 10 if guess else bf[4 + 4 * 3 + 2] + 10  # classic: 4th card, native shown
    word = data["word"].upper()
    import endcard   # lab/kit/endcard.py
    endcard.install_assets()
    # growth sprint A: compact card for <= 0.5 s right before the closing intro card (classic); guess3 has none, its
    # last beat is the English word that loops straight back into the first native word
    ec = None if guess else endcard.layout(
        "tentongues", endcard.clean_question(data.get("end_question", "")) or endcard.default_question("tentongues"),
        bf[S["outro"]] - int(endcard.COMPACT_SECONDS * FPS), bf[S["outro"]], endcard.CHANT_COMPACT_BOX, compact=True)
    return {"endcard": ec, "frames": frames, "thumbFrame": thumb, "word": data["word"], "wordUpper": word,
            "wordSize": fit(word, word_room(langs), 46, 22), "hookA": ha, "hookB": hb,
            "hookSizeA": fit(ha, L["card"]["w"] - 120, 200, 80), "hookSizeB": fit(hb, L["card"]["w"] - 200, 72, 40),
            "chip": S["chip"], "guess": guess, "rollBeat": S["roll"], "langs": langs, "beats": bf, "beatLen": int(round(60 / bpm * FPS)),
            "cards": cards, "scenes": scenes, "hits": hits, "roundBeats": [bf[rnd + i] for i in range(n)],
            "mouthA": mouth["A"], "mouthB": mouth["B"], "speakA": speak["A"], "speakB": speak["B"],
            "gestA": gest["A"], "gestB": gest["B"],
            "picture": data["picture"], "fastFrom": bf[rnd], "fastTo": bf[S["fast_to"]] + (0 if guess else 18), "L": L}


def word_room(langs) -> float:
    """Width for the small English word label at the card's top left: it ends 16 px before the widest name pill."""
    pill_left = min(L["card"]["x"] + L["card"]["w"] / 2 - lg["chipW"] / 2 for lg in langs)
    return min(250, pill_left - 16 - (L["card"]["x"] + 48))


def overlaps(a, b, pad=0):
    return not (a["x"] + a["w"] + pad <= b["x"] or b["x"] + b["w"] + pad <= a["x"] or
                a["y"] + a["h"] + pad <= b["y"] or b["y"] + b["h"] + pad <= a["y"])


def layout_checks(props) -> dict:
    # text rects (card scales up to 1.012 on the beat, pop overshoot shrinks then grows -> pad 12)
    text = {"chip": L["chip"], "card": L["card"], "pips": L["pips"]}
    # art rects incl. bob/zoom margins (characters ~ x +-160, head top 830 units above feet incl. hat pompom)
    art = {"picture": {"x": L["pic"]["x"] - 20, "y": L["pic"]["y"] - 30, "w": L["pic"]["w"] + 40, "h": L["pic"]["h"] + 60}}
    for k in ("charA", "charB"):
        c = L[k]
        art[k] = {"x": c["x"] - 160 * c["s"], "y": c["y"] - 880 * c["s"], "w": 320 * c["s"], "h": 890 * c["s"]}
    bad = [f"{t} x {a}" for t in text for a in art if overlaps(text[t], art[a], 12)]
    bad += [f"{a} x {b}" for a in text for b in text if a < b and overlaps(text[a], text[b], 8)]
    # arms: the raised (outer) arm stays away from the picture; the pointing (inner) hand stays below it
    import math
    P, c = L["pic"], L["charA"]
    pic_left = P["x"] + P["w"] / 2 - 0.45 * P["w"] * 1.14
    pic_bottom = P["y"] + P["h"] / 2 + 0.475 * P["h"] * 1.14 + 10
    sway = math.sin(math.radians(2.5))
    ear = c["x"] + c["s"] * 144 + 690 * c["s"] * sway
    r = math.radians(40)
    hand_x = c["x"] + c["s"] * (100 + 250 * math.sin(r) + 33)
    hand_top = c["y"] - c["s"] * (520 - 250 * math.cos(r) + 33 + 22)
    if hand_x > pic_left and hand_top < pic_bottom:
        bad.append("pointing hand x picture")
    if ear > pic_left + 14:  # tilt and pop never peak together; a graze of the ear at most
        bad.append("head x picture")
    # safe area: text y 120..1440, x 60..1020 (top band; nothing textual near the right-side buttons below y 900)
    unsafe = [t for t, r in text.items() if r["x"] < 60 or r["x"] + r["w"] > 1020 or r["y"] < 120 or r["y"] + r["h"] > 1440 or
              (r["y"] + r["h"] > 900 and r["x"] + r["w"] > 888)]
    # scene share: art from the top of the picture glow to the frame bottom
    scene_top = min(r["y"] for r in art.values())
    share = (1920 - scene_top) / 1920
    fits = []
    for lg in props["langs"]:
        sc = font_for(lg)
        if text_w(lg["native"], lg["nativeSize"], sc) > L["card"]["w"] - 140:
            fits.append(lg["code"] + " native")
        t, b = ink(lg["native"], lg["nativeSize"], sc)
        mid, half = sum(NATIVE_BOX) / 2, (b - t) / 2 * POP_MAX
        if mid - half < NATIVE_BOX[0] or mid + half > NATIVE_BOX[1] or abs((t + b) / 2 + lg["nativeBase"] - mid) > 1.5:
            fits.append(lg["code"] + " native touches chip or guide")
        if text_w(lg["guide"], lg["guideSize"]) > L["card"]["w"] - 200:
            fits.append(lg["code"] + " guide")
        if text_w(lg["native"], lg["rowNativeSize"], sc) > 430 or text_w(lg["name"].upper(), lg["rowNameSize"]) > 300:
            fits.append(lg["code"] + " roundup row")
    if text_w(props["wordUpper"], props["wordSize"]) > word_room(props["langs"]):
        fits.append("word label touches a language name pill")
    for cd in props["cards"]:   # guess3 opening card: the first native word, drawn huge in its own script
        if cd.get("text") and text_w(cd["text"], cd["size"], font_for(props["langs"][cd["li"]])) > L["card"]["w"] - 120:
            fits.append("opening native word too wide for the card")
        if cd.get("kind") == "intro":   # the intro word must clear the pill under it and the card's top border
            s, size, sc = (cd["text"], cd["size"], font_for(props["langs"][cd["li"]])) if cd.get("text") else \
                (props["hookA"], props["hookSizeA"], "latin")
            fits += intro_ink_errors(s, size, cd.get("base", INTRO_BASE), sc)
    if props.get("guess") and (text_w(props["hookA"], props["hookSizeA"]) > L["card"]["w"] - 120 or
                               text_w(props["hookB"], props["hookSizeB"]) > L["card"]["w"] - 200):
        fits.append("hook text too wide for the card")
    return {"overlaps": bad, "unsafe_text": unsafe, "scene_share": round(share, 3), "text_overflow": fits,
            "pass": not bad and not unsafe and not fits and 0.55 <= share <= 0.65}


# ---------------- render ----------------
def stills(out: Path, frames: list[int], scale=0.5) -> list[Path]:
    npx = node_path()
    st = out / "st"
    st.mkdir(exist_ok=True)
    res = []
    for fr in frames:
        p = st / f"f{fr:04d}.png"
        sh([npx, "remotion", "still", "src/Root.tsx", "Chant", p, f"--props={out / 'props.json'}", f"--frame={fr}",
            f"--scale={scale}", "--log=error", "--overwrite"], cwd=MOTION)
        res.append(p)
    return res


def video(data: dict, out: Path, conc: int = min(6, os.cpu_count() or 2)) -> dict:
    if "voice_ru" in sys.modules:
        sys.modules["voice_ru"].close()   # its models hold about 8 GB
    npx = node_path()
    props = json.loads((out / "props.json").read_text())
    n = props["frames"]
    silent = out / "silent.mp4"
    sh([npx, "remotion", "render", "src/Root.tsx", "Chant", silent, f"--props={out / 'props.json'}",
        f"--frames=0-{n - 1}", f"--concurrency={conc}", "--codec=h264", "--crf=16", "--pixel-format=yuv420p",
        "--log=error", "--overwrite"], cwd=MOTION)
    final = out / "final.mp4"
    sh(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", out / "mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", final])
    sh([npx, "remotion", "still", "src/Root.tsx", "Chant", out / "frame0.png", f"--props={out / 'props.json'}",
        "--frame=0", "--log=error", "--overwrite"], cwd=MOTION)
    sh([npx, "remotion", "still", "src/Root.tsx", "Chant", out / "cover.png", f"--props={out / 'props.json'}",
        f"--frame={props['thumbFrame']}", "--scale=2", "--log=error", "--overwrite"], cwd=MOTION)
    font = REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf"
    sh(["ffmpeg", "-y", "-v", "error", "-i", final, "-vf",
        f"fps=1,scale=270:-1,drawtext=fontfile={font}:text='%{{pts\\:hms}}':x=8:y=8:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6,tile=6x4",
        "-frames:v", "1", "-q:v", "3", out / "sheet.jpg"])
    return checks(data, out)


def frame_png(video_path: Path, idx: int, dst: Path) -> np.ndarray:
    sh(["ffmpeg", "-y", "-v", "error", "-i", video_path, "-vf", f"select=eq(n\\,{idx}),scale=270:480", "-frames:v", "1", dst])
    from PIL import Image
    return np.asarray(Image.open(dst).convert("RGB"), dtype=np.float32)


SEAM_MAX = 12   # mean |frame 0 - last frame| on 0-255 (classic measures ~2.2)


def loop_seam(a: np.ndarray, b: np.ndarray, guess: bool) -> dict:
    """Last frame vs frame 0 (same scale). guess3 changes the card's words at the loop on purpose (English answer +
    'How many did you get?' -> next native word + 'Guess the language?'), so its seam is measured with the card's
    inside (within the 12 px border) taken from frame 0: scene, characters, chip, pips and card frame must still flow.
    Run 50003762273 (judge 93) failed at 12.02, 6.8 of it the two words ('galleta' vs 'COOKIE'); guess3 seams were
    7.9-10.8 before, so the word lengths alone decided pass or fail."""
    full = float(np.abs(a - b).mean())
    res = {"mean_abs_diff_0_255": round(full, 2)}
    if guess:
        k = a.shape[1] / 1080   # frame_png scales 1080x1920 down
        cd, inset = L["card"], 18
        y0, y1 = int((cd["y"] + inset) * k), int(np.ceil((cd["y"] + cd["h"] - inset) * k))
        x0, x1 = int((cd["x"] + inset) * k), int(np.ceil((cd["x"] + cd["w"] - inset) * k))
        b = b.copy()
        b[y0:y1, x0:x1] = a[y0:y1, x0:x1]
        res.update({"measured": "outside the card's words (guess3)", "mean_abs_diff_0_255": round(float(np.abs(a - b).mean()), 2),
                    "with_card_words": round(full, 2)})
    res["pass"] = res["mean_abs_diff_0_255"] < SEAM_MAX
    return res


def checks(data: dict, out: Path) -> dict:
    stats = json.loads((out / "audio_stats.json").read_text())
    props = json.loads((out / "props.json").read_text())
    final = out / "final.mp4"
    c: dict = {}
    pr = json.loads(sh(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", final]))
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    dur = float(pr["format"]["duration"])
    lo, hi = stats.get("seconds_range") or structure(data)["seconds"]   # song mode brings its own range; classic 20-26 s (unchanged); guess3 11-14 s
    c["format"] = {"w": v["width"], "h": v["height"], "fps": v["r_frame_rate"], "seconds": round(dur, 2),
                   "range_s": [lo, hi], "pass": v["width"] == 1080 and v["height"] == 1920 and v["r_frame_rate"] == "30/1" and lo <= dur <= hi}
    ln = audio.loudness(final)
    c["loudness"] = {**ln, "pass": ln["I"] is not None and abs(ln["I"] + 14) <= 1.0 and ln["TP"] <= -1.0}
    c["bpm"] = {"bpm": stats["bpm"], "range": [76, 110], "pass": 76 <= stats["bpm"] <= 110}
    c["first_word"] = {"s": stats["first_word_s"], "pass": stats["first_word_s"] <= 0.2}   # hook sprint: <= 0.2 s
    # hook sprint 2026-12-17: the first card change (guess3: the quiz card turns into the first language card on beat 2)
    # lands by 1.5 s. classic opens on the hook card until beat 4 (~3 s at 80 bpm): measured, not enforced (not default)
    first_change = min([cd["f"] for cd in props["cards"] if cd["f"] > 0] + [x["f"] for x in props["scenes"] if x["f"] > 0])
    c["first_visual_change"] = {"s": round(first_change / FPS, 2), "limit_s": 1.5,
                                "pass": first_change <= 45 or not props.get("guess")}
    c["beat_alignment"] = {"max_err_ms": stats["max_align_err_ms"], "limit_ms": ALIGN_MS,
                           "method": "rising edge through 10% of the word peak (5 ms RMS) nearest the beat, measured on the summed voice stem",
                           "pass": stats["max_align_err_ms"] <= ALIGN_MS}
    c["stretch"] = {"max": stats["max_stretch"], "pass": stats["max_stretch"] <= MAX_STRETCH}
    c["glyphs"] = glyph_report(data)
    c["layout"] = layout_checks(props)
    a = frame_png(final, 0, out / "_seam0.png")
    b = frame_png(final, props["frames"] - 1, out / "_seam1.png")
    c["loop_seam"] = loop_seam(a, b, bool(props.get("guess")))
    c["schema"] = {"pass": True}
    c.update(extra_checks(stats, props, out, final, structure(data)["n"]))
    c["pass"] = all(x.get("pass") for x in c.values() if isinstance(x, dict))
    (out / "checks.json").write_text(json.dumps(c, indent=1, ensure_ascii=False))
    meta = {k: data[k] for k in ("id", "word", "hook", "title", "description", "hashtags")}
    meta["build"] = {k: v for k, v in stats.items() if k != "words"}
    (out / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    print(json.dumps(c, indent=1, ensure_ascii=False))
    return c


def extra_checks(stats, props, out, final, n: int = 5) -> dict:
    c = {}
    # 1. speakers: native speaker alternates per bar, the other one echoes, both say native words
    ws = stats["words"]
    nat = [w["who"] for w in ws if w["kind"] == "native"]
    echo = [w["who"] for w in ws if w["kind"] == "echo"]
    alt = all(nat[i] != nat[i + 1] for i in range(len(nat) - 1)) and all(a != b for a, b in zip(nat, echo))
    fast = [w["who"] for w in ws if w["kind"] == "fast"]
    c["speakers"] = {"native": nat, "echo": echo, "roundup": fast,
                     "pass": alt and len(nat) == n and len(echo) == n and {"A", "B"} <= set(nat) and {"A", "B"} <= set(fast)}
    # 2. no empty card: on each language bar's first beat (+3 frames), before the native word is spoken,
    # the card's lower band (native + guide area) has real ink, measured on the final video
    cd = L["card"]
    sc = 270 / 1080
    y0, y1, x0, x1 = [int(v * sc) for v in (cd["y"] + 130, cd["y"] + cd["h"] - 20, cd["x"] + 40, cd["x"] + cd["w"] - 40)]
    ink = []
    langcards = [c_ for c_ in props["cards"] if c_["kind"] == "lang"]
    bg = np.array([0xFF, 0xFB, 0xF2], np.float32)
    for i, cr in enumerate(langcards):
        im = frame_png(final, cr["f"] + 3, out / f"_card{i}.png")[y0:y1, x0:x1]
        ink.append(round(float((np.abs(im - bg).max(2) > 40).mean()), 3))
    c["card_not_empty_before_word"] = {"ink_fraction": ink, "min": 0.03, "pass": min(ink) >= 0.03}
    # 3. variety: sky colour (left edge strip, x 0-50 y 300-700, nothing drawn over it) when each native is spoken
    cols = []
    for i, cr in enumerate(langcards):
        im = frame_png(final, cr["showNative"], out / f"_sky{i}.png")
        cols.append(im[int(300 * sc):int(700 * sc), 0:int(50 * sc)].reshape(-1, 3).mean(0))
    dmin = min(float(np.abs(cols[a] - cols[b]).mean()) for a in range(n) for b in range(a + 1, n))
    c["scene_variety"] = {"scenes": [lg["scene"] for lg in props["langs"]], "min_pair_sky_diff_0_255": round(dmin, 1),
                          "pass": len({lg["scene"] for lg in props["langs"]}) == n and dmin >= 8}
    # 4. voices in front: voice vs ducked music RMS (same duck as audio.mix, 8 dB) inside every word window
    v48, R = sf.read(out / "voice.wav")
    m48, _ = sf.read(out / "sfx.wav")
    win = int(0.02 * R)
    rms = np.sqrt(np.convolve(v48 ** 2, np.ones(win) / win, "same"))
    rel = int(0.15 * R)
    sp = np.convolve((rms > 0.01).astype(float), np.ones(rel) / rel, "same").clip(0, 1)
    nn = min(len(v48), len(m48))
    md = m48[:nn] * (1 - (1 - 10 ** (-8 / 20)) * sp[:nn])
    ratios = []
    for w in ws:
        a0, a1 = int(w["beat_s"] * R), int((w["beat_s"] + w["dur"]) * R)
        ratios.append(20 * np.log10(np.sqrt((v48[a0:a1] ** 2).mean()) / (np.sqrt((md[a0:a1] ** 2).mean()) + 1e-9)))
    c["voice_over_music"] = {"min_db": round(float(min(ratios)), 1), "median_db": round(float(np.median(ratios)), 1),
                             "limit_db": 8, "pass": bool(min(ratios) >= 8)}
    # 5. music loops: the beat wraps its tail into the start; level at the seam is continuous
    seam = float(np.abs(m48[-int(0.01 * R):]).mean() - np.abs(m48[:int(0.01 * R)]).mean())
    c["music_seam"] = {"abs_level_step": round(abs(seam), 4), "pass": abs(seam) < 0.05}
    return c


def main():
    arg, cmd, *rest = sys.argv[1:]
    data, out = load(arg)
    if cmd in ("audio", "all"):
        build_audio(data, out)
    if cmd == "stills":
        for p in stills(out, [int(r) for r in rest]):
            print(p)
    if cmd in ("video", "all"):
        video(data, out)
    if cmd == "check":
        checks(data, out)
    if cmd == "layout":
        print(json.dumps(layout_checks(json.loads((out / "props.json").read_text())), indent=1))


if __name__ == "__main__":
    main()
