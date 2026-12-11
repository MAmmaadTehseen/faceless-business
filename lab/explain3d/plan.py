"""lab/explain3d/plan.py: the Explain3D scene planner (3D sprint 1, 2026-12-11).

Turns every beat (sentence) of a checked script into one or two 3D shots from the library in
motion/src/lab/explain3d/lib.tsx (sets, cast actions, acting objects), the Launch3D NASA rocket shots or the People3D
historic scenes. ONE call on the free LunaRoute model (step "plan3d" = lunaroute:glm-5.3, thinking disabled).

The planner may only SHOW what the beat SAYS: every shot carries `shows`, a verbatim quote from its beat, and the code
rejects a shot whose quote is not in the beat, any label whose words/numbers are not in the beat, unknown sets/actions,
people on Islam Heritage, and objects outside their home set. A beat whose plan fails validation falls back to the
directed default for that beat (DEFAULTS), so a render never breaks; the report says which beats came from where.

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

SETS = {
    "office": "office with desks, laptop, window light", "home": "living room with sofa", "bathroom": "tiled bathroom with a toilet",
    "workshop": "18th-century craftsman's workshop with a wooden bench", "street": "modern city street with brick buildings",
    "oldstreet": "old European town street, plaster and timber houses, cobbles (1700s-1800s)", "nature": "meadow with flowers, trees and a beehive",
    "courtyard": "historic sandstone courtyard with arches and a fountain", "hall": "conference hall with a podium and a big wall screen",
    "comb": "macro close-up of a honeycomb inside a hive", "studio": "dark studio for cut-away diagrams",
    "tabletop": "close-up on a wooden table, a softly blurred room behind (for objects that explain an idea)",
    "bakery": "historic bakery: brick oven glowing, work table with dough and crescent rolls",
    "market": "historic market square with stalls of bread and pastries", "citywall": "old city wall walkway at dusk, the city below",
    "paris": "1830s Paris street at dusk with a lit bakery shop front", "cafe": "modern cafe, a round table by a bright window",
}
WHO = {"man": "man (modern clothes)", "woman": "woman (modern clothes)", "dress": "woman in a dress", "worker": "worker in a vest",
       "craftsman": "craftsman or baker (historic)", "officer": "19th-century officer", "presenter": "presenter in a dark suit", "shopper": "shopper"}
ACTIONS = {"walk": "walks across", "walk_in": "walks in and stops", "work": "works with the hands at the bench/desk/table",
           "point": "points at the object", "talk": "talks (mouth follows the narration)", "wave": "waves", "react": "flinches, surprised",
           "clap": "claps", "look_up": "looks up", "sit": "sits", "carry": "carries a box", "flush": "presses the toilet's flush handle",
           "idle": "stands"}
GENERIC_SETS = ["tabletop", "studio"]
THINGS = {  # kind: (allowed sets, first = default; modes; what it shows)
    "toilet": (["bathroom"], ["idle", "flush"], "a toilet; flush = the water swirls down and refills"),
    "trap": (["studio"], ["fill", "seal", "gas"], "cut-away S-bend pipe under a toilet; fill = water settles in the bend; seal/gas = sewer gas bubbles rise and stop at the water"),
    "dance": (["comb"], ["dance", "angle", "distance"], "a honeybee dancing a figure-eight among other bees; angle = shows the waggle angle against vertical and the sun; distance = a longer waggle run"),
    "flight": (["nature"], ["near", "far"], "a honeybee flying from the hive to flowers (far = a long flight)"),
    "clock": (["courtyard"], ["whole", "release"], "an elephant water clock with a tower; release = a ball rolls from the top into a serpent's mouth"),
    "tank": (["studio"], ["float", "sink"], "cut-away water tank with a bowl that has a small hole; sink = it fills and sinks"),
    "book": (["courtyard"], ["open"], "an open illustrated manuscript of machines on a table, a page turns"),
    "screen": (["hall"], ["text"], "a big wall screen that shows `text` when the beat says it"),
    # generic objects: any topic can use them to ACT an idea (amounts, change, time, mechanisms, records, growth)
    "vessel": (GENERIC_SETS, ["fill", "drain", "still"], "a glass vessel of water; fill = it fills up; drain = it empties"),
    "gears": (GENERIC_SETS + ["workshop"], ["turn", "start", "stop"], "meshing gears of a mechanism; start = they begin to turn; stop = they come to rest"),
    "document": (GENERIC_SETS + ["office", "workshop"], ["unroll", "stamp"], "a paper document on a table (no readable text); unroll = it unrolls; stamp = it is stamped (patents, laws, records)"),
    "plant": (GENERIC_SETS + ["nature"], ["grow", "still"], "a seedling in a pot; grow = it grows (growth, nature)"),
    "bulb": (GENERIC_SETS, ["on", "off"], "a light bulb; on = it lights up (electricity, ideas)"),
    "balance": (GENERIC_SETS, ["tip_left", "tip_right", "level"], "a beam balance; a weight lands and it tips (comparisons, more vs less)"),
    "hourglass": (GENERIC_SETS, ["run"], "an hourglass with running sand (time passing, durations)"),
    "stack": (GENERIC_SETS, ["grow", "compare", "shrink"], "stacks of coins; grow = a stack rises; compare = a small and a tall stack; shrink = it falls (amounts, money, counts)"),
    "globe": (GENERIC_SETS, ["spin"], "a spinning desk globe of the Earth (the world, countries, population)"),
    "food": (["cafe", "tabletop", "bakery", "market"], ["croissant", "rolls"], "a plate with a croissant or bread rolls"),
}
ROCKET = {"ignition": "engines ignite at the pad", "tower": "rocket clears the tower", "ascent": "rocket climbs into the sky",
          "staging": "first stage separates", "orbit": "spacecraft in Earth orbit", "translunar": "spacecraft heads for the Moon",
          "lunarorbit": "spacecraft circling the Moon", "earthrise": "Earth rising over the lunar horizon",
          "splashdown": "capsule under parachutes lands in the ocean"}
PLACE_SETS = ("street", "oldstreet", "market", "paris", "citywall")   # sets where a crowd may go about its day
CAMS = ["dolly_in", "push_in", "truck", "orbit", "crane", "low", "wide", "follow"]
FRAMING = ["wide", "medium", "close"]
CHANNEL_KINDS = {"escapevelocity": {"rocket"}}
NO_PEOPLE = {"islamheritage"}

# Directed defaults (used per beat when the planner's beat fails validation).
DEFAULTS = {
    "escapevelocity": [
        [{"kind": "rocket", "rocket": "ignition", "shows": "first people to leave Earth orbit"}],
        [{"kind": "rocket", "rocket": "tower", "shows": "Apollo 8 launched"}, {"kind": "rocket", "rocket": "ascent", "shows": "on a Saturn V"}],
        [{"kind": "rocket", "rocket": "translunar", "shows": "flew to the Moon"}, {"kind": "rocket", "rocket": "lunarorbit", "shows": "circled it ten times"}],
        [{"kind": "rocket", "rocket": "earthrise", "shows": "Earth rising over the lunar horizon"}],
        [{"kind": "rocket", "rocket": "orbit", "shows": "space fact"}],
    ],
    "worldinnumbers": [
        [{"kind": "stage", "set": "street", "cam": "crane", "framing": "wide", "crowd": {"n": 10, "grow": True}, "shows": "eight billion people"}],
        [{"kind": "stage", "set": "hall", "cam": "dolly_in", "actors": [{"who": "presenter", "action": "talk"}],
          "thing": {"kind": "screen", "mode": "text", "text": "15 NOV 2022", "word": "November"}, "shows": "The United Nations marked the day"}],
        [{"kind": "stage", "set": "street", "cam": "truck", "crowd": {"n": 7}, "shows": "seven billion"}],
        [{"kind": "stage", "set": "oldstreet", "cam": "dolly_in", "framing": "wide", "crowd": {"n": 3}, "shows": "Around 1804"}],
        [{"kind": "stage", "set": "street", "cam": "wide", "framing": "wide", "crowd": {"n": 12}, "shows": "world number"}],
    ],
    "howitworksdrawn": [
        [{"kind": "stage", "set": "bathroom", "cam": "dolly_in", "actors": [{"who": "man", "action": "walk_in"}], "thing": {"kind": "toilet", "mode": "idle"},
          "shows": "your toilet"}],
        [{"kind": "stage", "set": "studio", "cam": "push_in", "thing": {"kind": "trap", "mode": "seal"}, "shows": "a bend in the pipe"}],
        [{"kind": "stage", "set": "bathroom", "cam": "push_in", "actors": [{"who": "woman", "action": "flush"}], "thing": {"kind": "toilet", "mode": "flush"},
          "shows": "After every flush"},
         {"kind": "stage", "set": "studio", "cam": "orbit", "thing": {"kind": "trap", "mode": "fill"}, "shows": "water settles in that bend"}],
        [{"kind": "stage", "set": "studio", "cam": "dolly_in", "framing": "close", "thing": {"kind": "trap", "mode": "gas"}, "shows": "gas from the sewer cannot rise"}],
        [{"kind": "stage", "set": "workshop", "cam": "dolly_in", "actors": [{"who": "craftsman", "action": "work"}], "shows": "patented this S-shaped trap"}],
        [{"kind": "stage", "set": "bathroom", "cam": "wide", "framing": "wide", "thing": {"kind": "toilet", "mode": "idle"}, "shows": "everyday thing"}],
    ],
    "hiddenpowers": [
        [{"kind": "stage", "set": "nature", "cam": "truck", "thing": {"kind": "flight", "mode": "near"}, "shows": "where the flowers are"}],
        [{"kind": "stage", "set": "comb", "cam": "push_in", "thing": {"kind": "dance", "mode": "dance"}, "shows": "with a dance"}],
        [{"kind": "stage", "set": "comb", "cam": "dolly_in", "framing": "close", "thing": {"kind": "dance", "mode": "dance"}, "shows": "runs a figure-eight"}],
        [{"kind": "stage", "set": "comb", "cam": "push_in", "thing": {"kind": "dance", "mode": "angle"}, "shows": "The angle of the waggle"}],
        [{"kind": "stage", "set": "comb", "cam": "orbit", "thing": {"kind": "dance", "mode": "distance"}, "shows": "A longer waggle"},
         {"kind": "stage", "set": "nature", "cam": "truck", "thing": {"kind": "flight", "mode": "far"}, "shows": "farther away"}],
        [{"kind": "stage", "set": "nature", "cam": "wide", "framing": "wide", "thing": {"kind": "flight", "mode": "near"}, "shows": "hidden power"}],
    ],
    "whereitallbegan": [
        [{"kind": "stage", "set": "cafe", "cam": "push_in", "thing": {"kind": "food", "mode": "croissant"}, "shows": "the croissant"}],
        [{"kind": "stage", "set": "market", "cam": "truck", "framing": "wide", "crowd": {"n": 5}, "shows": "Its roots are in Austria"},
         {"kind": "stage", "set": "bakery", "cam": "dolly_in", "actors": [{"who": "craftsman", "action": "work"}], "label": "kipferl",
          "shows": "a crescent roll called the kipferl"}],
        [{"kind": "stage", "set": "citywall", "cam": "crane", "framing": "wide", "crowd": {"n": 3}, "label": "legend",
          "shows": "A popular legend ties it to Vienna in 1683"}],
        [{"kind": "stage", "set": "paris", "cam": "follow", "actors": [{"who": "officer", "action": "walk_in"}], "shows": "Austrian officer August Zang"},
         {"kind": "stage", "set": "paris", "cam": "dolly_in", "framing": "wide", "crowd": {"n": 4}, "shows": "a Viennese bakery in Paris"}],
        [{"kind": "stage", "set": "cafe", "cam": "wide", "framing": "wide", "thing": {"kind": "food", "mode": "croissant"}, "shows": "origin story"}],
    ],
    "islamheritage": [
        [{"kind": "stage", "set": "courtyard", "cam": "orbit", "thing": {"kind": "clock", "mode": "whole"}, "shows": "a clock"}],
        [{"kind": "stage", "set": "courtyard", "cam": "push_in", "thing": {"kind": "book", "mode": "open"}, "shows": "his book of ingenious machines"}],
        [{"kind": "stage", "set": "studio", "cam": "dolly_in", "thing": {"kind": "tank", "mode": "float"}, "shows": "a bowl with a small hole floats"}],
        [{"kind": "stage", "set": "studio", "cam": "push_in", "thing": {"kind": "tank", "mode": "sink"}, "shows": "fill and sink"},
         {"kind": "stage", "set": "courtyard", "cam": "crane", "framing": "close", "thing": {"kind": "clock", "mode": "release"}, "shows": "releases a ball into a serpent's mouth"}],
        [{"kind": "stage", "set": "courtyard", "cam": "wide", "framing": "wide", "thing": {"kind": "clock", "mode": "whole"}, "shows": "Islamic heritage"}],
    ],
}


# Generic fallback for production scripts (any topic): one calm shot per beat that only shows a place and people/objects
# going about it, never an event. `shows` is the beat's own opening words, so it always passes the quote check.
GENERIC = {
    "escapevelocity": {"kind": "rocket", "rocket": "orbit"},
    "whereitallbegan": {"kind": "stage", "set": "oldstreet", "crowd": {"n": 4}},
    "islamheritage": {"kind": "stage", "set": "courtyard", "thing": {"kind": "book", "mode": "open"}},
    "worldinnumbers": {"kind": "stage", "set": "tabletop", "thing": {"kind": "globe", "mode": "spin"}},
    "howitworksdrawn": {"kind": "stage", "set": "tabletop", "thing": {"kind": "gears", "mode": "turn"}},
    "hiddenpowers": {"kind": "stage", "set": "nature", "thing": {"kind": "plant", "mode": "grow"}},
}
GENERIC_ANY = {"kind": "stage", "set": "hall", "actors": [{"who": "presenter", "action": "talk"}]}


def generic_shot(channel: str, beat: str, i: int, n: int) -> dict:
    sh = json.loads(json.dumps(GENERIC.get(channel, GENERIC_ANY)))
    sh["shows"] = " ".join(beat.split()[:6])
    if sh["kind"] == "stage":
        sh["cam"] = "wide" if i in (0, n - 1) else CAMS[i % len(CAMS)]
        sh["framing"] = "wide" if i in (0, n - 1) else "medium"
    return sh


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
    for t in _toks(text):
        if t in bt or (t.isalpha() and len(t) >= 3 and any(b.startswith(t) for b in bt)):
            continue
        return False
    return True


def clean_shot(sh: dict, beat: str, channel: str) -> tuple[dict | None, str]:
    """Validate + normalise one shot against the library and the beat. Returns (shot or None, reason)."""
    kinds = CHANNEL_KINDS.get(channel, {"stage"})
    k = sh.get("kind", "stage")
    if k not in kinds:
        return None, f"kind {k} not allowed for {channel}"
    q = str(sh.get("shows", ""))
    if not _n(q) or not supported(q, beat):
        return None, f"shows {sh.get('shows')!r} is not a quote from the beat"
    out: dict = {"kind": k, "shows": sh["shows"]}
    notes = []
    if sh.get("label"):
        lab = re.sub(r"[?!.]+$", "", str(sh["label"]).strip())
        toks = _n(lab).split()
        if toks and supported(lab, beat) and len(lab) <= 22:
            out["label"] = lab.upper()
            # the label appears on the first beat word it names (a number word counts for its digits)
            bt = _n(beat).split()
            first = NUMW.get(toks[0], toks[0])
            out["label_word"] = next((b for b in bt if NUMW.get(b, b) == first or (first.isalpha() and b.startswith(first))), toks[0])
        else:
            notes.append(f"label {lab!r} dropped (not the beat's words)")
    if k == "rocket":
        if sh.get("rocket") not in ROCKET:
            return None, f"unknown rocket shot {sh.get('rocket')}"
        out["rocket"] = sh["rocket"]
        return out, "ok"
    st = sh.get("set")
    th = sh.get("thing") or None
    if th:
        if th.get("kind") not in THINGS:
            return None, f"unknown thing {th.get('kind')}"
        homes, modes, _ = THINGS[th["kind"]]
        st = st if st in homes else homes[0]          # an acting object plays only in one of its sets
        th = {"kind": th["kind"], "mode": th.get("mode") if th.get("mode") in modes else modes[0]}
        if th["kind"] == "screen":
            txt = str((sh.get("thing") or {}).get("text", "")).strip()
            if not txt or not supported(txt, beat) or len(txt) > 16:
                return None, f"screen text {txt!r} not from the beat"
            th["text"] = txt.upper()
            bt = _n(beat).split()
            t0 = _n(txt).split()[0]
            th["word"] = (sh.get("thing") or {}).get("word") or next((b for b in bt if b.startswith(t0) or NUMW.get(b) == t0), t0)
        out["thing"] = th
    if notes:
        out["notes"] = notes
    if st not in SETS:
        return None, f"unknown set {st}"
    out["set"] = st
    out["cam"] = sh.get("cam") if sh.get("cam") in CAMS else "dolly_in"
    out["framing"] = sh.get("framing") if sh.get("framing") in FRAMING else "medium"
    actors = []
    for a in ([] if st == "tabletop" else (sh.get("actors") or [])[:3]):
        if a.get("who") in WHO and a.get("action") in ACTIONS:
            actors.append({"who": a["who"], "action": a["action"]})
    if channel in NO_PEOPLE and (actors or sh.get("crowd")):
        return None, "no people on Islam Heritage"
    if actors:
        out["actors"] = actors
    cr = sh.get("crowd")
    if cr and st in PLACE_SETS:
        out["crowd"] = {"n": max(2, min(12, int(cr.get("n", 6)))), "grow": bool(cr.get("grow"))}
    if not (actors or th or out.get("crowd")):
        return None, "nothing acts in this shot"
    return out, "ok"


def prompt(script: dict, channel: str) -> str:
    kinds = CHANNEL_KINDS.get(channel, {"stage"})
    lib = {"sets": SETS, "cast": WHO, "actions": ACTIONS, "things": {k: {"sets": v[0], "modes": v[1], "shows": v[2]} for k, v in THINGS.items()},
           "camera_moves": CAMS, "framing": FRAMING}
    if "rocket" in kinds:
        lib["rocket_shots"] = ROCKET
    rules = [
        "Plan a 3D shot for EVERY beat (one or two shots per beat) so that what the narrator says is ACTED on screen by moving people or objects.",
        "Show ONLY what the beat states. Never add an event, emotion, person or object the beat does not say.",
        "`shows` = the words of the beat this shot acts out, COPIED from the beat text (3-9 words), never a description of the picture.",
        "A `label` (optional, max 3 words, at most one per beat) is a small on-screen tag of a number, date or name COPIED from the beat (you may write numbers as digits and months as 3 letters). Never label a question or the follow line.",
        "Use only names from the library. A `thing` plays only in one of its `sets`. Prefer an acting object or a working/walking person over a person just standing.",
        "For an idea with no matching scene (an amount, a comparison, time, growth, a mechanism, a record) use a generic object on the tabletop set (vessel, gears, document, plant, bulb, balance, hourglass, stack, globe).",
        "A `crowd` (people going about their day) is only for the street, oldstreet, market, paris and citywall sets.",
        "Camera: slow documentary moves; vary moves between consecutive shots; use wide for openings and endings.",
        "The last beat is the follow line: show a calm, wide version of the main subject.",
    ]
    if channel in NO_PEOPLE:
        rules.append("Islam Heritage: NO people at all (no actors, no crowd). Only objects, places and mechanisms act.")
    if "rocket" in kinds:
        rules.append("This is a spaceflight story: every shot is a rocket shot (launch, flight, orbit, the Moon); the follow line uses orbit or earthrise.")
    if channel == "whereitallbegan":
        rules.append("This is a history story: use the historic sets (oldstreet, market, bakery, citywall, paris) and the cafe for today; a legend gets the label 'legend'.")
    beats = [{"beat": i, "text": t} for i, t in enumerate(script["narration"])]
    return ("You are the director of a 3D explainer Short. Library:\n" + json.dumps(lib, indent=0) + "\n\nRules:\n- " + "\n- ".join(rules) +
            "\n\nBeats:\n" + json.dumps(beats, indent=0) +
            '\n\nReturn {"beats": [{"beat": 0, "shots": [{"kind": "' + "|".join(sorted(kinds)) + '", "set": "...", "cam": "...", "framing": "...", '
            '"actors": [{"who": "...", "action": "..."}], "thing": {"kind": "...", "mode": "...", "text": "..."}, "crowd": {"n": 6, "grow": false}, '
            '"rocket": "...", "label": "...", "shows": "..."}]}]}. Omit fields that do not apply.')


SCHEMA = {"type": "object", "required": ["beats"], "properties": {"beats": {"type": "array", "items": {"type": "object", "required": ["beat", "shots"],
          "properties": {"beat": {"type": "integer"}, "shots": {"type": "array", "items": {"type": "object"}}}}}}}


def plan(script: dict, channel: str, out: Path, use_llm: bool = True, sample: bool = True, max_usd: float = 0.0) -> dict:
    """sample=True: the six sample scripts (directed DEFAULTS per beat); False: any production script (GENERIC)."""
    beats = script["narration"]
    result = {"planner": "default", "beats": [], "rejected": []}
    got: dict[int, list] = {}
    if use_llm:
        try:
            import llm
            cl = llm.Client(out, max_usd=max_usd)
            raw = cl.json_step("plan3d", prompt(script, channel), SCHEMA, max_tokens=6000)
            got = {int(b["beat"]): b.get("shots") or [] for b in raw.get("beats", []) if isinstance(b, dict) and "beat" in b}
            result["planner"] = "lunaroute:glm-5.3"
            (out / "plan_raw.json").write_text(json.dumps(raw, indent=1))
        except Exception as e:  # noqa: BLE001  the defaults keep the render alive
            result["error"] = str(e)[:400]
    for i, beat in enumerate(beats):
        shots, src = [], "llm"
        for sh in (got.get(i) or [])[:2]:
            c, why = clean_shot(sh, beat, channel)
            if c:
                shots.append(c)
            else:
                result["rejected"].append({"beat": i, "why": why, "shot": sh})
        if not shots:
            src = "default"
            dflt = DEFAULTS.get(channel, [])
            if sample and i < len(dflt) and len(dflt) == len(beats):
                shots = [clean_shot(sh, beat, channel)[0] or sh for sh in dflt[i]]
            else:
                g = generic_shot(channel, beat, i, len(beats))
                shots = [clean_shot(g, beat, channel)[0] or g]
                src = "generic"
        result["beats"].append({"beat": i, "source": src, "shots": shots})
    (out / "plan.json").write_text(json.dumps(result, indent=1))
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
    print(json.dumps({"planner": r["planner"], "sources": [b["source"] for b in r["beats"]], "rejected": len(r["rejected"]),
                      "error": r.get("error")}, indent=1))


if __name__ == "__main__":
    main()
