"""lab/explain/acting.py: "acting scenes" for the explain Short (owner feedback 2026-12-11: "if you are saying hours
worked there should be a working person in animation, moving").

For every narration sentence (beat) a planner chooses one scene: a set (or two side-by-side panels for a comparison),
the cast members in it, what each one DOES (an action from the rig library), props and a camera move, so whatever is
said is visibly acted out at that moment. Numbers, charts and stamps from the beat's visual become a SMALL readable
card above the cast (cards()); they never replace the scene.

  python lab/explain/acting.py <id> [--max-usd 0.05] [--fallback]   # plan -> writes "acting" into lab/explain/<id>.json

The planner is ONE call on the free LunaRoute model (step "acting" = lunaroute:glm-5.3, thinking disabled; no Claude
spend). Its reply is validated and cleaned in code (unknown values become safe defaults, every scene must show at
least one moving character, emotional actions and narrative props the sentence does not state are removed); if the
call fails, a keyword planner makes the scenes so a render never breaks.

Round 4 (2026-12-11): cards() lays every number/chart/verdict out in screen pixels with no text under 48 px and reveals
each number, bar and stamp on the frame the narration says it (word timings; never frame 0); actors shrink so a card
never covers a face; a speaker's mouth follows the narration words (lip sync), everyone else breathes and blinks;
four more sets (kitchen, mission control, library, courtyard) and a filled floor in front of every set; Islam Heritage
characters are faceless and never prophets, companions, religious figures or named real people.

Round 5 (2026-12-13): acting Shorts are 18-35 s; one colour per compared thing (chart bar, number, label); close-ups and
period/place sets; clothes of the time; no set more than twice; heads stay clear of cards through the camera move.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path[:0] = [str(LAB / "kit")]

SETS = ["office", "street", "home", "factory", "classroom", "nature", "station", "kitchen", "control", "library", "courtyard", "moon",
        "printshop", "oldstreet", "diner", "medina", "studyhall",
        "onion_closeup", "cells_closeup", "gas_closeup", "eye_closeup", "lander", "alarm_closeup", "newspaper_closeup", "pocket_closeup"]
# round 5: full-panel close-ups that act by themselves (no cast needed; motion/src/lab/acting/closeups.tsx)
CLOSEUPS = {"onion_closeup", "cells_closeup", "gas_closeup", "eye_closeup", "lander", "alarm_closeup", "newspaper_closeup", "pocket_closeup"}
TEXT_SETS = {"alarm_closeup", "newspaper_closeup", "oldstreet", "pocket_closeup"}
# a close-up only where the sentence is about exactly that thing
SET_NEEDS = {"onion_closeup": r"onion", "cells_closeup": r"cells?\b|enzyme", "gas_closeup": r"enzyme|acid|\bgas\b", "eye_closeup": r"\beyes?\b|cornea|tears?\b",
             "lander": r"moon|lunar|lander", "alarm_closeup": r"alarm", "newspaper_closeup": r"newspaper|print|published|\bpost\b|headline|article",
             "pocket_closeup": r"buzz|vibrat|phantom", "diner": r"mcdonald|burger|restaurant|eats?\b|fed|feed|serv|customers?|meals?", "printshop": r"newspaper|print|writer|editor|press|book|journal|joke|abbrev"}
SET_DOC = {"office": "open-plan office with desks", "street": "city street", "home": "living room", "factory": "factory floor",
           "classroom": "classroom with a blackboard", "nature": "outdoors, hills and trees", "station": "train platform",
           "kitchen": "home kitchen with a worktop", "control": "mission control room with consoles",
           "library": "library with tall bookshelves", "courtyard": "historic courtyard with arches and tiles",
           "printshop": "1800s newspaper print room with a hand press (old history only)", "oldstreet": "1800s brick street with gas lamps; panel text = banner words (old history only)",
           "diner": "a burger restaurant with a counter", "medina": "old sandstone town with a minaret (Islamic history)", "studyhall": "old arched study hall with lamps and rugs (Islamic history)",
           "onion_closeup": "CLOSE-UP, no actors: hands cut a big onion, gas rises", "cells_closeup": "CLOSE-UP, no actors: a knife breaks plant cells, an enzyme gets out",
           "gas_closeup": "CLOSE-UP, no actors: one enzyme makes an acid, a second turns it into gas", "eye_closeup": "CLOSE-UP, no actors: a face whose eyes sting and water",
           "lander": "FULL VIEW, no actors: a lunar lander going down to the Moon on its engine", "alarm_closeup": "CLOSE-UP, no actors: a spacecraft computer flashing an alarm; panel text = the code",
           "newspaper_closeup": "CLOSE-UP, no actors: hands hold a front page; panel text = MASTHEAD|date|word|meaning", "pocket_closeup": "CLOSE-UP, no actors: a still phone in a pocket while the brain pictures it buzzing (panel text = twitch: a leg muscle twitches beside the pocket)",
           "moon": "the lunar surface with craters, Earth in the black sky and a lander (people there wear space helmets)"}
ACTIONS = {
    "walk": "walks (use enter/exit to come in or leave)", "run": "runs", "type": "sits at a desk typing on a computer",
    "write": "sits at a desk writing on paper", "point": "points forward while explaining", "point_up": "points up at something (a clock, a sign, the sky)",
    "wave": "waves", "carry": "carries a box while walking", "lift": "lifts a heavy box over the head", "sit": "sits and relaxes",
    "cheer": "jumps and cheers", "watch": "checks a wristwatch, worried about time", "yawn": "yawns and stretches, tired",
    "sleep": "falls asleep at a desk", "talk": "talks with hand gestures", "phone": "looks at a phone", "call": "talks on the phone",
    "drink": "drinks from a coffee cup", "eat": "eats a burger or sandwich (bites and chews)", "think": "thinks, hand on chin, question mark", "shrug": "shrugs, not sure",
    "strike": "strikes a match on a matchbox strip and it lights", "strike_fail": "strikes a match but it does not light",
    "read": "reads a book or paper", "work": "works with a tool at a bench (factory, repair, building)", "gasp": "is surprised, eyes wide",
    "stretch": "stretches arms up, relieved", "nod": "nods, agreeing", "idle": "stands (only for a second, background person)",
    "chop": "chops food on a cutting board at a worktop", "stir": "stirs a pot on the hob", "cry": "has watery eyes, tears run",
    "look_up": "looks up at the sky or a big screen", "clap": "claps, applauding", "listen": "listens and nods slightly",
    "rub_eyes": "wipes streaming eyes, tears run", "pocket": "feels a buzz in the pocket, takes the phone out, nothing there", "hold_sign": "holds up a placard (actor sign = its words, max 12 letters)",
    "laugh": "laughs at a joke", "read_paper": "reads a big open newspaper",
}
SEATED = {"type", "write", "sleep", "sit"}
MOVING = {"walk", "run", "carry"}
RAISED = {"cheer", "stretch", "point_up", "wave", "yawn", "lift"}
# emotional/outcome actions are allowed only when the sentence itself states that feeling or outcome (owner rule: the
# planner never adds drama); anything else is replaced in code by a neutral action
DRAMA = {
    "gasp": r"surpris|shock|wow|amaz|incredib|astonish|stun|unbeliev|!",
    "cheer": r"celebrat|cheer|\bwon\b|\bwin|success|record|landed|victory|hooray|made it",
    "clap": r"celebrat|applau|clap|success|landed|record|ovation",
    "cry": r"\bcr(y|ies|ied)\b|tear|sad|weep|sting|eyes water|irritat",
    "rub_eyes": r"\bcr(y|ies|ied)\b|tears?\b|weep|sting|eyes water|irritat",
    "laugh": r"joke|funny|laugh|silly|humou?r|prank",
    "strike_fail": r"fail|won'?t|doesn'?t|not light|nothing|never light|no flame",
    "yawn": r"sleep|tired|night|rest|bed|yawn|exhaust",
    "sleep": r"sleep|tired|night|rest|bed|nap|asleep",
    "watch": r"time|hour|late|minute|clock|wait|second|long",
    "shrug": r"unsure|nobody knows|unclear|maybe|guess|myth|not sure|unknown",
}
PROPS = {
    "clock": "wall clock; mode 'spin' = hours flying by, 'tick' = normal", "train": "commuter train; mode pass|arrive|leave|stopped",
    "door": "door; mode open|opening|closing|closed", "calendar": "calendar with pages flipping (days passing)",
    "thermometer": "thermometer; mode rise|fall|low|high", "bulb": "light bulb that switches on (an idea, electricity)",
    "coins": "a stack of coins growing (money, pay, prices)", "car": "car driving past", "bus": "bus driving past",
    "boxes": "a pile of boxes", "table": "small table with a computer/phone/cup", "chart": "a board with bars; trend up|down|flat",
    "bricks": "a rough brick wall", "bed": "a bed", "fire": "a small fire",
    "screen": "big wall screen showing a flight path (mission control)", "rocket": "rocket on a far launch pad; mode stand|launch",
    "fountain": "courtyard fountain", "shelf": "a tall bookshelf",
}
# a narrative prop only appears when the sentence names its subject (no decorative clocks, coins or fires)
PROP_NEEDS = {
    "clock": r"hour|time|clock|minute|o'?clock|day|shift|late|long", "coins": r"pay|paid|wage|salary|money|cost|price|dollar|pound|yen|euro|rupee|cash|earn|rich",
    "fire": r"fire|flame|burn|ignit|light|heat", "bulb": r"idea|light|electric|bulb|bright|invent", "thermometer": r"heat|hot|cold|°|degree|temperat|warm",
    "train": r"train|rail|commut|station|metro|subway", "car": r"car|drive|road|traffic|commut", "bus": r"bus|commut|road",
    "rocket": r"rocket|launch|lift ?off|saturn|falcon", "calendar": r"day|week|month|year|date|calendar", "chart": r"rise|grow|fall|trend|percent|data|chart|more|less",
    "bed": r"bed|sleep|night|rest",
}
CAMERAS = ["push_in", "pull_out", "pan_left", "pan_right", "tilt_down", "hold"]
TIMES = {"day": (0.0, 0.05), "sunset": (0.45, 0.5), "night": (0.95, 1.0), "day_to_night": (0.05, 1.0), "night_to_day": (1.0, 0.05),
         "day_to_sunset": (0.0, 0.5)}
SKIN = ["light", "fair", "medium", "tan", "brown", "dark"]
BODIES = ["slim", "regular", "broad", "tall", "kid"]
HAIRS = ["short", "bob", "long", "bun", "bald", "curly", "spiky", "headscarf", "ponytail"]
OUTFITS = ["shirt_tie", "suit", "tshirt", "hoodie", "overalls", "labcoat", "dress", "jacket", "frock", "gown", "robe"]
HATS = ["none", "cap", "hardhat", "tophat", "bonnet", "kufi"]
COLOURS = {"white": "#F5F7FA", "black": "#2A2D36", "navy": "#2E3A59", "grey": "#7A8699", "red": "#D64545", "blue": "#2E86DE",
           "light_blue": "#7FB8E6", "green": "#3E9A4C", "teal": "#1F9E9E", "yellow": "#F2C14E", "orange": "#E8833A",
           "purple": "#7E57C2", "pink": "#E86A9A", "brown": "#8B5A2B", "beige": "#D9C3A0", "maroon": "#8E2C3A"}
HAIR_COLOURS = {"black": "#1E1A18", "dark_brown": "#3B2416", "brown": "#6B3E1E", "blonde": "#E2B65A", "red": "#B5532A",
                "grey": "#9A9AA2", "white": "#E8E8EE"}
FACELESS_CHANNELS = {"islamheritage"}
CHANNEL_NOTES = {
    "islamheritage": ("Everyone is an anonymous ordinary person (students, readers, builders, travellers, traders). NEVER show a prophet, "
                      "a companion of the Prophet, any religious figure, any named real person, worship or prayer. Figures are drawn "
                      "faceless automatically. Use medina, studyhall, courtyard and library; no modern office for old history."),
    "escapevelocity": ("Space topics are acted by the people on Earth: mission control (set control with the 'screen' prop), people "
                       "looking up at the night sky (nature, time night, look_up), a launch watched from far away (rocket prop, mode "
                       "launch only when the sentence is about a launch), a landing with the lander view, people on the Moon with the moon set. "
                       "NEVER use mission control in more than 2 scenes. Never draw astronauts' faces as real people."),
    "whereitallbegan": ("History is acted by plain people of that time, dressed for it automatically before 1900 (no famous people's faces): printshop for "
                        "newspapers and writers, oldstreet for crowds and elections, newspaper_closeup for the printed page, library for reading."),
    "howitworksdrawn": "Food and home topics use the kitchen set (chop, stir, rub_eyes when the sentence says eyes sting or water) and the close-ups for "
                        "anything too small to see; a factory is only for real factories, never for chemistry inside a cell.",
    "hiddenpowers": "Brain and body effects are acted by ordinary people in everyday places (pocket, phone, look, think, gasp only when surprised).",
    "worldinnumbers": "Restaurants and eating use the diner set. Comparisons between countries: two side-by-side panels with the same everyday action (work, commute, sleep, shop).",
}

CAST_SCHEMA = {"type": "object", "required": ["id", "body", "skin", "hair", "outfit", "top", "bottom"], "properties": {
    "id": {"type": "string"}, "who": {"type": "string"}, "body": {"type": "string", "enum": BODIES}, "skin": {"type": "string", "enum": SKIN},
    "hair": {"type": "string", "enum": HAIRS}, "hair_color": {"type": "string", "enum": list(HAIR_COLOURS)},
    "outfit": {"type": "string", "enum": OUTFITS}, "top": {"type": "string", "enum": list(COLOURS)}, "bottom": {"type": "string", "enum": list(COLOURS)},
    "glasses": {"type": "boolean"}, "hat": {"type": "string", "enum": HATS}}}
ACTOR_SCHEMA = {"type": "object", "required": ["id", "action"], "properties": {
    "id": {"type": "string"}, "action": {"type": "string", "enum": list(ACTIONS)},
    "place": {"type": "string", "enum": ["left", "center", "right"]}, "facing": {"type": "string", "enum": ["left", "right"]},
    "enter": {"type": "string", "enum": ["none", "from_left", "from_right"]}, "exit": {"type": "string", "enum": ["none", "to_left", "to_right"]},
    "row": {"type": "string", "enum": ["front", "back"]}, "speaks": {"type": "boolean"}, "sign": {"type": "string"}}}
PROP_SCHEMA = {"type": "object", "required": ["kind"], "properties": {
    "kind": {"type": "string", "enum": list(PROPS)}, "mode": {"type": "string"}, "place": {"type": "string", "enum": ["left", "center", "right"]},
    "items": {"type": "array", "items": {"type": "string"}}, "trend": {"type": "string"}}}
PANEL_SCHEMA = {"type": "object", "required": ["set", "actors"], "properties": {
    "set": {"type": "string", "enum": SETS}, "label": {"type": "string"}, "text": {"type": "string"},
    "actors": {"type": "array", "items": ACTOR_SCHEMA}, "props": {"type": "array", "items": PROP_SCHEMA},
    "extras": {"type": "string", "enum": ["none", "commuters", "workers", "crowd"]}}}
SCHEMA = {"type": "object", "required": ["cast", "scenes"], "properties": {
    "cast": {"type": "array", "items": CAST_SCHEMA},
    "scenes": {"type": "array", "items": {"type": "object", "required": ["beat", "panels", "camera"], "properties": {
        "beat": {"type": "number"}, "acts_out": {"type": "string"}, "time": {"type": "string", "enum": list(TIMES)},
        "panels": {"type": "array", "items": PANEL_SCHEMA}, "camera": {"type": "string", "enum": CAMERAS}}}}}}


def prompt(d: dict) -> str:
    beats = []
    for i, b in enumerate(d["beats"]):
        v = b.get("visual") or {}
        ov = {k: v[k] for k in ("type", "value", "label", "stamp", "claim", "text", "countries", "badge") if k in v}
        if "a" in v:
            ov["compare"] = f"{v['a'].get('label')} {v['a'].get('display')} vs {v['b'].get('label')} {v['b'].get('display')}"
        beats.append(f"{i + 1}. \"{b['say']}\"  (card already shown: {json.dumps(ov, ensure_ascii=False)})")
    acts = "\n".join(f"- {k}: {v}" for k, v in ACTIONS.items())
    props = "\n".join(f"- {k}: {v}" for k, v in PROPS.items())
    sets = ", ".join(f"{k} ({v})" for k, v in SET_DOC.items())
    note = CHANNEL_NOTES.get(d.get("channel", ""), "")
    return f"""You direct a flat 2D cartoon explainer (like a Kurzgesagt / TED-Ed style short). Topic: {d.get('topic')}.
Title: {d.get('hook_title')}. The narration has {len(d['beats'])} sentences (beats). For EVERY beat, plan one scene so that
whatever the sentence says is visibly ACTED OUT by moving cartoon characters at that moment (the viewer should
understand the sentence with the sound off). The numbers/charts listed as card are drawn on top automatically;
your scene shows the people and the situation behind them, never a chart instead of people.
{('Channel: ' + note) if note else ''}

Beats:
{chr(10).join(beats)}

Sets: {sets} (each has a sky that can go from day to night).
Actions (exactly one per actor per scene):
{acts}
Props (optional, at most 2 per panel):
{props}
Cameras: {', '.join(CAMERAS)}. Times: {', '.join(TIMES)}.

Rules:
1. Every scene (except a CLOSE-UP set, which acts by itself) has at least one actor doing a MOVING action that matches the sentence (not idle, not just standing).
   Working hours -> people typing at desks while a clock spins and the sky goes dark; commuting -> people walking
   to a train; leaving work -> people walking out (exit). Pick the most literal everyday action for the words.
2. A sentence that compares two places, people or things -> 2 panels side by side, each with a SHORT uppercase label
   (max 9 characters, e.g. "JAPAN", "UK", "HEAD", "STRIP") and the same action in both, so the difference is visible.
   One subject -> 1 panel. Max 3 actors per panel, never two actors on the same place.
3. Define a cast of 2-5 people. Reuse the same cast id whenever the same person appears again. Ordinary modern
   people: no costumes, no national dress, no flags, no stereotypes; vary body, skin, hair and colours.
4. Consecutive scenes must use DIFFERENT sets, and no set appears in more than 2 scenes. Use a CLOSE-UP set whenever the
   sentence is about exactly that thing. Panel "text" only for sets that ask for it, only words from the narration. Use time day_to_night for long hours or
   the end of a day.
5. NEVER add drama, a feeling or an outcome the sentence does not state: gasp, cheer, clap, cry, strike_fail, shrug, yawn,
   sleep and watch only when the sentence itself says that (surprise, celebration, tears, failure, doubt, tiredness, time).
   Props only when the sentence names that thing; no decorative fire, bulbs, clocks or coins. No text in the scene except
   panel labels. Never show prophets, religious figures, weapons, violence or anyone hurt.
6. "speaks": true on at most ONE actor per scene, only when that person could plausibly be the one saying the sentence
   (asking the hook question, explaining); everyone else listens. Most scenes have no speaker.
7. "acts_out": one short line saying what the viewer sees.
Return {{"cast": [...], "scenes": [one per beat, beat = 1..{len(d['beats'])}]}}."""


# ------------------------------------------------------------------ cleaning (nothing the renderer cannot draw)
def _pick(v, allowed, default):
    return v if v in allowed else default


def clean_cast(c: dict, i: int) -> dict:
    return {"id": str(c.get("id") or f"p{i}")[:20], "body": _pick(c.get("body"), BODIES, "regular"),
            "skin": _pick(c.get("skin"), SKIN, SKIN[i % len(SKIN)]), "hair": _pick(c.get("hair"), HAIRS, "short"),
            "hair_color": _pick(c.get("hair_color"), HAIR_COLOURS, "black"), "outfit": _pick(c.get("outfit"), OUTFITS, "shirt_tie"),
            "top": _pick(c.get("top"), COLOURS, "white"), "bottom": _pick(c.get("bottom"), COLOURS, "navy"),
            "glasses": bool(c.get("glasses")), "hat": _pick(c.get("hat"), HATS, "none"), "who": str(c.get("who", ""))[:60]}


def _calm(action: str, say: str) -> str:
    """An emotional/outcome action the sentence does not state becomes a neutral one (owner rule: no added drama)."""
    rx = DRAMA.get(action)
    if rx and not re.search(rx, say, re.I):
        return {"gasp": "look_up", "cheer": "nod", "clap": "nod", "cry": "think", "rub_eyes": "think", "laugh": "nod", "strike_fail": "strike", "yawn": "stretch",
                "sleep": "sit", "watch": "talk", "shrug": "think"}.get(action, "talk")
    return action


def clean(plan: dict, d: dict) -> dict:
    """Make any plan drawable: one scene per beat, known values only, every scene acted by at least one moving actor,
    no drama or narrative prop the sentence does not state, at most one speaker."""
    cast = [clean_cast(c, i) for i, c in enumerate((plan.get("cast") or [])[:6]) if isinstance(c, dict)]
    ids = {c["id"] for c in cast}
    by_beat = {}
    for s in plan.get("scenes") or []:
        try:
            by_beat.setdefault(int(s.get("beat", 0)) - 1, s)
        except (TypeError, ValueError):
            continue
    fb = fallback(d)
    scenes = []
    for i, b in enumerate(d["beats"]):
        say = b["say"]
        s = by_beat.get(i) or fb["scenes"][i]
        panels = []
        for pn in (s.get("panels") or [])[:2]:
            actors = []
            for a in (pn.get("actors") or [])[:3]:
                aid = str(a.get("id") or "")
                if aid not in ids:
                    c = clean_cast({"id": aid or f"x{len(cast)}"}, len(cast))
                    cast.append(c)
                    ids.add(c["id"])
                    aid = c["id"]
                actors.append({"id": aid, "action": _calm(_pick(a.get("action"), ACTIONS, "talk"), say),
                               "place": _pick(a.get("place"), ["left", "center", "right"], "center"),
                               "facing": _pick(a.get("facing"), ["left", "right"], "right"),
                               "enter": _pick(a.get("enter"), ["none", "from_left", "from_right"], "none"),
                               "exit": _pick(a.get("exit"), ["none", "to_left", "to_right"], "none"),
                               "row": _pick(a.get("row"), ["front", "back"], "front"), "speaks": bool(a.get("speaks")),
                               "sign": str(a.get("sign") or "")[:12].upper() if _words_ok(str(a.get("sign") or ""), d) else ""})
            props = [{"kind": p["kind"], "mode": str(p.get("mode") or ""), "place": _pick(p.get("place"), ["left", "center", "right"], "right"),
                      "items": [x for x in (p.get("items") or []) if x in ("computer", "phone", "cup")], "trend": _pick(p.get("trend"), ["up", "down", "flat"], "up")}
                     for p in (pn.get("props") or [])[:2] if isinstance(p, dict) and p.get("kind") in PROPS
                     and (p["kind"] not in PROP_NEEDS or re.search(PROP_NEEDS[p["kind"]], say, re.I))]
            label = re.sub(r"[^A-Z0-9 &'-]", "", str(pn.get("label") or "").upper())[:12].strip()
            st = _pick(pn.get("set"), SETS, "office")
            if st in SET_NEEDS and not re.search(SET_NEEDS[st], say, re.I):
                st = {"diner": "street", "printshop": "library", "lander": "nature"}.get(st, "home")
            if st in CLOSEUPS:
                actors, props = [], []
            if st not in ("street", "nature", "station", "oldstreet", "medina"):
                pass
            else:   # run4 r8b: a door standing on the pavement, a calendar hanging in the sky
                props = [p for p in props if p["kind"] not in ("door", "calendar", "shelf", "bed", "thermometer")]
            txt = str(pn.get("text") or "")[:70] if st in TEXT_SETS else ""
            if txt and not _words_ok(txt, d):   # on-screen words come from the script, nothing else
                txt = ""
            if st == "courtyard" and d.get("channel") != "islamheritage":   # run4 r3 put Canada in an Islamic courtyard
                st = "street"
            if st == "moon" and not re.search(r"(?i)moon|lunar|apollo|crater", say):
                st = "nature"
            panels.append({"set": st, "label": label, "text": txt, "actors": actors, "props": props,
                           "extras": _pick(pn.get("extras"), ["none", "commuters", "workers", "crowd"], "none")})
        if not panels:
            panels = fb["scenes"][i]["panels"]
        for pn in panels:   # rule 1 in code: somebody moves in every panel
            if pn["set"] in CLOSEUPS:
                continue
            if not pn["actors"]:
                c = cast[0] if cast else clean_cast({"id": "p0"}, 0)
                if not cast:
                    cast.append(c)
                    ids.add(c["id"])
                pn["actors"] = [{"id": c["id"], "action": "talk", "place": "center", "facing": "right", "enter": "none", "exit": "none", "row": "front"}]
            if all(a["action"] in ("idle",) for a in pn["actors"]):
                pn["actors"][0]["action"] = "talk"
        spoke = False   # at most one speaker per scene
        for pn in panels:
            for a in pn["actors"]:
                a["speaks"] = bool(a.get("speaks")) and not spoke
                spoke = spoke or a["speaks"]
        scenes.append({"beat": i + 1, "acts_out": str(s.get("acts_out", ""))[:140], "time": _pick(s.get("time"), TIMES, "day"),
                       "panels": panels, "camera": _pick(s.get("camera"), CAMERAS, "push_in")})
    if not cast:
        cast = [clean_cast({"id": "p0"}, 0)]
    out = {"cast": cast, "scenes": scenes}
    recipes(out, d)
    vary_sets(out, d)
    period_fix(out, d)
    return out


def _words_ok(text: str, d: dict) -> bool:
    """Every word of an on-screen text is said in the narration or stated in the checked facts."""
    src = " ".join([b.get("say", "") for b in d.get("beats") or []] + [f.get("claim", "") for f in d.get("facts") or []]).lower()
    have = set(re.findall(r"[a-z0-9]+", src))
    return all(w in have for w in re.findall(r"[a-z0-9]+", text.lower()))


# sentences whose subject no standing cast can show: the matching close-up is used whatever the planner chose (once each)
RECIPES = [
    (r"\b(cut|cuts|cutting|slic\w+|chop\w*)\b", "onion", "onion_closeup"),
    (r"\b(cells?|lets? an enzyme)\b", "onion", "cells_closeup"),
    (r"\b(acids?|second enzyme)\b", "onion", "gas_closeup"),
    (r"\b(stings?|stinging|cornea|nerves?)\b", "onion", "eye_closeup"),
    (r"\b(toward|towards|down|descen\w+|landed|landing|lands?)\b.*\b(moon|lunar)\b", "apollo|lander|moon", "lander"),
    (r"\balarm\b.*\b\d{3,4}\b|\b\d{3,4}\b.*\balarm\b", "apollo|lander|spacecraft", "alarm_closeup"),
    (r"\btwitch\w*\b", "buzz|vibrat|phantom", "pocket_closeup:twitch"),
]


def recipes(acting: dict, d: dict) -> None:
    topic = " ".join([d.get("topic", ""), d.get("title", "")] + [b.get("say", "") for b in d.get("beats") or []])
    used = {pn["set"] for sc in acting["scenes"] for pn in sc["panels"]}
    last = len(acting["scenes"]) - 1
    for i, sc in enumerate(acting["scenes"]):
        say = d["beats"][i]["say"]
        if i == last or any(pn["set"] in CLOSEUPS for pn in sc["panels"]):
            continue
        for rx, about, kind in RECIPES:
            if kind not in used and re.search(rx, say, re.I) and re.search(about, topic, re.I):
                num = re.search(r"\b\d{3,4}\b", say)
                st, _, word = kind.partition(":")
                sc["panels"] = [{"set": st, "label": "", "text": num.group(0) if kind == "alarm_closeup" and num else word, "actors": [], "props": [], "extras": "none"}]
                used.add(kind)
                break


ALT_SETS = {"escapevelocity": ["control", "nature", "home", "library"], "worldinnumbers": ["street", "diner", "station", "nature", "home", "office"],
            "howitworksdrawn": ["kitchen", "home", "classroom", "library"], "hiddenpowers": ["street", "office", "classroom", "home", "station", "library"],
            "whereitallbegan": ["printshop", "oldstreet", "library", "nature", "street"], "islamheritage": ["courtyard", "medina", "studyhall", "library"]}


def vary_sets(acting: dict, d: dict) -> None:
    """In place (run4 r6: every Apollo scene was the same control room): no set in more than 2 scenes or twice in a row."""
    alts = ALT_SETS.get(d.get("channel", ""), ["street", "home", "office", "nature"])
    count: dict[str, int] = {}
    prev = None
    for i, sc in enumerate(acting["scenes"]):
        if len(sc["panels"]) == 1:
            pn = sc["panels"][0]
            st, seated = pn["set"], any(a["action"] in SEATED or a["action"] in ("chop", "stir") for a in pn["actors"])
            if st not in CLOSEUPS and (count.get(st, 0) >= 2 or st == prev) and not (seated and st == "kitchen"):
                say = d["beats"][i]["say"]
                ok = [x for x in alts if x != prev and count.get(x, 0) < 2 and x != st and (x not in SET_NEEDS or re.search(SET_NEEDS[x], say, re.I))]
                if ok:
                    pn["set"] = min(ok, key=lambda x: count.get(x, 0))
                    pn["props"] = [p for p in pn["props"] if p["kind"] not in ("screen", "shelf", "door")]
        for st in {pn["set"] for pn in sc["panels"]}:
            count[st] = count.get(st, 0) + 1
        prev = sc["panels"][0]["set"] if len(sc["panels"]) == 1 else None


# run4 r4: a 9th-century founder was drawn at an office computer and on a modern street with fire hydrants. Old history
# stays in period sets: no modern rooms, screens, phones or computers before 1900 (Islam Heritage always).
PERIOD_SETS = {"courtyard", "library", "nature", "printshop", "oldstreet", "medina", "studyhall"}
MODERN_ACTIONS = {"phone": "read", "call": "talk", "type": "write", "pocket": "idle"}


def _years(text: str) -> list[int]:
    return [int(y) for y in re.findall(r"(?<![\d,.])(\d{3,4})(?:s\b|\b)", text) if 500 <= int(y) <= 2100]


def _old_history(say: str, channel: str, era: int | None) -> bool:
    years = _years(say)
    if years and min(years) >= 1900:
        return False
    if channel == "islamheritage":
        return True
    if re.search(r"(?i)\b(today|nowadays|these days|you|your)\b", say):   # "you still say it today" is not 1839
        return False
    return channel == "whereitallbegan" and ((bool(years) and max(years) < 1900) or (not years and era is not None and era < 1900))


def period_fix(acting: dict, d: dict) -> None:
    """In place: scenes about the pre-modern past use courtyard/library/nature sets and no modern things."""
    ch = d.get("channel", "")
    allyears = [y for b in d.get("beats") or [] for y in _years(b.get("say", ""))]
    era = min(allyears) if allyears else None
    for i, sc in enumerate(acting.get("scenes") or []):
        say = d["beats"][i]["say"] if i < len(d.get("beats") or []) else ""
        if not _old_history(say, ch, era):
            continue
        sc["period"] = True
        for pn in sc["panels"]:
            if pn["set"] in CLOSEUPS:
                continue
            if pn["set"] not in PERIOD_SETS:
                pn["set"] = "library" if any(a["action"] in ("read", "write", "type") for a in pn["actors"]) else \
                    ("medina" if ch == "islamheritage" else "oldstreet")
            for a in pn["actors"]:
                a["action"] = MODERN_ACTIONS.get(a["action"], a["action"])
            pn["props"] = [p for p in pn.get("props") or [] if p["kind"] not in ("screen", "train", "car", "bus", "rocket", "chart", "table", "clock")]
            if pn["set"] in ("nature", "oldstreet", "medina"):   # run4 r6: a door standing alone in a field
                pn["props"] = [p for p in pn["props"] if p["kind"] not in ("door", "shelf", "fountain")]
            if pn.get("extras") == "commuters":
                pn["extras"] = "crowd"


def period_look(lk: dict, c: dict, i: int, channel: str) -> dict:
    """Clothes of the time for scenes set before 1900 (run4 r8a: hoodies and jeans at an 1840 election)."""
    woman = c["hair"] in ("bob", "long", "bun", "ponytail", "headscarf") or c["outfit"] in ("dress", "gown")
    lk = {k: v for k, v in lk.items() if k != "tie"}
    if channel == "islamheritage":
        lk.update({"outfit": "robe", "hat": "none" if woman else "kufi"})
        if woman:
            lk.update({"hair": "headscarf", "hairColor": COLOURS[["beige", "teal", "maroon"][i % 3]]})
        if lk["top"] in (COLOURS["black"], COLOURS["navy"]):
            lk["top"] = COLOURS["beige"]
        lk["shoe"] = "#6B4423"
        return lk
    cols = ["#2E3A59", "#5A3A22", "#2F4A3A", "#6B2C3A", "#4A4450"]
    if woman:
        lk.update({"outfit": "gown", "hat": "bonnet", "top": ["#6B7FB0", "#A85C6A", "#5F8A6B", "#8A6FA8"][i % 4]})
        if lk["hair"] in ("long", "ponytail", "bob"):
            lk["hair"] = "bun"
    else:
        lk.update({"outfit": "frock", "hat": "tophat" if i % 2 == 0 else "none", "top": cols[i % len(cols)], "bottom": "#B8AE98" if i % 2 else "#4A4450"})
        if lk["hair"] == "spiky":
            lk["hair"] = "short"
    lk["shoe"] = "#1B1410"
    return lk


# ------------------------------------------------------------------ keyword planner (used when the model call fails)
_KW = [
    (r"\b(onion|cook|kitchen|food|chop|knife|fry|boil)\b", "kitchen", "chop", [], "day"),
    (r"\b(eats?|ate|eating|burgers?|meals?|restaurant|mcdonald\W?s)\b", "street", "eat", [], "day"),
    (r"\b(mission control|apollo|landing|nasa|spacecraft|orbit|astronaut)\b", "control", "type", [{"kind": "screen"}], "day"),
    (r"\b(library|book|read|scholar|universit|manuscript|study)\b", "library", "read", [], "day"),
    (r"\b(hours?|work(s|ed|ing|er|ers)?|job|office|overtime|shift)\b", "office", "type", [{"kind": "clock", "mode": "spin"}], "day_to_night"),
    (r"\b(sleep|tired|night|rest)\b", "home", "yawn", [], "night"),
    (r"\b(train|commut\w*|travel|trip)\b", "station", "walk", [{"kind": "train", "mode": "pass"}], "day"),
    (r"\b(pay|paid|wage|salary|money|cost|price|dollars?|pounds?|yen)\b", "office", "talk", [{"kind": "coins"}], "day"),
    (r"\b(school|learn|student|teach)\b", "classroom", "write", [], "day"),
    (r"\b(factory|build|made|make|machine)\b", "factory", "work", [], "day"),
    (r"\b(phone|buzz|vibrat|notification)\b", "street", "phone", [], "day"),
    (r"\b(heat|hot|°C|temperature|degrees?|warm|cold)\b", "classroom", "point", [{"kind": "thermometer", "mode": "rise"}], "day"),
    (r"\b(match|light|lights|fire|burn|flame|ignit\w*|strike)\b", "home", "strike", [], "day"),
    (r"\b(myth|guess|think|believe|actually|really)\b", "street", "think", [], "day"),
    (r"\b(home|leave|left|walk)\b", "street", "walk", [], "sunset"),
]


def fallback(d: dict) -> dict:
    cast = [clean_cast({"id": "a", "body": "slim", "skin": "fair", "hair": "short", "outfit": "shirt_tie", "top": "white", "bottom": "navy"}, 0),
            clean_cast({"id": "b", "body": "regular", "skin": "brown", "hair": "bob", "outfit": "jacket", "top": "teal", "bottom": "grey"}, 1)]
    scenes = []
    cams = ["push_in", "pan_right", "pull_out", "pan_left"]
    for i, b in enumerate(d["beats"]):
        say = b["say"]
        st, act, props, tm = "street", "talk", [], "day"
        for rx, s2, a2, p2, t2 in _KW:
            if re.search(rx, say, re.I):
                st, act, props, tm = s2, a2, p2, t2
                break
        if d.get("channel") == "islamheritage" and st in ("office", "control", "classroom", "factory"):
            st = "library" if act in ("type", "write", "read") else "courtyard"
        v = b.get("visual") or {}
        two = v.get("type") in ("compare", "scale") or len(v.get("countries") or []) == 2
        if two:
            la = (v.get("a") or {}).get("label") or (v.get("countries") or ["A", "B"])[0]
            lb = (v.get("b") or {}).get("label") or (v.get("countries") or ["A", "B"])[1]
            panels = [{"set": st, "label": str(la).upper()[:12], "actors": [{"id": "a", "action": act}], "props": props},
                      {"set": st, "label": str(lb).upper()[:12], "actors": [{"id": "b", "action": act}], "props": props}]
        else:
            act2 = {"type": "listen", "walk": "walk", "talk": "listen", "chop": "listen", "read": "read"}.get(act, "listen")
            panels = [{"set": st, "actors": [{"id": "a", "action": act, "place": "left"}, {"id": "b", "action": act2, "place": "right", "facing": "left"}], "props": props}]
        if act in MOVING:
            for pn in panels:
                for a in pn["actors"]:
                    a["enter"] = "from_left"
        scenes.append({"beat": i + 1, "time": tm, "panels": panels, "camera": cams[i % len(cams)], "acts_out": f"keyword plan: {act} in {st}"})
    return {"cast": cast, "scenes": scenes}


def plan(d: dict, out: Path, max_usd: float = 0.05, use_model: bool = True) -> dict:
    """The model plan (free LunaRoute step 'acting'), cleaned; the keyword plan if the call fails."""
    raw, how = None, "keyword"
    if use_model:
        try:
            from llm import Client   # lab/kit/llm.py
            cli = Client(out, max_usd=max_usd)
            raw = cli.json_step("acting", prompt(d), SCHEMA, max_tokens=8000, check=lambda o: _check(o, d))
            how = "model"
        except Exception as e:   # noqa: BLE001  (a failed planner call never stops a render)
            print(f"acting planner failed, using the keyword plan: {str(e)[:300]}", flush=True)
    res = clean(raw if raw else fallback(d), d)
    res["planner"] = how
    return res


def _check(o: dict, d: dict) -> list[str]:
    e = []
    n = len(d["beats"])
    got = sorted(int(s.get("beat", 0)) for s in o.get("scenes") or [] if isinstance(s.get("beat"), (int, float)))
    if got != list(range(1, n + 1)):
        e.append(f"need exactly one scene per beat 1..{n}, got beats {got}")
    for s in o.get("scenes") or []:
        try:
            say = d["beats"][int(s.get("beat", 0)) - 1]["say"]
        except (IndexError, ValueError, TypeError):
            say = ""
        for pn in s.get("panels") or []:
            if pn.get("set") in CLOSEUPS:
                continue
            if not pn.get("actors"):
                e.append(f"beat {s.get('beat')}: a panel has no actors; every panel needs a moving actor")
            elif all(a.get("action") == "idle" for a in pn["actors"]):
                e.append(f"beat {s.get('beat')}: nobody moves; give an actor a moving action")
            for a in pn.get("actors") or []:
                if _calm(a.get("action", ""), say) != a.get("action"):
                    e.append(f"beat {s.get('beat')}: action {a.get('action')!r} adds a feeling/outcome the sentence does not state; use a neutral action")
        if len(s.get("panels") or []) == 2 and not all((p.get("label") or "").strip() for p in s["panels"]):
            e.append(f"beat {s.get('beat')}: two panels need a short label each")
    return e[:12]


# ------------------------------------------------------------------ layout (pixels for Scene.tsx)
W, H = 1080, 1920
GROUND = 1400          # feet of the front row (the captions at ~1318-1428 may cross the shins; bodies stay big)
TOPS = 478             # cards start below the head plate
HEAD_CLEAR = 24        # px between a card's bottom and the highest head/hand under it


def look(c: dict, faceless: bool = False) -> dict:
    out = {"body": c["body"], "skin": c["skin"], "hair": c["hair"], "hairColor": HAIR_COLOURS.get(c.get("hair_color"), "#1E1A18"),
           "outfit": c["outfit"], "top": COLOURS.get(c["top"], "#F5F7FA"), "bottom": COLOURS.get(c["bottom"], "#2E3A59"),
           "glasses": bool(c.get("glasses")), "hat": c.get("hat", "none")}
    if c["outfit"] in ("shirt_tie", "suit") and c["top"] in ("white", "beige", "light_blue"):
        out["tie"] = "#D64545" if c["body"] != "broad" else "#2E86DE"
    if c["outfit"] == "suit" and c["top"] == "white":
        out["top"] = COLOURS["navy"]
    if faceless:
        out["faceless"] = True
        out["glasses"] = False
    return out


_EXTRA_LOOKS = [
    {"body": "slim", "skin": "tan", "hair": "short", "hair_color": "black", "outfit": "jacket", "top": "grey", "bottom": "black"},
    {"body": "regular", "skin": "light", "hair": "ponytail", "hair_color": "brown", "outfit": "suit", "top": "navy", "bottom": "navy"},
    {"body": "tall", "skin": "dark", "hair": "short", "hair_color": "black", "outfit": "shirt_tie", "top": "light_blue", "bottom": "grey"},
    {"body": "regular", "skin": "medium", "hair": "bun", "hair_color": "dark_brown", "outfit": "hoodie", "top": "maroon", "bottom": "black"},
]


# the camera moves of Scene.tsx: (largest zoom about y = 1100, smallest vertical shift). A zoom lifts heads towards the card.
CAM = {"push_in": (1.06, 0), "pull_out": (1.06, 0), "pan_left": (1.05, 0), "pan_right": (1.05, 0), "tilt_down": (1.05, 0), "hold": (1.05, 0)}


def _highest(limit: float, cam: str) -> float:
    """The smallest y (before the camera move) that never rises above `limit` on screen during the move."""
    k, dy = CAM.get(cam, (1.06, 0))
    return 1100 - (1100 - limit + dy) / k


def _height_units(act: str, body: str, look: dict | None = None) -> float:
    """How far above the feet the highest point (hair, or raised hands) reaches, in character units."""
    h = 1010 if body == "tall" else 700 if body == "kid" else 960
    if act in SEATED:
        h *= 0.8
    if act in RAISED:
        h += 170
    lk = look or {}
    if lk.get("hat") == "tophat":
        h += 85
    elif lk.get("hair") in ("curly", "bun", "spiky") or lk.get("hat", "none") != "none" or lk.get("helmet"):
        h += 45
    if act == "hold_sign":
        h = max(h, 1160)
    if act in ("think", "pocket", "gasp"):   # the question mark beside the head
        h += 70
    return h


# countries the Scene can draw a simple flag for (props.tsx FLAG)
FLAGS = ("CANADA", "JAPAN", "FRANCE", "ITALY", "GERMANY", "IRELAND", "BELGIUM", "POLAND", "INDONESIA", "NIGERIA", "NETHERLANDS", "AUSTRIA", "UKRAINE", "SWEDEN",
         "FINLAND", "DENMARK", "BANGLADESH")


def layout(acting: dict, beat_frames: list[tuple[int, int]], seed: str, card_bottoms: list[float | None],
           timings: list[dict] | None = None, faceless: bool = False, colours: dict | None = None, channel: str = "") -> dict:
    cast = {c["id"]: c for c in acting["cast"]}
    scenes = []
    for i, sc in enumerate(acting["scenes"][:len(beat_frames)]):
        f0, f1 = beat_frames[i]
        n = len(sc["panels"])
        cb = card_bottoms[i] if i < len(card_bottoms) else None
        words = (timings[i]["words"] if timings and i < len(timings) else []) or []
        talk = [[round(w["start"] - f0 / 30, 3), round(w["end"] - f0 / 30, 3)] for w in words]
        panels = []
        cam = sc.get("camera", "push_in")
        if n == 2 and cam in ("pan_left", "pan_right"):
            cam = "push_in"
        # heads stay under the card (and under the label pills of a split) during the whole camera move
        head_top = _highest((cb if cb is not None else TOPS) + HEAD_CLEAR + (92 if n == 2 and any(p.get("label") for p in sc["panels"]) else 0), cam)
        for j, pn in enumerate(sc["panels"]):
            pw = W // n
            px = j * pw
            s0 = 0.6 if n == 1 else 0.5
            actors = []
            front = [a for a in pn["actors"] if a.get("row", "front") == "front"]
            # adults share one size: a raised arm shrank only its owner, who then looked like a child (run5 p1)
            share = min([s0] + [(GROUND - head_top) / _height_units("cheer" if a["action"] in RAISED else a["action"], (cast.get(a["id"]) or {}).get("body", "regular"),
                                                                   period_look(look(cast[a["id"]], faceless), cast[a["id"]], 0, channel) if sc.get("period") else look(cast[a["id"]], faceless))
                                for a in front if a["id"] in cast])
            for k, a in enumerate(pn["actors"]):
                c = cast.get(a["id"]) or clean_cast({"id": a["id"]}, k)
                back = a.get("row") == "back"
                s = s0 * (0.8 if back else 1.0)
                g = GROUND - (80 if back else 0) + (k % 2) * (18 if not back else 0)
                act = a["action"]
                lk = look(c, faceless)
                if channel == "islamheritage" and c["hair"] in ("bob", "long", "bun", "ponytail", "headscarf"):
                    lk["hair"] = "headscarf"
                    if lk.get("hairColor") in (None, COLOURS["black"], COLOURS.get("dark_brown"), COLOURS.get("brown")) or c["hair"] != "headscarf":
                        lk["hairColor"] = COLOURS["teal"]   # a black scarf read as loose black hair
                if sc.get("period"):
                    lk = period_look(lk, c, next((q for q, cc in enumerate(acting["cast"]) if cc["id"] == c["id"]), k), channel)
                # the actor shrinks so no card ever covers the face, hat or raised hands
                s = max(0.3, min(s, share * (0.8 if back else 1.0), (g - head_top) / _height_units("cheer" if act in RAISED else act, c["body"], lk)))
                frac = {"left": 0.27, "center": 0.5, "right": 0.73}[a.get("place", "center")]
                if n == 2:   # comparisons: actors stand towards the outer edges
                    frac = {"left": 0.3, "center": 0.36, "right": 0.5}[a.get("place", "center")] if j == 0 else \
                        {"left": 0.5, "center": 0.64, "right": 0.7}[a.get("place", "center")]
                if n == 2 and len(front) == 2 and a in front and front[0].get("place", "center") != front[1].get("place", "center"):
                    other = front[1 - front.index(a)].get("place", "center")   # two in half a frame: spread, nobody cut at the edge
                    order = ("left", "center", "right")
                    frac = 0.26 if order.index(a.get("place", "center")) < order.index(other) else 0.74
                trio = n == 1 and len(front) == 3 and len({q.get("place", "center") for q in front}) == 3
                if trio and a in front:
                    frac = {"left": 0.2, "center": 0.5, "right": 0.8}[a.get("place", "center")]
                elif len(front) > 1 and a in front and a.get("place", "center") == "center":
                    frac = [0.3, 0.7, 0.5][front.index(a) % 3] if n == 1 else frac
                face = 1 if a.get("facing", "right") == "right" else -1
                if act in SEATED or act in ("chop", "stir"):   # the desk/worktop goes on the facing side: keep it inside the panel
                    frac = (0.24 if n == 1 else 0.14) if face == 1 else (0.76 if n == 1 else 0.86)
                    if n == 2 and j == 1 and face == 1:
                        frac = 0.18
                    if n == 2 and j == 0 and face == -1:
                        frac = 0.82
                taken = [q.get("x2", q["x"]) for q in actors if not q.get("extra")]
                if act in SEATED or act in ("chop", "stir"):   # run4 r4: two seated actors drawn on one chair; mirror, else stand
                    if any(abs(frac * pw - q) < 0.24 * pw for q in taken):
                        if all(abs((1 - frac) * pw - q) >= 0.24 * pw for q in taken):
                            frac, face = 1 - frac, -face
                        else:
                            act = "listen"
                if act not in SEATED and act not in ("chop", "stir") and any(abs(frac * pw - q) < 0.24 * pw for q in taken):   # never two actors on one spot
                    grid = [g_ / 20 for g_ in range(3, 18)]   # 0.15 .. 0.85: the spot furthest from everyone already placed
                    frac = max(grid, key=lambda f: (min(abs(f * pw - q) for q in taken), -abs(f - frac)))
                x = frac * pw
                x2 = None
                if act in MOVING or a.get("enter") != "none" or a.get("exit") != "none":
                    if act not in MOVING:
                        act = "walk"
                    if a.get("enter") in ("from_left", "from_right") and n == 1:   # come in from the nearer side: nobody walks across the others
                        a = {**a, "enter": "from_left" if frac < 0.5 else "from_right" if frac > 0.5 else a["enter"]}
                    if a.get("enter") == "from_left":
                        x, x2, face = -180.0, x, 1
                    elif a.get("enter") == "from_right":
                        x, x2, face = pw + 180.0, x, -1
                    elif a.get("exit") == "to_right":
                        x2, face = pw + 220.0, 1
                    elif a.get("exit") == "to_left":
                        x2, face = -220.0, -1
                    else:   # walking across the panel, never on the spot
                        span = 0.34 * pw
                        x = x - face * span / 2
                        x2 = x + face * span
                if pn["set"] == "moon":   # on the Moon: white suit and a clear helmet
                    lk.update({"top": COLOURS["white"], "bottom": COLOURS["white"], "outfit": "tshirt" if lk["outfit"] == "dress" else lk["outfit"],
                               "helmet": True, "tie": None, "hat": "none"})
                    lk = {k: v for k, v in lk.items() if v is not None}
                ent = {"id": f"{a['id']}{j}", "look": lk, "action": act, "x": round(x, 1), **({"x2": round(x2, 1)} if x2 is not None else {}),
                       "face": face, "s": round(s, 3), "ground": g, "delay": round(0.25 * k, 2) if a.get("enter", "none") != "none" else 0,
                       "seat": "sofa" if pn["set"] == "home" and act == "sit" else "chair"}
                if act == "hold_sign":
                    ent["sign"] = a.get("sign") or "YES"
                if a.get("speaks") and talk and not faceless:
                    ent["talk"] = talk
                actors.append(ent)
            # an outstretched arm never goes through a neighbour (run4 r6): whoever points at someone too close just talks
            for q in actors:
                if q["action"] == "point" and any(0 < (o.get("x2", o["x"]) - q["x"]) * q["face"] < 470 * q["s"] + 60 for o in actors if o is not q):
                    q["action"] = "talk"
            # background extras: people walking past behind the cast
            ex = pn.get("extras", "none")
            if pn["set"] not in CLOSEUPS and (ex != "none" or pn["set"] in ("station", "street") and n == 1):
                cnt = {"crowd": 3, "commuters": 3, "workers": 2}.get(ex, 2)
                for e in range(cnt):
                    el = clean_cast(_EXTRA_LOOKS[(e + i) % len(_EXTRA_LOOKS)], e)
                    dr = 1 if (e + i) % 2 == 0 else -1
                    x0 = -150 - e * 260 if dr > 0 else pw + 150 + e * 260
                    se = s0 * 0.68
                    elk = look(el, faceless)
                    if sc.get("period"):
                        elk = period_look(elk, el, e + 1, channel)
                    se = max(0.26, min(se, (GROUND - 150 - head_top) / _height_units("walk", el["body"], elk)))
                    actors.insert(0, {"id": f"x{e}{j}", "look": elk, "action": "walk", "x": x0, "x2": x0 + dr * (pw + 600), "face": dr,
                                      "s": round(se, 3), "ground": GROUND - 150, "delay": 0, "extra": True})
            props = []
            top_free = (cb + 30) if cb is not None else 640   # wall props hang below a card
            for p in pn["props"]:
                kind, mode = p["kind"], p.get("mode") or ""
                frac = {"left": 0.18, "center": 0.5, "right": 0.82}[p.get("place", "right")]
                x = frac * pw
                if kind == "clock":
                    k = 0.8 if n == 1 else 0.62
                    y = max(760, top_free + 90 * k)
                    if cb is not None and n == 1:
                        x = 0.12 * pw if p.get("place") == "left" else 0.88 * pw
                    if n == 2:
                        x = 0.82 * pw if j == 0 else 0.86 * pw
                    props.append({"kind": "clock", "x": round(x, 1), "y": round(y, 1), "mode": "spin" if "spin" in mode or "fast" in mode else "tick", "k": k})
                elif kind == "train":
                    props.append({"kind": "train", "x": 0, "y": 1250 if pn["set"] == "station" else 1180, "mode": mode if mode in ("pass", "arrive", "leave", "stopped") else "pass"})
                elif kind in ("car", "bus"):
                    props.append({"kind": kind, "x": 0, "y": 1255, "dir": 1 if (i + j) % 2 == 0 else -1})
                elif kind == "door":
                    props.append({"kind": "door", "x": round(x, 1), "y": 1150, "mode": mode if mode in ("open", "opening", "closing", "closed") else "opening"})
                elif kind == "calendar":
                    props.append({"kind": "calendar", "x": round(0.84 * pw if n == 2 else x, 1), "y": round(max(800, top_free + 110), 1), "k": 1 if n == 1 else 0.6})
                elif kind == "bulb":
                    props.append({"kind": "bulb", "x": round(x, 1), "y": round(max(700, top_free + 80), 1), "mode": "off" if mode == "off" else "on"})
                elif kind == "thermometer":
                    props.append({"kind": "thermometer", "x": round(x, 1), "y": 1170, "mode": mode if mode in ("rise", "fall", "low", "high") else "rise", "z": "front"})
                elif kind == "bricks":   # the wall stands right beside whoever strikes or touches it
                    st = next((q for q in actors if q["action"] in ("strike", "strike_fail", "point", "work")), None)
                    if st:
                        bx = st["x"] + st["face"] * 0.24 * pw
                    else:   # nobody touches it: the spot furthest from every actor (never drawn over a body)
                        xs = [q.get("x2", q["x"]) for q in actors if not q.get("extra")]
                        bx = max((0.12 * pw, 0.5 * pw, 0.88 * pw), key=lambda c: min([abs(c - q) for q in xs] or [pw]))
                    props.append({"kind": "bricks", "x": round(min(max(bx, 0.1 * pw), 0.9 * pw), 1), "y": GROUND - 60})
                elif kind == "screen":   # mission control wall screen, centred above the consoles and under any card
                    kk = 1.0 if n == 1 else 0.8
                    props.append({"kind": "screen", "x": round(pw / 2, 1), "y": round(max(760, top_free + 150 * kk), 1), "k": kk})
                elif kind == "rocket":
                    props.append({"kind": "rocket", "x": round(0.8 * pw, 1), "y": 1120, "mode": "launch" if "launch" in mode else "stand", "k": 0.7 if n == 1 else 0.5})
                elif kind == "fountain":
                    props.append({"kind": "fountain", "x": round(x, 1), "y": 1200})
                elif kind == "shelf":
                    props.append({"kind": "shelf", "x": round(x, 1), "y": 1150})
                elif kind in ("coins", "boxes", "chart", "bed", "fire", "table"):
                    props.append({"kind": kind, "x": round(x, 1), "y": GROUND - 70 if kind in ("coins", "fire") else GROUND - 60,
                                  "items": p.get("items") or ["computer"], "trend": p.get("trend", "up"), "z": "front" if kind in ("coins", "fire") else "back"})
            if pn["set"] == "control" and not any(p["kind"] == "screen" for p in props):   # the room's screen is part of the set
                props.insert(0, {"kind": "screen", "x": round(pw / 2, 1), "y": round(max(760, top_free + 150), 1), "k": 1.0 if n == 1 else 0.8})
            if pn["set"] == "courtyard" and n == 1 and not any(p["kind"] == "fountain" for p in props):
                props.insert(0, {"kind": "fountain", "x": round(0.86 * pw, 1), "y": 1200})
            flag = next((f for f in FLAGS if f in (pn.get("label") or "").upper()), None) if n == 2 else None
            if flag and sum(1 for a in actors if not a.get("extra")) == 1 and pn["set"] not in CLOSEUPS:   # which country is this half? its flag says it
                at_left = next(a.get("x2", a["x"]) for a in actors if not a.get("extra")) > pw / 2
                props.append({"kind": "flag", "x": round(40.0 if at_left else pw - 40.0, 1), "y": 1300, "mode": flag, "dir": 1 if at_left else -1, "k": 0.85,
                              "from": round((cb if cb is not None else 452) + 150, 1)})
            # split labels sit in one row right under the card, above every head
            main = next((a for a in actors if not a.get("extra")), None)
            lx = main.get("x2", main["x"]) if main else pw / 2
            ly = (cb + 78) if cb is not None else 560
            # the label pill fits inside its panel whole (run4 r2 cut "CONTROLLE", "GERMANY" at the frame edge)
            lab = pn.get("label") or ""
            lsize = 50.0
            while lsize > 48 and len(lab) * lsize * 0.68 + 48 > pw - 40:
                lsize -= 1
            lw = len(lab) * lsize * 0.68 + 48
            lx = min(max(lx, lw / 2 + 16), pw - lw / 2 - 16) if lw < pw - 32 else pw / 2
            panels.append({"set": pn["set"], "x": px, "w": pw, "label": lab, "labelSize": lsize, "labelX": round(px + lx, 1), "labelY": round(ly, 1),
                           **({"text": pn["text"]} if pn.get("text") else {}), "top": round((cb if cb is not None else 452) + 20 + (92 if n == 2 and lab else 0), 1),
                           "actors": actors, "props": props})
        u0, u1 = TIMES[sc.get("time", "day")]
        if n == 2:   # the same thing has the same colour in the chart and on its label (run4 r8b had them swapped)
            paint_labels(panels, colours or {}, d_compare=sc.get("compare"))
        # a split divider starts under the card (run4 r2: the line ran through the card plates)
        scenes.append({"from": f0, "to": f1, "u0": u0, "u1": u1, "panels": panels, "camera": cam, "focus": [540, 1100], "seed": f"{seed}-{i}",
                       "divTop": round(max(452, cb + 24) if cb is not None else 452, 1)})
    return {"scenes": scenes, "fade": 8}


# ------------------------------------------------------------------ cards (the beat's numbers, readable, on the word)
CARD_TEXT_W = 860      # widest text line inside a card
PAD = 30
MIN_TXT = 48           # nothing smaller on a 1080x1920 frame (readable on a phone)
CARD_STYLE = {   # per channel look (build.THEMES): plate fill/stroke and its text colours
    "flat": {"fill": "rgba(11,18,32,0.9)", "stroke": None, "sw": 8, "rx": 36, "shadow": True, "text": "#F5F7FA", "muted": "#AAB4C5", "light": False},
    "blueprint": {"fill": "rgba(13,59,102,0.94)", "stroke": "#DCEBFF", "sw": 4, "rx": 14, "shadow": False, "text": "#F5F7FA", "muted": "#BFD7F2", "light": False},
    "cartoon": {"fill": "#FFFFFF", "stroke": "#0B0B10", "sw": 9, "rx": 40, "shadow": True, "text": "#0B0B10", "muted": "#4A5060", "light": True},
    "storybook": {"fill": "#F6E7C8", "stroke": "#4A2E14", "sw": 6, "rx": 28, "shadow": True, "text": "#2B1A0B", "muted": "#6B4F33", "light": True},
    "space": {"fill": "rgba(6,10,30,0.9)", "stroke": None, "sw": 5, "rx": 24, "shadow": False, "text": "#F5F7FA", "muted": "#9FB3D9", "light": False},
    "geometric": {"fill": "rgba(14,26,43,0.94)", "stroke": "#D4AF37", "sw": 6, "rx": 20, "shadow": True, "text": "#F5F7FA", "muted": "#C9B98A", "light": False},
}
TINT = {"storybook": {"fill": "#E9CF9E", "o": 0.22, "blend": "multiply"}, "space": {"fill": "#1A2A6E", "o": 0.2, "blend": "multiply"},
        "blueprint": {"fill": "#4F8FD6", "o": 0.14, "blend": "multiply"}, "geometric": {"fill": "#D4AF37", "o": 0.1, "blend": "soft-light"}}
VERDICT_WORDS = r"^(myth|false|wrong|untrue|fact|true|right|actually|really|no|not|nope|yes|wrong\W*)$"


_STOP = {"the", "of", "in", "a", "an", "and", "people", "population", "customers", "all", "total", "average", "age"}


def _tok(label) -> set[str]:
    return {re.sub(r"(ies|s)$", "", w) for w in re.findall(r"[a-z]+", str(label or "").lower().replace("'", "")) if w not in _STOP and len(w) > 1}


def entity_colours(d: dict, col_a: str, col_b: str) -> list[tuple[set[str], str, str]]:
    """[(words naming it, its number's digits, its colour)] for the first pair compared in this Short."""
    for b in d.get("beats") or []:
        v = b.get("visual") or {}
        if v.get("type") in ("compare", "scale") and isinstance(v.get("a"), dict) and isinstance(v.get("b"), dict):
            return [(_tok(v[k].get("label")), _digits(v[k].get("display")), c) for k, c in (("a", col_a), ("b", col_b))]
    return []


def colour_of(text: str, ents: list, number: str | None = None) -> str | None:
    """The colour of the one compared thing `text` names (None when it names both or neither)."""
    hit = [c for words, num, c in ents if words & _tok(text) and (number is None or _digits(number) == num)]
    return hit[0] if len(hit) == 1 else None


def paint_labels(panels: list[dict], ents: list, d_compare=None) -> None:
    cols = [colour_of(p.get("label", ""), ents) for p in panels]
    if not ents or not any(cols):
        return
    both = [e[2] for e in ents]
    for i, p in enumerate(panels):   # a label that names neither gets the colour the other one left
        other = cols[1 - i]
        p["labelFill"] = cols[i] or (both[0] if other == both[1] else both[1])


def _digits(s: str) -> str:
    return re.sub(r"\D", "", str(s or ""))


def _num_at(words: list[tuple[str, int]], target: str) -> int | None:
    t = _digits(target)
    if not t:
        return None
    for txt, fr in words:
        dd = _digits(txt)
        if dd and (dd == t or (len(dd) >= 3 and t.startswith(dd)) or (len(t) >= 3 and dd.startswith(t))):
            return fr
    return None


def _darker(h: str) -> str:
    c = [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    lum = (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255
    k = min(1.0, 0.6 / max(lum, 0.01))
    return "#" + "".join(f"{round(x * k):02X}" for x in c)


def cards(d: dict, parts: list[dict], beat_frames: list[tuple[int, int]], timings: list[dict], eb, accent: str, accent2: str,
          theme: str) -> tuple[list[dict | None], list[float | None]]:
    """One card per beat (or None): screen-pixel plates + elements for acting/Cards.tsx, and each card's bottom y (the
    layout shrinks the actors under it). Every element's `at` is the frame its number/answer is spoken."""
    st = dict(CARD_STYLE.get(theme, CARD_STYLE["flat"]))
    st["stroke"] = st["stroke"] or accent
    light = st.pop("light")
    txt, muted = st.pop("text"), st.pop("muted")
    num_col = txt if light else accent
    bar_a, bar_b = accent, (accent2 if accent2.upper() != accent.upper() else "#F2A33A")
    if light:   # a pale second colour would vanish on a white plate
        bar_b = _darker(bar_b)
    ents = entity_colours(d, bar_a, bar_b)
    d["_colours"] = ents
    style = {k: st[k] for k in ("fill", "stroke", "sw", "rx", "shadow")}
    tw, fit, shorten = eb.tw, eb.fit, eb.shorten

    def fit48(text: str, width: float, lines: int, top: int) -> tuple[int, list[str]]:
        r = fit(text, width, lines, range(top, MIN_TXT - 1, -2))
        if r is None:
            text = shorten(text, width, lines, range(top, MIN_TXT - 1, -2))
            text = re.sub(r"(?i)(\s+(of|the|a|an|and|or|to|in|on|for|with|by|at|from|as|is|was))+$", "", text).strip(" ,;:-")
            r = fit(text, width, lines, range(top, MIN_TXT - 1, -2)) or (MIN_TXT, eb.wrap(text, MIN_TXT, width)[:lines])
        return r

    all_words = [[(w["text"], int(round(w["start"] * 30))) for w in (t.get("words") or [])] for t in timings]
    out, bottoms = [], []
    for i, part in enumerate(parts):
        f0, f1 = beat_frames[i]
        v = (d["beats"][i].get("visual") or {}) if i < len(d["beats"]) else {}
        words = all_words[i] if i < len(all_words) else []
        prev = [w for ws in all_words[:i] for w in ws]
        dur = max(1, f1 - f0)
        start = max(6, f0 + 4)

        def when(target: str, frac: float = 0.55) -> int:
            fr = _num_at(words, target)
            if fr is None and _num_at(prev, target) is not None:
                fr = f0 + 4   # already said in an earlier sentence
            return max(6, fr if fr is not None else f0 + int(frac * dur))

        tp = part["type"]
        els: list[dict] = []
        y = TOPS + PAD
        box_w = 0.0
        card_at = start
        mp = None
        if tp == "hook":
            b = v.get("badge")
            fr = _num_at(words, b) if b else None
            if not b or fr is None:   # the hook number is not said in the hook sentence: no badge (never before it is spoken)
                out.append(None)
                bottoms.append(None)
                continue
            size, ln = fit48(b, 600, 1, 96)
            bw, bh = tw(ln[0], size) + 70, size * 1.4
            els.append({"k": "badge", "cx": 540, "cy": round(TOPS + 20 + bh / 2, 1), "w": round(bw, 1), "h": round(bh, 1), "t": ln[0], "size": size,
                        "fill": colour_of(str((d["beats"][i] or {}).get("say", "")), ents, str(b)) or accent, "ink": "#0B1220", "at": max(6, fr)})
            out.append({"from": f0, "to": f1, "at": max(6, fr), "box": None, "els": els, "style": style})
            bottoms.append(TOPS + 20 + bh + 10)
            continue
        if tp == "bignum":
            vs, vl = fit48(str(v.get("value", "")), CARD_TEXT_W, 1, 140)
            ls, ll = fit48(str(v.get("label", "")), CARD_TEXT_W, 2, 60)
            at = when(str(v.get("value", "")))
            nc = colour_of(str(v.get("label", "")), ents) or num_col
            y += vs * 0.78
            els.append({"k": "text", "t": vl[0], "x": 540, "y": round(y, 1), "size": vs, "fill": nc, "anchor": "middle", "at": at, "count": True})
            box_w = max(box_w, tw(vl[0], vs))
            for ln in ll:
                y += ls * 1.22
                els.append({"k": "text", "t": ln, "x": 540, "y": round(y, 1), "size": ls, "fill": txt, "anchor": "middle", "at": at})
                box_w = max(box_w, tw(ln, ls))
            y += ls * 0.3
            card_at = at
        elif tp in ("compare", "scale"):
            a, b = v.get("a") or {}, v.get("b") or {}
            unit, yr = str(v.get("unit") or "").strip(), str(v.get("year") or "").strip()
            head = " · ".join(x for x in (unit, "" if yr and yr in unit else yr) if x)   # run4 r3: "million people, 2023 · 2023"
            if head:
                hs, hl = fit48(head, CARD_TEXT_W, 1, 52)
                y += hs * 0.8
                els.append({"k": "text", "t": hl[0], "x": 540, "y": round(y, 1), "size": hs, "fill": muted, "anchor": "middle", "at": start})
                box_w = max(box_w, tw(hl[0], hs))
                y += 18
            va, vb = eb._num(a.get("value")) or 0.0, eb._num(b.get("value")) or 0.0
            m = max(va, vb, 1e-9)
            ds = 60
            dw = max(tw(str(a.get("display", "")), ds), tw(str(b.get("display", "")), ds))
            labs = [fit48(str(o.get("label", "")), CARD_TEXT_W, 1, 54) for o in (a, b)]   # whole names, never clipped ("Medical")
            lw = max(tw(l[1][0], l[0]) for l in labs)
            inline = lw + 24 + 260 + 20 + dw <= CARD_TEXT_W
            x0 = 540 - CARD_TEXT_W / 2
            for k, (o, val, col, lab) in enumerate(((a, va, bar_a, labs[0]), (b, vb, bar_b, labs[1]))):
                at = when(str(o.get("display", "")), 0.45 if k == 0 else 0.62)
                ls, ll = lab
                if inline:
                    y += 62
                    els.append({"k": "text", "t": ll[0], "x": round(x0, 1), "y": round(y, 1), "size": ls, "fill": txt, "anchor": "start", "at": start})
                    bx, by = x0 + lw + 24, y - 40   # both bars start on one line
                else:
                    y += ls * 0.85
                    els.append({"k": "text", "t": ll[0], "x": round(x0, 1), "y": round(y, 1), "size": ls, "fill": txt, "anchor": "start", "at": start})
                    bx, by = x0, y + 16
                    y += 16 + 46
                bmax = CARD_TEXT_W - (bx - x0) - dw - 20
                bl = max(16.0, bmax * val / m)
                els.append({"k": "bar", "x": round(bx, 1), "y": round(by, 1), "w": round(bl, 1), "h": 44, "fill": col, "at": at})
                els.append({"k": "text", "t": str(o.get("display", "")), "x": round(bx + bl + 18, 1), "y": round(by + 22 + ds * 0.36, 1), "size": ds,
                            "fill": col if not light else txt, "anchor": "start", "at": at, "count": True})
                y += 14 if inline else 10
            box_w = CARD_TEXT_W
        elif tp == "verdict":
            cs, cl = fit48(str(v.get("claim", "")), CARD_TEXT_W, 2, 56)
            for ln in cl:
                y += cs * 1.18
                els.append({"k": "text", "t": ln, "x": 540, "y": round(y, 1), "size": cs, "fill": txt, "anchor": "middle", "at": start})
                box_w = max(box_w, tw(ln, cs))
            stamp = str(v.get("stamp", "MYTH"))
            fr = next((fr for t, fr in words if re.match(VERDICT_WORDS, re.sub(r"[^a-z]", "", t.lower()))), None)
            at = max(6, fr if fr is not None else f0 + int(0.5 * dur))
            ss = 104
            sw_, sh_ = tw(stamp, ss) + 80, ss * 1.35
            y += 26 + sh_ / 2
            els.append({"k": "stamp", "cx": 540, "cy": round(y, 1), "w": round(sw_, 1), "h": round(sh_, 1), "t": stamp, "size": ss,
                        "fill": "#E0473C" if stamp == "MYTH" else "#22A35A", "at": at})
            y += sh_ / 2 + 4
            box_w = max(box_w, sw_)
        elif tp == "timeline":
            pts = v.get("points") or []
            ys = 56
            yw = max((tw(str(p.get("year", "")), ys) for p in pts), default=100)
            x0 = 540 - CARD_TEXT_W / 2
            for j, p in enumerate(pts[:5]):
                yr = str(p.get("year", ""))
                at = when(yr, 0.15 + 0.7 * j / max(1, len(pts)))
                if j == 0:
                    card_at = at
                ls, ll = fit48(str(p.get("label", "")), CARD_TEXT_W - yw - 30, 1, 52)
                y += 66 if j else 50
                els.append({"k": "text", "t": yr, "x": round(x0, 1), "y": round(y, 1), "size": ys, "fill": num_col, "anchor": "start", "at": at})
                els.append({"k": "text", "t": ll[0], "x": round(x0 + yw + 30, 1), "y": round(y, 1), "size": ls, "fill": txt, "anchor": "start", "at": at})
            y += 16
            card_at = min(e["at"] for e in els) if els else start
            box_w = CARD_TEXT_W
        elif tp == "quote":
            q = d.get("quran") if v.get("quran") else None
            text, ref = (q["english"], q["ref"]) if q else (v.get("text", ""), v.get("ref", ""))
            if q:
                ar_s, ar_l = fit(q["arabic"], CARD_TEXT_W, 2, range(64, MIN_TXT - 1, -4)) or (MIN_TXT, eb.wrap(q["arabic"], MIN_TXT, CARD_TEXT_W)[:2])
                for ln in ar_l:
                    y += ar_s * 1.45
                    els.append({"k": "text", "t": ln, "x": 540, "y": round(y, 1), "size": ar_s, "fill": txt, "anchor": "middle", "at": start, "ar": True})
                    box_w = max(box_w, tw(ln, ar_s))
                y += 10
            qs, ql = fit48(f"“{text}”", CARD_TEXT_W, 3, 52)
            for ln in ql:
                y += qs * 1.2
                els.append({"k": "text", "t": ln, "x": 540, "y": round(y, 1), "size": qs, "fill": txt, "anchor": "middle", "at": start})
                box_w = max(box_w, tw(ln, qs))
            rs, rl = fit48(str(ref), CARD_TEXT_W, 1, 48)
            y += rs * 1.3
            els.append({"k": "text", "t": rl[0], "x": 540, "y": round(y, 1), "size": rs, "fill": num_col, "anchor": "middle", "at": start})
            y += 6
        elif tp == "takeaway":
            ts, tl = fit48(str(v.get("text", "")), CARD_TEXT_W, 3, 72)
            for ln in tl:
                y += ts * 1.18
                els.append({"k": "text", "t": ln, "x": 540, "y": round(y, 1), "size": ts, "fill": txt, "anchor": "middle", "at": start})
                box_w = max(box_w, tw(ln, ts))
            y += ts * 0.3
        elif tp == "icon" and v.get("label"):
            ls, ll = fit48(str(v["label"]), CARD_TEXT_W, 1, 60)
            y += ls * 0.85
            els.append({"k": "text", "t": ll[0], "x": 540, "y": round(y, 1), "size": ls, "fill": txt, "anchor": "middle", "at": start})
            box_w = tw(ll[0], ls)
            y += ls * 0.25
        elif tp == "map" and part.get("clip"):
            clip = part["clip"]
            s = min(CARD_TEXT_W / clip["w"], 290 / clip["h"])
            mw, mh = clip["w"] * s, clip["h"] * s
            part["ovl"] = {"tx": round(540 - s * (clip["x"] + clip["w"] / 2), 1), "ty": round(y - s * clip["y"], 1), "s": round(s, 4),
                           "plate": clip}
            y += mh
            # two lines (run4 r3 cut "OK is understood across dozens of" to one line)
            ls, ll = fit48(str(v.get("label") or ", ".join(v.get("countries") or [])), CARD_TEXT_W, 2, 52)
            box_w = mw
            for ln in ll:
                y += ls * 1.12
                els.append({"k": "text", "t": ln, "x": 540, "y": round(y, 1), "size": ls, "fill": txt, "anchor": "middle", "at": start})
                box_w = max(box_w, tw(ln, ls))
            y += ls * 0.3
            mp = i
        else:   # people (acted by the cast), icon without label: no card
            out.append(None)
            bottoms.append(None)
            continue
        if not els:
            out.append(None)
            bottoms.append(None)
            continue
        assert all(e.get("size", MIN_TXT) >= MIN_TXT for e in els), "card text under 48 px"
        for e in els:
            e["at"] = max(6, min(e["at"], f1 - 16))
            if e.pop("count", None):   # no count-up: every frame shows the true number (run4 ended on 88% for 89%; run5 p1 showed a man of "11")
                e["num"] = True
        bw = max(420.0, box_w + 2 * PAD + 20)
        box = {"x": round(540 - bw / 2, 1), "y": TOPS, "w": round(bw, 1), "h": round(y + PAD - TOPS, 1)}
        c = {"from": f0, "to": f1, "at": max(6, card_at), "box": box, "els": els, "style": style}
        if mp is not None:
            c["map"] = mp
        out.append(c)
        bottoms.append(box["y"] + box["h"])
    return out, bottoms


def tint(theme: str) -> dict | None:
    return TINT.get(theme)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("id")
    ap.add_argument("--max-usd", type=float, default=0.05)
    ap.add_argument("--fallback", action="store_true", help="keyword plan only (no model call)")
    a = ap.parse_args()
    p = HERE / f"{a.id}.json"
    d = json.loads(p.read_text())
    out = LAB / "out" / f"explain-{a.id}"
    out.mkdir(parents=True, exist_ok=True)
    d["acting"] = plan(d, out, a.max_usd, use_model=not a.fallback)
    p.write_text(json.dumps(d, indent=1, ensure_ascii=False))
    (out / "acting_plan.json").write_text(json.dumps(d["acting"], indent=1, ensure_ascii=False))
    print(json.dumps({"planner": d["acting"]["planner"], "scenes": [s.get("acts_out") or s["panels"][0]["set"] for s in d["acting"]["scenes"]]}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
