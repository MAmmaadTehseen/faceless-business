"""lab/explain3d/make.py: one 3D explain Short per channel (3D sprint 1, 2026-12-11). Runs on GitHub only.

  prep    checked script (lab/explain3d/scripts.json) -> lux-storyteller narration + word timings -> scene plan
          (plan.py, free LunaRoute) -> shot timeline, hook title, callouts on the spoken word, 2-3 word captions,
          end card -> channel sound kit mix (-14 LUFS) -> props.json
  stills  one real frame per second of the whole Short (one browser) + stills_sheet.jpg
  render  one slice of the frames (parallel GitHub jobs): --chunk k --chunks n
  join    concatenate the slices, mux the mix, 1-fps contact sheet

Nothing is posted. No paid model calls (the planner is LunaRoute glm-5.3, zero marginal cost).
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
sys.path[:0] = [str(LAB / "kit"), str(HERE)]

import numpy as np  # noqa: E402

import audio  # noqa: E402
import endcard  # noqa: E402

FPS = 30
MOTION = REPO / "motion"
NPX = shutil.which("npx") or "npx"
FONT = REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf"

# set -> (models, PBR textures, HDRI); acting object -> extra models; rocket shots -> NASA images (raw: linearised in the shader)
SET_NEEDS = {"meadow": ([], [], "nature"), "comb": ([], [], "home"), "cutaway": ([], [], "home"), "waterworld": ([], [], "lab"),
             "noriaRiver": ([], ["wall_sandstone", "oak_planks", "ground_grass"], "nature"),
             "asbadHill": ([], ["oak_planks"], "nature"),
             "penDesk": ([], [], "lab"), "clockWall": ([], [], "lab"), "deepSpace": ([], [], "lab"), "oceanCut": ([], [], "nature"), "vault": ([], [], "lab"),
             "nightWood": ([], [], "lab"), "gardenGap": ([], [], "nature"), "qanatHill": ([], [], "nature"),
             "tabletop": ([], ["wood_table"], "home"), "studio": ([], [], "lab"),
             "workshop": (["table", "crate", "bookshelf", "jug", "lantern", "bowl"], ["floor_oldwood", "wall_beige"], "oldroom")}
THING_NEEDS = {"bulb": ["bulb"]}
EARTH = "launch3d/earth_day.jpg"
NASA = [f"raw:launch3d/{k}.jpg" for k in ("earth_day", "earth_clouds", "moon_color", "moon_height", "moon_patch_color", "moon_patch_height")]
FOLEY_SET = {"meadow": "nature", "cutaway": "bathroom", "waterworld": "bathroom", "noriaRiver": "river", "asbadHill": "desert", "deepSpace": "planets", "nightWood": "night", "gardenGap": "garden", "qanatHill": "desert"}
# relative render cost per shot (seconds per frame on a runner, measured; used only to cut equal slices)
COST = {"default": 1.0}
try:
    COST.update(json.loads((HERE / "cost.json").read_text()))
except FileNotFoundError:
    pass


def sh(cmd, cwd=None, timeout=7200) -> float:
    t = time.time()
    print("+", " ".join(str(c) for c in cmd)[:300], flush=True)
    subprocess.run([str(c) for c in cmd], check=True, cwd=cwd, timeout=timeout)
    return time.time() - t


def _n(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def voice(sentences: list[str], channel: str, out: Path):
    paras = [{"id": f"s{i}", "text": s, "speed": 0.96 if i == 0 else 1.0, "lead": 0.16 if i else 0.0} for i, s in enumerate(sentences)]
    if os.environ.get("EXPLAIN_VOICE", "lux") == "lux":
        try:
            import luxvoice
            a, tm = luxvoice.build_voice(paras, "lux", gap=0.1, channel=channel)   # channel narrator, storyteller fallback
            (out / "voice_model.txt").write_text(luxvoice.LAST["model"])
            return a, tm
        except Exception as e:  # noqa: BLE001
            print(f"lux failed, Kokoro fallback: {e}", flush=True)
            (out / "voice_model.txt").write_text(f"kokoro fallback ({str(e)[:200]})")
    ch = json.loads((LAB / "explain/channels" / channel / "channel.json").read_text())
    v = ch.get("voice", {}).get("kokoro", "am_michael")
    a, tm = audio.build_voice(paras, v, gap=0.1)
    if not (out / "voice_model.txt").exists():
        (out / "voice_model.txt").write_text(f"kokoro {v}")
    return a, tm


def word_frame(timing: dict, word: str) -> int | None:
    w = next((w for w in timing["words"] if _n(w["text"]).startswith(_n(word)) and _n(word)), None)
    return int(w["start"] * FPS) if w else None


def prep(channel: str, out: Path, use_llm: bool) -> None:
    import plan as planner
    import soundkit
    t0 = time.time()
    script = json.loads((HERE / "scripts.json").read_text())[channel]
    sentences = script["narration"]
    nw = len(" ".join(sentences).split())
    assert 45 <= nw <= 65, f"{channel}: {nw} words (45-65)"
    old = out / "voice_in"                              # the narration of an earlier prep run: reused when the text is the same
    import luxvoice
    vm = (old / "voice_model.txt").read_text() if (old / "voice_model.txt").exists() else ""
    same_voice = "lux-" not in vm or f"lux-{luxvoice.ref_for(channel)[1]} " in vm   # a new channel narrator re-voices
    if same_voice and (old / "voice24.wav").exists() and [t["text"] for t in json.loads((old / "timings.json").read_text())] == sentences:
        import soundfile as sf
        v24, _ = sf.read(old / "voice24.wav", dtype="float32")
        timings = json.loads((old / "timings.json").read_text())
        shutil.copyfile(old / "voice_model.txt", out / "voice_model.txt")
    else:
        v24, timings = voice(sentences, channel, out)
        lead_in = 0.3
        v24 = np.concatenate([np.zeros(int(lead_in * audio.TTS_RATE), np.float32), v24])
        for t in timings:
            t["start"] += lead_in
            t["end"] += lead_in
            for w in t["words"]:
                w["start"] = round(w["start"] + lead_in, 3)
                w["end"] = round(w["end"] + lead_in, 3)
    speech_end = timings[-1]["end"]
    total = speech_end + 1.6                            # end card holds after the last word
    N = int(math.ceil(total * FPS))
    assert 15 <= total <= 29, f"{channel}: {total:.1f} s (15-28)"

    pl = planner.plan(script, channel, out, use_llm)
    props, shots, callouts = timeline(script, channel, timings, pl, N)
    ln = mix_sound(shots, callouts, total, channel, v24, out / "mix.wav")
    import soundfile as sf
    sf.write(out / "voice24.wav", v24, audio.TTS_RATE)  # mix() removes its own copy; the contract job and later runs read this one
    (out / "props.json").write_text(json.dumps(props))
    (out / "timings.json").write_text(json.dumps(timings, indent=1))
    rep = {"channel": channel, "title": script["title"], "words": nw, "seconds": round(N / FPS, 2), "frames": N, "lufs": ln["I"],
           "voice": (out / "voice_model.txt").read_text() if (out / "voice_model.txt").exists() else "?",
           "sound_kit": str(soundkit.kit_dir(channel)), "planner": pl["planner"], "plan_sources": [b["source"] for b in pl["beats"]],
           "plan_rejected": len(pl["rejected"]), "plan_error": pl.get("error"), "plan_missing": pl.get("missing"),
           "shots": [{k: x.get(k) for k in ("name", "kind", "set", "rocket", "cam", "thing", "shows", "label", "from", "to")} for x in shots],
           "prep_s": round(time.time() - t0, 1)}
    (out / "report.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


def timeline(script: dict, channel: str, timings: list[dict], pl: dict, N: int, accent: str | None = None) -> tuple[dict, list, list]:
    """Plan + word timings -> Explain3D props: shot windows (cut a few frames before each sentence, a second shot of a
    beat cuts on its quoted words), callouts on the spoken word, 2-3 word captions, the question hook (off once the
    question is spoken) and the end card. Shared by the samples (prep) and production (lab/motion3d/explain.py)."""
    starts = [0] + [max(0, int(round(t["start"] * FPS)) - 4) for t in timings[1:]]
    ends = starts[1:] + [N]
    shots, callouts = [], []
    for b, (s, e) in zip(pl["beats"], zip(starts, ends)):
        k = len(b["shots"])
        cut = s + (e - s) // 2
        if k == 2:
            q = b["shots"][1].get("shows", "").split()
            f = word_frame(timings[b["beat"]], q[0]) if q else None
            lead = b["shots"][1].get("lead", 3)
            if f and s + 30 < f - lead < e - 30:
                cut = f - lead
        bounds = [s, cut, e] if k == 2 else [s, e]
        for j, sh_ in enumerate(b["shots"]):
            x = json.loads(json.dumps(sh_))
            x["from"], x["to"] = bounds[j], bounds[j + 1]
            if x.get("rocket") == "earthrise":           # "photographed": the shutter closes on the word
                f = word_frame(timings[b["beat"]], "photograph")
                if f is not None and x["from"] <= f < x["to"] - 20:
                    x["flash"] = f
            if x.get("rocket") in ("staging", "staging2"):   # the stage lets go when the voice says so
                f = next((g for g in (word_frame(timings[b["beat"]], w) for w in ("dropp", "separat", "fell", "fall", "let")) if g is not None), None)
                if f is not None and x["from"] <= f < x["to"] - 24:
                    x["cue"] = f
            if x.get("label"):
                f = word_frame(timings[b["beat"]], x["label_word"])
                if f is not None:
                    callouts.append({"t": x["label"], "from": f, "to": min(f + 60, int(timings[b["beat"]]["end"] * FPS) + 2)})   # gone before the next beat: a "1950" stayed on the 2026 cube
            shots.append(x)
    shots = [x for x in shots if x["to"] > x["from"]]
    merged: list[dict] = []
    for x in shots:                                     # the same shot twice in a row plays on instead of restarting
        if merged and merged[-1]["name"] == x["name"]:
            merged[-1]["to"] = x["to"]
        else:
            merged.append(x)
    shots = merged
    for k in range(len(shots) - 1, -1, -1):             # no flash cuts: a shot under 1.1 s gives its time to a neighbour
        if len(shots) > 1 and shots[k]["to"] - shots[k]["from"] < 33:
            if k + 1 < len(shots):
                shots[k + 1]["from"] = shots[k]["from"]
            else:
                shots[k - 1]["to"] = shots[k]["to"]
            del shots[k]
    events = audio.caption_events(timings, max_words=3, max_width=920, width_fn=audio.caps_width)
    hook_to = min(int((timings[0]["end"] + 0.35) * FPS), int(2.8 * FPS))
    hook = {"text": script["hook"], "from": 0, "to": max(hook_to, 60)}
    # a callout never shares the screen with the hook title: it waits until the title has gone (or is dropped)
    for c in callouts:
        c["from"] = max(c["from"], hook["to"] + 2)
    callouts = [c for c in callouts if c["to"] - c["from"] >= 24]
    for a_, b_ in zip(callouts, callouts[1:]):
        a_["to"] = min(a_["to"], b_["from"])
    speech_end = timings[-1]["end"]
    e0 = max(int(speech_end * FPS) - int(0.4 * FPS), N - int(endcard.SECONDS * FPS))
    ec = endcard.layout(channel, endcard.default_question(channel), e0, N)
    models, tex, hdr, img = set(), set(), set(), set()
    for x in shots:
        if x["kind"] == "rocket":
            img |= set(NASA)
            continue
        m_, t_, h = SET_NEEDS[x["set"]]
        th = x.get("thing") or {}
        models |= set(m_); tex |= set(t_); hdr.add(h)
        models |= set(THING_NEEDS.get(th.get("kind", ""), []))
        if th.get("kind") == "globe" or (th.get("kind") == "water" and th.get("mode") == "pour"):
            img.add(EARTH)
    if accent is None:
        accent = json.loads((LAB / "assets/endcard.json").read_text())[channel]["accent"]
    props = {"frames": N, "seed": script["id"], "accent": accent, "shots": shots, "captions": events, "callouts": callouts, "hook": hook,
             "endcard": ec, "cap": {"y": 1340, "size": 80}, "needs": {"models": sorted(models), "tex": sorted(tex), "hdr": sorted(hdr), "img": sorted(img)}}
    return props, shots, callouts


def mix_sound(shots: list, callouts: list, total: float, channel: str, v24, path: Path) -> dict:
    """Channel sound kit bed + whoosh on cuts + hits on callouts/reveals + scene foley under the voice, -14 LUFS."""
    import soundkit
    cues = [{"kind": "whoosh", "t": x["from"] / FPS, "level": -20.0, "seed": j} for j, x in enumerate(shots[1:])]
    cues += [{"kind": "hit", "t": c["from"] / FPS, "level": -19.0} for c in callouts]
    cues += [{"kind": "hit", "t": x["flash"] / FPS, "level": -17.0} for x in shots if x.get("flash")]
    for x in shots:
        sets = {"space"} if x["kind"] == "rocket" else {FOLEY_SET.get(x["set"], x["set"])}
        acts = {"flush"} if (x.get("thing") or {}).get("mode") in ("flush", "pour", "hundred") else set()
        cues.append({"kind": "scene", "t": x["from"] / FPS, "dur": (x["to"] - x["from"]) / FPS, "actions": sorted(acts), "sets": sorted(sets)})
    os.environ.setdefault("EXPLAIN_SOUNDKIT", str(HERE / "sound"))
    sfx = soundkit.track(cues, total, channel, audio.sfx_track)
    return audio.mix(v24, sfx, total, path)


def install() -> None:
    endcard.install_assets()
    (MOTION / "public/fonts").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(FONT, MOTION / "public/fonts/Poppins-ExtraBold.ttf")
    shutil.copyfile(LAB / "assets/grain.png", MOTION / "public/grain.png")


def bundle(out: Path) -> Path:
    install()
    b = out / "bundle"
    if not b.exists():
        sh([NPX, "remotion", "bundle", "src/Root.tsx", f"--out-dir={b}", "--log=error"], cwd=MOTION)
    return b


def stills(out: Path, fps: float = 1.0) -> None:
    """A fast preview: one real frame per second of the whole Short (one browser), as a labelled sheet."""
    from PIL import Image, ImageDraw
    props = json.loads((out / "props.json").read_text())
    b = bundle(out)
    (out / "stills").mkdir(exist_ok=True)
    N = props["frames"]
    frames = [int((k + 0.5) * FPS / fps) for k in range(int(N / FPS * fps)) if int((k + 0.5) * FPS / fps) < N]
    (out / "frames.json").write_text(json.dumps(frames))
    sh(["node", HERE / "stills.mjs", MOTION, b, out / "props.json", out / "frames.json", out / "stills"], cwd=MOTION)
    tw, th, cols = 324, 576, 6
    sheet = Image.new("RGB", (tw * cols, (th + 30) * math.ceil(len(frames) / cols)), (12, 12, 16))
    dr = ImageDraw.Draw(sheet)
    for i, fr in enumerate(frames):
        p = out / "stills" / f"{fr:05d}.jpg"
        if not p.exists():
            continue
        x, y = (i % cols) * tw, (i // cols) * (th + 30)
        sheet.paste(Image.open(p).convert("RGB").resize((tw, th)), (x, y + 30))
        s = next((q for q in props["shots"] if q["from"] <= fr < q["to"]), props["shots"][-1])
        dr.text((x + 6, y + 8), f"{fr / FPS:.1f}s {s['name']}", fill=(230, 230, 230))
    sheet.save(out / "stills_sheet.jpg", quality=90)


def slices(props: dict, chunks: int) -> list[tuple[int, int]]:
    """Frame ranges of about equal render cost."""
    c = np.ones(props["frames"])
    for x in props["shots"]:
        c[x["from"]:x["to"]] = COST.get(x["name"], COST["default"])
    cum = np.concatenate([[0], np.cumsum(c)])
    cuts = [int(np.searchsorted(cum, cum[-1] * k / chunks)) for k in range(chunks + 1)]
    cuts[0], cuts[-1] = 0, props["frames"]
    return [(cuts[k], cuts[k + 1] - 1) for k in range(chunks)]


def render(out: Path, chunk: int, chunks: int, conc: int) -> None:
    props = json.loads((out / "props.json").read_text())
    b = bundle(out)
    gl = os.environ.get("REMOTION_GL", "swangle")
    f0, f1 = slices(props, chunks)[chunk]
    tr = time.time()
    sh([NPX, "remotion", "render", b, "Explain3D", out / f"chunk_{chunk}.mp4", f"--props={out / 'props.json'}", f"--gl={gl}",
        f"--frames={f0}-{f1}", f"--concurrency={conc}", "--codec=h264", "--crf=17", "--pixel-format=yuv420p", "--timeout=300000",
        "--log=error", "--overwrite"], cwd=MOTION)
    (out / f"chunk_{chunk}.json").write_text(json.dumps({"chunk": chunk, "frames": [f0, f1], "render_s": round(time.time() - tr, 1),
                                                         "s_per_frame": round((time.time() - tr) / (f1 - f0 + 1), 2)}))


def join(out: Path, parts: list[Path]) -> None:
    lst = out / "chunks.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    silent = out / "silent.mp4"
    sh(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent])
    final = out / "final.mp4"
    sh(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", out / "mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-af", "alimiter=limit=0.79:level=false:attack=1:release=50", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", final])
    rep = json.loads((out / "report.json").read_text())
    secs = rep.get("seconds") or 30
    sh(["ffmpeg", "-y", "-v", "error", "-i", final, "-vf", f"fps=1,scale=270:-1,tile=6x{int(math.ceil(secs / 6))}",
        "-frames:v", "1", "-q:v", "3", out / "sheet.jpg"])
    rep["final_lufs"] = audio.loudness(final)["I"]
    (out / "report.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["prep", "stills", "render", "join"])
    ap.add_argument("--channel", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--chunk", type=int, default=0)
    ap.add_argument("--chunks", type=int, default=1)
    ap.add_argument("--concurrency", type=int, default=3)
    ap.add_argument("--parts", nargs="*", default=[])
    a = ap.parse_args()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if a.mode == "prep":
        prep(a.channel, out, not a.no_llm)
    elif a.mode == "stills":
        stills(out)
    elif a.mode == "render":
        render(out, a.chunk, a.chunks, a.concurrency)
    else:
        join(out, [Path(p) for p in a.parts])


if __name__ == "__main__":
    main()
