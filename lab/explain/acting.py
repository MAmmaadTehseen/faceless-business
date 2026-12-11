"""lab/explain/acting.py: "acting scenes" for the explain Short (owner feedback 2026-12-11: "if you are saying hours
worked there should be a working person in animation, moving").

For every narration sentence (beat) a planner chooses one scene: a set (or two side-by-side panels for a comparison),
the cast members in it, what each one DOES (an action from the rig library), props and a camera move, so whatever is
said is visibly acted out at that moment. Charts, numbers and stamps from the beat's visual stay as a pop-up overlay on
top of the scene; they never replace it.

  python lab/explain/acting.py <id> [--max-usd 0.05] [--fallback]   # plan -> writes "acting" into lab/explain/<id>.json

The planner is ONE call on the free LunaRoute model (step "acting" = lunaroute:glm-5.3, thinking disabled; no Claude
spend). Its reply is validated and cleaned in code (unknown values become safe defaults, every scene must show at
least one moving character); if the call fails, a keyword planner makes the scenes so a render never breaks.
layout() turns the plan into pixel positions for motion/src/lab/acting/Scene.tsx; overlays() places each beat's
visual as a pop-up card. Facts, voice and captions are untouched: the plan only adds pictures.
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

SETS = ["office", "street", "home", "factory", "classroom", "nature", "station"]
ACTIONS = {
    "walk": "walks (use enter/exit to come in or leave)", "run": "runs", "type": "sits at a desk typing on a computer",
    "write": "sits at a desk writing on paper", "point": "points forward while explaining", "point_up": "points up at something (a clock, a sign)",
    "wave": "waves", "carry": "carries a box while walking", "lift": "lifts a heavy box over the head", "sit": "sits and relaxes",
    "cheer": "jumps and cheers", "watch": "checks a wristwatch, worried about time", "yawn": "yawns and stretches, tired",
    "sleep": "falls asleep at a desk", "talk": "talks with hand gestures", "phone": "looks at a phone", "call": "talks on the phone",
    "drink": "drinks from a coffee cup", "think": "thinks, hand on chin, question mark", "shrug": "shrugs, not sure",
    "strike": "strikes a match on a matchbox strip and it lights", "strike_fail": "strikes a match but it does not light",
    "read": "reads a book", "work": "works with a tool at a bench (factory, repair)", "gasp": "is surprised, eyes wide",
    "stretch": "stretches arms up, relieved", "nod": "nods, agreeing", "idle": "stands (only for a second, background person)",
}
SEATED = {"type", "write", "sleep", "sit"}
MOVING = {"walk", "run", "carry"}
PROPS = {
    "clock": "wall clock; mode 'spin' = hours flying by, 'tick' = normal", "train": "commuter train; mode pass|arrive|leave|stopped",
    "door": "door; mode open|opening|closing|closed", "calendar": "calendar with pages flipping (days passing)",
    "thermometer": "thermometer; mode rise|fall|low|high", "bulb": "light bulb that switches on (an idea, electricity)",
    "coins": "a stack of coins growing (money, pay, prices)", "car": "car driving past", "bus": "bus driving past",
    "boxes": "a pile of boxes", "table": "small table with a computer/phone/cup", "chart": "a board with bars; trend up|down|flat",
    "bricks": "a rough brick wall", "bed": "a bed", "fire": "a small fire",
}
CAMERAS = ["push_in", "pull_out", "pan_left", "pan_right", "tilt_down", "hold"]
TIMES = {"day": (0.0, 0.05), "sunset": (0.45, 0.5), "night": (0.95, 1.0), "day_to_night": (0.05, 1.0), "night_to_day": (1.0, 0.05),
         "day_to_sunset": (0.0, 0.5)}
SKIN = ["light", "fair", "medium", "tan", "brown", "dark"]
BODIES = ["slim", "regular", "broad", "tall", "kid"]
HAIRS = ["short", "bob", "long", "bun", "bald", "curly", "spiky", "headscarf", "ponytail"]
OUTFITS = ["shirt_tie", "suit", "tshirt", "hoodie", "overalls", "labcoat", "dress", "jacket"]
COLOURS = {"white": "#F5F7FA", "black": "#2A2D36", "navy": "#2E3A59", "grey": "#7A8699", "red": "#D64545", "blue": "#2E86DE",
           "light_blue": "#7FB8E6", "green": "#3E9A4C", "teal": "#1F9E9E", "yellow": "#F2C14E", "orange": "#E8833A",
           "purple": "#7E57C2", "pink": "#E86A9A", "brown": "#8B5A2B", "beige": "#D9C3A0", "maroon": "#8E2C3A"}
HAIR_COLOURS = {"black": "#1E1A18", "dark_brown": "#3B2416", "brown": "#6B3E1E", "blonde": "#E2B65A", "red": "#B5532A",
                "grey": "#9A9AA2", "white": "#E8E8EE"}

CAST_SCHEMA = {"type": "object", "required": ["id", "body", "skin", "hair", "outfit", "top", "bottom"], "properties": {
    "id": {"type": "string"}, "who": {"type": "string"}, "body": {"type": "string", "enum": BODIES}, "skin": {"type": "string", "enum": SKIN},
    "hair": {"type": "string", "enum": HAIRS}, "hair_color": {"type": "string", "enum": list(HAIR_COLOURS)},
    "outfit": {"type": "string", "enum": OUTFITS}, "top": {"type": "string", "enum": list(COLOURS)}, "bottom": {"type": "string", "enum": list(COLOURS)},
    "glasses": {"type": "boolean"}, "hat": {"type": "string", "enum": ["none", "cap", "hardhat"]}}}
ACTOR_SCHEMA = {"type": "object", "required": ["id", "action"], "properties": {
    "id": {"type": "string"}, "action": {"type": "string", "enum": list(ACTIONS)},
    "place": {"type": "string", "enum": ["left", "center", "right"]}, "facing": {"type": "string", "enum": ["left", "right"]},
    "enter": {"type": "string", "enum": ["none", "from_left", "from_right"]}, "exit": {"type": "string", "enum": ["none", "to_left", "to_right"]},
    "row": {"type": "string", "enum": ["front", "back"]}}}
PROP_SCHEMA = {"type": "object", "required": ["kind"], "properties": {
    "kind": {"type": "string", "enum": list(PROPS)}, "mode": {"type": "string"}, "place": {"type": "string", "enum": ["left", "center", "right"]},
    "items": {"type": "array", "items": {"type": "string"}}, "trend": {"type": "string"}}}
PANEL_SCHEMA = {"type": "object", "required": ["set", "actors"], "properties": {
    "set": {"type": "string", "enum": SETS}, "label": {"type": "string"},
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
        beats.append(f"{i + 1}. \"{b['say']}\"  (overlay already shown: {json.dumps(ov, ensure_ascii=False)})")
    acts = "\n".join(f"- {k}: {v}" for k, v in ACTIONS.items())
    props = "\n".join(f"- {k}: {v}" for k, v in PROPS.items())
    return f"""You direct a flat 2D cartoon explainer (like a Kurzgesagt / TED-Ed style short). Topic: {d.get('topic')}.
Title: {d.get('hook_title')}. The narration has {len(d['beats'])} sentences (beats). For EVERY beat, plan one scene so that
whatever the sentence says is visibly ACTED OUT by moving cartoon characters at that moment (the viewer should
understand the sentence with the sound off). The numbers/charts listed as overlay are drawn on top automatically;
your scene shows the people and the situation behind them, never a chart instead of people.

Beats:
{chr(10).join(beats)}

Sets: {', '.join(SETS)} (each has a sky that can go from day to night).
Actions (exactly one per actor per scene):
{acts}
Props (optional, at most 2 per panel):
{props}
Cameras: {', '.join(CAMERAS)}. Times: {', '.join(TIMES)}.

Rules:
1. Every scene has at least one actor doing a MOVING action that matches the sentence (not idle, not just standing).
   Working hours -> people typing at desks while a clock spins and the sky goes dark; commuting -> people walking
   to a train; leaving work -> people walking out (exit). Pick the most literal everyday action.
2. A sentence that compares two places, people or things -> 2 panels side by side, each with a SHORT uppercase label
   (max 9 characters, e.g. "JAPAN", "UK", "HEAD", "STRIP") and the same action in both, so the difference is visible.
   One subject -> 1 panel. Max 3 actors per panel.
3. Define a cast of 2-5 people. Reuse the same cast id whenever the same person appears again. Ordinary modern
   people: no costumes, no national dress, no flags, no stereotypes; vary body, skin, hair and colours.
4. Consecutive scenes must differ (another set, camera, action or framing). Use time day_to_night for long hours or
   the end of a day.
5. Never add a claim or outcome the sentence does not make (do not show something failing, winning or breaking
   unless the sentence says so). Props only when the sentence names that thing; no decorative fire, bulbs or coins. No text in the scene except panel labels. Never show prophets,
   religious figures, weapons, violence or anyone hurt.
6. "acts_out": one short line saying what the viewer sees.
Return {{"cast": [...], "scenes": [one per beat, beat = 1..{len(d['beats'])}]}}."""


# ------------------------------------------------------------------ cleaning (nothing the renderer cannot draw)
def _pick(v, allowed, default):
    return v if v in allowed else default


def clean_cast(c: dict, i: int) -> dict:
    return {"id": str(c.get("id") or f"p{i}")[:20], "body": _pick(c.get("body"), BODIES, "regular"),
            "skin": _pick(c.get("skin"), SKIN, SKIN[i % len(SKIN)]), "hair": _pick(c.get("hair"), HAIRS, "short"),
            "hair_color": _pick(c.get("hair_color"), HAIR_COLOURS, "black"), "outfit": _pick(c.get("outfit"), OUTFITS, "shirt_tie"),
            "top": _pick(c.get("top"), COLOURS, "white"), "bottom": _pick(c.get("bottom"), COLOURS, "navy"),
            "glasses": bool(c.get("glasses")), "hat": _pick(c.get("hat"), ["none", "cap", "hardhat"], "none"), "who": str(c.get("who", ""))[:60]}


def clean(plan: dict, d: dict) -> dict:
    """Make any plan drawable: one scene per beat, known values only, every scene acted by at least one moving actor."""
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
                actors.append({"id": aid, "action": _pick(a.get("action"), ACTIONS, "talk"),
                               "place": _pick(a.get("place"), ["left", "center", "right"], "center"),
                               "facing": _pick(a.get("facing"), ["left", "right"], "right"),
                               "enter": _pick(a.get("enter"), ["none", "from_left", "from_right"], "none"),
                               "exit": _pick(a.get("exit"), ["none", "to_left", "to_right"], "none"),
                               "row": _pick(a.get("row"), ["front", "back"], "front")})
            props = [{"kind": p["kind"], "mode": str(p.get("mode") or ""), "place": _pick(p.get("place"), ["left", "center", "right"], "right"),
                      "items": [x for x in (p.get("items") or []) if x in ("computer", "phone", "cup")], "trend": _pick(p.get("trend"), ["up", "down", "flat"], "up")}
                     for p in (pn.get("props") or [])[:2] if isinstance(p, dict) and p.get("kind") in PROPS]
            label = re.sub(r"[^A-Z0-9 &'-]", "", str(pn.get("label") or "").upper())[:9].strip()
            panels.append({"set": _pick(pn.get("set"), SETS, "office"), "label": label, "actors": actors, "props": props,
                           "extras": _pick(pn.get("extras"), ["none", "commuters", "workers", "crowd"], "none")})
        if not panels:
            panels = fb["scenes"][i]["panels"]
        for pn in panels:   # rule 1 in code: somebody moves in every panel
            if not pn["actors"]:
                c = cast[0] if cast else clean_cast({"id": "p0"}, 0)
                if not cast:
                    cast.append(c)
                    ids.add(c["id"])
                pn["actors"] = [{"id": c["id"], "action": "talk", "place": "center", "facing": "right", "enter": "none", "exit": "none", "row": "front"}]
            if all(a["action"] in ("idle",) for a in pn["actors"]):
                pn["actors"][0]["action"] = "talk"
        if len(panels) == 2 and not all(p["label"] for p in panels):
            for p in panels:
                p["label"] = p["label"] or ""
        scenes.append({"beat": i + 1, "acts_out": str(s.get("acts_out", ""))[:140], "time": _pick(s.get("time"), TIMES, "day"),
                       "panels": panels, "camera": _pick(s.get("camera"), CAMERAS, "push_in")})
    if not cast:
        cast = [clean_cast({"id": "p0"}, 0)]
    return {"cast": cast, "scenes": scenes}


# ------------------------------------------------------------------ keyword planner (used when the model call fails)
_KW = [
    (r"\b(hours?|work(s|ed|ing|er|ers)?|job|office|overtime|shift)\b", "office", "type", [{"kind": "clock", "mode": "spin"}], "day_to_night"),
    (r"\b(sleep|tired|night|rest)\b", "home", "yawn", [], "night"),
    (r"\b(train|commut\w*|travel|trip)\b", "station", "walk", [{"kind": "train", "mode": "pass"}], "day"),
    (r"\b(pay|paid|wage|salary|money|cost|price|dollars?|pounds?|yen)\b", "office", "talk", [{"kind": "coins"}], "day"),
    (r"\b(school|learn|student|teach)\b", "classroom", "write", [], "day"),
    (r"\b(factory|build|made|make|machine)\b", "factory", "work", [], "day"),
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
        v = b.get("visual") or {}
        two = v.get("type") in ("compare", "scale") or len(v.get("countries") or []) == 2
        if two:
            la = (v.get("a") or {}).get("label") or (v.get("countries") or ["A", "B"])[0]
            lb = (v.get("b") or {}).get("label") or (v.get("countries") or ["A", "B"])[1]
            panels = [{"set": st, "label": str(la).upper()[:9], "actors": [{"id": "a", "action": act}], "props": props},
                      {"set": st, "label": str(lb).upper()[:9], "actors": [{"id": "b", "action": act}], "props": props}]
        else:
            act2 = {"type": "watch", "walk": "walk", "talk": "point"}.get(act, "talk")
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
            raw = cli.json_step("acting", prompt(d), SCHEMA, max_tokens=7000, check=lambda o: _check(o, d))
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
        for pn in s.get("panels") or []:
            if not pn.get("actors"):
                e.append(f"beat {s.get('beat')}: a panel has no actors; every panel needs a moving actor")
            elif all(a.get("action") == "idle" for a in pn["actors"]):
                e.append(f"beat {s.get('beat')}: nobody moves; give an actor a moving action")
        if len(s.get("panels") or []) == 2 and not all((p.get("label") or "").strip() for p in s["panels"]):
            e.append(f"beat {s.get('beat')}: two panels need a short label each")
    return e


# ------------------------------------------------------------------ layout (pixels for Scene.tsx)
W, H = 1080, 1920
GROUND = 1400          # feet of the front row (the captions at ~1318-1428 may cross the shins; bodies stay big)
TOPS = 470             # below the head plate


def look(c: dict) -> dict:
    out = {"body": c["body"], "skin": c["skin"], "hair": c["hair"], "hairColor": HAIR_COLOURS.get(c.get("hair_color"), "#1E1A18"),
           "outfit": c["outfit"], "top": COLOURS.get(c["top"], "#F5F7FA"), "bottom": COLOURS.get(c["bottom"], "#2E3A59"),
           "glasses": bool(c.get("glasses")), "hat": c.get("hat", "none")}
    if c["outfit"] in ("shirt_tie", "suit") and c["top"] in ("white", "beige", "light_blue"):
        out["tie"] = "#D64545" if c["body"] != "broad" else "#2E86DE"
    if c["outfit"] == "suit" and c["top"] == "white":
        out["top"] = COLOURS["navy"]
    return out


_EXTRA_LOOKS = [
    {"body": "slim", "skin": "tan", "hair": "short", "hair_color": "black", "outfit": "jacket", "top": "grey", "bottom": "black"},
    {"body": "regular", "skin": "light", "hair": "ponytail", "hair_color": "brown", "outfit": "suit", "top": "navy", "bottom": "navy"},
    {"body": "tall", "skin": "dark", "hair": "short", "hair_color": "black", "outfit": "shirt_tie", "top": "light_blue", "bottom": "grey"},
    {"body": "regular", "skin": "medium", "hair": "bun", "hair_color": "dark_brown", "outfit": "hoodie", "top": "maroon", "bottom": "black"},
]


def layout(acting: dict, beat_frames: list[tuple[int, int]], seed: str, overlay_boxes: list[dict | None]) -> dict:
    cast = {c["id"]: c for c in acting["cast"]}
    scenes = []
    for i, sc in enumerate(acting["scenes"][:len(beat_frames)]):
        f0, f1 = beat_frames[i]
        dur = (f1 - f0) / 30
        n = len(sc["panels"])
        ob = overlay_boxes[i] if i < len(overlay_boxes) else None
        panels = []
        for j, pn in enumerate(sc["panels"]):
            pw = W // n
            px = j * pw
            s0 = 0.6 if n == 1 else 0.5
            actors = []
            front = [a for a in pn["actors"] if a.get("row", "front") == "front"]
            for k, a in enumerate(pn["actors"]):
                c = cast.get(a["id"]) or clean_cast({"id": a["id"]}, k)
                back = a.get("row") == "back"
                s = s0 * (0.8 if back else 1.0)
                g = GROUND - (80 if back else 0) + (k % 2) * (18 if not back else 0)
                if c["body"] == "kid":
                    s *= 1.0
                frac = {"left": 0.27, "center": 0.5, "right": 0.73}[a.get("place", "center")]
                if n == 2:   # comparisons: actors stand towards the outer edges so a centred overlay never covers them
                    frac = {"left": 0.3, "center": 0.36, "right": 0.5}[a.get("place", "center")] if j == 0 else \
                        {"left": 0.5, "center": 0.64, "right": 0.7}[a.get("place", "center")]
                if len(front) > 1 and a in front and a.get("place", "center") == "center":
                    frac = [0.3, 0.7, 0.5][front.index(a) % 3] if n == 1 else frac
                face = 1 if a.get("facing", "right") == "right" else -1
                act = a["action"]
                if act in SEATED:   # the desk goes on the facing side: keep the whole workstation inside the panel
                    frac = (0.24 if n == 1 else 0.14) if face == 1 else (0.76 if n == 1 else 0.86)
                    if n == 2 and j == 1 and face == 1:
                        frac = 0.18
                    if n == 2 and j == 0 and face == -1:
                        frac = 0.82
                taken = [q.get("x2", q["x"]) for q in actors if not q.get("extra")]
                if act not in SEATED and any(abs(frac * pw - q) < 0.24 * pw for q in taken):   # never two actors on one spot
                    free = [f for f in ((0.26, 0.74, 0.5) if n == 1 else (0.3, 0.7, 0.5)) if all(abs(f * pw - q) >= 0.24 * pw for q in taken)]
                    if free:
                        frac = free[0]
                x = frac * pw
                x2 = None
                if act in MOVING or a.get("enter") != "none" or a.get("exit") != "none":
                    if act not in MOVING:
                        act = "walk"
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
                actors.append({"id": f"{a['id']}{j}", "look": look(c), "action": act, "x": round(x, 1), **({"x2": round(x2, 1)} if x2 is not None else {}),
                               "face": face, "s": round(s, 3), "ground": g, "delay": round(0.25 * k, 2) if a.get("enter", "none") != "none" else 0,
                               "seat": "sofa" if pn["set"] == "home" and act == "sit" else "chair"})
            # background extras: people walking past behind the cast
            ex = pn.get("extras", "none")
            if ex != "none" or pn["set"] in ("station", "street") and n == 1:
                cnt = {"crowd": 3, "commuters": 3, "workers": 2}.get(ex, 2)
                for e in range(cnt):
                    el = clean_cast(_EXTRA_LOOKS[(e + i) % len(_EXTRA_LOOKS)], e)
                    d = 1 if (e + i) % 2 == 0 else -1
                    x0 = -150 - e * 260 if d > 0 else pw + 150 + e * 260
                    actors.insert(0, {"id": f"x{e}{j}", "look": look(el), "action": "walk", "x": x0, "x2": x0 + d * (pw + 600), "face": d,
                                      "s": round(s0 * 0.68, 3), "ground": GROUND - 150, "delay": 0, "extra": True})
            props = []
            for p in pn["props"]:
                kind, mode = p["kind"], p.get("mode") or ""
                frac = {"left": 0.18, "center": 0.5, "right": 0.82}[p.get("place", "right")]
                x = frac * pw
                if kind == "clock":
                    y = 930 if ob else 760
                    k = 0.8 if n == 1 else 0.62
                    if ob and n == 1:
                        x = 0.12 * pw if p.get("place") == "left" else 0.88 * pw
                    if n == 2:   # clear of the floating panel labels (they sit over the actors)
                        x = 0.82 * pw if j == 0 else 0.86 * pw
                        y = 990 if ob else 760
                    props.append({"kind": "clock", "x": round(x, 1), "y": y, "mode": "spin" if "spin" in mode or "fast" in mode else "tick", "k": k})
                elif kind == "train":
                    props.append({"kind": "train", "x": 0, "y": 1250 if pn["set"] == "station" else 1180, "mode": mode if mode in ("pass", "arrive", "leave", "stopped") else "pass"})
                elif kind in ("car", "bus"):
                    props.append({"kind": kind, "x": 0, "y": 1255, "dir": 1 if (i + j) % 2 == 0 else -1})
                elif kind == "door":
                    props.append({"kind": "door", "x": round(x, 1), "y": 1150, "mode": mode if mode in ("open", "opening", "closing", "closed") else "opening"})
                elif kind == "calendar":
                    props.append({"kind": "calendar", "x": round(0.84 * pw if n == 2 else x, 1), "y": 1000 if ob else 800, "k": 1 if n == 1 else 0.6})
                elif kind == "bulb":
                    props.append({"kind": "bulb", "x": round(x, 1), "y": 930 if ob else 700, "mode": "off" if mode == "off" else "on"})
                elif kind == "thermometer":
                    props.append({"kind": "thermometer", "x": round(x, 1), "y": 1170, "mode": mode if mode in ("rise", "fall", "low", "high") else "rise", "z": "front"})
                elif kind == "bricks":   # the wall stands right beside whoever strikes or touches it
                    st = next((q for q in actors if q["action"] in ("strike", "strike_fail", "point", "work")), None)
                    bx = (st["x"] + st["face"] * 0.24 * pw) if st else x
                    props.append({"kind": "bricks", "x": round(min(max(bx, 0.1 * pw), 0.9 * pw), 1), "y": GROUND - 60})
                elif kind in ("coins", "boxes", "chart", "bed", "fire", "table"):
                    props.append({"kind": kind, "x": round(x, 1), "y": GROUND - 70 if kind in ("coins", "fire") else GROUND - 60,
                                  "items": p.get("items") or ["computer"], "trend": p.get("trend", "up"), "z": "front" if kind in ("coins", "fire") else "back"})
            # a split panel's label floats just above its main actor's head (never over the centred overlay card)
            main = next((a for a in actors if not a.get("extra")), None)
            lx, ly = pw / 2, 900
            if main:
                lx = main.get("x2", main["x"])
                tall = (720 if main["action"] in SEATED else 930) * main["s"]
                ly = main["ground"] - tall - 40
            lx = min(max(lx, 130), pw - 130)
            panels.append({"set": pn["set"], "x": px, "w": pw, "label": pn.get("label") or "", "labelX": round(px + lx, 1), "labelY": round(ly, 1),
                           "actors": actors, "props": props})
        u0, u1 = TIMES[sc.get("time", "day")]
        cam = sc.get("camera", "push_in")
        if n == 2 and cam in ("pan_left", "pan_right"):
            cam = "push_in"
        scenes.append({"from": f0, "to": f1, "u0": u0, "u1": u1, "panels": panels, "camera": cam, "focus": [540, 1100], "seed": f"{seed}-{i}"})
    return {"scenes": scenes, "fade": 8}


# ------------------------------------------------------------------ overlays (the beat's visual as a pop-up card)
OV_W, OV_H = 640, 360


def overlays(parts: list[dict], texts: list[dict], text_box, narrow: list[bool] | None = None) -> list[dict | None]:
    """For each part: the stage-space bounds of what it draws (its texts + shapes), and a transform that shrinks it
    into a card under the head plate. None = nothing to overlay (the scene alone tells that beat)."""
    res = []
    for pi, part in enumerate(parts):
        ow = 470 if narrow and pi < len(narrow) and narrow[pi] else OV_W
        boxes = []
        for t in texts:
            if t["box"] == "stage" and part["from"] <= t["from"] < part["to"]:
                boxes.append(text_box(t["t"], t["x"], t["y"], t["size"], t["anchor"]))
        tp = part["type"]
        bare = False
        if tp == "hook":
            boxes = [b for b in boxes if b["y"] > part.get("badge", {}).get("y", 0) - 40] if part.get("badge") else boxes
            if part.get("badge"):
                boxes.append(part["badge"])
                bare = True
        if tp in ("compare", "scale"):
            for c in part["cols"]:
                boxes.append({"x": c["x"] - c["w"] / 2, "y": c["base"] - c["h"], "w": c["w"], "h": c["h"]})
        if tp == "map":
            boxes.append(part["clip"])
        if tp == "timeline":
            L = part["line"]
            boxes.append({"x": L["x"] - 30, "y": L["y0"] - 30, "w": 60, "h": L["y1"] - L["y0"] + 60})
        if tp == "verdict":
            boxes.append(part["stampBox"])
        if tp in ("takeaway", "quote"):
            boxes.append(part["plate"])
        if tp == "bignum":
            boxes.append({"x": 488 - 180, "y": part["y"] + 30, "w": 360, "h": 20})
        if tp in ("icon", "people") and not boxes:
            res.append(None)
            continue
        if not boxes:
            res.append(None)
            continue
        x0 = min(b["x"] for b in boxes) - 36
        y0 = min(b["y"] for b in boxes) - 36
        x1 = max(b["x"] + b["w"] for b in boxes) + 36
        y1 = max(b["y"] + b["h"] for b in boxes) + 36
        bw, bh = x1 - x0, y1 - y0
        s = min(ow / bw, OV_H / bh, 0.8 if not bare else 0.9)
        cx = (x0 + x1) / 2
        res.append({"tx": round(540 - s * cx, 1), "ty": round(TOPS - s * y0, 1), "s": round(s, 4), "bare": bare,
                    "plate": {"x": round(x0, 1), "y": round(y0, 1), "w": round(bw, 1), "h": round(bh, 1)},
                    "screen": {"x": round(540 - s * bw / 2, 1), "y": TOPS, "w": round(s * bw, 1), "h": round(s * bh, 1)}})
    return res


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
