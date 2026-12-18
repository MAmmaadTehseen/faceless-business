"""lab/toon/writer.py: the writers' room of the directed, talking cartoons (Leo & Mia, Biscuit & Pepper).

The owner approved three hand-directed episodes on 2026-12-14 ("pace is good, teach the automatic writer this style").
This file is that style, as work steps and as checks:
  premise  when the list of ideas is used up (or --episode auto): new premises, the best one
  script   several short comedy scripts on different comic angles (free model, so many tries cost nothing)
  pick     a comedy editor picks the funniest and punches up its lines
  stage    the script becomes a beat sheet with directions (director.py), looped against `check` until it passes
`check` = physics (engine), style (what every approved episode has) and pace, measured on the compiled episode with the
real voice recordings. The approved fixtures must always pass it (test_offline.py).
"""
from __future__ import annotations

import json
import re
import zlib
from pathlib import Path

import clarity
import director
import engine

HERE = Path(__file__).resolve().parent
# hand-made 2026-12-17 to the clarity rules (clarity.py): one object, every take and hit in one frame, the ending acted
APPROVED = {"leomia": ["leomia_birthdaytax", "leomia_prohands", "leomia_ballhog"], "pets": ["pets_fetchtrick", "pets_splashback", "pets_hideseek"]}
EXAMPLE = {"leomia": "pets_fetchtrick", "pets": "leomia_birthdaytax"}   # always from the other series: format and craft, not jokes
GAG_VERBS = {"jump", "slip", "grab", "throw", "place", "eat", "wear", "chase", "hide", "prop_break", "toggle"}   # what a viewer can SEE happen
MIN_GAGS = 4             # approved episodes: 4-8
MAX_GAP = 3.4            # longest stretch (s) in which nothing new happens; approved episodes: 2.9 at most
SLACK = 0.4              # quicken() works from MAX_GAP on; only a gap beyond this too sends the sheet back to the writer
MIN_RATE = 8.0           # new things (cut, line, card, effect) per 10 s; approved: 10-12
LENGTH = (18.0, 32.0)    # s of the finished Short. Sprint 12-17: the hand-made episodes that read cleanly run 25-28 s; written ones of
                         # 36-48 s scored 65-76 with three or four "X not shown" blockers each (more events than the eye can follow)
LINES = (4, 11)         # Claude 2026-12-14..17: talky episodes scored 40-60; fewer lines, more acted (the 25-28 s hand-made episodes carry 9-11)
BANNED = re.compile(r"\b(yellow person|yellow people|small brain|romance|romantic|cancer|chemo\w*|hospital|sick|illness|disease|medicine|doctor|treatment|die|dead|death|kill\w*|stupid|idiot|"
                    r"shut up|hate|damn|hell|ugly|fat|bald(?!\s+is\s+cool)|"
                    r"balls|doggy style|sexy|naked)\b", re.I)   # second line: double meanings have no place in a family show
ANGLES = [
    "THE PLAN BACKFIRES: someone has a brilliant plan, says it out loud with total confidence, and it goes wrong in the one way they ruled out",
    "THE MISUNDERSTANDING: two characters are sure they are talking about the same thing, and the pictures show they are not",
    "THE ESCALATION: a tiny, petty problem is treated as a war; every step is more absurdly serious than the last",
    "THE UNLIKELY HERO: the least capable character is sent to fix it, and wins for completely the wrong reason",
]


def actions(ep: dict) -> list[dict]:
    return [a for b in ep.get("beats", []) if isinstance(b, dict) for a in b.get("actions", []) if isinstance(a, dict)]


def transcript(ep: dict) -> list[str]:
    """what the viewer hears and reads, in order"""
    out = []
    for a in actions(ep):
        if a.get("card"):
            out.append(f"[time card, read by the narrator] {a['card']}")
        if a.get("line"):
            out.append(f"{a.get('actor')} ({a.get('expr')}): {a['line']}")
        if a.get("word"):
            out.append(f"[comic word on screen: {a['word']}]")
        if a.get("freeze"):
            out.append(f"[freeze frame, narrator] {a['freeze'].replace('|', ': ')}")
        if a.get("cut"):
            out.append(f"[b-roll cutaway '{a['cut'].partition('|')[0]}', narrator] {a['cut'].partition('|')[2]}")
    return out


# ------------------------------------------------------------------------------------------------ checks
def made(S: dict) -> list[dict]:
    """every finished episode of this series (fixtures/<series>_<episode>.json)"""
    return [json.loads(p.read_text()) for p in sorted((HERE / "fixtures").glob(f"{S['key']}_*.json"))]


def seed_errors(ep: dict, seed: dict, S: dict | None = None) -> list[str]:
    """disguises only where the plot asks for them: a bald cap out of nowhere is nonsense on screen (run 49250983185)"""
    odd = [k for k in (ep.get("start") or {}) if k.startswith("bald_cap")] if "bald" not in seed["seed"].lower() else []
    e = [f"{', '.join(odd)}: there is no disguise in this plot, leave it out"] if odd else []
    if S:
        plain = lambda t: re.sub(r"[^a-z0-9 ]", "", str(t).partition("|")[2].lower() or str(t).lower()).strip()   # noqa: E731
        old = {plain(a[k]) for f in made(S) if f.get("title") != ep.get("title") for a in actions(f) for k in ("line", "freeze", "cut") if a.get(k)}
        # a repeated line that is only talk in the middle is cut in code (samples 12-17: 'I am okay!', 'Got you! Got you!' and
        # their like sank 3 of 12 staging runs); a repeat that carries a gag or the opening/ending still goes back to the model
        for bi, ai, a in reversed(talk_only(ep)):
            if len(plain(a["line"]).split()) > 2 and plain(a["line"]) in old:
                ep["beats"][bi]["actions"].pop(ai)
        e += [f"{a[k]!r} was already used in an earlier episode; write a new one" for a in actions(ep) for k in ("line", "freeze", "cut")
              if a.get(k) and len(plain(a[k]).split()) > 2 and plain(a[k]) in old]
    return e


# words that name a series prop; a line or caption that names one the episode never puts on screen confuses the viewer
# (final judge 2026-12-14: "the cape is a sausage" with no sausage, "every word of this poster" with no poster)
PROP_WORDS = clarity.PROP_WORDS
NEVER_DRAWN = ("cape", "crown", "poster", "phone", "texting", "camera", "medal", "trophy", "sword", "pizza", "cake",
               # changes the rigs cannot act out (judge 2026-12-14/15: "the head-shaving is never shown", "no knighting action")
               "shave", "shaved", "shaving", "knight", "knighted", "paint", "painted")


def story_errors(ep: dict, S: dict) -> list[str]:
    """what the viewer is told must be what the viewer is shown"""
    e, shown = [], set(ep.get("start") or {})
    heard = [(a, t) for a in actions(ep) for t in (a.get("line"), a.get("card"), (a.get("freeze") or "").replace("|", " "),
                                                  (a.get("cut") or "").partition("|")[2]) if t]
    for a, text in heard:
        low = f" {re.sub(r'[^a-z ]', ' ', text.lower())} "
        for k, words in PROP_WORDS.items():
            if k in S["props"] and k not in shown and not (k == "beanie" and "mia" in shown) and any(f" {w} " in low for w in words):
                e.append(f"{text!r} talks about a {words[0]}, but no {k} is in the episode: add it to start and show it, or change the line")
        for w in NEVER_DRAWN:
            if f" {w} " in low and w not in S["props"]:
                e.append(f"{text!r} talks about a {w}, which this cartoon cannot draw: change the line to something on screen")
    nappers = {k for k, c in S["cast"].items() if re.search(r"asleep|sleep|nap", c.get("personality", ""))}
    for a in actions(ep):   # judge 2026-12-15: "Zoe is asleep with a Zzz while she speaks"; Grandpa's sleep-talk is his gag
        if a.get("line") and a.get("expr") == "sleepy" and a.get("actor") not in nappers:
            e.append(f"{a.get('actor')} says {a['line']!r} while drawn asleep: give the line a waking expression or move it")
    return e[:4]


def cause_errors(ep: dict, S: dict | None = None) -> list[str]:
    """Claude final judge 2026-12-14..17, the commonest refusal: "SPLAT: the action cannot be read. Leo is suddenly flat on the
    ground ... nothing shows who hit whom" (blushing, hidingdad: Dad runs and falls on nothing). A slip needs a cause the viewer SEES
    in one of the two actions before it: something thrown at the one who falls, a prop put down, switched on or broken, or the
    faller running, chasing or being chased TO the mark where a prop lies on the ground (the ball, the soap). Running alone is not
    a cause."""
    acts, e = actions(ep), []
    floor = {k: v for k, v in (ep.get("start") or {}).items() if isinstance(v, str) and not v.startswith(("on:", "off_"))
             and (k in S["props"] if S else k not in ("leo", "mia", "rex", "dad", "mum", "waffles", "pepper", "biscuit", "sal", "zoe"))}
    for i, a in enumerate(acts):
        v, n = a.get("verb"), a.get("actor")
        if v == "slip":
            prev = [x for x in acts[max(0, i - 3):i] if x.get("verb") not in ("pause", "sfx")][-2:]
            ok = any((x.get("verb") == "throw" and x.get("at") == n) or x.get("verb") in ("place", "toggle", "prop_break")
                     or (n in (x.get("actor"), x.get("target")) and x.get("verb") in ("walk_to", "chase", "jump") and x.get("to") in floor.values())
                     for x in prev)
            if not ok:
                e.append(f"{n} slips with no visible cause (judge: 'the action cannot be read, nothing shows who hit whom'): right before the slip "
                         f"show what makes {n} fall: someone throws a prop at {n}, puts down or switches on the prop {n} slips on, or {n} runs "
                         f"to the mark where a prop lies on the ground ({', '.join(f'{k} at {m}' for k, m in floor.items()) or 'put one there first'})")
        elif v in ("grab", "eat", "wear"):
            floor.pop(a.get("prop"), None)
        elif v == "place" and a.get("prop"):
            floor[a["prop"]] = a.get("to")
        elif v == "throw" and a.get("prop"):
            floor[a["prop"]] = a.get("at")
    return e


def style_errors(ep: dict, S: dict) -> list[str]:
    acts, e = actions(ep), []
    lines = [a for a in acts if a.get("line")]
    n = lambda k: [a for a in acts if a.get(k)]   # noqa: E731
    if not LINES[0] <= len(lines) <= LINES[1]:
        e.append(f"{len(lines)} spoken lines; the style needs {LINES[0]}-{LINES[1]} (react actions with \"line\")")
    if len({a.get("actor") for a in lines}) < 2:
        e.append("at least two characters must speak")
    texts = [a["line"].strip().lower() for a in lines if isinstance(a["line"], str)]
    if len(set(texts)) < len(texts):
        e.append("the same line is spoken twice")
    beats = [b for b in ep.get("beats", []) if isinstance(b, dict)]
    if beats and not any(a.get("line") for a in beats[0].get("actions", [])[:3] if isinstance(a, dict)):
        e.append("one of the first three actions must be a react with a spoken line: the attitude or the conflict in second one")
    if beats and not any(a.get("line") for a in beats[-1].get("actions", []) if isinstance(a, dict)):
        e.append("the last beat needs a spoken punchline (a react with \"line\")")
    # cards and cutaways hid the key action in 24 of 46 Claude rejections (2026-12-14..17): at most one of each
    for k, lo, hi, what in (("freeze", 0, 1, "freeze-frame name cards"), ("cut", 0, 1, "b-roll cutaways"), ("word", 1, 4, "comic words"),
                            ("card", 0, 1, "time cards")):
        if not lo <= len(n(k)) <= hi:
            e.append(f"{len(n(k))} {what} (\"{k}\"); use {lo}-{hi}")
    cuts = [str(a["cut"]).partition("|")[0].split(":")[0] for a in n("cut")]
    if len(set(cuts)) < len(cuts):
        e.append("every cutaway must use a different scene")
    e += cause_errors(ep, S)
    phys = [a for a in acts if a.get("verb") in GAG_VERBS]
    if len(phys) < MIN_GAGS:
        e.append(f"only {len(phys)} things physically happen; the comedy needs at least {MIN_GAGS} of {sorted(GAG_VERBS)}: people talking is not a cartoon")
    if beats[2:] and not any(a.get("verb") in GAG_VERBS for b in beats[:2] for a in b.get("actions", []) if isinstance(a, dict)):
        e.append("nothing physically happens in the first two beats; show the trouble (a grab, a toggle, a slip...) there")
    for a in n("freeze"):
        who, name = str(a.get("actor", "")), str(a["freeze"]).partition("|")[0]
        if who and who.lower() not in name.lower():
            e.append(f"the name card {a['freeze']!r} is shown over {who}; write \"{who.upper()}|...\"")
        if len(str(a["freeze"]).partition("|")[2].split()) > 7:
            e.append(f"name card text too long to read: {a['freeze']!r}; at most 7 words after the |")
        if not a.get("actor"):
            e.append("freeze belongs on an action with an actor")
    for a in n("cut"):
        if len(str(a["cut"]).partition("|")[2].split()) > 7:
            e.append(f"cutaway caption too long: {a['cut']!r}; at most 7 words after the |")
    dirs = [str(a.get("dir", "")) for a in lines]
    for d in set(dirs):
        if d and dirs.count(d) > 3:
            e.append(f"direction {d!r} is used {dirs.count(d)} times; vary the shots")
    words = " ".join(texts + [str(a.get(k, "")) for a in acts for k in ("card", "freeze", "cut", "word")] + [str(ep.get("title", ""))])
    bad = BANNED.search(words)
    if bad:
        e.append(f"never use the word {bad.group(0)!r}")
    return e


def novelty(res: dict) -> list[int]:
    """frames where the viewer gets something new: a cut, a line, a card, an effect"""
    p = res["props"]
    N, f = p["frames"], set()
    for s in res["shots"]:
        f |= {s["f0"], s["f1"]}
    f |= {o["f0"] for o in p["ov"]} | {x["f0"] for x in p["fx"] if x["k"] == "say"}
    return sorted({min(N - 1, max(0, x)) for x in f} | {0, N - 1})


def pace(res: dict) -> dict:
    ix, N = novelty(res), res["props"]["frames"]
    gaps = sorted(((b - a) / 30, a / 30) for a, b in zip(ix, ix[1:]))
    return {"seconds": round(N / 30, 1), "per_10s": round(len(ix) / (N / 300), 1), "longest": round(gaps[-1][0], 1), "at": round(gaps[-1][1], 1),
            "slow": [(round(g, 1), round(t, 1)) for g, t in gaps if g > MAX_GAP]}


def pace_errors(res: dict) -> list[str]:
    q, e = pace(res), []
    if not LENGTH[0] <= q["seconds"] <= LENGTH[1]:
        e.append(f"the finished film runs {q['seconds']} s; it must be {LENGTH[0]:.0f}-{LENGTH[1]:.0f} s ({'cut actions' if q['seconds'] > LENGTH[1] else 'add a joke'})")
    if q["per_10s"] < MIN_RATE:
        e.append(f"too slow: {q['per_10s']} new things per 10 s, needs {MIN_RATE:.0f} (more lines and directed shots, fewer walks)")
    for g, t in [x for x in q["slow"] if x[0] > MAX_GAP + SLACK]:
        i = next((i for i, b in enumerate(res["beats"]) if b["t0"] <= t + 0.05 <= b["t1"] + 0.05), len(res["beats"]) - 1)
        e.append(f"slow stretch: nothing new for {g} s in beat {i + 1} ({res['beats'][i]['what']!r}); cut a walk there, or put a line, "
                 "a \"dir\" or a \"word\" on one of its actions")
    return e


CANT_GET = re.compile(r"^beat (\d+) action (\d+): (\w+) cannot get to (\w+) \(it is out of reach.*nearest mark to \w+: (\w+)\)")
HOLDS = re.compile(r"^beat (\d+) action (\d+): (\w+) already holds (\w+)$")


def autofix(ep: dict, S: dict, used: list[dict] | None = None, rounds: int = 6) -> bool:
    """staging slips the engine can name exactly are put right in code (report 2026-12-17 #6: 21 tries lost to 'no valid
    beat sheet' over them): an actor out of reach runs to the nearest mark first; a second grab of a held prop goes.
    A fix stays only if the engine then finds fewer problems. Changes ep in place; True if anything changed."""
    import copy
    errs, changed = engine.validate(ep, S, used), False
    for _ in range(rounds):
        trial = None
        for e in errs:
            m, h = CANT_GET.match(e), HOLDS.match(e)
            if not (m or h):
                continue
            bi, ai = int((m or h).group(1)) - 1, int((m or h).group(2)) - 1
            if bi >= len(ep["beats"]) or ai >= len(ep["beats"][bi].get("actions") or []):
                continue
            if m:   # the named mark, else the nearest floor marks beside it, else a hop onto it
                n, mk = m.group(3), m.group(5)
                marks = S["sets"].get(ep.get("set"), {}).get("marks", {})
                near = sorted((k for k, v in marks.items() if k != mk and not k.startswith("off_") and v[2] != "air"),
                              key=lambda k: abs(marks[k][0] - marks[mk][0]))[:2] if mk in marks else []
                fixes = [("insert", {"verb": "walk_to", "actor": n, "to": k, "gait": "run"}) for k in [mk] + near] + [("insert", {"verb": "jump", "actor": n, "to": mk})]
            elif not ep["beats"][bi]["actions"][ai].get("line"):
                fixes = [("drop", None)]
            else:
                continue
            for how, new_a in fixes:
                t = copy.deepcopy(ep)
                acts = t["beats"][bi]["actions"]
                if how == "insert":
                    acts.insert(ai, new_a)
                else:
                    w = acts.pop(ai).get("word")
                    if w and ai < len(acts) and not acts[ai].get("word") and acts[ai].get("verb") in GAG_VERBS:
                        acts[ai]["word"] = w
                e2 = engine.validate(t, S, used)
                if len(e2) < len(errs):
                    trial = (t, e2)
                    break
            if trial:
                break
        if not trial:
            break
        ep.clear()
        ep.update(trial[0])
        errs, changed = trial[1], True
    return changed


def talk_only(ep: dict) -> list[tuple[int, int, dict]]:
    """(beat, action, action) of the middle takes that are only talk: not among the first two or last two lines, no comic
    word, card, cut, freeze or pose, and never the only action of its beat"""
    acts = [(bi, ai, a) for bi, b in enumerate(ep.get("beats") or []) for ai, a in enumerate(b.get("actions") or [])
            if isinstance(a, dict)]
    said = [x for x in acts if x[2].get("line")]
    return [x for x in said[2:-2] if x[2].get("verb") == "react" and len(ep["beats"][x[0]]["actions"]) > 1
            and not any(x[2].get(k) for k in ("word", "freeze", "card", "cut", "pose"))]


def trim_lines(ep: dict, S: dict, used: list[dict] | None = None) -> bool:
    """too many spoken lines (samples 2026-12-17: 9 of 16 staging rounds of 'rocket' failed on 13-14 lines, one or two over
    the cap) are cut in code: the longest talk-only takes in the middle go first (they explain; the first two lines set
    the conflict and the last two carry the punchline). A cut stays only if the engine finds no new problem."""
    import copy
    changed = False
    while True:
        acts = [(bi, ai, a) for bi, b in enumerate(ep.get("beats", [])) for ai, a in enumerate(b.get("actions") or [])]
        said = [x for x in acts if x[2].get("line")]
        if len(said) <= min(LINES[1], clarity.MAX_LINES):
            return changed
        middle = [x for x in said[2:-2] if x[2].get("verb") == "react"
                  and not any(x[2].get(k) for k in ("word", "freeze", "card", "cut", "pose"))]
        before = len(engine.validate(ep, S, used))
        for bi, ai, a in sorted(middle, key=lambda x: -len(str(x[2]["line"]).split())):
            t = copy.deepcopy(ep)
            t["beats"][bi]["actions"].pop(ai)
            if t["beats"][bi]["actions"] and len(engine.validate(t, S, used)) <= before:
                ep.clear()
                ep.update(t)
                changed = True
                break
        else:
            return changed


def check(ep: dict, S: dict, used: list[dict] | None = None, out: Path | None = None) -> list[str]:
    """every problem of a directed episode; with `out` the lines are recorded first, so timing is real"""
    autofix(ep, S, used)
    trim_lines(ep, S, used)
    errs = engine.validate(ep, S, used) + style_errors(ep, S) + story_errors(ep, S) + clarity.script_errors(ep, S)
    if errs:
        return errs
    if out:
        try:
            import voices
            voices.voice_lines(ep, S, out)
        except ImportError:
            pass
        errs = engine.validate(ep, S, used)
        if errs:
            return errs
    res = engine.compile_episode(ep, S)
    if pace(res)["slow"] and quicken(ep, res) and not engine.validate(ep, S, used):   # changes ep in place
        res = engine.compile_episode(ep, S)
    res = trim(ep, S, used, res)
    return pace_errors(res) + hidden_speakers(res) + unclear(res, ep)


def unclear(res: dict, ep: dict) -> list[str]:
    """clarity.py on the directed Short: the first 1.5 s, every key event whole in one frame, props named in lines in the
    picture. Before any render, so the model rewrites what the viewer could not follow (2026-12-17: 46 Claude rejections)"""
    return [b + ": restage it so doer, prop and target are together on screen" if "not in the picture" in b else b
            for b in clarity.frame_errors(res, ep, PROP_WORDS)][:4]


def hidden_speakers(res: dict) -> list[str]:
    """a line whose speaker the vertical Short does not show (visible.py) goes back to the writer, before any render"""
    import visible
    pr = res["props"]
    cam, VW, VH = (pr["cam_v"], 1080, 1920) if pr.get("cam_v") else (pr["cam"], pr["width"], pr["height"])
    return [b + ": keep the speaker on screen (move them next to the listener, or give the line to someone in the shot)"
            for b in visible.failures(visible.report(pr, cam, VW, VH))][:3]


def tidy(ep: dict, S: dict) -> dict:
    """slips of the pen that code can put right, so that a good episode is not lost over them"""
    ep = json.loads(json.dumps(ep))
    if isinstance(ep, dict) and ep.get("title"):   # packaging the model forgot is not a story problem
        ep.setdefault("hashtags", ["#shorts", "#cartoon", "#funny"])
        ep.setdefault("description", str(ep["title"]))
    if not isinstance(ep.get("beats"), list) or not isinstance(ep.get("start"), dict):
        return ep
    props, cast = S["props"], S["cast"]
    held: dict[str, str] = {}
    for b in ep["beats"]:
        if not isinstance(b, dict) or not isinstance(b.get("actions"), list):
            continue
        new = []
        for a in b["actions"]:
            v = a.get("verb") if isinstance(a, dict) else None
            if v not in engine.VERBS:
                new.append(a)
                continue
            ok = set(engine.VERBS[v][0]) | set(engine.VERBS[v][1]) | set(engine.COMMON)
            a = {k: x for k, x in a.items() if k in ok and x not in (None, "")}
            n, p = a.get("actor"), a.get("prop")
            if a.get("together") and a.get("line"):   # one voice and one camera at a time
                a.pop("together")
            if v == "wear" and (props.get(p) or {}).get("dive"):   # the head goes straight in: no jar carried in the mouth first
                if new and new[-1].get("verb") == "grab" and new[-1].get("actor") == n and new[-1].get("prop") == p:
                    new.pop()
                held = {k: x for k, x in held.items() if x != p}
            elif v in ("throw", "place", "wear") and n in cast and p in props and held.get(n) != p:
                new.append({"verb": "grab", "actor": n, "prop": p, **({"expr": a["expr"]} if a.get("expr") else {})})   # hands first
            if v == "grab" and n in cast:
                held = {k: x for k, x in held.items() if x != p}
                held[n] = p
            elif v in ("throw", "place", "wear", "eat", "slip"):
                held.pop(n, None)
            new.append(a)
        b["actions"] = new
    last: dict[str, str] = {}
    for a in actions(ep):          # whoever speaks is awake (a "sleepy" line drew Zoe asleep with Zzz while she talked)
        n = a.get("actor")
        if a.get("line") and (a.get("expr") or last.get(n)) == "sleepy":
            a["expr"] = "neutral"
        if n and a.get("expr"):
            last[n] = a["expr"]
    if "mia" in ep["start"] and not any(k == "beanie" or k.startswith("bald_cap") for k in ep["start"]):
        ep["start"]["beanie"] = "on:mia"   # she always wears it, unless the plot is about bald heads
    acts = actions(ep)
    for a in acts:   # judge 2026-12-16/17: "After '4 seconds later' we only see a slip and a SPLAT", "4 SECONDS OF SILENCE": a
        if re.search(r"SECOND|SILENCE|MINUTE|MOMENT", str(a.get("card", "")), re.I):   # short skip hides the key action; long jumps are jokes
            a.pop("card")
    for i, a in enumerate(acts):   # a comic word belongs to what physically happens: on a react it moves to the action just before
        if a.get("word") and a.get("verb") not in GAG_VERBS:   # (the hit), else it goes ("NOPE." over "My sofa. My rules.")
            w = a.pop("word")
            prev = acts[i - 1] if i else None
            if prev and prev.get("verb") in GAG_VERBS and not prev.get("word"):
                prev["word"] = w
        if a.get("verb") in GAG_VERBS:   # nothing covers a key action: cards and cutaways go to the next talking react
            for k in ("cut", "card", "freeze"):
                if a.get(k):
                    x = a.pop(k)
                    nxt = next((b for b in acts[i + 1:] if b.get("verb") == "react" and b.get("line")), None)
                    if nxt is not None and k != "card" and not nxt.get(k) and (k != "freeze" or nxt.get("actor") == a.get("actor")):
                        nxt[k] = x
    words = [a for a in acts if a.get("word")]   # too many comic words: keep the ones on impacts
    for a in sorted(words, key=lambda a: a.get("verb") in GAG_VERBS)[:max(0, len(words) - 4)]:
        a.pop("word")
    return ep


def trim(ep: dict, S: dict, used: list[dict] | None, res: dict) -> dict:
    """a film a little over the length cap loses its comic pauses, longest first (report 2026-12-17 #6: one episode was
    lost at 71.6 s); changes ep in place and returns the new compile, or the old one when that does not help"""
    import copy
    for _ in range(8):
        if pace(res)["seconds"] <= LENGTH[1]:
            break
        spots = sorted(((bi, ai) for bi, b in enumerate(ep["beats"]) for ai, a in enumerate(b.get("actions") or [])
                        if a.get("verb") == "pause" and len(b["actions"]) > 1),
                       key=lambda x: -float(ep["beats"][x[0]]["actions"][x[1]].get("dur") or 1))
        if not spots:   # then the longest middle talk (samples 12-17: 11 of 16 guard rounds ran past the cap)
            spots = [(bi, ai) for bi, ai, a in sorted(talk_only(ep), key=lambda x: -len(str(x[2]["line"]).split()))]
            if not spots or len([a for a in actions(ep) if a.get("line")]) <= LINES[0]:
                break
        t = copy.deepcopy(ep)
        t["beats"][spots[0][0]]["actions"].pop(spots[0][1])
        if engine.validate(t, S, used):
            break
        ep.clear()
        ep.update(t)
        res = engine.compile_episode(ep, S)
    return res


def quicken(ep: dict, res: dict) -> bool:
    """a stretch just over the limit gets one more camera cut; True if something changed"""
    changed = False
    for g, t in pace(res)["slow"]:
        i = next((i for i, b in enumerate(res["beats"]) if b["t0"] <= t + 0.05 <= b["t1"] + 0.05), None)
        for a in (ep["beats"][i]["actions"] if i is not None and g < MAX_GAP + 1.2 else []):
            if a.get("dir", "follow") == "follow" and a.get("actor") and a.get("verb") not in ("pause", "sfx"):
                a["dir"] = "medium speed" if a.get("gait") == "run" or a["verb"] == "chase" else "medium push"
                changed = True
                break
    return changed


def seen(ep: dict, S: dict) -> str:
    """the episode as a viewer gets it: only what is drawn and what is heard"""
    P = lambda p: S["props"].get(p, {}).get("what", str(p)).split("(")[0].strip()   # noqa: E731
    say = {"walk_to": "{actor} goes to {to}", "jump": "{actor} jumps {to}", "slip": "{actor} slips and falls", "grab": "{actor} takes {prop}",
           "throw": "{actor} throws {prop} at {at}", "place": "{actor} puts down {prop}", "eat": "{actor} eats {prop}", "wear": "{actor} puts {prop} on {on}",
           "chase": "{actor} chases {target}", "hide": "{actor} hides behind {behind}", "react": "{actor} looks {expr}", "prop_break": "{prop} breaks",
           "toggle": "{actor} switches {prop} (on/off; a hose: one burst)", "sfx": "(sound: {name})", "pause": "(a pause)"}
    L = ["ON SCREEN AT THE START: " + ", ".join(f"{k if k in S['cast'] else P(k)} at {v}" for k, v in ep["start"].items() if not str(v).startswith("off_"))]
    for i, b in enumerate(ep["beats"], 1):
        L.append(f"-- beat {i}")
        for a in b["actions"]:
            d = {k: (P(x) if k in ("prop", "behind") else x) for k, x in a.items()}
            d.setdefault("on", "their own head")
            d.setdefault("to", "on the spot")
            d.setdefault("expr", "on")
            if a.get("card"):
                L.append(f"TIME CARD: {a['card']}")
            L.append("SEEN: " + re.sub(r"\{\w+\}", "?", say.get(a["verb"], "{actor}").format_map(_Q(d))))
            if a.get("line"):
                L.append(f"HEARD, {a['actor']}: \"{a['line']}\"")
            if a.get("freeze"):
                L.append(f"NAME CARD + narrator: {a['freeze']}")
            if a.get("cut"):
                L.append(f"CUTAWAY + narrator: {a['cut']}")
    return "\n".join(L)


class _Q(dict):
    def __missing__(self, k):
        return "?"


# ------------------------------------------------------------------------------------------------ prompts
STYLE = """THE SHOW'S STYLE (approved by the owner; a fast, talking 2D cartoon for all ages that adults laugh at too):
- Short lines, big attitude. 2-6 words is best ("My sofa. My rules." / "Please? Just one paw?" / "No."). Characters say what they
  want, boast, deny, accuse. Nobody explains the plot or describes what the picture already shows.
- Comedy is contrast: a grand claim followed at once by the picture proving it wrong. "I am okay!" said by someone clearly not okay.
- A deadpan British narrator reads the name cards, the time cards and the cutaways. He is dry, brief and slightly cruel to whoever
  deserves it: "Has one brain cell." then the cutaway: "It is asleep."
- Setup, two or three escalations, a turn nobody expected but that makes sense, then a button that calls back the opening.
- Each character is funny in their own way (see their personality): the joke could not be given to somebody else.
- IT IS A CARTOON, NOT A RADIO PLAY. Every joke hangs on something the viewer SEES happen: a thing is snatched, thrown, eaten, worn,
  switched on, broken, someone slips, hides, is chased or soaked. One object everybody wants or fears drives the whole episode. Talk only about
  characters and props that are on screen; if a thing is not in the prop list it does not exist, so never mention it. Nothing lies around unused: no prop that the story does not touch.
- A stranger with no context must follow every step: who wants what, what they do about it, what goes wrong because of it.
- Families watch this: no line that could be heard with a second, dirty meaning ("balls", "doggy style").
- Never use the words hate, stupid, idiot, kill, dead, die, sick, doctor, hospital, ugly or fat.
- Leo and Mia are brother and sister, the neighbours are friends: no romance, no flirting. No line about skin colour or about somebody being stupid.
- No filler, no greetings, no "let's go", no moral at the end. Never mean about looks, illness or body."""


# Craft notes from comedy-writing references (comic triple, irony gradient, strategic omission, specificity, many-candidates-then-pick).
HUMOR = """HOW THE JOKES WORK (comedy craft the writers follow):
- COMIC TRIPLE: try, try, BREAK. Two attempts set a pattern; the third breaks it in a way nobody saw coming but that makes sense.
- IRONY GRADIENT: huge effort for a tiny prize, perfect execution of the wrong plan, total confidence right before total failure.
- THE PICTURE IS THE PUNCHLINE. A line sets up, the action pays off. Never say the joke after the viewer has seen it.
- STOP EARLY. End a joke one beat before it is explained; let a silent reaction (a stare, a blink, a slow turn) land it.
- SPECIFIC BEATS GENERIC: "four seconds", "one sausage", "my good cap", never "something" or "stuff".
- CHARACTER IS THE ENGINE: the joke comes from who they are (the greedy one is greedy, the proud one cannot admit it).
- CALLBACK BUTTON: the last line twists something said or seen in the first ten seconds.
- A joke kills only if a stranger could retell it in one sentence."""


def voices_text(S: dict) -> str:
    return "\n".join(f"- {k}{' (hero)' if k == S['hero'] else ''}: {c['personality']}" for k, c in S["cast"].items())


def toys_text(S: dict) -> str:
    return ("PROPS that exist: " + "; ".join(f"{k} ({p['what']})" for k, p in S["props"].items()) +
            "\nPLACES: " + "; ".join(f"{k}: {v['what']}" for k, v in S["sets"].items()) +
            "\nCHARACTERS CAN: walk, run, jump, slip and fall, grab, throw, put down, eat, put a hat on someone, chase, hide behind a "
            "prop, switch a switchable prop on or off, break a breakable prop, react with a face and a pose, and speak. Nothing else.\n"
            "THEY CANNOT: build, cook, pour, balance, hang or hide things in other things, set a trap that works by itself, carry or wear a box, or stand two "
            "on one small place. The sofa holds one pet or child next to a sitting grown-up; the bench, the slide and the climbing frame hold one character. "
            "A prop never moves by itself: somebody grabs, throws, places, eats or breaks it.")


def scenes_text(S: dict) -> str:
    L = []
    for k, d in director.SCENES.items():
        if d.get("series") in (None, S["key"]):
            L.append(f'  - "{d["use"]}": {d["what"]}')
    return "\n".join(L)


def used_text(S: dict, used: list[dict]) -> str:
    L = [f"- {x['title']}: {x.get('gags')}" for x in used[-30:]]
    for ep in made(S):
        L.append(f"- {ep['title']}: {ep.get('gags')}; lines: " + " / ".join(a["line"] for a in actions(ep) if a.get("line")))
    return "\n".join(L) or "- (none yet)"


def model_script(S: dict) -> str:
    ep = json.loads((HERE / "fixtures" / f"{EXAMPLE.get(S['key'], 'pets_vacuum')}.json").read_text())
    return "\n".join(transcript(ep))


PREMISE_SCHEMA = {"type": "object", "required": ["premises", "best"], "properties": {
    "premises": {"type": "array", "minItems": 4, "items": {"type": "object", "required": ["id", "set", "weather", "premise"], "properties": {
        "id": {"type": "string", "pattern": "^[a-z][a-z0-9_]{2,20}$"}, "set": {"type": "string"}, "weather": {"type": "string"},
        "premise": {"type": "string", "minLength": 60, "maxLength": 1500}}}},
    "best": {"type": "number", "minimum": 0, "maximum": 9}}}


def premise(cli, S: dict, used: list[dict], salt: str = "") -> dict:
    seen_before = json.dumps([f["start"] for f in made(S)] + [u.get("gags") for u in used[-12:]])
    fresh = [k for k in S["props"] if k not in seen_before and not re.search(r"_\d$", k)] or list(S["props"])
    star = fresh[zlib.crc32((salt + str(len(used))).encode()) % len(fresh)]   # every run starts from another object, so episodes differ
    done = "\n".join(f"- {e['id']}: {e['seed'][:160]}" for e in S["episodes"]) + "\n" + used_text(S, used)

    def ok(o: dict) -> list[str]:
        e = [f"premise {i}: set must be one of {list(S['sets'])} and weather one of {S['weathers']}" for i, p in enumerate(o["premises"])
             if p["set"] not in S["sets"] or p["weather"] not in S["weathers"]]
        return e or ([] if int(o["best"]) < len(o["premises"]) else ["best must be the index (from 0) of a premise"])
    o = cli.json_step("toon_premise", (
        f"You are the head writer of '{S['name']}'. {S['logline']}\nTONE: {S['tone']}\n\nCHARACTERS:\n{voices_text(S)}\n\n{toys_text(S)}\n\n{HUMOR}\n\n"
        f"ALREADY MADE (do not come near these):\n{done}\n\nHOW A GOOD PLOT OF THIS SHOW IS WRITTEN (the form, never the ideas):\n{plots_text(S)}\n\nInvent 5 new episode premises for a 45-second cartoon. Each: one petty, instantly "
        "recognisable situation from family or pet life, who wants what and who is in the way, why THIS pair of characters makes it funny, and "
        f"a turn at the end. At most 80 words each. The object at the centre of all five: {star} ({S['props'][star]['what']}). It is the thing everybody wants or fears; tell the story as three physical things that "
        "HAPPEN with it (snatched, thrown, eaten, worn, switched on, broken...), each caused by the one before. At most 2 props and 4 characters. Write each exactly in the form above: WANT, numbered steps, TURN, BUTTON. Then name the best one (index from 0): the one a "
        "stranger would retell to a friend."), PREMISE_SCHEMA, max_tokens=4000, check=ok)
    p = o["premises"][int(o["best"])]
    return {"id": p["id"], "seed": p["premise"], "set": p["set"], "weather": p["weather"]}


SCRIPT_SCHEMA = {"type": "object", "required": ["title", "script"], "properties": {
    "title": {"type": "string", "minLength": 8, "maxLength": 60}, "script": {"type": "array", "minItems": 12, "maxItems": 40, "items": {"type": "string", "maxLength": 200}}}}


def script_prompt(S: dict, seed: dict, used: list[dict], angle: str) -> str:
    return (f"You write for '{S['name']}', a fast, talking 2D cartoon. {S['logline']}\nTONE: {S['tone']}\n\nCHARACTERS:\n{voices_text(S)}\n\n"
            f"{toys_text(S)}\n\n{STYLE}\n\n{HUMOR}\n\nB-ROLL CUTAWAYS the animators can draw (use 1-2, as a joke, never as decoration):\n{scenes_text(S)}\n\n"
            f"HOW AN APPROVED EPISODE OF OUR OTHER SHOW SOUNDS (for rhythm and density; never reuse its jokes):\n{model_script(S)}\n\n"
            f"ALREADY USED (titles, gags, lines; never repeat):\n{used_text(S, used)}\n\n"
            f"PREMISE: {seed['seed']}\nPLACE: {seed['set']}\nCOMIC ANGLE FOR THIS VERSION: {angle}. "
            + ("The premise is a finished plot: keep its steps, their order, the turn and the idea of the last line exactly; add no other events. The angle only "
               "colours how the characters talk.\n\n" if "BUTTON" in seed["seed"] else "Follow the angle even if you must bend the premise.\n\n") +
            "Write the episode as a script of 12-18 short entries, in order (the film runs about 25 seconds). Each entry is one of:\n"
            "  ACTION: what a character physically does (only what characters can do, only listed props)\n"
            "  NAME (feeling): \"spoken line\" (at most 8 words)\n  NAME CARD: character | one dry line (at most 6 words)\n"
            "  CUTAWAY: scene | narrator's line (at most 6 words)\n  TIME CARD: e.g. THREE HOURS LATER (never seconds or minutes)\n"
            "5-9 spoken lines, 0-1 name card, 0-1 cutaway (never in place of a take, throw, hit or splash: those are always ACTION entries "
            "the viewer sees), at most 3 characters and 2 props that the joke is about; "
            + ("one TIME CARD where the premise jumps in time. " if "LATER" in seed["seed"].upper() else "no TIME CARD (the judges call it a stall). ") +
            "The FIRST entry is an ACTION: the hero already doing something with the object of the fight. Every take, throw and hit is its own "
            "ACTION entry naming who does it to whom (\"ACTION: Waffles snatches the cupcake from Rex\"). Nobody talks in their sleep or dreams. "
            "ONE chain of cause and effect, each step physically shown: before every take, throw or fall the viewer already sees its cause "
            "(the prop in reach, the taker walking up to it, the thing on the floor that trips him); nothing happens off screen. Three or four "
            "physical steps in all, no more. The ending is ACTED: an ACTION entry pays the joke off, and at most one "
            "short line follows it. The last spoken line is the biggest laugh.")


PICK_SCHEMA = {"type": "object", "required": ["scores", "best", "why", "title", "script"], "properties": {
    "scores": {"type": "array", "items": {"type": "number", "minimum": 1, "maximum": 10}}, "best": {"type": "number", "minimum": 0, "maximum": 9},
    "why": {"type": "string"}, **SCRIPT_SCHEMA["properties"]}}


def room(cli, S: dict, seed: dict, used: list[dict], res: dict, n: int = 4) -> dict:
    """several scripts, then an editor picks and sharpens one; a failed try is simply skipped"""
    tries = []
    for angle in ANGLES[:n]:
        try:
            tries.append(cli.json_step("toon_script", script_prompt(S, seed, used, angle), SCRIPT_SCHEMA, max_tokens=4000))
        except Exception as e:  # noqa: BLE001 - one lost draft does not stop the room
            res.setdefault("script_failures", []).append(str(e)[:200])
    if not tries:
        raise RuntimeError("no script from the writers' room")
    drafts = "\n\n".join(f"SCRIPT {i}: {t['title']}\n" + "\n".join(t["script"]) for i, t in enumerate(tries))
    try:
        best = cli.json_step("toon_pick", (
            f"You are the comedy editor of '{S['name']}'. TONE: {S['tone']}\n\nCHARACTERS:\n{voices_text(S)}\n\n{STYLE}\n\n{HUMOR}\n\n{toys_text(S)}\n\nCUTAWAYS:\n"
            f"{scenes_text(S)}\n\nPREMISE (the plot every script must tell): {seed['seed']}\n\n{drafts}\n\nScore every script 1-10 for how hard a "
            "stranger laughs (surprise, character, the last line), not for how tidy it is; a script that leaves the premise's steps, turn or last "
            "line scores at most 4. Take the best one and punch it up: replace every flat or explaining line with a shorter, more surprising one that "
            "only this character would say, steal a better line for the SAME moment from another script, never a new event or a side gag, cut "
            "whatever does not set up or pay off the premise's joke (side jokes about other things dilute it: judge 2026-12-16), and make the "
            "last line the biggest laugh. Keep the entry format and the limits (12-18 entries, 5-9 spoken lines of at most 8 words, 0-1 name card, "
            "0-1 cutaway, only listed props and abilities, every take/throw/hit an ACTION entry, the ending acted). Return the improved script."), PICK_SCHEMA, max_tokens=5000)
    except Exception as e:  # noqa: BLE001
        res.setdefault("script_failures", []).append("pick: " + str(e)[:200])
        best = {**tries[0], "best": 0, "scores": [], "why": "editor failed, first draft used"}
    res["room"] = {"drafts": tries, "pick": best}
    return best


PUNCH_SCHEMA = {"type": "object", "required": ["lines"], "properties": {"lines": {"type": "array", "items": {
    "type": "object", "required": ["index", "options", "best"], "properties": {
        "index": {"type": "number"}, "options": {"type": "array", "items": {"type": "string", "maxLength": 60}}, "best": {"type": "number"}}}}}}
SAID = re.compile(r'^([A-Za-z][A-Za-z ]*\([^)]*\)\s*:\s*)("?)(.+?)\2\s*$')


def punch(cli, S: dict, script: dict, res: dict) -> dict:
    """many punchlines, then pick: rewrite the last spoken line and the two weakest ones from 6 options each (free model, never fatal)"""
    lines = script["script"]
    said = [i for i, t in enumerate(lines) if SAID.match(t.strip())]
    if len(said) < 3:
        return script
    numbered = "\n".join(f"{i}: {t}" for i, t in enumerate(lines))
    try:
        o = cli.json_step("toon_punch", (
            f"You punch up jokes for '{S['name']}'. TONE: {S['tone']}\n\nCHARACTERS:\n{voices_text(S)}\n\n{STYLE}\n\n{HUMOR}\n\n"
            f"SCRIPT (numbered):\n{numbered}\n\nPick exactly 3 spoken lines: the LAST spoken line (index {said[-1]}) and the two flattest other "
            "spoken lines. For each write 6 different replacement lines in that character's voice (2-6 words, never longer than the original, same meaning in the story, "
            "only things on screen, no explaining), each using a different trick (contrast, understatement, callback, specific detail, "
            "wrong conclusion, deadpan). Keep the original as option 0. Then give best: the index of the option a stranger laughs at hardest."),
            PUNCH_SCHEMA, max_tokens=3000)
    except Exception as e:  # noqa: BLE001 - punch-up is a bonus; the script stands without it
        res.setdefault("script_failures", []).append("punch: " + str(e)[:200])
        return script
    new, done = list(lines), []
    for item in o.get("lines", [])[:3]:
        i, opts = int(item.get("index", -1)), item.get("options") or []
        b = int(item.get("best", 0))
        if i not in said or not (0 <= b < len(opts)):
            continue
        line = opts[b].strip().strip('"').strip()
        m = SAID.match(new[i].strip())
        if (not line or len(line.split()) > max(6, len(m.group(3).split())) or line.count(".") + line.count("?") + line.count("!") > 3
                or re.search(r"\b(hate|stupid|idiot|kill|dead|die|ugly|fat)\b", line, re.I)
                or any(re.search(rf"\b{w}s?\b", line, re.I) for w in NEVER_DRAWN)):
            continue   # punch-up may sharpen a line, never lengthen it or name a thing nobody can draw
        new[i] = f'{m.group(1)}{m.group(2)}{line}{m.group(2)}'
        done.append({"index": i, "was": m.group(3), "now": line})
    res["punch"] = done
    return {**script, "script": new}


def grammar(S: dict) -> str:
    verbs = "\n".join(f"- {v}: needs {req}{' optional ' + str(opt) if opt else ''}: {doc}" for v, (req, opt, doc) in engine.VERBS.items()
                      if v not in ("fly_to", "camera_zoom"))
    return f"""BEAT SHEET GRAMMAR (strict; only these verbs; extra fields are errors):
{verbs}
Every action may also have "expr" (the character's face as it starts), "together": true (starts with the previous action; different
characters only), "dur" (react, pause, slip, eat only) and the DIRECTIONS below.
Expressions: {engine.EXPRS}. React poses: {engine.REACT_POSES}. sfx names: {engine.SFX}.
PHYSICS (checked by code):
- walk_to only between marks on the same surface; to change surface use jump. To leave the scene walk to an off_ mark.
- To grab, eat, toggle or break a prop the character must stand at its mark: walk there first. One held prop at a time; throw and place need it in hand.
- Two characters never stand on the same spot: the newcomer stops beside the other. Someone in the way of a jump must move first.
- Small places hold one character: the bench, the slide, climb_top. The sofa holds one pet or child plus one sitting grown-up. Never send a second one there.
- The hero and one rival start on screen, close to each other. Anyone who first acts later starts off screen and walks in by himself.
- A wearable can start on a head ("start": {{"beanie": "on:mia"}}).
DIRECTIONS (what makes it look directed; put them on the actions):
- "dir": a few words. SHOTS: close (default for a spoken line), eyes (silent stare or panic), medium (whole body), two (both faces), follow (normal
  wide camera, for movement). MOVES: push (slow zoom in), pull (zoom out), crash (fast zoom, for a shock), tilt (crooked, for anger), whip.
  DRAWN BACKGROUNDS behind a solo shot: burst (triumph or shock), red (anger), chill (fear), spot (a confession, sad or scheming), dream (love, food,
  longing), speed (running or charging). EXTRAS: hush (music stops, for an awkward beat), bars (stand-off), slow (slow motion, once at most), hit and flash (impact).
  Good combinations: "close crash burst", "close tilt red", "close push spot", "close push dream", "eyes push bars hush", "eyes crash chill", "medium speed", "close push".
- "line": spoken words on a react (at most 8 words).
- "word": a comic word at the impact: "YOINK!", "SPLAT!", "BONK!". Only on the physical action itself (grab, throw, slip, toggle, eat,
  prop_break, wear), never on a react: the word sits on top of the picture of the hit, it never replaces it.
- "freeze": "NAME|dry line": the picture freezes and the narrator introduces the character. At most one, never in the first 2 seconds and
  never on a grab, throw, slip or any other key action.
- "card": "THREE HOURS LATER": a time card before the action, only where the premise jumps hours or days. Never skip seconds or minutes:
  every action the story needs (who hits, fixes, takes or soaks whom) is SHOWN, never implied by a card.
- CAUSE BEFORE EFFECT: a slip, a soak or a fall always comes right after what causes it, in view: a throw at that character, the prop put
  down or switched on, or the character running to the mark where a prop lies on the floor (and slipping on it). Nobody falls or gets hit
  out of nowhere; a faint is a react, never a slip.
- WHO DID WHAT TO WHOM IS ON SCREEN: every grab, throw, hit, soak and hat-on-a-head happens between characters standing close (walk them
  together first). A throw goes at someone or somewhere near, never across the whole yard. Never put a card, cutaway or name card on it.
- FIRST SECOND: the first action is the main character DOING something with the object everybody wants (grabs it, carries it, eats it,
  puts it on). No name card, no time card and no standing around before it.
- EVERY LINE IS SAID ON SCREEN by someone in the picture, about something in the picture. Nobody talks in their sleep or about dreams.
- THE ENDING IS ACTED: one of the last four actions is the punchline happening (a grab, a throw, a slip, a hat on the wrong head...),
  then at most one short line or a silent stare.
- ONE GAG CHAIN: one object everybody wants (two props at most), every action follows from the one before.
- "cut": "scene|narrator's line": at most one b-roll cutaway, after a line (never on a key action), and its line names nothing that is
  not in the cutaway. Scenes:
{scenes_text(S)}
STYLE CHECKS (code rejects the sheet otherwise): {LINES[0]}-{LINES[1]} spoken lines, at least 2 speakers, a line in the first three actions and in the last beat;
at least {MIN_GAGS} physical gags ({', '.join(sorted(GAG_VERBS))}), one of them in the first two beats; a name card carries the name of the actor of its action;
0-1 freeze; 0-1 cut; 1-4 word (on physical actions only); at most 1 card; drawn backgrounds only where the mood needs one; finished film {LENGTH[0]:.0f}-{LENGTH[1]:.0f} s;
never more than {MAX_GAP} s without a cut, a line or an effect. Walks and runs are sped up by the engine, so keep them few and short."""


DOCTOR_SCHEMA = {"type": "object", "required": ["story", "clear", "funny", "problems"], "properties": {
    "story": {"type": "string"}, "clear": {"type": "number", "minimum": 1, "maximum": 10}, "funny": {"type": "number", "minimum": 1, "maximum": 10},
    "problems": {"type": "array", "items": {"type": "string"}}}}


def next_plot(S: dict, used: list[dict], salt: str = "") -> dict | None:
    """a plot from the series' bank (hand-written, "WANT:" in the text) that was not used yet"""
    done = {u.get("episode") for u in used} | {p.stem.partition("_")[2] for p in (HERE / "fixtures").glob(f"{S['key']}_*.json")}
    left = [e for e in S["episodes"] if "WANT:" in e["seed"] and e["id"] not in done]
    return left[zlib.crc32(salt.encode()) % len(left)] if left else None


def plots_text(S: dict) -> str:
    other = [e["seed"] for e in S["episodes"] if "WANT:" in e["seed"]][:3]
    return "\n".join(f"- {t}" for t in other)


def doctor(cli, S: dict, ep: dict) -> dict:
    """a second reader who knows only what a viewer sees and hears: finds talk about invisible things, holes in the story and weak lines"""
    return cli.json_step("toon_doctor", (
        f"You are the script doctor of '{S['name']}', a fast talking cartoon. TONE: {S['tone']}\nCHARACTERS:\n{voices_text(S)}\n\nBelow is EVERYTHING a "
        f"viewer sees and hears, in order. There is nothing else on screen.\n\nTITLE: {ep['title']}\n{seen(ep, S)}\n\n{STYLE}\n\n"
        "- story: retell it in at most 50 words, using only what is really seen and heard.\n"
        "- clear: 1-10. 10 = a stranger follows every step and knows why it happens. Take 3 points off if a line is about a thing that is never seen, 3 if the "
        "turn has no visible cause, 2 if a line does not follow from what just happened.\n"
        "- funny: 1-10 (5 = mildly amusing, 7 = would rewatch). Be strict.\n"
        "- problems: at most 6, the worst first. Name the beat and quote the line or action, say what is wrong, and write the exact replacement: a shorter, "
        "funnier line that only this character would say, or an action the characters can do with the props that are there. Do not ask for new props, new "
        f"characters, or anything from this list: building, pouring, traps that work by themselves.\n{toys_text(S)}"), DOCTOR_SCHEMA, max_tokens=3000)


def stage_prompt(S: dict, seed: dict, used: list[dict], script: dict, bible: str) -> str:
    ex = json.loads((HERE / "fixtures" / f"{EXAMPLE.get(S['key'], 'pets_vacuum')}.json").read_text())
    return (f"You are the director of '{S['name']}'. Turn the script below into a beat sheet that a code animation engine acts out exactly.\n\n{bible}\n\n"
            f"{grammar(S)}\n\n{STYLE}\n\nA FINISHED, APPROVED BEAT SHEET of our other show (learn how it is directed; never copy its jokes, lines or cards):\n"
            f"{json.dumps(ex, ensure_ascii=False)}\n\nALREADY USED (never repeat these gags):\n{used_text(S, used)}\n\n"
            f"SCRIPT TO STAGE: {script['title']}\n" + "\n".join(script["script"]) +
            f"\n\nUse set '{seed['set']}' and weather '{seed['weather']}'. Keep the script's jokes and lines in order; change only what the engine cannot show. "
            "6-9 beats of 2-5 actions. Every spoken line is a react with its own \"dir\". It is also filmed as a vertical Short: keep characters who share a gag "
            "within about 500 px. At most 4 characters and 3 props, all of them in start. In 'twists' write the one turn of the story. "
            "TITLE: plain, funny, at most 60 characters, at most one emoji. DESCRIPTION: 1-2 plain sentences. HASHTAGS: 3-5. GAGS: 2-4 short names.")


def judge_prompt(S: dict, ep: dict, cues: list[dict], pass_score: int) -> str:
    looks = json.loads((Path(__file__).with_name("looks.json")).read_text()).get(S["key"], {})
    who = lambda k, c: f"{k}: {c['personality']}" + (f" (looks: {looks[k]})" if k in looks else "")   # noqa: E731 - the judge must tell them apart
    cast = "; ".join(who(k, c) for k, c in S["cast"].items() if k in ep["start"])
    said = "\n".join(f"{c['t']:.1f}s {c['actor']}: {c['line']}" for c in cues if c["kind"] == "say")
    return ("You are a strict comedy editor judging a short TALKING 2D cartoon for YouTube. The first image is the keyframe sheet (time at the top left of "
            "each panel, in order: the first is 0.5 s in, panels are taken while lines are spoken and at the big moments, the last is the end). The second image is the frame at 0.5 s. Below is what the viewer HEARS "
            f"(also shown as subtitles, word by word).\nSeries: {S['name']} ({S['logline']}). Cast: {cast}.\nTitle: {ep['title']}\n\nSPOKEN:\n{said}\n\n"
            "Cutaways, drawn backgrounds behind close-ups, freeze-frame name cards, time cards, comic words, a circle wipe between scenes and a closing circle are the show's style, not faults. Panels are stills: a "
            "subtitle caught halfway through its sentence or a figure caught mid-step is not a fault either.\n"
            "Judge pictures and words together, as a scrolling viewer would. Be honest and strict: most model-written comedy is not funny.\n"
            "- what_you_see: the story you can follow (max 60 words).\n"
            "- first_second_clear: in the first second, is it clear who this is about and that there is an attitude or a conflict?\n"
            "- joke_clear: does a viewer get the jokes and the last punchline?\n"
            "- funny: 1-10 (4 = flat, 5 = mildly amusing, 6 = a real smile, 7 = would rewatch, 8+ = would share).\n"
            "- look: 1-10 (drawing, framing, readability on a phone).\n"
            f"- score: 0-100 overall publishability; {pass_score} = good enough to publish.\n"
            "- blocking: defects that must stop release: an action that cannot be read; a speaker who cannot be seen; props in impossible places; broken, "
            "empty or cut-off frames; anything aimed at small children; anything that resembles an existing cartoon's characters; anything offensive or "
            "unsafe; a joke whose target is someone's illness, disability or looks. Empty if none. Do not list taste here.\n"
            "- fixes: up to 4 concrete changes to lines, jokes, order or shots that would make it funnier or clearer.\n- notes: at most 60 words.")
