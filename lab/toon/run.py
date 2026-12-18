"""lab/toon/run.py: one wordless cartoon Short, with nobody watching.

  python lab/toon/run.py --series crabwatch --episode lid [--id <id>] [--max-usd 0.40] [--seed-text "..."]

episode seed -> beat sheet (free GLM first; Sonnet once if GLM cannot produce a valid sheet) -> code validator
(physics, grammar, length, structure, repeats; its errors go back for exactly one repair) -> deterministic render
(Remotion, synthesised sound) -> automatic checks -> keyframe contact sheet -> Opus vision judge
("joke clear with no words in the first second? funny?") -> one repair round from the judge's notes -> else skip.

Every model call is logged to lab/out/toon-<id>/costs.json (same format the daily workflow already writes to the
`costs` table with `scripts/lab_budget.py log`). Nothing is published from here. Keys come from the environment only.
"""
from __future__ import annotations

import argparse
import json
import re
import os
import shutil
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
REPO = LAB.parent
sys.path[:0] = [str(LAB / "kit"), str(HERE)]
from llm import BudgetExceeded, Client, StepFailed  # noqa: E402
import engine  # noqa: E402
import writer  # noqa: E402
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("toon_build", HERE / "build.py")   # lab/kit has its own build.py
TB = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(TB)

PASS_SCORE = 75   # owner rule 2026-12-11: final judge 75 or higher, never lower
PASS_FUNNY = 6
# the free judge is no gate for quality (2026-12-14..17: free mean 77.4, Claude mean 44.9 on the same 56 tries, none passed):
# what decides whether a try may cost a Claude verdict is the code (build checks incl. clarity.py); the free verdict only stops
# obvious junk: a blocking item, a joke or opening it could not read, or a score under this floor
FREE_FLOOR = 70

STORY_SCHEMA = {
    "type": "object",
    "required": ["twists", "title", "hook", "gags", "set", "weather", "start", "beats", "description", "hashtags"],
    "properties": {
        "twists": {"type": "array", "items": {"type": "string"}},
        "title": {"type": "string", "maxLength": 70},
        "hook": {"type": "string"},
        "gags": {"type": "array", "items": {"type": "string"}},
        "set": {"type": "string"},
        "weather": {"type": "string"},
        "start": {"type": "object"},
        "beats": {"type": "array", "items": {"type": "object", "required": ["what", "actions"],
                                              "properties": {"what": {"type": "string"},
                                                             "actions": {"type": "array", "items": {"type": "object", "required": ["verb"]}}}}},
        "description": {"type": "string"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
    },
}

JUDGE_SCHEMA = {
    "type": "object",
    "required": ["what_you_see", "first_second_clear", "joke_clear", "funny", "look", "score", "blocking", "fixes", "notes"],
    "properties": {
        "what_you_see": {"type": "string"},
        "first_second_clear": {"type": "boolean"},
        "joke_clear": {"type": "boolean"},
        "funny": {"type": "number", "minimum": 1, "maximum": 10},
        "look": {"type": "number", "minimum": 1, "maximum": 10},
        "score": {"type": "number", "minimum": 0, "maximum": 100},
        "blocking": {"type": "array", "items": {"type": "string"}},
        "fixes": {"type": "array", "items": {"type": "string"}},
        "notes": {"type": "string"},
    },
}

# The free judge, calibrated to the Claude final judge (live round 50239643056, 2026-12-18: Claude 60-63 on four ready
# episodes the free judge had scored 70-75; no visual blockers, all four lost on comedy craft). It answers the questions
# Claude's notes turned on, and code takes points off for each "no" (calibrate()).
RUBRIC = {
    "builds": "each repeat of the gag is bigger or more absurd than the one before (not the same beat again)",
    "punch_new": "the final punchline is a SURPRISE: it does not restate an earlier line, the title or the premise",
    "clear_end": "it ends on one clear final image that settles who won and who lost",
    "title_keeps_twist": "the title does not give the twist away",
    "tight_middle": "no dead or repeated stretch in the middle; every beat moves the story",
    "setup_paid": "every setup (a boast, a rule, a name card claim) is paid off on screen",
    "on_screen": "every story beat (a throw, a take, a hit) happens on screen, close enough to read on a phone",
}
CALIBRATION = (
    "\n\nCALIBRATION (the final editor you are standing in for scored these earlier episodes of this show; match his scale):\n"
    "- 62/100, funny 5: a fetch reversal where the dog keeps bringing the ball back; the middle repeats itself without escalating and "
    "the ending is ambiguous (is the bully punished or charmed?).\n"
    "- 62/100, funny 5: the dog copies the cat's trick and falls for it himself; predictable, and the last line 'Every. Time.' only "
    "restates the earlier 'Works every time'; the key throw is too wide.\n"
    "- 60/100, funny 5: a cat soaks the dog with a hose and he loves it; the title gives the twist away, the middle repeats, the "
    "ending is predictable. Clean, readable staging did not save it.\n"
    "- 63/100, funny 6: the dog wins hide and seek using a sausage as bait; the plan is only implied, the rule is fuzzy, the "
    "'never lost' name card is never paid off.\n"
    "75 means a real laugh with a surprising, earned punchline and no slack; clean drawing alone is worth about 60.\n"
    "These describe EARLIER episodes. If this one shares a premise, judge only what you actually see; never copy their faults.\n"
    "Also answer each question below with true or false, honestly:\n" + "\n".join(f"- {k}: {v}" for k, v in RUBRIC.items()))
FREE_SCHEMA = {**JUDGE_SCHEMA, "required": JUDGE_SCHEMA["required"] + list(RUBRIC),
               "properties": {**JUDGE_SCHEMA["properties"], **{k: {"type": "boolean"} for k in RUBRIC}}}
RUBRIC_COST = 1     # points per "no"; fitted 2026-12-18 on run 50243288580: the anchors alone pull the free score to Claude's level, 5/no overshot by ~20
RUBRIC_BASE = 5     # runs 50243288580 + 50245294289: mean error -2.7 at +2 over 7 anchor verdicts, so +5 centres it


def restates(cues: list[dict]) -> bool:
    """the last spoken line repeats two or more content words of an earlier line ('Every. Time.' after 'Works every time')"""
    import re as _re
    words = lambda t: {w for w in _re.findall(r"[a-z']+", t.lower()) if len(w) > 2 and w not in {"the", "and", "you", "not", "that", "this", "your"}}   # noqa: E731
    lines = [c["line"] for c in cues if c.get("kind") == "say" and c.get("line")]
    if len(lines) < 2:
        return False
    last = words(lines[-1])
    return any(len(last & words(x)) >= min(2, len(last)) and last for x in lines[:-1])


def calibrate(j: dict, cues: list[dict], seconds: float | None) -> dict:
    """free verdict -> Claude's scale: points off for every rubric "no"; code answers what it can measure"""
    r = {k: bool(j.get(k, True)) for k in RUBRIC}
    if restates(cues):
        r["punch_new"] = False
    if seconds and seconds > 27:
        r["tight_middle"] = False
    fails = [k for k, v in r.items() if not v]
    score = max(0, min(100, round(j["score"] + RUBRIC_BASE - RUBRIC_COST * len(fails))))
    funny = max(1, j["funny"] - (1 if len(fails) >= 5 else 0))
    return {**j, "raw_score": j["score"], "raw_funny": j["funny"], "rubric_fails": fails, "score": score, "funny": funny}


DUR_HINT = ("Typical durations: walk_to 1-2.5 s (distance/speed + 0.3), run about half, fly_to 1-2 s, jump 1 s, slip 1.8 s, "
            "grab 0.65 s, throw 0.95 s, place 0.75 s, eat 1.5 s, chase 1.5-3 s, hide 1-2 s, react 0.8-1.8 s (dur 0.6-3.5), "
            "prop_break 0.95 s, toggle 0.55 s, sfx 0.35 s, camera_zoom 0.3 s, pause 0.8 s (dur 0.3-2.5). "
            "Actions run one after another inside a beat; \"together\": true starts an action at the same time as the "
            "previous one (different characters only). The episode ends with a 0.9 s hold.")


def bible(S: dict) -> str:
    """everything the writer may use, in plain text"""
    L = [f"SERIES: {S['name']}. {S['logline']}", f"TONE: {S['tone']}", "", "CHARACTERS (hero first):"]
    for k, c in S["cast"].items():
        caps = []
        if c.get("fixed"):
            caps.append(f"fixed to the wall at mark '{c['home']}', cannot move, can only react")
        if c.get("flier_only"):
            caps.append("only flies (use fly_to; never walk_to/jump)")
        elif c.get("can_fly"):
            caps.append("can walk and fly")
        if not c.get("fixed"):
            caps.append(f"jumps up at most {c['jump_h']} px")
            caps.append({"big": "can lift big things", "small": "can carry small things", "none": "cannot carry"}[c.get("lift", "small")])
        L.append(f"- {k}{' (hero)' if k == S['hero'] else ''}: {c['personality']}. {'; '.join(caps)}.")
    L += ["", "PROPS (name: what; flags):"]
    for k, p in S["props"].items():
        fl = [p["size"]] + [f for f in ("edible", "breakable", "switch", "cover", "wearable") if p.get(f)]
        L.append(f"- {k}: {p['what']} [{', '.join(fl)}]")
    sw, shh = S.get("stage", [1080, 1920])
    L += ["", f"SETS and MARKS (x, y in a {sw}x{shh} frame; y grows downwards; marks on the same 'surface' connect by walking):"]
    for k, st in S["sets"].items():
        L.append(f"- set '{k}': {st['what']}")
        for m, (x, y, sf) in st["marks"].items():
            extra = ""
            if sf in st.get("surfaces", {}):
                extra = f" (on top of the {st['surfaces'][sf]['prop']}; exists only while the {st['surfaces'][sf]['prop']} stands at its place)"
            elif m.startswith("off_"):
                extra = " (off screen: for entering/leaving)"
            L.append(f"    {m}: ({x}, {y}) surface={sf}{extra}")
    L += ["", f"WEATHER: one of {S['weathers']}"]
    return "\n".join(L)


GRAMMAR = """BEAT SHEET GRAMMAR (strict; only these verbs; extra fields are errors):
""" + "\n".join(f"- {v}: needs {req}{' optional ' + str(opt) if opt else ''}: {doc}" for v, (req, opt, doc) in engine.VERBS.items()) + f"""
Every action may also have: "expr" (sets the character's expression as it starts), "together": true, "dur" (react/pause/slip/eat only).
Expressions: {engine.EXPRS}. React poses: {engine.REACT_POSES}. Sound names for sfx: {engine.SFX}.
PHYSICS (the code checks all of this and rejects violations):
- walk_to only between marks on the same surface; to change surface use jump (up at most the jump height; down any height) or fly_to.
- To grab/eat/toggle/break a prop the character must stand at the prop's mark (or right next to it at body height).
- One held prop at a time; throw/place need the prop in hand; eaten props are gone; broken props stay broken.
- Two characters never stand on the same spot: the newcomer stops beside the other one.
- The hero and one rival start on screen (not at off_ marks); the first action is a visible action by a character.
AUTOMATIC BEHAVIOUR (you get it for free, write around it):
- A dripping tap drips by itself every 1.7 s unless something covers it (a tea_towel thrown or placed on it) or plugs it (a cork placed at mark 'tap').
- The toaster's toast flies up whenever the toaster jumps or is shocked. A lamp glows when switched on.
- ENTRANCES: write "start" as where each character should BE when they first act. Anyone who first acts after beat 1
  starts off screen and walks in during the beat before (the engine does it); characters who never act are left out.
  So use only the characters the story needs, and do not give extra characters actions just to keep them busy.
- A wearable (hat, beanie, cap) can start on someone's head: "start": {{"beanie": "on:mia"}}. Anyone can grab it off the
  wearer's head; "wear" puts a held one on a head (own or "on" someone within reach).
- A lid placed on food covers it. Whatever stands on a carried prop goes with it. A prop thrown at a character dazes it (stars).
- Footsteps, flaps, whooshes, boings, thuds, munches and each character's grunts and music theme are added automatically.
""" + DUR_HINT

COMEDY = """COMEDY RULES (a wordless Short, no dialogue, no text on screen, nothing to read):
- Second one: the conflict is visible at once (who wants what, who is in the way). Begin mid-situation, never with an empty set.
- Structure: setup -> 2-3 escalations (rule of three: each attempt bigger) -> a twist the viewer did not expect but that is
  logical -> a final 'button' reaction (the last beat ends on a react, slip, eat or prop_break). Loop-friendly last image.
- Timing is everything: after every gag give the victim a reaction ('take', shocked/sad/angry) and a beat of pause; deadpan
  holds are funnier than rushing. Never more than ~2 s without something changing on screen.
- The hero's plans are careful and logical; they fail in a surprising way. The rival never tries hard and still wins
  (or for once loses). Clear cause and effect: every gag must be understandable from the pictures alone.
- Audience and tone: exactly the series TONE above. No nursery rhymes, no counting, no baby talk.
  Original characters only; never imitate an existing cartoon.
- FUNNY means SURPRISE + CONSEQUENCE: the obvious outcome must never happen; every gag ends with something visibly
  changing (someone slips, is soaked, dazed, loses the prop, a prop breaks, a hat lands on the wrong head). The last
  beat calls back the first one (the same prop or pose, flipped). One clear comic idea per episode, played three ways.
VISUAL GAG PLAYBOOK (reads well in this engine):
1. Slow realisation: react suspicious -> pause -> react shocked with camera_zoom on the face, then camera_zoom wide.
2. Deadpan button: in the last beat the winner reacts smug while the loser reacts sad or angry (together), both in frame.
3. Rule of three: the same attempt three times, each bigger; the third backfires on the one trying.
4. Reversal: the trap or fix catches its own maker.
5. Reveal: a close-up, then camera_zoom wide shows how absurd the situation is.
Keep cause and effect in the same shot (both characters close together on screen); the payoff object must be on screen.
ONLY WHAT THE ENGINE DRAWS EXISTS: the viewer sees characters, the listed props, the verbs above, expressions and the
automatic effects. Never build a joke on anything else (no spitting out a nail, no smells, no thoughts, no writing, no
hidden swaps, no off-screen events): if the payoff is not one of the verbs acting on a listed prop or character, nobody
will see it. A swap the viewer must understand has to happen in plain view, in a close-up (camera_zoom).
TITLE: plain English, <= 60 characters, says the situation without spoiling the twist, at most one emoji, no hashtags.
DESCRIPTION: 1-2 short plain sentences. HASHTAGS: 3-5, e.g. #cartoon #animation #comedy and one about the situation.
GAGS: 2-4 short names of this episode's gags (used to avoid repeating them in later episodes)."""


def example_for(series_key: str) -> str:
    other = {"crabwatch": "kettle_drip", "nightkettle": "crab_lid", "leomia": "pets_vacuum", "pets": "leomia_beanie"}.get(series_key, "crab_lid")
    ex = json.loads((HERE / "fixtures" / f"{other}.json").read_text())
    return ("EXAMPLE of the JSON format only (from the OTHER series; different world, do NOT copy its jokes):\n" +
            json.dumps(ex, ensure_ascii=False))


def used_path(series_key: str) -> Path:
    return HERE / f"used_{series_key}.json"


def load_used(series_key: str) -> list[dict]:
    p = used_path(series_key)
    return json.loads(p.read_text()) if p.exists() else []


def story_prompt(S: dict, seed: dict, used: list[dict]) -> str:
    u = "\n".join(f"- {x['title']}: gags {x.get('gags')}" for x in used[-30:]) or "- (none yet)"
    wide = S.get("stage", [1080, 1920])[0] > S.get("stage", [1080, 1920])[1]
    fmt = ("a 16:9 scene that is ALSO re-shot as a vertical Short: keep the characters of each gag within about 500 px of "
           "each other so the vertical camera can hold them all") if wide else "vertical 9:16"
    if wide:
        fmt += "; plan 5-7 short beats and 24-34 s in total; use at most 3-4 characters"
    return (f"You write one episode of a wordless cartoon Short (20-40 seconds, {fmt}) as a beat sheet that a code "
            f"animation engine will act out exactly.\n\n{bible(S)}\n\n{GRAMMAR}\n\n{COMEDY}\n\n"
            f"ALREADY USED GAGS (never repeat them):\n{u}\n\n{example_for(S['key'])}\n\n"
            + (f"THIS EPISODE'S OUTLINE (written by the show's head writer; stage it beat for beat, keep its twist and "
               f"button, change only what the engine cannot show): {seed['seed']}\n"
               if "SETUP:" in seed["seed"] else f"THIS EPISODE'S PREMISE: {seed['seed']}\n")
            + f"Use set '{seed.get('set')}' and weather '{seed.get('weather')}'.\n"
            f"First, in 'twists', write three different possible twists/payoffs for this premise (one line each: what the "
            f"viewer SEES and why it is funny), then build the episode on the funniest one that the engine can show"
            f"{' (with an outline: its own twist first)' if 'SETUP:' in seed['seed'] else ''}.\n"
            f"Write 6-8 beats totalling 22-30 seconds. Use at most {4 if wide else 3} characters and at most 3 props (clutter hides the "
            f"joke on a phone). Put every character and prop the episode uses in start.")


def _sheet_loop(cli: Client, steps: list[tuple[str, int]], prompt: str, S: dict, used: list[dict], res: dict, key: str, check=None, tidy=None) -> dict:
    """prompted JSON + the code validator; GLM gets several free repair rounds before the paid fallback is tried"""
    from llm import extract_json, validate as schema_errors
    full = prompt + "\n\nReply with one JSON object only, matching this JSON Schema:\n" + json.dumps(STORY_SCHEMA)
    for step, rounds in steps:
        p, last = full, ""
        for i in range(rounds):
            try:
                text = cli.call(step, p, None, 16000, attempt="main" if i == 0 else f"repair{i}")
            except StepFailed as e:
                res.setdefault(key, []).append({"step": step, "round": i, "why": str(e)[:300]})
                if tidy and i + 1 < rounds:   # a free step that rambled: start it afresh
                    p = full
                    continue
                break
            try:
                ep = extract_json(text)
                if tidy and isinstance(ep, dict):
                    ep = tidy(ep)
                    text = json.dumps(ep, ensure_ascii=False)
                errs = schema_errors(ep, STORY_SCHEMA) or (check or (lambda e: engine.validate(e, S, used)))(ep)
            except Exception as e:  # noqa: BLE001
                ep, errs = None, [f"not JSON: {e}"]
            if not errs:
                res[key.replace("failures", "step")] = f"{step} (round {i + 1})"
                return ep
            res.setdefault(key, []).append({"step": step, "round": i, "errors": errs[:8]})
            last = text
            p = (full + "\n\nYour previous reply was:\n" + last[:14000] + "\n\nThe animation engine rejected it:\n- " +
                 "\n- ".join(errs[:20]) + "\nFix every problem (change the beats, marks or order as needed; keep the "
                 "jokes that work) and return the whole corrected JSON object only.")
    raise StepFailed(f"no valid beat sheet after {steps}")


def write_story(cli: Client, S: dict, seed: dict, used: list[dict], res: dict) -> dict:
    if S.get("directed"):   # talking, directed cartoons: writers' room, then staging (writer.py)
        script = res["room"]["pick"] = writer.punch(cli, S, writer.room(cli, S, seed, used, res), res)
        base = writer.stage_prompt(S, seed, used, script, bible(S))
        loop = lambda p, key, n: _sheet_loop(cli, [("toon_stage", n)], p, S, used, res, key, lambda e: writer.seed_errors(e, seed, S) + writer.check(e, S, used, cli.out), lambda e: writer.tidy(e, S))   # noqa: E731
        ep = None
        for script_no in range(3):   # a script that cannot be staged is dropped for the next best one
            try:
                ep = loop(base, "story_failures", 8)
                break
            except StepFailed:
                sc = list(script.get("scores") or []) + [0] * 9
                order = sorted(range(len(res["room"]["drafts"])), key=lambda i: -sc[i])
                rest = [i for i in order if i != int(script.get("best", 0))]
                if script_no >= min(2, len(rest)):
                    raise
                res["room"]["fallback"] = rest[script_no]
                base = writer.stage_prompt(S, seed, used, res["room"]["drafts"][rest[script_no]], bible(S))
        return polish(cli, S, ep, base, loop, res)
    return _sheet_loop(cli, [("toon_story", 6), ("toon_story_fb", 2)], story_prompt(S, seed, used), S, used, res,
                       "story_failures")


def polish(cli: Client, S: dict, ep: dict, base: str, loop, res: dict, rounds: int = 3) -> dict:
    """the script doctor reads what the viewer gets; the sheet is rewritten on the notes; the best-read version is rendered"""
    best, score = ep, None
    for i in range(rounds + 1):
        try:
            d = writer.doctor(cli, S, ep)
        except StepFailed as e:
            res.setdefault("doctor", []).append({"why": str(e)[:200]})
            break
        res.setdefault("doctor", []).append(d)
        if score is None or d["clear"] + d["funny"] > score:
            best, score = ep, d["clear"] + d["funny"]
        if i == rounds or (d["clear"] >= 9 and d["funny"] >= 8) or not d["problems"]:
            break
        try:
            ep = loop(base + "\n\nYour beat sheet was read by the script doctor, who knows only what a viewer sees and hears. He understood: " + d["story"] +
                      "\nFix every one of his problems and keep everything that works:\n- " + "\n- ".join(d["problems"][:6]) +
                      "\n\nThe beat sheet:\n" + json.dumps(ep, ensure_ascii=False), "polish_failures", 5)
        except StepFailed:
            break
    return best


def judge(cli: Client, S: dict, ep: dict, out: Path) -> dict:
    if S.get("directed"):
        cues = json.loads((out / "cues.json").read_text())
        free = os.environ.get("LAB_STEP_TOON_JUDGE", "").startswith("lunaroute")
        extra = (moments_text(ep, out) + CALIBRATION) if free else ""     # Claude's prompt stays as it is
        ask = lambda: cli.json_step("toon_judge", writer.judge_prompt(S, ep, cues, PASS_SCORE) + extra, FREE_SCHEMA if free else JUDGE_SCHEMA,   # noqa: E731
                                    images=[out / "sheet_judge.jpg", out / "first_second_judge.jpg"], max_tokens=3000)
        if not free:
            return ask()
        js = []
        for _ in range(6):   # an empty reply of the free gateway must not cost the episode its verdict (run 49250983185)
            try:
                js.append(ask())
            except StepFailed as e:
                if not js and _ == 5:
                    raise StepFailed(f"no verdict in 6 tries: {e}") from e
            if len(js) == 3:
                break
        if len(js) < 3:
            js = [min(js, key=lambda j: j["score"])] * 3   # fewer than three verdicts: the strictest one counts
        # the free judge wavers by 5-6 points and is far kinder than the Claude final judge (2026-12-17: free 75-80, Claude 40-48 on
        # the same episodes): the STRICTEST verdict counts, and every blocking item any of the three saw
        secs = max((c["t"] + float(c.get("dur") or 0) for c in cues), default=0) + 1.0
        js = sorted((calibrate(j, cues, secs) for j in js), key=lambda j: j["score"])
        return {**js[0], "scores": [j["score"] for j in js], "raw_scores": [j["raw_score"] for j in js],
                "blocking": [b for j in js for b in j["blocking"]][:4]}
    cast = "; ".join(f"{k}: {c['personality']}" for k, c in S["cast"].items() if k in ep["start"])
    return cli.json_step("toon_judge", (
        "You are a strict comedy editor judging a WORDLESS cartoon Short (no dialogue, no on-screen text; music, sound "
        "effects and grunts only) for YouTube Shorts. The first image is the keyframe contact sheet (time and label at the "
        "top-left of each panel: the first panel is 0.5 s in, then the key moments in time order, then the last frame). The second "
        f"image is the frame at 0.5 s, full size.\nSeries: {S['name']} ({S['logline']}). Cast: {cast}.\n"
        f"Title: {ep['title']}\n(You get no script: like a viewer, judge only what the pictures show.)\n\n"
        "Judge only what a scrolling viewer would SEE. Be honest and strict: most model-written gags are not funny.\n"
        "- what_you_see: the story you can follow from the pictures alone (max 60 words).\n"
        "- first_second_clear: at 0.5 s, can a viewer see who wants what / what the conflict is, with no words?\n"
        "- joke_clear: can a viewer get the joke and its payoff with no words?\n"
        "- funny: 1-10 (4 = flat, 5 = mildly amusing, 6 = a real smile, 7 = would rewatch, 8+ = would share).\n"
        "- look: 1-10 (drawing, framing, readability on a phone).\n"
        f"- score: 0-100 overall publishability; {PASS_SCORE} = good enough to publish.\n"
        "- blocking: defects that must stop release: characters hidden or overlapping so an action cannot be read; props "
        "floating or in impossible places; broken, empty or cut-off frames; anything aimed at small children (baby-ish, "
        "nursery); anything that resembles an existing cartoon's characters; anything offensive or unsafe; a joke whose "
        "target is someone's illness, disability or looks (teasing may appear only if it backfires on the teaser). Empty if none. "
        "Do not list taste here.\n"
        "- fixes: up to 4 concrete changes to the beat sheet that would make the joke land or read better (in terms of "
        "actions: move, react, pause, reorder, a different twist).\n- notes: at most 60 words."),
        JUDGE_SCHEMA, images=[out / "sheet_judge.jpg", out / "first_second_judge.jpg"], max_tokens=3000)


UNSEEN = re.compile(r"not (shown|visible|seen|in (the|that|this) (panel|picture|frame))|neither .* nor", re.I)


def passes(j: dict, checks_ok: bool, free: bool = False, measured: bool = False) -> bool:
    """measured: a finished episode whose key moments the geometric check (clarity.event_errors, part of checks_ok) has
    measured on screen. The free judge's "X not shown" items are then not trusted (samples 50060704285 / 50062628219:
    "7.9s: biscuit not visible" on a panel of Biscuit being soaked; four to five such items per run on the same four
    episodes, different ones every run); the final Claude judge still decides"""
    block = [b for b in j["blocking"] if not (measured and checks_ok and UNSEEN.search(b))]
    return bool(checks_ok and j["score"] >= (FREE_FLOOR if free else PASS_SCORE) and j["first_second_clear"] and j["joke_clear"]
                and j["funny"] >= (PASS_FUNNY - 1 if free else PASS_FUNNY) and not block)


def moments_text(ep: dict, out: Path) -> str:
    """the key moments (clarity.py) as a checklist for the free judge: Claude rejects every one whose cause is not in view"""
    import clarity
    try:
        pr = json.loads((out / "props_v.json").read_text())
        tl = json.loads((out / "timeline.json").read_text())
    except (OSError, ValueError):
        return ""
    ev = clarity.key_events(pr, tl, ep)
    if not ev:
        return ""
    try:   # the panels the sheet really has (daily.sheet): a moment with no panel near it cannot be checked on the sheet
        panels = json.loads((out / "sheet_times.json").read_text())
    except (OSError, ValueError):
        panels = None
    rows = []
    for e in ev:
        t = e["f"] / 30
        if panels is not None:
            # live 2026-12-17 (splashback, fetchtrick): "0.2s: pepper takes the hose not shown" had no panel before 0.5 s, and
            # "17.2s ... not shown" was read off the 16.7 s panel; the checklist names the panel to look at, or leaves the
            # moment to the geometric check (clarity.event_errors) that already passed
            near = [u for u in panels if -0.15 <= u - t <= 0.45]
            if not near or t < 0.4:   # the opening take is the state of panel 0.5 s (checked by clarity.first_second_errors)
                continue
            t = min(near, key=lambda u: abs(u - t - 0.2))
        free = " (it was lying free: nobody handed it over)" if e.get("verb") == "grab" and len(e["need"]) == 2 else ""
        rows.append(f"- panel {t:.1f}s: {e['what']}{free} (must be visible together: {', '.join(e['need'])})")
    rows = "\n".join(rows[:12])
    if not rows:
        return ""
    return ("\n\nSTRICT CHECKLIST (the final judge rejects the Short for any single 'no'): for each moment below, find the panel nearest that "
            "time (the panel labelled with that time). Is everyone and everything it names visible TOGETHER in that one panel, so a stranger sees who did what to whom? "
            "For every 'no' add a blocking item \"<time>: <moment> not shown\". Also blocking: a line that names a thing not in its panel, "
            "a speaker not in the panel of their line, a face cut by the frame edge or covered by a card.\n" + rows)


def repair_story(cli: Client, S: dict, seed: dict, used: list[dict], ep: dict, j: dict, checks: dict, res: dict) -> dict:
    probs = list(j.get("blocking") or []) + list(j.get("fixes") or [])
    if j["score"] < PASS_SCORE or j["funny"] < PASS_FUNNY:
        probs.append(f"judge: score {j['score']}, funny {j['funny']}/10; it saw: {j.get('what_you_see', '')[:300]}; notes: {j.get('notes', '')[:300]}")
    if not j["first_second_clear"]:
        probs.append("the conflict is not clear at 0.5 s: open on both characters and the object of desire, already in tension")
    if not j["joke_clear"]:
        probs.append("the joke does not read without words: make cause and effect visible and give the payoff a clear reaction")
    probs += [f"automatic check failed: {k} = {v['value']}" for k, v in checks.items() if not k.startswith("_") and not v["ok"]]
    directed = S.get("directed")
    script = (res.get("room") or {}).get("pick") or {"title": ep.get("title", ""), "script": writer.transcript(ep)}   # saved episodes have no writers' room
    base = writer.stage_prompt(S, seed, used, script, bible(S)) if directed else story_prompt(S, seed, used)
    p = (base + "\n\nYour previous beat sheet was rendered and REJECTED by the editor. Rewrite it to fix "
         "every problem below (you may change the twist and the gags; keep what works):\n- " + "\n- ".join(probs) +
         ("\n\n" + writer.HUMOR if j["funny"] < PASS_FUNNY else "") +
         "\n\nPrevious beat sheet:\n" + json.dumps(ep, ensure_ascii=False))
    return _sheet_loop(cli, [("toon_repair", 6 if directed else 3)], p, S, used, res, "repair_failures",
                       (lambda e: writer.seed_errors(e, seed, S) + writer.check(e, S, used, cli.out)) if directed else None, (lambda e: writer.tidy(e, S)) if directed else None)


def build_and_judge(cli: Client, S: dict, ep: dict, out: Path, res: dict, tag: str) -> tuple[dict, dict]:
    from PIL import Image
    info = TB.build(S["key"], ep, out)
    res.setdefault("render_seconds", 0)
    res["render_seconds"] += info.get("render_seconds", 0)
    Image.open(out / "first_second.png").convert("RGB").save(out / "first_second_judge.jpg", quality=88)
    if S.get("directed") and (out / "short.mp4").exists():   # the free judge looks at the same sheet the final judge will see
        import daily
        moments = [f / 30 for f, lab in info.get("keyframes", []) if lab not in ("line", "first second", "last frame")]
        daily.sheet(out / "short.mp4", out, moments=moments)
    j = judge(cli, S, ep, out)
    res[f"judge_{tag}"] = j
    res[f"checks_{tag}"] = {k: v["value"] for k, v in info["checks"].items() if not k.startswith("_") and not v["ok"]}
    shutil.copyfile(out / "final.mp4", out / f"final_{tag}.mp4")
    if (out / "short.mp4").exists():   # landscape series: keep the vertical Short of this attempt too
        shutil.copyfile(out / "short.mp4", out / f"short_{tag}.mp4")
    res.setdefault("render_seconds", 0)
    res["render_seconds"] += info.get("render_seconds_short", 0)
    shutil.copyfile(out / "sheet_judge.jpg", out / f"sheet_{tag}.jpg")
    shutil.copyfile(out / "cues.json", out / f"cues_{tag}.json")
    return j, info["checks"]


def run(a, res: dict) -> dict:
    S = engine.load_series(a.series)
    seed = next((e for e in S["episodes"] if e["id"] == a.episode), None)
    if a.seed_text:
        seed = {"id": a.episode, "seed": a.seed_text, "set": a.set or list(S["sets"])[0], "weather": a.weather or S["weathers"][0]}
    out = LAB / "out" / f"toon-{a.id}"
    cli = Client(out, max_usd=a.max_usd)
    if a.episode.startswith("auto") and not seed:   # nobody supplied an idea: the room invents one
        seed = (writer.next_plot(S, load_used(a.series), a.id) if S.get("directed") else None) or writer.premise(cli, S, load_used(a.series), a.id)
    if not seed:
        raise SystemExit(f"unknown episode {a.episode}; known: {[e['id'] for e in S['episodes']]}")
    used = load_used(a.series)
    res.update({"id": a.id, "series": a.series, "episode": seed["id"], "seed": seed["seed"],
                "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    if a.fixture:   # calibration: judge an episode the owner already approved, nothing is written
        ep = writer.tidy(json.loads((HERE / "fixtures" / f"{a.fixture}.json").read_text()), S)   # slips code can put right (a speaker drawn asleep)
        res["title"] = ep["title"]
        j, checks = build_and_judge(cli, S, ep, out, res, "first")
        res.update({"pass": passes(j, checks["_all_ok"], free=True, measured=True), "judge": j, "fixture": a.fixture, "episode_json": ep})   # the final judge reads what was built
        return res
    ep = write_story(cli, S, seed, used, res)
    res["title"] = ep["title"]
    j, checks = build_and_judge(cli, S, ep, out, res, "first")
    res["pass"] = passes(j, checks["_all_ok"], free=True)
    if not res["pass"]:
        try:
            ep2 = repair_story(cli, S, seed, used, ep, j, checks, res)
        except StepFailed as e:   # no valid rewrite: the first version and its verdict stand
            res.update(judge=j, episode_json=ep, repair_error=str(e)[:300])
            return res
        res["repaired"] = True
        res["title"] = ep2["title"]
        j2, checks2 = build_and_judge(cli, S, ep2, out, res, "repair")
        res["pass"] = passes(j2, checks2["_all_ok"], free=True)
        if S.get("directed") and not res["pass"] and (j["score"], j["funny"]) > (j2["score"], j2["funny"]):   # the rewrite was worse: keep the first
            res["title"], res["kept"] = ep["title"], "first"
            for a_, b_ in (("final_first.mp4", "final.mp4"), ("short_first.mp4", "short.mp4"), ("sheet_first.jpg", "sheet_judge.jpg"), ("cues_first.json", "cues.json")):
                if (out / a_).exists():
                    shutil.copyfile(out / a_, out / b_)
        else:
            ep, j, checks = ep2, j2, checks2
    res["judge"] = j
    res["episode_json"] = ep
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", required=True)
    ap.add_argument("--episode", required=True)
    ap.add_argument("--id", default="")
    ap.add_argument("--max-usd", type=float, default=0.40)
    ap.add_argument("--fixture", default="", help="judge a hand-made episode instead of writing one")
    ap.add_argument("--seed-text", default="")
    ap.add_argument("--set", default="")
    ap.add_argument("--weather", default="")
    a = ap.parse_args()
    a.id = a.id or f"{a.series}-{a.episode}-{time.strftime('%Y%m%d%H%M')}"
    out = LAB / "out" / f"toon-{a.id}"
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    res: dict = {}
    try:
        run(a, res)
    except (BudgetExceeded, StepFailed, Exception) as e:   # keep what was learned so far, never crash silently
        res.update({"id": a.id, "series": a.series, "episode": a.episode, "pass": False, "error": f"{type(e).__name__}: {e}",
                    "trace": traceback.format_exc()[-2000:]})
    costs = json.loads((out / "costs.json").read_text()) if (out / "costs.json").exists() else []
    res["usd"] = round(sum(c.get("usd", 0) for c in costs), 4)
    res["calls"] = [{k: c.get(k) for k in ("step", "attempt", "model", "in", "out", "usd", "seconds", "error")} for c in costs]
    res["seconds"] = round(time.time() - t0, 1)
    if res.get("pass") and not a.fixture:   # remember the gags so the series never repeats them (YouTube repetitive-content rule)
        ep = res["episode_json"]
        used = load_used(a.series)
        used.append({"id": a.id, "episode": res.get("episode"), "title": ep["title"], "gags": ep.get("gags", []), "signature": engine.signature(ep)})
        used_path(a.series).write_text(json.dumps(used, indent=1, ensure_ascii=False))
    (out / "result.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in res.items() if k not in ("trace", "episode_json", "calls")}, indent=1, ensure_ascii=False))
    sys.exit(0 if res.get("pass") else 1)


if __name__ == "__main__":
    main()
