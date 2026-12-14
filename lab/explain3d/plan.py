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
ONLY_TOPICS = {"islamheritage": ("noria_", "asbad_", "qanat_")}
NEVER = re.compile(r"\b(prophets?|companions?|qur'?an|allah|muhammad|hadith)\b", re.I)


class NotFor3D(RuntimeError):
    """The topic cannot be told with the 3D library; the caller should use another style."""


def _r(x: str) -> re.Pattern:
    return re.compile(x, re.I)


APOLLO = r"\b(apollo (?:8|10|11|12|14|15|16|17|eight|ten|eleven|twelve)|saturn v)\b"
BEE = r"\b(honey ?bees?|bees?)\b"
TRAP = r"\b(toilet|s-bend|s-trap|s-shaped trap|drain trap|sewer gas)\b"
NORIA = r"\b(norias?)\b"
ASBAD = r"\b(persian windmills?|asbads?|nashtifan|nehbandan)\b"
PEN = r"\b(ball ?points?|ball ?pens?|b[ií]ros?)\b"
CLOCK = r"\bpendulum\w*\b"
SATURN = r"\bsaturn(?:'s)?\b(?! v\b)"
GIANT = r"\bjupiter(?:'s)?\b"
DEPTH = r"\b(mariana trench|challenger deep)\b"
GOLD = r"\bgold\b"
FIREFLY = r"\b(firefl(?:y|ies)|lightning bugs?)\b"
WEB = r"\bspiders?(?:'s)?\b"
QANAT = r"\bqanats?\b"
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
    "asbad_gap": {"set": "asbadHill", "thing": ["asbad", "gap"], "topic": ASBAD, "covers": r"\b(opening|gap|squeez\w*|funnel\w*|rush\w*)\b", "shows": "the wind rushes through the opening in the tall wall and turns the rotor behind it", "rank": 6},
    "asbad_blades": {"set": "asbadHill", "thing": ["asbad", "blades"], "topic": ASBAD, "covers": r"\b(blades?|sails?|push\w*)\b", "shows": "gusts of wind push the tall wooden blades round an upright pole", "rank": 5},
    "asbad_shaft": {"set": "asbadHill", "thing": ["asbad", "shaft"], "topic": ASBAD, "covers": r"\b((?:pole|axle|shaft) (?:also|runs|goes|reaches|passes)|through the roof|room below|downstairs)\b", "shows": "the camera follows the turning pole down through the roof to the millstone in the room below", "rank": 5},
    "asbad_stone": {"set": "asbadHill", "thing": ["asbad", "stone"], "topic": ASBAD, "covers": r"\b(millstones?|stones?|grind\w*)\b", "shows": "close on the heavy round millstone turning", "rank": 2},
    "asbad_shake": {"set": "asbadHill", "thing": ["asbad", "shake"], "topic": ASBAD, "covers": r"\b(stick|shak\w*|trembl\w*|rattl\w*|trickl\w*)\b", "shows": "a small stick trembles on the turning stone and shakes grain down a gutter into the stone", "rank": 6},
    "asbad_flour": {"set": "asbadHill", "thing": ["asbad", "flour"], "topic": ASBAD, "covers": r"\b(flour|more grain|faster|stronger wind)\b", "shows": "the mill speeds up, more grain pours in and flour heaps up around the stone", "rank": 5},
    "asbad_wide": {"set": "asbadHill", "thing": ["asbad", "wide"], "topic": ASBAD, "covers": r"\b(windmills?|asbads?)\b", "shows": "the whole row of windmills turning in the wind, calm closing view", "rank": 0, "close": 1},
    # ---- a ballpoint pen, cut open (2026-12-14)
    "pen_write": {"set": "penDesk", "thing": ["pen", "write"], "topic": PEN, "covers": r"\b(pens?|writ\w*|ball ?points?|paper|smooth\w*)\b", "shows": "a giant ballpoint pen writes blue loops on paper by itself", "rank": 1, "open": 1},
    "pen_ball": {"set": "penDesk", "thing": ["pen", "ball"], "topic": PEN, "covers": r"\b(tiny ball|metal ball|steel ball|small ball|ball|socket|tip)\b", "shows": "close on the cut-open tip: a steel ball in its socket with thick blue ink above it", "rank": 4},
    "pen_roll": {"set": "penDesk", "thing": ["pen", "roll"], "topic": PEN, "covers": r"\b(rolls?|rolling|turns?|spins?|carr\w+|picks? up|line)\b", "shows": "the ball rolls over the paper, picks up ink and lays a blue line", "rank": 5},
    "pen_ink": {"set": "penDesk", "thing": ["pen", "ink"], "topic": PEN, "covers": r"\b(ink|thick\w*|reservoir|refill|gravity|flows?)\b", "shows": "the pen moves along and the column of ink in its clear barrel sinks", "rank": 3},
    "pen_marble": {"set": "penDesk", "thing": ["pen", "marble"], "topic": PEN, "covers": r"\b(marbles?|puddles?|trail)\b", "shows": "a marble rolls through a puddle and leaves a wet trail", "rank": 6},
    "pen_blot": {"set": "penDesk", "thing": ["pen", "blot"], "topic": PEN, "covers": r"\b(fountain pens?|blots?|blott\w*|smudg\w*|smear\w*|nib)\b", "shows": "a fountain pen nib drips and ink blots spread on the paper", "rank": 6},
    "pen_wide": {"set": "penDesk", "thing": ["pen", "wide"], "topic": PEN, "covers": r"\b(pens?|ball ?points?)\b", "shows": "the pen stands beside its finished line, calm closing view", "rank": 0, "close": 1},
    # ---- a pendulum clock with its works open
    "clock_swing": {"set": "clockWall", "thing": ["clock", "swing"], "topic": CLOCK, "covers": r"\b(pendulum|swing\w*|clocks?|tick\w*)\b", "shows": "a tall clock, its long pendulum swings from side to side", "rank": 2, "open": 1},
    "clock_tick": {"set": "clockWall", "thing": ["clock", "tick"], "topic": CLOCK, "covers": r"\b(escapement|anchor|lever|tooth|teeth|lock\w*|unlock\w*|releas\w*|lets go|catch\w*|tick\w*)\b", "shows": "close on the works: a rocking lever lets one tooth of the wheel pass at every swing", "rank": 6},
    "clock_weight": {"set": "clockWall", "thing": ["clock", "weight"], "topic": CLOCK, "covers": r"\b(weights?|falling|pulls?|gravity|energy|power\w*)\b", "shows": "the heavy weight sinks and its cord turns the drum and the big wheel", "rank": 5},
    "clock_hands": {"set": "clockWall", "thing": ["clock", "hands"], "topic": CLOCK, "covers": r"\b(second hand|hands?|seconds?|dial|clock face|minutes?|accura\w*)\b", "shows": "the clock face: the second hand steps once for every swing", "rank": 4},
    "clock_free": {"set": "clockWall", "thing": ["clock", "free"], "topic": CLOCK, "covers": r"\b(same time|equal|big swings?|small swings?|wide swings?)\b", "shows": "two pendulums, one swings wide and one swings small, and they keep the same beat", "rank": 5},
    "clock_wide": {"set": "clockWall", "thing": ["clock", "wide"], "topic": CLOCK, "covers": r"\b(clocks?)\b", "shows": "the whole clock ticking on, calm closing view", "rank": 0, "close": 1},
    # ---- Saturn and its rings
    "saturn_whole": {"set": "deepSpace", "thing": ["saturn", "whole"], "topic": SATURN, "covers": r"\b(saturn|rings?|planet)\b", "shows": "Saturn turns in space, its wide rings around it", "rank": 1, "open": 1, "close": 1},
    "saturn_chunks": {"set": "deepSpace", "thing": ["saturn", "chunks"], "topic": SATURN, "covers": r"\b(ice|icy|rock\w*|chunks?|pieces|lumps?|dust|billions)\b", "shows": "the camera flies down into the rings: billions of lumps of ice and rock", "rank": 5},
    "saturn_thin": {"set": "deepSpace", "thing": ["saturn", "thin"], "topic": SATURN, "covers": r"\b(thin\w*|edge|metres|meters|feet|flat|paper|disappear\w*|vanish\w*|tall|thick)\b", "shows": "the rings turn edge-on and shrink to a thin line", "rank": 6},
    "saturn_lanes": {"set": "deepSpace", "thing": ["saturn", "lanes"], "topic": SATURN, "covers": r"\b(speeds?|faster|slower|orbits?|overtak\w*|race\w*)\b", "shows": "seen from above the rings, inner lumps overtake outer lumps", "rank": 5},
    "saturn_torn": {"set": "deepSpace", "thing": ["saturn", "torn"], "topic": SATURN, "covers": r"\b(torn|tore|broke\w*|break\w*|shatter\w*|moons?|comets?|asteroids?|gravity)\b", "shows": "an icy moon comes too close, breaks apart and spreads into a ring", "rank": 6},
    # ---- Jupiter beside the Earth
    "giants_whole": {"set": "deepSpace", "thing": ["giants", "whole"], "topic": GIANT, "covers": r"\b(jupiter|planet|giant)\b", "shows": "striped Jupiter turns, the small Earth beside it", "rank": 1, "open": 1, "close": 1},
    "giants_grape": {"set": "deepSpace", "thing": ["giants", "grape"], "topic": GIANT, "covers": r"\b(grape|basketball)\b", "shows": "a grape rolls across a table and a basketball lands beside it", "rank": 6},
    "giants_across": {"set": "deepSpace", "thing": ["giants", "across"], "topic": GIANT, "covers": r"\b(across|wider|eleven|11|side by side|line up)\b", "shows": "eleven Earths line up across the face of Jupiter", "rank": 5},
    "giants_fill": {"set": "deepSpace", "thing": ["giants", "fill"], "topic": GIANT, "covers": r"\b(fit inside|fill\w*|inside|hollow|thousand|1,000|1000|shell)\b", "shows": "Earths pour into a hollow glass Jupiter until it is full", "rank": 6},
    "giants_spin": {"set": "deepSpace", "thing": ["giants", "spin"], "topic": GIANT, "covers": r"\b(spin\w*|rotat\w*|days?|hours?|turns?)\b", "shows": "Jupiter spins much faster than the Earth beside it", "rank": 5},
    # ---- the deepest place in the sea, cut open (heights to scale)
    "depth_surface": {"set": "oceanCut", "thing": ["depth", "surface"], "topic": DEPTH, "covers": r"\b(ocean|sea|pacific|deep\w*|trench)\b", "shows": "a ship on the waves, then the view drops into the dark trench below it", "rank": 1, "open": 1},
    "depth_dive": {"set": "oceanCut", "thing": ["depth", "dive"], "topic": DEPTH, "covers": r"\b(dive\w*|sink\w*|down|deepest|challenger deep|bottom)\b", "shows": "a small yellow submersible sinks to the bottom of the trench", "rank": 4},
    "depth_everest": {"set": "oceanCut", "thing": ["depth", "everest"], "topic": DEPTH, "covers": r"\b(everest|mountain)\b", "shows": "Mount Everest slides into the trench and its top stays under water", "rank": 6},
    "depth_gap": {"set": "oceanCut", "thing": ["depth", "gap"], "topic": DEPTH, "covers": r"\b(above (?:the|its) (?:summit|top|peak)|still under ?water|under ?water|to spare|left over|summit|peak)\b", "shows": "close on the mountain top under the waves, an arrow measures the water above it", "rank": 6},
    "depth_average": {"set": "oceanCut", "thing": ["depth", "average"], "topic": DEPTH, "covers": r"\b(average|most of the ocean|usual\w*|typical)\b", "shows": "a line shows the average depth of the ocean, far above the trench floor", "rank": 5},
    "depth_wide": {"set": "oceanCut", "thing": ["depth", "wide"], "topic": DEPTH, "covers": r"\b(trench|ocean)\b", "shows": "the whole cut-open trench with the mountain inside, calm closing view", "rank": 0, "close": 1},
    # ---- all the gold ever mined
    "gold_scatter": {"set": "vault", "thing": ["gold", "scatter"], "topic": GOLD, "covers": r"\b(gold|rings?|jewell?ery|coins?|bars?|mined)\b", "shows": "gold rings, coins and bars float and turn in a bright hall", "rank": 1, "open": 1},
    "gold_cube": {"set": "vault", "thing": ["gold", "cube"], "topic": GOLD, "covers": r"\b(cube|melt\w*|block|one piece|stack\w*|together)\b", "shows": "the rings, coins and bars rush together into one golden cube that lands", "rank": 6},
    "gold_size": {"set": "vault", "thing": ["gold", "size"], "topic": GOLD, "covers": r"\b(metres|meters|side|sides|wide|tall|house|building|feet)\b", "shows": "a small house slides in beside the gold cube, which towers over it, and a line measures the cube's side", "rank": 5},
    "gold_recent": {"set": "vault", "thing": ["gold", "recent"], "topic": GOLD, "covers": r"\b(since 1950|two[- ]thirds|1950|recent\w*|most of it)\b", "shows": "the cube splits into small blocks and two thirds of them light up", "rank": 6},
    "gold_wide": {"set": "vault", "thing": ["gold", "wide"], "topic": GOLD, "covers": r"\b(gold|cube)\b", "shows": "the gold cube towering over a small house, calm closing view", "rank": 0, "close": 1},
    # ---- fireflies at night
    "firefly_random": {"set": "nightWood", "thing": ["firefly", "random"], "topic": FIREFLY, "covers": r"\b(firefl\w+|flash\w*|glow\w*|light\w*|random\w*|alone|own)\b", "shows": "fireflies flash here and there in a dark wood", "rank": 1, "open": 2},
    "firefly_sync": {"set": "nightWood", "thing": ["firefly", "sync"], "topic": FIREFLY, "covers": r"\b(together|in sync|synchron\w*|same time|at once|unison|as one|rhythm\w*)\b", "shows": "the scattered flashes fall into step until the whole wood flashes as one", "rank": 6, "open": 1},
    "firefly_body": {"set": "nightWood", "thing": ["firefly", "body"], "topic": FIREFLY, "covers": r"\b(chemicals?|luciferin|oxygen|belly|bod(?:y|ies)|abdomen|lantern|heat|cool|cold light|beetles?)\b", "shows": "close on one flying beetle, the lantern in its tail glows on and off", "rank": 5},
    "firefly_burst": {"set": "nightWood", "thing": ["firefly", "burst"], "topic": FIREFLY, "covers": r"\b(five to eight|5 to 8|bursts?|times in a row|quick flashes|flashes in a row)\b", "shows": "quick flashes in a row, all together", "rank": 6},
    "firefly_dark": {"set": "nightWood", "thing": ["firefly", "dark"], "topic": FIREFLY, "covers": r"\b(dark\w*|pauses?|stops?|silen\w*|wait\w*|females?|answers?|respon\w*|ground|seconds)\b", "shows": "everything goes dark, then dim lights answer from the ground", "rank": 6},
    "firefly_wide": {"set": "nightWood", "thing": ["firefly", "wide"], "topic": FIREFLY, "covers": r"\b(firefl\w+|forest|wood)\b", "shows": "the whole wood flashing together, calm closing view", "rank": 0, "close": 1},
    # ---- a garden spider and its web
    "web_wide": {"set": "gardenGap", "thing": ["web", "wide"], "topic": WEB, "covers": r"\b(spiders?|webs?)\b", "shows": "a finished web between two branches, the spider in its middle", "rank": 1, "open": 1, "close": 1},
    "web_drift": {"set": "gardenGap", "thing": ["web", "drift"], "topic": WEB, "covers": r"\b(gap|breeze|wind|drift\w*|float\w*|first (?:thread|line)|bridge)\b", "shows": "a silk line floats across the gap on the breeze and sticks to the far branch", "rank": 6},
    "web_spokes": {"set": "gardenGap", "thing": ["web", "spokes"], "topic": WEB, "covers": r"\b(spokes?|straight|radial|wheel|frame|scaffold\w*)\b", "shows": "straight threads go out from the middle like the spokes of a wheel", "rank": 5},
    "web_spiral": {"set": "gardenGap", "thing": ["web", "spiral"], "topic": WEB, "covers": r"\b(spirals?|sticky|glue|round and round|circles?)\b", "shows": "the spider walks round and lays the sticky spiral", "rank": 6},
    "web_wait": {"set": "gardenGap", "thing": ["web", "wait"], "topic": WEB, "covers": r"\b(waits?|waiting|middle|centre|center|head[- ]down|sits?|legs?)\b", "shows": "close on the spider waiting head-down in the middle of its web", "rank": 4},
    "web_catch": {"set": "gardenGap", "thing": ["web", "catch"], "topic": WEB, "covers": r"\b(fly|flies|insects?|vibrat\w*|shak\w*|trembl\w*|trap\w*|caught|catch\w*|lands?|prey|dinner)\b", "shows": "a fly hits the web, the web shakes and the spider runs to it", "rank": 6},
    "web_ball": {"set": "gardenGap", "thing": ["web", "ball"], "topic": WEB, "covers": r"\b(eats? (?:it|the|its)|recycl\w*|rolls? (?:it|the|up)|old web|rebuil\w*|new web|worn)\b", "shows": "the old web is rolled up into a small ball of silk", "rank": 6},
    # ---- a Persian qanat, the hillside cut open (no people)
    "qanat_craters": {"set": "qanatHill", "thing": ["qanat", "craters"], "topic": QANAT, "covers": r"\b(desert|craters?|holes?|dry|line of|field|farm\w*|village|town)\b", "shows": "a line of craters crosses a dry hillside towards a green field", "rank": 2, "open": 1},
    "qanat_aquifer": {"set": "qanatHill", "thing": ["qanat", "aquifer"], "topic": QANAT, "covers": r"\b(aquifers?|underground water|water under\w*|mountains?|hills?|gravel|source|rain)\b", "shows": "water seeps into the gravel under the mountain and fills it", "rank": 5},
    "qanat_well": {"set": "qanatHill", "thing": ["qanat", "well"], "topic": QANAT, "covers": r"\b(mother well|well|dug down|digs? down|sunk)\b", "shows": "the mother well goes down from the hill to the water", "rank": 6},
    "qanat_tunnel": {"set": "qanatHill", "thing": ["qanat", "tunnel"], "topic": QANAT, "covers": r"\b(tunnels?|slopes?|sloping|gravity|downhill|flows?|no pumps?)\b", "shows": "a gently sloping tunnel opens and the water runs down it", "rank": 6},
    "qanat_shafts": {"set": "qanatHill", "thing": ["qanat", "shafts"], "topic": QANAT, "covers": r"\b(shafts?|air|soil|earth out|ventilat\w*|breathe)\b", "shows": "soil goes up the shafts and air comes down them", "rank": 6},
    "qanat_exit": {"set": "qanatHill", "thing": ["qanat", "exit"], "topic": QANAT, "covers": r"\b(fields?|crops?|farms?|comes? out|exit|channels?|green|garden\w*|daylight|surface)\b", "shows": "the water runs out into channels and the field turns green", "rank": 5},
    "qanat_wide": {"set": "qanatHill", "thing": ["qanat", "wide"], "topic": QANAT, "covers": r"\b(qanats?)\b", "shows": "the whole cut-open hillside from mountain to field, calm closing view", "rank": 0, "close": 1},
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
