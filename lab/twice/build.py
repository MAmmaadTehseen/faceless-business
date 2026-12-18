"""lab/twice/build.py <name>: one "watch it twice" Short, drawn in code. No models, no posting.
voice (Kokoro) -> timings -> canvas frames in headless Chromium -> sound effects -> lab/out/twice-<name>/final.mp4"""
import base64
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent / "kit"))
import audio  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

FPS = 30
_tts = audio.tts


def tts(text, voice, speed):
    """Kokoro gives word timings for English only: elsewhere the whole line is one word, starting where the sound does."""
    a, words = _tts(text, voice, speed)
    if not words:
        loud = np.nonzero(np.abs(a) > 0.02 * np.abs(a).max())[0]
        assert len(loud), f"silent line: {text}"
        words = [{"text": text, "start": loud[0] / audio.TTS_RATE, "end": loud[-1] / audio.TTS_RATE, "ws": False}]
    return a, words


audio.tts = tts


def main(name: str) -> None:
    spec = json.loads((HERE / f"{name}.json").read_text())
    out = HERE.parent / "out" / f"twice-{name}"
    out.mkdir(parents=True, exist_ok=True)
    voice, timings, caps = np.zeros(audio.TTS_RATE, np.float32), [], []
    if spec["say"]:
        parts, t0 = [], 0.0
        for line in spec["say"]:   # one voice per line, so characters can speak for themselves
            lead = line.get("lead", 0) if parts else 0
            a, tm = audio.build_voice([line], line.get("voice", spec["voice"]))
            t0 += lead
            for x in [tm[0], *tm[0]["words"]]:
                x["start"], x["end"] = round(x["start"] + t0, 3), round(x["end"] + t0, 3)
            parts += [np.zeros(int(lead * audio.TTS_RATE), np.float32), a]
            t0 += len(a) / audio.TTS_RATE
            timings += tm
        voice = np.concatenate(parts)
        caps = audio.caption_events(timings, spec.get("subs"))
    (out / "lines.json").write_text(json.dumps([{"start": t["start"], "end": t["end"], "text": t["text"], "lang": {"e": "es", "f": "fr", "p": "pt", "h": "hi", "i": "it"}.get(v[0], "en")}
                                                for t, v in zip(timings, [x.get("voice", spec["voice"]) for x in spec["say"]])], ensure_ascii=False))
    font = base64.b64encode((ROOT / "assets/fonts/ofl/Anton-Regular.ttf").read_bytes()).decode()
    tl = {p["id"]: {"start": p["start"], "end": p["end"]} for p in timings}
    html = (f"<style>@font-face{{font-family:Head;src:url(data:font/ttf;base64,{font})}}body{{margin:0}}</style><canvas id=c></canvas>"
            f"<script>window.TL={json.dumps(tl)};window.CAPS={json.dumps(caps)};</script><script>{(HERE / 'lib.js').read_text()}</script>"
            f"<script>{(HERE / f'{name}.js').read_text()}</script>")
    with sync_playwright() as p:
        page = p.chromium.launch().new_page(viewport={"width": 1080, "height": 1920})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_content(html)
        page.evaluate("document.fonts.load('40px Head')")
        assert not errors, errors
        dur, cues = page.evaluate("[window.DUR, window.CUES]")
        n = round(dur * FPS)
        ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                               "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", str(FPS), str(out / "video.mp4")], stdin=subprocess.PIPE)
        for i in range(n):
            ff.stdin.write(base64.b64decode(page.evaluate("t=>{draw(t);return cv.toDataURL('image/jpeg',.94).slice(23)}", i / FPS)))
        ff.stdin.close()
        assert ff.wait() == 0 and not errors, errors
    print(json.dumps({"dur": dur, "timings": [(t["id"], round(t["start"], 2), round(t["end"], 2)) for t in timings]}))
    print("loudness", audio.mix(voice, audio.sfx_track(cues, dur), dur, out / "mix.wav"))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", out / "video.mp4", "-i", out / "mix.wav", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", out / "final.mp4"], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", out / "final.mp4", "-vf", f"fps={23.99 / dur},scale=270:-1,tile=8x3", "-frames:v", "1", "-q:v", "3", out / "sheet.jpg"], check=True)


main(sys.argv[1])
