"""lab/duo/build.py: "Two Places" Ten Tongues Short. One language per video, two characters in two different places.

  python lab/duo/build.py lab/duo/hi-sample.json            # voices, beat, mix, render, contact sheet, checks.json

A (traveller, English) asks from a living room; the camera swings to B (the language's speaker) in B's own place, who
answers. 5 picture words, 4 quick ones, then both meet in B's place and sing one silly sentence made of those words.
Voices: A and B are different TTS voices, pushed further apart in pitch. Singing: the spoken clip keeps its timbre and
consonants, only its pitch contour is replaced by melody notes (WORLD vocoder, pyworld, MIT).
48 beats at 96 bpm = 30 s. No model calls, no publishing.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("chant_build", REPO / "lab" / "chant" / "build.py")
CB = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CB)
audio, sh, SR, FPS, OFFSET = CB.audio, CB.sh, CB.SR, CB.FPS, CB.OFFSET

VOICE_A = {"spec": {"backend": "kokoro", "lang": "a", "voice": "am_puck", "rate": "+6%"}, "semitones": 3.0}
BEATS, SONG0 = 48, 32
MAX_STRETCH = 1.45      # only English questions may come near it; native words are reported separately
MIN_VOICE_GAP = 4.0     # semitones between the two speaking voices


# ---------------------------------------------------------------- timeline
def plan(d: dict) -> list[dict]:
    """Every spoken clip: start beat, room in beats, who, what is on screen."""
    L, ev = d["lang"], []

    def q(b, n, w, small, text):
        ev.append({"b": b, "n": n, "who": "A", "kind": "ask", "text": text, "small": small, "big": w["en"].upper() + "?", "pic": w["pic"], "view": "A"})

    def a(b, n, w, rep=False):
        ev.append({"b": b, "n": n, "who": "B", "kind": "repeat" if rep else "answer", "text": w.get("tts", w["native"]), "small": f"{w['en']} =",
                   "big": w["roman"].upper() + "!", "native": w["native"] if w["native"].lower() != w["roman"].lower() else "", "pic": w["pic"], "view": "B"})

    for i, w in enumerate(d["words"]):
        b = 4 * i
        if i == 0:
            q(b, 3, w, f"In {L}, how do you say", f"How do you say {w['en']} in {L}?")
            a(b + 3, 1, w)
        else:
            q(b, 2, w, "How do you say", f"How do you say {w['en']}?")
            a(b + 2, 1, w)
            a(b + 3, 1, w, True)
    ev.append({"b": 20, "n": 2, "who": "A", "kind": "say", "text": "Okay, faster!", "small": "Okay...", "big": "FASTER!", "pic": "fast", "view": "A"})
    for i, w in enumerate(d["quick"]):
        q(22 + 2 * i, 0.75, w, "Quick!", f"{w['en'].capitalize()}?")
        a(22.75 + 2 * i, 1.25, w)     # comes in a little early, so the word has room to be said clearly
    chant = any(c.get("notes") is None for ln in d["song"] for c in ln["chunks"])   # tonal languages chant, never sing
    ev.append({"b": 30, "n": 2, "who": "A", "kind": "say", "text": "Now chant it!" if chant else "Now sing it!", "small": "Now...",
               "big": "CHANT IT!" if chant else "SING IT!", "pic": "", "view": "A"})
    for i, ln in enumerate(d["song"]):
        for j, c in enumerate(ln["chunks"]):
            for who in (("B",) if j == 0 else ("B", "A")):   # B leads, both sing the second half
                ev.append({"b": SONG0 + 4 * i + 2 * j, "n": 2, "who": who, "kind": "sing", "text": c.get("tts", c["native"]), "small": ln["en"],
                           "big": c["roman"].upper(), "native": "", "pic": "", "view": "both", "notes": c.get("notes"), "line": i})
    return ev


# ---------------------------------------------------------------- voices
def shift(x: np.ndarray, st: float, cache: Path) -> np.ndarray:
    """Move pitch and timbre together (a smaller or bigger character), same length."""
    if abs(st) < 0.05:
        return x
    r = 2 ** (st / 12)
    src, dst = cache / "_sh_in.wav", cache / "_sh_out.wav"
    sf.write(src, x, SR)
    sh(["ffmpeg", "-y", "-v", "error", "-i", src, "-af", f"asetrate={int(SR * r)},aresample={SR},atempo={1 / r:.5f}", "-ar", SR, dst])
    return sf.read(dst, dtype="float32")[0]


def f0_of(x: np.ndarray) -> np.ndarray:
    import pyworld as pw
    f0, _ = pw.harvest(x.astype(np.float64), SR, f0_floor=65, f0_ceil=600)
    return f0


def sing(x: np.ndarray, notes: list[int], base: float, seconds: float) -> np.ndarray:
    """Replace the pitch contour by `notes` (semitones over base), spread over the voiced energy, held to fill `seconds`."""
    import pyworld as pw
    y = np.ascontiguousarray(x.astype(np.float64))
    f0, t = pw.harvest(y, SR, f0_floor=65, f0_ceil=600)
    sp, ap = pw.cheaptrick(y, f0, t, SR), pw.d4c(y, f0, t, SR)
    k = float(np.clip(seconds / (len(x) / SR), 0.75, 1.5))
    n = max(2, int(len(f0) * k))
    src = np.linspace(0, len(f0) - 1, n)
    near = np.round(src).astype(int)
    lo, fr = np.floor(src).astype(int), (src % 1)[:, None]
    hi = np.minimum(lo + 1, len(f0) - 1)
    sp2 = np.ascontiguousarray(np.exp((1 - fr) * np.log(sp[lo] + 1e-16) + fr * np.log(sp[hi] + 1e-16)))
    ap2 = np.ascontiguousarray((1 - fr) * ap[lo] + fr * ap[hi])
    voiced = f0[near] > 0
    cum = np.cumsum(np.where(voiced, np.sqrt(sp2.sum(1)), 0))
    cum /= cum[-1] + 1e-12
    idx = np.minimum((cum * len(notes)).astype(int), len(notes) - 1)
    semi = np.array(notes, float)[idx]
    g = np.hanning(11)
    semi = np.convolve(np.pad(semi, 5, "edge"), g / g.sum(), "valid")   # 50 ms glide between notes
    tt = np.arange(n) * 0.005
    semi += 0.25 * np.sin(2 * np.pi * 5.5 * tt) * np.clip((tt - 0.25) / 0.3, 0, 1)
    out = pw.synthesize(np.where(voiced, base * 2 ** (semi / 12), 0.0), sp2, ap2, SR, 5.0)
    return out.astype(np.float32)


def fit_slot(clip, raw, slot, cache):
    dur, factor = len(clip) / SR, 1.0
    for rel in (0.08, 0.15):
        if dur <= slot:
            break
        clip = CB.trim(raw, rel)
        dur = len(clip) / SR
    if dur > slot:
        factor = dur / slot
        clip = CB.stretch(clip, factor, cache)
    return clip, factor


def build_audio(d: dict, out: Path) -> dict:
    bl = 60 / d["bpm"]
    T = BEATS * bl
    frames, n = int(round(T * FPS)), int(round(T * SR))
    cache = out / "voice_cache"
    cache.mkdir(parents=True, exist_ok=True)
    stems = {"A": np.zeros(n, np.float32), "B": np.zeros(n, np.float32)}
    ev, f0s = plan(d), {"A": [], "B": []}
    for e in list(ev):                     # a word too long for one beat is said once over two beats, never rushed
        if e["kind"] == "repeat":
            v = d["voiceB"]
            if len(CB.trim(shift(CB.synth(e["text"], v["spec"], cache), v["semitones"], cache), 0.08)) / SR > 1.1 * bl:
                next(x for x in ev if x["kind"] == "answer" and x["b"] == e["b"] - 1)["n"] = 2
                ev.remove(e)
    for e in ev:
        who, t0 = e["who"], OFFSET + e["b"] * bl
        slot = min(e["n"] * bl - 0.03, T - t0 - 0.01)
        v = (d["voiceA_sing"] if who == "A" else d["voiceB"]) if e["kind"] == "sing" else (VOICE_A if who == "A" else d["voiceB"])
        raw = shift(CB.synth(e["text"], v["spec"], cache), v["semitones"], cache)
        clip, factor = CB.trim(raw), 1.0
        if e["kind"] == "sing" and e["notes"] is None:      # chanted in the speaking voice: tones stay as spoken
            clip, factor = fit_slot(clip, raw, slot, cache)
        elif e["kind"] == "sing":
            clip = sing(clip, e["notes"], v["base"], slot)
            if len(clip) / SR > slot:
                factor = len(clip) / SR / slot
                clip = CB.stretch(clip, factor, cache)
        else:
            clip, factor = fit_slot(clip, raw, slot, cache)
            f0s[who].append(f0_of(clip))
        clip = CB.level(clip) * (0.72 if e["kind"] == "sing" and who == "A" else 0.95)
        start = max(0, int(round((t0 - CB.onset_s(clip)) * SR)))
        end = min(n, start + len(clip))
        stems[who][start:end] += clip[: end - start]
        e.update(t=round(t0, 3), dur=round(len(clip) / SR, 3), stretch=round(factor, 3))
    voice = stems["A"] + stems["B"]
    pk = float(np.abs(voice).max())
    if pk > 0.97:
        voice *= 0.97 / pk
    sf.write(out / "voice_stem.wav", voice, SR)
    ln = audio.mix(voice, beat(d, T), T, out / "mix.wav", duck_db=7.0)
    med = {w: float(np.median(np.concatenate(v)[np.concatenate(v) > 0])) for w, v in f0s.items()}
    per, mouth = SR // FPS, {}
    for w, st in stems.items():
        r = np.sqrt((st[: frames * per].reshape(frames, per) ** 2).mean(1))
        r = np.clip(r / (np.percentile(r[r > 1e-4], 85) + 1e-9), 0, 1)
        mouth[w] = [round(float(x), 2) for x in r]
    st = {"seconds": round(T, 2), "frames": frames, "lufs": ln["I"], "true_peak": ln["TP"], "voice_hz": {k: round(v, 1) for k, v in med.items()},
          "voice_gap_semitones": round(float(abs(12 * np.log2(med["A"] / med["B"]))), 1), "events": ev}
    (out / "audio_stats.json").write_text(json.dumps(st, indent=1, ensure_ascii=False))
    (out / "props.json").write_text(json.dumps(props(d, ev, frames, bl, mouth), ensure_ascii=False))
    return st


# ---------------------------------------------------------------- beat (made in code)
def beat(d: dict, T: float) -> np.ndarray:
    R = audio.RATE
    n, bl = int(round(T * R)), 60 / d["bpm"]
    buf, rng = np.zeros(n + 3 * R, np.float32), np.random.default_rng(11)

    def add(t, x, g):
        i = int(round(t * R))
        buf[i:i + len(x)] += (x * g).astype(np.float32)

    def tone(f, dur, dec, f_end=None):
        t = np.arange(int(dur * R)) / R
        fr = np.full(len(t), float(f)) if f_end is None else f_end + (f - f_end) * np.exp(-t * 28)
        return np.sin(2 * np.pi * np.cumsum(fr) / R) * np.minimum(1, t / 0.003) * np.exp(-t * dec)

    def noise(dur, dec):
        t = np.arange(int(dur * R)) / R
        return np.diff(rng.standard_normal(len(t) + 1)) * np.exp(-t * dec) * np.minimum(1, t / 0.001)

    def pluck(f, dur):
        t = np.arange(int(dur * R)) / R
        return sum(np.sin(2 * np.pi * f * m * t) * np.exp(-t * (4 + 3 * m)) / m for m in range(1, 6)) * np.minimum(1, t / 0.002)

    kick, low, slap = np.tanh(1.6 * tone(150, 0.35, 8, 48)), tone(130, 0.35, 9, 78), tone(420, 0.1, 38, 300)
    clap, hat = noise(0.16, 26), noise(0.05, 80)
    dhol = [(0, "L"), (2 / 3, "s"), (1, "s"), (5 / 3, "L"), (2, "L"), (8 / 3, "s"), (3, "s"), (11 / 3, "s")]   # swung bhangra feel
    latin = [(0, "L"), (0.75, "s"), (1, "c"), (1.5, "s"), (1.75, "L"), (2, "L"), (2.75, "s"), (3, "c"), (3.5, "L")]
    four = [(0, "L"), (1, "c"), (2, "L"), (2.5, "s"), (3, "c"), (3.5, "s")]          # pop four-on-the-floor
    maqsum = [(0, "L"), (1, "s"), (1.5, "s"), (2, "L"), (3, "s"), (3.5, "s")]    # Arabic maqsum feel
    pattern = {"dhol": dhol, "four": four, "maqsum": maqsum}.get(d["beat"], latin)
    roots = [110.0, 87.31, 130.81, 98.0]   # Am F C G, the same chords the melody notes were written for
    chords = {110.0: [220, 261.63, 329.63], 87.31: [174.61, 220, 261.63], 130.81: [261.63, 329.63, 392.0], 98.0: [196.0, 246.94, 293.66]}
    for bar in range(BEATS // 4):
        t0, r = OFFSET + bar * 4 * bl, roots[bar % 4]
        song, full = bar >= SONG0 // 4, bar >= 1
        for pos, k in pattern:
            t = t0 + pos * bl
            if bar == 7 and pos >= 2:
                continue                                   # the beat drops out before the song lands
            if k == "L":
                add(t, low, 0.6)
            elif k == "s":
                add(t, slap, 0.28)
            else:
                add(t, clap, 0.3)
        for p in range(4):
            t = t0 + p * bl
            if bar == 7 and p >= 2:
                for s in range(4):
                    add(t + s * bl / 4, clap, 0.08 + 0.03 * (4 * (p - 2) + s))
                continue
            if full or p % 2 == 0:
                add(t, kick, 0.75 if p % 2 == 0 or song else 0.35)
            add(t + bl / 2, hat, 0.12)
            if song and p % 2 == 1:
                add(t, clap, 0.4)
            add(t, np.tanh(1.5 * tone([r, r, r * 1.498, r][p] / 2, bl * 0.7, 3)), 0.32)
            for i, f in enumerate(chords[r]):
                add(t + bl / 2 + 0.012 * i, pluck(f * (2 if song else 1), bl), 0.075 if song else 0.055)
    tail = buf[n:]
    buf[: len(tail)] += tail
    x = buf[:n]
    return x / (np.abs(x).max() + 1e-9) * 0.2


# ---------------------------------------------------------------- props
def props(d, ev, frames, bl, mouth) -> dict:
    sc = CB.LANG_FONT.get(d["code"], "latin")
    f = lambda b: int(round((OFFSET + b * bl) * FPS))   # noqa: E731
    shown, done = [], 0
    for e in ev:
        if e["kind"] == "sing" and e["who"] == "A":
            continue
        if e["kind"] == "answer":
            done += 1
        shown.append({"f": f(e["b"]) if e["b"] else 0, "view": e["view"], "who": e["who"], "kind": e["kind"], "small": e["small"], "big": e["big"],
                      "bigSize": CB.fit(e["big"], 900, 168, 60), "smallSize": CB.fit(e["small"], 900, 62, 36),
                      "native": e.get("native", ""), "nativeSize": CB.fit(e.get("native") or "a", 700, 96, 50, sc), "pic": e["pic"],
                      "line": e.get("line", -1), "done": done})
    return {"frames": frames, "title": d["title"], "titleSize": CB.fit(d["title"], 780, 48, 30), "events": shown, "total": len(d["words"]) + len(d["quick"]),
            "nativeFont": CB.FONTS[sc][2], "place": d["place"], "seatB": d["seatB"], "lookB": d["lookB"], "mouthA": mouth["A"], "mouthB": mouth["B"],
            "beatLen": bl * FPS, "beat0": OFFSET * FPS, "songFrom": f(SONG0),
            "song": [{"f": f(SONG0 + 4 * i), "act": x["act"], "a": x["a"], "b": x["b"]} for i, x in enumerate(d["song"])],
            "pics": sorted({w["pic"] for w in d["words"] + d["quick"]} | {"fast"} | {x[k] for x in d["song"] for k in "ab"})}


# ---------------------------------------------------------------- render + checks
def render(d, out: Path) -> None:
    if "voice_ru" in sys.modules:
        sys.modules["voice_ru"].close()   # its models hold about 8 GB
    npx, mo = CB.node_path(), CB.MOTION
    sh([npx, "remotion", "render", "src/Root.tsx", "Duo", out / "silent.mp4", f"--props={out / 'props.json'}", "--concurrency=100%",
        "--codec=h264", "--crf=17", "--pixel-format=yuv420p", "--log=error", "--overwrite"], cwd=mo)
    final = out / f"{d['id']}.mp4"
    sh(["ffmpeg", "-y", "-v", "error", "-i", out / "silent.mp4", "-i", out / "mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac",
        "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", final])
    for i in range(2):
        sh(["ffmpeg", "-y", "-v", "error", "-ss", i * 15, "-t", 15, "-i", final, "-vf", "fps=1.6,scale=270:-1,tile=8x3", "-frames:v", "1", "-q:v", "3", out / f"sheet{i}.jpg"])
    sh(["ffmpeg", "-y", "-v", "error", "-ss", 1.7, "-i", final, "-vf", "scale=270:-1,tile=8x2", "-frames:v", "1", "-q:v", "3", out / "swing.jpg"])


def heard(d, out: Path) -> dict:
    """What a speech recogniser hears in B's answers and in the song (a pronunciation proxy, not a judge)."""
    from faster_whisper import WhisperModel
    x, _ = sf.read(out / "voice_stem.wav", dtype="float32")
    m, res = WhisperModel("small", device="cpu", compute_type="int8"), []
    st = json.loads((out / "audio_stats.json").read_text())["events"]
    jobs = [(e["text"], e["t"], e["t"] + e["dur"]) for e in st if e["kind"] == "answer"]
    for i, ln in enumerate(d["song"]):
        t0 = OFFSET + (SONG0 + 4 * i) * 60 / d["bpm"]
        jobs.append((" ".join(c.get("tts", c["native"]) for c in ln["chunks"]), t0, t0 + 4 * 60 / d["bpm"]))
    for want, a, b in jobs:
        pad = np.zeros(int(0.4 * SR), np.float32)
        y = np.concatenate([pad, x[max(0, int((a - 0.05) * SR)): int((b + 0.05) * SR)], pad])
        y16 = np.interp(np.arange(0, len(y), SR / 16000), np.arange(len(y)), y).astype(np.float32)   # an array, not a file (PyAV clash)
        segs, _ = m.transcribe(y16, language=d["code"], beam_size=5)
        res.append({"want": want, "heard": " ".join(s.text.strip() for s in segs)})
    return {"heard": res}


def main() -> None:
    d = json.loads(Path(sys.argv[1]).read_text())
    out = REPO / "lab" / "out" / f"duo-{d['id']}"
    out.mkdir(parents=True, exist_ok=True)
    st = build_audio(d, out)
    render(d, out)
    ev = st["events"]
    c = {"seconds": st["seconds"], "lufs": st["lufs"], "voice_hz": st["voice_hz"], "voice_gap_semitones": st["voice_gap_semitones"],
         "voices_differ": bool(st["voice_gap_semitones"] >= MIN_VOICE_GAP),
         "max_stretch_english": max(e["stretch"] for e in ev if e["kind"] in ("ask", "say")),
         "max_stretch_native": max(e["stretch"] for e in ev if e["kind"] not in ("ask", "say"))}
    c["stretch_ok"] = bool(max(c["max_stretch_english"], c["max_stretch_native"]) <= MAX_STRETCH)
    try:
        c.update(heard(d, out))
    except Exception as exc:  # noqa: BLE001  (a report, never a blocker)
        c["heard_error"] = repr(exc)[:300]
    (out / "checks.json").write_text(json.dumps(c, indent=1, ensure_ascii=False))
    print(json.dumps(c, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
