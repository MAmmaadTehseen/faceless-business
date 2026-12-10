"""lab/broll/make.py: an explain Short cut from real moving footage (EV sprint 1, 2026-12-10).

Owner brief: the explain Shorts lose on animation (a static rocket sliding around) and voice.
This style is fast b-roll: a new real clip every ~1.6-2.4 s, slow push-ins and pans on every clip,
whip/flash transitions with whooshes, big callouts for the numbers and names on the word they are
said, burned word-by-word captions, and the channel end card.

Models (owner: LunaRoute for the video, Claude minimal): shot plan = lunaroute glm-5.3, footage pick =
lunaroute glm-5.3-vision. No Claude call anywhere in this file.

Usage: python lab/broll/make.py --input lab/broll/inputs/ev1.json --out lab/out/broll-ev1 [--voice af_heart]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
REPO = LAB.parent
sys.path[:0] = [str(LAB / "kit"), str(HERE)]

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

import audio  # noqa: E402
import endcard  # noqa: E402
import footage  # noqa: E402
from llm import Client  # noqa: E402

FPS = 30
CUT_MIN, CUT_MAX = 1.6, 2.4          # seconds per clip
FONT = REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf"
NPX = shutil.which("npx") or "npx"
MOTION = REPO / "motion"
ACCENT = {"escapevelocity": "#22D3EE"}

PLAN_SCHEMA = {"type": "object", "required": ["sentences", "reserve"], "properties": {
    "sentences": {"type": "array", "items": {"type": "object", "required": ["queries"], "properties": {
        "queries": {"type": "array", "items": {"type": "string", "minLength": 3}},
        "callout": {"type": "string"},
        "callout_word": {"type": "string"}}}},
    "reserve": {"type": "array", "items": {"type": "string"}}}}

PICK_SCHEMA = {"type": "object", "required": ["picks"], "properties": {
    "picks": {"type": "array", "items": {"type": "object", "required": ["tile", "score", "focus_x"], "properties": {
        "tile": {"type": "number"}, "score": {"type": "number"}, "focus_x": {"type": "number"},
        "why": {"type": "string"}}}}}}


def sh(cmd, cwd=None, timeout=3600):
    p = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError(f"{cmd[0]} failed: {p.stderr[-1500:]}")
    return p.stdout



# ------------------------------------------------------------------ plan
def plan(cli: Client, d: dict, timings: list[dict]) -> dict:
    lines = []
    for i, t in enumerate(timings):
        n = max(1, round((t["end"] - t["start"]) / 2.0))
        lines.append(f"{i + 1}. ({t['end'] - t['start']:.1f} s, {n} shots) {t['text']}")
    prompt = f"""You plan real stock FOOTAGE for a vertical YouTube Short about: {d['title']}.
Footage comes from the NASA Image and Video Library (real mission film, launches, spacecraft, astronauts at work,
mission control, Earth and Moon from space, animations NASA published) and Pixabay stock video.

Narration, one line per sentence (duration and how many different shots it needs):
{chr(10).join(lines)}

For EACH sentence give:
- queries: 3 short search queries (2-5 words), best first, that a NASA/stock search will match with MOVING video of
  exactly what is said: name the real mission, spacecraft, rocket, place or object ("Apollo 8 launch Saturn V",
  "Earthrise Moon orbit", "Kepler space telescope"). Concrete and filmable; never metaphors, emotions or text.
  Different sentences use different queries.
- callout: optional, 1-3 words shown big on screen when said: the key NUMBER with its unit or a NAME exactly as in
  the sentence ("10 ORBITS", "400,171 KM", "APOLLO 13"). Empty when the sentence has no number or name worth it.
- callout_word: the single spoken word of that sentence where the callout should pop (a word from the sentence).
Also give reserve: 3 general queries that fit the whole video (used when a sentence finds nothing).
Return JSON only: {{"sentences": [{{"queries": [...], "callout": "...", "callout_word": "..."}}], "reserve": [...]}}
with exactly {len(timings)} sentences."""
    def check(o):
        return [] if len(o["sentences"]) == len(timings) else [f"need {len(timings)} sentences"]
    return cli.json_step("broll_plan", prompt, PLAN_SCHEMA, max_tokens=2500, check=check)


# ------------------------------------------------------------------ pick
def pick(cli: Client, d: dict, sentence: str, queries: list[str], need: int, used: set, cache: Path, tag: str,
         log: list) -> list[dict]:
    """Up to `need` chosen moments [{cand, t, focus_x, score}] for one sentence."""
    tiles: list[dict] = []
    seen = set()
    for q in queries:
        cands = footage.nasa_videos(q, 4) + footage.pixabay_videos(q, 3)
        for c in cands:
            key = (c["src"], c["id"])
            if key in seen or key in used:
                continue
            seen.add(key)
            ms = footage.moments(c, cache / "frames", n=3)
            tiles += [{**m, "query": q} for m in ms]
            if len(tiles) >= 12:
                break
        if len(tiles) >= 12:
            break
    tiles = tiles[:12]
    if not tiles:
        log.append({"tag": tag, "queries": queries, "tiles": 0})
        return []
    sheet = footage.contact_sheet(tiles, cache / "sheets" / f"{tag}.jpg")
    prompt = f"""This contact sheet shows {len(tiles)} numbered frames from candidate video clips for a vertical Short
titled "{d['title']}". The narrator is saying: "{sentence}"
Search queries used: {queries}.
Score EVERY tile 0-10 for how well it SHOWS what is being said: 9-10 the exact subject (that mission, spacecraft,
place, object); 7-8 clearly the right kind of thing and a viewer accepts it; 4-6 loosely related; 0-3 unrelated.
Score 0 for: a title card, logo or slide with text, a person talking to camera, a press conference, a graph or
screenshot, black or blurry frames, letterbox bars, or a different planet/rocket/mission than the one said.
focus_x: where the subject is, 0 = left edge, 0.5 = centre, 1 = right edge (the frame is cropped to portrait).
Return JSON only: {{"picks": [{{"tile": n, "score": s, "focus_x": x, "why": "few words"}}, ...]}} best first, every tile."""
    try:
        res = cli.json_step("broll_pick", prompt, PICK_SCHEMA, images=[sheet], max_tokens=1800)
    except Exception as e:
        log.append({"tag": tag, "error": str(e)[:200]})
        return []
    out = []
    for p in sorted(res["picks"], key=lambda p: -p["score"]):
        i = int(p["tile"]) - 1
        if not 0 <= i < len(tiles) or p["score"] < 6:
            continue
        t = tiles[i]
        key = (t["cand"]["src"], t["cand"]["id"])
        if key in used or any((o["cand"]["src"], o["cand"]["id"]) == key for o in out):
            continue
        out.append({**t, "focus_x": float(p["focus_x"]), "score": p["score"], "why": p.get("why", "")})
        if len(out) >= need:
            break
    log.append({"tag": tag, "queries": queries, "tiles": len(tiles), "picked": [
        {"src": o["cand"]["src"], "id": o["cand"]["id"], "t": o["t"], "score": o["score"], "why": o["why"]} for o in out]})
    return out


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--speed", type=float, default=1.15)
    ap.add_argument("--channel", default="escapevelocity")
    a = ap.parse_args()
    d = json.loads(Path(a.input).read_text())
    out = Path(a.out).resolve()
    (out / "clips").mkdir(parents=True, exist_ok=True)
    cache = out / "cache"
    cli = Client(out, max_usd=0.05)       # LunaRoute only: zero marginal cost; any Claude call would trip this
    t0 = time.time()

    # 1. voice (one paragraph per sentence so every sentence has exact timings)
    paras = [{"id": f"s{i}", "text": s.strip(), "speed": a.speed} for i, s in enumerate(d["narration"])]
    v24, timings = audio.build_voice(paras, a.voice, gap=0.08)
    speech_end = timings[-1]["end"]
    total = speech_end + 0.6
    N = int(math.ceil(total * FPS))

    # 2. shot plan
    pl = plan(cli, d, timings)

    # 3. footage per sentence
    used: set = set()
    log: list = []
    shots = []
    for i, (t, sp) in enumerate(zip(timings, pl["sentences"])):
        dur = t["end"] - t["start"] + (timings[i + 1]["start"] - t["end"] if i + 1 < len(timings) else 0.6)
        n = max(1, min(4, round(dur / 2.0)))
        if dur / n > CUT_MAX:
            n += 1
        got = pick(cli, d, t["text"], sp["queries"], n, used, cache, f"s{i}", log)
        if len(got) < n:
            got += pick(cli, d, t["text"], pl["reserve"], n - len(got), used | {(g["cand"]["src"], g["cand"]["id"]) for g in got},
                        cache, f"s{i}r", log)
        if not got:
            raise RuntimeError(f"no usable footage for sentence {i + 1}: {t['text']!r}")
        for g in got:
            used.add((g["cand"]["src"], g["cand"]["id"]))
        # split the sentence window evenly over the clips found (a single clip may run longer)
        start = t["start"] if i else 0.0
        step = dur / len(got) if i else (dur + t["start"]) / len(got)
        for k, g in enumerate(got):
            shots.append({"from": start + k * step, "len": step, **g})

    # 4. cut each shot from its source (start a little before the judged moment so it lands on it)
    clips = []
    for j, s in enumerate(shots):
        secs = s["len"] + 0.25
        st = max(0.0, s["t"] - secs / 2)
        if s["cand"].get("duration"):
            st = min(st, max(0.0, s["cand"]["duration"] - secs - 0.1))
        name = f"c{j:02d}.mp4"
        footage.cut(s["cand"]["url"], st, secs, s["focus_x"], out / "clips" / name)
        clips.append({"src": f"broll/{out.name}/{name}", "from": int(round(s["from"] * FPS)),
                      "to": int(round((s["from"] + s["len"]) * FPS)), "move": j % 4,
                      "credit": s["cand"]["src"], "id": s["cand"]["id"]})
    clips[-1]["to"] = N
    for x, y in zip(clips, clips[1:]):
        x["to"] = y["from"]

    # 5. callouts on the word they are said
    callouts = []
    for t, sp in zip(timings, pl["sentences"]):
        txt = (sp.get("callout") or "").strip()
        if not txt or len(txt) > 22:
            continue
        cw = audio._norm(sp.get("callout_word") or "")
        w = next((w for w in t["words"] if audio._norm(w["text"]) == cw), None) or t["words"][0]
        f0 = int(w["start"] * FPS)
        callouts.append({"t": txt.upper(), "from": f0, "to": min(int(t["end"] * FPS) + 12, f0 + 75)})

    # 6. captions, end card, sound
    events = audio.caption_events(timings, max_words=3)
    e0 = max(int(timings[-1]["start"] * FPS), N - int(endcard.SECONDS * FPS))
    q = endcard.default_question(a.channel)
    ec = endcard.layout(a.channel, q, e0, N)
    cues = [{"kind": "whoosh", "t": c["from"] / FPS, "level": -20.0} for c in clips[1:] if c["from"] < e0]
    cues += [{"kind": "hit", "t": c["from"] / FPS, "level": -17.0} for c in callouts]
    sfx = audio.sfx_track(cues, total)
    ln = audio.mix(v24, sfx, total, out / "mix.wav")

    props = {"frames": N, "clips": clips, "captions": events, "callouts": callouts, "accent": ACCENT.get(a.channel, "#22D3EE"),
             "endcard": ec, "seed": d["id"], "cap": {"y": 1300, "size": 84}}
    (out / "props.json").write_text(json.dumps(props))
    (out / "plan.json").write_text(json.dumps({"plan": pl, "picks": log}, indent=1))
    (out / "timings.json").write_text(json.dumps(timings, indent=1))

    # 7. render (clips served from motion/public/broll/<run>)
    pub = MOTION / "public/broll" / out.name
    if pub.exists():
        shutil.rmtree(pub)
    shutil.copytree(out / "clips", pub)
    endcard.install_assets()
    (MOTION / "public/fonts").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(FONT, MOTION / "public/fonts/Poppins-ExtraBold.ttf")
    shutil.copyfile(LAB / "assets/grain.png", MOTION / "public/grain.png")
    silent = out / "silent.mp4"
    tr = time.time()
    sh([NPX, "remotion", "render", "src/Root.tsx", "Broll", silent, f"--props={(out / 'props.json').resolve()}",
        f"--frames=0-{N - 1}", f"--concurrency={min(4, os.cpu_count() or 1)}", "--codec=h264", "--crf=18",
        "--pixel-format=yuv420p", "--log=error", "--overwrite"], cwd=MOTION)
    final = out / "final.mp4"
    sh(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", out / "mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-af", "alimiter=limit=0.79:level=false:attack=1:release=50", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", final])
    secs = N / FPS
    sh(["ffmpeg", "-y", "-v", "error", "-i", final, "-vf",
        f"fps=2,scale=216:-1,tile=8x{int(math.ceil(secs * 2 / 8))}", "-frames:v", "1", "-q:v", "3", out / "sheet.jpg"])
    report = {"title": d["title"], "seconds": round(secs, 2), "clips": len(clips),
              "avg_clip_s": round(secs / len(clips), 2), "sources": {k: sum(c["credit"] == k for c in clips) for k in ("nasa", "pixabay")},
              "callouts": [c["t"] for c in callouts], "lufs": ln["I"], "voice": a.voice,
              "render_s": round(time.time() - tr, 1), "total_s": round(time.time() - t0, 1),
              "model_usd": round(cli.spent(), 4)}
    (out / "report.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
