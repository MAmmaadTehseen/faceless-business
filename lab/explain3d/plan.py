"""lab/explain3d/plan.py: the Explain3D scene planner (round 4, 2026-12-13).

3D is only for stories told by THINGS: space, machines, nature, objects and places. There are no human characters. The
planner therefore does two jobs:

  1. suits_3d(script, channel) -> (bool, reason): can every spoken idea be ACTED by a shot that exists? If not, the topic
     belongs to another style. render_style() turns the refusal into NotFor3D, and the caller renders its other style.
  2. plan(...): one or two catalogue shots per beat (sentence).

Every catalogue shot names the topic it belongs to (`topic`, matched against the whole script) and the words it can act
(`covers`, matched against the beat). The free LunaRoute model (step "plan3d" = lunaroute:glm-5.3, thinking off) chooses
among the shots and says whether the pictures show the whole beat; code then checks topic, words and the quote, so a
model mistake can only lead to a refusal or to the rule-based choice, never to a picture the script does not state.

Usage: python lab/explain3d/plan.py --channel <key> --out <dir> [--no-llm]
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

# Islam Heritage (strict visual rules; added 2026-12-13, awaiting the owner's yes for automatic use): only scenes of machines and buildings made for it, never a person,
# a face or a religious figure; any script that names one is refused below.
ONLY_TOPICS = {"islamheritage": ("noria_", "asbad_")}
NEVER = re.compile(r"\b(prophets?|companions?|qur'?an|allah|muhammad|hadith)\b", re.I)


class NotFor3D(RuntimeError):
    """The topic cannot be told with the 3D library; the caller should use another style."""


def _r(x: str) -> re.Pattern:
    return re.compile(x, re.I)


APOLLO = r"\b(apollo (?:8|10|11|12|14|15|16|17|eight|ten|eleven|twelve)|saturn v)\b"
BEE = r"\b(honey ?bees?|bees?)\b"
TRAP = r"\b(toilet|s-bend|s-trap|s-shaped trap|drain trap|sewer gas)\b"
NORIA = r"\b(norias?)\b"
ASBAD = r"\b(persian windmills?|asbads?|nashtifan|nehbandan|iran\w*)\b"
WATER = r"\b(earth'?s water|world'?s water|fresh ?water|water on earth)\b"
# name: shot + topic (regex on the whole script; "" = any) + covers (regex on the beat) + shows (for the model) + role
#   open = may play under the opening question, close = may play under the follow line, beat2 = needs at least this second
CATALOGUE: dict[str, dict] = {
    # ---- space (Saturn V, Apollo command and service module; no lunar lander, no astronauts)
    "ignition": {"kind": "rocket", "topic": APOLLO, "covers": r"\b(launch\w*|lift\w* off|liftoff|ignit\w*|engines?|took off|blast\w*)\b",
                 "shows": "a Saturn V on its pad beside the red launch tower, engines light, fire and steam burst out", "rank": 3, "then": "tower"},
    "tower": {"kind": "rocket", "topic": APOLLO, "covers": r"\b(launch\w*|lift\w* off|liftoff|climb\w*|saturn v|rocket|took off)\b",
              "shows": "the Saturn V climbs past its launch tower", "rank": 3},
    "ascent": {"kind": "rocket", "topic": APOLLO, "covers": r"\b(climb\w*|rose|sky|saturn v|rocket|soar\w*)\b", "shows": "the rocket climbs into the sky, seen from far away", "rank": 1},
    "staging": {"kind": "rocket", "topic": APOLLO, "covers": r"\b(stages?|separat\w*|dropp\w* away)\b", "shows": "the first stage separates and falls away", "rank": 3},
    "staging2": {"kind": "rocket", "topic": APOLLO, "covers": r"\bsecond stage\b", "also": r"\b(separat\w*|dropp\w*|fell|falls?)\b", "shows": "high above the Earth the empty second stage drops away and the third stage's engine lights", "rank": 5},
    "orbit": {"kind": "rocket", "topic": APOLLO, "covers": r"\b(earth(?:'s)? orbit|orbit(?:ed|ing)? (?:the )?earth|leav\w+ earth|left earth|translunar)\b",
              "shows": "above the Earth, the rocket's last stage fires its engine and leaves Earth orbit", "rank": 3, "open": 1},
    "translunar": {"kind": "rocket", "topic": APOLLO, "covers": r"\b(?:flew|fly|flying|head\w*|travel\w*|journey\w*|coast\w*|way|trip|sent)\b.*\bmoon\b",
                   "shows": "the spacecraft coasts toward a growing Moon", "rank": 3},
    "lunarcircles": {"kind": "rocket", "topic": APOLLO, "covers": r"\bten (?:times|orbits|revolutions)\b|\b10 (?:times|orbits|revolutions)\b", "also": r"\b(moon|lunar)\b",
                     "shows": "the spacecraft circles the whole Moon and draws one ring per orbit, ten rings", "rank": 5, "lead": 14, "label": "10"},
    "lunarorbit": {"kind": "rocket", "topic": APOLLO, "covers": r"\b(lunar orbit|orbit\w* the moon|circl\w*|around the moon|far side|craters?)\b", "shows": "the spacecraft skims over the Moon's craters", "rank": 2, "close": 2},
    "earthrise": {"kind": "rocket", "topic": APOLLO, "covers": r"\b(earthrise|earth ris\w+|rising earth|saw (?:the )?(?:whole )?earth)\b", "shows": "the Earth rises over the Moon's horizon", "rank": 5, "close": 1},
    "splashdown": {"kind": "rocket", "topic": APOLLO, "covers": r"\b(splash\w*|pacific|parachutes?|returned to earth|came home)\b", "shows": "the capsule lands in the ocean under three parachutes", "rank": 4},
    # ---- nature (honeybees)
    "bee_flight": {"set": "meadow", "thing": ["flight", "near"], "topic": BEE, "covers": r"\b(flowers?|fl(?:y|ies|ew)|leav\w+ the hive|hive|forag\w*|food|nectar|pollen)\b",
                   "shows": "a honeybee leaves the hive, flies over the meadow and lands on a flower", "rank": 2, "open": 2},
    "bee_far": {"set": "meadow", "thing": ["flight", "far"], "topic": BEE, "covers": r"\b(farther|far|distance|long way|kilomet\w+|miles?)\b", "shows": "a bee flies a long way over the meadow to distant flowers", "rank": 3},
    "bee_visit": {"set": "meadow", "thing": ["flight", "visit"], "topic": BEE, "covers": r"\b(flowers?|pollinat\w*|bees visit|nectar)\b", "shows": "several bees hover over the flowers", "rank": 1, "close": 2},
    "bee_crowd": {"set": "comb", "thing": ["dance", "crowd"], "topic": BEE, "covers": r"\b(?:with a dance|by dancing|dance|dances|dancing)\b(?!.*waggl)", "shows": "on a crowded honeycomb one bee starts to dance, the others watch", "rank": 4},
    "bee_dance": {"set": "comb", "thing": ["dance", "dance"], "topic": BEE, "covers": r"\b(danc\w*|waggl\w*|figure[- ](?:eight|8))\b", "shows": "on the honeycomb a bee runs a figure-eight, waggling through the middle; a glowing line draws her path", "rank": 3},
    "bee_angle": {"set": "comb", "thing": ["dance", "angle"], "topic": BEE, "covers": r"\b(angle|direction|sun)\b", "shows": "the waggle line, the sun straight up and the angle between them; a flower at the end of the line", "rank": 5},
    "bee_distance": {"set": "comb", "thing": ["dance", "distance"], "topic": BEE, "covers": r"\b(?:long\w*|short\w*) (?:the )?(?:waggle|dance|run)\b|\bdistance\b", "shows": "a short waggle with a near flower beside a long waggle with a far flower", "rank": 5},
    # ---- machines (toilet trap, cut away)
    "trap_question": {"set": "cutaway", "thing": ["trap", "question"], "topic": TRAP, "covers": r"\b(smell|gas|sewer)\b", "shows": "a toilet above the floor, green sewer gas swirling in the sewer under it (the bend is still hidden)", "rank": 1, "open": 1, "only_open": 1},
    "trap_bend": {"set": "cutaway", "thing": ["trap", "bend"], "topic": TRAP, "covers": r"\b(bend|curve|s-shape\w*|trap|u-shape\w*)\b", "shows": "the ground opens and the S-shaped bend in the pipe lights up", "rank": 3},
    "trap_flush": {"set": "cutaway", "thing": ["trap", "flush"], "topic": TRAP, "covers": r"\b(flush\w*|water (?:settles|stays|stands|sits|fills|runs|rushes))\b", "shows": "the toilet flushes, water rushes through and settles in the bend", "rank": 4},
    "trap_gas": {"set": "cutaway", "thing": ["trap", "gas"], "topic": TRAP, "covers": r"\b(seal\w*|block\w*|cannot (?:rise|pass|get)|can'?t (?:rise|pass|get)|stops?|gas(?:es)?)\b", "shows": "green gas rises in the pipe and stops at the standing water", "rank": 4},
    "trap_wide": {"set": "cutaway", "thing": ["trap", "wide"], "topic": TRAP, "covers": r"\b(toilet|pipe|trap)\b", "shows": "the whole toilet and its pipe, cut away", "rank": 0, "close": 1},
    "trap_patent": {"set": "tabletop", "thing": ["document", "stamp", "strap"], "topic": TRAP, "covers": r"\bpatent\w*\b", "shows": "a patent drawing of the S-shaped pipe is sealed with red wax, a lead S-pipe lies on it", "rank": 5},
    # ---- amounts of water
    "water_pour": {"set": "waterworld", "thing": ["water", "pour"], "topic": WATER, "covers": r"\b(earth'?s water|drink)\b", "shows": "a globe of the Earth pours its water into a drinking glass", "rank": 2, "open": 1},
    "water_hundred": {"set": "waterworld", "thing": ["water", "hundred"], "topic": WATER, "covers": r"\b(?:one |a )?(?:hundred|100) glasses\b", "shows": "a hundred glasses land on a tray and fill with water", "rank": 5, "label": "100 glasses"},
    "water_salt": {"set": "waterworld", "thing": ["water", "salt"], "topic": WATER + r"(?=[\s\S]*glasses)", "covers": r"\b(?:ninety-seven|97)\b", "also": r"\bsalt\w*\b", "shows": "97 of the glasses turn sea-green with salt on the rim, three stay clear", "rank": 5},
    "water_fresh": {"set": "waterworld", "thing": ["water", "fresh"], "topic": WATER + r"(?=[\s\S]*glasses)", "covers": r"\btwo\b", "also": r"\b(ice|frozen|glaciers?)\b", "shows": "the three fresh glasses close up; two of them freeze", "rank": 5, "label": "3"},
    "water_ground": {"set": "waterworld", "thing": ["water", "ground"], "topic": WATER, "covers": r"\b(underground|groundwater|aquifers?)\b", "shows": "one glass, not full, drains into a block of earth and fills the rock below", "rank": 5},
    "water_tray": {"set": "waterworld", "thing": ["water", "wide"], "topic": WATER + r"(?=[\s\S]*glasses)", "covers": r"\b(?:glasses|(?:1|one) glass)\b", "shows": "the tray of a hundred glasses: 97 salt, two frozen, and the one glass that is fresh and not frozen, not quite full, rises out of it", "rank": 0, "close": 1, "label": "under 1 glass"},
    # ---- a river wheel (the norias of Hama; timber, stone, water, a mosque as a building; no people)
    "noria_wheel": {"set": "noriaRiver", "thing": ["noria", "wheel"], "topic": NORIA, "covers": r"\b(norias?|wheels?|rivers?|lift\w*|climb\w*|uphill)\b", "shows": "a huge wooden water wheel turns in a river beside a stone aqueduct, blue water riding up in its rim", "rank": 1, "open": 1},
    "noria_build": {"set": "noriaRiver", "thing": ["noria", "build"], "topic": NORIA, "covers": r"\b(built|builders?|1361|1453|wooden|wood|carpenters?|timber)\b", "shows": "beams, rims and boxes fly together and become the wheel, which starts to turn", "rank": 5, "label": "1361"},
    "noria_size": {"set": "noriaRiver", "thing": ["noria", "size"], "topic": NORIA, "covers": r"\b(21|twenty-one|metres|meters|diameter)\b", "shows": "a measuring line grows up beside the whole wheel", "rank": 5, "label": "21 metres"},
    "noria_push": {"set": "noriaRiver", "thing": ["noria", "push"], "topic": NORIA, "covers": r"\b(currents?|push\w*|flow(?:s|ing)?|paddles?)\b", "shows": "close on the water: the river's current pushes the wooden paddles round", "rank": 4},
    "noria_scoop": {"set": "noriaRiver", "thing": ["noria", "scoop"], "topic": NORIA, "covers": r"\b(scoop\w*|fill\w*|dip\w*|box(?:es)?|lit(?:res|ers)|ride up)\b", "shows": "the rim's boxes dip under, fill with water and ride up", "rank": 4},
    "noria_pour": {"set": "noriaRiver", "thing": ["noria", "pour"], "topic": NORIA, "covers": r"\b(pour\w*|empt\w*|spill\w*|tip\w*|top)\b", "shows": "at the top the full boxes tip out into the aqueduct", "rank": 6},
    "noria_aqueduct": {"set": "noriaRiver", "thing": ["noria", "aqueduct"], "topic": NORIA, "covers": r"\b(aqueducts?|gardens?|mosques?|arches)\b", "shows": "the water runs along the arches to a mosque and its gardens, and the plants grow green", "rank": 5},
    "noria_wide": {"set": "noriaRiver", "thing": ["noria", "wide"], "topic": NORIA, "covers": r"\b(norias?)\b", "shows": "the whole wheel turning by the river, calm closing view", "rank": 0, "close": 1},
    # ---- an upright windmill (the asbads of eastern Iran; mud brick, timber, stone, grain; no people)
    "asbad_spin": {"set": "asbadHill", "thing": ["asbad", "spin"], "topic": ASBAD, "covers": r"\b(windmills?|asbads?|carousel|spin\w*)\b", "shows": "seen from above, the upright rotors of a row of mud-brick windmills turn like carousels", "rank": 1, "open": 1},
    "asbad_gap": {"set": "asbadHill", "thing": ["asbad", "gap"], "topic": ASBAD, "covers": r"\b(opening|gap|squeez\w*|funnel\w*|rush\w*)\b", "shows": "the wind squeezes through the opening in the tall wall, a measuring line marks its width", "rank": 6, "label": "1 metre"},
    "asbad_blades": {"set": "asbadHill", "thing": ["asbad", "blades"], "topic": ASBAD, "covers": r"\b(blades?|sails?|push\w*)\b", "shows": "gusts of wind push the tall wooden blades round an upright pole", "rank": 5},
    "asbad_shaft": {"set": "asbadHill", "thing": ["asbad", "shaft"], "topic": ASBAD, "covers": r"\b((?:pole|axle|shaft) (?:also|runs|goes|reaches|passes)|through the roof|room below|downstairs)\b", "shows": "the camera follows the turning pole down through the roof to the millstone in the room below", "rank": 5},
    "asbad_stone": {"set": "asbadHill", "thing": ["asbad", "stone"], "topic": ASBAD, "covers": r"\b(millstones?|stones?|grind\w*)\b", "shows": "close on the heavy round millstone turning", "rank": 2},
    "asbad_shake": {"set": "asbadHill", "thing": ["asbad", "shake"], "topic": ASBAD, "covers": r"\b(stick|shak\w*|trembl\w*|rattl\w*|trickl\w*)\b", "shows": "a small stick trembles on the turning stone and shakes grain down a gutter into the stone", "rank": 6},
    "asbad_flour": {"set": "asbadHill", "thing": ["asbad", "flour"], "topic": ASBAD, "covers": r"\b(flour|more grain|faster|stronger wind)\b", "shows": "the mill speeds up, more grain pours in and flour heaps up around the stone", "rank": 5},
    "asbad_wide": {"set": "asbadHill", "thing": ["asbad", "wide"], "topic": ASBAD, "covers": r"\b(windmills?|asbads?)\b", "shows": "the whole row of windmills turning in the wind, calm closing view", "rank": 0, "close": 1},
}
CHANNEL_TOPIC = {"escapevelocity": "space", "hiddenpowers": "nature", "howitworksdrawn": "machines", "worldinnumbers": "amounts"}


def spec(name: str) -> dict:
    """Catalogue entry -> the props the composition draws."""
    c = CATALOGUE[name]
    if c.get("kind") == "rocket":
        return {"name": name, "kind": "rocket", "rocket": name, "lead": c.get("lead", 3)}
    th = c["thing"]
    out = {"name": name, "kind": "stage", "set": c["set"], "thing": {"kind": th[0], "mode": th[1]}}
    if len(th) > 2:
        out["thing"]["text"] = th[2]
    if c["set"] == "tabletop":
        out.update(cam="dolly_in", framing="medium")
    return out


def _n(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", s.lower().replace("-", " ").replace(",", " ")).strip()


NUMW = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
        "eleven": "11", "twelve": "12", "fifteen": "15", "twenty": "20", "hundred": "100", "thousand": "1000", "million": "1000000",
        "billion": "1000000000"}


def _toks(s: str) -> list[str]:
    return [NUMW.get(t, t) for t in _n(s).split()]


def supported(text: str, beat: str) -> bool:
    """Every token of `text` is in the beat: same word, a number written either way, or an abbreviation (Nov -> November)."""
    bt = _toks(beat)
    return all(t in bt or (t.isalpha() and len(t) >= 3 and any(b.startswith(t) for b in bt)) for t in _toks(text))


def on_topic(name: str, whole: str) -> bool:
    return bool(_r(CATALOGUE[name]["topic"]).search(whole))


def fits(name: str, beat: str, i: int, n: int) -> bool:
    """May this shot play under this beat? Its words must be in the beat; opening and closing shots have their own places."""
    c = CATALOGUE[name]
    if i == n - 1:
        return bool(c.get("close"))
    if i == 0 and c.get("open"):
        return bool(_r(c["covers"]).search(beat))
    if c.get("only_open"):
        return False
    m = _r(c["covers"]).search(beat)
    return bool(m and (not c.get("also") or _r(c["also"]).search(beat)))


def allowed(beat: str, i: int, n: int, whole: str) -> list[str]:
    """Shots that may play under this beat. An opening question uses an opening shot whenever the subject has one."""
    names = [k for k in CATALOGUE if on_topic(k, whole) and fits(k, beat, i, n)]
    if i == 0 and any(CATALOGUE[k].get("open") for k in names):
        names = [k for k in names if CATALOGUE[k].get("open")]
    return names


def rule_choice(beat: str, i: int, n: int, whole: str) -> list[str]:
    """The catalogue shots a beat's own words ask for, best first (used when the model gives nothing valid)."""
    names = allowed(beat, i, n, whole)
    if i == n - 1:
        return sorted(names, key=lambda k: CATALOGUE[k]["close"])
    if i == 0 and any(CATALOGUE[k].get("open") for k in names):
        return sorted((k for k in names if CATALOGUE[k].get("open")), key=lambda k: CATALOGUE[k]["open"])
    return sorted((k for k in names if CATALOGUE[k]["rank"] > 0), key=lambda k: -CATALOGUE[k]["rank"])


def rule_shots(names: list[str], beat: str, i: int, n: int) -> list[tuple[str, str]]:
    """The best shot, plus a second one when other words of a longer beat ask for it; in spoken order, with their quotes."""
    if not names:
        return []
    ms = {k: [m.span() for m in _r(CATALOGUE[k]["covers"]).finditer(beat)] for k in names}
    a = names[0]
    if not ms[a] or i in (0, n - 1):
        return [(a, beat[slice(*ms[a][0])] if ms[a] else " ".join(beat.split()[:5]))]
    picked = [(a, ms[a][0])]
    if len(beat.split()) >= 9:
        for k in (x for x in names[1:] if CATALOGUE[x]["rank"] >= 3):
            far = [sp for sp in ms[k] if sp[0] > ms[a][0][1] + 2 or sp[1] < ms[a][0][0] - 2]
            if far:
                picked.append((k, far[0])); break
    return [(k, beat[sp[0]:sp[1]]) for k, sp in sorted(picked, key=lambda x: x[1])]


def suits_3d(script: dict, channel: str) -> tuple[bool, str]:
    """Free, code-only: is every beat actable? Use it when picking a style for a topic (no model call)."""
    beats = script["narration"]
    whole = " ".join(beats) + " " + script.get("title", "")
    if NEVER.search(whole):
        return False, "never in 3D (Islamic content has its own strict visual rules)"
    only = ONLY_TOPICS.get(channel)
    if only and {k.startswith(only) for k in CATALOGUE if on_topic(k, whole)} != {True}:
        return False, "this channel only uses the 3D scenes made for it (strict visual rules)"
    if not any(on_topic(k, whole) for k in CATALOGUE):
        return False, "no 3D scenes for this subject"
    for i, b in enumerate(beats):
        if not rule_choice(b, i, len(beats), whole):
            return False, f"beat {i + 1} has no 3D scene that acts it: {b[:90]!r}"
    return True, "every beat has a scene"


def prompt(script: dict, channel: str, whole: str) -> str:
    beats = script["narration"]
    n = len(beats)
    lib = {k: v["shows"] for k, v in CATALOGUE.items() if on_topic(k, whole)}
    rows = [{"beat": i, "text": t, "shots_allowed": allowed(t, i, n, whole)} for i, t in enumerate(beats)]
    rules = [
        "Choose the shot or shots for EVERY beat, only from that beat's shots_allowed, so a viewer with the sound off would still recognise what is said.",
        "Use two shots when the beat says two things that different shots act (in spoken order); otherwise one. Never repeat the same shot in two neighbouring beats.",
        "`shows` = the 2-9 words of the beat this shot acts out, COPIED from the beat.",
        "`missing` = any event or object the beat states that none of its shots act ('' if nothing is missing). Names of people, dates and places do not count as missing.",
        "A `label` (optional, at most one per beat, max 3 words) is a small on-screen tag of a number, date or name COPIED from the beat (digits for numbers, 3-letter months). Never label the first or the last beat.",
        "The last beat is the follow line: one calm closing shot.",
    ]
    return ("You direct a 3D explainer Short. The shots that exist:\n" + json.dumps(lib, indent=0) + "\n\nRules:\n- " + "\n- ".join(rules) +
            "\n\nBeats:\n" + json.dumps(rows, indent=0) +
            '\n\nReturn {"beats": [{"beat": 0, "shots": [{"shot": "<name>", "shows": "...", "label": ""}], "missing": ""}]}.')


SCHEMA = {"type": "object", "required": ["beats"], "properties": {"beats": {"type": "array", "items": {"type": "object", "required": ["beat", "shots", "missing"],
          "properties": {"beat": {"type": "integer"}, "missing": {"type": "string"}, "shots": {"type": "array", "items": {
              "type": "object", "required": ["shot", "shows"], "properties": {"shot": {"type": "string"}, "shows": {"type": "string"}, "label": {"type": "string"}}}}}}}}}


def add_label(out: dict, lab: str, beat: str) -> None:
    lab = re.sub(r"[?!.]+$", "", lab.strip())
    toks = _n(lab).split()
    if not toks or len(lab) > 18 or not supported(lab, beat) or (len(toks) > 1 and toks[0] in ("on", "in", "the", "a")):
        return
    bt = _n(beat).split()
    first = NUMW.get(toks[0], toks[0])
    out["label"] = lab.upper()
    out["label_word"] = next((b for b in bt if NUMW.get(b, b) == first or (first.isalpha() and b.startswith(first))), toks[0])


def plan(script: dict, channel: str, out: Path, use_llm: bool = True, sample: bool = True, max_usd: float = 0.0) -> dict:
    """Raises NotFor3D when the topic cannot be acted with the library (same rule for samples and production)."""
    beats = script["narration"]
    n = len(beats)
    whole = " ".join(beats) + " " + script.get("title", "")
    ok, why = suits_3d(script, channel)
    if not ok:
        raise NotFor3D(why)
    result: dict = {"planner": "rules", "beats": [], "rejected": [], "missing": []}
    got: dict[int, dict] = {}
    if use_llm:
        try:
            import llm
            raw = llm.Client(out, max_usd=max_usd).json_step("plan3d", prompt(script, channel, whole), SCHEMA, max_tokens=4000)
            got = {int(b["beat"]): b for b in raw.get("beats", []) if isinstance(b, dict) and "beat" in b}
            result["planner"] = "lunaroute:glm-5.3 + rules"
            (out / "plan_raw.json").write_text(json.dumps(raw, indent=1))
        except Exception as e:  # noqa: BLE001  the rules alone give a valid plan
            result["error"] = f"{type(e).__name__}: {str(e)[:300]}"
    prev = None
    for i, beat in enumerate(beats):
        shots, src = [], "llm"
        g = got.get(i) or {}
        for sh in (g.get("shots") or [])[: 1 if i in (0, n - 1) else 2]:
            name, q = str(sh.get("shot", "")), str(sh.get("shows", ""))
            if name not in allowed(beat, i, n, whole):
                result["rejected"].append({"beat": i, "why": "shot does not act this beat", "shot": sh}); continue
            if not _n(q) or not supported(q, beat):
                result["rejected"].append({"beat": i, "why": "shows is not a quote from the beat", "shot": sh}); continue
            if name == prev or any(x["name"] == name for x in shots):
                result["rejected"].append({"beat": i, "why": "same shot twice in a row", "shot": sh}); continue
            x = spec(name); x["shows"] = q
            if sh.get("label") and 0 < i < n - 1 and not any(y.get("label") for y in shots):
                add_label(x, str(sh["label"]), beat)
            shots.append(x)
        # the beat's strongest rule shot must be there (a counted or named thing is never left out)
        want = [k for k in rule_choice(beat, i, n, whole) if k != prev]
        best = want[0] if want else (rule_choice(beat, i, n, whole)[0])
        if 0 < i < n - 1 and shots and CATALOGUE[best]["rank"] >= 5 and all(x["name"] != best for x in shots):
            x = spec(best); m = _r(CATALOGUE[best]["covers"]).search(beat); x["shows"] = m.group(0)
            shots = shots[:1] + [x]
            result["rejected"].append({"beat": i, "why": f"added {best}: the beat names it"})
        if not shots:
            src = "rules"
            for k, q in rule_shots(want or [best], beat, i, n):
                x = spec(k); x["shows"] = q
                shots.append(x)
        then = CATALOGUE[shots[0]["name"]].get("then") if len(shots) == 1 and 0 < i < n - 1 and len(beat.split()) >= 8 else None
        if then and fits(then, beat, i, n):                # a launch is held down, then climbs: both halves are shown
            x = spec(then); x["shows"] = list(_r(CATALOGUE[then]["covers"]).finditer(beat))[-1].group(0)
            shots.append(x)
        # the counted number of a shot, when the model gave none (also under a closing line that still counts something)
        if i > 0 and not any(y.get("label") for y in shots):
            for x in shots:
                if CATALOGUE[x["name"]].get("label"):
                    add_label(x, CATALOGUE[x["name"]]["label"], beat)
                    if x.get("label"):
                        break
        if g.get("missing") and 0 < i < n - 1:
            result["missing"].append({"beat": i, "missing": str(g["missing"])[:160]})
        prev = shots[-1]["name"]
        result["beats"].append({"beat": i, "source": src, "shots": shots})
    (out / "plan.json").write_text(json.dumps(result, indent=1))
    if not sample and len(result["missing"]) >= 2:      # a script full of things the pictures cannot show: another style
        raise NotFor3D(f"the pictures would miss: {result['missing'][:3]}")
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-llm", action="store_true")
    a = ap.parse_args()
    script = json.loads((HERE / "scripts.json").read_text())[a.channel]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    r = plan(script, a.channel, out, not a.no_llm)
    print(json.dumps({"planner": r["planner"], "beats": [[x["name"] for x in b["shots"]] for b in r["beats"]], "error": r.get("error")}, indent=1))


if __name__ == "__main__":
    main()
