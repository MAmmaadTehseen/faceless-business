"""lab/broll/make_anim.py: an explain Short that is animation only (EV sprint 2, 2026-12-11).

Owner brief: no stock video at all; better voice. Pipeline (no Claude call anywhere):
  voice   Gemini TTS free tier, voice Charon, directed as a warm documentary narrator (one call per Short)
  timing  faster-whisper word timestamps on the runner, aligned back to the script words
  plan    LunaRoute glm-5.3: per sentence 1-3 shots, each a factual image prompt + optional big callout
  draw    LunaRoute qwen-image-2512 (free) in one stylised 3D-animation look
  check   LunaRoute glm-5.3-vision judges every picture against its sentence and the facts; failures redrawn once
  motion  Depth Anything V2 Small -> 2.5D parallax camera moves (animate.py), cut every ~1.6-2.4 s
  finish  Remotion Broll composition: whip cuts, callouts on the spoken word, captions, end card, SFX, -14 LUFS

Sprint 4 (2026-12-11): narrator = LuxTTS cloning our Qwen-designed "storyteller" voice (Kokoro fallback), timings
from faster-whisper per sentence; the plan gives every shot a key fact, a must-not-show and yes/no checks, and the
image prompt carries both; the check describes first, answers the checks, and the CODE fails wrong answers, faces
and judge errors; inputs carry `screen_question` (shown from frame 0), `spoken` forms and `do_not_show`; no end
card by default (loop ending); cuts are a sharp punch-in (no blur/flash); every frame is scanned for blank/soft frames.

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
        "shots": {"type": "array", "items": {"type": "object", "required": ["prompt", "key_fact", "must_not_show", "checks"],
                                             "properties": {
            "prompt": {"type": "string", "minLength": 20}, "key_fact": {"type": "string", "minLength": 8},
            "must_not_show": {"type": "string", "minLength": 4},
            "checks": {"type": "array", "items": {"type": "object", "required": ["q", "expect"], "properties": {
                "q": {"type": "string", "minLength": 8}, "expect": {"type": "string", "enum": ["yes", "no"]}}}}}}},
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


_ASR = None


def _asr_words(a24: np.ndarray) -> list:
    """faster-whisper word timestamps for a 24 kHz clip."""
    global _ASR
    from faster_whisper import WhisperModel
    import scipy.signal as ss
    if _ASR is None:
        _ASR = WhisperModel("small.en", device="cpu", compute_type="int8")
    segs, _ = _ASR.transcribe(ss.resample_poly(a24, 2, 3).astype(np.float32), word_timestamps=True, beam_size=5,
                              language="en")
    return [w for s in segs for w in (s.words or [])]


def _align(words: list[str], hw: list, total: float, lo: float = 0.0) -> list[tuple[float, float]]:
    """Script words -> (start, end) from ASR words (difflib match; unmatched words interpolated between known
    neighbours, never outside [lo, total])."""
    a = [_norm(w) for w in words]
    b = [_norm(w.word) for w in hw]
    times: list[tuple[float, float] | None] = [None] * len(words)
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for j in range(blk.size):
            w = hw[blk.b + j]
            times[blk.a + j] = (float(w.start), float(w.end))
    known = [k for k, t in enumerate(times) if t]
    for k, t in enumerate(times):
        if t:
            continue
        prev = max([j for j in known if j < k], default=None)
        nxt = min([j for j in known if j > k], default=None)
        s = times[prev][1] if prev is not None else lo
        e = times[nxt][0] if nxt is not None else total
        gap = [j for j in range(len(times)) if (prev is None or j > prev) and (nxt is None or j < nxt)]
        step = (e - s) / max(1, len(gap))
        pos = gap.index(k)
        times[k] = (s + pos * step, s + (pos + 1) * step)
    return times


def spoken_form(text: str, subs: dict) -> str:
    for k in sorted(subs, key=len, reverse=True):
        text = text.replace(k, subs[k])
    return text


def _speech_bounds(a: np.ndarray, sr: int) -> tuple[int, int]:
    win = int(0.01 * sr)
    n = max(1, len(a) // win)
    rms = np.sqrt((a[: n * win].reshape(n, win) ** 2).mean(axis=1))
    loud = np.nonzero(rms > 0.03 * (rms.max() or 1))[0]
    if not len(loud):
        return 0, len(a)
    return int(loud[0] * win), int((loud[-1] + 1) * win)


def lux_voice(sentences: list[str], subs: dict, out: Path, speed: float = 1.05) -> tuple[np.ndarray, list[dict]]:
    """Sprint 4 narrator: LuxTTS cloning our Qwen-designed "storyteller" voice (lab/broll/lux_say.py in /tmp/luxenv).
    Word timings: faster-whisper per sentence, aligned to the SCRIPT words (captions show the script)."""
    import scipy.signal as ss
    import soundfile as sf
    wd = out / "lux"
    wd.mkdir(parents=True, exist_ok=True)
    (wd / "text.json").write_text(json.dumps([spoken_form(s, subs) for s in sentences]))
    py = os.environ.get("LUX_PYTHON", "/tmp/luxenv/bin/python")
    res = sh([py, HERE / "lux_say.py", "--ref", LAB / "assets/voices/storyteller.wav", "--text", wd / "text.json",
              "--out", wd, "--speed", speed], timeout=1800)
    print("lux:", res.strip().splitlines()[-1] if res.strip() else "", flush=True)
    pieces, timings, t0 = [], [], 0.0
    gap = np.zeros(int(0.12 * 24000), np.float32)
    for i, s in enumerate(sentences):
        a48, sr = sf.read(wd / f"s{i}.wav", dtype="float32")
        a = ss.resample_poly(a48, 1, 2).astype(np.float32) if sr == 48000 else a48
        b0, b1 = _speech_bounds(a, 24000)
        a = a[max(0, b0 - int(0.04 * 24000)): min(len(a), b1 + int(0.08 * 24000))].copy()
        k = min(len(a), int(0.03 * 24000))
        a[-k:] *= np.linspace(1, 0, k, dtype=np.float32)
        dur = len(a) / 24000
        words = s.split()
        tm = _align(words, _asr_words(a), dur)
        timings.append({"id": f"s{i}", "text": s, "start": round(t0 + tm[0][0], 3), "end": round(t0 + dur, 3),
                        "words": [{"text": w, "start": round(t0 + x, 3), "end": round(t0 + y, 3)}
                                  for w, (x, y) in zip(words, tm)]})
        pieces += [a, gap]
        t0 += dur + len(gap) / 24000
    v = np.concatenate(pieces[:-1])
    (out / "voice_model.txt").write_text("luxtts lux-storyteller (Qwen VoiceDesign ref) + faster-whisper small.en timings\n")
    return v / max(1e-6, float(np.abs(v).max())) * 0.89, timings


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
    dns = "\n".join(f"- {x}" for x in d.get("do_not_show", [])) or "- (none listed)"
    prompt = f"""You are the art director of an ANIMATED vertical YouTube Short titled "{d['title']}".
Every shot is one still image drawn by an image model in a stylised 3D-animation look (the style is added for you),
then animated with a slow camera move. Narration, one line per sentence, with how many different shots it needs:
{chr(10).join(lines)}

Verified facts (the pictures must never contradict them):
{facts}

Known wrong pictures for this story (NEVER describe these; image models draw them by default):
{dns}

REAL PEOPLE: never show the face of a real, named person (scientist, astronaut, inventor, officer, ruler). Show their
hands at work, a silhouette against a window, the back of their head, a helmet with the visor down, or the object
they made. Never show any clearly visible human face at all; people appear only from behind, as silhouettes, as hands,
or far away. The image model also tends to swap the subject for a human (e.g. a ballerina for a "dancing" bee):
always name the real subject explicitly.
HISTORY: the right era, vehicle, clothing and place for the exact moment the narrator describes; say what really
happened in plain words (e.g. "docked to the command module, in space, far above the Moon") instead of leaving it open.

For each shot write `prompt`: one concrete scene description (25-60 words) of exactly what the narrator says at that
moment: the real subject (animal, machine, place, object, event), its correct anatomy/shape/era, where the camera
is, the lighting, and clear foreground, midground and background layers (depth makes the camera move look real).
Be scientifically and historically accurate; when the narration describes a process or mechanism, show a clear
cut-away or close-up of exactly that step. Things that only orbit never land; a star is a glowing sphere, never a
five-pointed shape; animals have their real anatomy. Never draw symbols, icons, emoji, diagrams with labels or text.
`key_fact`: one plain sentence of the fact this shot must get right (what really happened / correct shape or era).
`must_not_show`: the most likely wrong thing in that shot (take it from the known wrong pictures when one applies).
`checks`: 2-4 yes/no questions a strict reviewer answers by LOOKING at the finished picture WITHOUT being told what
it should show, each with the answer it must have (`expect`), covering the key fact and the must-not-show. Each
question asks about ONE visible thing in neutral words and never contains the answer (bad: "Is the lunar module
shown docked in space, not on the Moon?"; good: {{"q": "Is any spacecraft resting on ground or a surface?",
"expect": "no"}}, {{"q": "Is the animal on the honeycomb an insect?", "expect": "yes"}}, {{"q": "Is any human
face visible?", "expect": "no"}}).
SHAPES: never turn a shape or number word into a literal object (no honeycomb built in the shape of an "8", no
giant S-shaped sculpture); show the real thing doing it (the bee's path is implied by its pose and the bees around it).
IN SPACE: a craft that is in space must be described with black starry space all around and BELOW it and nothing
under it (image models put spacecraft on the ground by default).
Consecutive shots must differ (different subject, angle or distance). Never ask for text, logos or faces.
For each sentence also give `callout`: 1-3 words shown big when said, the key NUMBER with unit or a NAME exactly as
in the sentence (empty when none; never a call to action like follow/subscribe), and `callout_word`: the spoken word where it pops.
Return JSON only: {{"sentences": [{{"shots": [{{"prompt": "...", "key_fact": "...", "must_not_show": "...",
"checks": [{{"q": "...", "expect": "no"}}]}}], "callout": "...", "callout_word": "..."}}]}}
with exactly {len(timings)} sentences."""

    def check(o):
        errs = [] if len(o["sentences"]) == len(timings) else [f"need {len(timings)} sentences"]
        for i, s in enumerate(o["sentences"]):
            if not s["shots"]:
                errs.append(f"sentence {i + 1}: no shots")
            for j, x in enumerate(s["shots"]):
                if len(x["checks"]) < 2:
                    errs.append(f"sentence {i + 1} shot {j + 1}: give 2-4 checks")
        return errs
    return cli.json_step("anim_plan", prompt, PLAN_SCHEMA, max_tokens=9000, check=check)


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


ONE_SCHEMA = {"type": "object", "required": ["seen", "face", "answers", "ok"], "properties": {
    "seen": {"type": "string", "minLength": 20}, "face": {"type": "boolean"},
    "answers": {"type": "array", "items": {"type": "object", "required": ["n", "answer"], "properties": {
        "n": {"type": "number"}, "answer": {"type": "string", "enum": ["yes", "no"]}}}},
    "ok": {"type": "boolean"}, "problem": {"type": "string"}, "fix": {"type": "string"}}}


def image_prompt(s: dict) -> str:
    """What the image model gets: the scene plus the shot's key fact and do-not-show note (Sprint 4)."""
    p = s["prompt"].rstrip(". ")
    if s.get("key_fact"):
        p += f". Accuracy: {s['key_fact'].rstrip('. ')}"
    if s.get("must_not_show"):
        p += f". Avoid: {s['must_not_show'].rstrip('. ')}; any visible human face"
    return p


def check_one(cli: Client, d: dict, s: dict) -> dict:
    """One picture at full detail. Sprint 4: the judge first describes what it SEES, answers the plan's yes/no
    questions, and says whether any face is visible; the code (not the judge's own ok) fails the picture on any wrong
    answer, a missing answer, or a face. A judge error fails the picture (it is redrawn), never passes it."""
    small = s["img"].with_suffix(".check.jpg")
    Image.open(s["img"]).convert("RGB").resize((576, 1008)).save(small, quality=88)
    facts = "\n".join(f"- {f['claim']}" for f in d.get("facts", []))
    dns = "\n".join(f"- {x}" for x in d.get("do_not_show", [])) or "- (none listed)"
    checks = s.get("checks") or []
    qs = "\n".join(f"{n + 1}. {c['q']}" for n, c in enumerate(checks)) or "(none)"
    prompt = f"""You are a strict fact-checker for one picture in an animated Short "{d['title']}".
The full narration: {' '.join(d['narration'])}
The narrator is saying, while this picture is on screen: "{s['sentence']}"
Verified facts (the picture must not contradict ANY of them):
{facts}
Known wrong pictures for this story (any of these = fail):
{dns}
This shot must get right: {s.get('key_fact', '')}
It must NOT show: {s.get('must_not_show', '')}

Step 1, `seen`: describe plainly what is actually in the picture (main subject, what it is doing, where it is: in
space / on a surface / in water / indoors; any vehicle and whether it stands on the ground; any people, what they
wear, whether their faces are visible; any text or symbols). Describe, do not assume it matches the plan.
Step 2, `answers`: answer each question from what you SEE, by number:
{qs}
Step 3, `face`: true if any human face is clearly visible (eyes, nose or mouth recognisable), whoever it is.
Step 4, `ok`: false if ANY of these is true:
1. it contradicts the narration sentence or a fact: landed vs not landed, wrong spacecraft or vehicle, wrong animal or
   a human in place of the animal, wrong era, clothing, place or event; a mechanism drawn in a way that would not work;
2. it shows a "known wrong picture" or the must-not-show thing;
3. it shows a symbol, icon, emoji, logo, cartoon five-pointed star, arrow, label, letters, numbers or any text;
4. it is blurry, unfinished, smeared, low detail, or has deformed or extra limbs/parts;
5. a human face is clearly visible (real, named people must never be drawn by AI; anyone else neither);
6. the subject is too small or unclear to recognise on a phone.
Otherwise ok=true (stylised 3D animation is the intended look). When ok=false give `problem` (short) and `fix`: a
corrected scene description of 25-60 words that avoids the problem and states what really happened.
Return JSON only: {{"seen": "...", "answers": [{{"n": 1, "answer": "yes"}}], "face": false, "ok": true, "problem": "...", "fix": "..."}}"""
    # Pass A, BLIND (Sprint 4 run 2): told what a picture "must" show, the judge saw a landed lunar module as "docked
    # in space". So it first sees only the picture and neutral questions, with no narration or intended content.
    blind_prompt = f"""Look at this picture and report only what is visibly there. You are not told what it is meant
to show; do not guess a story.
`seen`: describe plainly the main subject, what it rests on or floats in (ground / a planet or moon surface / water /
empty space with nothing below it / indoors), any people and whether faces are visible, any text or symbols.
`answers`: answer each question strictly from what you see, by number:
{qs}
`face`: true if any human face is clearly visible (eyes, nose or mouth recognisable).
`ok`: false if the picture shows text, letters, symbols, a deformed or garbled subject, or is blurry; else true.
Return JSON only: {{"seen": "...", "answers": [{{"n": 1, "answer": "yes"}}], "face": false, "ok": true, "problem": "..."}}"""

    def ask(p):
        last = ""
        for _ in range(2):
            try:
                return cli.json_step("anim_check", p, ONE_SCHEMA, images=[small], max_tokens=1200), ""
            except Exception as e:
                last = str(e)[:120]
                time.sleep(15)
        return None, last

    b, err = ask(blind_prompt)
    if b is None:
        return {"ok": False, "problem": f"blind check error (fails closed): {err}", "fix": ""}
    v, err = ask(prompt)
    if v is None:
        return {"ok": False, "problem": f"check error (fails closed): {err}", "fix": "", "blind": b}
    v["blind"] = b
    got = {int(a["n"]): a["answer"] for a in v.get("answers", [])}
    gotb = {int(a["n"]): a["answer"] for a in b.get("answers", [])}
    wrong = [c for n, c in enumerate(checks) if got.get(n + 1) != c["expect"] or gotb.get(n + 1) != c["expect"]]
    reasons = []
    if v.get("face") or b.get("face"):
        reasons.append("a human face is visible")
    if b.get("ok") is False:
        reasons.append("blind check: " + (b.get("problem") or "text/garbled/blurry"))
    reasons += [f"'{c['q']}' should be {c['expect']}, judge saw {got.get(n + 1, 'no answer')}, "
                f"blind saw {gotb.get(n + 1, 'no answer')}" for n, c in enumerate(checks) if c in wrong]
    if reasons:
        v["model_ok"] = v.get("ok")
        v["ok"] = False
        v["problem"] = "; ".join(filter(None, [v.get("problem") if v.get("model_ok") is False else "", *reasons]))[:400]
        if not v.get("fix"):
            extra = " ".join(f"It must be clear that the answer to '{c['q']}' is {c['expect']}." for c in wrong)
            if v.get("face") or b.get("face"):
                extra += " Show people only from behind, as silhouettes or as hands."
            v["fix"] = (s["prompt"] + " " + extra).strip()
    return v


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


def soft_frames(video: Path, overlay_edges: list[int] | None = None) -> list[float]:
    """Every frame of the final video: times (s) of frames that are blank (near black/white) or much blurrier than
    their neighbours (sharpness < 35% of the median within +-0.5 s). Measured on the picture band between the
    callouts and the captions (y 660-1140) so burned-in text cannot hide a blurred picture."""
    import cv2
    w, h = 270, 480
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo",
                          "-"], capture_output=True, check=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, h, w)[:, 165:285, :]
    sharp = np.array([cv2.Laplacian(f, cv2.CV_32F).var() for f in fr])
    mean = fr.reshape(len(fr), -1).mean(axis=1)
    # a big text overlay (hook, callout) appearing or leaving changes the band's sharpness while the picture stays
    # the same: the relative test skips +-15 frames around those edges (the blank test still runs there)
    near = {f for e in (overlay_edges or []) for f in range(e - 15, e + 16)}
    bad = []
    for i in range(len(fr)):
        lo, hi = max(0, i - 15), min(len(fr), i + 16)
        med = float(np.median(sharp[lo:hi]))
        if mean[i] < 8 or mean[i] > 245 or (i not in near and med > 1 and sharp[i] < 0.35 * med):
            bad.append(round(i / FPS, 2))
    return bad[:60]


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--channel", default="")
    ap.add_argument("--voice", default="lux:storyteller",
                    help="lux:storyteller (Sprint 4 default; falls back to Kokoro af_heart if LuxTTS fails), "
                         "a Kokoro voice, or gemini:<Name>")
    ap.add_argument("--speed", type=float, default=1.15)
    ap.add_argument("--voice-wav", default="",
                    help="style-mix: a ready narration (24 kHz wav) shared with the other styles; skips TTS")
    ap.add_argument("--timings", default="",
                    help="style-mix: word timings for --voice-wav ([{id, text, start, end, words: [{text, start, end}]}])")
    ap.add_argument("--endcard", action="store_true",
                    help="overlay the channel end card (off by default: Sprint 4 Shorts loop the last line into the first)")
    a = ap.parse_args()
    d = json.loads(Path(a.input).read_text())
    a.channel = a.channel or d.get("channel") or "escapevelocity"
    out = Path(a.out).resolve()
    (out / "img").mkdir(parents=True, exist_ok=True)
    (out / "clips").mkdir(parents=True, exist_ok=True)
    cli = Client(out, max_usd=0.05)     # LunaRoute only (zero cost); any paid call would trip this
    t0 = time.time()
    sentences = [s.strip() for s in d["narration"]]

    # 1. voice + timings (style-mix passes the shared channel narration: lab/explain/styles/pictures.py)
    voice, lux_error = a.voice, ""
    if a.voice_wav:
        import soundfile as sf
        v24, sr = sf.read(a.voice_wav, dtype="float32")
        if sr != 24000:
            raise RuntimeError(f"--voice-wav must be 24 kHz, got {sr}")
        timings = json.loads(Path(a.timings).read_text())
        sentences = [t["text"].strip() for t in timings]
        voice = "shared"
        (out / "voice_model.txt").write_text(f"shared narration {a.voice_wav}\n")
    elif voice.startswith("lux:"):
        try:
            v24, timings = lux_voice(sentences, d.get("spoken", {}), out)
        except Exception as e:      # the Short still renders, in the channel's Kokoro voice; the report says why
            full = Path("/tmp/last_cmd_error.txt")
            full = full.read_text() if full.exists() else str(e)
            (out / "lux_error.txt").write_text(full)
            print("LuxTTS failed, using Kokoro af_heart. Last lines:\n" + "\n".join(full.splitlines()[-25:]), flush=True)
            lux_error = (full.strip().splitlines() or ["?"])[-1][:300]
            voice = "af_heart"
    if voice.startswith("gemini:"):
        v24 = gemini_voice(sentences, out, voice.split(":", 1)[1])
        v24 = v24 / max(1e-6, float(np.abs(v24).max())) * 0.89
        timings = timings_from_whisper(sentences, v24)
    elif not voice.startswith(("lux:", "shared")):   # Kokoro: exact word timings come with the audio
        paras = [{"id": f"s{i}", "text": s, "speed": a.speed} for i, s in enumerate(sentences)]
        v24, timings = audio.build_voice(paras, voice, gap=0.08)
        (out / "voice_model.txt").write_text(f"kokoro {voice}" + (f" (LuxTTS failed: {lux_error})" if lux_error else "") + "\n")
    # loop ending: a short tail so the last line runs straight back into the first
    total = len(v24) / 24000 + (0.5 if a.endcard else 0.25)
    N = int(math.ceil(total * FPS))

    # 2. plan
    pl = plan(cli, d, timings)

    # 3. draw every shot (LunaRoute, 4 at a time)
    shots = []
    for i, (t, sp) in enumerate(zip(timings, pl["sentences"])):
        for j, sh_ in enumerate(sp["shots"][:3]):
            shots.append({"si": i, "sentence": t["text"], "prompt": sh_["prompt"], "must_not_show": sh_.get("must_not_show", ""),
                          "key_fact": sh_.get("key_fact", ""), "checks": sh_.get("checks", []),
                          "img": out / "img" / f"s{i}_{j}.png"})
    def draw(s):
        try:
            animate.generate(image_prompt(s), s["img"])
        except Exception as e:      # one failed picture must not sink the Short: the timeline reuses a neighbour
            print(f"draw failed {s['img'].name}: {e}", flush=True)
            s["still_bad"] = True
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(draw, shots))
    shots_ok = [s for s in shots if not s.get("still_bad")]
    if not shots_ok:
        raise RuntimeError("LunaRoute drew no pictures")

    # 4. vision check, redraw failures once with the judge's fix, check those again
    log, redo_count, check_all = [], 0, []
    pending = shots_ok
    for rnd in (1, 2, 3):          # check, then up to two redraw rounds for failures
        verdicts = check_images(cli, d, pending, out, str(rnd))
        bad = [(s, v) for s, v in zip(pending, verdicts) if not v.get("ok")]
        log += [{"round": rnd, "shot": s["img"].name, "problem": v.get("problem"), "fix": v.get("fix")} for s, v in bad]
        check_all += [{"round": rnd, "shot": s["img"].name, "verdict": v} for s, v in zip(pending, verdicts)]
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

    # 6. hook question, callouts, captions, end card, sound
    hook = None
    if d.get("screen_question"):   # big on-screen question from frame 0 (study: visible inside the first 1.5 s)
        hook = {"t": d["screen_question"].upper(), "to": min(N - 1, int(2.2 * FPS))}
    callouts = []
    for t, sp in zip(timings, pl["sentences"]):
        txt = (sp.get("callout") or "").strip()
        if (not txt or len(txt) > 22 or txt.upper() in BANNED_CALLOUTS or "follow" in t["text"].lower()
                or not (re.search(r"\d", txt) or any(w[:1].isupper() for w in txt.split()))):
            continue
        cw = _norm(sp.get("callout_word") or "")
        w = next((w for w in t["words"] if _norm(w["text"]) == cw), None) or t["words"][0]
        f0 = int(w["start"] * FPS)
        if hook and f0 < hook["to"]:
            f0 = hook["to"]        # never cover the hook question
            if f0 >= int(t["end"] * FPS):
                continue
        callouts.append({"t": txt.upper(), "from": f0, "to": min(int(t["end"] * FPS) + 12, f0 + 75)})
    events = audio.caption_events(timings, max_words=3)
    if a.endcard:
        e0 = max(int(timings[-1]["start"] * FPS), N - int(endcard.SECONDS * FPS))
        ec = endcard.layout(a.channel, endcard.default_question(a.channel), e0, N)
    else:
        e0, ec = N, None
    cues = [{"kind": "whoosh", "t": c["from"] / FPS, "level": -21.0} for c in props_clips[1:] if c["from"] < e0]
    cues += [{"kind": "hit", "t": c["from"] / FPS, "level": -18.0} for c in callouts]
    sfx = audio.sfx_track(cues, total)
    ln = audio.mix(v24, sfx, total, out / "mix.wav")

    props = {"frames": N, "clips": props_clips, "captions": events, "callouts": callouts,
             "accent": accent(a.channel), "seed": d["id"], "cap": {"y": 1300, "size": 84}}
    if ec:
        props["endcard"] = ec
    if hook:
        props["hook"] = hook
    (out / "props.json").write_text(json.dumps(props))
    (out / "plan.json").write_text(json.dumps({"plan": pl, "check_log": log, "check_all": check_all,
                                               "shots": [{"img": s["img"].name, "prompt": image_prompt(s),
                                                          "kept": not s.get("still_bad")} for s in shots]}, indent=1))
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
    soft = soft_frames(final, ([hook["to"]] if hook else []) + [x for c in callouts for x in (c["from"], c["to"])])
    report = {"title": d["title"], "seconds": round(secs, 2), "words": sum(len(s.split()) for s in sentences),
              "first_word_s": round(timings[0]["words"][0]["start"], 2), "hook_question": hook["t"] if hook else None,
              "endcard": bool(ec), "soft_or_blank_frames_s": soft,
              "shots_drawn": len(shots), "redrawn": len(redo),
              "dropped": len(shots) - len(keep), "clips": len(props_clips), "avg_clip_s": round(secs / len(props_clips), 2),
              "callouts": [c["t"] for c in callouts], "lufs": ln["I"], "voice": (out / "voice_model.txt").read_text().strip(),
              "render_s": round(time.time() - tr, 1), "total_s": round(time.time() - t0, 1), "model_usd": round(cli.spent(), 4)}
    (out / "report.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
