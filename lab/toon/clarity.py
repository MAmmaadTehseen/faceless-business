"""lab/toon/clarity.py: can a viewer on a phone see WHO did WHAT to WHOM at every key moment? (sprint 2026-12-17)

The Claude final judge refused every cartoon episode of 2026-12-14..17, almost always for the same few reasons:
  "16.6s SPLAT: the action cannot be read ... nothing shows who hit"            -> an impact without its cause in the frame
  "the cupcake jumps between hands with no action shown"                       -> a prop changes hands off screen
  "Leo speaks ... while he is off screen"                                       -> a speaker out of the picture (visible.py)
  "the intruder (the newspaper) is never visible while they argue about it"     -> a line about a prop that is not shown
  "first 1.5 s are static unrelated panels"                                     -> no action with the prop in second one
  "Sal's dream babble doesn't land", "'Bad please!' has no visible trigger"     -> sleep-talk, a punchline that is only said
The free vision judge does not see these reliably, so this module measures them in code, on the directed episode (no
render, no model): every change of a prop's holder, every impact (slip, break, throw, soak) and every comic word is a
KEY EVENT with the characters and props that must share the frame; the vertical camera of the Short is checked frame by
frame. director.py uses the same events to aim the camera, writer.check sends failures back to the free writer, and
build.checks_step gates every render (hand-made episodes included) before any judge sees it.
"""
from __future__ import annotations

import re
from collections import Counter

FPS = 30
HEAD_R = {"kid": 0.19, "adult": 0.128, "dog": 0.2, "cat": 0.19}
FACE = {"dog": (1.4, 0.0), "cat": (1.3, 0.15), "kid": (1.25, 0.0), "adult": (1.2, 0.0)}   # director.FACE
GAG_VERBS = {"jump", "slip", "grab", "throw", "place", "eat", "wear", "chase", "hide", "prop_break", "toggle"}
WINDOW = (-4, 12)        # frames around the event moment that must show everything it needs (about half a second)
MIN_SEEN = 0.7           # share of the window in which each needed character / prop is in the picture
FIRST = 45               # frames of the opening (1.5 s) that must show a character in action with the conflict prop
MAX_LINES = 12           # speaking turns per episode (the judge: "too many lines", "narrator padding drags")
PROP_WORDS = {"ice_cream": ("ice cream", "cone", "cones"), "beanie": ("beanie",), "cap": ("cap",), "cupcake": ("cupcake",), "flower": ("flower",),
              "frisbee": ("frisbee",), "hose": ("hose",), "bucket": ("bucket",), "box": ("box",), "ball": ("ball",), "sign": ("sign", "poster"),
              "cookie_jar": ("cookie jar", "jar", "cookies", "cookie"), "cushion": ("cushion", "pillow"), "fish": ("fish",), "newspaper": ("newspaper", "paper"),
              "sausage": ("sausage", "sausages"), "vacuum": ("vacuum", "hoover"), "vase": ("vase",), "yarn": ("yarn", "wool")}
SLEEP_WORDS = re.compile(r"\b(dream\w*|zzz+|asleep|sleep\w*|snor\w*)\b", re.I)


# ------------------------------------------------------------------------------------------------ where things are
def _cast(pr: dict) -> dict:
    return {c["id"]: c for c in pr["cast"]}


def _prop_meta(pr: dict) -> dict:
    return {p["id"]: p for p in pr.get("propList", [])}


def head(pr: dict, i: str, f: int) -> tuple[float, float, float]:
    """the head point of a character (the director frames it) or the centre of a prop, and its radius"""
    import math
    if i in pr["P"]:
        m = _prop_meta(pr)[i]
        return pr["P"][i]["x"][f], pr["P"][i]["y"][f] - m["h"] / 2, max(m["h"], m["w"]) / 2
    c = _cast(pr)[i]
    t = pr["A"][i]
    fc = 1 if t["fc"][f] >= 0 else -1
    x, y = fc * c["head"][0] * t["sx"][f], c["head"][1] * t["sy"][f] + c["h"] / 2
    if pr["poses"][t["pose"][f]] in ("seat", "sit"):
        y += {"adult": 0.4, "kid": 0.25}.get(c["rig"], 0) * c["h"]
    r = math.radians(t["r"][f])
    drop = abs(math.sin(r)) * c["h"] * (0.34 if c["rig"] in ("kid", "adult") else 0.22)   # as Toon.tsx draws it
    R = c["h"] * HEAD_R.get(c["rig"], 0.18)
    hx, hy = t["x"][f] + x * math.cos(r) - y * math.sin(r), t["y"][f] - c["h"] / 2 + drop + x * math.sin(r) + y * math.cos(r)
    k, fwd = FACE.get(c["rig"], (1.0, 0.0))
    return hx + fc * fwd * R, hy, R * k


def covered(pr: dict, i: str, f: int) -> str | None:
    """what hides i in frame f: a drawn card or cutaway, someone else's name card or solo cut-in"""
    for o in pr.get("ov") or []:
        if o["f0"] <= f < o["f1"]:
            if o["k"] in ("cut", "card"):
                return o["k"]
            if o["k"] == "name" and o.get("who") != i:
                return "name card"
    bg = [b for b in pr.get("bgs") or [] if b["f0"] <= f < b["f1"]]
    if bg and (bg[-1].get("bare") or bg[-1]["who"] != i):
        return "solo cut-in"
    return None


def seen(pr: dict, cam: dict, i: str, f: int, VW: int = 1080, VH: int = 1920) -> str | None:
    """None if i is in the picture in frame f (whole enough and big enough to read on a phone), else why not"""
    if not 0 <= f < pr["frames"]:
        return "outside the film"
    why = covered(pr, i, f)
    if why:
        return why
    P = pr["P"]
    if i in P and (P[i]["st"][f] == 9 or P[i]["s"][f] < 0.2):
        return "gone"
    x, y, R = head(pr, i, f)
    z = cam["z"][f]
    sx, sy, r = VW / 2 + (x - cam["x"][f]) * z, VH / 2 + (y - cam["y"][f]) * z, R * z
    if i in P:
        if r < 16:
            return "too small to read"
        r = min(r, VW * 0.2)
    m = r * 0.6
    if not (m <= sx <= VW - m and m <= sy <= VH * 0.97 - m):
        return "out of frame"
    return None


def share(pr: dict, cam: dict, i: str, f0: int, f1: int) -> tuple[float, str]:
    fs = [f for f in range(max(0, f0), min(pr["frames"], f1))]
    if not fs:
        return 0.0, "outside the film"
    why = Counter(w for f in fs if (w := seen(pr, cam, i, f)))
    return 1 - sum(why.values()) / len(fs), (why.most_common(1)[0][0] if why else "")


def named_prop(text: str, props) -> str | None:
    """the first of `props` a line talks about"""
    low = f" {re.sub(r'[^a-z ]', ' ', str(text).lower())} "
    return next((p for p, words in PROP_WORDS.items() if p in props and any(f" {w} " in low for w in words)), None)


# ------------------------------------------------------------------------------------------------ key events
def _first(fs, test, default=None):
    return next((f for f in fs if test(f)), default)


def key_events(pr: dict, timeline: list[dict], ep: dict | None = None) -> list[dict]:
    """Every moment the story turns on, in output frames: {f, what, need: [ids], verb, word, i, flight: (f0, f1)}.
    Who must share the frame: a take - the taker, the prop and whoever had it; a throw - the thrower and the prop as it
    leaves, the prop and its target as it lands; a hat - the one who puts it on and the head; a slip - the faller and
    what made him fall; a break - the prop and who broke it."""
    A, P, N = pr["A"], pr["P"], pr["frames"]
    ids = [c["id"] for c in pr["cast"]]
    own = lambda p, f: ids[P[p]["own"][f]] if 0 <= P[p]["own"][f] < len(ids) else None   # noqa: E731
    ev: list[dict] = []
    for k, t in enumerate(timeline):
        v, n, p = t.get("verb"), t.get("actor"), t.get("prop")
        f0, f1 = max(1, t["f0"]), min(N - 1, t["f1"] + 4)
        fs = range(f0, f1)
        e = None
        if v == "grab" and p in P and n in A:
            f = _first(fs, lambda f: own(p, f) == n and own(p, f - 1) != n, max(f0, t["f1"] - 10))
            had = own(p, f - 1)
            e = {"f": f, "what": f"{n} takes the {p}" + (f" from {had}" if had and had != n else ""), "need": [n, p] + ([had] if had and had != n else [])}
        elif v == "eat" and p in P and n in A:
            f = _first(fs, lambda f: P[p]["st"][f] == 3, f0 + 6)
            had = own(p, f0 - 1)
            e = {"f": f, "what": f"{n} eats the {p}", "need": [n, p] + ([had] if had and had != n else [])}
        elif v == "throw" and p in P and n in A:
            fr = _first(fs, lambda f: own(p, f) != n and own(p, f - 1) == n, f0 + 13)
            land = _first(range(fr + 2, min(N - 2, fr + 45)), lambda f: (P[p]["x"][f], P[p]["y"][f]) == (P[p]["x"][f + 1], P[p]["y"][f + 1])
                          == (P[p]["x"][f + 2], P[p]["y"][f + 2]), min(N - 1, fr + 20))
            ev.append({"f": fr, "what": f"{n} throws the {p}", "need": [n, p], "i": k, "verb": v, "word": None})
            tg = t.get("at") if t.get("at") in A else None
            e = {"f": land, "what": f"the {p} lands" + (f" on {tg}" if tg else ""), "need": [p] + ([tg, n] if tg and tg != n else []), "flight": (fr, land)}   # a hit: thrower and victim in one frame
        elif v == "wear" and p in P and n in A:
            on = t.get("on") if t.get("on") in A else n
            f = _first(fs, lambda f: P[p]["front"][f] == 2 and own(p, f) == on, max(f0, t["f1"] - 8))
            e = {"f": f, "what": f"{n} puts the {p} on {'their own head' if on == n else on}", "need": [n, p] + ([on] if on != n else [])}
        elif v == "place" and p in P and n in A:
            f = _first(fs, lambda f: own(p, f) is None and own(p, f - 1) == n, max(f0, t["f1"] - 6))
            e = {"f": f, "what": f"{n} puts the {p} down", "need": [n, p]}
        elif v == "hide" and n in A and t.get("behind") in P:
            # sprint 2026-12-17, hideseek: Pepper hid behind the box while the camera stayed on the dog counting; the
            # free judge: "where did Pepper go?". The hider slipping behind the hiding place is on screen, both in frame
            b = t["behind"]
            f = _first(fs, lambda f: A[n]["z"][f] < 0 <= A[n]["z"][f - 1], max(f0, t["f1"] - 4))
            e = {"f": max(f0, f - 6), "what": f"{n} hides behind the {b}", "need": [n, b]}
        elif v == "slip" and n in A:
            f = min(N - 1, f0 + 9)
            cause = None
            for q in timeline[max(0, k - 3):k][::-1]:       # thrown at him, or chased into it
                if q.get("verb") == "throw" and q.get("at") == n:
                    cause = q.get("prop")
                    break
            if not cause:                                    # or something lying right where he falls
                near = sorted((abs(P[q]["x"][f] - A[n]["x"][f]), q) for q in P
                              if own(q, f) is None and P[q]["st"][f] != 9 and P[q]["front"][f] != 2)
                cause = next((q for d, q in near if d < 260), None)
            e = {"f": f, "what": f"{n} slips" + (f" on the {cause}" if cause else ""), "need": [n] + ([cause] if cause else []),
                 "cause": cause}
        elif v == "prop_break" and p in P:
            f = _first(fs, lambda f: P[p]["st"][f] == 1 and P[p]["st"][f - 1] != 1, f0 + 13)
            by = t.get("by") if t.get("by") in A else None
            e = {"f": f, "what": f"the {p} breaks" + (f" ({by})" if by else ""), "need": [p] + ([by] if by else []), "cause": by or "?"}
        elif v == "toggle" and p in P and n in A:   # a hose burst: whoever it soaks is in the same frame as the hose and its holder
            jet = next((x for x in pr.get("fx") or [] if x.get("k") == "jet" and x.get("p") == p and f0 - 2 <= x["f0"] <= f1), None)
            vic = jet["a"] if jet and jet.get("a") in A and jet["a"] != n else None
            e = {"f": jet["f0"] + 6 if jet else min(N - 1, f0 + 9), "what": f"{n} switches the {p}" + (f" and soaks {vic}" if vic else ""),
                 "need": [n, p] + ([vic] if vic else [])}
        elif t.get("word") and n in A:                       # a comic word on anything else: whoever it is about
            e = {"f": min(N - 1, f0 + 6), "what": f"{t['word']} on {n}", "need": [n]}
        if e:
            ev.append({**e, "i": k, "verb": v, "word": t.get("word")})
    return ev


def event_errors(pr: dict, cam: dict, timeline: list[dict], ep: dict | None = None) -> list[str]:
    """every key event that the Short does not show whole"""
    out = []
    for e in key_events(pr, timeline, ep):
        t = e["f"] / FPS
        tag = f"{t:.1f}s {e['word'] + ' ' if e.get('word') else ''}({e['what']})"
        if e.get("cause") is None and e["verb"] == "slip":
            out.append(f"{tag}: nothing makes the fall happen in the picture; something thrown at the faller or lying where he falls must be there")
            continue
        for i in e["need"]:
            s, why = share(pr, cam, i, e["f"] + WINDOW[0], e["f"] + WINDOW[1])
            if s < MIN_SEEN:
                out.append(f"{tag}: {i} is not in the picture ({int(s * 100)}% of the moment; {why}); the viewer cannot see who did what to whom")
        if e.get("flight"):
            a, b = e["flight"]
            s, why = share(pr, cam, e["need"][0], a, b + 1)
            if s < 0.6:
                out.append(f"{tag}: the {e['need'][0]} is not seen flying ({int(s * 100)}%; {why}); the throw cannot be followed")
    return out


# ------------------------------------------------------------------------------------------------ first second, lines
def main_prop(ep: dict) -> str | None:
    """the object everybody wants: the prop of most physical actions"""
    c = Counter(a.get("prop") or a.get("behind") for b in ep.get("beats", []) for a in b.get("actions", [])
                if isinstance(a, dict) and a.get("verb") in GAG_VERBS and (a.get("prop") or a.get("behind")))
    return c.most_common(1)[0][0] if c else None


def first_second_errors(pr: dict, cam: dict, timeline: list[dict], ep: dict) -> list[str]:
    """0-1.5 s: no card or drawn backdrop, the conflict prop in the picture, a character doing something physical"""
    out, N = [], min(FIRST, pr["frames"])
    for f in range(N):
        why = next((o["k"] for o in pr.get("ov") or [] if o["f0"] <= f < o["f1"] and o["k"] in ("cut", "card", "name")), None)
        why = why or ("solo cut-in" if any(b["f0"] <= f < b["f1"] for b in pr.get("bgs") or []) else None)
        if why:
            out.append(f"the opening ({f / FPS:.1f}s) is a {why}; the first 1.5 s must show the place, the characters and the prop in action")
            break
    p = main_prop(ep)
    if p and p in pr["P"]:
        # two objects in a swap story (ball and sausage): opening on either one is opening on the conflict
        c = Counter(a.get("prop") or a.get("behind") for b in ep.get("beats", []) for a in b.get("actions", [])
                    if isinstance(a, dict) and a.get("verb") in GAG_VERBS and (a.get("prop") or a.get("behind")))
        alts = [q for q, n in c.items() if q != p and q in pr["P"] and n >= c[p] - 1]
        # or on the object the film is named after (houserules 2026-12-18: "Who Broke the Vase?" opens on the vase being smashed,
        # the jar it is blamed on turns up later)
        alts += [q for q in pr["P"] if q != p and q not in alts and c[q] and re.search(rf"\b{q.split('_')[0]}\b", str(ep.get("title", "")), re.I)]
        s, why = share(pr, cam, p, 0, N)
        if s < 0.8 and not any(share(pr, cam, q, 0, N)[0] >= 0.8 for q in alts):
            out.append(f"the {p} (what the episode is about) is in the picture for only {int(s * 100)}% of the first 1.5 s ({why}); open on it")
    acts = [t for t in timeline if t["f0"] < N and t.get("verb") in GAG_VERBS | {"walk_to"} and t.get("actor") in pr["A"]]
    if not any(share(pr, cam, t["actor"], t["f0"], min(N, t["f1"]))[0] >= 0.7 for t in acts):
        out.append("nobody does anything physical in the first 1.5 s; open with a character moving with the prop (a grab, a walk, a chase)")
    return out


def line_prop_errors(pr: dict, cam: dict, ep: dict, prop_words: dict) -> list[str]:
    """a character who talks about a prop must have it in the picture (judge: 'the intruder is never visible while they argue about it')"""
    out = []
    for x in pr["fx"]:
        if x["k"] != "say" or x.get("a") not in pr["A"]:
            continue
        text = f" {re.sub(r'[^a-z ]', ' ', str(x.get('text') or x.get('line') or '').lower())} "
        for p, words in prop_words.items():
            if p not in pr["P"] or not any(f" {w} " in text for w in words):
                continue
            if pr["P"][p]["st"][min(pr["frames"] - 1, x["f0"])] == 9:
                continue                     # already eaten: talking about it is fine
            s, why = share(pr, cam, p, x["f0"], x["f1"])
            if s < 0.5:
                out.append(f"{x['a']} at {x['f0'] / FPS:.1f}s talks about the {p} but it is not in the picture ({int(s * 100)}%; {why}); "
                           "frame it with the speaker or change the line")
    return out


def _inside(sx: float, sy: float, r: float, VW: int, VH: int) -> float:
    fx = max(0.0, min(sx + r, VW) - max(sx - r, 0)) / (2 * r)
    fy = max(0.0, min(sy + r, VH) - max(sy - r, 0)) / (2 * r)
    return fx * fy


EDGE_RUN, OVER_RUN = 12, 18    # frames: a face half out of the picture for 0.4 s, two faces on top of each other for 0.6 s
MOVING_PX = 5                 # screen px per frame: a face moving this fast is passing through, not parked


def face_errors(pr: dict, cam: dict, VW: int = 1080, VH: int = 1920) -> list[str]:
    """broken pictures a viewer notices (sprint 2026-12-17, splashback/fetchtrick: the dog's head hidden behind the cat
    for four lines, a face half out of the frame): a big face 15-85% inside the picture, or one face on top of another"""
    N, ids = pr["frames"], list(pr["A"])
    stop = [False] * N
    for o in pr.get("ov") or []:
        if o["k"] in ("cut", "card", "name"):
            for f in range(max(0, o["f0"]), min(N, o["f1"])):
                stop[f] = True
    for b in pr.get("bgs") or []:
        for f in range(max(0, b["f0"]), min(N, b["f1"])):
            stop[f] = True
    out, run, last = [], {}, {}
    for f in range(N):
        if stop[f]:
            run.clear()
            last = {}
            continue
        z = cam["z"][f]
        scr = {}
        for i in ids:
            if pr["A"][i]["z"][f] < 0:   # hiding behind a prop: the prop covers that face on purpose
                continue
            x, y, R = head(pr, i, f)
            scr[i] = (x, y, R, VW / 2 + (x - cam["x"][f]) * z, VH / 2 + (y - cam["y"][f]) * z, R * z)
        now = set()
        for i, (x, y, R, sx, sy, r) in scr.items():
            q = _inside(sx, sy, r, VW, VH)
            # a face sliding through the edge in a pan or a walk-in reads as motion; a face parked half out does not
            moving = i in last and abs(sx - last[i][0]) + abs(sy - last[i][1]) > MOVING_PX
            if r > VW * 0.05 and 0.15 < q < 0.85 and not moving:
                now.add(("edge", i))
        last = {i: (v[3], v[4]) for i, v in scr.items()}
        for a in scr:
            for b in scr:
                if a < b:
                    xa, ya, Ra, sxa, sya, ra = scr[a]
                    xb, yb, Rb, sxb, syb, rb = scr[b]
                    if (_inside(sxa, sya, ra, VW, VH) > 0.5 and _inside(sxb, syb, rb, VW, VH) > 0.5 and max(ra, rb) > VW * 0.05
                            and ((xa - xb) ** 2 + (ya - yb) ** 2) ** 0.5 < 0.6 * (Ra + Rb)):
                        now.add(("over", a, b))
        for k in list(run):
            if k not in now:
                run.pop(k)
        for k in now:
            run[k] = run.get(k, 0) + 1
            if run[k] == (EDGE_RUN if k[0] == "edge" else OVER_RUN):
                t = (f - run[k] + 1) / FPS
                out.append(f"{t:.1f}s: {k[1]}'s face is cut by the frame edge" if k[0] == "edge" else
                           f"{t:.1f}s: {k[1]}'s and {k[2]}'s faces overlap (one hides the other); stand them further apart")
    return out


def frame_errors(res: dict, ep: dict, prop_words: dict | None = None) -> list[str]:
    """everything above on a directed, compiled episode (engine.compile_episode); [] when it reads"""
    pr = res["props"]
    cam = pr.get("cam_v") or pr["cam"]
    tl = res.get("timeline") or []
    return (first_second_errors(pr, cam, tl, ep) + event_errors(pr, cam, tl, ep)
            + (line_prop_errors(pr, cam, ep, prop_words) if prop_words else []) + face_errors(pr, cam))


# ------------------------------------------------------------------------------------------------ the script itself
def script_errors(ep: dict, S: dict) -> list[str]:
    """clarity rules a beat sheet must keep before anything is compiled"""
    acts = [a for b in ep.get("beats", []) if isinstance(b, dict) for a in b.get("actions", []) if isinstance(a, dict)]
    e = []
    lines = [a for a in acts if a.get("line")]
    if len(lines) > MAX_LINES:
        e.append(f"{len(lines)} spoken lines; at most {MAX_LINES}: cut the ones that explain, keep the ones the pictures pay off")
    last: dict[str, str] = {}
    for a in acts:
        n = a.get("actor")
        if a.get("line") and (last.get(n) == "sleepy" and a.get("expr") in (None, "sleepy")):
            e.append(f"{n} talks in his sleep ({a['line']!r}): a sleeper's words are not understood; wake him first (a shocked react) or cut the line")
        elif a.get("line") and SLEEP_WORDS.search(a["line"]):
            e.append(f"{a['line']!r} is about sleep or dreams, which the picture cannot show; change the line")
        if n and a.get("expr"):
            last[n] = a["expr"]
        if a.get("word") and a.get("verb") not in GAG_VERBS:
            e.append(f"comic word {a['word']!r} sits on a {a.get('verb')}; a comic word belongs on something that physically happens "
                     f"({', '.join(sorted(GAG_VERBS))})")
        if a.get("verb") in GAG_VERBS:
            for k in ("cut", "card", "freeze"):
                if a.get(k):
                    e.append(f"a {k} on {n}'s {a['verb']} hides the key action; put it on a line before or after")
        for k in ("cut", "freeze", "card"):    # a caption names nothing the picture does not show (judge: "this poster", "the cape")
            txt = str(a.get(k) or "").partition("|")
            spec, cap = (txt[0], txt[2]) if txt[2] else ("", txt[0])
            named = named_prop(cap, PROP_WORDS)
            if named and named not in spec and k != "freeze":
                e.append(f"the {k} text {a[k]!r} names the {named}, which that picture does not show; name only what is drawn")
    # owner 2026-12-17: something surprising in the first 1.5 s on every channel. The film opens mid-action: the first entry
    # moves (a take, throw, chase...), the first beat has no name card, cutaway or time card, and a line comes in the first three
    if acts and acts[0].get("verb") not in GAG_VERBS | {"walk_to", "fly_to"}:
        e.append(f"the film opens on a {acts[0].get('verb')}; the first action must be movement already in progress "
                 "(a grab, throw, chase, splash...) with both leads in the picture")
    if any(a.get(k) for a in acts[:2] for k in ("freeze", "card", "cut")):   # a card on the 3rd action shows after its line, ~3 s
        e.append("a name card, time card or cutaway on the first two actions stalls the opening; put it after the first exchange")
    if not any(a.get("line") for a in acts[:3]):
        e.append("nobody speaks in the first three actions; the opening line must start right away")
    if not any(a.get("verb") in GAG_VERBS for a in acts[-4:]):
        e.append("the ending is only talk: one of the last four actions must be the punchline ACTED (a grab, a throw, a slip, a hat on a head...)")
    props = Counter(re.sub(r"_\d+$", "", a["prop"]) for a in acts if a.get("verb") in GAG_VERBS and a.get("prop"))   # bald_cap_2 is a bald_cap
    if len(props) > 2:
        e.append(f"{len(props)} different props are handled ({', '.join(props)}); one gag chain: at most 2 props, one of them the main one")
    return e
