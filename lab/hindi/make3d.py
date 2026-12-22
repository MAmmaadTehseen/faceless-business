"""lab/hindi/make3d.py: the hand-written Hindi 3D Short (motion/src/lab/Hindi3D.tsx). Runs on GitHub only, posts nothing.

  prep    a narration take of lab/hindi/bench.py (wav + per-line times) -> shot cuts on the spoken lines, Hindi captions,
          callouts, the hook title, the channel sound kit mix (-14 LUFS) -> props.json
  stills  real frames (one browser) + a labelled sheet        render  one slice of the frames        join  slices + sound
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path[:0] = [str(LAB / "kit"), str(LAB / "explain3d")]

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

import make as e3  # noqa: E402  (lab/explain3d/make.py: bundle, slices, join, mix_sound)

FPS, COMP, LEAD, TAIL = 30, "Hindi3D", 0.25, 1.5
ACCENT, HANDLE = "#E879F9", "@hiddenpowersdaily"
DEV = re.compile(r"[\u0900-\u097F]")


def words(line: dict) -> list[dict]:
    """Word times inside one spoken line, by letters: each line is its own take, so its start and end are exact.
    A full stop or question mark inside the line is a breath, a comma half of one."""
    toks = line["text"].split()
    w = []
    for i, t in enumerate(toks):
        last = i == len(toks) - 1
        pause = 0 if last else 7 if t[-1] in "।?!" else 3.5 if t[-1] == "," else 0
        w.append((len(DEV.findall(t)) + 1, pause))
    total = sum(a + b for a, b in w)
    out, acc, dur = [], 0.0, line["end"] - line["start"]
    for t, (a, b) in zip(toks, w):
        out.append({"t": t.strip("।,"), "raw": t, "start": line["start"] + dur * acc / total, "end": line["start"] + dur * (acc + a) / total})
        acc += a + b
    return out


def captions(lines: list[dict]) -> list[dict]:
    ev = []
    for ln in lines:
        cur = []
        for w in ln["w"]:
            cur.append(w)
            if len(cur) == 3 or w["raw"][-1] in "।?!," or sum(len(x["t"]) for x in cur) > 13:
                ev.append(cur)
                cur = []
        if cur:
            ev.append(cur)
        ev[-1].append({"line_end": ln["end"]})
    out = []
    for i, e in enumerate(ev):
        end = e.pop()["line_end"] + 0.3 if "line_end" in e[-1] else None
        nxt = ev[i + 1][0]["start"] if i + 1 < len(ev) else 1e9
        out.append({"from": int(e[0]["start"] * FPS), "to": int(min(nxt, end if end else nxt) * FPS), "w": [{"t": w["t"], "from": int(w["start"] * FPS)} for w in e]})
    return out


def prep(voice: Path, times: Path, out: Path) -> None:
    a, sr = sf.read(voice, dtype="float32")
    assert sr == 24000, sr
    meta = json.loads(times.read_text())
    v24 = np.concatenate([np.zeros(int(LEAD * sr), np.float32), a])
    lines = [{**x, "start": x["start"] + LEAD, "end": x["end"] + LEAD} for x in meta["lines"]]
    for ln in lines:
        ln["w"] = words(ln)
    L = {ln["id"]: ln for ln in lines}
    total = lines[-1]["end"] + TAIL
    N = int(math.ceil(total * FPS))

    def start(i: str) -> int:
        return int(L[i]["start"] * FPS)

    def word(i: str, prefix: str, nth: int = 0) -> int:
        nf = lambda x: unicodedata.normalize("NFC", x)   # ज़ typed as one letter or as two must match
        hits = [w for w in L[i]["w"] if nf(w["t"]).startswith(nf(prefix))]
        assert len(hits) > nth, (i, prefix)
        return int(hits[nth]["start"] * FPS)

    def end(i: str) -> int:
        return int(L[i]["end"] * FPS)

    cuts = [("dash", 0), ("belly", start("dry") - 3), ("foot", start("hairs") - 3), ("hairs", word("hairs", "वहाँ") - 2), ("tips", start("tips") - 3),
            ("atoms", start("pull") - 3), ("glow", start("many") - 3), ("hang", word("many", "छिपकली") - 2), ("peel", start("peel") - 3), ("ask", start("ask") - 3)]
    shots = [{"name": n, "from": f, "to": (cuts[k + 1][1] if k + 1 < len(cuts) else N)} for k, (n, f) in enumerate(cuts)]
    hook = {"lines": ["छिपकली दीवार से", "गिरती क्यों नहीं?"], "from": 0, "to": min(end("hook") + 9, start("dry") + 2)}
    callouts = [
        {"t": "गोंद", "strike": True, "from": word("dry", "गोंद") + 2, "to": word("dry", "सक्शन")},
        {"t": "सक्शन", "strike": True, "from": word("dry", "सक्शन") + 2, "to": word("dry", "पैर") + 6},
        {"t": "लाखों बाल", "from": word("hairs", "लाखों"), "to": word("hairs", "इतने") + 14},
        {"t": "सैकड़ों शाखाएँ", "from": word("tips", "सैकड़ों"), "to": end("tips") + 4},
        {"t": "वज़न से कई गुना", "from": word("many", "वज़न"), "to": end("many") + 4},
        {"t": "पकड़ ख़त्म", "from": word("peel", "पकड़"), "to": end("peel") + 6},
    ]
    callouts = [c for c in callouts if c["to"] - c["from"] >= 14]
    props = {"frames": N, "accent": ACCENT, "shots": shots, "captions": captions(lines), "callouts": callouts, "hook": hook,
             "end": {"text": "कमेंट में बताइए", "handle": HANDLE, "from": end("ask") + 8},
             "needs": {"models": [], "tex": ["wall_beige"], "hdr": ["lab", "night"], "img": []}}
    for c in props["captions"]:                     # captions leave when the end card comes
        c["to"] = min(c["to"], props["end"]["from"])
    sound = [{"kind": "stage", "set": "nightWood", "thing": {}, "from": s["from"], "to": s["to"]} for s in shots]
    ln = e3.mix_sound(sound, [c for c in callouts if not c.get("strike")], total, "hiddenpowers", v24, out / "mix.wav")
    (out / "props.json").write_text(json.dumps(props, ensure_ascii=False))
    rep = {"voice": f"{meta['engine']}-{meta['voice']}", "seconds": round(N / FPS, 2), "frames": N, "lufs": ln["I"], "wpm": meta.get("wpm"),
           "shots": [{**s, "s": round((s["to"] - s["from"]) / FPS, 2)} for s in shots]}
    (out / "report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    print(json.dumps(rep, indent=1, ensure_ascii=False))


def stills(out: Path, fps: float, only: str) -> None:
    from PIL import Image, ImageDraw
    props = json.loads((out / "props.json").read_text())
    b = e3.bundle(out)
    (out / "stills").mkdir(exist_ok=True)
    N = props["frames"]
    frames = [f for f in (int((k + 0.5) * FPS / fps) for k in range(int(N / FPS * fps) + 1)) if f < N]
    if only:
        keep = set(only.split(","))
        frames = [f for f in frames if next(s["name"] for s in props["shots"] if s["from"] <= f < s["to"]) in keep]
    (out / "frames.json").write_text(json.dumps(frames))
    os.environ["COMP"] = COMP
    try:
        e3.sh(["node", LAB / "explain3d/stills.mjs", e3.MOTION, b, out / "props.json", out / "frames.json", out / "stills"], cwd=e3.MOTION)
    finally:
        tw, th, cols = 324, 576, 8
        sheet = Image.new("RGB", (tw * cols, (th + 26) * math.ceil(len(frames) / cols)), (12, 12, 16))
        dr = ImageDraw.Draw(sheet)
        for i, fr in enumerate(frames):
            p = out / "stills" / f"{fr:05d}.jpg"
            if not p.exists():
                continue
            x, y = (i % cols) * tw, (i // cols) * (th + 26)
            sheet.paste(Image.open(p).convert("RGB").resize((tw, th)), (x, y + 26))
            s = next(q for q in props["shots"] if q["from"] <= fr < q["to"])
            dr.text((x + 6, y + 7), f"{fr / FPS:.1f}s {s['name']}", fill=(230, 230, 230))
        sheet.save(out / "stills_sheet.jpg", quality=88)


def render(out: Path, chunk: int, chunks: int, conc: int) -> None:
    props = json.loads((out / "props.json").read_text())
    b = e3.bundle(out)
    f0, f1 = e3.slices(props, chunks)[chunk]
    t = time.time()
    e3.sh([e3.NPX, "remotion", "render", b, COMP, out / f"chunk_{chunk}.mp4", f"--props={out / 'props.json'}", f"--gl={os.environ.get('REMOTION_GL', 'swangle')}",
           f"--frames={f0}-{f1}", f"--concurrency={conc}", "--codec=h264", "--crf=17", "--pixel-format=yuv420p", "--timeout=300000", "--log=error", "--overwrite"], cwd=e3.MOTION)
    (out / f"chunk_{chunk}.json").write_text(json.dumps({"chunk": chunk, "frames": [f0, f1], "s_per_frame": round((time.time() - t) / (f1 - f0 + 1), 2)}))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["prep", "stills", "render", "join"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--voice", default="")
    ap.add_argument("--times", default="")
    ap.add_argument("--fps", type=float, default=2.0)
    ap.add_argument("--only", default="")
    ap.add_argument("--chunk", type=int, default=0)
    ap.add_argument("--chunks", type=int, default=1)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--parts", nargs="*", default=[])
    a = ap.parse_args()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if a.mode == "prep":
        prep(Path(a.voice), Path(a.times), out)
    elif a.mode == "stills":
        stills(out, a.fps, a.only)
    elif a.mode == "render":
        render(out, a.chunk, a.chunks, a.concurrency)
    else:
        e3.join(out, [Path(p) for p in a.parts])


if __name__ == "__main__":
    main()
