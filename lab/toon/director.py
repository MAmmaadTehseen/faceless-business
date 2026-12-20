"""lab/toon/director.py: the director (owner 2026-12-13: "work hard on the direction and effects, it should be entertaining").

engine.py decides WHAT happens; this pass decides how it is SHOWN. It runs on the compiled episode:
  time    freeze frames (character intros), time cards, hit-stops on impacts, slow motion - a map from output frame to
          story frame that every track, cue and effect goes through
  shots   close-up / eyes / medium / two-shot per action, with push-in, crash zoom, whip pan or a tilt, cut on the action
  colour  a drawn background behind a solo close-up (burst, red, chill, spot, dream, speed), like a cartoon cut-in
  comedy  comic words, letterbox bars for a stand-off, the iris on the last joke, dust, tears, hearts, glints

An action may carry directions; without them the defaults below apply:
  "dir":    space separated words from TOKENS, e.g. "close crash red"
  "word":   a comic word at the moment of impact ("YOINK!")
  "card":   a time card shown before the action ("3 SECONDS LATER")
  "freeze": "NAME|one funny line" - freeze frame that introduces the character
  "cut":    "scene|caption" - B-roll after the action: a drawn cutaway (SCENES) the narrator reads out
The narrator also reads the name cards and the time cards.
"""
from __future__ import annotations

import math

FPS = 30
NARRATOR = "narrator"
# motion/src/lab/toon/cutaway.tsx. "series": a scene drawn for one series only; "sub": what it is about (scene:subject)
SCENES: dict[str, dict] = {
    "glory": {"sub": ("prop",), "use": "glory:<prop>", "what": "any prop filmed like a luxury advert, on a pedestal with sparkles"},
    "mind": {"sub": ("actor", "prop"), "use": "mind:<character>:<prop>", "what": "inside a character's thoughts: nothing but that prop, dozens of them"},
    "wanted": {"sub": ("actor",), "use": "wanted:<character>", "what": "an old WANTED poster of the character (the caption names the crime or a ridiculous reward)"},
    "hero": {"sub": ("actor",), "use": "hero:<character>", "what": "the character as they see themselves: a superhero poster with a cape on a rooftop"},
    "news": {"sub": ("actor",), "use": "news:<character>", "what": "a BREAKING NEWS broadcast about the character, filmed as if it were a national emergency"},
    "monster": {"series": "pets", "use": "monster", "what": "the vacuum cleaner as a giant monster with teeth (only if the vacuum is in the story)"},
    "brain": {"series": "pets", "use": "brain", "what": "inside Biscuit's head: one tiny sleeping brain cell"},
    "album": {"series": "pets", "use": "album", "what": "Grandpa's photo album: Pepper stamped BLAMED in every picture"},
    "hats": {"series": "leomia", "use": "hats", "what": "Rex's museum of hats he took from other people"},
}


def scene_error(spec: str, S: dict | None) -> str | None:
    name, *sub = spec.split(":")
    d = SCENES.get(name)
    if not d:
        return f"unknown cutaway scene {name!r}; use {[x['use'] for x in SCENES.values()]}"
    if not S:
        return None
    if d.get("series") not in (None, S["key"]):
        return f"cutaway {name!r} does not exist in this series; use {[x['use'] for x in SCENES.values() if x.get('series') in (None, S['key'])]}"
    need = d.get("sub", ())
    if len(sub) != len(need) or any(x not in S["cast" if k == "actor" else "props"] for x, k in zip(sub, need)):
        return f"cutaway must be written {d['use']!r} with names from this series, got {spec!r}"
    return None
SHOTS = {"eyes", "close", "medium", "two", "wide", "follow"}
MOVES = {"push", "pull", "crash", "whip", "tilt"}
BGS = {"burst", "red", "chill", "spot", "dream", "speed"}
EXTRA = {"flash", "bars", "slow", "hit", "iris", "hush", "plain", "shake", "prop"}   # prop: the shot is of the action's prop
TOKENS = SHOTS | MOVES | BGS | EXTRA
HEAD_R = {"kid": 0.19, "adult": 0.128, "dog": 0.2, "cat": 0.19}
# the face as drawn around the HEAD_R point: (radius x HEAD_R, shift forward x HEAD_R). Measured on the 12-17 sheets:
# the dog's ears and muzzle reach ~1.4 R either side of its head point, the cat's muzzle and whiskers sit forward, a kid's
# beanie and hair add a quarter (Mia's face was cut by the frame edge at 14.7 s while its HEAD_R circle was inside)
FACE = {"dog": (1.4, 0.0), "cat": (1.3, 0.15), "kid": (1.25, 0.0), "adult": (1.2, 0.0)}
SMOOTH = {"x", "y", "r", "sx", "sy", "ph", "lx", "ly", "s"}
BURST = {"happy": "#FFC93C", "smug": "#9B5DE5", "determined": "#2EC4B6", "shocked": "#FF8C42"}
SLIP_WORDS = ["SPLAT!", "BONK!", "WHAM!"]


def check(a: dict, S: dict | None = None) -> str | None:
    """a validation message for an action's directions, or None"""
    for k in ("word", "card"):
        if k in a and (not isinstance(a[k], str) or not 0 < len(a[k]) <= 28):
            return f"{k} must be a text of 1-28 characters"
    if "freeze" in a and (not isinstance(a["freeze"], str) or len(a["freeze"]) > 60):
        return 'freeze must look like "NAME|one funny line" (60 characters at most)'
    if "cut" in a:
        spec, _, cap = str(a["cut"]).partition("|")
        if not 0 < len(cap.strip()) <= 60:
            return 'cut must look like "scene|caption" (caption 1-60 characters)'
        bad = scene_error(spec.strip(), S)
        if bad:
            return bad
    bad = [t for t in str(a.get("dir", "")).split() if t not in TOKENS]
    return f"unknown direction {bad}; use {sorted(TOKENS)}" if bad else None


def narration(a: dict) -> list[str]:
    """what the narrator says for this action, in order"""
    out = [a["card"].strip(". ").capitalize() + "."] if a.get("card") else []
    if a.get("freeze"):
        name, _, tag = a["freeze"].partition("|")
        out.append(f"{name.strip().title()}. {tag.strip()}")
    if a.get("cut"):
        out.append(a["cut"].partition("|")[2].strip())
    return out


def _auto(a: dict, n: int) -> str:
    """the default direction of an action the writer left undirected"""
    v, e = a.get("verb"), a.get("expr")
    if v == "react":
        if e == "shocked":
            return "close crash burst"
        if e == "angry":
            return "close tilt red"
        if a.get("line"):
            return ("close push", "medium push", "two")[n % 3]
        return "close push" if n % 2 else "follow"
    if v == "slip":
        return "follow hit flash"
    if v == "prop_break":
        return "follow hit flash"
    return "follow"


def speaker_shots(shots: list[dict], says: list, A: dict, N: int, W: int) -> list[dict]:
    """Whoever speaks is on screen (judge 2026-12-14: lines played over the wrong character read as theirs).
    A line whose covering shot frames someone else gets its own shot: the speaker with the nearest listener."""
    out = list(shots)
    for f0, f1, who in says:
        if who not in A:
            continue               # the narrator is a voice, not a body
        f0, f1 = max(0, f0), min(N, f1 + 6)
        if f1 - f0 < 6:
            continue
        bad = 0
        for f in range(f0, f1, 2):  # every frame of the line, not just its first (a cut inside a line hid speakers)
            cover = None
            for s in out:          # the last shot listed wins a frame, as in camera()
                if s["f0"] <= f < s["f1"]:
                    cover = s
            if cover is None or not (cover["type"] == "name" or who in (cover["who"], cover.get("near"))):
                bad += 2           # a wide or base shot is not enough: the Short is a narrow vertical crop
        if bad < 6:
            continue
        others = sorted((abs(A[b]["x"][f0] - A[who]["x"][f0]), b) for b in A if b != who and 0 <= A[b]["x"][f0] <= W)
        near = others[0][1] if others and others[0][0] < 620 else None
        out.append({"f0": f0, "f1": f1, "type": "two" if near else "medium", "who": who, "near": near, "k": set(), "solo": False})
    return out


def direct(res: dict, S: dict) -> dict:
    import clarity
    pr = res["props"]
    A0, P0, N0 = pr["A"], pr["P"], pr["frames"]
    acts = res.pop("acts")
    cast = {c["id"]: c for c in pr["cast"]}
    W, H = pr["width"], pr["height"]
    import engine
    said = lambda text: engine.line_seconds(NARRATOR, text)   # noqa: E731
    plan, n_line, n_slip, prev_bg, bg_used = [], 0, 0, False, 0.0
    story_s = max((t1 for _, _, t1 in acts), default=0.0)
    for a, t0, t1 in acts:
        a = dict(a)
        toks = set((a["dir"] if a.get("dir") else _auto(a, n_line)).split())
        # a line about a prop is said WITH the prop in the picture (judge 2026-12-15/16: "the newspaper is never visible while
        # they argue about it", "Supplies. Also this hat ... no hat is ever shown"): no solo backdrop, a two-shot of the speaker and it
        about = clarity.named_prop(a.get("line") or "", P0) if a.get("line") and a.get("actor") else None
        if about and P0[about]["st"][min(N0 - 1, int(t0 * FPS))] == 9:
            about = None   # already eaten: a line about it needs nothing in the picture
        if about:
            toks = (toks - BGS - SHOTS) | {"two"}
        # judge 2026-12-15 (distract, goodhuman): fetches, sneaks and grabs played over abstract cutaway backgrounds, so
        # "the key action cannot be read". A cutaway is only for one face reacting: never on a physical action, never on
        # a two-shot (the relationship needs the set), never two in a row, never in the first 2 s (the opening shows
        # the place and who is there) and at most a fifth of the story (old fixtures spent half of it in cutaways).
        if toks & BGS:
            if a["verb"] != "react" or "two" in toks or prev_bg or t0 < 2.0 or bg_used + (t1 - t0) > 0.2 * story_s:
                toks -= BGS
            else:
                bg_used += t1 - t0
        prev_bg = bool(toks & BGS)
        n_line += a["verb"] == "react"
        who = a["prop"] if "prop" in toks and a.get("prop") else a.get("actor") or a.get("target") or a.get("prop")
        hit = None
        if a["verb"] == "slip":
            hit = t0 + 0.3
            a.setdefault("word", SLIP_WORDS[n_slip % 3])
            n_slip += 1
        elif a["verb"] == "prop_break":
            hit = t0 + 0.45
            a.setdefault("word", "CRASH!")
        elif a["verb"] == "grab":    # the snatch ends the action, after any walk or hop to the prop (engine v_grab)
            hit = t1 - 0.35
        elif a["verb"] == "wear":    # the hat lands at the end, after any walk to the wearer (engine v_wear)
            hit = t1 - (0.3 if a.get("prop") == "cookie_jar" else 0.25)
        plan.append({"a": a, "t0": t0, "t1": t1, "k": toks, "who": who, "hit": hit, "about": about})

    for i, p in enumerate(plan):   # who a line is said to: the next other speaker, else the last one
        if p["a"].get("line") and p["who"]:
            nxt = [q["who"] for q in plan[i + 1:] if q["a"].get("line") and q["who"] not in (None, p["who"])]
            prv = [q["who"] for q in plan[:i] if q["a"].get("line") and q["who"] not in (None, p["who"])]
            p["listener"] = (nxt or prv[::-1] or [None])[0]
            # said to whoever it names, else to whoever just did something to the speaker (sample 2026-12-17, ballhog:
            # "Stop liking me." after the dog jumped at Rex was framed with Leo, the dog it was said to out of the picture)
            low = " " + "".join(ch if ch.isalnum() else " " for ch in p["a"]["line"].lower()) + " "
            named = [c for c in cast if c != p["who"] and f" {c} " in low]
            q = plan[i - 1] if i else None
            if named:
                p["listener"] = named[0]
            elif q and not q["a"].get("line") and q["who"] in cast and q["who"] != p["who"] and q["a"].get("verb") in clarity.GAG_VERBS:
                p["listener"] = q["who"]
            # "It suits you." is said to the one the speaker just put the hat on, not to whoever spoke last (houserules
            # 2026-12-19: the last joke was framed with Grandpa, too far away to read the faces)
            hatted = next((r["a"].get("on") for r in plan[max(0, i - 4):i][::-1] if r["a"].get("verb") == "wear" and r["who"] == p["who"]), None)
            if not named and " you " in low and hatted in cast and hatted != p["who"]:
                p["listener"] = hatted

    # ---------------------------------------------------------------- time
    ins: dict[int, list] = {}      # story frame -> [(frames, kind, payload)] held before it
    rate = [1.0] * N0
    for p in plan:
        a, f0, f1 = p["a"], int(p["t0"] * FPS), int(p["t1"] * FPS)
        if a.get("card"):
            ins.setdefault(min(N0 - 1, max(0, f0)), []).append((max(38, int((said(narration(a)[0]) + 0.5) * FPS)), "card", p))
        if a.get("freeze"):
            at = f1 - 2 if a.get("line") else min(f1 - 2, f0 + 14)
            ins.setdefault(min(N0 - 1, max(0, at)), []).append((max(42, int((said(narration({"freeze": a["freeze"]})[0]) + 0.3) * FPS)), "freeze", p))
        if a.get("cut"):
            ins.setdefault(min(N0 - 1, f1), []).append((max(52, int((said(narration({"cut": a["cut"]})[0]) + 0.6) * FPS)), "cut", p))
        if "hit" in p["k"] and p["hit"]:
            ins.setdefault(min(N0 - 1, int(p["hit"] * FPS) + 1), []).append((6, "hit", p))
        if "slow" in p["k"] and not a.get("line"):
            for f in range(f0, min(N0, f1, f0 + 34)):   # a taste of slow motion, then back to speed
                rate[f] = 0.6
    # pace (owner 2026-12-14 "fix the slow parts"): nobody waits for a walk. Errands scurry, a daze is short; acting,
    # speech and directed slow motion keep their own time
    FAST = {"walk_to": 1.8, "hide": 2.2, "wear": 2.0, "grab": 1.9, "place": 1.8, "chase": 1.45, "jump": 1.3, "slip": 1.9, "eat": 1.2, "toggle": 1.2}
    quick = [0.0] * N0
    for p in plan:
        v, f0, f1 = p["a"]["verb"], int(p["t0"] * FPS), min(N0, int(p["t1"] * FPS))
        if v == "react" and p["a"].get("expr") == "sleepy" and not p["a"].get("line"):
            continue               # a sleeper in the background never holds the others back
        for f in range(f0, f1):
            x = 1.0 if "slow" in p["k"] or (v == "wear" and p["a"].get("prop") == "cookie_jar" and f >= f1 - int(1.3 * FPS)) or (v == "slip" and f < f0 + 30) else FAST.get(v, 1.0)   # the fall itself plays in full
            quick[f] = min(quick[f] or x, x)
    for f in range(N0):
        if rate[f] == 1.0 and quick[f] > 1.0:
            rate[f] = quick[f]
    says0 = sorted((x["f0"], x["f1"]) for x in pr["fx"] if x["k"] == "say")
    for f0, f1 in says0:           # speech always runs at normal speed and is never interrupted
        for f in range(max(0, f0), min(N0, f1 + 1)):
            rate[f] = 1.0
    # a card, cutaway or freeze never lands inside a line. Repeat until none does: a hold pushed past one line can land
    # in the next one when lines run back to back (judge 2026-12-15: "Pepper's lines play over the scrapbook card")
    for _ in range(len(says0) + 1):
        moved = False
        for f0, f1 in says0:
            for f in [f for f in ins if f0 <= f <= f1 and f1 + 1 < N0]:
                ins.setdefault(f1 + 1, []).extend(ins.pop(f))
                moved = True
        if not moved:
            break
    src: list[float] = []
    first = [0] * (N0 + 1)
    held: list[tuple[int, int, str, dict]] = []
    s = 0.0
    done = -1
    while s < N0:
        f = int(s)
        if f != done:
            for k in range(done + 1, f + 1):
                for frames, kind, p in ins.get(k, []):
                    held.append((len(src), len(src) + frames, kind, p))
                    src += [float(k)] * frames
                first[k] = len(src)
            done = f
        src.append(s)
        s += rate[f]
    for k in range(done + 1, N0 + 1):
        first[k] = len(src)
    tail = 26                      # a breath on the last joke for the iris
    src += [float(N0 - 1)] * tail
    N = len(src)
    out = lambda f: first[max(0, min(N0, int(f)))]   # noqa: E731
    ot = lambda t: out(t * FPS) / FPS                # noqa: E731

    def warp(tr: dict) -> dict:
        new = {}
        for k, v in tr.items():
            if len(v) != N0:
                new[k] = v
            elif k in SMOOTH:
                new[k] = [round(v[int(x)] + (v[min(N0 - 1, int(x) + 1)] - v[int(x)]) * (x % 1), 3) if abs(v[min(N0 - 1, int(x) + 1)] - v[int(x)]) < 200
                          else v[int(x)] for x in src]
            else:
                new[k] = [v[int(x)] for x in src]
        return new
    A = {k: warp(v) for k, v in A0.items()}
    P = {k: warp(v) for k, v in P0.items()}
    fx = []
    for x in pr["fx"]:
        f0 = out(x["f0"])
        fx.append({**x, "f0": f0, "f1": f0 + x["f1"] - x["f0"] if x["k"] == "say" else max(f0 + 1, out(x["f1"]))})
    cues = [{**c, "t": round(ot(c["t"]), 3)} for c in res["cues"]]
    says = [(x["f0"], x["f1"], x["a"]) for x in fx if x["k"] == "say"]
    # every action in output frames, for clarity.py: who did what to whom, and when (the key events are found in the tracks)
    timeline = [{**{k: p["a"][k] for k in ("verb", "actor", "prop", "at", "on", "target", "by", "behind", "to", "word", "line", "expr")
                    if k in p["a"]}, "f0": out(p["t0"] * FPS), "f1": out(p["t1"] * FPS)} for p in plan]

    # ---------------------------------------------------------------- effects on the characters
    for a, tr in A.items():
        h = cast[a]["h"]
        for f in range(0, N, 4):
            if src[f] != src[max(0, f - 1)] and pr["poses"][tr["pose"][f]] == "run" and tr["gy"][f] >= 0 and abs(tr["y"][f] - tr["gy"][f]) < 12:
                fx.append({"k": "puff", "f0": f, "f1": f + 15, "x": round(tr["x"][f] - tr["fc"][f] * h * 0.25, 1), "y": tr["y"][f], "a": None})
    ov: list[dict] = []
    bgs: list[dict] = []
    shots: list[dict] = []
    impacts: list[tuple] = []   # (hit frame, doer, the one it happens to)
    mutes: list[list[float]] = []
    cue = lambda t, k, **kw: cues.append({"t": round(max(0.0, t), 3), "kind": k, **kw})   # noqa: E731
    vo = lambda t, text: cue(t, "say", actor=NARRATOR, line=text, dur=said(text))   # noqa: E731
    # who hides behind what, frame by frame: the gag IS the hider next to the prop (judge 2026-12-16: "Dad hides
    # behind ONE sunflower" was shown as Dad on a spotlight backdrop and Dad by a tree; the flower never in the picture)
    hiding: list[dict] = [{} for _ in range(N)]
    for p in plan:
        a, who = p["a"], p["who"]
        if a.get("verb") == "hide" and who in A and a.get("behind") in P:
            seen = False
            for f in range(max(0, out(p["t0"] * FPS)), N):
                if A[who]["z"][f] < 0:
                    seen = True
                    hiding[f][who] = a["behind"]
                elif seen:
                    break
    for p in plan:
        a, k, who = p["a"], p["k"], p["who"]
        f0, f1 = out(p["t0"] * FPS), out(p["t1"] * FPS)
        if "slow" in k:
            f1 = min(f1, f0 + 58)
        sp = next((x for x in says if x[2] == who and f0 - 2 <= x[0] <= f1), None) if a.get("line") else None
        if sp:
            f1 = max(sp[1] + 4, f1)
        e = a.get("expr")
        real = who in A or who in P
        kind = next((t for t in ("eyes", "close", "medium", "two", "wide") if t in k), None)
        bg = next((t for t in BGS if t in k), None)
        if bg and any(who in hiding[f] for f in range(max(0, f0), min(N, f1))):
            bg = None            # a solo backdrop would wipe out the hiding place
        if kind and real and f1 - f0 >= 12:
            near, also = None, []   # a 'two' on a prop (prop_break) has no 'also': it crashed with UnboundLocalError
            if kind == "two" and who in A:
                others = sorted((abs(A[b]["x"][f0] - A[who]["x"][f0]), b) for b in A if b != who and 0 <= A[b]["x"][f0] <= W)
                near = others[0][1] if others and others[0][0] < 620 else None
                # the one spoken TO, not whoever stands closest (sprint 2026-12-17, distract: "You distract" was framed with
                # Grandpa on the sofa, the dog it was said to stayed out of the picture)
                lis = p.get("listener")
                if lis in A and lis != who and 0 <= A[lis]["x"][f0] <= W and abs(A[lis]["x"][f0] - A[who]["x"][f0]) < 620:
                    near = lis
                if p.get("about") in P:
                    if near in A and near != who:
                        also = [near]          # "Waffles. Cupcake.": the cupcake AND the dog it is said to
                    near = p["about"]
            shots.append({"f0": f0, "f1": f1, "type": kind, "who": who, "near": near, "k": k, "solo": bg is not None,
                          **({"also": also} if kind == "two" and also else {})})
            if bg:
                bgs.append({"f0": f0, "f1": f1, "k": bg, "c": BURST.get(e, "#FFC93C"), "who": who, "bare": kind == "eyes"})
            if "crash" in k:
                cue(f0 / FPS, "zoom_hit")
            if "whip" in k:
                cue(f0 / FPS - 0.05, "whoosh")
                ov.append({"k": "whip", "f0": f0, "f1": f0 + 7})
            if bg == "red":
                cue(f0 / FPS, "stab")
            if bg == "chill":
                cue(f0 / FPS, "dun_dun")
        if not kind and who in A and a["verb"] in ("walk_to", "chase", "hide", "wear", "grab") and f1 - f0 > 40:
            # a long errand gets a cut: the chased one's face first, otherwise the walker on the way
            chase = a["verb"] == "chase"
            lead = a["target"] if chase else who
            c0, c1 = (f0, f0 + int((f1 - f0) * 0.45)) if chase else (f0 + (f1 - f0) // 2, f1)
            if all(60 < A[lead]["x"][f] < W - 60 for f in range(c0, min(N, c1))):
                shots.append({"f0": c0, "f1": c1, "type": "medium", "who": lead, "near": None, "k": set(), "solo": False})
        # no letterbox bars (judge 2026-12-16): on a phone they read as a broken black frame
        if "hush" in k:            # the music stops for an awkward beat
            mutes.append([f0 / FPS, f1 / FPS])
        hit = out(p["hit"] * FPS + 1) if p["hit"] else f0
        if "flash" in k:
            ov.append({"k": "flash", "f0": hit, "f1": hit + 4})
        if a.get("word") and real:
            also, focus = [], who
            pp = a.get("prop") or a.get("behind")
            if pp in P and 0 <= hit < N and a["verb"] in ("toggle", "prop_break", "throw", "place", "hide"):
                also.append(pp)   # the hose, not only the hand on the tap: and whoever it soaks
                hit_by = sorted((abs(A[b]["x"][hit] - P[pp]["x"][hit]), b) for b in A if b != who)
                also += [b for d, b in hit_by if d < 300][:1]
                focus = next((b for b in also if b in A), who)
            elif a["verb"] == "slip" and who in A and 0 <= hit < N:
                # judge 2026-12-17: "Leo is suddenly flat ... nothing shows who hit whom": the fall is framed with its cause,
                # the prop on the floor next to the faller and whoever threw, chased or bumped him
                near_p = sorted((abs(P[q]["x"][hit] - A[who]["x"][hit]), q) for q in P if P[q]["x"][hit] is not None)
                also += [q for d, q in near_p if d < 260][:1]
                near_a = sorted((abs(A[b]["x"][hit] - A[who]["x"][hit]), b) for b in A if b != who)
                also += [b for d, b in near_a if d < 380][:1]
            if a["verb"] in ("react", "walk_to") and who in A:   # a word on a take or a walk: whoever it is about (events cover the rest)
                impacts.append((max(0, hit - 18), min(N, hit + 24), who, []))
            ov.append({"k": "word", "f0": hit, "f1": hit + 26, "text": a["word"], "who": who, "also": also, "focus": focus,
                       "c": "#FF5A4E" if a["verb"] in ("slip", "prop_break") else "#FFD23F"})
            if a["verb"] == "grab":
                cue(hit / FPS, "boing")
        if who in A and e == "sad":
            fx.append({"k": "tears", "f0": f0 + 4, "f1": f1, "x": 0, "y": 0, "a": who})
        if who in A and e == "smug":
            fx.append({"k": "glint", "f0": f0 + 8, "f1": f0 + 26, "x": 0, "y": 0, "a": who})
        if who in A and bg == "dream":
            fx.append({"k": "hearts", "f0": f0, "f1": f1 + 12, "x": 0, "y": 0, "a": who})
    for f0, f1, kind, p in held:
        if kind == "card":
            ov.append({"k": "card", "f0": f0, "f1": f1, "text": p["a"]["card"]})
            cue(f0 / FPS, "whoosh")
            cue(f0 / FPS + 0.3, "ding")
            vo(f0 / FPS + 0.25, narration({"card": p["a"]["card"]})[0])
            mutes.append([f0 / FPS, f1 / FPS])
        elif kind == "freeze":
            name, _, tag = p["a"]["freeze"].partition("|")
            ov.append({"k": "name", "f0": f0, "f1": f1, "text": name.strip(), "tag": tag.strip(), "who": p["who"]})
            ov.append({"k": "flash", "f0": f0, "f1": f0 + 4})
            bgs.append({"f0": f0, "f1": f1, "k": "burst", "c": "#FFC93C" if sum(map(ord, name)) % 2 else "#2EC4B6", "who": p["who"]})
            shots.append({"f0": f0, "f1": f1, "type": "name", "who": p["who"], "near": None, "k": {"push"}, "solo": True})
            cue(f0 / FPS, "record_scratch")
            vo(f0 / FPS + 0.3, narration({"freeze": p["a"]["freeze"]})[0])
            mutes.append([f0 / FPS, f1 / FPS])
        elif kind == "cut":
            scene, _, cap = p["a"]["cut"].partition("|")
            scene, *sub = scene.strip().split(":")
            o = {"k": "cut", "f0": f0, "f1": f1, "text": cap.strip(), "who": scene}
            for x, kind_ in zip(sub, SCENES[scene].get("sub", ())):
                if kind_ == "actor":
                    c = S["cast"][x]
                    o["star"] = {"name": x, "rig": c["rig"], "col": c["colors"], "h": c["h"]}
                else:
                    o["prop"] = {"kind": x, "h": S["props"][x]["h"], "w": S["props"][x]["w"]}
            ov.append(o)
            cue(f0 / FPS, "whoosh")
            for dt, s in {"monster": [(0.15, "dun_dun"), (0.9, "crash")], "brain": [(0.2, "pop"), (0.6, "snore")], "glory": [(0.15, "twinkle"), (1.1, "twinkle")],
                          "hats": [(0.2, "ding"), (0.85, "boing")], "album": [(0.2, "click"), (0.65, "click"), (1.1, "click")],
                          "mind": [(0.15, "pop"), (0.5, "pop"), (0.85, "pop")], "wanted": [(0.15, "thud"), (0.9, "dun_dun")],
                          "hero": [(0.15, "whoosh"), (0.5, "twinkle")], "news": [(0.1, "stab"), (0.6, "ding")]}[scene]:
                cue(f0 / FPS + dt, s)
            vo(f0 / FPS + 0.3, cap.strip())
            mutes.append([f0 / FPS, f1 / FPS])
    last = next((p for p in reversed(plan) if p["who"] in A), None)
    if last:
        ov.append({"k": "iris", "f0": N - 40, "f1": N, "who": last["who"]})
        cue((N - 40) / FPS, "rimshot")
        end = max([s["f1"] for s in shots] + [0])
        if last["who"] in A and N - end > 20:     # the closing shot stays on whoever has the last joke
            # ... and keeps the one it is about (houserules 2026-12-18: "Nice hat." and the cat wearing the jar left the picture)
            fin = max(shots, key=lambda s: s["f1"], default=None)
            mate = fin["near"] if fin and fin["type"] == "two" and fin["who"] == last["who"] and fin["near"] in A else None
            # a slow push in: the last look ends tight on both faces, not on a wide frame (houserules 2026-12-19, judge 68)
            shots.append({"f0": max(end, N - 70), "f1": N, "type": "two" if mate else "medium", "who": last["who"], "near": mate, "k": {"push"} if mate else set(), "solo": False})
            if mate:
                ov[-1]["mate"] = mate
    # the eye must see the key action (judge 2026-12-14: "Leo is never shown eating the cone")
    for p in plan:
        a, who = p["a"], p["who"]
        if a["verb"] in ("eat", "grab") and who in A:
            f0 = out(p["t0"] * FPS)
            f1 = min(N, max(f0 + 30, out(p["t1"] * FPS)))
            if not any(s["f0"] <= f0 < s["f1"] and who in (s["who"], s["near"]) for s in shots):
                shots.append({"f0": f0, "f1": f1, "type": "medium", "who": who, "near": None, "k": set(), "solo": False})
    shots[:] = speaker_shots(shots, says, A, N, W)
    # the impact itself is on screen (sprint 2026-12-17, magicword: the POP of the cap landing on Leo was drawn over Rex's
    # solo "Wrong head!" cut-in, so the key action never showed): from just before the hit until 0.8 s after it, the doer
    # and the one it happens to hold the picture, and no drawn backdrop of the next line covers it
    # every key event (clarity.py: a prop changes hands, a throw, a slip, a break, a comic word) is framed with everyone it
    # needs: the taker, the prop and whoever had it; the prop in flight and where it lands (sprint 2026-12-17, onlylicked:
    # "the cupcake going from Rex to the dog is never shown"; sausage: "what crashed and why is not visible")
    wide = [False] * N    # frames of a key event: the camera may pull back to the whole stage so doer, prop and target all fit
    tmp = {"A": A, "P": P, "frames": N, "fx": fx, "cast": pr["cast"], "propList": pr.get("propList", []), "poses": pr["poses"]}
    follows: list = []    # (f0, f1, prop): the camera rides a thrown prop to its landing
    lead = [x for x in (S.get("hero"), next((r for r in S.get("rivals", []) if r in A), None)) if x in A]
    def spread_at(ids: list, f: int) -> float:
        xs = [A[i]["x"][f] if i in A else P[i]["x"][f] for i in ids if i in A or i in P]
        return max(xs) - min(xs) if xs else 0.0

    def who_of(e: dict, need: list) -> str:
        doer = timeline[e["i"]].get("actor") if 0 <= e.get("i", -1) < len(timeline) else None
        return next((i for i in need if i in A), doer if doer in A else need[0])   # a prop alone is never the subject (5x zoom on a cupcake)

    for e in clarity.key_events(tmp, timeline):
        need = [i for i in e["need"] if i in A or i in P]
        if not need:
            continue
        if e["f"] < 1.5 * FPS and not e.get("flight"):
            # the conflict in second one: the opening take shows both leads, not the hero alone (fetchtrick 12-17:
            # "the first keyframe doesn't clearly show Pepper")
            for x in lead:
                xs = [A[i]["x"][e["f"]] if i in A else P[i]["x"][e["f"]] for i in need + [x]]
                if x not in need and max(xs) - min(xs) <= W * 0.25:
                    need.append(x)
        if e.get("verb") in ("grab", "eat") and len(need) == 2 and need[1] in P:
            # a take off the floor: whoever left it there joins the shot when close enough to share it (live 2026-12-17,
            # fetchtrick: "pepper takes the sausage not shown: biscuit is not visible together with it")
            ids = [c["id"] for c in pr["cast"]]
            own = P[need[1]]["own"]
            last = next((ids[own[f]] for f in range(e["f"] - 1, max(-1, e["f"] - 120), -1) if 0 <= own[f] < len(ids)), None)
            put = next((t for t in timeline[:e.get("i", 0)][::-1] if t.get("prop") == need[1] and t.get("verb") in ("place", "throw")), None)
            # only someone standing right there, who put it down by hand: a wide that also holds the far-off owner or
            # the thrower drew everyone as specks (samples 50060704285: fetchtrick YOINK, ballhog catches)
            if last in A and last not in need and put and put.get("verb") == "place" and spread_at(need + [last], e["f"]) <= W * 0.2:
                need.append(last)
        f0, f1 = max(0, e["f"] - 18), min(N, e["f"] + 24)
        if e.get("verb") in ("grab", "eat", "throw") and 0 <= e.get("i", -1) < len(timeline):
            # the whole take is one held shot from the reach until 0.3 s after the prop changes hands: no cut to a
            # close-up of the taker alone in the middle of it (live 2026-12-17: four "X takes Y not shown" verdicts)
            f0 = max(0, min(f0, max(timeline[e["i"]]["f0"], e["f"] - 36)))
            f1 = min(N, max(f1, e["f"] + 9))
        if e.get("flight"):
            f0, f1 = max(0, min(f0, e["flight"][0] - 6)), min(N, max(f1, e["flight"][1] + 20))
        if e.get("flight") and not any(i in A for i in need):
            # a prop thrown to a spot (nobody hit): the camera hands over from the thrower to the prop and rides it to
            # where it lands. Holding thrower and landing spot in one frame pulled back to two specks (fetchtrick 12-17:
            # a ball thrown across the room was a 0.76x wide, "the throw cannot be seen")
            a, b = e["flight"]
            follows.append((min(N, a + 8), min(N, b + 14), need[0]))
            for f in range(max(0, a - 6), min(N, a + 8)):
                wide[f] = True
            continue
        who = who_of(e, need)
        rest = [i for i in need if i != who]
        impacts.append((f0, f1, who, rest))
        for f in range(f0, f1):
            wide[f] = True
    for p in plan:          # a line about a prop frames speaker and prop: wide enough for both
        if p.get("about") and p["a"].get("line"):
            for f in range(out(p["t0"] * FPS), min(N, out(p["t1"] * FPS) + 1)):
                wide[f] = True
    def spread(ids: list, f: int) -> float:
        xs = [A[i]["x"][f] if i in A else P[i]["x"][f] for i in ids if i in A or i in P]
        return max(xs) - min(xs) if xs else 0.0

    merged: list = []      # overlapping key moments are one shot holding everyone (auto1: the BONK react took the picture
    for f0, f1, who, rest in sorted(impacts, key=lambda x: x[0]):   # from the landing shot, the thrower vanished mid-throw)
        if merged and f0 < merged[-1][1]:
            m = merged[-1]
            keep = [x for x in [who, *rest] if x != m[2] and x not in m[3]]
            # everyone of both moments must fit for the whole merged shot, not only halfway (fetchtrick 12-17: the dog
            # put the sausage down at the edge of a shot already holding the ball he was about to run to)
            if max(spread([m[2], *m[3], *keep], f) for f in range(m[0], min(N, f1), 3)) <= W * 0.36:
                merged[-1] = (m[0], max(m[1], f1), m[2], m[3] + keep)
                continue
            # two moments far apart on the stage (fetchtrick 12-17: the dog grabs his ball at the gate while the cat eats
            # the sausage at the bench): one shot of both is a wide of two specks, so each gets its own shot, cut halfway
            cut_at = max(m[0] + 12, min(f0 + 18, (m[0] + 18 + f0 + 18) // 2))
            merged[-1] = (m[0], cut_at, m[2], m[3])
            merged.append((cut_at, f1, who, list(rest)))
        else:
            merged.append((f0, f1, who, list(rest)))
    for f0, f1, who, rest in merged:
        # a key moment hands over when someone outside it starts to speak, 0.4 s after the hit at the earliest (bee 2026-12-18: Mia's
        # "Rex. Don't move." opened on a wide of three specks because the YOINK! shot ran on)
        f1 = min([f1] + [max(g0, f1 - 11) for g0, g1, w in says if w not in (who, *rest) and f0 < g0 < f1])
        shots.append({"f0": f0, "f1": f1, "type": "two" if rest else "medium", "who": who, "near": rest[0] if rest else None,
                      "also": rest[1:], "k": set(), "solo": False})
        for b in bgs:
            if b["f0"] < f1 and f0 < b["f1"]:
                if b["f0"] >= f0:
                    b["f0"] = f1
                else:
                    b["f1"] = f0
        bgs[:] = [b for b in bgs if b["f1"] - b["f0"] >= 12]
    for f0, f1, p in follows:      # appended last: the ride wins its frames over the thrower's shot
        # but it ends where the next take of that prop begins: the catch is framed with its taker (ballhog: the ride on
        # the landed ball ran on while Waffles grabbed it and carried it off the edge)
        f1 = min([f1] + [m[0] for m in merged if f0 + 6 < m[0] < f1 and p in (m[2], *m[3])])
        shots.append({"f0": f0, "f1": f1, "type": "prop", "who": p, "near": None, "k": set(), "solo": False})
        for b in bgs:
            if b["f0"] < f1 and f0 < b["f1"]:
                if b["f0"] >= f0:
                    b["f0"] = f1
                else:
                    b["f1"] = f0
        bgs[:] = [b for b in bgs if b["f1"] - b["f0"] >= 12]
    # an extreme eyes close-up hides the mouth: during the character's own line it becomes a close-up (sprint 2026-12-16:
    # bucketdog, onlylicked and distract each had a line spoken over the speaker's own eyes shot)
    for b in bgs:
        if b.get("bare") and any(w == b["who"] and f0 < b["f1"] and b["f0"] < f1 for f0, f1, w in says):
            b["bare"] = False
            for s in shots:
                if s["type"] == "eyes" and s["who"] == b["who"] and s["f0"] < b["f1"] and b["f0"] < s["f1"]:
                    s["type"] = "close"
    words = sorted((o for o in ov if o["k"] == "word"), key=lambda o: o["f0"])
    for o, nxt in zip(words, words[1:]):   # never two comic words on screen at once
        o["f1"] = max(o["f0"] + 6, min(o["f1"], nxt["f0"]))
        if nxt["f0"] - o["f0"] < 10:       # 'YOINK!' for a fifth of a second before 'CHOMP!' is a flicker: the second says it
            o["f1"] = -1
    for o in words:                # the next line clears the word (bee 2026-12-18: YOINK! over Mia's caption; SHLOP! over the wearer's own line)
        o["f1"] = min([o["f1"]] + [max(f0, o["f0"] + 12) for f0, f1, w in says if o["f0"] < f0 < o["f1"]])
    for o in words:                # ... and while a caption is still up with it, the word sits at the bottom (SHLOP! over "Best hat")
        if any(f0 < o["f1"] + 1 and o["f0"] < f1 for f0, f1, w in says):
            o["low"] = True
    ov[:] = [o for o in ov if o["f1"] > o["f0"]]
    for o in ov:                   # a comic word belongs to its shot
        if o["k"] == "word":
            o["f1"] = min([o["f1"]] + [s["f0"] for s in shots if o["f0"] + 5 < s["f0"] < o["f1"]] + [x["f0"] for x in ov if x["k"] in ("cut", "card", "name") and o["f0"] + 5 < x["f0"]])

    # ---------------------------------------------------------------- camera
    def head(i: str, f: int) -> tuple[float, float, float]:
        if i in P:
            d = S["props"][i]
            return P[i]["x"][f], P[i]["y"][f] - d["h"] / 2, max(d["h"], d["w"]) * 0.42
        c, t = cast[i], A[i]
        fc = 1 if t["fc"][f] >= 0 else -1
        x, y = fc * c["head"][0] * t["sx"][f], c["head"][1] * t["sy"][f] + c["h"] / 2
        if pr["poses"][t["pose"][f]] in ("seat", "sit"):
            y += {"adult": 0.4, "kid": 0.25}.get(c["rig"], 0) * c["h"]
        r = math.radians(t["r"][f])
        drop = abs(math.sin(r)) * c["h"] * (0.34 if c["rig"] in ("kid", "adult") else 0.22)   # as Toon.tsx draws it
        return (t["x"][f] + x * math.cos(r) - y * math.sin(r), t["y"][f] - c["h"] / 2 + drop + x * math.sin(r) + y * math.cos(r),
                c["h"] * HEAD_R.get(c["rig"], 0.18))

    def face(i: str, f: int) -> tuple[float, float, float]:
        """the face as drawn, for keeping it whole in the picture (12-17: the dog's snout and the sausage in it were cut
        by the frame edge while its HEAD_R point was inside)"""
        x, y, R = head(i, f)
        if i in A:
            k, fwd = FACE.get(cast.get(i, {}).get("rig"), (1.0, 0.0))
            return x + (1 if A[i]["fc"][f] >= 0 else -1) * fwd * R, y, R * k
        return x, y, R

    def camera(base: dict, VW: int, VH: int) -> dict:
        cam = {k: [base[k][int(x)] for x in src] for k in ("x", "y", "z")}
        cam["r"] = [0.0] * N
        tall = VH > VW
        taken = [-1] * N
        for i, sh in enumerate(shots):
            for f in range(sh["f0"], min(N, sh["f1"])):
                taken[f] = i
        for i, sh in enumerate(shots):
            fs = [f for f in range(sh["f0"], min(N, sh["f1"])) if taken[f] == i]
            if not fs:
                continue
            sx = sy = None
            for j, f in enumerate(fs):
                u = j / max(1, len(fs) - 1)
                x, y, R = head(sh["who"], f)
                fc = A[sh["who"]]["fc"][f] if sh["who"] in A else 0
                full = VW / (5.4 * R) if tall else VH / (5.6 * R)
                z, cx, cy = full, x + fc * 0.45 * R, y + (0.15 * R if tall else 0.55 * R)
                if sh["type"] == "eyes":   # was 1.75: the face filled the phone and its ears/muzzle left the frame
                    z, cy = full * 1.3, y
                elif sh["type"] == "medium" and cast.get(sh["who"], {}).get("rig") in ("dog", "cat"):   # the whole animal, centred
                    z, cx, cy = full * (0.6 if tall else 0.74), x - fc * 1.5 * R, y + 1.0 * R
                elif sh["type"] == "medium":
                    z, cy = full * 0.56, y + (1.2 if tall else 1.7) * R
                elif sh["type"] == "name":
                    z = full * (0.72 if tall else 0.62)
                    cx, cy = x + (0 if tall else 2.6 * R), y + (0.9 if tall else 0.8) * R
                elif sh["type"] == "two" and sh["near"]:
                    x2, y2, R2 = head(sh["near"], f)
                    lo, hi = min(x - 2.2 * R, x2 - 2.2 * R2), max(x + 2.2 * R, x2 + 2.2 * R2)
                    z = min(full * 0.75, VW * 0.94 / (hi - lo), VH * 0.62 / (abs(y - y2) + 2.4 * max(R, R2)))   # both heads fit, top to bottom too
                    cx, cy = (lo + hi) / 2, (y + y2) / 2 + 0.9 * max(R, R2)
                elif sh["type"] == "two":
                    z, cy = full * 0.6, y + 1.4 * R
                elif sh["type"] == "prop":     # a thrown prop in flight: a fixed medium framing of the floor where it lands
                    z, cx, cy = 2.2, x, head(sh["who"], fs[-1])[1] - 70
                elif sh["type"] == "wide":
                    z, cx, cy = (1.0, W / 2, H / 2) if not tall else (cam["z"][f], cam["x"][f], cam["y"][f])
                k = sh["k"]
                if "push" in k:
                    z *= 0.95 + 0.13 * u
                if "pull" in k:
                    z *= 1.35 - 0.45 * (1 - (1 - u) ** 3)
                if "crash" in k and j < 9:     # in fast, a little too far, then settle
                    q = j / 8
                    z *= 0.34 + 0.66 * (1 + 1.9 * (q - 1) ** 3 + 0.9 * (q - 1) ** 2)
                if "whip" in k and j < 7:
                    cx -= (1 - j / 7) ** 2 * VW * 1.1 / z * (fc or 1)
                if "tilt" in k:
                    cam["r"][f] = -7.0 * (fc or 1) * min(1, 0.4 + j / 10)
                if "red" in k or "shake" in k:
                    cx += 5 * math.sin(f * 2.3) / z * 2
                    cy += 5 * math.cos(f * 2.9) / z * 2
                if sh["who"] in A:     # never so close that the drawn face cannot fit whole: at most 0.3 of the frame width
                    z = min(z, VW * 0.3 / face(sh["who"], f)[2])
                z = max(0.9, min(z, 5.5))
                # the head moves, the camera glides after it
                sx, sy = (cx, cy) if sx is None or "whip" in k or "crash" in k else (sx + (cx - sx) * 0.35, sy + (cy - sy) * 0.35)
                cam["x"][f], cam["y"][f], cam["z"][f] = round(sx, 1), round(sy, 1), round(z, 4)
        for f0, f1, kind, _ in held:           # impact: the held frame jolts
            if kind == "hit":
                for f in range(f0, min(N, f1 + 6)):
                    q = 1 - (f - f0) / (f1 + 6 - f0)
                    cam["x"][f] = round(cam["x"][f] + 26 * q * (-1) ** f / cam["z"][f], 1)
                    cam["y"][f] = round(cam["y"][f] + 18 * q * (-1) ** (f // 2) / cam["z"][f], 1)
                    cam["z"][f] = round(cam["z"][f] * (1 + 0.07 * q), 4)
        return cam

    def keep_speaker(cam: dict, VW: int, VH: int) -> dict:
        """Hard rule (judge 2026-12-14..16, many times): the faces that matter are whole in the picture. Each frame:
        the speaker, the shot's subject and a solo cut-in's character stay inside the margins (zoom out a little if they
        cannot all fit); within what that allows, the camera slides so no other face is half cut by the frame edge
        (a face is either in or out). Eased so the camera never jumps; whips and crash zooms keep their first frames."""
        tall = VH > VW
        taken = [-1] * N
        for i, sh in enumerate(shots):
            for f in range(sh["f0"], min(N, sh["f1"])):
                taken[f] = i
        start = {}
        for i, sh in enumerate(shots):
            fs = [f for f in range(sh["f0"], min(N, sh["f1"])) if taken[f] == i]
            if fs:
                start[i] = fs[0]
        need = [set() for _ in range(N)]
        moving = [False] * N
        for f0, f1, who in says:
            if who in A:
                for f in range(max(0, f0), min(N, f1 + 1)):
                    need[f].add(who)
        for f in range(N):
            i = taken[f]
            if i >= 0 and (shots[i]["who"] in A or shots[i]["who"] in P):
                sh = shots[i]
                if ("whip" in sh["k"] or "crash" in sh["k"]) and f - start[i] < 9 and not need[f]:
                    moving[f] = True     # a whip never runs over a line: the speaker is in the picture from its first word
                if moving[f]:
                    continue
                need[f].add(sh["who"])
                if sh["type"] == "two" and (sh.get("near") in A or sh.get("near") in P):
                    need[f].add(sh["near"])
                    o = P[sh["near"]]["own"][f] if sh["near"] in P else -1
                    if 0 <= o < len(pr["cast"]) and pr["cast"][o]["id"] in A:
                        # a prop in someone's hand comes with its holder (birthdaytax 12-17: "Waffles. Cupcake." showed
                        # the cupcake floating at the frame edge, Rex who held it out of the picture)
                        need[f].add(pr["cast"][o]["id"])
                need[f] |= {x for x in sh.get("also", ()) if x in A or x in P}
        free = [True] * N
        drawn = [list(A) for _ in range(N)]
        for o in ov:
            if o["k"] in ("cut", "card", "name"):
                for f in range(max(0, o["f0"]), min(N, o["f1"])):
                    free[f] = False
        bgs_at = [False] * N
        for b in bgs:
            for f in range(max(0, b["f0"]), min(N, b["f1"])):
                bgs_at[f] = True
                drawn[f] = [] if b.get("bare") else [b["who"]]
                need[f] = {b["who"]} if not b.get("bare") and b["who"] in A else set()
                moving[f] = False       # a cut-in never opens on an empty panel, whip or not
        punch = [None] * N      # a comic word is the key action: its character in the picture and big enough to read
        for o in ov:            # (judge 2026-12-16: "SPLAT unreadable", "how Rex gets soaked cannot be read")
            if o["k"] == "word" and (o.get("who") in A or o.get("who") in P):
                # the word's tail ends where the next character's line starts: holding both pulled back to specks (2026-12-18,
                # houserules: SMASH! at one end of the room, "I like this rule." at the other, a 0.66x wide)
                tail = min([o["f1"] + 10] + [max(f0, o["f1"]) for f0, f1, w in says if w != o["who"] and f1 > o["f1"]])
                for f in range(max(0, o["f0"] - 4), min(N, tail)):
                    if free[f] and drawn[f] and not moving[f]:
                        punch[f] = o.get("focus") or o["who"]
                        if not bgs_at[f]:
                            # a victim takes the shot from the one at the tap: the prop and whoever it hits
                            keep = o.get("also") if o.get("focus") not in (None, o["who"]) else [o["who"], *o.get("also", [])]
                            need[f] |= {i for i in keep if i in A or i in P}
        mx0, mx1, my0, my1 = VW * 0.06, VW * 0.94, VH * 0.08, VH * (0.72 if tall else 0.8)   # above the subtitles

        def inside(sx: float, sy: float, r: float) -> float:
            fx = max(0.0, min(sx + r, VW) - max(sx - r, 0)) / (2 * r)
            fy = max(0.0, min(sy + r, VH) - max(sy - r, 0)) / (2 * r)
            return fx * fy

        dx, dy, zf = [0.0] * N, [0.0] * N, [1.0] * N
        seg = [(taken[f], next((j for j, b in enumerate(bgs) if b["f0"] <= f < b["f1"]), -1)) for f in range(N)]
        sid = list(seg)
        jumps = [0]
        prev = (None, 0.0, 0.0)      # (segment, screen shift x, y): a shot keeps one choice, so smoothing never
        for f in range(N):           # averages "bystander out" with "bystander in" into a half-cut face
            if not free[f] or moving[f] or not drawn[f]:
                continue
            px, py = (prev[1], prev[2]) if prev[0] == seg[f] else (0.0, 0.0)
            for i in list(need[f]):
                if i in hiding[f] and not bgs_at[f]:
                    need[f].add(hiding[f][i])      # the hiding place stays in the picture with its hider
            req = [i for i in need[f] if i in A or i in P]
            hs = {i: face(i, f) for i in drawn[f] if i in A}
            for i in req:
                hs.setdefault(i, face(i, f))
            z0 = cam["z"][f]
            if punch[f] and not bgs_at[f]:
                R = head(punch[f], f)[2]
                z0 = max(z0, min(2.6, 135 * VW / 1080 / max(R, 1.0)))
            best = None      # (cost, shift x, shift y, zoom): a half-cut face costs more than pulling back a step
            fitted = False
            levels = (1.0, 0.92, 0.84, 0.76, 0.68, 0.58, 0.48, 0.4, 0.33)   # deep pull-backs: a whole key event must fit
            zmin = 0.58 if wide[f] else 0.9
            for zs in levels:
                z = max(zmin, z0 * zs)
                scr = {i: (VW / 2 + (x - cam["x"][f]) * z, VH / 2 + (y - cam["y"][f]) * z, R * z) for i, (x, y, R) in hs.items()}
                lx, hx, ly, hy = -1e9, 1e9, -1e9, 1e9      # allowed screen shift s: the face lands at sx - s
                for i in req:
                    sx, sy, r = scr[i]
                    lx, hx = max(lx, sx - (mx1 - r)), min(hx, sx - (mx0 + r))
                    ly, hy = max(ly, sy - (my1 - r)), min(hy, sy - (my0 + r))
                fits = lx <= hx and ly <= hy
                if not fits:
                    if fitted or (zs != levels[-1] and z > zmin):
                        continue
                    lx = hx = (lx + hx) / 2      # cannot fit even zoomed out: keep the nearest compromise
                    ly = hy = (ly + hy) / 2
                fitted = fitted or fits
                others = [scr[i] for i in hs if i not in req and scr[i][2] > VW * 0.05]
                cands_x = sorted({max(lx, min(hx, 0.0))} | {lx + (hx - lx) * q / 12 for q in range(13)}) if hx - lx < 1e8 else [0.0]
                cands_y = sorted({max(ly, min(hy, 0.0))} | {ly + (hy - ly) * q / 8 for q in range(9)}) if hy - ly < 1e8 else [0.0]
                if hx - lx >= 1e8:       # nothing required in x: look around a little for the bystanders
                    cands_x = [VW * q / 20 for q in range(-6, 7)]
                if hy - ly >= 1e8:
                    cands_y = [0.0]
                pull = (1 - z / z0) * VW * 0.6 if z0 else 0.0
                for sxh in cands_x:
                    for syh in cands_y:
                        bad = sum(1 for (ox, oy, r) in others if 0.15 < inside(ox - sxh, oy - syh, r) < 0.9)
                        # a bystander is dodged sideways or by zooming, never by dropping the camera to the floor: heads at
                        # the top edge, half the phone empty boards (houserules 2026-12-18)
                        floor = max(0.0, abs(syh - max(ly, min(hy, 0.0))) - VH * 0.06)
                        cost = bad * VW + 0.3 * (abs(sxh) + abs(syh)) + abs(sxh - px) + abs(syh - py) + pull + 4 * floor
                        if best is None or cost < best[0]:
                            best = (cost, sxh, syh, z)
                if best and best[0] < VW and z == max(zmin, z0):   # nobody cut at the planned zoom: keep it
                    break
                if zs <= 0.76 and fitted:
                    break
            z = best[3]
            if prev[0] == seg[f] and (abs(best[1] - prev[1]) > VW * 0.15 or abs(best[2] - prev[2]) > VH * 0.1):
                jumps[0] += 1        # the framing has to jump (a new speaker or key event joins): a clean cut, never a slow
            sid[f] = (seg[f], jumps[0])   # slide through a frame that has nobody who matters (goodhuman "Good girl." 2026-12-17)
            prev = (seg[f], best[1], best[2])
            dx[f], dy[f], zf[f] = best[1] / z, best[2] / z, z / cam["z"][f] if cam["z"][f] else 1.0
        k = 8                      # ease in and out over about a quarter second, never across a cut

        def win(v: list, f: int) -> list:
            return [v[g] for g in range(max(0, f - k), min(N, f + k + 1)) if sid[g] == sid[f]]

        for d, key in ((dx, "x"), (dy, "y"), (zf, "z")):
            base = 1.0 if key == "z" else 0.0
            if all(v == base for v in d):
                continue
            pick = (lambda w: min(w)) if key == "z" else (lambda w: max(w, key=abs))
            hold = [pick(win(d, f)) for f in range(N)]   # reach the shift early, keep it a little after
            sm = [sum(win(hold, f)) / len(win(hold, f)) for f in range(N)]
            for f in range(N):
                cam[key][f] = round(cam[key][f] * sm[f], 4) if key == "z" else round(cam[key][f] + sm[f], 1)
        return cam

    # a solo cut-in draws only its own character: never over somebody else's line
    for f0, f1, who in says:
        if who not in A:
            continue
        for b in list(bgs):
            if b["who"] != who and b["f0"] <= f1 and f0 < b["f1"]:
                if b["f0"] < f0:
                    b["f1"] = f0
                elif b["f1"] > f1 + 1:
                    b["f0"] = f1 + 1
                else:
                    bgs.remove(b)
    pr.update(A=A, P=P, fx=fx, frames=N, seconds=round(N / FPS, 3), cam=keep_speaker(camera(pr["cam"], W, H), W, H), tm=[round(x, 2) for x in src],
              ov=ov, bgs=bgs)
    if pr.get("cam_v"):
        pr["cam_v"] = keep_speaker(camera(pr["cam_v"], 1080, 1920), 1080, 1920)
    cues.sort(key=lambda c: c["t"])
    beats = [{**b, "t0": round(ot(b["t0"]), 3), "t1": round(ot(b["t1"]), 3)} for b in res["beats"]]
    ev = [(round(ot(t), 3), lab) for t, lab in res["events"]]
    ev += [(round((o["f0"] + (o["f1"] - o["f0"]) * 0.65) / FPS, 3), o["k"]) for o in ov if o["k"] in ("cut", "name", "card")]
    ev += [(round((x["f0"] * 0.1 + x["f1"] * 0.9) / FPS, 3), "line") for x in fx if x["k"] == "say"]   # the whole subtitle is up
    # a judge panel taken on the white impact flash reads as "washed out" (judge 2026-12-15: GULP, SPLASH): the
    # big moment is pictured just after the flash, when the comic word and the action are clear
    flashes = [(o["f0"], o["f1"]) for o in ov if o["k"] == "flash"]
    clear = lambda t: next((round((b + 4) / FPS, 3) for a, b in flashes if a - 1 <= t * FPS < b + 3), t)   # noqa: E731
    ev = [(clear(t), lab) for t, lab in ev]
    res.update(cues=cues, beats=beats, total=N / FPS, events=sorted(ev), mutes=mutes, timeline=timeline,
               shots=[{k: (sorted(v) if isinstance(v, set) else v) for k, v in s.items()} for s in shots])
    return res
