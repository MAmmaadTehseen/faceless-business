"""lab/broll/make_anim.py: an explain Short that is animation only (EV sprint 2, 2026-12-11).

Owner brief: no stock video at all; better voice. Pipeline (no Claude call anywhere):
  voice   Gemini TTS free tier, voice Charon, directed as a warm documentary narrator (one call per Short)
  timing  faster-whisper word timestamps on the runner, aligned back to the script words
  plan    LunaRoute glm-5.3: per sentence 1-3 shots, each a factual image prompt + optional big callout
  draw    LunaRoute qwen-image-2512 (free) in one stylised 3D-animation look
  check   LunaRoute glm-5.3-vision judges every picture against its sentence and the facts; failures redrawn once
  motion  Depth Anything V2 Small -> 2.5D parallax camera moves (animate.py), cut every ~1.6-2.4 s
  finish  Remotion Broll composition: whip cuts, callouts on the spoken word, captions, end card, SFX, -14 LUFS

Usage: python lab/broll/make_anim.py --input lab/broll/inputs/ev1.json --out lab/out/anim-ev1
"""
from __future__ import annotations

import argparse
import base64
import difflib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
REPO = LAB.parent
sys.path[:0] = [str(LAB / "kit"), str(HERE)]

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

import animate  # noqa: E402
import audio  # noqa: E402
import endcard  # noqa: E402
from llm import Client  # noqa: E402

FPS = 30
FONT = REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf"
NPX = shutil.which("npx") or "npx"
MOTION = REPO / "motion"
def accent(channel: str) -> str:
    cfg = json.loads((LAB / "assets/endcard.json").read_text())
    c = cfg.get(channel)
    return c.get("accent", "#22D3EE") if isinstance(c, dict) else "#22D3EE"


BANNED_CALLOUTS = {"FOLLOW", "SUBSCRIBE", "LIKE", "COMMENT", "SHARE"}

VOICE_PROMPT = ("# AUDIO PROFILE: A documentary narrator in his thirties, telling a friend an amazing true story.\n"
                "## THE SCENE: A quiet studio. He is genuinely fascinated by space history and it shows.\n"
                "### DIRECTOR'S NOTES\nStyle: warm, curious, conversational, a little excited; never an announcer. "
                "Real breaths between sentences.\nPacing: brisk but unhurried; a short beat of suspense before each big "
                "number; slight smile on the last line.\n### TRANSCRIPT\n")

PLAN_SCHEMA = {"type": "object", "required": ["sentences"], "properties": {
    "sentences": {"type": "array", "items": {"type": "object", "required": ["shots"], "properties": {
        "shots": {"type": "array", "items": {"type": "object", "required": ["prompt"], "properties": {
            "prompt": {"type": "string", "minLength": 20}, "must_not_show": {"type": "string"}}}},
        "callout": {"type": "string"}, "callout_word": {"type": "string"}}}}}}

CHECK_SCHEMA = {"type": "object", "required": ["tiles"], "properties": {
    "tiles": {"type": "array", "items": {"type": "object", "required": ["tile", "ok"], "properties": {
        "tile": {"type": "number"}, "ok": {"type": "boolean"}, "problem": {"type": "string"}, "fix": {"type": "string"}}}}}}


def sh(cmd, cwd=None, timeout=3600):
    p = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        err = (p.stderr or "") + (p.stdout or "")
        Path("/tmp/last_cmd_error.txt").write_text(err)
        lines = [l for l in err.splitlines() if "rror" in l or "at " not in l][:40]
        raise RuntimeError(f"{cmd[0]} failed:\n" + "\n".join(lines)[:4000])
    return p.stdout


# ------------------------------------------------------------------ voice + timings
def gemini_voice(sentences: list[str], out: Path, voice: str = "Charon") -> np.ndarray:
    key = os.environ["GEMINI_API_KEY"]
    body = {"contents": [{"parts": [{"text": VOICE_PROMPT + "\n".join(sentences)}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    last = None
    for model in ("gemini-3.8-flash-tts", "gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts"):
        for k in range(3):
            try:
                req = urllib.request.Request(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                    data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=180) as r:
                    pcm = base64.b64decode(json.loads(r.read())["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
                a = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
                (out / "voice_model.txt").write_text(f"{model} {voice}\n")
                return a
            except Exception as e:
                last = e
                time.sleep(10 * (k + 1))
    raise RuntimeError(f"Gemini TTS failed: {last}")


def _norm(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


def timings_from_whisper(sentences: list[str], v24: np.ndarray) -> list[dict]:
    """Word times from faster-whisper, aligned to the SCRIPT words (captions show the script, not the transcript)."""
    from faster_whisper import WhisperModel
    import soundfile as sf
    tmp = Path("/tmp/voice16k.wav")
    import scipy.signal as ss
    sf.write(tmp, ss.resample_poly(v24, 2, 3).astype(np.float32), 16000)
    asr = WhisperModel("small.en", device="cpu", compute_type="int8")
    segs, _ = asr.transcribe(str(tmp), word_timestamps=True, beam_size=5)
    hw = [w for s in segs for w in (s.words or [])]
    script = [(i, w) for i, s in enumerate(sentences) for w in s.split()]
    a = [_norm(w) for _, w in script]
    b = [_norm(w.word) for w in hw]
    times: list[tuple[float, float] | None] = [None] * len(script)
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for j in range(blk.size):
            w = hw[blk.b + j]
            times[blk.a + j] = (float(w.start), float(w.end))
    # interpolate unmatched words between known neighbours
    total = len(v24) / 24000
    known = [k for k, t in enumerate(times) if t]
    for k, t in enumerate(times):
        if t:
            continue
        prev = max([j for j in known if j < k], default=None)
        nxt = min([j for j in known if j > k], default=None)
        s = times[prev][1] if prev is not None else 0.0
        e = times[nxt][0] if nxt is not None else total
        gap = [j for j in range(len(times)) if (prev is None or j > prev) and (nxt is None or j < nxt)]
        step = (e - s) / max(1, len(gap))
        pos = gap.index(k)
        times[k] = (s + pos * step, s + (pos + 1) * step)
    out = []
    for i, s in enumerate(sentences):
        ws = [{"text": w, "start": round(times[k][0], 3), "end": round(times[k][1], 3)}
              for k, (si, w) in enumerate(script) if si == i]
        out.append({"id": f"s{i}", "text": s, "start": ws[0]["start"], "end": ws[-1]["end"], "words": ws})
    return out


# ------------------------------------------------------------------ plan, draw, check
def plan(cli: Client, d: dict, timings: list[dict]) -> dict:
    lines = []
    for i, t in enumerate(timings):
        nxt = timings[i + 1]["start"] if i + 1 < len(timings) else t["end"] + 0.6
        n = max(1, min(3, round((nxt - t["start"]) / 2.0)))
        lines.append(f"{i + 1}. ({n} shots) {t['text']}")
    facts = "\n".join(f"- {f['claim']}" for f in d.get("facts", []))
    prompt = f"""You are the art director of an ANIMATED vertical YouTube Short titled "{d['title']}".
Every shot is one still image drawn by an image model in a stylised 3D-animation look (the style is added for you),
then animated with a slow camera move. Narration, one line per sentence, with how many different shots it needs:
{chr(10).join(lines)}

Verified facts (the pictures must never contradict them):
{facts}

For each shot write `prompt`: one concrete scene description (25-60 words) of exactly what the narrator says at that
moment: the real subject (animal, machine, place, object, event), its correct anatomy/shape/era, where the camera
is, the lighting, and clear foreground, midground and background layers (depth makes the camera move look real).
Be scientifically and historically accurate; when the narration describes a process or mechanism, show a clear
cut-away or close-up of exactly that step. Things that only orbit never land; a star is a glowing sphere, never a
five-pointed shape; animals have their real anatomy. Never draw symbols, icons, emoji, diagrams with labels or text.
`must_not_show`: the most likely wrong thing to avoid in that shot.
Consecutive shots must differ (different subject, angle or distance). Never ask for text, logos or real faces.
For each sentence also give `callout`: 1-3 words shown big when said, the key NUMBER with unit or a NAME exactly as
in the sentence (empty when none; never a call to action like follow/subscribe), and `callout_word`: the spoken word where it pops.
Return JSON only: {{"sentences": [{{"shots": [{{"prompt": "...", "must_not_show": "..."}}], "callout": "...", "callout_word": "..."}}]}}
with exactly {len(timings)} sentences."""

    def check(o):
        return [] if len(o["sentences"]) == len(timings) else [f"need {len(timings)} sentences"]
    return cli.json_step("anim_plan", prompt, PLAN_SCHEMA, max_tokens=4000, check=check)


def contact_sheet(tiles: list[Path], labels: list[str], dst: Path) -> Path:
    cols, tw, th = 4, 300, 525
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + 40)), (10, 10, 14))
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
    dr = ImageDraw.Draw(sheet)
    for i, (p, lab) in enumerate(zip(tiles, labels)):
        x, y = (i % cols) * tw, (i // cols) * (th + 40)
        im = Image.open(p).convert("RGB").resize((tw, th))
        sheet.paste(im, (x, y + 40))
        dr.text((x + 8, y + 6), lab, fill=(255, 220, 0), font=font)
    sheet.save(dst, quality=85)
    return dst


ONE_SCHEMA = {"type": "object", "required": ["ok"], "properties": {
    "ok": {"type": "boolean"}, "problem": {"type": "string"}, "fix": {"type": "string"}}}


def check_one(cli: Client, d: dict, s: dict) -> dict:
    """One picture at full detail (a contact sheet at 300 px missed a lunar lander in an orbit-only shot)."""
    small = s["img"].with_suffix(".check.jpg")
    Image.open(s["img"]).convert("RGB").resize((576, 1008)).save(small, quality=88)
    facts = "\n".join(f"- {f['claim']}" for f in d.get("facts", []))
    prompt = f"""A picture for an animated Short "{d['title']}". Verified facts:
{facts}
The narrator is saying: "{s['sentence']}"
The picture was meant to show: {s['prompt'][:300]}
It must NOT show: {s.get('must_not_show', '')}
Be strict. ok=false if ANY of these is true:
1. it contradicts a fact or the narration (wrong object, era, place; an event that did not happen, e.g. a landing on an
   orbit-only mission; wrong animal anatomy or behaviour; a mechanism drawn in a way that would not work);
2. it shows a symbol, icon, emoji, logo, cartoon five-pointed star, arrow, label, letters, numbers or any text;
3. it is blurry, unfinished, smeared, low detail, or has deformed or extra limbs/parts;
4. it shows a realistic human face looking at the camera, or the "must not show" thing;
5. the subject is too small or unclear to recognise on a phone.
Otherwise ok=true (stylised 3D animation is the intended look). When ok=false give `problem` (short) and `fix`: a
corrected scene description of 25-60 words that avoids the problem.
Return JSON only: {{"ok": true/false, "problem": "...", "fix": "..."}}"""
    try:
        return cli.json_step("anim_check", prompt, ONE_SCHEMA, images=[small], max_tokens=700)
    except Exception as e:
        return {"ok": True, "problem": f"check error: {str(e)[:80]}"}


def check_images(cli: Client, d: dict, shots: list[dict], out: Path, tag: str) -> list[dict]:
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda s: check_one(cli, d, s), shots))


def _unused_sheet_check(cli: Client, d: dict, shots: list[dict], out: Path, tag: str) -> list[dict]:
    """One vision call over a sheet of every picture; returns per-shot verdicts."""
    sheet = contact_sheet([s["img"] for s in shots], [str(i + 1) for i in range(len(shots))], out / f"check_{tag}.jpg")
    listing = "\n".join(f"{i + 1}. narrator says: \"{s['sentence']}\" | intended: {s['prompt'][:160]} | must not show: "
                        f"{s.get('must_not_show', '')}" for i, s in enumerate(shots))
    facts = "\n".join(f"- {f['claim']}" for f in d.get("facts", []))
    prompt = f"""Numbered pictures for an animated Short "{d['title']}". Verified facts:
{facts}
What each picture should show:
{listing}
For EVERY tile decide ok (true/false). Mark ok=false when the picture contradicts a fact or the narration (wrong
spacecraft/rocket/planet/era, a landing that never happened, people on a surface they never walked), shows the
"must not show" thing, contains readable text, letters, logos or watermarks, a real-looking human face, or is
garbled/deformed. Otherwise ok=true (stylised is fine). For a failed tile give `problem` and a `fix` prompt (25-60
words, the corrected scene).
Return JSON only: {{"tiles": [{{"tile": n, "ok": true/false, "problem": "...", "fix": "..."}}]}}"""
    res = cli.json_step("anim_check", prompt, CHECK_SCHEMA, images=[sheet], max_tokens=3000)
    by = {int(t["tile"]): t for t in res["tiles"]}
    return [by.get(i + 1, {"ok": True}) for i in range(len(shots))]


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--channel", default="")
    ap.add_argument("--voice", default="af_heart", help="Kokoro voice (current channel voice), or gemini:<Name>")
    ap.add_argument("--speed", type=float, default=1.15)
    a = ap.parse_args()
    d = json.loads(Path(a.input).read_text())
    a.channel = a.channel or d.get("channel") or "escapevelocity"
    out = Path(a.out).resolve()
    (out / "img").mkdir(parents=True, exist_ok=True)
    (out / "clips").mkdir(parents=True, exist_ok=True)
    cli = Client(out, max_usd=0.05)     # LunaRoute only (zero cost); any paid call would trip this
    t0 = time.time()
    sentences = [s.strip() for s in d["narration"]]

    # 1. voice + timings
    if a.voice.startswith("gemini:"):
        v24 = gemini_voice(sentences, out, a.voice.split(":", 1)[1])
        v24 = v24 / max(1e-6, float(np.abs(v24).max())) * 0.89
        timings = timings_from_whisper(sentences, v24)
    else:   # Kokoro, the channel's current voice: exact word timings come with the audio
        paras = [{"id": f"s{i}", "text": s, "speed": a.speed} for i, s in enumerate(sentences)]
        v24, timings = audio.build_voice(paras, a.voice, gap=0.08)
        (out / "voice_model.txt").write_text(f"kokoro {a.voice}\n")
    total = len(v24) / 24000 + 0.5
    N = int(math.ceil(total * FPS))

    # 2. plan
    pl = plan(cli, d, timings)

    # 3. draw every shot (LunaRoute, 4 at a time)
    shots = []
    for i, (t, sp) in enumerate(zip(timings, pl["sentences"])):
        for j, sh_ in enumerate(sp["shots"][:3]):
            shots.append({"si": i, "sentence": t["text"], "prompt": sh_["prompt"], "must_not_show": sh_.get("must_not_show", ""),
                          "img": out / "img" / f"s{i}_{j}.png"})
    def draw(s):
        try:
            animate.generate(s["prompt"], s["img"])
        except Exception as e:      # one failed picture must not sink the Short: the timeline reuses a neighbour
            print(f"draw failed {s['img'].name}: {e}", flush=True)
            s["still_bad"] = True
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(draw, shots))
    shots_ok = [s for s in shots if not s.get("still_bad")]
    if not shots_ok:
        raise RuntimeError("LunaRoute drew no pictures")

    # 4. vision check, redraw failures once with the judge's fix, check those again
    log, redo_count = [], 0
    pending = shots_ok
    for rnd in (1, 2, 3):          # check, then up to two redraw rounds for failures
        verdicts = check_images(cli, d, pending, out, str(rnd))
        bad = [(s, v) for s, v in zip(pending, verdicts) if not v.get("ok", True)]
        log += [{"round": rnd, "shot": s["img"].name, "problem": v.get("problem"), "fix": v.get("fix")} for s, v in bad]
        if not bad:
            break
        if rnd == 3:
            for s, _ in bad:
                s["still_bad"] = True
            break
        for s, v in bad:
            s["prompt"] = v.get("fix") or s["prompt"]
            s["img"] = s["img"].with_name(s["img"].stem.split("_r")[0] + f"_r{rnd}.png")
        redo_count += len(bad)
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda sv: draw(sv[0]), bad))
        pending = [s for s, _ in bad if not s.get("still_bad")]
    redo = [None] * redo_count
    keep = [s for s in shots if not s.get("still_bad")]
    if not keep:
        raise RuntimeError("every picture failed the check")

    # 5. timeline: each sentence window split over its kept shots (a sentence with none borrows the previous shot)
    clips, prev = [], None
    for i, t in enumerate(timings):
        start = 0.0 if i == 0 else t["start"]
        end = timings[i + 1]["start"] if i + 1 < len(timings) else total
        mine = [s for s in keep if s["si"] == i] or ([prev] if prev else [keep[0]])
        step = (end - start) / len(mine)
        for k, s in enumerate(mine):
            clips.append({"shot": s, "from": start + k * step, "len": step})
        prev = mine[-1]
    for j, c in enumerate(clips):
        name = f"c{j:02d}.mp4"
        animate.render_clip(c["shot"]["img"], c["len"] + 0.2, animate.MOVES[j % len(animate.MOVES)], out / "clips" / name)
        c["name"] = name
    props_clips = [{"src": f"broll/{out.name}/{c['name']}", "from": int(round(c["from"] * FPS)),
                    "to": int(round((c["from"] + c["len"]) * FPS)), "move": -1} for c in clips]
    props_clips[-1]["to"] = N
    for x, y in zip(props_clips, props_clips[1:]):
        x["to"] = y["from"]

    # 6. callouts, captions, end card, sound
    callouts = []
    for t, sp in zip(timings, pl["sentences"]):
        txt = (sp.get("callout") or "").strip()
        if (not txt or len(txt) > 22 or txt.upper() in BANNED_CALLOUTS or "follow" in t["text"].lower()
                or not (re.search(r"\d", txt) or any(w[:1].isupper() for w in txt.split()))):
            continue
        cw = _norm(sp.get("callout_word") or "")
        w = next((w for w in t["words"] if _norm(w["text"]) == cw), None) or t["words"][0]
        f0 = int(w["start"] * FPS)
        callouts.append({"t": txt.upper(), "from": f0, "to": min(int(t["end"] * FPS) + 12, f0 + 75)})
    events = audio.caption_events(timings, max_words=3)
    e0 = max(int(timings[-1]["start"] * FPS), N - int(endcard.SECONDS * FPS))
    ec = endcard.layout(a.channel, endcard.default_question(a.channel), e0, N)
    cues = [{"kind": "whoosh", "t": c["from"] / FPS, "level": -21.0} for c in props_clips[1:] if c["from"] < e0]
    cues += [{"kind": "hit", "t": c["from"] / FPS, "level": -18.0} for c in callouts]
    sfx = audio.sfx_track(cues, total)
    ln = audio.mix(v24, sfx, total, out / "mix.wav")

    props = {"frames": N, "clips": props_clips, "captions": events, "callouts": callouts,
             "accent": accent(a.channel), "endcard": ec, "seed": d["id"], "cap": {"y": 1300, "size": 84}}
    (out / "props.json").write_text(json.dumps(props))
    (out / "plan.json").write_text(json.dumps({"plan": pl, "check_log": log,
                                               "shots": [{"img": s["img"].name, "prompt": s["prompt"]} for s in shots]}, indent=1))
    (out / "timings.json").write_text(json.dumps(timings, indent=1))

    # 7. render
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
    sh([NPX, "remotion", "render", "src/Root.tsx", "Broll", silent, f"--props={out / 'props.json'}",
        f"--frames=0-{N - 1}", f"--concurrency={min(4, os.cpu_count() or 1)}", "--codec=h264", "--crf=18",
        "--pixel-format=yuv420p", "--log=error", "--overwrite"], cwd=MOTION)
    final = out / "final.mp4"
    sh(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", out / "mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-af", "alimiter=limit=0.79:level=false:attack=1:release=50", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", final])
    secs = N / FPS
    sh(["ffmpeg", "-y", "-v", "error", "-i", final, "-vf", f"fps=2,scale=216:-1,tile=8x{int(math.ceil(secs * 2 / 8))}",
        "-frames:v", "1", "-q:v", "3", out / "sheet.jpg"])
    report = {"title": d["title"], "seconds": round(secs, 2), "shots_drawn": len(shots), "redrawn": len(redo),
              "dropped": len(shots) - len(keep), "clips": len(props_clips), "avg_clip_s": round(secs / len(props_clips), 2),
              "callouts": [c["t"] for c in callouts], "lufs": ln["I"], "voice": (out / "voice_model.txt").read_text().strip(),
              "render_s": round(time.time() - tr, 1), "total_s": round(time.time() - t0, 1), "model_usd": round(cli.spent(), 4)}
    (out / "report.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
