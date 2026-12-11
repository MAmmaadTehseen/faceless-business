"""lab/motion3d/make_launch.py: real-motion 3D showcase Short for Escape Velocity (Apollo 8, 2026-12-11).

No model calls and no paid service. Pipeline (runs on GitHub Actions only):
  voice    Kokoro af_heart (the channel voice) with exact word timings (lab/kit/audio.py)
  shots    nine 3D shots from motion/src/lab/launch3d/shots.tsx, each cut on a spoken word:
           ignition / tower / ascent / staging / orbit / translunar / lunarorbit / earthrise / splashdown
  overlay  captions, number callouts, end card (same kit as Broll)
  sound    synthesised rumble (launch), whooshes on cuts, staging thump, splash; mixed at -14 LUFS
  render   Remotion + @remotion/three, --gl=swangle on CPU; stills of every shot first, then the full video

Usage: python lab/motion3d/make_launch.py --input lab/broll/inputs/ev1.json --out lab/out/launch3d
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
FONT = REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf"
NPX = shutil.which("npx") or "npx"
MOTION = REPO / "motion"
RATE = audio.RATE


def sh(cmd, cwd=None, timeout=5400):
    t0 = time.time()
    p = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        err = (p.stderr or "") + (p.stdout or "")
        print(err[-6000:], flush=True)
        raise RuntimeError(f"{cmd[0]} {cmd[1] if len(cmd) > 1 else ''} failed")
    return time.time() - t0


def _norm(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


def word(t: dict, w: str) -> dict | None:
    return next((x for x in t["words"] if _norm(x["text"]) == _norm(w)), None)


# ------------------------------------------------------------------ sound design
def _butter(x: np.ndarray, lo: float | None, hi: float | None) -> np.ndarray:
    from scipy.signal import butter, sosfilt
    if lo and hi:
        sos = butter(4, [lo, hi], btype="band", fs=RATE, output="sos")
    elif hi:
        sos = butter(4, hi, btype="low", fs=RATE, output="sos")
    else:
        sos = butter(4, lo, btype="high", fs=RATE, output="sos")
    return sosfilt(sos, x)


def env(total: float, points: list[tuple[float, float]]) -> np.ndarray:
    tt = np.arange(int(total * RATE)) / RATE
    xs, ys = zip(*sorted(points))
    return np.interp(tt, xs, ys)


def design(total: float, shots: list[dict], cuts: list[float], hits: list[float], extra: dict) -> np.ndarray:
    n = int(total * RATE)
    rng = np.random.default_rng(1968)
    sec = {s["kind"]: (s["from"] / FPS, s["to"] / FPS) for s in shots}
    a0 = sec["ignition"][0]
    ign = a0 + 0.1
    # launch rumble: deep body + mid roar + crackle (the Saturn V's famous popping)
    deep = _butter(rng.standard_normal(n), None, 90) * 4.0
    roar = _butter(rng.standard_normal(n), 90, 700)
    crack_src = (rng.random(n) < 0.0009).astype(float) * rng.standard_normal(n)
    crack = _butter(crack_src, 600, 3500) * 6
    st_from, st_to = sec["staging"]
    cutoff = st_from + 0.42
    e_deep = env(total, [(0, 0), (ign, 0), (ign + 0.7, 1.0), (sec["tower"][1], 1.0), (sec["ascent"][0] + 0.01, 0.55),
                         (sec["ascent"][1], 0.5), (st_from + 0.01, 0.35), (cutoff, 0.35), (cutoff + 0.15, 0.0), (total, 0)])
    e_roar = env(total, [(0, 0), (ign, 0), (ign + 0.6, 0.9), (sec["tower"][1], 1.0), (sec["ascent"][0] + 0.01, 0.25),
                         (sec["ascent"][1], 0.2), (st_from + 0.01, 0.12), (cutoff, 0.12), (cutoff + 0.1, 0.0), (total, 0)])
    e_crack = env(total, [(0, 0), (sec["tower"][0], 0.0), (sec["tower"][0] + 0.3, 1.0), (sec["ascent"][1], 0.8),
                          (sec["ascent"][1] + 0.01, 0), (total, 0)])
    rumble = deep * e_deep + roar * e_roar * 0.8 + crack * e_crack
    # slow space drone after staging: two low sines and air, very quiet
    tt = np.arange(n) / RATE
    drone = (np.sin(2 * np.pi * 55 * tt) * 0.5 + np.sin(2 * np.pi * 82.4 * tt) * 0.3 +
             _butter(rng.standard_normal(n), 200, 900) * 0.15)
    e_drone = env(total, [(0, 0), (sec["orbit"][0], 0), (sec["orbit"][0] + 1.0, 0.12), (sec["splashdown"][0], 0.12),
                          (sec["splashdown"][0] + 0.3, 0.0), (total, 0)])
    sea = _butter(rng.standard_normal(n), 150, 2500) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.25 * tt) ** 2)
    e_sea = env(total, [(0, 0), (sec["splashdown"][0], 0), (sec["splashdown"][0] + 0.4, 0.35), (total, 0.35)])
    bed = rumble + drone * e_drone + sea * e_sea
    bed = bed / (np.abs(bed).max() or 1) * 10 ** (-9 / 20)
    cues = [{"kind": "whoosh", "t": c, "level": -21.0} for c in cuts]
    cues += [{"kind": "hit", "t": h, "level": -19.0} for h in hits]
    cues.append({"kind": "hit", "t": st_from + 0.6, "level": -12.0})     # staging: pyro + separation thump
    out = audio.sfx_track(cues, total)[:n]
    out = out + bed[: len(out)]
    if "splash" in extra:                                              # splash: noise burst with a low thud
        s0 = int(extra["splash"] * RATE)
        m = int(1.4 * RATE)
        k = np.arange(m) / RATE
        burst = _butter(rng.standard_normal(m), 300, 6000) * np.exp(-k * 3.2) * 0.9 + np.sin(2 * np.pi * 60 * k) * np.exp(-k * 9)
        e = min(len(out), s0 + m)
        out[s0:e] += burst[: e - s0] * 10 ** (-10 / 20)
    return out


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--channel", default="escapevelocity")
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--speed", type=float, default=1.1)
    ap.add_argument("--concurrency", type=int, default=3)
    ap.add_argument("--skip-video", action="store_true", help="stills only")
    ap.add_argument("--chunk", type=int, default=0, help="render only this slice of the frames (parallel GitHub jobs)")
    ap.add_argument("--chunks", type=int, default=1)
    ap.add_argument("--join", nargs="*", help="join chunk_*.mp4 files (in order) with --out's mix.wav into final.mp4")
    a = ap.parse_args()
    if a.join is not None:
        return join(Path(a.out).resolve(), [Path(x) for x in a.join])
    d = json.loads(Path(a.input).read_text())
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    sentences = [s.strip() for s in d["narration"]]
    assert len(sentences) == 5, "the shot plan is written for the five Apollo 8 sentences"

    # 1. voice: a 2 s breath before 'They circled the Moon' lets the orbit/translunar shots play under the rumble's tail
    paras = [{"id": f"s{i}", "text": s, "speed": a.speed, **({"lead": 2.0} if i == 2 else {})} for i, s in enumerate(sentences)]
    v24, tm = audio.build_voice(paras, a.voice, gap=0.08)
    total = len(v24) / 24000 + 0.9
    N = int(math.ceil(total * FPS))

    # 2. shot plan: every cut lands on a spoken word
    def at(i, w, fb):
        x = word(tm[i], w)
        return x["start"] if x else fb
    s0, s1, s2, s3, s4 = tm
    marks = [
        ("ignition", 0.0),
        ("tower", at(0, "flew", s0["end"] - 1.0) - 0.05),
        ("ascent", at(1, "William", s1["start"] + 1.6) - 0.05),
        ("staging", at(1, "December", s1["end"] - 1.6) - 0.05),
        ("orbit", s1["end"] + 0.35),
        ("translunar", s2["start"] - 0.5),
        ("lunarorbit", at(2, "10", s2["start"] + 1.0) - 0.05),
        ("earthrise", s3["start"] - 0.05),
        ("splashdown", s4["start"] - 0.05),
    ]
    shots = []
    for k, (kind, t) in enumerate(marks):
        end = marks[k + 1][1] if k + 1 < len(marks) else total
        shots.append({"kind": kind, "from": int(round(t * FPS)), "to": int(round(end * FPS))})
    shots[-1]["to"] = N
    for x, y in zip(shots, shots[1:]):
        x["to"] = y["from"]
    bad = [s for s in shots if s["to"] - s["from"] < 18]
    if bad:
        raise SystemExit(f"shot too short: {bad}")

    # 3. callouts (numbers and names exactly as narrated) on the word they are said
    plan = [(0, "Apollo", "APOLLO 8"), (1, "Saturn", "SATURN V"), (1, "December", "DEC 21, 1968"), (2, "10", "10 ORBITS"),
            (2, "110", "110 KM"), (4, "Splashdown", "SPLASHDOWN")]
    callouts = []
    for i, w, txt in plan:
        x = word(tm[i], w)
        if x:
            callouts.append({"t": txt, "from": int(x["start"] * FPS), "to": int(x["start"] * FPS) + 54})
    callouts.sort(key=lambda c: c["from"])
    for c, nx in zip(callouts, callouts[1:]):
        c["to"] = min(c["to"], nx["from"] - 2)
    events = audio.caption_events(tm, max_words=3)
    e0 = max(int(tm[-1]["start"] * FPS) + 45, N - int(endcard.SECONDS * FPS))
    callouts = [c for c in callouts if c["from"] < e0]
    ec = endcard.layout(a.channel, "Which mission should we fly next?", e0, N)

    # 4. sound
    cuts = [s["from"] / FPS for s in shots[1:]]
    spl = shots[-1]
    t_hit = spl["from"] / FPS + min(4.2, (spl["to"] - spl["from"]) / FPS * 0.7)
    sfx = design(total, shots, cuts, [c["from"] / FPS for c in callouts], {"splash": t_hit})
    ln = audio.mix(v24, sfx, total, out / "mix.wav")

    accent = json.loads((LAB / "assets/endcard.json").read_text())[a.channel]["accent"]
    props = {"frames": N, "seed": d["id"], "accent": accent, "shots": shots, "captions": events, "callouts": callouts,
             "endcard": ec, "cap": {"y": 1330, "size": 84}}
    (out / "props.json").write_text(json.dumps(props))
    (out / "timings.json").write_text(json.dumps(tm, indent=1))
    (out / "shots.json").write_text(json.dumps(shots, indent=1))

    # 5. render: bundle once, stills of every shot (fast feedback even if the video fails), then the video
    endcard.install_assets()
    (MOTION / "public/fonts").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(FONT, MOTION / "public/fonts/Poppins-ExtraBold.ttf")
    shutil.copyfile(LAB / "assets/grain.png", MOTION / "public/grain.png")
    build = out / "bundle"
    sh([NPX, "remotion", "bundle", "src/Root.tsx", f"--out-dir={build}", "--log=error"], cwd=MOTION)
    gl = os.environ.get("REMOTION_GL", "swangle")
    (out / "stills").mkdir(exist_ok=True)
    still_s = []
    for s in (shots if a.chunk == a.chunks - 1 else []):     # stills ride on the lightest (space) slice
        fr = (s["from"] + s["to"]) // 2
        dt = sh([NPX, "remotion", "still", build, "Launch3D", out / "stills" / f"{s['kind']}.png", f"--props={out / 'props.json'}",
                 f"--frame={fr}", f"--gl={gl}", "--scale=0.5", "--timeout=240000", "--log=error"], cwd=MOTION, timeout=900)
        still_s.append(round(dt, 1))
        print(f"still {s['kind']} frame {fr}: {dt:.1f}s", flush=True)
    sheet_stills(out)
    report = {"title": d["title"], "seconds": round(N / FPS, 2), "frames": N, "shots": shots, "callouts": [c["t"] for c in callouts],
              "lufs": ln["I"], "voice": f"kokoro {a.voice} x{a.speed}", "still_seconds": still_s, "gl": gl}
    (out / "report.json").write_text(json.dumps(report, indent=1))
    if a.skip_video:
        return
    tr = time.time()
    if a.chunks > 1:      # one slice of the frames; another job joins the slices and adds the sound
        # launch shots (fire, smoke, shadows) cost ~2x a space frame: split by weight so the slices finish together
        heavy_end = next(s["from"] for s in shots if s["kind"] == "orbit")
        wts = [2.0 if fr < heavy_end else 1.0 for fr in range(N)]
        cum, bounds, acc = sum(wts), [0], 0.0
        for fr, w in enumerate(wts):
            acc += w
            if len(bounds) < a.chunks and acc >= cum * len(bounds) / a.chunks:
                bounds.append(fr + 1)
        bounds.append(N)
        f0, f1 = bounds[a.chunk], bounds[a.chunk + 1] - 1
        part = out / f"chunk_{a.chunk}.mp4"
        sh([NPX, "remotion", "render", build, "Launch3D", part, f"--props={out / 'props.json'}", f"--gl={gl}", f"--frames={f0}-{f1}",
            f"--concurrency={a.concurrency}", "--codec=h264", "--crf=18", "--pixel-format=yuv420p", "--timeout=240000",
            "--log=error", "--overwrite"], cwd=MOTION, timeout=7200)
        report.update({"chunk": a.chunk, "frames_rendered": [f0, f1], "render_s": round(time.time() - tr, 1),
                       "render_s_per_frame": round((time.time() - tr) / (f1 - f0 + 1), 3), "total_s": round(time.time() - t0, 1)})
        (out / "report.json").write_text(json.dumps(report, indent=1))
        print(json.dumps(report, indent=1))
        return
    silent = out / "silent.mp4"
    sh([NPX, "remotion", "render", build, "Launch3D", silent, f"--props={out / 'props.json'}", f"--gl={gl}",
        f"--concurrency={a.concurrency}", "--codec=h264", "--crf=18", "--pixel-format=yuv420p", "--timeout=240000",
        "--log=error", "--overwrite"], cwd=MOTION, timeout=7200)
    render_s = time.time() - tr
    final = out / "final.mp4"
    sh(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", out / "mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-af", "alimiter=limit=0.79:level=false:attack=1:release=50", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", final])
    secs = N / FPS
    sh(["ffmpeg", "-y", "-v", "error", "-i", final, "-vf", f"fps=2,scale=216:-1,tile=8x{int(math.ceil(secs * 2 / 8))}",
        "-frames:v", "1", "-q:v", "3", out / "sheet.jpg"])
    report.update({"render_s": round(render_s, 1), "render_s_per_frame": round(render_s / N, 3), "total_s": round(time.time() - t0, 1),
                   "final_lufs": audio.loudness(final)["I"]})
    (out / "report.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))


def join(out: Path, parts: list[Path]) -> None:
    """Concatenate the rendered slices (same encoder settings, so stream copy) and mux the mix."""
    lst = out / "chunks.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    silent = out / "silent.mp4"
    sh(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent])
    final = out / "final.mp4"
    sh(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", out / "mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-af", "alimiter=limit=0.79:level=false:attack=1:release=50", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", final])
    rep = json.loads((out / "report.json").read_text()) if (out / "report.json").exists() else {}
    secs = rep.get("seconds") or 30
    sh(["ffmpeg", "-y", "-v", "error", "-i", final, "-vf", f"fps=2,scale=216:-1,tile=8x{int(math.ceil(secs * 2 / 8))}",
        "-frames:v", "1", "-q:v", "3", out / "sheet.jpg"])
    rep["final_lufs"] = audio.loudness(final)["I"]
    (out / "report.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


def sheet_stills(out: Path) -> None:
    from PIL import Image, ImageDraw
    ims = sorted((out / "stills").glob("*.png"), key=lambda p: p.stat().st_mtime)
    if not ims:
        return
    tw, th = 270, 480
    sheet = Image.new("RGB", (tw * min(5, len(ims)), (th + 30) * math.ceil(len(ims) / 5)), (12, 12, 16))
    dr = ImageDraw.Draw(sheet)
    for i, p in enumerate(ims):
        x, y = (i % 5) * tw, (i // 5) * (th + 30)
        sheet.paste(Image.open(p).convert("RGB").resize((tw, th)), (x, y + 30))
        dr.text((x + 6, y + 8), p.stem, fill=(255, 220, 0))
    sheet.save(out / "stills_sheet.jpg", quality=88)


if __name__ == "__main__":
    main()
