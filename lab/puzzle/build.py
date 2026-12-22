"""lab/puzzle/build.py: render one puzzle Short from a spec (make.py), drawn in code. No models, no posting.

  spec = {"scene": "cups"|"odd", "P": {...}, "voice": "am_michael", "say": [{"id", "text", "at", "speed"?, "voice"?}]}
  build(spec, out) -> {"dur", "lines", "key"}; writes out/{final.mp4, sheet_judge.jpg, first_second_judge.jpg, lines.json}

Voice lines start at their own time ("at", seconds) so they land on the scene's moments; a line that would overlap the
one before it starts right after it. Kokoro (Apache-2.0) speaks; frames come from a canvas in headless Chromium.
"""
from __future__ import annotations

import base64
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parent
sys.path.insert(0, str(LAB / "kit"))
import audio  # noqa: E402

FPS = 30


def ensure_browser() -> None:
    """Playwright + Chromium, installed on first use (GitHub runner)."""
    import time
    for i in range(4):   # apt mirrors and downloads fail now and then on runners: try again before giving up
        try:
            try:
                import playwright  # noqa: F401
            except ImportError:
                subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True, timeout=600)
            # --with-deps needs apt; the runner image already has Chrome's libraries, so the last tries go without it
            deps = ["--with-deps"] if i < 2 else []
            subprocess.run([sys.executable, "-m", "playwright", "install", *deps, "chromium"], check=True,
                           stdout=subprocess.DEVNULL, timeout=900)
            return
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            print(f"browser install try {i + 1} failed: {e}", flush=True)
            if i == 3:
                raise
            time.sleep(20 * (i + 1))


def voice_track(spec: dict) -> tuple[np.ndarray, list[dict]]:
    """every line at its own time, never on top of the one before"""
    lines = spec.get("say") or []
    if not lines:
        return np.zeros(audio.TTS_RATE, np.float32), []
    parts, timings, end = [], [], 0.0
    for ln in lines:
        a, tm = audio.build_voice([{"id": ln["id"], "text": ln["text"], "speed": ln.get("speed", 1.05)}], ln.get("voice", spec["voice"]), gap=0)
        t0 = max(float(ln.get("at", 0)), end + 0.08)
        for x in [tm[0], *tm[0]["words"]]:
            x["start"], x["end"] = round(x["start"] + t0, 3), round(x["end"] + t0, 3)
        parts.append((t0, a))
        timings += tm
        end = t0 + len(a) / audio.TTS_RATE
    buf = np.zeros(int((end + 0.2) * audio.TTS_RATE), np.float32)
    for t0, a in parts:
        s = int(t0 * audio.TTS_RATE)
        buf[s:s + len(a)] += a[:len(buf) - s]
    return buf, timings


def sheet(video: Path, out: Path, dur: float, key: list, n: int = 30) -> list[float]:
    """the video as one picture: 0.5 s, every key moment the scene names (before/after each change, reveals), gaps filled"""
    from PIL import Image, ImageDraw, ImageFont
    ts = {0.5: "first second", round(dur - 0.4, 2): "last frame"}
    for t, lab in key:
        if len(ts) < n and 0.5 < t < dur - 0.4 and all(abs(t - u) >= 0.25 for u in ts):
            ts[round(t, 2)] = lab
    while len(ts) < n:
        s = sorted(ts)
        gap, mid = max((b - a, (a + b) / 2) for a, b in zip(s, s[1:]))
        if gap < 1.0:
            break
        ts[round(mid, 2)] = ""
    s = sorted(ts)[:n]
    w, h, cols = 300, 533, 6
    big = Image.new("RGB", (cols * w, -(-len(s) // cols) * h), "black")
    try:
        font = ImageFont.truetype(str(ROOT / "assets/fonts/ofl/Poppins-ExtraBold.ttf"), 20)
    except OSError:
        font = None
    f = out / "_f.png"
    for i, t in enumerate(s):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", str(f)], check=True)
        im = Image.open(f).convert("RGB")
        if i == 0:
            im.save(out / "first_second_judge.jpg", quality=88)
        im = im.resize((w, h))
        d = ImageDraw.Draw(im)
        d.text((8, 6), f"{t:.1f}s", fill="white", font=font, stroke_width=3, stroke_fill="black")
        if ts[t]:
            d.text((8, h - 30), ts[t][:28], fill="#ffd23f", font=font, stroke_width=3, stroke_fill="black")
        big.paste(im, ((i % cols) * w, (i // cols) * h))
    f.unlink(missing_ok=True)
    big.save(out / "sheet_judge.jpg", quality=86)
    return s


def music(m: dict, dur: float, n: int) -> np.ndarray:
    """the series theme under a wordless race (lab/toon/sound.py: real instruments when the samples are there, else the
    synthesised underscore); it stops dead on the twist and comes back. Quiet next to the SFX; never fatal."""
    try:
        sys.path.insert(0, str(LAB / "toon"))
        import sound
        series = json.loads((LAB / "toon" / "series" / f"{m['series']}.json").read_text())
        y = sound.scored(series["score"], dur, m.get("stops", [])) if series.get("score") else None
        if y is None:
            y = sound.underscore(series["music"], dur, m.get("stops", []))
        y = np.asarray(y, dtype=np.float64)[:n]
        rms = float(np.sqrt(np.mean(y ** 2))) or 1.0
        y = y * (10 ** (-24 / 20) / rms)   # about -24 dBFS RMS; the SFX peak around -13..-26 dBFS
        return np.pad(y, (0, n - len(y)))
    except Exception as e:  # noqa: BLE001 - a race without music is still a race
        print(f"music skipped: {type(e).__name__}: {str(e)[:200]}", flush=True)
        return np.zeros(n)


def build(spec: dict, out: Path) -> dict:
    from playwright.sync_api import sync_playwright
    out.mkdir(parents=True, exist_ok=True)
    voice, timings = voice_track(spec)
    audio_end = max([t["end"] for t in timings], default=0.0)
    (out / "lines.json").write_text(json.dumps([{"id": t["id"], "start": t["start"], "end": t["end"], "text": t["text"]} for t in timings]))
    font = base64.b64encode((ROOT / "assets/fonts/ofl/Anton-Regular.ttf").read_bytes()).decode()
    kit = ("race_kit.js",) if spec["scene"].startswith("race_") else ()
    js = "".join((HERE / f).read_text() for f in ("lib.js", "cast.js", "ui.js", *kit, f"{spec['scene']}.js"))
    tl = {t["id"]: {"start": t["start"], "end": t["end"]} for t in timings}
    html = (f"<style>@font-face{{font-family:Head;src:url(data:font/ttf;base64,{font})}}body{{margin:0}}</style><canvas id=c></canvas>"
            f"<script>window.P={json.dumps(spec['P'])};window.TL={json.dumps(tl)};window.AUDIO_END={audio_end};</script><script>{js}</script>")
    (out / "scene.html").write_text(html[:200] + "...")   # the full page is big (font); keep a stub only
    with sync_playwright() as p:
        page = p.chromium.launch().new_page(viewport={"width": 1080, "height": 1920})
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_content(html)
        page.evaluate("document.fonts.load('40px Head')")
        page.wait_for_timeout(300)
        if errors:
            raise RuntimeError(f"scene error: {errors[:3]}")
        dur, cues, key, answer = page.evaluate("[window.DUR, window.CUES, window.KEY || [], window.ANSWER || null]")
        n = round(dur * FPS)
        ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                               "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", str(FPS), str(out / "video.mp4")], stdin=subprocess.PIPE)
        for i in range(n):
            ff.stdin.write(base64.b64decode(page.evaluate("t=>{draw(t);return cv.toDataURL('image/jpeg',.93).slice(23)}", i / FPS)))
        ff.stdin.close()
        if ff.wait() != 0 or errors:
            raise RuntimeError(f"render failed: {errors[:3]}")
    fx = audio.sfx_track(cues, dur)
    if spec.get("music"):
        fx = fx + music(spec["music"], dur, len(fx))
    loud = audio.mix(voice, fx, dur, out / "mix.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(out / "video.mp4"), "-i", str(out / "mix.wav"), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", str(out / "final.mp4")], check=True)
    panels = sheet(out / "final.mp4", out, dur, key)
    info = {"dur": dur, "lines": [(t["id"], round(t["start"], 2), round(t["end"], 2)) for t in timings], "key": key, "panels": panels, "loudness": loud, "answer": answer}
    (out / "build.json").write_text(json.dumps(info, indent=1))
    return info


if __name__ == "__main__":
    ensure_browser()
    sp = json.loads(Path(sys.argv[1]).read_text())
    print(json.dumps(build(sp, Path(sys.argv[2])), indent=1)[:2000])
