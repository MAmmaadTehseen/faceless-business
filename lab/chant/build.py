"""lab/chant/build.py: build a Chant Short from lab/chant/<id>.json (no code edits per word).

Usage (node on PATH, e.g. via lab/nb.py-style wrapper below):
  .venv/bin/python lab/chant/build.py <id> audio          # voices on the beat, beat synth, mix, props
  .venv/bin/python lab/chant/build.py <id> stills 0 100   # PNG stills -> lab/out/chant-<id>/st/
  .venv/bin/python lab/chant/build.py <id> video          # render, mux, sheet, checks.json
  .venv/bin/python lab/chant/build.py <id> all
Data file path may also be given directly (anything ending .json).

Structure (32 beats, loops): intro bar [EN word, -, "five", "languages"], five language bars
[language name (A), -, native (B), native (B)], fast round [5 natives on 5 beats, 3-beat fill].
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
}
COLORS = {"es": "#FF8A3D", "fr": "#4DA3FF", "it": "#3DDC84", "hi": "#FF5FA2", "ja": "#B48CFF"}
FONTS = {
    "latin": (REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf", 0, "'Poppins ExtraBold', sans-serif"),
    "deva": (Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"), 0, "'Noto Sans Devanagari', sans-serif"),
    "cjk": (Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"), 0, "'Noto Sans CJK JP', sans-serif"),
}
MAX_STRETCH = 1.15
ALIGN_MS = 40

# layout (px). Text: chip, card, pips. Art: picture, characters. Python checks overlaps.
L = {
    "chip": {"x": 240, "y": 132, "w": 600, "h": 62},
    "card": {"x": 80, "y": 218, "w": 920, "h": 470},
    "pips": {"x": 120, "y": 712, "w": 840, "h": 62},
    "pic": {"x": 360, "y": 850, "w": 360, "h": 360},
    "charA": {"x": 210, "y": 1730, "s": 1.0},
    "charB": {"x": 870, "y": 1730, "s": 1.0},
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
    if errs:
        raise SystemExit("data file invalid:\n- " + "\n- ".join(errs))
    out = LAB / "out" / f"chant-{data['id']}"
    out.mkdir(parents=True, exist_ok=True)
    return data, out


def script_of(s: str) -> str:
    if any("ऀ" <= ch <= "ॿ" for ch in s):
        return "deva"
    if any("぀" <= ch <= "ヿ" or "一" <= ch <= "鿿" for ch in s):
        return "cjk"
    return "latin"


def glyph_report(data: dict) -> dict:
    from fontTools.ttLib import TTFont
    cmaps = {}
    for k, (path, idx, _) in FONTS.items():
        f = TTFont(str(path), fontNumber=idx, lazy=True)
        cmaps[k] = f.getBestCmap()
    missing = []
    texts = [data["hook"], data["word"], "1 WORD · 5 LANGUAGES", "?"]
    for lg in data["languages"]:
        texts += [lg["name"].upper(), lg["guide"], lg["code"].upper()]
        sc = script_of(lg["native"])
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
                              if script != "latin" else ImageFont.Layout.BASIC)
    return font.getlength(s)


def fit(s: str, maxw: float, start: int, lo: int = 40, script: str = "latin") -> int:
    size = start
    while size > lo and text_w(s, size, script) > maxw:
        size -= 2
    return size


# ---------------- voices on the beat ----------------
def synth(text: str, spec: dict, cache: Path) -> np.ndarray:
    key = hashlib.sha256(json.dumps([text, spec, "v1"], ensure_ascii=False).encode()).hexdigest()[:16]
    wav = cache / f"{key}.wav"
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


def stretch(a: np.ndarray, factor: float, cache: Path) -> np.ndarray:
    src, dst = cache / "_st_in.wav", cache / "_st_out.wav"
    sf.write(src, a, SR)
    sh(["ffmpeg", "-y", "-v", "error", "-i", src, "-af", f"atempo={factor:.4f}", "-ar", SR, dst])
    b, _ = sf.read(dst, dtype="float32")
    return b


def plan(data: dict) -> list[dict]:
    w = data["word"].capitalize()
    ev = [{"beat": 0, "who": "A", "kind": "en", "text": w, "spec": NARRATOR},
          {"beat": 2, "who": "A", "kind": "en", "text": "Five", "spec": NARRATOR},
          {"beat": 3, "who": "A", "kind": "en", "text": "ways", "spec": NARRATOR}]
    for i, lg in enumerate(data["languages"]):
        b = 4 + 4 * i
        ev.append({"beat": b, "who": "A", "kind": "name", "li": i, "text": lg["name"], "spec": NARRATOR})
        for d in (2, 3):
            ev.append({"beat": b + d, "who": "B", "kind": "native", "li": i, "text": lg["tts_text"], "spec": VOICES[lg["code"]]})
    for i, lg in enumerate(data["languages"]):
        ev.append({"beat": 24 + i, "who": "B", "kind": "fast", "li": i, "text": lg["tts_text"], "spec": VOICES[lg["code"]]})
    return ev


def build_audio(data: dict, out: Path) -> dict:
    bpm = float(data["bpm"])
    bl = 60.0 / bpm
    T = BEATS * bl
    beat_t = [OFFSET + k * bl for k in range(BEATS)]
    ev = plan(data)
    cache = out / "voice_cache"
    cache.mkdir(exist_ok=True)
    n = int(round(T * SR))
    stems = {"A": np.zeros(n, np.float32), "B": np.zeros(n, np.float32)}
    placed = []
    for j, e in enumerate(ev):
        raw = synth(e["text"], e["spec"], cache)
        clip = trim(raw)
        nxt = ev[j + 1]["beat"] if j + 1 < len(ev) else BEATS + 0  # last word must end before loop point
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
    ln = audio.mix(voice, music, T, out / "mix.wav", duck_db=5.0)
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
    stats = {"bpm": bpm, "seconds": round(T, 3), "frames": frames, "lufs": ln["I"], "true_peak": ln["TP"],
             "first_word_s": placed[0]["onset_s"], "max_align_err_ms": round(max(errs), 1),
             "max_stretch": max(p["stretch"] for p in placed), "words": placed}
    (out / "audio_stats.json").write_text(json.dumps(stats, indent=1, ensure_ascii=False))
    props = make_props(data, frames, bpm, beat_t, placed, mouth, speak)
    (out / "props.json").write_text(json.dumps(props, ensure_ascii=False))
    print(json.dumps({k: v for k, v in stats.items() if k != "words"}, indent=1))
    return stats


# ---------------- beat (made in code, loops seamlessly) ----------------
def beat_track(bpm: float, T: float, data: dict) -> np.ndarray:
    R = audio.RATE
    n = int(round(T * R))
    buf = np.zeros(n + R * 2, np.float32)
    bl = 60.0 / bpm
    rng = np.random.default_rng(7)

    def add(t, x, g):
        i = int(round(t * R))
        buf[i:i + len(x)] += (x * g).astype(np.float32)

    def kick():
        t = np.arange(int(0.32 * R)) / R
        f = 45 + 95 * np.exp(-t * 28)
        return np.sin(2 * np.pi * np.cumsum(f) / R) * np.exp(-t * 9)

    def clap():
        t = np.arange(int(0.18 * R)) / R
        x = rng.standard_normal(len(t))
        x = np.convolve(x, [1, -0.9], "same")
        return x * (np.exp(-t * 30) + 0.4 * np.exp(-((t - 0.012) * 200) ** 2)) * 0.5

    def hat(open_=False):
        t = np.arange(int((0.12 if open_ else 0.04) * R)) / R
        x = np.diff(rng.standard_normal(len(t) + 1))
        return x * np.exp(-t * (25 if open_ else 90)) * 0.35

    def tone(freq, dur, kind="bass"):
        t = np.arange(int(dur * R)) / R
        if kind == "bass":
            x = np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(4 * np.pi * freq * t)
            return x * np.exp(-t * 4.5) * np.minimum(1, t / 0.005)
        x = sum(np.sin(2 * np.pi * freq * m * t) / m for m in (1, 2, 3))  # soft pluck
        return x * np.exp(-t * 7) * np.minimum(1, t / 0.003)

    roots = [110.0, 87.31, 130.81, 98.0]  # A2 F2 C3 G2, one per bar, 8 bars
    chords = {110.0: [440, 523.25, 659.25], 87.31: [349.23, 440, 523.25], 130.81: [523.25, 659.25, 783.99], 98.0: [392, 493.88, 587.33]}
    for k in range(BEATS):
        t = OFFSET + k * bl
        bar, pos = divmod(k, 4)
        fast = 24 <= k < 29
        fill = k >= 29
        if pos in (0, 2) or fast:
            add(t, kick(), 0.9)
        if pos in (1, 3) and not fill:
            add(t, clap(), 0.55)
        for h in range(2):
            add(t + h * bl / 2, hat(open_=(h == 1 and pos == 3)), 0.5 if h else 0.35)
        r = roots[bar % 4]
        add(t, tone(r, bl * 0.9), 0.45)
        if pos == 1 and 1 <= bar <= 5:  # the picture beat: chime
            add(t, audio.chime() if hasattr(audio, "chime") else tone(880, 0.3, "pluck"), 0.35)
        if pos in (0, 2):
            for i, fq in enumerate(chords[r]):
                add(t + i * 0.012, tone(fq, bl * 1.6, "pluck"), 0.06)
        if fill:  # snare roll into the loop point
            for s in range(4):
                add(t + s * bl / 4, clap(), 0.25 + 0.1 * s + 0.1 * (k - 29))
    # wrap the tail past T into the start: the loop has no seam
    tail = buf[n:]
    buf[: len(tail)] += tail
    out = buf[:n]
    return out / (np.abs(out).max() + 1e-9) * 0.32


# ---------------- props + layout ----------------
def make_props(data, frames, bpm, beat_t, placed, mouth, speak) -> dict:
    bf = [int(round(t * FPS)) for t in beat_t]
    langs = []
    inner = L["card"]["w"] - 140
    for i, lg in enumerate(data["languages"]):
        sc = script_of(lg["native"])
        start = 170 if sc == "latin" else 160
        langs.append({"code": lg["code"], "name": lg["name"], "native": lg["native"], "guide": lg["guide"],
                      "color": COLORS[lg["code"]], "font": FONTS[sc][2],
                      "nativeSize": fit(lg["native"], inner, start, 60, sc),
                      "guideSize": fit(lg["guide"], inner - 40, 64, 36),
                      "nameSize": fit(lg["name"].upper(), inner - 200, 54, 30)})
    hook = data["hook"]
    if hook.lower().startswith(data["word"].lower() + " "):
        ha, hb = hook[: len(data["word"])].upper(), hook[len(data["word"]) + 1:]
    else:
        ha, hb = data["word"].upper(), hook
    cards = [{"f": 0, "kind": "intro", "li": 0, "pop": False, "showNative": 0}]
    for i in range(5):
        b = 4 + 4 * i
        cards.append({"f": bf[b], "kind": "lang", "li": i, "pop": True, "showNative": bf[b + 2]})
    for i in range(5):
        cards.append({"f": bf[24 + i], "kind": "fast", "li": i, "pop": True, "showNative": bf[24 + i]})
    cards.append({"f": bf[30], "kind": "intro", "li": 0, "pop": True, "showNative": 0})
    thumb = bf[4 + 4 * 3 + 2] + 10  # Hindi card, native shown
    return {"frames": frames, "thumbFrame": thumb, "word": data["word"], "hookA": ha, "hookB": hb,
            "hookSizeA": fit(ha, L["card"]["w"] - 120, 190, 80), "hookSizeB": fit(hb, L["card"]["w"] - 200, 72, 40),
            "chip": "1 WORD · 5 LANGUAGES", "langs": langs, "beats": bf, "beatLen": int(round(60 / bpm * FPS)),
            "cards": cards, "mouthA": mouth["A"], "mouthB": mouth["B"], "speakA": speak["A"], "speakB": speak["B"],
            "picture": data["picture"], "fastFrom": bf[24], "fastTo": bf[29] + 18, "L": L}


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
    # safe area: text y 120..1440, x 60..1020 (top band; nothing textual near the right-side buttons below y 900)
    unsafe = [t for t, r in text.items() if r["x"] < 60 or r["x"] + r["w"] > 1020 or r["y"] < 120 or r["y"] + r["h"] > 1440 or
              (r["y"] + r["h"] > 900 and r["x"] + r["w"] > 888)]
    # scene share: art from the top of the picture glow to the frame bottom
    scene_top = min(r["y"] for r in art.values())
    share = (1920 - scene_top) / 1920
    fits = []
    for lg in props["langs"]:
        sc = script_of(lg["native"])
        if text_w(lg["native"], lg["nativeSize"], sc) > L["card"]["w"] - 140:
            fits.append(lg["code"] + " native")
        if text_w(lg["guide"], lg["guideSize"]) > L["card"]["w"] - 180:
            fits.append(lg["code"] + " guide")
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


def checks(data: dict, out: Path) -> dict:
    stats = json.loads((out / "audio_stats.json").read_text())
    props = json.loads((out / "props.json").read_text())
    final = out / "final.mp4"
    c: dict = {}
    pr = json.loads(sh(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", final]))
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    dur = float(pr["format"]["duration"])
    c["format"] = {"w": v["width"], "h": v["height"], "fps": v["r_frame_rate"], "seconds": round(dur, 2),
                   "pass": v["width"] == 1080 and v["height"] == 1920 and v["r_frame_rate"] == "30/1" and 18 <= dur <= 24}
    ln = audio.loudness(final)
    c["loudness"] = {**ln, "pass": ln["I"] is not None and abs(ln["I"] + 14) <= 1.0 and ln["TP"] <= -1.0}
    c["bpm"] = {"bpm": stats["bpm"], "pass": 96 <= stats["bpm"] <= 110}
    c["first_word"] = {"s": stats["first_word_s"], "pass": stats["first_word_s"] <= 0.3}
    c["beat_alignment"] = {"max_err_ms": stats["max_align_err_ms"], "limit_ms": ALIGN_MS,
                           "method": "rising edge through 10% of the word peak (5 ms RMS) nearest the beat, measured on the summed voice stem",
                           "pass": stats["max_align_err_ms"] <= ALIGN_MS}
    c["stretch"] = {"max": stats["max_stretch"], "pass": stats["max_stretch"] <= MAX_STRETCH}
    c["glyphs"] = glyph_report(data)
    c["layout"] = layout_checks(props)
    a = frame_png(final, 0, out / "_seam0.png")
    b = frame_png(final, props["frames"] - 1, out / "_seam1.png")
    diff = float(np.abs(a - b).mean())
    c["loop_seam"] = {"mean_abs_diff_0_255": round(diff, 2), "pass": diff < 12}
    c["schema"] = {"pass": True}
    c["pass"] = all(x.get("pass") for x in c.values() if isinstance(x, dict))
    (out / "checks.json").write_text(json.dumps(c, indent=1, ensure_ascii=False))
    meta = {k: data[k] for k in ("id", "word", "hook", "title", "description", "hashtags")}
    meta["build"] = {k: v for k, v in stats.items() if k != "words"}
    (out / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    print(json.dumps(c, indent=1, ensure_ascii=False))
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
