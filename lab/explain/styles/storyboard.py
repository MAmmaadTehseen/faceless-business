"""Storyboard cartoons (2026-12-14): the cartoon style for a data file that brings its own `storyboard`.

The older cartoon (lab/explain/acting.py) casts stock people in stock sets. Here every Short has scenes drawn for its own
lines (motion/src/lab/story2d/*.tsx, composition Story2D): what a sentence names is on screen and does what it says.

  d["storyboard"] = [{"beat": 0, "scene": "bw.wall", "at": "curtains" (optional: cut on this spoken word of the beat),
                      "cues": {"name": "word"}, "label": "1401" (text drawn inside the scene), "cut": "whip|flash|none",
                      "sfx": [{"file": "howitworksdrawn/hit_pop", "at": "word" | 0.4, "db": -8}]}]

Rules (errors(), code only): every beat has a shot and starts with one; cut and cue words are really said in that beat;
drawn numbers pass daily.number_errors like spoken ones. timeline() also refuses a shot longer than MAX_SHOT_S.

  python lab/explain/styles/storyboard.py preview --data <golive_data name> --out out/x    (GitHub; estimated voice timing)
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

EXPLAIN = Path(__file__).resolve().parents[1]
LAB = EXPLAIN.parent
REPO = LAB.parent
sys.path[:0] = [str(EXPLAIN), str(LAB / "kit"), str(LAB / "explain3d")]

MOTION = REPO / "motion"
SOUND = LAB / "explain3d" / "sound"
FPS = 30
MIN_SHOT, MAX_SHOT_S = 27, 4.8          # a shot under 0.9 s joins its neighbour; a longer one than 4.8 s looks static
HOOK_S = 2.9                            # the title leaves after about three seconds


def _n(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _says(text: str, word: str) -> bool:
    return any(_n(w).startswith(_n(word)) for w in text.split()) if _n(word) else False


def errors(d: dict) -> list[str]:
    sb, beats = d.get("storyboard") or [], d.get("beats") or []
    errs = []
    last = -1
    for i, s in enumerate(sb):
        b = s.get("beat", -1)
        if not 0 <= b < len(beats):
            errs.append(f"storyboard {i}: no beat {b}")
            continue
        if b < last or b > last + 1:
            errs.append(f"storyboard {i}: beat {b} out of order")
        if b != last and s.get("at"):
            errs.append(f"storyboard {i}: the first shot of beat {b} starts with the beat (no 'at')")
        if b == last and not s.get("at"):
            errs.append(f"storyboard {i}: a second shot of beat {b} needs the word it cuts on ('at')")
        last = b
        words = [s["at"]] if s.get("at") else []
        words += list((s.get("cues") or {}).values()) + [x["at"] for x in s.get("sfx") or [] if isinstance(x.get("at"), str)]
        errs += [f"storyboard {i}: {w!r} is not said in beat {b}" for w in words if not _says(beats[b]["say"], w)]
        errs += [f"storyboard {i}: no sound {x['file']}" for x in s.get("sfx") or [] if not (SOUND / f"{x['file']}.ogg").exists()]
    if last != len(beats) - 1:
        errs.append("storyboard does not cover every beat")
    return errs


def _word(timing: dict, word: str) -> float | None:
    w = next((w for w in timing["words"] if _n(w["text"]).startswith(_n(word))), None)
    return w["start"] if w else None


def balance(shots: list[dict]) -> None:
    """The real voice can say a short line faster than the preview guessed: a shot under MIN_SHOT borrows up to 0.4 s from
    the longer of its neighbours (the cut moves a little off the word), so one quick sentence never costs the whole style."""
    for k, x in enumerate(shots):
        need = MIN_SHOT - (x["to"] - x["from"])
        near = sorted((j for j in (k - 1, k + 1) if 0 <= j < len(shots)), key=lambda j: shots[j]["from"] - shots[j]["to"])
        for j in near:
            give = min(need, 12, shots[j]["to"] - shots[j]["from"] - MIN_SHOT)
            if need <= 0 or give <= 0:
                continue
            if j < k:
                shots[j]["to"] = x["from"] = x["from"] - give
            else:
                shots[j]["from"] = x["to"] = x["to"] + give
            need -= give


def timeline(d: dict, timings: list[dict], N: int, accent: str) -> dict:
    import audio
    import endcard
    errs = errors(d)
    if errs:
        raise ValueError(f"storyboard: {errs[:6]}")
    starts = [0] + [max(0, int(round(t["start"] * FPS)) - 4) for t in timings[1:]]
    shots = []
    for s in d["storyboard"]:
        t = timings[s["beat"]]
        fr = int(_word(t, s["at"]) * FPS) - 3 if s.get("at") else starts[s["beat"]]
        shots.append({"from": fr, "scene": s["scene"], "mode": s.get("mode", ""), "label": s.get("label", ""), "cut": s.get("cut", "none"),
                      "cues": {k: int(_word(t, w) * FPS) for k, w in (s.get("cues") or {}).items()}, "_s": s, "_t": t})
    for a, b in zip(shots, shots[1:]):
        a["to"] = b["from"]
    speech_end = timings[-1]["end"]
    e0 = max(int(speech_end * FPS) - int(0.4 * FPS), N - int(endcard.SECONDS * FPS))
    shots[-1]["to"] = N
    balance(shots)
    short = [x["scene"] for x in shots if x["to"] - x["from"] < MIN_SHOT - 5]
    long = [f"{x['scene']} {(min(x['to'], e0) - x['from']) / FPS:.1f}s" for x in shots if (min(x["to"], e0) - x["from"]) / FPS > MAX_SHOT_S]
    if short or long:
        raise ValueError(f"storyboard timing: too short {short}, too long {long}")
    sfx = []
    for x in shots:
        s, t = x.pop("_s"), x.pop("_t")
        for q in s.get("sfx") or []:
            at = _word(t, q["at"]) if isinstance(q["at"], str) else (x["from"] + q["at"] * (x["to"] - x["from"])) / FPS
            sfx.append({"file": q["file"], "t": round(at, 3), "db": q.get("db", -8), "len": q.get("len", 1.6)})
    hook_to = max(60, min(int((timings[0]["end"] + 0.35) * FPS), int(HOOK_S * FPS)))
    pubs = list(dict.fromkeys(s.get("publisher") or s["name"] for s in d["sources"]))[:2]
    q = d.get("end_question") or endcard.default_question(d["channel"])
    return {"frames": N, "seed": d["id"], "accent": accent, "shots": shots, "captions": audio.caption_events(timings, max_words=3, max_width=920, width_fn=audio.caps_width),
            "hook": {"text": d["hook_title"], "from": 0, "to": hook_to}, "endcard": endcard.layout(d["channel"], q, e0, N),
            "cap": {"y": 1340, "size": 80}, "sources": [{"t": ("Sources: " if len(pubs) > 1 else "Source: ") + ", ".join(pubs), "from": hook_to, "to": N}], "_sfx": sfx}


def mix(props: dict, sfx: list[dict], channel: str, v24, path: Path) -> dict:
    """Channel bed, a transition on each whip cut, and the storyboard's own recordings under the voice (-14 LUFS)."""
    import numpy as np
    import audio
    import soundkit
    os.environ.setdefault("EXPLAIN_SOUNDKIT", str(SOUND))
    total = props["frames"] / FPS
    cues = [{"kind": "whoosh", "t": s["from"] / FPS, "level": -20.0, "seed": i} for i, s in enumerate(props["shots"]) if i and s["cut"] == "whip"]
    buf = soundkit.track(cues, total, channel, audio.sfx_track)
    for x in sfx:
        y = soundkit._load(str(SOUND / f"{x['file']}.ogg"))[: int(x["len"] * audio.RATE)].copy()
        k = min(len(y) // 3, int(0.12 * audio.RATE))
        if k:
            y[-k:] *= np.linspace(1, 0, k, dtype=np.float32)
        a = int(x["t"] * audio.RATE)
        e = min(len(buf), a + len(y))
        if e > a:
            buf[a:e] += y[: e - a] * 10 ** (x["db"] / 20)
    return audio.mix(v24, buf, total, path)


def _sh(cmd, timeout=3000, cwd=None):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout, cwd=cwd)
    if p.returncode:
        raise RuntimeError(f"{' '.join(map(str, cmd))[:160]} failed: {(p.stderr or p.stdout)[-1800:]}")


def remotion(props: dict, out: Path, video: Path, scale: float = 1.0, timeout: float = 2400) -> None:
    import make as mk3   # lab/explain3d/make.py: fonts, end card marks, bundle
    if not (MOTION / "node_modules" / "remotion").exists():
        _sh(["npm", "ci", "--no-audit", "--no-fund"], 1800, MOTION)
    _sh([mk3.NPX, "remotion", "browser", "ensure"], 900, MOTION)
    (out / "props.json").write_text(json.dumps(props))
    b = mk3.bundle(out)
    _sh([mk3.NPX, "remotion", "render", b, "Story2D", video, f"--props={out / 'props.json'}", f"--concurrency={max(1, min(4, os.cpu_count() or 2))}",
         f"--scale={scale}", "--codec=h264", "--crf=17", "--pixel-format=yuv420p", "--log=error", "--overwrite"], timeout, MOTION)


def render(job, name: str, t0: float):
    """Job (lab/explain/styles) -> Result. Same narration, checks and sheet as every other style."""
    import numpy as np
    import soundfile as sf
    import audio
    from styles import finish_from_video
    v = job.voice()
    work = job.work(name)
    total = max(float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(v["mix"])],
                                     capture_output=True, text=True).stdout.strip() or 0), v["timings"][-1]["end"] + 1.6)
    props = timeline(job.data, v["timings"], int(math.ceil(total * FPS)), job.look()["accent"])
    sfx = props.pop("_sfx")
    y, sr = sf.read(str(v["wav"]), dtype="float32")
    if y.ndim > 1:
        y = y.mean(axis=1)
    if sr != audio.TTS_RATE:
        k = int(round(len(y) * audio.TTS_RATE / sr))
        y = np.interp(np.linspace(0, len(y) - 1, k), np.arange(len(y)), y).astype(np.float32)
    mix(props, sfx, job.channel, y, work / "mix2d.wav")
    silent, final = work / "silent.mp4", work / "final2d.mp4"
    tr = time.time()
    remotion(props, work, silent, timeout=max(300.0, job.timeout_s - (time.time() - t0)))
    _sh(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", work / "mix2d.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
         "-af", "alimiter=limit=0.79:level=false:attack=1:release=50", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", final])
    meta = {"composition": "Story2D", "render_s": round(time.time() - tr, 1), "shots": [{k: s[k] for k in ("scene", "from", "to")} for s in props["shots"]]}
    (work / "meta2d.json").write_text(json.dumps(meta, indent=1))
    return finish_from_video(job, final, name, meta, t0)


def estimated(beats: list[dict], wps: float = 2.85) -> list[dict]:
    """Word timings without a voice (preview only): longer words take longer, sentences end with a short stop."""
    t, res = 0.15, []
    for i, b in enumerate(beats):
        ws = b["say"].split()
        mean = sum(len(w) for w in ws) / len(ws)
        words, s0 = [], t
        for w in ws:
            k = (0.55 + 0.45 * len(w) / mean) / wps
            words.append({"text": w, "start": round(t, 3), "end": round(t + k * 0.95, 3)})
            t += k + (0.22 if w[-1] in ".?!" else 0.08 if w[-1] == "," else 0)
        res.append({"id": f"b{i}", "text": b["say"], "start": s0, "end": words[-1]["end"], "words": words})
    return res


def preview(name: str, out: Path) -> None:
    """A half-size silent video and a 3-frames-a-second sheet of a committed data file. No voice, no models."""
    out.mkdir(parents=True, exist_ok=True)
    d = json.loads((EXPLAIN / "golive_data" / f"{name}.json").read_text())
    cfg = json.loads((EXPLAIN / "channels" / d["channel"] / "channel.json").read_text())
    tm = estimated(d["beats"])
    props = timeline(d, tm, int(math.ceil((tm[-1]["end"] + 1.6) * FPS)), "#" + "".join(f"{x:02X}" for x in cfg["style"]["accent"]))
    props.pop("_sfx")
    remotion(props, out, out / "preview.mp4", scale=0.5)
    _sh(["ffmpeg", "-y", "-v", "error", "-i", out / "preview.mp4", "-vf", "fps=2,scale=270:-1,tile=8x8:padding=4", "-frames:v", "1", "-q:v", "4", out / "sheet.jpg"])
    (out / "shots.json").write_text(json.dumps([{k: s[k] for k in ("scene", "from", "to")} for s in props["shots"]], indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["preview"])
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    preview(a.data, Path(a.out).resolve())
