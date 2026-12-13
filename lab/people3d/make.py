"""lab/people3d/make.py: a real-motion 3D Short where people act (People3D showcase, 2026-12-11).

No model calls at all. Pipeline:
  voice   Kokoro af_heart (the channel voice), exact word timings
  shots   a directed shot list timed to the sentences (scene + camera per shot; actors keep scene time across cuts)
  render  Remotion People3D composition: three.js + @remotion/three, CC0 rigged characters whose AnimationMixer time is
          driven by the Remotion frame (deterministic), soft shadows, fog, per-scene light and grade
  finish  captions, number/name callouts, LEGEND/FACT badges, end card, whooshes + per-scene ambience, -14 LUFS

Usage: python lab/people3d/make.py --input lab/broll/inputs/croissant.json --out lab/out/people3d
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
REPO = LAB.parent
sys.path[:0] = [str(LAB / "kit")]

import numpy as np  # noqa: E402

import audio  # noqa: E402
import endcard  # noqa: E402

FPS = 30
MOTION = REPO / "motion"
NPX = shutil.which("npx") or "npx"
FONT = REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf"

# Directed shot list per sentence: (scene, camera move, share of the sentence window).
# Shots of the same scene share one clock, so the actors keep acting straight through a cut.
DIRECTION = [
    [("bakery", "bakery_wide", 0.5), ("bakery", "bakery_ots", 0.5)],      # Austrian roll: baker works, customer walks in, points
    [("wall", "wall_crane", 0.55), ("wall", "wall_track", 0.45)],         # the legend, storybook grade
    [("market", "market_orbit", 0.55), ("market", "market_close", 0.45)],  # kipferl documented from the 13th century
    [("paris", "paris_track", 0.5), ("paris", "paris_door", 0.5)],        # August Zang opens a Viennese bakery in Paris
    [("cafe", "cafe_reveal", 1.0)],                                        # today's croissant: the reveal
]
BADGE = {"wall": "LEGEND", "market": "FACT", "paris": "FACT", "cafe": "FACT"}
# callout text -> (sentence index, spoken word that triggers it)
CALLOUTS = [("VIENNA 1683", 1, "vienna"), ("13TH CENTURY", 2, "13th"), ("AUGUST ZANG", 3, "zang"),
            ("PARIS 1830s", 3, "paris"), ("KIPFERL", 4, "kipferl")]


def sh(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd)[:300], flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


# ------------------------------------------------------------------ ambience (synthesised, no files)
def _noise(n: int, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).standard_normal(n)


def _smooth(x: np.ndarray, k: int) -> np.ndarray:
    return np.convolve(x, np.ones(k) / k, "same")


def ambience(scene: str, dur: float, seed: int) -> np.ndarray:
    R = audio.RATE
    n = int(dur * R)
    t = np.arange(n) / R
    rng = np.random.default_rng(seed)
    if scene == "bakery":      # oven fire: low rumble + crackles
        bed = _smooth(_noise(n, seed), 60) * 0.5
        pops = np.zeros(n)
        for p in rng.uniform(0, dur, int(dur * 9)):
            i = int(p * R)
            k = min(n - i, int(0.012 * R))
            pops[i:i + k] += rng.uniform(0.3, 1) * _noise(k, i) * np.exp(-np.arange(k) / (0.002 * R))
        x = bed + 0.5 * pops
    elif scene == "wall":      # evening wind with slow gusts
        x = _smooth(_noise(n, seed), 90) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.23 * t) ** 2)
    elif scene == "market":    # crowd murmur: band-limited noise with syllable-rate wobble
        x = (_smooth(_noise(n, seed), 12) - _smooth(_noise(n, seed), 80)) * (0.7 + 0.3 * np.sin(2 * np.pi * 3.1 * t))
    elif scene == "paris":     # quiet street: low rumble + distant hooves
        x = _smooth(_noise(n, seed), 120) * 0.8
        for p in np.arange(0.2, dur, 0.42):
            i = int(p * R)
            k = min(n - i, int(0.03 * R))
            x[i:i + k] += 0.25 * np.sin(2 * np.pi * 420 * np.arange(k) / R) * np.exp(-np.arange(k) / (0.006 * R))
    else:                      # café room tone + one cup clink
        x = _smooth(_noise(n, seed), 40) * 0.5
        i = int(min(0.6, dur / 3) * R)
        k = min(n - i, int(0.5 * R))
        tt = np.arange(k) / R
        x[i:i + k] += 1.2 * (np.sin(2 * np.pi * 2350 * tt) + 0.5 * np.sin(2 * np.pi * 3900 * tt)) * np.exp(-tt * 14)
    x = x / (np.abs(x).max() or 1)
    fade = min(n // 2, int(0.08 * R))
    x[:fade] *= np.linspace(0, 1, fade)
    x[-fade:] *= np.linspace(1, 0, fade)
    return x


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--speed", type=float, default=1.1)
    ap.add_argument("--concurrency", type=int, default=0)
    a = ap.parse_args()
    d = json.loads(Path(a.input).read_text())
    channel = d.get("channel") or "whereitallbegan"
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    # 1. voice + timings (one Kokoro call per sentence; a short breath between sentences so cuts land on it)
    sentences = [s.strip() for s in d["narration"]]
    assert len(sentences) == len(DIRECTION), "shot direction is written for this script's five sentences"
    paras = [{"id": f"s{i}", "text": s, "speed": a.speed, "lead": 0.18 if i else 0.0} for i, s in enumerate(sentences)]
    v24, timings = audio.build_voice(paras, a.voice, gap=0.1)
    lead_in = 0.35                                     # first picture breathes before the first word
    v24 = np.concatenate([np.zeros(int(lead_in * audio.TTS_RATE), np.float32), v24])
    for t in timings:
        t["start"] += lead_in
        t["end"] += lead_in
        for w in t["words"]:
            w["start"] = round(w["start"] + lead_in, 3)
            w["end"] = round(w["end"] + lead_in, 3)
    total = len(v24) / audio.TTS_RATE + endcard.SECONDS * 0.6
    N = int(math.ceil(total * FPS))

    # 2. shots: sentence windows (cut a few frames before each sentence starts), split per DIRECTION
    starts = [0] + [max(0, int(round(t["start"] * FPS)) - 4) for t in timings[1:]]
    ends = starts[1:] + [N]
    shots, scene_from = [], {}
    for i, (s, e) in enumerate(zip(starts, ends)):
        acc = s
        for k, (scene, cam, share) in enumerate(DIRECTION[i]):
            to = e if k == len(DIRECTION[i]) - 1 else acc + int(round((e - s) * share))
            scene_from.setdefault(scene, acc)
            shots.append({"scene": scene, "cam": cam, "from": acc, "to": to, "sceneFrom": scene_from[scene],
                          "badge": BADGE.get(scene, "")})
            acc = to

    # 3. callouts on the spoken word, captions, end card
    callouts = []
    for txt, si, word in CALLOUTS:
        w = next((w for w in timings[si]["words"] if _norm(w["text"]).startswith(word)), None)
        if w is None:
            print(f"callout word {word!r} not found in sentence {si}", flush=True)
            continue
        f0 = int(w["start"] * FPS)
        callouts.append({"t": txt, "from": f0, "to": min(f0 + 54, int(timings[si]["end"] * FPS) + 10)})
    for x, y in zip(callouts, callouts[1:]):          # never two callouts at once
        x["to"] = min(x["to"], y["from"])
    events = audio.caption_events(timings, max_words=3)
    e0 = max(int(timings[-1]["end"] * FPS) - int(0.9 * FPS), N - int(endcard.SECONDS * FPS))
    ec = endcard.layout(channel, endcard.default_question(channel), e0, N)

    # 4. sound: whoosh into every cut, a hit on callouts, per-scene ambience bed
    cues = [{"kind": "whoosh", "t": s["from"] / FPS, "level": -20.0, "seed": j} for j, s in enumerate(shots[1:])]
    cues += [{"kind": "hit", "t": c["from"] / FPS, "level": -19.0} for c in callouts]
    sfx = audio.sfx_track(cues, total)
    seen = set()
    for j, s in enumerate(shots):
        if s["scene"] in seen:
            continue
        seen.add(s["scene"])
        last = max(x["to"] for x in shots if x["scene"] == s["scene"])
        i0, i1 = int(s["from"] / FPS * audio.RATE), int(last / FPS * audio.RATE)
        amb = ambience(s["scene"], (i1 - i0) / audio.RATE, j) * audio._db(-30.0)
        sfx[i0:i0 + len(amb)] += amb[: len(sfx) - i0]
    ln = audio.mix(v24, sfx, total, out / "mix.wav")

    props = {"frames": N, "shots": shots, "captions": events, "callouts": callouts, "endcard": ec,
             "accent": json.loads((LAB / "assets/endcard.json").read_text())[channel]["accent"], "seed": d["id"],
             "cap": {"y": 1330, "size": 80}}
    (out / "props.json").write_text(json.dumps(props))
    (out / "timings.json").write_text(json.dumps(timings, indent=1))

    # 5. render (CPU WebGL via SwANGLE), mux, contact sheet
    endcard.install_assets()
    (MOTION / "public/fonts").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(FONT, MOTION / "public/fonts/Poppins-ExtraBold.ttf")
    shutil.copyfile(LAB / "assets/grain.png", MOTION / "public/grain.png")
    silent = out / "silent.mp4"
    conc = a.concurrency or min(4, os.cpu_count() or 1)
    tr = time.time()
    sh([NPX, "remotion", "render", "src/Root.tsx", "People3D", silent, f"--props={out / 'props.json'}",
        f"--frames=0-{N - 1}", f"--concurrency={conc}", "--gl=swangle", "--codec=h264", "--crf=18",
        "--pixel-format=yuv420p", "--timeout=240000", "--log=info", "--overwrite"], cwd=MOTION)
    render_s = time.time() - tr
    final = out / "final.mp4"
    sh(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", out / "mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-af", "alimiter=limit=0.79:level=false:attack=1:release=50", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", final])
    secs = N / FPS
    sh(["ffmpeg", "-y", "-v", "error", "-i", final, "-vf", f"fps=2,scale=216:-1,tile=8x{int(math.ceil(secs * 2 / 8))}",
        "-frames:v", "1", "-q:v", "3", out / "sheet.jpg"])
    report = {"title": d["title"], "seconds": round(secs, 2), "frames": N,
              "shots": [{k: s[k] for k in ("scene", "cam", "from", "to")} for s in shots],
              "callouts": [c["t"] for c in callouts], "lufs": ln["I"], "voice": f"kokoro {a.voice}",
              "render_s": round(render_s, 1), "render_s_per_frame": round(render_s / N, 3), "concurrency": conc,
              "total_s": round(time.time() - t0, 1), "model_usd": 0.0}
    (out / "report.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
