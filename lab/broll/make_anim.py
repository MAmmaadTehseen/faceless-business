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

Sprint 5 (2026-12-11, owner: this AI-picture style = ~20% of explain Shorts):
  facts   a `cast` of every real thing that may appear (looks + yes/no rules, e.g. "lunar module standing on a surface?"
          -> no); input `cast` or one anim_cast step. Every image prompt carries the subject's real looks; the BLIND
          check names the main subject from the cast (a made-up craft = "other" = redraw), answers every cast rule
          (yes/no/absent) and flags any thing that matches no cast item. Real named people: hands/back/silhouette only.
  motion  the plan picks a move that ACTS the verb (impact, rise, fall, orbit, spin, push...) and particles
          (sparks, dust, bubbles, steam ...); animate.py moves are ~2x stronger; prompts ask for the action mid-motion.
  hooks   (growth sprint A) first sentence = the spoken question, shown big from frame 0 until it is said (>= 2 s);
          no callout before its word is spoken and none in the question; 45-65 words, 15-28 s (voice speed is
          refitted); 4-word follow line + compact 0.5 s end card; tight loop tail.
  sound   per-channel kit (lab/assets/sound/<channel>, from claude/sound-sprint: earshot renders + Openverse CC0/PDM):
          bed under the voice, kit transitions on sentence cuts, kit hits on callouts, plan-picked foley. Islam
          Heritage uses its natural-only kit and never the synthetic SFX.

Usage: python lab/broll/make_anim.py --input lab/broll/inputs/ev1.json --out lab/out/anim-ev1
"""
from __future__ import annotations

import argparse
import base64
import difflib
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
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
import drawable  # noqa: E402
import endcard  # noqa: E402
import superlatives  # noqa: E402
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
# growth sprint A (lab/explain/daily.py CTA): the spoken follow line is at most 4 words so the end loops into the hook
CTA = {"worldinnumbers": "Follow for daily comparisons.", "howitworksdrawn": "Follow for daily explainers.",
       "hiddenpowers": "Follow for hidden powers.", "whereitallbegan": "Follow for daily origins.",
       "islamheritage": "Follow for Islamic heritage.", "escapevelocity": "Follow for daily space."}
WORDS = (45, 65)        # growth sprint A: 45-65 words, 15-28 s
SECONDS = (15.0, 28.0)
SOUND = LAB / "assets/sound"
_spec = importlib.util.spec_from_file_location("explain_soundkit", LAB / "explain" / "soundkit.py")
_sk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_sk)
STRICT_NATURAL = _sk.STRICT_NATURAL                # islamheritage: natural recordings or silence, never synthesised SFX
FULL_BOX = {"x": 140, "y": 580, "w": 800, "h": 760}   # drawn 1.3x on the full-frame end screen (fills ~96% width)   # the card on the full-frame end screen

VOICE_PROMPT = ("# AUDIO PROFILE: A documentary narrator in his thirties, telling a friend an amazing true story.\n"
                "## THE SCENE: A quiet studio. He is genuinely fascinated by space history and it shows.\n"
                "### DIRECTOR'S NOTES\nStyle: warm, curious, conversational, a little excited; never an announcer. "
                "Real breaths between sentences.\nPacing: brisk but unhurried; a short beat of suspense before each big "
                "number; slight smile on the last line.\n### TRANSCRIPT\n")

PLAN_SCHEMA = {"type": "object", "required": ["sentences"], "properties": {
    "sentences": {"type": "array", "items": {"type": "object", "required": ["shots"], "properties": {
        "shots": {"type": "array", "items": {"type": "object", "required": ["prompt", "key_fact", "must_not_show", "checks",
                                                                             "subject", "motion"],
                                             "properties": {
            "prompt": {"type": "string", "minLength": 20}, "key_fact": {"type": "string", "minLength": 8},
            "subject": {"type": "string"}, "action": {"type": "string"},
            "motion": {"type": "string", "enum": list(animate.ACT_MOVES)},
            "fx": {"type": "string", "enum": list(animate.FX)},
            "must_not_show": {"type": "string", "minLength": 4},
            "checks": {"type": "array", "items": {"type": "object", "required": ["q", "expect"], "properties": {
                "q": {"type": "string", "minLength": 8}, "expect": {"type": "string", "enum": ["yes", "no"]}}}}}}},
        "callout": {"type": "string"}, "callout_word": {"type": "string"}, "foley": {"type": "string"}}}},
    "bed": {"type": "string"}}}

CAST_SCHEMA = {"type": "object", "required": ["cast"], "properties": {"people_look": {"type": "string"}, "cast": {"type": "array", "items": {
    "type": "object", "required": ["id", "name", "looks", "rules"], "properties": {
        "id": {"type": "string", "minLength": 1}, "name": {"type": "string", "minLength": 2},
        "looks": {"type": "string", "minLength": 15}, "real_person": {"type": "boolean"},
        "spacecraft": {"type": "boolean"}, "nasa_query": {"type": "string"},
        "rules": {"type": "array", "items": {"type": "object", "required": ["q", "expect"], "properties": {
            "q": {"type": "string", "minLength": 8}, "expect": {"type": "string", "enum": ["yes", "no"]}}}}}}}}}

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


def ref_for(channel: str | None) -> tuple[Path, str, float]:
    """The channel's own designed narrator (lab/assets/voices/channels.json, 2026-12-13: YouTube's inauthentic-content
    rule needs distinct channels), else the shared storyteller. Returns (reference wav, voice name, LuxTTS speed factor)."""
    voices = LAB / "assets/voices"
    try:
        c = json.loads((voices / "channels.json").read_text())["channels"].get(channel or "") or {}
    except Exception:   # noqa: BLE001
        c = {}
    if c and (voices / c.get("ref", "-")).exists():
        return voices / c["ref"], c.get("name", channel), float(c.get("speed", 1.0))
    return voices / "storyteller.wav", "storyteller", 1.0


def lux_voice(sentences: list[str], subs: dict, out: Path, speed: float = 1.05, channel: str | None = None,
              name: str = "channel") -> tuple[np.ndarray, list[dict]]:
    """Narrator: LuxTTS cloning the channel's Qwen-designed voice (storyteller fallback; lab/broll/lux_say.py in /tmp/luxenv).
    name="channel" picks the channel's voice, any other name lab/assets/voices/<name>.wav.
    Word timings: faster-whisper per sentence, aligned to the SCRIPT words (captions show the script)."""
    import scipy.signal as ss
    import soundfile as sf
    wd = out / "lux"
    wd.mkdir(parents=True, exist_ok=True)
    (wd / "text.json").write_text(json.dumps([spoken_form(s, subs) for s in sentences]))
    py = os.environ.get("LUX_PYTHON", "/tmp/luxenv/bin/python")
    if name == "channel":
        ref, name, factor = ref_for(channel)
    else:
        ref, factor = LAB / "assets/voices" / f"{name}.wav", 1.0
    res = sh([py, HERE / "lux_say.py", "--ref", ref, "--text", wd / "text.json",
              "--out", wd, "--speed", round(speed * factor, 3)]
             + (["--ref-text", ref.with_suffix(".txt").read_text().strip()]
                if ref.stem != "storyteller" and ref.with_suffix(".txt").exists() else []), timeout=1800)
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
    (out / "voice_model.txt").write_text(f"luxtts lux-{name} ({ref.name}, Qwen VoiceDesign ref) + faster-whisper small.en timings\n")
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
def cast_step(cli: Client, d: dict) -> list[dict]:
    """Every real thing (vehicle, machine, animal, building, place, named person, object) the pictures may show, with
    how it REALLY looks and yes/no rules a blind reviewer can check (Sprint 5). Input `cast` wins (no call)."""
    if d.get("cast"):
        return d["cast"]
    facts = "\n".join(f"- {f['claim']}" for f in d.get("facts", []))
    dns = "\n".join(f"- {x}" for x in d.get("do_not_show", [])) or "- (none listed)"
    prompt = f"""An animated vertical Short "{d['title']}" will be drawn by an image model, one picture per moment.
Narration: {' '.join(d['narration'])}
Verified facts:
{facts}
Known wrong pictures for this story:
{dns}

List the CAST: the real physical things the pictures will need to show (3-6 items): vehicles, spacecraft, machines,
animals, buildings, tools, food or objects, and any named real person. Never list weather, processes, materials,
settings or groups of anonymous people as cast items (rain, a market square, workers): those are scene details. Each
item must look clearly different from the others. For each:
- `id`: one capital letter (A, B, C ...);
- `name`: what it is, exactly (e.g. "Apollo lunar module 'Aquarius'", "peacock mantis shrimp", "Great Mosque of Djenne");
- `looks`: 20-45 words describing how it REALLY looks (shape, colours, materials, parts, size, era) so an image model
  draws the real thing and a reviewer can recognise it (e.g. "squat gold-foil-wrapped descent stage on four thin
  spider legs with round footpads, grey angular ascent stage with a triangular window on top");
- `real_person`: true for a real, named person (never drawn with a visible face);
- `spacecraft`: true for a specific real spacecraft, rocket, station, telescope or rover: it is shown with real NASA
  photos, never drawn; then `nasa_query` = the search words for NASA's photo archive;
- `rules`: 1-3 yes/no questions a reviewer answers by LOOKING at a picture that shows this thing, with the answer it
  must have (`expect`), catching the wrong versions image models draw: the wrong state (e.g. {{"q": "Is the lunar
  module standing on or touching any ground or surface?", "expect": "no"}} when it never landed), the wrong era,
  the wrong shape or parts, a face on a real person ({{"q": "Is this person's face visible?", "expect": "no"}}).
  Questions are neutral and never contain their answer.
Also `people_look`: one line on how the hands, skin and clothes of any people in this story really look (the place and
time of the story, e.g. "dark-brown-skinned West African townspeople in Malian cotton clothes"), or "" if it does not
matter.
Return JSON only: {{"people_look": "", "cast": [{{"id": "A", "name": "...", "looks": "...", "real_person": false, "rules": [{{"q": "...", "expect": "no"}}]}}]}}"""
    o = cli.json_step("anim_cast", prompt, CAST_SCHEMA, max_tokens=4000)
    d.setdefault("people_look", o.get("people_look", ""))
    return o["cast"]


def cast_text(cast: list[dict]) -> str:
    return "\n".join(f"{c['id']}. {c['name']}: {c['looks']}" + (" (real person: never show the face)" if c.get("real_person")
                                                             else "") for c in cast)


def plan(cli: Client, d: dict, timings: list[dict], cast: list[dict], kit: dict | None = None) -> dict:
    lines = []
    for i, t in enumerate(timings):
        nxt = timings[i + 1]["start"] if i + 1 < len(timings) else t["end"] + 0.6
        n = max(1, min(3, round((nxt - t["start"]) / 1.9)))
        lines.append(f"{i + 1}. ({n} shots) {t['text']}")
    facts = "\n".join(f"- {f['claim']}" for f in d.get("facts", []))
    dns = "\n".join(f"- {x}" for x in d.get("do_not_show", [])) or "- (none listed)"
    foley = [x["name"] for x in (kit or {}).get("foley", [])]
    beds = [x["name"] for x in (kit or {}).get("bed", [])]
    sound = (f"\nSOUND: `bed`: the background ambience for the whole Short, one of {beds}. Per sentence `foley`: one of "
             f"{foley} when that sound is really part of what is shown in that sentence, else \"\".") if beds else ""
    prompt = f"""You are the art director of an ANIMATED vertical YouTube Short titled "{d['title']}".
Every shot is one still image drawn by an image model in a stylised 3D-animation look (the style is added for you),
then animated: a strong 2.5D camera move chosen by you (`motion`) plus optional particles (`fx`).
Narration, one line per sentence, with how many different shots it needs:
{chr(10).join(lines)}

Verified facts (the pictures must never contradict them):
{facts}

Known wrong pictures for this story (NEVER describe these; image models draw them by default):
{dns}

CAST (the only real things that may appear; `subject` of every shot is one of these ids, or "none" for a scene with
no cast member such as a landscape or a hand-held everyday object):
{cast_text(cast)}

ACT IT OUT (owner rule: what is said must be acted on screen): every shot shows the narrated thing HAPPENING, caught
mid-action: people or animals doing the verb (hands pressing wet mud onto a wall, a claw-like club striking a shell,
a rocket lifting off on a column of flame, steam rising from a bowl), never a posed product shot or an idle object.
Write the action in `action` (5-12 words) and choose `motion` to act it: impact (a hit, burst, explosion, strike),
rise (launch, lift, grow), fall (drop, splash, sink), orbit_left/orbit_right (go around, travel past), spin (turn,
rotate, gears), push_in (focus on a detail, discovery), pull_back (reveal scale, how big/many), crane_up/crane_down
(tall things, heights, depths), drift (calm moments). `fx`: particles that belong in the scene (sparks, embers,
smoke, steam, dust, debris, bubbles, spray, rain, snow, sand, pollen, stars for open space) or none.
THE QUESTION: sentence 1 is the spoken question. Its shot shows the subject in a way that makes you want the answer,
and NEVER shows the answer (no result, no numbers, no finished outcome). Later shots may show the answer only in the
sentence that says it.
REAL PEOPLE: never show the face of a real, named person. Show their hands at work, a silhouette against a window,
the back of their head, a helmet with the visor down, or the object they made. Never show any clearly visible human
face at all; people appear only from behind, as silhouettes, as hands, or far away. Name the real subject explicitly
(image models swap a "dancing" bee for a ballerina).
HISTORY: the right era, vehicle, clothing and place for the exact moment; say what really happened in plain words
(e.g. "docked to the command module, in space, far above the Moon").

For each shot write `prompt`: one concrete scene (25-60 words) of exactly what the narrator says at that moment:
the real subject from the cast described with its real looks, the action mid-motion, where the camera is, the
lighting, and clear foreground, midground and background layers (depth makes the camera move look real).
Scientifically and historically accurate; a mechanism is a clear cut-away or close-up of exactly that step. Things
that only orbit never land; a star is a glowing sphere; animals have their real anatomy. Never draw symbols, icons,
emoji, diagrams with labels or text.
`key_fact`: one plain sentence of the fact this shot must get right. `must_not_show`: the most likely wrong thing.
`checks`: 2-4 yes/no questions a strict reviewer answers by LOOKING at the picture WITHOUT being told what it should
show, each with `expect`, covering the key fact and the must-not-show; neutral, never containing the answer (good:
{{"q": "Is any spacecraft resting on ground or a surface?", "expect": "no"}}).
SHAPES: never turn a shape or number word into a literal object. IN SPACE: a craft in space has black starry space
all around and BELOW it and nothing under it; a craft that flew past or around a moon or planet without landing is
drawn high above it (the body a distant ball or a thin curved edge far below), never over a flat surface close under it.
REAL PHOTOS: a shot whose subject is a spacecraft from the cast uses a real NASA photo of it: write the prompt as a plain
view of that craft, without an action it cannot have in a photo.
ONE CLEAR OBJECT: prefer one simple, whole, correctly built object per picture over piles and complicated rigs (one shirt
lying flat, not a rack of shirts on hangers); the model fuses and doubles crowded parts.
INSIDE A MACHINE: show the real inside at its real size (a microwave's cooking chamber is a small box with a glass
turntable), never a room, a factory or a second machine inside it.
The LAST sentence is the follow line: it reuses the first picture, so give it one simple shot of the main subject.
Consecutive shots must differ (subject, angle or distance) and use different `motion`. Never ask for text or faces.
For each sentence also give `callout`: 1-3 words shown big when said, the key NUMBER with unit or a NAME exactly as in
the sentence (empty for sentence 1 and the follow line; never a call to action), and `callout_word`: the spoken word
where it pops (the number word itself).{sound}
Return JSON only: {{"sentences": [{{"shots": [{{"prompt": "...", "subject": "A", "action": "...", "motion": "impact",
"fx": "sparks", "key_fact": "...", "must_not_show": "...", "checks": [{{"q": "...", "expect": "no"}}]}}],
"callout": "...", "callout_word": "...", "foley": ""}}], "bed": "..."}}
with exactly {len(timings)} sentences."""
    ids = {c["id"] for c in cast} | {"none"}

    def check(o):
        errs = [] if len(o["sentences"]) == len(timings) else [f"need {len(timings)} sentences"]
        for i, s in enumerate(o["sentences"]):
            if not s["shots"]:
                errs.append(f"sentence {i + 1}: no shots")
            for j, x in enumerate(s["shots"]):
                if len(x["checks"]) < 2:
                    errs.append(f"sentence {i + 1} shot {j + 1}: give 2-4 checks")
                if x.get("subject") not in ids:
                    errs.append(f"sentence {i + 1} shot {j + 1}: subject must be one of {sorted(ids)}")
        return errs
    return cli.json_step("anim_plan", prompt, PLAN_SCHEMA, max_tokens=12000, check=check)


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
    "main": {"type": "string"}, "unknown_thing": {"type": "boolean"}, "present": {"type": "array", "items": {"type": "string"}},
    "blank_face": {"type": "boolean"}, "broken": {"type": "boolean"}, "broken_why": {"type": "string"},
    "below": {"type": "string", "enum": ["nothing", "distant", "near", "on", "n/a"]},
    "answers": {"type": "array", "items": {"type": "object", "required": ["n", "answer"], "properties": {
        "n": {"type": "number"}, "answer": {"type": "string", "enum": ["yes", "no", "absent"]}}}},
    "ok": {"type": "boolean"}, "problem": {"type": "string"}, "fix": {"type": "string"}}}


_LAND = re.compile(r"(?i)\b(surface|ground|land(ed|ing)?|touch(ing)?|resting|standing on)\b")


def never_lands(c: dict) -> bool:
    """A cast item with a rule like 'Is it standing on or touching a surface?' -> no (e.g. Apollo 13's lunar module)."""
    craft = re.search(r"(?i)\b(module|spacecraft|craft|capsule|probe|lander|station|satellite|shuttle|orbiter|"
                      r"telescope|rocket|stage)\b", c.get("name", "") + " " + c.get("looks", "")[:60])
    return bool(craft) and any(r.get("expect") == "no" and _LAND.search(r.get("q", "")) for r in c.get("rules", []))


_PEOPLE = re.compile(r"(?i)\b(hands?|arms?|forearms?|fingers?|feet|foot|legs?|people|person|crowd|townspeople|men|women|man|woman|"
                     r"workers?|villagers?|figures?|silhouettes?|builders?|masons?|gentlem[ae]n)\b")


def image_prompt(s: dict) -> str:
    """What the image model gets: the scene plus the subject's real looks (cast), the action, the shot's key fact and
    do-not-show note (Sprint 4 + 5)."""
    p = s["prompt"].rstrip(". ")
    c = s.get("cast_item")
    if c:
        p += f". The {c['name']} looks exactly like this: {c['looks'].rstrip('. ')}"
        if c.get("real_person"):
            p += "; seen only from behind, as a silhouette or as hands, face never visible"
        if never_lands(c):
            p += (f"; the {c['name']} floats high in open black space with nothing under it, any moon or planet only a "
                  "small distant ball or thin curved edge far away")
    if s.get("action"):
        p += f". Caught mid-action: {s['action'].rstrip('. ')}, dynamic, with motion in the scene"
    if s.get("people_look") and _PEOPLE.search(p):
        p += f". All people, hands and skin: {s['people_look'].rstrip('. ')}"
    if s.get("key_fact"):
        p += f". Accuracy: {s['key_fact'].rstrip('. ')}"
    if s.get("must_not_show"):
        p += f". Avoid: {s['must_not_show'].rstrip('. ')}; any visible human face; portraits or paintings of people"
    return p


def check_one(cli: Client, d: dict, s: dict, cast: list[dict] | None = None) -> dict:
    """One picture at full detail. Sprint 4: the judge first describes what it SEES, answers the plan's yes/no
    questions, and says whether any face is visible; the code (not the judge's own ok) fails the picture on any wrong
    answer, a missing answer, or a face. A judge error fails the picture (it is redrawn), never passes it.
    Sprint 5: the BLIND pass also names the main subject from the cast (wrong or made-up craft = fail), answers every
    cast rule (yes/no/absent; anything but the expected answer or 'absent' fails) and reports any vehicle, machine,
    animal or building that matches no cast item (a made-up spacecraft fails)."""
    cast = cast or []
    small = s["img"].with_suffix(".check.jpg")
    Image.open(s["img"]).convert("RGB").resize((576, 1008)).save(small, quality=88)
    facts = "\n".join(f"- {f['claim']}" for f in d.get("facts", []))
    dns = "\n".join(f"- {x}" for x in d.get("do_not_show", [])) or "- (none listed)"
    checks = list(s.get("checks") or [])
    n_shot = len(checks)
    for c in cast:      # cast rules: "If <thing> is in the picture: <question>" (absent = fine)
        for r in c.get("rules", []):
            checks.append({"q": f"If a {c['name']} ({c['id']}) is in the picture: {r['q']}", "expect": r["expect"],
                           "cast": c["id"]})
    for c in cast:      # round 4: a craft that never landed gets an explicit, hard landed-vs-not-landed question
        if never_lands(c):
            checks.append({"q": f"If a {c['name']} ({c['id']}) is in the picture: does it stand on, touch, or hover "
                                f"low over a ground or moon surface (a surface spreading close under it)?",
                           "expect": "no", "cast": c["id"]})
    for r in d.get("rules", []):     # rules for every picture of this Short (e.g. skin tone of the people of that place)
        checks.append({"q": r["q"], "expect": r["expect"], "cast": ""})
    qs = "\n".join(f"{n + 1}. {c['q']}" for n, c in enumerate(checks)) or "(none)"
    roster = cast_text(cast) or "(none)"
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
Step 2, `answers`: answer each question from what you SEE, by number (yes / no / absent when the question is about
something that is not in the picture):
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
    # in space". So it first sees only the picture, the cast roster and neutral questions, never the intended content.
    blind_prompt = f"""Look at this picture and report only what is visibly there. You are not told what it is meant
to show; do not guess a story.
`seen`: describe plainly the main subject (its shape, colours, parts), what it rests on or floats in (ground / a planet
or moon surface / water / empty space with nothing below it / indoors), any people and whether faces are visible, any
text or symbols.
These are the only real things this video may show, with how each REALLY looks:
{roster}
`main`: the id of the listed thing that the picture's main subject IS (it must match that description in shape and
parts, not just the kind of thing), "other" if the main subject is a vehicle, machine, animal, building or person
that matches none of them (for example an invented spacecraft), or "none" if the picture has no such main subject
(a landscape, sky, an everyday object, hands).
`present`: ids of ALL listed things visible anywhere in the picture.
`blank_face`: true if any person has a blank, black, smeared, hidden-in-shadow-on-purpose or missing face while
facing the camera (a person seen from behind is fine).
`below`: only when the main subject is a vehicle, spacecraft or aircraft: what is directly UNDER it: "nothing" (open
space or sky), "distant" (a planet or moon far below, its curved edge or whole ball visible, clearly far away),
"near" (a flat or cratered surface spreads close under it, as if it is landing, hovering or about to touch down), "on"
(it stands or rests on ground or a surface); "n/a" when the main subject is not a vehicle.
`unknown_thing`: true if ANY vehicle, spacecraft, machine, animal or building in the picture matches none of the
descriptions above (an invented or wrong craft counts; people, sky, planets, ground and plain everyday objects do not).
`broken`: look hard for drawing faults a viewer would laugh at: any object doubled, fused with another or built
impossibly (two hangers in one shirt, a third sleeve, a glass with two rims, a spout growing out of a wall), a hand with
too many or too few fingers, an arm or leg belonging to nobody, a person with wrong limbs. true if there is one, and say
which in `broken_why`; false if everything is built as in real life.
`answers`: answer each question strictly from what you see, by number (yes / no / absent when it asks about a thing
that is not in the picture):
{qs}
`face`: true if any human face is clearly visible (eyes, nose or mouth recognisable).
`ok`: false if the picture shows text, letters, symbols, a deformed or garbled subject, or is blurry; else true.
Return JSON only: {{"seen": "...", "main": "A", "present": ["A"], "below": "nothing", "blank_face": false, "unknown_thing": false, "broken": false, "broken_why": "", "answers": [{{"n": 1, "answer": "yes"}}], "face": false, "ok": true, "problem": "..."}}"""

    def ask(p):
        last = ""
        for _ in range(2):
            try:
                return cli.json_step("anim_check", p, ONE_SCHEMA, images=[small], max_tokens=1500), ""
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

    # Sprint 5 round 2: round 1 dropped 7 of 11 pictures on fragile "yes" details ("is the sandwich being handed
    # over?") and on overlapping cast items. HARD (either judge): a forbidden thing seen (expect "no" answered "yes"),
    # a face, a blank face, text/garbled, a thing matching nothing real, a main subject that is "other". SOFT: an
    # expected "yes" fails only when BOTH judges miss it; the intended subject must be among the blind `present` ids.
    def bad(n, c):
        a1, a2 = got.get(n + 1), gotb.get(n + 1)
        if c["expect"] == "no":
            return "yes" in (a1, a2)
        if n >= n_shot:                       # cast rule expecting yes: absent is fine; both must say no to fail
            return a1 == "no" and a2 == "no"
        return a1 != "yes" and a2 != "yes"
    wrong = [(n, c) for n, c in enumerate(checks) if bad(n, c)]
    reasons = []
    if v.get("face") or b.get("face"):
        reasons.append("a human face is visible")
    if b.get("blank_face"):
        reasons.append("a person faces the camera with a blank or blacked-out face (show them from behind)")
    if b.get("broken"):
        reasons.append("drawing fault: " + (b.get("broken_why") or "doubled or fused parts"))
    if b.get("ok") is False:
        reasons.append("blind check: " + (b.get("problem") or "text/garbled/blurry"))
    want = (s.get("subject") or "none").upper()
    main = str(b.get("main") or "").strip().upper().rstrip(".")
    present = {str(x).strip().upper() for x in b.get("present") or []} | {main}
    item = s.get("cast_item")
    if want != "NONE" and item and want not in present:
        reasons.append(f"blind reviewer did not recognise the {item['name']} (saw main subject {main or '?'}: "
                       f"{b.get('seen', '')[:140]})")
    # Sprint 5 round 3: a lunar module "floating just above the cratered surface" passed every yes/no rule but reads
    # as a landing on a phone. A craft whose cast says it never touches a surface fails when one spreads close under it.
    main_item = next((c for c in cast if c["id"].upper() == main), None) or item
    if main_item and never_lands(main_item) and b.get("below") in ("near", "on"):
        reasons.append(f"the {main_item['name']} looks like it is landing or hovering over a surface (below: "
                       f"{b.get('below')}); it never landed")
    if main == "OTHER":
        reasons.append("blind reviewer: the main subject matches nothing real in this story (invented or wrong)")
    if b.get("unknown_thing"):
        reasons.append("blind reviewer sees a vehicle/machine/animal/building that matches nothing real in this story")
    reasons += [f"'{c['q']}' should be {c['expect']}, judge saw {got.get(n + 1, 'no answer')}, "
                f"blind saw {gotb.get(n + 1, 'no answer')}" for n, c in wrong]
    if s.get("credit"):     # a real NASA photo: real markings ("USA") and real hardware are not drawing faults; it only
        # has to show the right craft and no face
        reasons = [x for x in reasons if x.startswith(("a human face", "blind reviewer did not"))]
        v["ok"], v["model_ok"] = True, None
    v["hard_fail"] = bool(reasons)
    if reasons:
        v["model_ok"] = v.get("ok")
        v["ok"] = False
        v["problem"] = "; ".join(filter(None, [v.get("problem") if v.get("model_ok") is False else "", *reasons]))[:500]
        extra = " ".join(f"It must be clear that the answer to '{c['q']}' is {c['expect']}." for _, c in wrong)
        if item and (want not in present or main == "OTHER" or b.get("unknown_thing")):
            extra += f" Draw the real {item['name']} exactly: {item['looks']}"
        if main_item and never_lands(main_item) and b.get("below") in ("near", "on"):
            extra += (f" The {main_item['name']} floats high in open black space; nothing is under it; any moon or planet"
                      " is a small distant ball or a thin curved edge far away at the bottom of the frame.")
        if v.get("face") or b.get("face") or b.get("blank_face"):
            extra += " Show people only from behind, as silhouettes or as hands; no portraits or paintings of people."
        base = v.get("fix") if v.get("model_ok") is False and v.get("fix") else s["prompt"]
        v["fix"] = (base + " " + extra).strip()
    return v


def check_images(cli: Client, d: dict, shots: list[dict], out: Path, tag: str, cast: list[dict] | None = None) -> list[dict]:
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda s: check_one(cli, d, s, cast), shots))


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


# ------------------------------------------------------------------ sound kit (Sprint 5, from claude/sound-sprint)
def load_kit(channel: str) -> dict:
    """{role: [{name, path}]} from lab/assets/sound/<channel>/kit.json (empty dict when the channel has no kit)."""
    f = SOUND / channel / "kit.json"
    if not f.exists():
        return {}
    kit: dict = {}
    for x in json.loads(f.read_text()):
        if channel in STRICT_NATURAL and not _sk.is_recording(x):      # natural recordings only (owner 2026-12-11)
            continue
        if x.get("status") in ("ok", "weak") and (SOUND / channel / x["file"]).exists():
            kit.setdefault(x["role"], []).append({"name": x["name"], "path": SOUND / channel / x["file"]})
    return kit


_DEC: dict = {}


def decode(path: Path) -> np.ndarray:
    """Mono float32 at 48 kHz (ffmpeg decodes the Opus kit files)."""
    if path not in _DEC:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(audio.RATE), "-f", "f32le",
                              "-"], capture_output=True, check=True).stdout
        _DEC[path] = np.frombuffer(raw, np.float32).copy()
    return _DEC[path]


def kit_track(kit: dict, cues: list[dict], total: float, bed: str = "", bed_db: float = -5.0) -> np.ndarray:
    """Bed (looped under the whole Short) + one-shots. cues: {name, t, db, peak (align the loudest moment to t),
    max_s}. Kit files are already levelled (one-shots -18 LUFS momentary, beds -30 LUFS)."""
    R = audio.RATE
    buf = np.zeros(int(total * R) + R, np.float32)
    by = {x["name"]: x for role in kit.values() for x in role}
    if bed and bed in by:
        b = decode(by[bed]["path"])
        reps = int(math.ceil(len(buf) / max(1, len(b))))
        bb = np.tile(b, reps)[: len(buf)] * (10 ** (bed_db / 20))
        k = min(len(bb), int(0.6 * R))
        bb[:k] *= np.linspace(0.3, 1, k, dtype=np.float32)
        buf += bb
    for c in cues:
        x = by.get(c["name"])
        if not x:
            continue
        snd = decode(x["path"]).copy()
        if c.get("max_s"):
            snd = snd[: int(c["max_s"] * R)]
            k = min(len(snd), int(0.15 * R))
            snd[-k:] *= np.linspace(1, 0, k, dtype=np.float32)
        snd *= 10 ** (c.get("db", 0.0) / 20)
        off = 0
        if c.get("peak"):
            env = np.convolve(np.abs(snd), np.ones(480) / 480, "same")
            off = int(np.argmax(env[: int(1.5 * R)] if len(env) > int(1.5 * R) else env))
        s0 = int(c["t"] * R) - off
        if s0 < 0:
            snd, s0 = snd[-s0:], 0
        e = min(len(buf), s0 + len(snd))
        if e > s0:
            buf[s0:e] += snd[: e - s0]
    return buf[: int(total * R)]


# ------------------------------------------------------------------ main
# LuxTTS failure fallback: each channel keeps its OWN licence-safe Kokoro voice (Apache-2.0 Kokoro-82M voices, the same
# ones the classic look uses in lab/explain/channels/<key>/channel.json), never one shared voice: YouTube's
# inauthentic-content rule needs channels that sound distinct.
KOKORO_FALLBACK = {"escapevelocity": "af_heart", "worldinnumbers": "am_eric", "howitworksdrawn": "am_adam",
                   "hiddenpowers": "af_aoede", "whereitallbegan": "bm_fable", "islamheritage": "am_onyx"}


def kokoro_fallback(channel: str) -> str:
    f = LAB / "explain" / "channels" / (channel or "-") / "channel.json"
    try:
        v = (json.loads(f.read_text()).get("voice") or {}).get("kokoro")
    except (OSError, ValueError):
        v = None
    return v or KOKORO_FALLBACK.get(channel or "", "af_heart")


def prepare(d: dict, channel: str, shared: bool = False) -> list[str]:
    """Growth-sprint hooks on the script (Sprint 5): sentence 1 is the spoken question (also the on-screen question),
    the last sentence is the channel's 4-word follow line, 45-65 words in total. Raises on a script that breaks them.
    shared=True (style-mix, --voice-wav): the narration is the daily engine's already spoken, checked script; its own
    hook, follow-line and length rules (lab/explain/daily.py + build.py) apply instead, the record check stays here."""
    sents = [x.strip() for x in d["narration"] if x.strip()]
    errs = []
    if shared:
        stale = superlatives.undated(sents + [d.get("title", "")] + [f["claim"] for f in d.get("facts", [])], d.get("checked_claims"))
        if stale:
            raise SystemExit("record/superlative without a date or a checked source (may be out of date): " + "; ".join(map(repr, stale)))
        d.setdefault("screen_question", d.get("screen_question") or sents[0])
        return sents
    cta = CTA.get(channel)
    sents = [x for x in sents if not re.match(r"(?i)follow\b", x)]
    if cta:
        sents.append(cta)
    if not sents[0].endswith("?"):
        errs.append(f"sentence 1 must be the spoken question, got {sents[0]!r}")
    stale = superlatives.undated(sents + [d.get("title", "")] + [f["claim"] for f in d.get("facts", [])], d.get("checked_claims"))
    errs += [f"record/superlative without a date or a checked source (may be out of date): {x!r}" for x in stale]
    if len(sents[0].split()) > 12:
        errs.append("the opening question must be at most 12 words")
    n = sum(len(x.split()) for x in sents)
    if not WORDS[0] <= n <= WORDS[1]:
        errs.append(f"narration must be {WORDS[0]}-{WORDS[1]} words including the follow line, got {n}")
    if errs:
        raise SystemExit("script breaks the hook rules: " + "; ".join(errs))
    d.setdefault("screen_question", sents[0])
    return sents


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, nargs="+",
                    help="one Short, or several in order of preference: the first whose subject passes the drawability test is made")
    ap.add_argument("--no-gate", action="store_true", help="skip the drawability test (the caller already ran it)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--channel", default="")
    ap.add_argument("--voice", default="lux:channel",
                    help="lux:channel (default: the channel's designed narrator, storyteller if none; the channel's own Kokoro voice if LuxTTS fails), lux:<name>, a Kokoro voice, "
                         "or gemini:<Name>")
    ap.add_argument("--speed", type=float, default=1.15)
    ap.add_argument("--no-endcard", action="store_true", help="no end card (round 5 default: full-frame card for the last 1.6 s)")
    ap.add_argument("--voice-wav", default="",
                    help="style-mix: a ready narration (24 kHz wav) shared with the other styles; skips TTS")
    ap.add_argument("--timings", default="",
                    help="style-mix: word timings for --voice-wav ([{id, text, start, end, words: [{text, start, end}]}])")
    ap.add_argument("--endcard", action="store_true", help="kept for older callers: the end card is on unless --no-endcard")
    a = ap.parse_args()
    out = Path(a.out).resolve()
    (out / "img").mkdir(parents=True, exist_ok=True)
    (out / "clips").mkdir(parents=True, exist_ok=True)
    cli = Client(out, max_usd=0.05)     # LunaRoute only (zero cost); any paid call would trip this
    t0 = time.time()
    # 0. drawability gate: a subject the image model cannot draw truthfully never becomes a Short (exit 3, so the caller
    # falls back to another topic or style)
    d, gate = None, []
    for f in a.input:
        x = json.loads(Path(f).read_text())
        sentences = prepare(x, a.channel or x.get("channel") or "escapevelocity", shared=bool(a.voice_wav))
        rev = x.get("drawable_reviewed")     # hand-written samples only: a person compared test pictures with the real thing
        if a.no_gate or rev:
            if rev:
                gate.append({"topic": x.get("topic"), "ok": True, "why": f"reviewed by eye {rev['on']}: {rev['note']}", "subjects": []})
            d = x
            break
        g = drawable.test_topic(cli, x.get("topic") or x["title"], out / "gate" / Path(f).stem,
                                " ".join(sentences) + " Facts: " + " ".join(c["claim"] for c in x.get("facts", [])) +
                                (" How the real things look: " + cast_text(x["cast"]) if x.get("cast") else ""))
        gate.append(g)
        (out / "gate.json").write_text(json.dumps(gate, indent=1, ensure_ascii=False))
        if g["ok"]:
            d = x
            break
    (out / "gate.json").write_text(json.dumps(gate, indent=1, ensure_ascii=False))
    if d is None:
        print("no input passed the drawability test: " + " | ".join(g["why"] for g in gate), flush=True)
        sys.exit(3)
    a.channel = a.channel or d.get("channel") or "escapevelocity"
    d["narration"] = sentences

    # 1. voice + timings; the voice speed is refitted so the Short lands inside 15-28 s (style-mix passes the shared channel narration: lab/explain/styles/pictures.py)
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
            sp = 1.05
            for _ in range(3):
                v24, timings = lux_voice(sentences, d.get("spoken", {}), out, sp, a.channel, voice.split(":", 1)[1])
                secs = len(v24) / 24000 + 0.3
                if SECONDS[0] + 0.5 <= secs <= SECONDS[1] - 0.5:
                    break
                tgt = SECONDS[1] - 1.5 if secs > SECONDS[1] - 0.5 else SECONDS[0] + 1.5
                nsp = round(min(1.35, max(0.9, sp * secs / tgt)), 3)
                print(f"voice {secs:.1f} s at speed {sp}: re-voicing at {nsp}", flush=True)
                if nsp == sp:
                    break
                sp = nsp
        except Exception as e:      # the Short still renders, in the channel's Kokoro voice; the report says why
            full = Path("/tmp/last_cmd_error.txt")
            full = full.read_text() if full.exists() else str(e)
            (out / "lux_error.txt").write_text(full)
            voice = kokoro_fallback(a.channel)
            print(f"LuxTTS failed, using the channel's Kokoro voice {voice}. Last lines:\n" + "\n".join(full.splitlines()[-25:]), flush=True)
            lux_error = (full.strip().splitlines() or ["?"])[-1][:300]
    if voice.startswith("gemini:"):
        v24 = gemini_voice(sentences, out, voice.split(":", 1)[1])
        v24 = v24 / max(1e-6, float(np.abs(v24).max())) * 0.89
        timings = timings_from_whisper(sentences, v24)
    elif not voice.startswith(("lux:", "shared")):   # Kokoro: exact word timings come with the audio
        paras = [{"id": f"s{i}", "text": s, "speed": a.speed} for i, s in enumerate(sentences)]
        v24, timings = audio.build_voice(paras, voice, gap=0.08)
        (out / "voice_model.txt").write_text(f"kokoro {voice}" + (f" (LuxTTS failed: {lux_error})" if lux_error else "") + "\n")
    # loop ending: a short tail so the last line runs straight back into the first
    # full-frame end card (owner, round 5): the last ~1.6 s; the voice's follow line runs into it
    total = len(v24) / 24000 + (0.3 if a.no_endcard else 1.1)
    N = int(math.ceil(total * FPS))

    # 2. cast + plan
    cast = cast_step(cli, d)
    by_id = {c["id"]: c for c in cast}
    kit = load_kit(a.channel)
    try:
        pl = plan(cli, d, timings, cast, kit)
    except Exception as e:      # the gateway now and then cuts a long JSON reply: one fresh try
        print(f"plan failed once ({str(e)[:160]}), trying again", flush=True)
        time.sleep(20)
        pl = plan(cli, d, timings, cast, kit)

    # 3. draw every shot (LunaRoute, 2 at a time)
    # round 3: the follow line reuses the hook picture (a loop back to the start), so it is not drawn; round 2 drew a
    # fresh, often off-topic picture there (a bowl taken out of a regular oven for the microwave Short)
    cta_i = len(timings) - 1 if CTA.get(a.channel) and timings[-1]["text"] == CTA[a.channel] else -1
    shots = []
    for i, (t, sp_) in enumerate(zip(timings, pl["sentences"])):
        if i == cta_i:
            continue
        for j, sh_ in enumerate(sp_["shots"][:3]):
            shots.append({"si": i, "sentence": t["text"], "prompt": sh_["prompt"], "must_not_show": sh_.get("must_not_show", ""),
                          "key_fact": sh_.get("key_fact", ""), "checks": sh_.get("checks", []),
                          "subject": sh_.get("subject", "none"), "cast_item": by_id.get(sh_.get("subject", "")),
                          "people_look": d.get("people_look", ""),
                          "action": sh_.get("action", ""), "motion": sh_.get("motion", "drift"), "fx": sh_.get("fx", "none"),
                          "img": out / "img" / f"s{i}_{j}.png"})

    nasa_pool: dict = {}
    nasa_lock = threading.Lock()
    credits: dict = {}

    def nasa_photo(s):
        """A real NASA photo of this spacecraft, each used once; none left = the shot fails (it is never drawn)."""
        c = s["cast_item"]
        with nasa_lock:
            if c["id"] not in nasa_pool:
                nasa_pool[c["id"]] = drawable.nasa_images(cli, c["name"], c.get("nasa_query") or c["name"], c["looks"],
                                                          out / "nasa", want=6)
            if not nasa_pool[c["id"]]:
                raise RuntimeError(f"no more checked NASA photos of {c['name']}")
            got = nasa_pool[c["id"]].pop(0)
        shutil.copyfile(got["path"], s["img"])
        s["credit"] = got["credit"]
        credits[s["img"].name] = {k: got[k] for k in ("nasa_id", "title", "credit")}

    def draw(s):
        try:
            if (s.get("cast_item") or {}).get("spacecraft"):
                return nasa_photo(s)
            animate.generate(image_prompt(s), s["img"])
        except Exception as e:      # one failed picture must not sink the Short: the timeline reuses a neighbour
            print(f"draw failed {s['img'].name}: {e}", flush=True)
            s["still_bad"] = True
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(draw, shots))
    shots_ok = [s for s in shots if not s.get("still_bad")]
    if not shots_ok:
        raise RuntimeError("LunaRoute drew no pictures")

    # 4. vision check; a failed picture is redrawn as TWO candidates from the judge's fix (Sprint 5 round 2: one
    # redraw per round left whole sentences without a picture), up to two redraw rounds; the first passing candidate
    # of each slot is kept
    for g, s in enumerate(shots):
        s["g"] = g
    log, redo_count, check_all = [], 0, []
    pending = shots_ok
    passed: set[int] = set()
    for rnd in (1, 2, 3):
        verdicts = check_images(cli, d, pending, out, str(rnd), cast)
        for s, v in zip(pending, verdicts):
            s["ok"] = bool(v.get("ok"))
            if s["ok"]:
                passed.add(s["g"])
        bad = [(s, v) for s, v in zip(pending, verdicts) if not v.get("ok")]
        log += [{"round": rnd, "shot": s["img"].name, "problem": v.get("problem"), "fix": v.get("fix")} for s, v in bad]
        check_all += [{"round": rnd, "shot": s["img"].name, "verdict": v} for s, v in zip(pending, verdicts)]
        for s, _ in bad:
            s["still_bad"] = True
        todo, seen = [], set()
        for s, v in bad:
            if s["g"] in passed or s["g"] in seen:
                continue
            seen.add(s["g"])
            todo.append((s, v))
        if not todo or rnd == 3:
            break
        fresh = []
        for s, v in todo:
            for tag in ("a", "b"):
                n = {k: x for k, x in s.items() if k not in ("still_bad", "ok")}
                n["prompt"] = v.get("fix") or s["prompt"]
                n["img"] = s["img"].with_name(s["img"].stem.split("_r")[0] + f"_r{rnd}{tag}.png")
                fresh.append(n)
        redo_count += len(fresh)
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(draw, fresh))
        shots += fresh
        pending = [s for s in fresh if not s.get("still_bad")]
        if not pending:
            break
    # rescue (Sprint 5 round 4): a sentence whose every candidate failed gets three fresh draws of a SIMPLE prompt
    # (its main cast subject, real looks, plain close-up, no effects to symbolise) and one more check. Round 3's
    # microwave Short borrowed one picture for 9 s because the model kept drawing wave symbols for "fires waves".
    lost = sorted({s["si"] for s in shots if s["si"] != cta_i} - {s["si"] for s in shots if s.get("ok")})
    if lost:
        fresh = []
        for i in lost:
            s0 = next(s for s in shots if s["si"] == i)
            c = s0.get("cast_item")
            core = (f"{c['name']}: {c['looks']}" if c else s0["key_fact"]).rstrip(". ")
            for tag in ("a", "b", "c"):
                n = {k: x for k, x in s0.items() if k not in ("still_bad", "ok")}
                n["prompt"] = (f"A clear, simple, realistic close-up of {core}, shown plainly as it really is, soft "
                               f"cinematic light, clean uncluttered background, nothing drawn in the air")
                n["action"] = ""
                n["checks"] = [x for x in s0.get("checks", []) if x.get("expect") == "no"][:3]
                n["img"] = s0["img"].with_name(f"s{i}_rescue{tag}.png")
                fresh.append(n)
        redo_count += len(fresh)
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(draw, fresh))
        fresh = [x for x in fresh if not x.get("still_bad")]
        verdicts = check_images(cli, d, fresh, out, "rescue", cast)
        for x, v in zip(fresh, verdicts):
            x["ok"] = bool(v.get("ok"))
            if not x["ok"]:
                x["still_bad"] = True
                log.append({"round": "rescue", "shot": x["img"].name, "problem": v.get("problem")})
            check_all.append({"round": "rescue", "shot": x["img"].name, "verdict": v})
        shots += fresh
    keep, used = [], set()
    for s in sorted(shots, key=lambda x: (x["si"], x["g"])):
        if s.get("ok") and not s.get("still_bad") and s["g"] not in used:
            used.add(s["g"])
            keep.append(s)
        elif s.get("ok"):
            s["still_bad"] = True       # a second passing candidate of the same slot is not used
    if not keep:
        raise RuntimeError("every picture failed the check")

    # 5. timeline: each sentence window split over its kept shots. A sentence with none borrows the nearest kept
    # picture (previous, else next). No picture is held longer than MAX_HOLD: a longer clip is cut into parts with
    # different camera moves (a punch-in cut on the same picture reads as a new shot, never a frozen frame).
    MAX_HOLD = 2.4
    clips = []
    for i, t in enumerate(timings):
        start = 0.0 if i == 0 else t["start"]
        end = timings[i + 1]["start"] if i + 1 < len(timings) else total
        mine = [s for s in keep if s["si"] == i]
        if i == cta_i:
            mine = [s for s in keep if s["si"] == 0][:1] or mine
        if not mine:
            near = sorted(keep, key=lambda s: (abs(s["si"] - i), s["si"] > i))
            mine = near[:1]
        step = (end - start) / len(mine)
        for k, s in enumerate(mine):
            parts = max(1, math.ceil(step / MAX_HOLD - 1e-6))
            for q in range(parts):
                clips.append({"shot": s, "from": start + k * step + q * step / parts, "len": step / parts, "si": i,
                              "part": q})
    last_move = ""
    alt = ("pull_back", "orbit_left", "push_in", "crane_up", "orbit_right", "spin")
    for j, c in enumerate(clips):
        name = f"c{j:02d}.mp4"
        mv = c["shot"].get("motion") or "drift"
        if c["part"] or mv == last_move or (j and c["shot"] is clips[j - 1]["shot"]):
            mv = [m for m in alt if m != last_move][(j + c["part"]) % 5]
        c["move"], last_move = mv, mv
        animate.render_clip(c["shot"]["img"], c["len"] + 0.2, mv, out / "clips" / name, fx=c["shot"].get("fx", "none"),
                            seed=j)
        c["name"] = name
    props_clips = [{"src": f"broll/{out.name}/{c['name']}", "from": int(round(c["from"] * FPS)),
                    "to": int(round((c["from"] + c["len"]) * FPS)), "move": -1} for c in clips]
    props_clips[-1]["to"] = N
    for x, y in zip(props_clips, props_clips[1:]):
        x["to"] = y["from"]
    # small reviewable copies of every picture (the artifact stays small)
    (out / "img_small").mkdir(exist_ok=True)
    for s in shots:
        if s["img"].exists():
            Image.open(s["img"]).convert("RGB").resize((384, 672)).save(
                out / "img_small" / (s["img"].stem + ("_KEPT" if s in keep else "") + ".jpg"), quality=80)

    # 6. hook question, callouts, captions, end card, sound
    # the question is on screen from frame 0 until it has been said (at least 2 s, at most 3.5 s)
    q_end = timings[0]["end"]
    hook = {"t": d["screen_question"].upper(), "to": min(N - 1, int(round(min(3.5, max(2.0, q_end + 0.25)) * FPS)))}
    callouts = []
    for si, (t, sp_) in enumerate(zip(timings, pl["sentences"])):
        txt = (sp_.get("callout") or "").strip()
        if (si == 0 or not txt or len(txt) > 22 or txt.upper() in BANNED_CALLOUTS or "follow" in t["text"].lower()
                or not (re.search(r"\d", txt) or any(w[:1].isupper() for w in txt.split()))):
            continue
        cw = _norm(sp_.get("callout_word") or "")
        digits = re.sub(r"\D", "", txt)
        w = next((w for w in t["words"] if cw and _norm(w["text"]) == cw), None)
        if w is None and digits:      # never fall back to the sentence's first word: the number would show early
            w = next((w for w in t["words"] if digits[:3] and digits[:3] in re.sub(r"\D", "", w["text"])), None)
        if w is None:
            w = next((w for w in t["words"] if _norm(txt.split()[0]) == _norm(w["text"])), None)
        if w is None:
            continue
        f0 = int(w["start"] * FPS)
        if f0 < hook["to"]:
            f0 = hook["to"]        # never cover the hook question
            if f0 >= int(t["end"] * FPS):
                continue
        callouts.append({"t": txt.upper(), "from": f0, "to": min(int(t["end"] * FPS) + 12, f0 + 75)})
    events = audio.caption_events(timings, max_words=3)
    ec, e0 = None, N
    if not a.no_endcard:
        lastw = timings[-1]["words"]
        fi = next((i for i, w in enumerate(lastw) if _norm(w["text"]) == "follow"), None)
        e0 = int(lastw[fi]["start"] * FPS) - 3 if fi is not None else N - 15
        # full-frame card (owner, round 5): opaque over the whole picture for the last 1.6 s (from the follow word)
        e0 = max(e0, N - int(1.6 * FPS))
        ec = endcard.layout(a.channel, endcard.default_question(a.channel), e0, N, box=FULL_BOX)
        ec["full"] = True
    starts = {int(round(t["start"] * FPS)) for t in timings[1:]}
    if kit:
        tr = [x["name"] for x in kit.get("transition", [])]
        hits = [x["name"] for x in kit.get("hit", [])]
        cues = []
        for k, c in enumerate(props_clips[1:]):
            if c["from"] >= e0 or not tr:
                continue
            big = any(abs(c["from"] - s0) <= 2 for s0 in starts)   # sentence cut: full transition; inside: softer
            cues.append({"name": tr[k % len(tr)], "t": c["from"] / FPS, "db": -3.0 if big else -9.0, "peak": True,
                         "max_s": 1.6})
        for k, c in enumerate(callouts):
            if hits:
                cues.append({"name": hits[k % len(hits)], "t": c["from"] / FPS, "db": -4.0, "max_s": 1.8})
        for t, sp_ in zip(timings, pl["sentences"]):
            fo = sp_.get("foley") or ""
            if fo and any(fo == x["name"] for x in kit.get("foley", [])):
                cues.append({"name": fo, "t": t["start"] + 0.1, "db": -7.0, "max_s": max(0.5, t["end"] - t["start"])})
        beds = [x["name"] for x in kit.get("bed", [])]
        bed = pl.get("bed") if pl.get("bed") in beds else (beds[0] if beds else "")
        sfx = kit_track(kit, cues, total, bed)
        sound = {"kit": a.channel, "bed": bed, "cues": [{k: v for k, v in c.items() if k != "peak"} for c in cues]}
    else:
        cues = [{"kind": "whoosh", "t": c["from"] / FPS, "level": -21.0} for c in props_clips[1:] if c["from"] < e0]
        cues += [{"kind": "hit", "t": c["from"] / FPS, "level": -18.0} for c in callouts]
        sfx = np.zeros(int(total * audio.RATE), np.float32) if a.channel in STRICT_NATURAL else audio.sfx_track(cues, total)
        sound = {"kit": None}
    ln = audio.mix(v24, sfx, total, out / "mix.wav")

    props = {"frames": N, "clips": props_clips, "captions": events, "callouts": callouts,
             "accent": accent(a.channel), "seed": d["id"], "cap": {"y": 1300, "size": 84}, "hook": hook}
    if ec:
        props["endcard"] = ec
    (out / "props.json").write_text(json.dumps(props))
    (out / "plan.json").write_text(json.dumps({"cast": cast, "plan": pl, "check_log": log, "check_all": check_all,
                                               "sound": sound,
                                               "shots": [{"img": s["img"].name, "prompt": image_prompt(s),
                                                          "subject": s.get("subject"), "motion": s.get("motion"),
                                                          "fx": s.get("fx"), "kept": not s.get("still_bad")}
                                                         for s in shots],
                                               "clips": [{"name": c["name"], "img": c["shot"]["img"].name, "move": c["move"],
                                                          "fx": c["shot"].get("fx")} for c in clips]},
                                              indent=1, default=str))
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
    tr0 = time.time()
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
    soft = soft_frames(final, [hook["to"]] + [x for c in callouts for x in (c["from"], c["to"])])
    words = sum(len(s.split()) for s in sentences)
    report = {"title": d["title"], "channel": a.channel, "seconds": round(secs, 2), "words": words,
              "length_ok": WORDS[0] <= words <= WORDS[1] and SECONDS[0] <= secs <= SECONDS[1],
              "first_word_s": round(timings[0]["words"][0]["start"], 2), "hook_question": hook["t"],
              "hook_until_s": round(hook["to"] / FPS, 2), "question_said_by_s": round(q_end, 2),
              "endcard": bool(ec), "soft_or_blank_frames_s": soft,
              "cast": [c["name"] for c in cast], "gate": [{"topic": g["topic"], "ok": g["ok"], "why": g["why"]} for g in gate],
              "image_credits": [v for k, v in credits.items() if any(s["img"].name == k for s in keep)], "slots": len({s["g"] for s in shots}), "slots_kept": len(keep),
              "shots_drawn": len(shots), "redrawn": redo_count, "pictures_used": len({id(c["shot"]) for c in clips}),
              "sentences_without_own_picture": [i for i in range(len(timings)) if i != cta_i and not any(s["si"] == i for s in keep)], "clips": len(props_clips), "avg_clip_s": round(secs / len(props_clips), 2),
              "moves": [c["move"] for c in clips], "fx": [c["shot"].get("fx") for c in clips],
              "callouts": [c["t"] for c in callouts], "lufs": ln["I"], "voice": (out / "voice_model.txt").read_text().strip(),
              "sound": {"kit": sound.get("kit"), "bed": sound.get("bed"), "cues": len(sound.get("cues", cues))},
              "render_s": round(time.time() - tr0, 1), "total_s": round(time.time() - t0, 1),
              "total_min": round((time.time() - t0) / 60, 1), "model_usd": round(cli.spent(), 4)}
    (out / "report.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
