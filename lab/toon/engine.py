"""lab/toon/engine.py: the wordless-cartoon story grammar, validator and frame compiler.

One simulation does both jobs:
- validate(ep, series) -> list of plain-language errors (empty = the beat sheet is physically possible)
- compile_episode(ep, series) -> props for the Remotion `Toon` composition (every number per frame),
  plus sound cues for lab/toon/sound.py.

Python owns all motion (easing, squash-and-stretch, anticipation, overshoot, camera); Remotion only draws.
Every frame is a pure function of the episode JSON (no randomness except seeded noise).

Episode JSON (what the story model writes):
{"title", "hook", "gags": [..], "set", "weather", "start": {actor_or_prop: mark},
 "beats": [{"what": "...", "actions": [{"verb": ..., ...args, "expr"?, "together"?, "dur"?}]}],
 "description", "hashtags": [..]}
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import director

HERE = Path(__file__).resolve().parent
FPS = 30
W, H = 1080, 1920

POSES = ["idle", "walk", "run", "jump", "fall", "push", "pull", "hold", "point", "sneak", "sit", "celebrate", "fly", "lie", "seat"]   # seat: a person on a sofa/bench (set by the engine, not the writer)
EXPRS = ["neutral", "happy", "angry", "shocked", "smug", "sleepy", "scared", "determined", "sad", "suspicious", "dizzy"]
REACT_POSES = ["idle", "point", "celebrate", "sit", "push", "pull", "hold", "sneak", "lie", "jump"]
SFX = ["boing", "slide_up", "slide_down", "pop", "crash", "smash", "thud", "splash", "drip", "whoosh", "ding", "squeak",
       "hiss", "click", "clank", "tick", "gulp", "munch", "rattle", "kettle_whistle", "alarm", "record_scratch", "dun_dun",
       "rimshot", "snore", "spring", "toast_pop", "squawk"]

# spoken lines, (actor, text) -> {"s": seconds, "env": mouth opening per frame, "wav": path}; filled by voices.py
VOICED: dict[tuple[str, str], dict] = {}
MAX_LINE_WORDS = 9


def line_seconds(actor: str, text: str) -> float:
    v = VOICED.get((actor, text))
    return v["s"] if v else 0.35 + 0.33 * len(text.split())


# verb -> (required args, optional args, one-line doc for the prompt)
VERBS = {
    "walk_to": (["actor", "to"], ["gait"], "move along the same surface to a mark; gait walk|run|sneak"),
    "fly_to": (["actor", "to"], [], "fly to any mark (only characters that can fly)"),
    "jump": (["actor"], ["to"], "jump in place, or onto/off a mark (up at most the actor's jump height; down any height)"),
    "slip": (["actor"], [], "slip and fall on the back, lie dazed, get up dizzy"),
    "grab": (["actor", "prop"], [], "take a prop within reach (or snatch it from someone within reach)"),
    "throw": (["actor", "prop", "at"], [], "throw a held prop at a character or a mark (a hit leaves the target dazed)"),
    "place": (["actor", "prop", "to"], [], "put a held prop down on a nearby mark"),
    "eat": (["actor", "prop"], [], "eat an edible prop within reach (it is gone afterwards)"),
    "wear": (["actor", "prop"], ["on"], "put a held wearable (hat, beanie, cap) on your own head, or on someone within "
             "reach (on: who); anyone can later grab it off the wearer's head"),
    "chase": (["actor", "target", "to"], [], "actor chases target; both run to the mark (target arrives first)"),
    "hide": (["actor", "behind"], [], "go behind a prop on the same surface and crouch (hidden until it moves again)"),
    "react": (["actor", "expr"], ["pose", "line", "eyes"], "a held reaction: expression (+ optional pose); the comic 'take'. line: an optional "
              "short spoken line (at most 9 words). eyes: 'shut' squeezes the eyes closed for the whole reaction"),
    "prop_break": (["prop"], ["by"], "a prop breaks (optionally by a character within reach)"),
    "toggle": (["actor", "prop"], [], "switch a switchable prop on/off (within reach)"),
    "sfx": (["name"], [], "a sound effect at this moment"),
    "camera_zoom": (["target"], ["amount"], "camera eases onto a character/prop (amount 1.0-2.2) or 'wide'"),
    "pause": ([], [], "a comic pause (dur 0.3-2.5 s)"),
}
COMMON = ["verb", "expr", "together", "dur", "what", "dir", "word", "card", "freeze", "cut"]   # the last five: director.py
VISIBLE = {"walk_to", "fly_to", "jump", "slip", "grab", "throw", "place", "wear", "eat", "chase", "hide", "react", "prop_break", "toggle"}

MIN_BEATS, MAX_BEATS = 6, 10
MIN_S, MAX_S = 20.0, 40.0
END_HOLD = 0.9


def load_series(key: str) -> dict:
    S = json.loads((HERE / "series" / f"{key}.json").read_text())
    use_stage(S)
    return S


def use_stage(S: dict) -> None:
    """The stage size in px: portrait 1080x1920 (the original wordless Shorts) or a series' "stage", e.g. landscape
    1920x1080 for the episode-first series (long 16:9 episode, Shorts re-aimed from the same scene)."""
    global W, H
    W, H = S.get("stage", [1080, 1920])


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", str(s).lower()).strip()


# ------------------------------------------------------------------ easing
def clamp01(u: float) -> float:
    return 0.0 if u < 0 else 1.0 if u > 1 else u


def ease_io(u: float) -> float:
    u = clamp01(u)
    return 0.5 - 0.5 * math.cos(math.pi * u)


def ease_out(u: float) -> float:
    u = clamp01(u)
    return 1 - (1 - u) ** 3


def back_out(u: float, c: float = 1.7) -> float:
    """overshoot: goes past 1 and settles"""
    u = clamp01(u)
    return 1 + (c + 1) * (u - 1) ** 3 + c * (u - 1) ** 2


def spring(u: float, cycles: float = 2.0, damp: float = 5.0) -> float:
    """damped oscillation 1 -> 0 (for squash recovery / wobble)"""
    u = clamp01(u)
    return math.exp(-damp * u) * math.cos(2 * math.pi * cycles * u)


def noise(seed: int, f: int) -> float:
    x = math.sin(seed * 12.9898 + f * 78.233) * 43758.5453
    return (x - math.floor(x)) * 2 - 1


# ------------------------------------------------------------------ simulation
def stage_entrances(ep: dict, S: dict) -> dict:
    """Owner 2026-12-13: "if the grandpa is going to get [involved] later, make him [enter] the scene later". A character
    whose first action comes after beat 1 does not stand around from second one: he starts at the nearest off_ mark
    and walks (or runs, when far) to his written start mark during the beat before his first action. A character who
    never acts is left out. The hero and the first rival stay on screen from the start (the conflict in second one)."""
    import copy
    beats, start = ep.get("beats"), ep.get("start")
    if not isinstance(beats, list) or not isinstance(start, dict) or ep.get("set") not in S.get("sets", {}):
        return ep
    marks = S["sets"][ep["set"]]["marks"]
    keep = {S["hero"]} | {next((r for r in S["rivals"] if r in start), None)}
    first: dict[str, int] = {}
    for bi, b in enumerate(beats):
        for a in (b.get("actions") or []) if isinstance(b, dict) else []:
            if not isinstance(a, dict):
                continue
            for k in ("actor", "target", "on", "at", "by"):
                v = a.get(k)
                if isinstance(v, str) and v in S["cast"]:
                    first.setdefault(v, bi)
    out = copy.deepcopy(ep)
    # a character the story uses but forgot to list in start (run 49026466784: Grandpa's snore button failed 6 rounds
    # with "sal is not in this episode") enters from the wings instead of failing the episode
    floor = [k for k, v in marks.items() if not k.startswith("off_") and v[2] == "floor"]
    for name, k in first.items():
        if name in start or S["cast"][name].get("fixed") or not floor:
            continue
        acts = [a for a in beats[k].get("actions") or [] if isinstance(a, dict) and a.get("actor") == name]
        to = next((a.get("to") for a in acts if a.get("verb") in ("walk_to", "run_to") and a.get("to") in marks), None)
        if to and marks[to][2] == "floor":
            offs = [o for o in ("off_left", "off_right") if o in marks]
            if offs:
                out["start"][name] = min(offs, key=lambda o: abs(marks[o][0] - marks[to][0]))
                continue
        out["start"][name] = min(floor, key=lambda m: abs(marks[m][0] - W / 2))
    start = dict(out["start"])
    for name, m in list(start.items()):
        if name not in S["cast"] or name in keep or not isinstance(m, str) or m not in marks:
            continue
        if name not in first:   # a bystander who never acts: not in the episode
            if not any(isinstance(v, str) and v == f"on:{name}" for v in start.values()):
                out["start"].pop(name, None)
            continue
        k = first[name]
        if k == 0:
            continue
        x, _, surf = marks[m]
        offs = [o for o in ("off_left", "off_right") if o in marks and marks[o][2] == surf]
        if not offs:
            continue
        off = min(offs, key=lambda o: abs(marks[o][0] - x))
        c = S["cast"][name]
        dist = abs(marks[off][0] - x)
        gait = "walk" if dist / c["speed"]["walk"] + 0.3 <= 3.2 else "run"
        out["start"][name] = off
        acts = out["beats"][k - 1].setdefault("actions", [])
        acts.append({"verb": "walk_to", "actor": name, "to": m, "gait": gait, "together": True})
    return out


SPACE = 70   # px of clear floor between two standing characters (was 10)

class Sim:
    """Runs the beat sheet against the series' world. Collects errors instead of raising, so the story model
    gets every problem in one repair message."""

    def __init__(self, ep: dict, S: dict):
        ep = stage_entrances(ep, S)
        self.ep, self.S = ep, S
        self.errs: list[str] = []
        self.set = S["sets"].get(ep.get("set"))
        if not self.set:
            self.errs.append(f"set {ep.get('set')!r} does not exist; use one of {sorted(S['sets'])}")
            return
        self.marks = {k: {"x": v[0], "y": v[1], "surf": v[2]} for k, v in self.set["marks"].items()}
        self.surfaces = self.set.get("surfaces", {})
        self.actors: dict[str, dict] = {}
        self.props: dict[str, dict] = {}
        self.segs: dict[str, list[dict]] = {}
        self.exprs: dict[str, list[tuple[float, str]]] = {}
        self.anchors: dict[str, list[tuple[float, tuple]]] = {}
        self.pstate: dict[str, list[tuple[float, int]]] = {}
        self.hits: list[dict] = []
        self.cues: list[dict] = []
        self.fx: list[dict] = []
        self.cam: list[dict] = [{"t": 0.0, "target": "wide", "zoom": 1.0}]
        self.shakes: list[dict] = []
        self.acts_t: list[tuple[dict, float, float]] = []   # (action, start, end) for the director
        self.beats: list[dict] = []
        self.events: list[tuple[float, str]] = []   # the big visible moments, for the judge's keyframe sheet
        self.focus: list[tuple[float, float, list[str]]] = []   # (t0, t1, who/what): the auto director frames these
        self.t = 0.0
        self._start()

    # ---------- helpers ----------
    def err(self, where: str, msg: str) -> None:
        self.errs.append(f"{where}: {msg}")

    def cast(self, a: str) -> dict:
        return self.S["cast"][a]

    def is_actor(self, x) -> bool:
        return isinstance(x, str) and x in self.S["cast"]

    def is_prop(self, x) -> bool:
        return isinstance(x, str) and x in self.S["props"]

    def onscreen(self, x: float, y: float) -> bool:
        return -40 <= x <= W + 40 and 0 <= y <= H

    def mark_pos(self, m: str, at: float | None = None) -> tuple[float, float]:
        mk = self.marks[m]
        sf = self.surfaces.get(mk["surf"])
        if sf:   # a surface on top of a prop moves with that prop
            px, py = self.prop_pos(sf["prop"], self.t if at is None else at)
            hx, hy = self.marks[sf["home"]]["x"], self.marks[sf["home"]]["y"]
            return mk["x"] + px - hx, mk["y"] + py - hy
        return float(mk["x"]), float(mk["y"])

    def surface_ok(self, m: str) -> str | None:
        sf = self.surfaces.get(self.marks[m]["surf"])
        if not sf:
            return None
        p = self.props.get(sf["prop"])
        if not p:
            return f"mark {m} is on the {sf['prop']}, which is not in this episode (add it to start)"
        if p["broken"]:
            return f"mark {m} is gone: the {sf['prop']} is broken"
        if p["holder"]:
            return f"mark {m} is gone: the {sf['prop']} is being carried"
        return None

    def prop_pos(self, p: str, t: float) -> tuple[float, float]:
        anc = self.anchor_at(p, t)
        return self.resolve(anc, p, t)

    def anchor_at(self, p: str, t: float) -> tuple:
        cur = self.anchors[p][0][1]
        for tt, a in self.anchors[p]:
            if tt <= t + 1e-9:
                cur = a
        return cur

    def resolve(self, anc: tuple, p: str, t: float, depth: int = 0) -> tuple[float, float]:
        if anc[0] == "at":
            return anc[1], anc[2]
        if anc[0] == "on" and depth < 4:
            px, py = self.resolve(self.anchor_at(anc[1], t), anc[1], t, depth + 1)
            return px + anc[2], py + anc[3]
        if anc[0] in ("held", "worn", "pop"):   # simulation-time approximation: the holder's / wearer's position
            a = self.actors[anc[1]]
            return a["x"], a["y"]
        if anc[0] == "fly":
            return anc[4][0], anc[4][1]
        return 0.0, 0.0

    def busy(self, a: str, t0: float, t1: float, where: str) -> bool:
        for s in self.segs.get(a, []):
            if s["t0"] < t1 - 1e-6 and t0 < s["t1"] - 1e-6:
                self.err(where, f"{a} is already busy then ({s['k']}); actions marked together need different characters")
                return True
        return False

    def body(self, a: str) -> tuple[float, float, float]:
        st = self.actors[a]
        return st["x"], st["y"], self.cast(a)["h"]

    def can_reach(self, a: str, px: float, py: float, ph: float, pw: float, prop: str | None = None) -> bool:
        x, y, h = self.body(a)
        reach = self.cast(a)["reach"]
        cy = py - ph / 2
        dx = abs(x - px) - pw / 2
        # same mark counts as in reach only while the actor really stands by it: arrive_x can push a newcomer far off
        # the mark (12-17: Pepper started at the porch 380 px from the ball and the ball flew into her paw)
        if prop and self.props.get(prop, {}).get("mark") and self.props[prop]["mark"] == self.actors[a].get("mark") \
                and self.props[prop]["holder"] is None and dx <= reach + 140:
            return True
        dy = max(0.0, (y - h) - cy, cy - (y + 30))
        return dx <= reach and dy <= 70

    def nearest_mark(self, x: float, y: float, a: str | None = None) -> str:
        best, bd = "", 1e18
        for m, mk in self.marks.items():
            if m.startswith("off_"):
                continue
            if a and mk["surf"] == "air" and not self.cast(a).get("can_fly"):
                continue
            try:
                mx, my = self.mark_pos(m)
            except Exception:
                continue
            d = math.hypot(mx - x, my - y)
            if d < bd:
                best, bd = m, d
        return best

    def set_expr(self, a: str, t: float, e: str) -> None:
        self.exprs[a].append((t, e))

    def seg(self, a: str, **kw) -> dict:
        s = dict(kw)
        self.segs[a].append(s)
        return s

    def cue(self, t: float, kind: str, **kw) -> None:
        self.cues.append({"t": round(t, 3), "kind": kind, **kw})

    def add_fx(self, k: str, t0: float, t1: float, x: float = 0, y: float = 0, actor: str | None = None) -> None:
        self.fx.append({"k": k, "f0": int(t0 * FPS), "f1": int(t1 * FPS), "x": round(x, 1), "y": round(y, 1), "a": actor})

    def extent(self, surf: str | None) -> tuple[float, float]:
        """x range a character's feet may stand on for a surface (a kiosk counter is narrow, the sand is wide)"""
        sf = self.surfaces.get(surf) if surf else None
        if sf and sf["prop"] in self.props:
            px, _ = self.prop_pos(sf["prop"], self.t)
            w = self.S["props"][sf["prop"]]["w"]
            return px - w / 2 + 25, px + w / 2 - 25
        ex = (self.set.get("extents") or {}).get(surf) if surf else None
        return (float(ex[0]), float(ex[1])) if ex else (-400.0, W + 400.0)

    def _overlaps(self, a: str, x: float, y: float, space: float = 10) -> str | None:
        ha = self.cast(a)["h"]
        for b, st in self.actors.items():
            if b == a or st.get("gone"):
                continue
            hb = self.cast(b)["h"]
            # judge 2026-12-16 (bucketdog, vacuum): caps, arms and tails reach past half_w, so 0.8 x (half_w + half_w) let
            # Rex, Leo and the dog stand 176-190 px apart and pile up on screen; keep a clear gap between drawn bodies
            gap = min(self.cast(a).get("half_w", ha * 0.45) + self.cast(b).get("half_w", hb * 0.45) + space, 360)
            if "body_hw" in self.cast(a) and "body_hw" in self.cast(b):   # two long animal bodies side by side
                gap = max(gap, self.cast(a)["body_hw"] + self.cast(b)["body_hw"] + 10)   # (run 49089935291: cat inside dog)
            # bodies overlap on screen (same spot, or one standing right in front of the other one higher up)
            if abs(st["x"] - x) < gap * (0.9 if space > 10 else 0.8) and (y - ha) < st["y"] and (st["y"] - hb) < y:
                return b
        return None

    def arrive_x(self, a: str, tx: float, ty: float, from_x: float, side_hint: int = 0, surf: str | None = None,
                 tight: bool = False) -> float | None:
        """Two characters never stand on the same spot: the newcomer stops beside the other one, on the same surface.
        On open floor they keep SPACE px of clear floor between them (no pile-ups on screen); tight (walking up to take or
        reach something) and furniture (sofa seats, a counter) keep the old close spacing.
        None = no room (e.g. the narrow counter is taken)."""
        space = 10 if tight or (surf and surf in self.surfaces) else SPACE
        if space > 10:   # the wide gap only when it costs a short step: never so far that the mark's prop is out of reach
            near = self.arrive_x(a, tx, ty, from_x, side_hint, surf, tight=True)
            wide = self._arrive(a, tx, ty, from_x, side_hint, surf, space)
            if near is None or (wide is not None and abs(wide - tx) <= abs(near - tx) + 130):
                return wide if wide is not None else near
            return near
        return self._arrive(a, tx, ty, from_x, side_hint, surf, space)

    def _arrive(self, a: str, tx: float, ty: float, from_x: float, side_hint: int, surf: str | None, space: float) -> float | None:
        x0, x1 = self.extent(surf)
        hw_a = self.cast(a).get("half_w", self.cast(a)["h"] * 0.45) * 0.9
        lo, hi = (hw_a, W - hw_a) if 0 <= tx <= W else (-400.0, W + 400.0)   # on screen: never cut by the frame edge
        if 0 <= tx <= W:
            tx = min(max(tx, lo), hi)
        lo, hi = max(lo, x0), min(hi, x1)
        side = side_hint or (-1 if from_x < tx else 1)
        if from_x == tx and not side_hint:
            side = 1 if tx < W / 2 else -1
        cands = [tx]
        ha = self.cast(a)["h"]
        for b, st in self.actors.items():
            if b == a or st.get("gone") or abs(st["y"] - ty) > 400:
                continue
            gap = min(self.cast(a).get("half_w", ha * 0.45) + self.cast(b).get("half_w", self.cast(b)["h"] * 0.45) + space, 360 if space > 10 else 330)
            if "body_hw" in self.cast(a) and "body_hw" in self.cast(b):
                bw = self.cast(a)["body_hw"] + self.cast(b)["body_hw"] + 10
                # walking up to take something (tight) may close in to what _overlaps allows: a dog can then snatch from the cat
                gap = max(gap, bw * 0.8 + 2 if space <= 10 else bw / 0.8 + 2)
            cands += [st["x"] + side * gap, st["x"] - side * gap]
        # a big prop on the floor (box, vacuum) is in the way too: stand beside it, never inside or on it
        # (run 49082354735: Zoe walked to the box's mark and seemed to stand on the box)
        def in_big(x: float) -> bool:
            for q, pr in self.props.items():
                d = self.S["props"][q]
                if d["size"] != "big" or pr["holder"] or pr.get("eaten"):
                    continue
                qx, qy = self.prop_pos(q, self.t)
                if abs(qy - ty) < 40 and abs(qx - x) < d["w"] / 2 + self.cast(a).get("half_w", ha * 0.45) * 0.6:
                    return True
            return False
        for q, pr in self.props.items():
            d = self.S["props"][q]
            if d["size"] == "big" and not pr["holder"]:
                qx, qy = self.prop_pos(q, self.t)
                if abs(qy - ty) < 40:
                    off = d["w"] / 2 + self.cast(a).get("half_w", ha * 0.45) * 0.6 + 8
                    cands += [qx + side * off, qx - side * off]
        # nearest free spot first, on the side the newcomer comes from (12-17: Waffles brought the ball back to Rex and
        # stopped beside Leo on the far side of the yard, because Leo came first in the cast list)
        cands = cands[:1] + sorted(cands[1:], key=lambda x: (abs(x - tx), 0 if (x - tx) * side >= 0 else 1))
        cands = [x for x in cands if not in_big(x)] + [x for x in cands if in_big(x)]
        for x in cands:
            if lo - 1e-6 <= x <= hi + 1e-6 and not self._overlaps(a, x, ty, space):
                for q, pr in self.props.items():   # do not stand on top of a small prop either
                    if pr["holder"] or pr["eaten"] or self.S["props"][q]["size"] == "big":
                        continue
                    qx, qy = self.prop_pos(q, self.t)
                    if abs(qx - x) < 60 and abs(qy - ty) < 40:
                        nx = x + side * (self.S["props"][q]["w"] / 2 + ha * 0.3)
                        if lo <= nx <= hi and not self._overlaps(a, nx, ty, space):
                            return nx
                        nx = x - side * (self.S["props"][q]["w"] / 2 + ha * 0.3)
                        if lo <= nx <= hi and not self._overlaps(a, nx, ty, space):
                            return nx
                return x
        return None

    # ---------- start ----------
    def _start(self) -> None:
        ep, S = self.ep, self.S
        start = ep.get("start") or {}
        if not isinstance(start, dict):
            self.errs.append("start must be an object {name: mark}")
            return
        hero = S["hero"]
        if hero not in start:
            self.err("start", f"the hero {hero} must be in the episode")
        if not S.get("directed") and not any(r in start for r in S["rivals"]):
            self.err("start", f"at least one of {S['rivals']} must be in the episode")
        # a wearable can start on someone's head: {"beanie": "on:mia"} (placed after the actors below)
        worn = {n: m[3:] for n, m in start.items() if isinstance(m, str) and m.startswith("on:") and self.is_prop(n)}
        start = {n: m for n, m in start.items() if n not in worn}
        # props first (actors may stand on prop surfaces)
        for name, m in start.items():
            if self.is_prop(name):
                if m not in self.marks:
                    self.err("start", f"{name} starts at unknown mark {m!r}; marks: {sorted(self.marks)}")
                    continue
                if self.marks[m]["surf"] == "air":
                    self.err("start", f"prop {name} cannot start in the air ({m})")
                    continue
                self.props[name] = {"holder": None, "broken": False, "eaten": False, "on": False, "home": m, "mark": m}
                self.pstate[name] = [(0.0, 0)]
        for name, m in start.items():
            if self.is_prop(name) and name in self.props:
                mk = self.marks[m]
                sf = self.surfaces.get(mk["surf"])
                if sf and sf["prop"] in self.props and sf["prop"] != name:
                    hx, hy = self.marks[sf["home"]]["x"], self.marks[sf["home"]]["y"]
                    self.anchors[name] = [(0.0, ("on", sf["prop"], mk["x"] - hx, mk["y"] - hy))]
                elif sf:
                    self.err("start", f"{name} starts on the {sf['prop']}, which is not in the episode")
                    self.anchors[name] = [(0.0, ("at", float(mk["x"]), float(mk["y"])))]
                else:
                    self.anchors[name] = [(0.0, ("at", float(mk["x"]), float(mk["y"])))]
        # props that share a mark are spread a little so they do not overlap
        seen: dict[str, int] = {}
        for name in list(self.props):
            m = self.props[name]["home"]
            i = seen.get(m, 0)
            seen[m] = i + 1
            if i:
                a = self.anchors[name][0][1]
                off = 90 * ((i + 1) // 2) * (1 if i % 2 else -1)
                self.anchors[name][0] = (0.0, (a[0], a[1] + off, *a[2:]) if a[0] == "at" else (a[0], a[1], a[2] + off, a[3]))
        for name, m in start.items():
            if self.is_prop(name):
                continue
            if not self.is_actor(name):
                self.err("start", f"{name!r} is not a character or prop of this series")
                continue
            if m not in self.marks:
                self.err("start", f"{name} starts at unknown mark {m!r}; marks: {sorted(self.marks)}")
                continue
            c = self.cast(name)
            if c.get("fixed") and m != c.get("home"):
                self.err("start", f"{name} is fixed to the wall and can only be at mark {c.get('home')!r}")
                continue
            if self.marks[m]["surf"] == "air" and not c.get("can_fly"):
                self.err("start", f"{name} cannot fly, so it cannot start at {m}")
                continue
            if c.get("fixed") is None and self.marks[m]["surf"] == "wall":
                self.err("start", f"only fixed characters live on mark {m}")
                continue
            msg = self.surface_ok(m)
            if msg:
                self.err("start", msg)
                continue
            x, y = self.mark_pos(m)
            x = self.arrive_x(name, x, y, x - 1, surf=self.marks[m]["surf"])
            if x is None:
                self.err("start", f"no room for {name} at {m} (someone else stands there)")
                continue
            self.actors[name] = {"mark": m, "x": x, "y": y, "surf": self.marks[m]["surf"], "facing": 1 if x < W / 2 else -1,
                                 "held": None, "hidden": False, "gone": False, "rest": "fly" if self.marks[m]["surf"] == "air" else "idle"}
            self.segs[name] = []
            self.exprs[name] = [(0.0, "smug" if name in S["rivals"] and name != "tap" else "neutral")]
        for name, who in worn.items():
            if not S["props"][name].get("wearable"):
                self.err("start", f"{name} is not wearable, so it cannot start on:{who}")
            elif who not in self.actors:
                self.err("start", f"{name} starts on {who}, who is not in the episode")
            else:
                self.props[name] = {"holder": who, "broken": False, "eaten": False, "on": False, "home": None, "mark": None}
                self.pstate[name] = [(0.0, 0)]
                self.anchors[name] = [(0.0, ("worn", who))]
        for lead in [hero] + [r for r in S["rivals"] if r in self.actors][:1]:
            st = self.actors.get(lead)
            if st and not self.onscreen(st["x"], st["y"] - 10):
                self.err("start", f"{lead} must be on screen in the first second (not at an off_ mark)")
        lead2 = next((r for r in S["rivals"] if r in self.actors), None)
        if hero in self.actors and lead2 and abs(self.actors[hero]["x"] - self.actors[lead2]["x"]) > max(700, 0.55 * W):
            self.err("start", f"{hero} and {lead2} start too far apart to read as a conflict in the first second; start them closer")
        # face each other at the start
        names = list(self.actors)
        for a in names:
            others = [b for b in names if b != a]
            if others:
                o = self.actors[others[0]]
                self.actors[a]["facing"] = 1 if o["x"] >= self.actors[a]["x"] else -1
        self.start_facing = {a: st["facing"] for a, st in self.actors.items()}
        self.start_pos = {a: (st["x"], st["y"]) for a, st in self.actors.items()}

    # ---------- run ----------
    def run(self) -> None:
        if not self.set:
            return
        beats = self.ep.get("beats")
        if not isinstance(beats, list):
            self.errs.append("beats must be a list")
            return
        if not MIN_BEATS <= len(beats) <= MAX_BEATS:
            self.errs.append(f"need {MIN_BEATS}-{MAX_BEATS} beats, got {len(beats)}")
        for bi, b in enumerate(beats):
            acts = b.get("actions") if isinstance(b, dict) else None
            if not isinstance(acts, list) or not acts:
                self.err(f"beat {bi + 1}", "needs a non-empty actions list")
                continue
            if len([a for a in acts if not (isinstance(a, dict) and a.get("verb") in ("sfx", "camera_zoom"))]) > 9:
                self.err(f"beat {bi + 1}", f"at most 8 actions per beat, got {len(acts)}")   # told 8, allowed 9 (+ auto walk-ins)
            b0 = self.t
            prev_start = self.t
            end = self.t
            for ai, a in enumerate(acts):
                where = f"beat {bi + 1} action {ai + 1}"
                if not isinstance(a, dict) or a.get("verb") not in VERBS:
                    self.err(where, f"unknown verb {a.get('verb') if isinstance(a, dict) else a!r}; verbs: {sorted(VERBS)}")
                    continue
                if bi == 0 and ai == 0 and a["verb"] not in VISIBLE:
                    self.err(where, "the first action must be a visible action by a character (the conflict in second one), "
                                    "not a pause/sfx/camera move")
                t0 = prev_start if (a.get("together") and ai > 0) else end if ai else self.t
                if a.get("together") and ai == 0 and bi > 0:
                    t0 = self.beats[-1]["t0"] if self.beats else self.t
                self.t = t0
                d = self.act(a, where, t0)
                bad = director.check(a, self.S)
                if bad:
                    self.err(where, bad)
                self.acts_t.append((a, t0, t0 + d))
                prev_start = t0
                end = max(end, t0 + d)
                self.t = end
            self.beats.append({"t0": round(b0, 3), "t1": round(end, 3), "what": str(b.get("what", ""))[:120]})
            if end - b0 > (11 if W > H else 9) + (4 if any(isinstance(a, dict) and a.get("line") for a in acts) else 0):   # told 9 s; the 16:9 episode tolerates 11 (run 49084408679 lost a story at 9.6 s)
                self.err(f"beat {bi + 1}", f"too long ({end - b0:.1f} s); keep each beat under 9 s")
        total = self.t + END_HOLD
        spoken = any(f["k"] == "say" for f in self.fx)   # lines take time: a spoken episode may run to 57 s (a Short stays under 60)
        top = 70 if self.S.get("directed") else MAX_S + ((17 if spoken else 5) if W > H else 0)   # directed: writer.pace_errors measures the finished film
        if not MIN_S <= total <= top:   # the 16:9 episode may run to 45 s
            self.errs.append(f"episode runs {total:.1f} s; it must be {MIN_S:.0f}-{top if self.S.get('directed') else MAX_S:.0f} s "
                             "(use dur on react/pause beats or add/remove actions)")
        if beats and isinstance(beats[-1], dict):
            last = [a for a in beats[-1].get("actions", []) if isinstance(a, dict)]
            if not any(a.get("verb") in ("react", "eat", "slip", "prop_break") for a in last):
                self.errs.append("the last beat must end on a visible button gag (a react, slip, eat or prop_break)")
        self.total = total

    # ---------- verbs ----------
    def _actor(self, a: dict, key: str, where: str, movable: bool = False) -> str | None:
        n = a.get(key)
        if not self.is_actor(n):
            self.err(where, f"{key} {n!r} is not a character; cast: {sorted(self.S['cast'])}")
            return None
        if n not in self.actors:
            self.err(where, f"{n} is not in this episode (add it to start)")
            return None
        if movable and self.cast(n).get("fixed"):
            self.err(where, f"{n} is fixed to the wall and cannot move; it can only react")
            return None
        return n

    def _prop(self, a: dict, key: str, where: str) -> str | None:
        n = a.get(key)
        if not self.is_prop(n):
            self.err(where, f"{key} {n!r} is not a prop; props: {sorted(self.S['props'])}")
            return None
        if n not in self.props:
            self.err(where, f"prop {n} is not in this episode (add it to start)")
            return None
        if self.props[n]["eaten"]:
            self.err(where, f"{n} was already eaten")
            return None
        return n

    def _dur(self, a: dict, default: float, lo: float, hi: float) -> float:
        d = a.get("dur")
        if isinstance(d, (int, float)) and not isinstance(d, bool):
            return float(min(hi, max(lo, d)))
        return default

    def _expr_opt(self, a: dict, actor: str | None, where: str, t: float) -> None:
        e = a.get("expr")
        if e is None or actor is None:
            return
        if e not in EXPRS:
            self.err(where, f"expression {e!r} not in {EXPRS}")
            return
        self.set_expr(actor, t, e)

    def act(self, a: dict, where: str, t0: float) -> float:
        v = a["verb"]
        req, opt, _ = VERBS[v]
        for k in req:
            if k not in a:
                self.err(where, f"{v} needs {k}")
                return 0.3
        for k in a:
            if k not in req + opt + COMMON:
                self.err(where, f"{v} has unknown field {k!r} (allowed: {req + opt + COMMON})")
        d = getattr(self, "v_" + v)(a, where, t0)
        for n, st in self.actors.items():   # the pose each character rests in after its latest segment
            if self.segs[n] and "rest" not in self.segs[n][-1]:
                self.segs[n][-1]["rest"] = "fly" if self.cast(n).get("flier_only") else st["rest"]
        return d

    def _walk_closer(self, n: str, tx: float, t0: float, reach: float = 450) -> float:
        """Walk along the current surface until a jump to tx is in reach (run 49026466784: stories failed on
        "too far to jump; walk closer first" when the walk was obvious). Returns the walk's seconds (0 = none)."""
        st, c = self.actors[n], self.cast(n)
        if abs(tx - st["x"]) <= 600 or st["surf"] == "air":
            return 0.0
        x0, x1 = self.extent(st["surf"])
        nx = min(max(tx - math.copysign(reach, tx - st["x"]), x0), x1)
        if abs(tx - nx) > 620 or abs(nx - st["x"]) < 2:
            return 0.0
        d = max(0.5, abs(nx - st["x"]) / c["speed"].get("walk", 200)) + 0.2
        if any(sg["t0"] < t0 + d - 1e-6 and t0 < sg["t1"] - 1e-6 for sg in self.segs.get(n, [])):
            return 0.0
        facing = 1 if nx > st["x"] else -1
        self.seg(n, k="move", gait="walk", t0=t0, t1=t0 + d, fr=(st["x"], st["y"]), to=(nx, st["y"]), facing=facing)
        st.update(x=nx, facing=facing, hidden=False, rest="idle")
        return d

    def _move(self, n: str, to: str, where: str, t0: float, gait: str, fly: bool = False) -> float | None:
        st, c = self.actors[n], self.cast(n)
        if to not in self.marks:
            self.err(where, f"unknown mark {to!r}; marks: {sorted(self.marks)}")
            return None
        msg = self.surface_ok(to)
        if msg:
            self.err(where, msg)
            return None
        mk = self.marks[to]
        if not fly:
            if mk["surf"] == "air":
                self.err(where, f"{n} cannot walk into the air ({to}); use fly_to (fliers) or jump")
                return None
            if mk["surf"] != st["surf"]:
                tx, ty = self.mark_pos(to)
                if mk["surf"] != "wall" and st["surf"] != "air" and st["y"] - ty <= c["jump_h"]:
                    w = self._walk_closer(n, tx, t0)
                    if abs(tx - st["x"]) <= 620:   # a hop up/down, automatically (after a walk closer when needed)
                        return w + self.v_jump({"verb": "jump", "actor": n, "to": to}, where, t0 + w)
                self.err(where, f"{to} is on a different surface ({mk['surf']}) than {n} ({st['surf']}) and too high to jump"
                                + ("; use fly_to" if c.get("can_fly") else ""))
                return None
        tx, ty = self.mark_pos(to)
        tx = self.arrive_x(n, tx, ty, st["x"], surf=mk["surf"])
        if tx is None:
            self.err(where, f"no room for {n} at {to}: someone already stands there")
            return None
        dist = math.hypot(tx - st["x"], ty - st["y"])
        if fly:
            sp = c["speed"].get("fly", 500)
            if st["held"] and self.S["props"][st["held"]]["size"] == "big":
                sp *= 0.4   # hauling something heavy: slow, straining flight (and readable)
                self.events.append((t0 + 0.3 + 0.5 * max(0.5, math.hypot(*(p - q for p, q in zip(self.mark_pos(to), (st["x"], st["y"])))) / sp), f"{n} carries {st['held']}"))
        else:
            if gait not in ("walk", "run", "sneak"):
                self.err(where, f"gait must be walk, run or sneak, not {gait!r}")
                gait = "walk"
            sp = c["speed"].get(gait, 200)
        d = max(0.5, dist / sp) + 0.3
        if self.busy(n, t0, t0 + d, where):
            return None
        fx_, fy_ = st["x"], st["y"]
        facing = st["facing"] if abs(tx - fx_) < 2 else (1 if tx > fx_ else -1)
        self.seg(n, k="fly" if fly else "move", gait="fly" if fly else gait, t0=t0, t1=t0 + d, fr=(fx_, fy_), to=(tx, ty), facing=facing)
        st.update(mark=to, x=tx, y=ty, surf=mk["surf"], facing=facing, hidden=False, gone=not self.onscreen(tx, ty - 10),
                  rest="fly" if mk["surf"] == "air" else "idle")
        return d

    def v_walk_to(self, a, where, t0):
        n = self._actor(a, "actor", where, movable=True)
        if not n:
            return 0.3
        if self.cast(n).get("flier_only"):
            self.err(where, f"{n} only flies; use fly_to")
            return 0.3
        if self.actors[n]["surf"] == "air":
            self.err(where, f"{n} is in the air; use fly_to to land")
            return 0.3
        self._expr_opt(a, n, where, t0)
        d = self._move(n, a["to"], where, t0, a.get("gait", "walk"))
        if d and a.get("gait") == "run":
            self.add_fx("lines", t0 + 0.15, t0 + d - 0.2, actor=n)
        return d or 0.3

    def v_fly_to(self, a, where, t0):
        n = self._actor(a, "actor", where, movable=True)
        if not n:
            return 0.3
        if not self.cast(n).get("can_fly"):
            self.err(where, f"{n} cannot fly; use walk_to or jump")
            return 0.3
        self._expr_opt(a, n, where, t0)
        d = self._move(n, a["to"], where, t0, "fly", fly=True)
        if d:
            self.cue(t0 + 0.05, "whoosh", dur=0.3)
        return d or 0.3

    def v_jump(self, a, where, t0):
        n = self._actor(a, "actor", where, movable=True)
        if not n:
            return 0.3
        st, c = self.actors[n], self.cast(n)
        if c.get("flier_only") or st["surf"] == "air":
            self.err(where, f"{n} is flying; use fly_to")
            return 0.3
        self._expr_opt(a, n, where, t0)
        to = a.get("to")
        w = 0.0
        if to is None:
            d = 0.85
            if self.busy(n, t0, t0 + d, where):
                return 0.3
            self.seg(n, k="jump", t0=t0, t1=t0 + d, fr=(st["x"], st["y"]), to=(st["x"], st["y"]), facing=st["facing"], apex=150)
        else:
            if to not in self.marks:
                self.err(where, f"unknown mark {to!r}")
                return 0.3
            msg = self.surface_ok(to)
            if msg:
                self.err(where, msg)
                return 0.3
            if self.marks[to]["surf"] in ("air", "wall"):
                self.err(where, f"{n} cannot jump into {to} ({self.marks[to]['surf']})")
                return 0.3
            tx, ty = self.mark_pos(to)
            w = self._walk_closer(n, tx, t0) if st["y"] - ty <= self.cast(n)["jump_h"] else 0.0
            t0 += w
            tx = self.arrive_x(n, tx, ty, st["x"], surf=self.marks[to]["surf"], tight=True)   # a jump lands where it aimed
            if tx is None:
                self.err(where, f"no room for {n} at {to}: someone already stands there")
                return 0.3
            up = st["y"] - ty
            if up > c["jump_h"]:
                self.err(where, f"{to} is {up:.0f} px up; {n} can jump at most {c['jump_h']} px")
                return 0.3
            if abs(tx - st["x"]) > 620:
                self.err(where, f"{to} is too far to jump from where {n} is; walk closer first")
                return 0.3
            d = 0.95 + abs(tx - st["x"]) / 1400
            if self.busy(n, t0, t0 + d, where):
                return 0.3
            facing = st["facing"] if abs(tx - st["x"]) < 2 else (1 if tx > st["x"] else -1)
            self.seg(n, k="jump", t0=t0, t1=t0 + d, fr=(st["x"], st["y"]), to=(tx, ty), facing=facing, apex=max(0, up) + 140)
            st.update(mark=to, x=tx, y=ty, surf=self.marks[to]["surf"], facing=facing, hidden=False, rest="idle")
        self.cue(t0 + 0.16, "boing", actor=n)
        self.cue(t0 + d - 0.18, "thud", actor=n, soft=True)
        self.add_fx("dust", t0 + d - 0.18, t0 + d + 0.35, st["x"], st["y"])
        return d + (w if to is not None else 0.0)

    def v_slip(self, a, where, t0):
        n = self._actor(a, "actor", where, movable=True)
        if not n:
            return 0.3
        st = self.actors[n]
        if st["surf"] == "air" or self.cast(n).get("flier_only"):
            self.err(where, f"{n} is flying and cannot slip")
            return 0.3
        d = self._dur(a, 1.8, 1.4, 3.0)
        if self.busy(n, t0, t0 + d, where):
            return 0.3
        self.events.append((t0 + 0.5, f"{n} slips"))
        self.focus.append((t0, t0 + d, [n]))
        self.seg(n, k="slip", t0=t0, t1=t0 + d, fr=(st["x"], st["y"]), to=(st["x"], st["y"]), facing=st["facing"])
        self.set_expr(n, t0, "shocked")
        self.set_expr(n, t0 + 0.4 * d, "dizzy")
        if a.get("expr") in EXPRS:
            self.set_expr(n, t0 + d - 0.05, a["expr"])
        self.cue(t0, "slide_up")
        self.cue(t0 + 0.3, "thud", actor=n)
        self.cue(t0 + 0.4, "twinkle")
        self.add_fx("stars", t0 + 0.35, t0 + d, actor=n)
        self.add_fx("dust", t0 + 0.28, t0 + 0.7, st["x"], st["y"])
        self.shakes.append({"t": t0 + 0.3, "amp": 10, "dur": 0.3})
        if st["held"]:   # a held prop goes flying
            p = st["held"]
            px, py = st["x"] + st["facing"] * 160, st["y"]
            self.anchors[p].append((t0 + 0.1, ("fly", t0 + 0.1, t0 + 0.6, (st["x"], st["y"] - 200), (px, py), 220)))
            self.anchors[p].append((t0 + 0.6, ("at", px, py)))
            self.props[p]["holder"] = None
            st["held"] = None
        return d

    # ---------- automatic approach / drop (cartoon common sense the writer does not have to spell out) ----------
    def _surface_at(self, x: float, y: float, prop: str | None = None) -> str | None:
        if prop and self.props.get(prop, {}).get("mark"):
            return self.marks[self.props[prop]["mark"]]["surf"]
        best = None
        for m, mk in self.marks.items():
            if mk["surf"] in ("air",) or self.surface_ok(m):
                continue
            mx, my = self.mark_pos(m)
            if abs(my - y) < 25 and (best is None or abs(mx - x) < best[0]):
                best = (abs(mx - x), mk["surf"])
        return best[1] if best else None

    def _approach(self, n: str, ox: float, oy: float, ow: float, where: str, t0: float, prop: str | None = None) -> float | None:
        """walk, hop or fly next to a thing standing at (ox, oy). Returns the seconds it took, None if impossible."""
        st, c = self.actors[n], self.cast(n)
        if c.get("fixed"):
            return None
        surf = self._surface_at(ox, oy, prop)
        side = -1 if st["x"] < ox else 1
        gx = None
        for sd in (side, -side):   # the near side first; if someone stands there, the far side
            g = min(max(ox + sd * (ow / 2 + c["h"] * 0.3), 40), W - 40)
            g2 = self.arrive_x(n, g, oy, st["x"], side_hint=sd, surf=surf, tight=True)
            if g2 is not None and abs(g2 - ox) - ow / 2 <= c["reach"]:
                gx = g2
                break
        if gx is None:
            return None
        w0 = 0.0
        if (surf and surf != st["surf"] and surf not in ("air", "wall") and st["surf"] != "air" and not c.get("flier_only")
                and st["y"] - oy <= c["jump_h"] and abs(gx - st["x"]) > 620):
            w0 = self._walk_closer(n, gx, t0)   # too far to hop up there: walk closer first, then hop
            t0 += w0
        dist = math.hypot(gx - st["x"], oy - st["y"])
        if surf and surf == st["surf"] and surf not in ("air", "wall") and not c.get("flier_only"):
            k, d = "move", max(0.5, abs(gx - st["x"]) / c["speed"].get("walk", 200)) + 0.3
        elif (surf and surf not in ("air", "wall") and not c.get("flier_only") and st["surf"] != "air"
              and st["y"] - oy <= c["jump_h"] and abs(gx - st["x"]) <= 620):
            k, d = "jump", 0.95 + abs(gx - st["x"]) / 1400
        elif c.get("can_fly"):
            k, d = "fly", max(0.5, dist / c["speed"].get("fly", 500)) + 0.3
        else:
            return None
        if self.busy(n, t0, t0 + d, where):
            return None
        facing = st["facing"] if abs(gx - st["x"]) < 2 else (1 if gx > st["x"] else -1)
        if k == "jump":
            self.seg(n, k="jump", t0=t0, t1=t0 + d, fr=(st["x"], st["y"]), to=(gx, oy), facing=facing, apex=max(0, st["y"] - oy) + 140)
            self.cue(t0 + 0.16, "boing", actor=n)
            self.cue(t0 + d - 0.18, "thud", actor=n, soft=True)
        else:
            self.seg(n, k=k, gait="fly" if k == "fly" else "walk", t0=t0, t1=t0 + d, fr=(st["x"], st["y"]), to=(gx, oy), facing=facing)
        landed_air = k == "fly" and (not surf or surf == "air")
        st.update(x=gx, y=oy, surf=surf if surf else st["surf"], facing=facing, hidden=False,
                  mark=self.props[prop]["mark"] if prop and self.props.get(prop) else None,
                  rest="fly" if landed_air or c.get("flier_only") else "idle")
        self.segs[n][-1]["rest"] = st["rest"]
        return d + w0

    def _drop(self, n: str, t0: float) -> None:
        """a character that needs its hands lets go of what it holds (it falls next to it)"""
        st = self.actors[n]
        p = st["held"]
        if not p:
            return
        if st["surf"] == "air":
            ground = max((self.mark_pos(m)[1] for m, mk in self.marks.items() if mk["surf"] not in ("air", "wall")
                          and not m.startswith("off_") and not self.surface_ok(m)), default=H - 200)
            land = (st["x"], ground)
        else:
            land = (st["x"] + (70 if st["x"] < W / 2 else -70), st["y"])   # falls towards the middle of the frame
        self.anchors[p].append((t0, ("fly", t0, t0 + 0.35, None, land, 30)))
        self.anchors[p].append((t0 + 0.35, ("at", land[0], land[1])))
        self.props[p].update(holder=None, mark=None)
        st["held"] = None
        self.cue(t0 + 0.35, "thud", soft=True)

    def _reach_or_approach(self, n: str, p: str, where: str, t0: float) -> float | None:
        P = self.S["props"][p]
        px, py = self.prop_pos(p, t0)
        if self.can_reach(n, px, py, P["h"], P["w"], p):
            return 0.0
        d = self._approach(n, px, py, P["w"], where, t0, p)
        if d is None:
            surf = self._surface_at(px, py, p)
            blocker = next((b for b, sb in self.actors.items() if b != n and sb["surf"] == surf and abs(sb["x"] - px) < 250), None)
            if blocker and surf in self.surfaces or (blocker and self.extent(surf)[1] - self.extent(surf)[0] < 400):
                self.err(where, f"no room next to {p} for {n}: {blocker} stands there (move {blocker} away first, or let {blocker} act)")
                return None
        if d is None or not self.can_reach(n, px, py, P["h"], P["w"], p):
            self.err(where, f"{n} cannot get to {p} (it is out of reach and {n} cannot walk, jump or fly there); "
                            f"move {n} first (nearest mark to {p}: {self.nearest_mark(px, py, n)})")
            return None
        return d

    def v_grab(self, a, where, t0):
        n = self._actor(a, "actor", where, movable=False)
        p = self._prop(a, "prop", where)
        if not n or not p:
            return 0.3
        st, c, P = self.actors[n], self.cast(n), self.S["props"][p]
        if c.get("lift") in (None, "none"):
            self.err(where, f"{n} has no hands and cannot grab")
            return 0.3
        if P["size"] == "big" and c.get("lift") != "big":
            self.err(where, f"{p} is too big for {n} to lift")
            return 0.3
        holder = self.props[p]["holder"]
        if holder == n and st["held"] == p:
            self.err(where, f"{n} already holds {p}")
            return 0.3
        if holder == n:   # taking off what you wear (it goes into your hand)
            holder = None
        for b, sb in self.actors.items():
            if b != n and sb["surf"] in self.surfaces and self.surfaces[sb["surf"]]["prop"] == p:
                self.err(where, f"{b} is standing on the {p}; it cannot be carried off now")
                return 0.3
        t_start = t0
        if st["held"]:
            self._drop(n, t0)
        if holder:
            ho = self.actors[holder]
            if math.hypot(ho["x"] - st["x"], ho["y"] - st["y"]) > c["reach"] + 0.6 * self.cast(holder)["h"] + 60:
                # a snatch reaches across the holder's body: a wide dog stops a body-width away (arrive_x keeps them apart),
                # so the reach counts from the holder's side, not its middle (12-17: Waffles could never take a cupcake from Rex)
                d0 = self._approach(n, ho["x"], ho["y"], self.cast(holder)["h"] * 0.6 + 120, where, t0)
                if d0 is None:
                    self.err(where, f"{holder} holds {p} and {n} cannot get to {holder}")
                    return 0.3
                t0 += d0
        else:
            d0 = self._reach_or_approach(n, p, where, t0)
            if d0 is None:
                return 0.3
            t0 += d0
        d = 0.65
        if self.busy(n, t0, t0 + d, where):
            return 0.3
        px, _ = self.prop_pos(p, t0) if not holder else (self.actors[holder]["x"], 0)
        facing = st["facing"] if abs(px - st["x"]) < 20 else (1 if px > st["x"] else -1)
        self._expr_opt(a, n, where, t0)
        self.seg(n, k="grab", t0=t0, t1=t0 + d, fr=(st["x"], st["y"]), to=(st["x"], st["y"]), facing=facing)
        st["facing"] = facing
        if holder:
            if self.actors[holder]["held"] == p:
                self.actors[holder]["held"] = None
            self.set_expr(holder, t0 + 0.3, "shocked")
        if P["size"] == "big" and not holder:
            px, py = self.prop_pos(p, t0)
            self.anchors[p].append((t0 + 0.3, ("held", n, px - st["x"], st["y"])))
            self.props[p]["mark"] = None
        else:
            self.anchors[p].append((t0 + 0.3, ("held", n)))
        self.props[p]["holder"] = n
        self.props[p]["mark"] = None
        st["held"] = p
        self.cue(t0 + 0.3, "pop")
        self.events.append((t0 + 0.4, f"{n} takes {p}" + (f" from {holder}" if holder else "")))   # a key panel for the judges
        self.focus.append((t0, t0 + d, [n, p] + ([holder] if holder else [])))
        return d + (t0 - t_start)

    def _target_xy(self, at, where) -> tuple[float, float, str | None] | None:
        if self.is_actor(at) and at in self.actors:
            st = self.actors[at]
            return st["x"], st["y"], at
        if isinstance(at, str) and at in self.marks:
            if self.marks[at]["surf"] in ("air",):
                self.err(where, f"cannot throw at {at}: nothing to land on in the air")
                return None
            msg = self.surface_ok(at)
            if msg:
                self.err(where, msg)
                return None
            x, y = self.mark_pos(at)
            return x, y, None
        if self.is_prop(at) and at in self.props and not self.props[at]["eaten"]:
            if self.props[at]["holder"]:
                h = self.actors[self.props[at]["holder"]]
                return h["x"], h["y"], self.props[at]["holder"]
            x, y = self.prop_pos(at, self.t)
            return x, y, "prop:" + at
        self.err(where, f"target {at!r} is not a character, prop or mark in the episode")
        return None

    def v_throw(self, a, where, t0):
        n = self._actor(a, "actor", where)
        p = self._prop(a, "prop", where)
        if not n or not p:
            return 0.3
        st = self.actors[n]
        if self.props[p]["holder"] != n:
            self.err(where, f"{n} must grab {p} before throwing it")
            return 0.3
        tg = self._target_xy(a.get("at"), where)
        if not tg:
            return 0.3
        tx, ty, ta = tg
        if ta == n:
            self.err(where, f"{n} cannot throw at itself")
            return 0.3
        tprop = ta[5:] if ta and ta.startswith("prop:") else None
        if tprop:
            ta = None
            if tprop == p:
                self.err(where, f"cannot throw {p} at itself")
                return 0.3
        d = 0.95
        if self.busy(n, t0, t0 + d, where):
            return 0.3
        facing = st["facing"] if abs(tx - st["x"]) < 20 else (1 if tx > st["x"] else -1)
        self._expr_opt(a, n, where, t0)
        self.seg(n, k="throw", t0=t0, t1=t0 + d, fr=(st["x"], st["y"]), to=(st["x"], st["y"]), facing=facing)
        st["facing"] = facing
        rel = t0 + 0.45
        self.events.append((t0 + 0.4, f"{n} throws {p}"))
        self.focus.append((t0, t0 + 0.45 + 0.9, [n] + ([ta] if ta and not ta.startswith("prop:") else []) + ([ta[5:]] if ta and ta.startswith("prop:") else [])))
        dist = math.hypot(tx - st["x"], ty - st["y"])
        fl = min(0.9, max(0.35, dist / 1500))
        hit_y = ty - (self.cast(ta)["h"] * 0.6 if ta else 0)
        land = (tx + (facing * 70 if ta else 0), ty)
        if ta and self.cast(ta).get("fixed"):   # things thrown at a wall fixture stick on it (a towel drapes over the tap)
            hit_y = ty - self.cast(ta)["h"] * 0.35
            land = (tx, ty + 10)
        self.anchors[p].append((rel, ("fly", rel, rel + fl, None, (tx, hit_y), 160 + dist * 0.15)))
        self.anchors[p].append((rel + fl, ("at", land[0], land[1])))
        self.props[p]["holder"] = None
        self.props[p]["mark"] = None if ta else a.get("at")
        st["held"] = None
        self.cue(rel - 0.05, "whoosh", dur=fl)
        self.events.append((rel + fl + 0.05, f"{p} hits {ta or tprop or 'the ground'}"))
        if ta and self.cast(ta).get("fixed") and self.S["props"][p].get("cover"):
            self.cue(rel + fl, "pop")   # draped over it: covered, not hurt
            self.set_expr(ta, rel + fl, "shocked")
        elif ta and self.S["props"][p].get("soaks"):   # a bucket of water: no knock on the head, a soaking
            self.set_expr(ta, rel + fl, "shocked")
            self.cue(rel + fl, "splash")
            self.add_fx("splash", rel + fl, rel + fl + 0.7, tx, hit_y)
            self.add_fx("wet", rel + fl + 0.1, rel + fl + 9.0, actor=ta)
            self.events.append((rel + fl + 0.2, f"{ta} soaked"))
            self.shakes.append({"t": rel + fl, "amp": 12, "dur": 0.3})
        elif ta:
            self.hits.append({"actor": ta, "t": rel + fl, "dir": facing})
            self.set_expr(ta, rel + fl, "dizzy")
            self.cue(rel + fl, "bonk")
            self.add_fx("bang", rel + fl, rel + fl + 0.3, tx, hit_y)
            self.add_fx("stars", rel + fl + 0.1, rel + fl + 1.3, actor=ta)
            self.shakes.append({"t": rel + fl, "amp": 12, "dur": 0.3})
        elif tprop:   # a hit prop rocks; a breakable one breaks
            hp = self.S["props"][tprop]
            self.add_fx("bang", rel + fl, rel + fl + 0.3, tx, ty - hp["h"] * 0.5)
            if hp.get("breakable") and not self.props[tprop]["broken"]:
                self.props[tprop]["broken"] = True
                self.pstate[tprop].append((rel + fl, 1))
                self.cue(rel + fl, "smash" if hp["size"] != "big" else "crash")
                self.add_fx("debris", rel + fl, rel + fl + 0.8, tx, ty - hp["h"] * 0.5)
                self.shakes.append({"t": rel + fl, "amp": 10, "dur": 0.3})
            else:
                self.cue(rel + fl, "bonk")
        else:
            self.cue(rel + fl, "thud", soft=True)
        # the action lasts until the prop lands and 0.5 s more, so the next shot never cuts away from a long throw
        # mid-flight or right on the landing (sprint 2026-12-17: a ball thrown to the gate landed during the dog's
        # close-up and nobody saw where it went; with 0.2 s the next line still cut in 6 frames after the landing)
        return max(d, 0.45 + fl + 0.5)

    def v_place(self, a, where, t0):
        n = self._actor(a, "actor", where)
        p = self._prop(a, "prop", where)
        if not n or not p:
            return 0.3
        st = self.actors[n]
        if self.props[p]["holder"] != n:
            self.err(where, f"{n} must be holding {p} to place it")
            return 0.3
        to = a.get("to")
        if to not in self.marks:
            self.err(where, f"unknown mark {to!r}")
            return 0.3
        mk = self.marks[to]
        if mk["surf"] == "air":
            self.err(where, f"cannot place {p} in the air")
            return 0.3
        msg = self.surface_ok(to)
        if msg:
            self.err(where, msg)
            return 0.3
        tx, ty = self.mark_pos(to)
        plug = None
        if mk["surf"] == "wall":   # plugging the tap etc.: the prop goes into the fixture's spout
            for b, sb in self.actors.items():
                if self.cast(b).get("fixed") and sb.get("mark") == to and self.cast(b).get("plug"):
                    plug = (tx + self.cast(b)["plug"][0], ty + self.cast(b)["plug"][1] + self.S["props"][p]["h"])
        P = self.S["props"][p]
        if not self.can_reach(n, tx, ty, P["h"], P["w"]) and abs(tx - st["x"]) > self.cast(n)["reach"] + 160:
            self.err(where, f"{to} is out of {n}'s reach; move next to it first")
            return 0.3
        sf = self.surfaces.get(mk["surf"])
        if sf and sf["prop"] == p:
            self.err(where, f"cannot place {p} on itself")
            return 0.3
        d = 0.75
        if self.busy(n, t0, t0 + d, where):
            return 0.3
        facing = st["facing"] if abs(tx - st["x"]) < 20 else (1 if tx > st["x"] else -1)
        self._expr_opt(a, n, where, t0)
        self.seg(n, k="place", t0=t0, t1=t0 + d, fr=(st["x"], st["y"]), to=(st["x"], st["y"]), facing=facing)
        st["facing"] = facing
        if sf:
            hx, hy = self.marks[sf["home"]]["x"], self.marks[sf["home"]]["y"]
            anc = ("on", sf["prop"], mk["x"] - hx, mk["y"] - hy)
        else:
            anc = ("at", *(plug or (tx, ty if mk["surf"] != "wall" else ty + 10)))
        self.anchors[p].append((t0 + 0.2, ("fly", t0 + 0.2, t0 + 0.55, None, (tx, ty - P["h"] / 2), 50)))
        self.anchors[p].append((t0 + 0.55, anc))
        self.props[p]["holder"] = None
        self.props[p]["mark"] = to
        st["held"] = None
        self.cue(t0 + 0.55, "clank" if p in ("lid", "kiosk", "alarm_clock") else "pop")
        return d

    def v_wear(self, a, where, t0):
        """a held wearable goes on a head (own, or `on` someone within reach). The wearer counts as its holder, so
        `grab` can snatch it off the head (the comic beanie/cap steal)."""
        n = self._actor(a, "actor", where)
        p = self._prop(a, "prop", where)
        if not n or not p:
            return 0.3
        st = self.actors[n]
        if not self.S["props"][p].get("wearable"):
            self.err(where, f"{p} is not wearable")
            return 0.3
        # a jar is never carried in the mouth: the head goes straight in, and it pops off one head onto the next at full size
        # (houserules 2026-12-18, judge: "a small jar on his nose, then Pepper is suddenly inside the dome")
        cur = self.anchor_at(p, t0)
        dive = bool(self.S["props"][p].get("dive")) and st["held"] != p and (cur[:2] == ("worn", n) or (cur[0] in ("at", "on") and not self.props[p]["holder"]))
        if not dive and (self.props[p]["holder"] != n or st["held"] != p):
            self.err(where, f"{n} must be holding {p} to put it on")
            return 0.3
        on = a.get("on") or n
        t_start = t0
        if not self.is_actor(on) or on not in self.actors:
            self.err(where, f"wear: 'on' must be a character, got {on!r}")
            return 0.3
        if on != n:
            ob = self.actors[on]
            if math.hypot(ob["x"] - st["x"], ob["y"] - st["y"]) > self.cast(n)["reach"] + 0.6 * self.cast(on)["h"] + 60:
                d0 = self._approach(n, ob["x"], ob["y"], self.cast(on)["h"] * 0.6, where, t0)
                if d0 is None:
                    self.err(where, f"{n} cannot get to {on}")
                    return 0.3
                t0 += d0
        if dive and cur[0] != "worn":
            d0 = self._reach_or_approach(n, p, where, t0)
            if d0 is None:
                return 0.3
            t0 += d0
        if any(self.anchor_at(q, t0)[:2] == ("worn", on) for q in self.anchors if q != p):
            self.err(where, f"{on} already wears something")
            return 0.3
        d = 1.3 if dive else 0.7
        if self.busy(n, t0, t0 + d, where):
            return 0.3
        self._expr_opt(a, n, where, t0)
        if dive:
            tx = self.actors[on]["x"] if on != n else self.prop_pos(p, t0)[0]
            if abs(tx - st["x"]) > 20:
                st["facing"] = 1 if tx > st["x"] else -1
            land = t0 + 1.0
            self.seg(n, k="place", t0=t0 + 0.3, t1=t0 + d, fr=(st["x"], st["y"]), to=(st["x"], st["y"]), facing=st["facing"])
            self.anchors[p] += [(t0 + 0.45, ("pop", on, t0 + 0.45, land, cur[0] == "worn")), (land, ("worn", on))]
            if on != n:
                self.set_expr(on, land, "shocked")
            if cur[0] == "worn":   # the swap itself must be in the judge's picture strip (houserules 70: "it happens off-screen")
                self.events.append((t0 + 0.72, f"{p} flies onto {on}"))
            self.events.append((land, f"{p} on {on}"))
            self.props[p]["holder"], self.props[p]["mark"] = on, None
            self.cue(t0 + 0.45, "whoosh")
            self.cue(land, "pop")
            self.focus.append((t0, t0 + d, [n, p] + ([on] if on != n else [])))
            return d + (t0 - t_start)
        self.seg(n, k="place", t0=t0, t1=t0 + d, fr=(st["x"], st["y"]), to=(st["x"], st["y"]), facing=st["facing"])
        self.anchors[p].append((t0 + 0.45, ("worn", on)))
        self.events.append((t0 + 0.55, f"{p} on {on}"))
        self.props[p]["holder"] = on
        self.props[p]["mark"] = None
        st["held"] = None
        self.cue(t0 + 0.45, "pop")
        self.focus.append((t0, t0 + d, [n, p] + ([on] if on != n else [])))
        return d + (t0 - t_start)

    def v_eat(self, a, where, t0):
        n = self._actor(a, "actor", where)
        p = self._prop(a, "prop", where)
        if not n or not p:
            return 0.3
        if not self.S["props"][p].get("edible"):
            self.err(where, f"{p} is not edible")
            return 0.3
        if self.cast(n).get("lift") in (None, "none"):
            self.err(where, f"{n} cannot eat")
            return 0.3
        st = self.actors[n]
        holder = self.props[p]["holder"]
        if holder not in (None, n):
            self.err(where, f"{holder} is holding {p}; grab it first")
            return 0.3
        t_start = t0
        if holder is None:
            if st["held"]:
                self._drop(n, t0)
            d0 = self._reach_or_approach(n, p, where, t0)
            if d0 is None:
                return 0.3
            t0 += d0
        d = self._dur(a, 1.5, 1.0, 2.5)
        if self.busy(n, t0, t0 + d, where):
            return 0.3
        self.events.append((t0 + d * 0.5, f"{n} eats {p}"))
        self.focus.append((t0, t0 + d, [n, p]))
        self.seg(n, k="eat", t0=t0, t1=t0 + d, fr=(st["x"], st["y"]), to=(st["x"], st["y"]), facing=st["facing"])
        if holder is None:
            self.anchors[p].append((t0 + 0.15, ("held", n)))
        self.props[p].update(eaten=True, holder=None)
        st["held"] = None
        self.pstate[p].append((t0 + 0.15, 3))      # 3 = being eaten (shrinks)
        self.pstate[p].append((t0 + d - 0.2, 9))   # 9 = gone
        self.set_expr(n, t0, a.get("expr") if a.get("expr") in EXPRS else "happy")
        for i in range(3):
            self.cue(t0 + 0.25 + i * (d - 0.6) / 3, "munch")
        self.cue(t0 + d - 0.25, "gulp")
        self.add_fx("splinters" if "fake" in p else "crumbs", t0 + 0.2, t0 + d, actor=n)
        if "fake" in p:
            self.cue(t0 + 0.3, "crash")
        return d + (t0 - t_start)

    def v_chase(self, a, where, t0):
        n = self._actor(a, "actor", where, movable=True)
        tg = self._actor(a, "target", where, movable=True)
        if not n or not tg:
            return 0.3
        if n == tg:
            self.err(where, "cannot chase itself")
            return 0.3
        to = a.get("to")
        if to not in self.marks:
            self.err(where, f"unknown mark {to!r}")
            return 0.3
        A, B = self.actors[n], self.actors[tg]
        airy = self.marks[to]["surf"] == "air"
        for who, st in ((n, A), (tg, B)):
            c = self.cast(who)
            if airy and not c.get("can_fly"):
                self.err(where, f"{who} cannot fly to {to}")
                return 0.3
            if not airy and c.get("flier_only"):
                pass
            elif not airy and st["surf"] != self.marks[to]["surf"] and not c.get("can_fly"):
                self.err(where, f"{who} is on {st['surf']}, not on the same surface as {to}; use jump first")
                return 0.3
        msg = self.surface_ok(to)
        if msg:
            self.err(where, msg)
            return 0.3
        tx, ty = self.mark_pos(to)
        cb, ca = self.cast(tg), self.cast(n)
        fly_b = airy or cb.get("flier_only") or B["surf"] == "air"
        fly_a = airy or ca.get("flier_only") or A["surf"] == "air"
        dist_b = math.hypot(tx - B["x"], ty - B["y"])
        spb = cb["speed"].get("fly" if fly_b else "run", 400)
        db = max(0.6, dist_b / spb) + 0.3
        d = db + 0.4
        if self.busy(n, t0, t0 + d, where) or self.busy(tg, t0, t0 + d, where):
            return 0.3
        dirn = 1 if tx >= B["x"] else -1
        if abs(tx - B["x"]) < 2:
            dirn = 1 if tx >= A["x"] else -1
        ax = tx - dirn * (ca["h"] * 0.45 + cb["h"] * 0.45 + 30)
        if not self.onscreen(tx, ty - 10):
            ax = tx - dirn * 60
        self.seg(tg, k="fly" if fly_b else "move", gait="fly" if fly_b else "run", t0=t0, t1=t0 + db, fr=(B["x"], B["y"]), to=(tx, ty), facing=dirn)
        self.seg(n, k="fly" if fly_a else "move", gait="fly" if fly_a else "run", t0=t0 + 0.3, t1=t0 + d, fr=(A["x"], A["y"]), to=(ax, ty), facing=dirn)
        B.update(mark=to, x=tx, y=ty, surf=self.marks[to]["surf"], facing=dirn, hidden=False, gone=not self.onscreen(tx, ty - 10), rest="fly" if fly_b and airy else "idle")
        A.update(mark=to, x=ax, y=ty, surf=self.marks[to]["surf"], facing=dirn, hidden=False, gone=not self.onscreen(ax, ty - 10), rest="fly" if fly_a and airy else "idle")
        self.set_expr(tg, t0, "scared")
        self.set_expr(n, t0, a.get("expr") if a.get("expr") in EXPRS else "angry")
        self.events.append((t0 + d * 0.55, f"{n} chases {tg}"))
        self.focus.append((t0, t0 + d, [n, tg]))
        self.add_fx("lines", t0 + 0.1, t0 + db, actor=tg)
        self.add_fx("lines", t0 + 0.4, t0 + d, actor=n)
        self.cue(t0, "whoosh", dur=0.35)
        self.cue(t0 + 0.05, "chase_sting")
        return d

    def v_hide(self, a, where, t0):
        n = self._actor(a, "actor", where, movable=True)
        p = self._prop(a, "behind", where)
        if not n or not p:
            return 0.3
        st, c = self.actors[n], self.cast(n)
        if self.props[p]["holder"]:
            self.err(where, f"{p} is being carried; cannot hide behind it")
            return 0.3
        px, py = self.prop_pos(p, t0)
        if abs(py - st["y"]) > 40:
            self.err(where, f"{p} is not on the same surface as {n}")
            return 0.3
        if not self.S.get("directed") and self.S["props"][p]["h"] < c["h"] * 0.45:   # talking cartoons: a huge Dad behind one flower IS the joke
            self.err(where, f"{p} is too small to hide {n}")
            return 0.3
        dist = abs(px - st["x"])
        d = max(0.4, dist / c["speed"].get("sneak", 150)) * 0.6 + 0.6
        if self.busy(n, t0, t0 + d, where):
            return 0.3
        facing = st["facing"] if abs(px - st["x"]) < 2 else (1 if px > st["x"] else -1)
        self.seg(n, k="hide", gait="sneak", t0=t0, t1=t0 + d, fr=(st["x"], st["y"]), to=(px, py), facing=facing)
        st.update(mark=self.props[p].get("mark"), x=px, y=py, facing=facing, hidden=True, rest="sneak")
        self._expr_opt(a, n, where, t0)
        self.cue(t0 + 0.1, "whoosh", dur=0.2)
        return d

    def v_react(self, a, where, t0):
        n = self._actor(a, "actor", where)
        if not n:
            return 0.3
        e = a.get("expr")
        if e not in EXPRS:
            self.err(where, f"expression {e!r} not in {EXPRS}")
            return 0.3
        pose = a.get("pose")
        if pose is not None and pose not in REACT_POSES:
            self.err(where, f"react pose {pose!r} not in {REACT_POSES}")
            pose = None
        st = self.actors[n]
        if self.cast(n).get("fixed") and pose not in (None, "idle"):
            pose = None
        default = {"shocked": 1.0, "sleepy": 1.8, "smug": 1.3, "angry": 1.3, "happy": 1.2, "sad": 1.4,
                   "scared": 1.2, "dizzy": 1.4, "suspicious": 1.3, "determined": 1.0, "neutral": 0.8}[e]
        d = self._dur(a, default, 0.6, 3.5)
        line = a.get("line")
        if line is not None and (not isinstance(line, str) or not line.strip() or len(line.split()) > MAX_LINE_WORDS):
            self.err(where, f"line must be 1-{MAX_LINE_WORDS} spoken words")
            line = None
        if line:
            d = max(d, line_seconds(n, line) + 0.3)   # the pose holds until the line is out
        if self.busy(n, t0, t0 + d, where):
            return 0.3
        if st["surf"] == "air" and pose in ("sit", "lie"):
            pose = None
        # look at the nearest other character
        others = [(abs(o["x"] - st["x"]), b) for b, o in self.actors.items() if b != n and not o.get("gone")]
        facing = st["facing"]
        if others:
            o = self.actors[min(others)[1]]
            if abs(o["x"] - st["x"]) > 40 and not self.cast(n).get("fixed"):
                facing = 1 if o["x"] > st["x"] else -1
        if a.get("eyes") not in (None, "shut"):
            self.err(where, "react eyes can only be 'shut'")
        self.seg(n, k="react", expr=e, pose=pose, shut=a.get("eyes") == "shut", t0=t0, t1=t0 + d, fr=(st["x"], st["y"]), to=(st["x"], st["y"]), facing=facing)
        st["facing"] = facing
        st["rest"] = "fly" if st["surf"] == "air" else (pose if pose in ("sit", "lie", "sneak") else ("sit" if e == "sleepy" else "idle"))
        self.set_expr(n, t0, e)
        if line:
            self.cue(t0 + 0.1, "say", actor=n, line=line, dur=line_seconds(n, line))
            self.add_fx("say", t0 + 0.1, t0 + 0.1 + line_seconds(n, line), actor=n)
            self.fx[-1].update(text=line, env=VOICED.get((n, line), {}).get("env", []))
        else:
            self.cue(t0 + 0.05, "grunt", actor=n, expr=e, dur=min(d, 1.4))
        if e in ("shocked",):
            self.events.append((t0 + 0.3, f"{n} shocked"))
            self.cue(t0, "stab")
            self.add_fx("excl", t0, t0 + 0.9, actor=n)
        elif e == "suspicious":
            self.add_fx("quest", t0 + 0.1, t0 + d, actor=n)
        elif e == "angry":
            self.add_fx("steam" if self.cast(n)["rig"] == "kettle" else "anger", t0, t0 + d, actor=n)
            if self.cast(n)["rig"] == "kettle":
                self.cue(t0 + 0.1, "kettle_whistle", dur=min(d, 1.3))
        elif e == "sleepy":
            self.add_fx("zzz", t0 + 0.3, t0 + d, actor=n)
        elif e == "scared":
            self.add_fx("sweat", t0, t0 + d, actor=n)
        elif e == "dizzy":
            self.add_fx("stars", t0, t0 + d, actor=n)
        elif e == "happy" and pose == "celebrate":
            self.add_fx("sparkle", t0, t0 + d, actor=n)
        if e in ("happy", "smug", "determined") and d >= 1.0:
            self.cue(t0 + 0.1, "motif", actor=n)
        return d

    def v_prop_break(self, a, where, t0):
        p = self._prop(a, "prop", where)
        if not p:
            return 0.3
        if not self.S["props"][p].get("breakable"):
            self.err(where, f"{p} cannot break")
            return 0.3
        if self.props[p]["broken"]:
            self.err(where, f"{p} is already broken")
            return 0.3
        by = a.get("by")
        d = 0.95
        extra = 0.0
        if by is not None:
            n = self._actor({"actor": by}, "actor", where)
            if not n:
                return 0.3
            st = self.actors[n]
            P = self.S["props"][p]
            if self.props[p]["holder"] not in (None, n):
                self.err(where, f"{self.props[p]['holder']} is holding {p}")
                return 0.3
            if self.props[p]["holder"] is None:
                d0 = self._reach_or_approach(n, p, where, t0)
                if d0 is None:
                    return 0.3
                t0 += d0
                extra = d0
            if self.busy(n, t0, t0 + d, where):
                return 0.3
            px, _ = self.prop_pos(p, t0)
            facing = st["facing"] if abs(px - st["x"]) < 20 else (1 if px > st["x"] else -1)
            self.seg(n, k="break", t0=t0, t1=t0 + d, fr=(st["x"], st["y"]), to=(st["x"], st["y"]), facing=facing)
            st["facing"] = facing
            self._expr_opt(a, n, where, t0)
        for b, sb in self.actors.items():
            if sb["surf"] in self.surfaces and self.surfaces[sb["surf"]]["prop"] == p:
                self.err(where, f"{b} is standing on the {p}; it cannot break now")
                return 0.3
        self.props[p]["broken"] = True
        self.pstate[p].append((t0 + 0.45, 1))
        self.events.append((t0 + 0.6, f"{p} breaks"))
        self.focus.append((t0, t0 + 1.0, [p] + ([by] if by else [])))
        # things standing on a broken prop drop to the ground below it
        px, py = self.prop_pos(p, t0)
        for q in self.props:
            anc = self.anchor_at(q, t0)
            if anc[0] == "on" and anc[1] == p:
                qx = px + anc[2]
                self.anchors[q].append((t0 + 0.45, ("fly", t0 + 0.45, t0 + 0.85, None, (qx, py), 40)))
                self.anchors[q].append((t0 + 0.85, ("at", qx, py)))
        if self.props[p]["holder"]:   # broken in the paws: the pieces stay where they fall (cal7: shards followed the cat)
            h = self.actors[self.props[p]["holder"]]
            self.anchors[p].append((t0 + 0.45, ("fly", t0 + 0.45, t0 + 0.65, None, (px, h["y"]), 10)))
            self.anchors[p].append((t0 + 0.65, ("at", px, h["y"])))
            h["held"] = None
            self.props[p]["holder"] = None
        big = self.S["props"][p]["size"] == "big" or p in ("lid", "mug", "alarm_clock", "lamp")
        self.cue(t0 + 0.45, "crash" if big else "smash")
        self.add_fx("debris", t0 + 0.45, t0 + 1.2, px, py - self.S["props"][p]["h"] * 0.5)
        self.shakes.append({"t": t0 + 0.45, "amp": 18 if big else 9, "dur": 0.4})
        return d + extra

    def v_toggle(self, a, where, t0):
        n = self._actor(a, "actor", where)
        p = self._prop(a, "prop", where)
        if not n or not p:
            return 0.3
        if not self.S["props"][p].get("switch"):
            self.err(where, f"{p} has no switch")
            return 0.3
        if self.props[p]["broken"]:
            self.err(where, f"{p} is broken")
            return 0.3
        st, P = self.actors[n], self.S["props"][p]
        if self.props[p]["holder"] not in (None, n):
            self.err(where, f"{self.props[p]['holder']} is holding {p}")
            return 0.3
        t_start = t0
        if self.props[p]["holder"] is None:
            d0 = self._reach_or_approach(n, p, where, t0)
            if d0 is None:
                return 0.3
            t0 += d0
        spray, victim = P.get("spray"), None
        d = 1.5 if spray else 0.55
        if spray:
            hx, hy = self.prop_pos(p, t0)
            near = sorted((abs(o["x"] - hx), b) for b, o in self.actors.items()
                          if b != n and not o.get("gone") and not o.get("hidden") and o["surf"] != "air" and self.onscreen(o["x"], o["y"] - 10))
            if not near or near[0][0] > spray:
                self.err(where, f"the {p} sprays {spray} px and nobody is that close to it; put its target within {spray} px of the {p} first"
                         + (f" (nearest: {near[0][1]}, {near[0][0]:.0f} px away)" if near else ""))
                return 0.3
            victim = near[0][1]
        if self.busy(n, t0, t0 + d, where):
            return 0.3
        px, _ = self.prop_pos(p, t0)
        facing = st["facing"] if abs(px - st["x"]) < 20 else (1 if px > st["x"] else -1)
        self.seg(n, k="toggle", t0=t0, t1=t0 + d, fr=(st["x"], st["y"]), to=(st["x"], st["y"]), facing=facing)
        st["facing"] = facing
        self._expr_opt(a, n, where, t0)
        if victim:   # one burst: the jet hits the nearest character, who ends up shocked and dripping; it stops by itself
            self.pstate[p] += [(t0 + 0.25, 2), (t0 + d, 0)]
            self.cue(t0 + 0.25, "hiss")
            self.cue(t0 + 0.45, "splash")
            self.set_expr(victim, t0 + 0.4, "shocked")
            self.fx.append({"k": "jet", "f0": int((t0 + 0.25) * FPS), "f1": int((t0 + d) * FPS), "x": 0, "y": 0, "a": victim, "p": p})
            self.add_fx("wet", t0 + 0.45, t0 + d + 4.0, actor=victim)
            self.events.append((t0 + 0.8, f"{victim} soaked"))
            self.focus.append((t0, t0 + d, [n, p, victim]))
            return d + (t0 - t_start)
        self.props[p]["on"] = not self.props[p]["on"]
        self.pstate[p].append((t0 + 0.25, 2 if self.props[p]["on"] else 0))
        self.cue(t0 + 0.25, "click")
        return d + (t0 - t_start)

    def v_sfx(self, a, where, t0):
        if a.get("name") not in SFX:
            self.err(where, f"sound {a.get('name')!r} not in {SFX}")
            return 0.0
        name = a["name"]
        self.cue(t0, name, dur=1.2)
        if name in ("crash", "smash", "thud"):
            self.shakes.append({"t": t0, "amp": 8, "dur": 0.3})
        # sounds with an obvious source also show it (a whistle you cannot see reads as nothing happening)
        for n in self.actors:
            rig = self.cast(n)["rig"]
            if name == "kettle_whistle" and rig == "kettle":
                self.add_fx("steam", t0, t0 + 1.3, actor=n)
                self.events.append((t0 + 0.5, f"{n} whistles"))
            if name == "toast_pop" and rig == "toaster":
                self.set_expr(n, t0, "shocked")
                self.set_expr(n, t0 + 0.7, _expr_at(self.exprs[n], t0 - 0.01))
                self.add_fx("excl", t0, t0 + 0.7, actor=n)
            if name == "snore" and _expr_at(self.exprs[n], t0) == "sleepy":
                self.add_fx("zzz", t0, t0 + 1.4, actor=n)
        if name == "alarm":
            for p in self.props:
                if p == "alarm_clock" and not self.props[p]["broken"]:
                    self.pstate[p].append((t0, 2))
                    self.pstate[p].append((t0 + 1.3, 0))
        return self._dur(a, 0.35, 0.0, 1.5)

    def v_camera_zoom(self, a, where, t0):
        tg = a.get("target")
        amt = a.get("amount", 1.6)
        if not isinstance(amt, (int, float)) or isinstance(amt, bool) or not 1.0 <= amt <= 2.2:
            self.err(where, "camera_zoom amount must be a number 1.0-2.2")
            amt = 1.6
        if tg != "wide" and not (tg in self.actors or tg in self.props):
            self.err(where, f"camera target {tg!r} must be 'wide' or a character/prop in the episode")
            return 0.2
        self.cam.append({"t": t0, "target": tg, "zoom": 1.0 if tg == "wide" else float(amt)})
        if tg != "wide" and amt >= 1.5:
            self.cue(t0, "zoom_hit")
        return self._dur(a, 0.3, 0.0, 1.0)

    def v_pause(self, a, where, t0):
        return self._dur(a, 0.8, 0.3, 2.5)


def validate(ep: dict, S: dict, used: list[dict] | None = None) -> list[str]:
    """All problems with a beat sheet (physics, grammar, length, structure, repeats). Empty = OK."""
    use_stage(S)
    errs: list[str] = []
    for k in ("title", "hook", "gags", "set", "start", "beats"):
        if k not in ep:
            errs.append(f"missing {k}")
    if errs:
        return errs
    if ep.get("weather") and ep["weather"] not in S.get("weathers", []):
        errs.append(f"weather must be one of {S.get('weathers')}")
    sim = Sim(ep, S)
    sim.run()
    errs += sim.errs
    t = str(ep.get("title", ""))
    if not 8 <= len(t) <= 70:
        errs.append("title must be 8-70 characters")
    if re.search(r"\b(kids?|toddlers?|children|nursery|baby|abc)\b", t + " " + " ".join(map(str, ep.get("hashtags", []))), re.I):
        errs.append("no kids/baby/nursery wording in title or hashtags (general-audience channel)")
    if used:
        errs += repeat_errors(ep, used)
    return errs


def signature(ep: dict) -> list[str]:
    """verb-sequence fingerprint (verb + main object), used to reject near-identical episodes (template rule)"""
    out = []
    for b in ep.get("beats", []):
        for a in b.get("actions", []) if isinstance(b, dict) else []:
            if isinstance(a, dict) and a.get("verb") in VISIBLE:
                out.append(f"{a.get('verb')}:{a.get('prop') or a.get('expr') or a.get('to') or a.get('target') or ''}")
    return out


def _bigrams(seq: list[str]) -> set:
    return {(a, b) for a, b in zip(seq, seq[1:])}


def repeat_errors(ep: dict, used: list[dict]) -> list[str]:
    errs = []
    mine = {_norm(g) for g in ep.get("gags", []) if _norm(g)}
    sig = _bigrams(signature(ep))
    for u in used:
        same = mine & {_norm(g) for g in u.get("gags", [])}
        if same:
            errs.append(f"gag(s) {sorted(same)} were already used in '{u.get('title')}'; invent new ones")
        other = _bigrams(u.get("signature", []))
        if sig and other:
            j = len(sig & other) / len(sig | other)
            if j > 0.6:
                errs.append(f"the action sequence is {j:.0%} the same as '{u.get('title')}'; make the situation and gags new")
    return errs


# ------------------------------------------------------------------ frame compiler
POSE_I = {p: i for i, p in enumerate(POSES)}
EXPR_I = {e: i for i, e in enumerate(EXPRS)}


def _expr_at(track: list[tuple[float, str]], t: float) -> str:
    cur = track[0][1]
    for tt, e in track:
        if tt <= t + 1e-9:
            cur = e
    return cur


def _sample_actor(sim: Sim, a: str, t: float, f: int, rest: dict) -> dict:
    """x, y, rotation (deg), squash/stretch, pose, phase, facing at time t."""
    c = sim.cast(a)
    h = c["h"]
    seed = sum(map(ord, a))
    seg = None
    for s in sim.segs[a]:
        if s["t0"] <= t < s["t1"]:
            seg = s
            break
    if seg is None:   # resting: position/facing/pose from the last finished segment
        last = None
        for s in sim.segs[a]:
            if s["t1"] <= t + 1e-9:
                last = s
        if last is None:
            x, y = sim.start_pos[a]
            fc, pose = sim.start_facing[a], ("fly" if c.get("flier_only") or sim.marks_surf_air(a, x, y) else "idle")
            kind_rest = pose
        else:
            x, y = last["to"]
            fc = last["facing"]
            kind_rest = last.get("rest") or "idle"
            if c.get("flier_only"):
                kind_rest = "fly"
        o = {"x": x, "y": y, "r": 0.0, "sx": 1.0, "sy": 1.0, "pose": kind_rest, "ph": t * (6 if kind_rest == "fly" else 1), "fc": fc}
        if kind_rest == "fly":
            o["y"] += 12 * math.sin(2 * math.pi * 1.1 * t + seed)
        else:
            b = 0.018 * math.sin(2 * math.pi * t / 2.3 + seed)
            o["sy"], o["sx"] = 1 + b, 1 - b * 0.6
        if kind_rest == "sneak":
            o["sy"] *= 0.86
        return o
    u = (t - seg["t0"]) / max(1e-6, seg["t1"] - seg["t0"])
    dur = seg["t1"] - seg["t0"]
    (x0, y0), (x1, y1) = seg["fr"], seg["to"]
    fc = seg["facing"]
    o = {"x": x0, "y": y0, "r": 0.0, "sx": 1.0, "sy": 1.0, "pose": "idle", "ph": 0.0, "fc": fc}
    k = seg["k"]
    if k in ("move", "hide", "fly"):
        gait = seg.get("gait", "walk")
        ant, st_ = min(0.14, dur * 0.2), min(0.22, dur * 0.25)
        tt = t - seg["t0"]
        dist = math.hypot(x1 - x0, y1 - y0)
        if tt < ant:   # anticipation: lean back, crouch
            e = math.sin(math.pi * tt / ant)
            o.update(r=-fc * 7 * e, sx=1 + 0.08 * e, sy=1 - 0.08 * e, pose="idle")
        elif tt > dur - st_:   # overshoot + settle
            us = (tt - (dur - st_)) / st_
            o.update(x=x1 + fc * min(18, dist * 0.05) * math.sin(math.pi * us) * (1 - us), y=y1,
                     r=fc * 8 * spring(us, 1.2, 3.5) if gait != "fly" else 0, pose="idle" if gait != "fly" else "fly")
            o["sy"] = 1 - 0.07 * spring(us, 1.5, 4)
            o["sx"] = 1 + 0.07 * spring(us, 1.5, 4)
            if gait == "fly":
                o["ph"] = t * 7
                if sim.marks_surf_air(a, x1, y1):
                    o["y"] = y1
                else:
                    o["pose"] = "idle"
        else:
            p = (tt - ant) / max(1e-6, dur - ant - st_)
            pe = p if gait in ("run",) else ease_io(p) * 0.35 + p * 0.65
            o["x"] = x0 + (x1 - x0) * pe
            o["y"] = y0 + (y1 - y0) * pe
            stride = {"walk": 0.55, "run": 0.75, "sneak": 0.35, "fly": 1.0}.get(gait, 0.55) * h
            o["ph"] = (dist * pe) / stride * 2 * math.pi
            if gait == "run":
                o.update(pose="run", r=fc * 9, sx=1.1, sy=0.93)
            elif gait == "sneak":
                o.update(pose="sneak", sy=0.86)
            elif gait == "fly":
                lift = min(170, dist * 0.22)
                o["y"] -= math.sin(math.pi * pe) * lift
                o.update(pose="fly", ph=t * 7 * 2 * math.pi / 6, r=fc * 6)
            else:
                o["pose"] = "walk"
                o["y"] -= abs(math.sin(o["ph"])) * 0.03 * h
        if k == "hide" and u > 0.75:
            o.update(pose="sneak", sy=0.82, sx=1.06)
    elif k == "jump":
        apex = seg.get("apex", 150)
        if u < 0.2:   # crouch
            e = ease_out(u / 0.2)
            o.update(sy=1 - 0.25 * e, sx=1 + 0.2 * e, pose="sit")
        elif u < 0.82:
            p = (u - 0.2) / 0.62
            o["x"] = x0 + (x1 - x0) * p
            o["y"] = y0 + (y1 - y0) * p - 4 * apex * p * (1 - p)
            st = 1.18 - 0.36 * p if p < 0.5 else 1.0 + 0.2 * (p - 0.5)
            o.update(sy=st, sx=1 / st, pose="jump", r=fc * (10 * (1 - 2 * p)))
        else:
            us = (u - 0.82) / 0.18
            o.update(x=x1, y=y1, pose="idle")
            o["sy"] = 1 - 0.3 * spring(us, 1.2, 3)
            o["sx"] = 1 + 0.25 * spring(us, 1.2, 3)
    elif k == "slip":
        if u < 0.12:
            e = ease_out(u / 0.12)
            o.update(r=-fc * 80 * e, y=y0 - 80 * e, pose="fall")
        elif u < 0.2:
            e = (u - 0.12) / 0.08
            o.update(r=-fc * (80 + 10 * e), y=y0 - 80 * (1 - e * e), pose="fall")
        elif u < 0.72:
            us = (u - 0.2) / 0.52
            o.update(r=-fc * 90, y=y0, pose="lie", sy=1 - 0.2 * spring(us, 2, 6))
        else:
            us = (u - 0.72) / 0.28
            o.update(r=-fc * 90 * (1 - back_out(us, 2.2)), y=y0, pose="idle")
        ang = abs(o["r"]) / 90
        o["y"] += 0.0 * ang   # pivot at the feet: TSX rotates about the body centre and lifts by h/2*sin
    elif k == "grab":
        e = math.sin(math.pi * clamp01(u / 0.6)) if u < 0.6 else 0
        o.update(pose="push" if u < 0.45 else "hold", r=fc * 10 * e, sx=1 + 0.08 * e, sy=1 - 0.04 * e)
    elif k == "throw":
        if u < 0.42:
            e = ease_out(u / 0.42)
            o.update(pose="hold", r=-fc * 14 * e, sy=1 - 0.1 * e, sx=1 + 0.06 * e)
        elif u < 0.6:
            e = (u - 0.42) / 0.18
            o.update(pose="point", r=fc * (-14 + 32 * ease_out(e)), sx=1.12, sy=0.94)
        else:
            us = (u - 0.6) / 0.4
            o.update(pose="point" if us < 0.5 else "idle", r=fc * 18 * spring(us, 1, 3.5))
    elif k == "place":
        e = math.sin(math.pi * u)
        o.update(pose="push", r=fc * 12 * e, sy=1 - 0.08 * e)
    elif k == "eat":
        chew = math.sin(2 * math.pi * 3 * u)
        o.update(pose="hold", sy=1 + 0.06 * chew, sx=1 - 0.04 * chew)
    elif k == "break":
        if u < 0.4:
            e = ease_out(u / 0.4)
            o.update(pose="jump", y=y0 - 60 * e, sy=1.1, sx=0.92)
        elif u < 0.5:
            e = (u - 0.4) / 0.1
            o.update(pose="push", y=y0 - 60 * (1 - e), sy=0.8, sx=1.2)
        else:
            us = (u - 0.5) / 0.5
            o.update(pose="push" if us < 0.4 else "idle", sy=1 - 0.2 * spring(us, 1.5, 4), sx=1 + 0.15 * spring(us, 1.5, 4))
    elif k == "toggle":
        e = math.sin(math.pi * u)
        o.update(pose="point", r=fc * 8 * e)
    elif k == "react":
        e, pose = seg["expr"], seg.get("pose")
        tt = t - seg["t0"]
        if e == "shocked":   # the classic 'take': squash, spring up, wobble down
            if u < 0.12:
                q = ease_out(u / 0.12)
                o.update(sy=1 - 0.22 * q, sx=1 + 0.18 * q)
            elif u < 0.4:
                q = (u - 0.12) / 0.28
                o.update(y=y0 - 70 * math.sin(math.pi * q), sy=1.25 - 0.25 * q, sx=0.85 + 0.15 * q)
            else:
                q = (u - 0.4) / 0.6
                o.update(sy=1 - 0.12 * spring(q, 2, 4), sx=1 + 0.1 * spring(q, 2, 4))
            o["pose"] = pose or "jump"
        elif e == "angry":
            o.update(x=x0 + 6 * math.sin(2 * math.pi * 18 * tt), sy=1.06, sx=1.04, pose=pose or "point")
        elif e == "happy":
            o.update(y=y0 - 28 * abs(math.sin(2 * math.pi * 1.6 * tt)), pose=pose or "celebrate")
        elif e == "smug":
            o.update(r=-fc * 6 * ease_io(min(1, u * 2)), pose=pose or "idle")
        elif e == "sleepy":
            o.update(sy=0.92 + 0.02 * math.sin(2 * math.pi * 0.5 * tt), pose=pose or "sit")
        elif e == "scared":
            o.update(x=x0 + 3.5 * math.sin(2 * math.pi * 24 * tt), sy=0.9, pose=pose or "sneak")
        elif e == "determined":
            q = math.sin(math.pi * min(1, u * 3))
            o.update(sy=1 + 0.08 * q, sx=1 - 0.05 * q, pose=pose or "point")
        elif e == "sad":
            o.update(sy=0.92, r=fc * 4, pose=pose or "idle")
        elif e == "suspicious":
            o.update(r=fc * 9 * ease_io(min(1, u * 2.5)), pose=pose or "idle")
        elif e == "dizzy":
            o.update(r=10 * math.sin(2 * math.pi * 1.5 * tt), pose=pose or "idle")
        else:
            o["pose"] = pose or "idle"
        if sim.cast(a).get("flier_only") or sim.marks_surf_air(a, x0, y0):
            if o["pose"] in ("idle", "sit", "lie", "sneak", "jump"):
                o["pose"] = "fly"
            o["y"] += 12 * math.sin(2 * math.pi * 1.1 * t + seed)
            o["ph"] = t * 7
    if o["pose"] == "fly" and not o["ph"]:
        o["ph"] = t * 7
    if c.get("fixed"):
        o.update(x=x0, y=y0, r=o["r"] * 0.3)
        if o["pose"] not in ("idle",):
            o["pose"] = "idle"
    return o


def _marks_surf_air(self, a: str, x: float, y: float) -> bool:
    for m, mk in self.marks.items():
        if mk["surf"] == "air" and abs(mk["x"] - x) < 3 and abs(mk["y"] - y) < 3:
            return True
    return False


Sim.marks_surf_air = _marks_surf_air


def _ground(sim: Sim, a: str, t: float, o: dict) -> float:
    """y of the ground under the character for its shadow (-1 = flying, no shadow)"""
    if o["pose"] == "fly" or sim.cast(a).get("flier_only"):
        return -1
    for s in sim.segs[a]:
        if s["t0"] <= t < s["t1"]:
            if s["k"] in ("fly",):
                return -1
            u = (t - s["t0"]) / max(1e-6, s["t1"] - s["t0"])
            if s["k"] == "jump":
                q = clamp01((u - 0.2) / 0.62)
                return s["fr"][1] if q < 0.5 else s["to"][1]
            if s["k"] in ("move", "hide"):
                return min(s["fr"][1], s["to"][1]) if abs(s["fr"][1] - s["to"][1]) > 1 else s["to"][1]
            return s["fr"][1]
    return o["y"]


# the 2D rigs' geometry (motion/src/lab/toon/rigs_family.tsx: KID/ADULT builds, legPose, LEAN, TAKE, quad head offsets),
# so a worn hat follows the head when the body sits, crouches, leans or a take stretches the head. The cast's "hat" point
# is the standing, neutral one (judge 2026-12-15, bucketdog: "Rex's cap floats detached above his head" when he sat).
_BUILD = {"kid": (0.3, 0.79, 0.19, 0.07), "adult": (0.43, 0.855, 0.128, 0.055)}   # hip, headY, R, limb (x h)
_LEGS = {"run": ((0, 80), (0, 40)), "sneak": ((28, 70), (28, 70)), "jump": ((55, 85), (10, 80)), "push": ((18, 20), (-32, 0)),
         "pull": ((30, 0), (-8, 22)), "celebrate": ((9, 0), (-9, 0)), "point": ((7, 0), (-7, 0)), "walk": ((0, 0), (0, 0))}
_LEAN = {"run": 12, "push": 18, "pull": -14, "sneak": 16, "walk": 3, "fall": -6}
_TAKE_H = {"shocked": 1.14, "scared": 1.08, "angry": 0.96, "sad": 0.96, "smug": 0.98}


def _hip_y(B: tuple, pose: str, h: float) -> float:
    hip, _, _, limb = B
    if pose == "seat":
        return limb * h * 0.75
    if pose == "sit":
        return limb * h * 0.9
    L = hip * h * 0.52
    legs = _LEGS.get(pose, ((5, 2), (-5, 2)))
    d = max(L * math.cos(math.radians(th)) + L * math.cos(math.radians(th - kn)) for th, kn in legs)
    return d + (0.03 * h if pose == "jump" else 0)


def hat_point(c: dict, pose: str, expr: str) -> tuple[float, float]:
    """where a worn hat sits (facing right, relative to the feet) for this pose and expression"""
    h = c["h"]
    hx, hy = c.get("hat", [0, -h])
    if c.get("rig") in _BUILD and pose not in ("lie", "fly", "fall"):
        B = _BUILD[c["rig"]]
        rx, ry = hx, hy + _hip_y(B, "idle", h)          # relative to the standing hips
        th = math.radians(_LEAN.get(pose, 0))           # the upper body leans about the hips
        rx, ry = rx * math.cos(th) - ry * math.sin(th), rx * math.sin(th) + ry * math.cos(th)
        ry -= 2 * B[2] * h * (_TAKE_H.get(expr, 1.0) - 1)   # a take scales the head up from its chin
        return rx, ry - _hip_y(B, pose, h)
    if c.get("rig") in ("dog", "cat"):
        if pose == "sit":
            return hx - h * 0.05, hy - h * 0.1
        if pose in ("sneak", "push"):
            return hx + h * 0.04, hy + h * 0.08
        if pose in ("lie", "seat"):
            return hx + h * 0.04, hy + h * 0.2
    return hx, hy


def portrait_camera(sim: Sim, A: dict, P: dict, S: dict, N: int) -> dict:
    return action_camera(sim, A, P, S, N, 1080, 1920, 1.05, 2.1, 0.92, 620, establish=0.0)


def landscape_camera(sim: Sim, A: dict, P: dict, S: dict, N: int) -> dict:
    """The 16:9 episode: an establishing wide shot (the whole set), then medium shots on whoever acts, wide again when
    the action spreads out (owner 2026-12-13: "the direction is very weak")."""
    return action_camera(sim, A, P, S, N, W, H, 1.0, 1.75, 0.72, 1100, establish=1.6)


def action_camera(sim: Sim, A: dict, P: dict, S: dict, N: int, VW: int, VH: int, Z_MIN: float, Z_MAX: float,
                  FIT: float, NEAR: float, establish: float) -> dict:
    """A camera over a landscape stage (the 1080x1920 Short or the 16:9 episode): always on whoever is ACTING (plus idle neighbours that fit), never
    on an average of the whole cast (run 48804442911 sat on an idle child while the joke ran off screen). A new subject
    far away is a hard cut, a near one an ease. The view may be taller than the stage: sky and floor continue in 3D."""

    def box(b: str, f: int) -> tuple[float, float, float, float]:
        if b in A:
            h = sim.cast(b)["h"]
            # pets are long: their real body length counts (half a dog hung out of the Shorts)
            hw = max(sim.cast(b).get("half_w", h * 0.35), sim.cast(b).get("body_hw", 0), h * 0.32) + 12
            x, y = A[b]["x"][f], A[b]["y"][f]
            return x - hw, x + hw, y - h * 1.12, y
        d = S["props"][b]
        x, y = P[b]["x"][f], P[b]["y"][f]
        return x - d["w"] * 0.55, x + d["w"] * 0.55, y - d["h"], y

    def seen(b: str, f: int) -> bool:
        if b in A:
            return -40 <= A[b]["x"][f] <= W + 40 and A[b]["z"][f] != -1
        return b in P and P[b]["st"][f] != 9 and -40 <= P[b]["x"][f] <= W + 40

    def span(bs, f: int) -> float:
        bx = [box(b, f) for b in bs]
        return max(b[1] for b in bx) - min(b[0] for b in bx)

    # whoever speaks owns the shot, closer than usual (owner 2026-12-13: the Short sat on Zoe while Pepper spoke)
    talks = [(x["f0"], x["f1"], x["a"]) for x in sim.fx if x["k"] == "say"]

    def speaker(f: int) -> str | None:
        return next((a for f0, f1, a in reversed(talks) if f0 - 4 <= f <= f1 + 5 and seen(a, f)), None)

    widest = VW * FIT / Z_MIN
    # who acts when: (start, end, names), the actor first
    acts = [(s["t0"], s["t1"], [a]) for a, segs in sim.segs.items() for s in segs if "t0" in s and "t1" in s]
    acts += [(t0, t1, list(names)) for t0, t1, names in sim.focus]
    acts += [(c["t"], c["t"] + 1.2, [c["target"]]) for c in sim.cam if isinstance(c["target"], str) and c["target"] != "wide"]
    acts.sort(key=lambda x: x[0])
    cam = {k: [] for k in ("x", "y", "z")}
    shot: list[str] = []
    since = 0
    cx = cy = cz = None
    for f in range(N):
        t = f / FPS
        sp = speaker(f) if t >= establish else None
        want: list[str] = [sp] if sp else []
        for t0, t1, names in [] if sp else reversed(acts):   # the latest action wins when everybody does not fit
            if t0 - 0.12 <= t <= t1:
                for b in names:
                    if b not in want and seen(b, f) and span(want + [b], f) <= widest:
                        want.append(b)
        want = want or [b for b in shot if seen(b, f)] or [a for a in A if seen(a, f)][:1]
        if not want:
            want = list(A)[:1]
        cut = False
        keep = [b for b in shot if seen(b, f)]
        if sp and keep != [sp]:
            cut = not shot or f - since > 12
            keep = shot = [sp]
            since = f
        elif not keep or not set(want) <= set(keep) or span(keep, f) > widest:
            new = list(want)
            for a in sorted((a for a in A if a not in new and seen(a, f)), key=lambda a: abs(A[a]["x"][f] - A[want[0]]["x"][f]) if want[0] in A else 0):
                if span(new + [a], f) <= NEAR:
                    new.append(a)
            if set(new) != set(shot):
                cut = not shot or f - since > 12
                shot, since = new, f
            keep = new
        bx = [box(b, f) for b in keep]
        x0, x1 = min(b[0] for b in bx), max(b[1] for b in bx)
        y0, y1 = min(b[2] for b in bx), max(b[3] for b in bx)
        tall = VH > VW
        # feet line as a share of the frame height: a Short keeps its feet at 86% (the app's buttons cover the bottom,
        # but run 49026466784 left 40% of the frame as empty grass), the episode at 86%
        feet = 0.76 if tall else 0.88   # the 3D floor runs towards the lens below the feet line: keep it short
        z = min(Z_MAX, max(Z_MIN, min(VW * FIT / max(1, x1 - x0), VH * (feet - 0.1) / max(1, y1 - y0))))
        if sp:   # a medium shot: people from the knees up on 16:9, a tighter full shot in the Short
            if not tall and sim.cast(sp)["rig"] in ("kid", "adult") and A[sp]["r"][f] == 0:
                y1 = A[sp]["y"][f] - sim.cast(sp)["h"] * 0.3
                feet = 0.97
            z = max(Z_MIN, min(2.5, VW * 0.9 / max(1, x1 - x0), VH * (feet - 0.12) / max(1, y1 - y0)))
        x = (x0 + x1) / 2
        if tall:   # nobody is cut in half by the edge of a Short: take them in if they fit, otherwise leave them out
            for a in sorted((a for a in A if a not in keep and seen(a, f)), key=lambda a: abs(A[a]["x"][f] - x)):
                b0, b1 = box(a, f)[:2]
                half = VW / 2 / z
                part = (min(x + half, b1) - max(x - half, b0)) / (b1 - b0)
                if not 0.04 < part < 0.99:
                    continue
                n0, n1 = min(x0, b0), max(x1, b1)
                if (n1 - n0) * Z_MIN <= VW * 0.97:
                    x0, x1 = n0, n1
                    z = min(z, VW * 0.97 / (x1 - x0))
                    x = (x0 + x1) / 2
                elif b0 + b1 > 2 * x:   # on the right: slide left, but never past the shot's own people
                    x = max(min(x, b0 - half), x1 - half)
                else:
                    x = min(max(x, b1 + half), x0 + half)
        # anybody else standing inside the shot keeps their head in frame (run 49026466784 cut Grandpa's head off while
        # the camera framed the cat beside him)
        for a in A:
            if a in keep or not seen(a, f):
                continue
            ax = A[a]["x"][f]
            if abs(ax - x) < VW / 2 / z:
                top = A[a]["y"][f] - sim.cast(a)["h"] * 1.12 - 16
                if y1 - top > 0:
                    z = max(Z_MIN, min(z, VH * feet / (y1 - top)))
        y = y1 - (feet - 0.5) * VH / z
        if t < establish:                        # the opening: the whole set, so the viewer knows where we are
            x, y, z = W / 2, H / 2, Z_MIN
        if not tall:                             # a landscape view stays inside the set
            hw, hh = VW / 2 / z, VH / 2 / z
            x, y = min(max(x, hw), W - hw), min(max(y, hh), H - hh)
        if establish and f == int(establish * FPS):   # out of the opening wide shot: a clean cut in, not a slow zoom
            cx = None
        if cx is None or (cut and abs(x - cx) * cz > VW * 0.42):
            cx, cy, cz = x, y, z
        else:
            k = 0.3 if z < cz - 0.02 else 0.16
            cx, cy, cz = cx + (x - cx) * k, cy + (y - cy) * k, cz + (z - cz) * k
        sx = sy = 0.0
        for sh in sim.shakes:
            if sh["t"] <= t < sh["t"] + sh["dur"]:
                q = 1 - (t - sh["t"]) / sh["dur"]
                sx += sh["amp"] * q * noise(1, f) * 0.6
                sy += sh["amp"] * q * noise(2, f) * 0.6
        cam["x"].append(round(cx + sx, 1))
        cam["y"].append(round(cy + sy, 1))
        cam["z"].append(round(cz, 4))
    return cam


def _unclash(sim: "Sim", A: dict, N: int) -> None:
    """two faces on top of each other (judge 2026-12-16: "the cat is pressed into Grandma's face", a dog's head behind
    the cat's for 7 s; 8-15% of frames in pets_whodunit/toomature/vacuum). For every run of >= 8 frames where two heads
    overlap: an animal standing still turns away (its head sits well in front of its body, so that alone clears it);
    otherwise both ease apart sideways, up to 90 px each, ramped in and out so nobody jumps."""
    import visible   # same head point the director frames and the checks use
    pr = {"cast": [dict(sim.cast(a), id=a) for a in A], "A": A, "poses": POSES}
    ids = [a for a in A if not sim.cast(a).get("fixed") and sim.cast(a)["rig"] in ("kid", "adult", "dog", "cat")]
    moving = {POSE_I[p] for p in ("walk", "run", "sneak", "jump", "fall", "fly")}
    floor_y = max((m["y"] for k, m in sim.marks.items() if m["surf"] != "air" and not k.startswith("off_")), default=H)

    def clashes(i: str, j: str, f: int) -> float:
        if A[i]["z"][f] < 0 or A[j]["z"][f] < 0:
            return 0.0
        hi, hj = visible.head(pr, i, f), visible.head(pr, j, f)
        return 1.1 * (hi[2] + hj[2]) - math.dist(hi[:2], hj[:2])   # > 0: too close (hair and caps reach past R), in px

    def ease_apart(w: str, d: float, f0: int, f1: int, ramp: int = 8) -> None:
        for f in range(max(0, f0 - ramp), min(N, f1 + ramp + 1)):
            q = 1.0 if f0 <= f <= f1 else (1 - (f0 - f) / ramp if f < f0 else 1 - (f - f1) / ramp)
            A[w]["x"][f] = round(A[w]["x"][f] + d * (3 * q * q - 2 * q * q * q), 1)

    for ai in range(len(ids)):
        for bi in range(ai + 1, len(ids)):
            i, j = ids[ai], ids[bi]
            bad = [f for f in range(N) if clashes(i, j, f) > 0]
            runs: list[list[int]] = []
            for f in bad:
                if runs and f - runs[-1][1] <= 8:
                    runs[-1][1] = f
                else:
                    runs.append([f, f])
            for f0, f1 in runs:
                if f1 - f0 < 8:
                    continue
                f0, f1 = max(0, f0 - 6), min(N - 1, f1 + 6)
                # a small step apart is enough: keep them face to face (pets_cushionbox 2026-12-18: the begging dog was
                # turned round for 12 s, so his tail covered the face of the cat he was talking to)
                gap = max(clashes(i, j, f) for f in range(f0, f1 + 1)) + 16
                mid = {w: sorted(A[w]["y"][f0:f1 + 1])[(f1 - f0) // 2] for w in (i, j)}   # a hop does not count
                free = [w for w in (i, j) if mid[w] >= floor_y - 40]      # nobody is pushed off a sofa
                calm = f1 - f0 > 60 or all(max(A[w]["x"][f0:f1 + 1]) - min(A[w]["x"][f0:f1 + 1]) <= 30 for w in (i, j))
                pets = all(sim.cast(w)["rig"] in ("dog", "cat") for w in (i, j))   # beside a person the dog's turn reads fine
                if pets and free and calm and gap / len(free) <= 100:
                    for w in free:
                        o = j if w == i else i
                        away = 1 if sum(A[w]["x"][f0:f1 + 1]) >= sum(A[o]["x"][f0:f1 + 1]) else -1
                        ease_apart(w, away * gap / len(free), f0, f1)
                    continue
                fixed = False
                for w in sorted((i, j), key=lambda k: -abs(sim.cast(k)["head"][0])):
                    if abs(sim.cast(w)["head"][0]) < 40 or any(A[w]["pose"][f] in moving for f in range(f0, f1 + 1)):
                        continue
                    if max(A[w]["x"][f0:f1 + 1]) - min(A[w]["x"][f0:f1 + 1]) > 30:
                        continue
                    for f in range(f0, f1 + 1):
                        A[w]["fc"][f] = -A[w]["fc"][f]
                        A[w]["lx"][f] = -A[w]["lx"][f]
                    if sum(clashes(i, j, f) > 0 for f in range(f0, f1 + 1)) <= 2:
                        fixed = True
                        break
                    for f in range(f0, f1 + 1):   # did not help: turn back
                        A[w]["fc"][f] = -A[w]["fc"][f]
                        A[w]["lx"][f] = -A[w]["lx"][f]
                if fixed:
                    continue
                need = min(90.0, max(clashes(i, j, f) for f in range(f0, f1 + 1)) / 2 + 8)
                side = 1 if sum(A[i]["x"][f0:f1 + 1]) >= sum(A[j]["x"][f0:f1 + 1]) else -1
                ease_apart(i, side * need, f0, f1)
                ease_apart(j, -side * need, f0, f1)


def compile_episode(ep: dict, S: dict) -> dict:
    use_stage(S)
    sim = Sim(ep, S)
    sim.run()
    if sim.errs:
        raise ValueError("episode does not validate: " + "; ".join(sim.errs[:8]))
    N = int(math.ceil(sim.total * FPS))
    A: dict[str, dict[str, list]] = {}
    cues = list(sim.cues)
    # direction: whoever is not acting turns to and looks at whoever is (the latest action wins); a turn sticks
    # for at least 0.4 s so heads do not flicker between two busy characters
    acting = sorted(((s["t0"], s["t1"], b) for b, segs in sim.segs.items() for s in segs if s.get("t1", 0) > s.get("t0", 0)),
                    key=lambda x: x[0])

    floor_y = max((m["y"] for k, m in sim.marks.items() if m["surf"] != "air" and not k.startswith("off_")), default=H)

    def watched(a: str, t: float) -> str | None:
        cur = [b for t0, t1, b in acting if t0 <= t < t1 and b != a]
        return cur[-1] if cur else None
    for a in sim.actors:
        c = sim.cast(a)
        tr = {k: [] for k in ("x", "y", "r", "sx", "sy", "pose", "expr", "fc", "ph", "blink", "lx", "ly", "z", "gy")}
        prev_ph, prev_pose = 0.0, "idle"
        seed = sum(map(ord, a))
        turned, turn_since = None, -1.0
        for f in range(N):
            t = f / FPS
            o = _sample_actor(sim, a, t, f, {})
            # a person resting on raised furniture (sofa, bench) sits on it, legs over the edge (a model put Grandpa
            # standing on the sofa, run 49016623390)
            # lying down on it too: a dozing person sits slumped (run 49082354735 drew Grandpa's sofa "lie" as standing
            # on the seat with his arms up for the whole episode)
            if c["rig"] in ("kid", "adult") and o["y"] < floor_y - 40 and (o["pose"] in ("idle", "sit", "lie") and
                                                                           (o["r"] == 0 or o["pose"] == "lie")):
                o["pose"], o["r"] = "seat", 0
            busy = any(s["t0"] <= t < s["t1"] for s in sim.segs[a])
            tgt = watched(a, t)
            tgt_xy = None
            if tgt:
                ob = _sample_actor(sim, tgt, t, f, {})
                tgt_xy = (ob["x"], ob["y"] - sim.cast(tgt)["h"] * 0.6)
            if not busy and tgt_xy and not c.get("fixed") and abs(tgt_xy[0] - o["x"]) > 60:
                want = 1 if tgt_xy[0] > o["x"] else -1
                if turned != want and t - turn_since >= 0.4:
                    turned, turn_since = want, t
            elif busy:
                turned = None
            if turned is not None and not busy:
                o["fc"] = turned
            # hits from thrown props: a sharp squash and recoil on top of whatever the actor is doing
            for hit in sim.hits:
                if hit["actor"] == a and hit["t"] <= t < hit["t"] + 0.6:
                    q = (t - hit["t"]) / 0.6
                    o["sy"] *= 1 - 0.25 * spring(q, 1.5, 4)
                    o["sx"] *= 1 + 0.2 * spring(q, 1.5, 4)
                    o["r"] += hit["dir"] * 14 * spring(q, 1.2, 3)
            # footsteps / wing flaps as sound cues
            if o["pose"] in ("walk", "run", "sneak") and prev_pose == o["pose"]:
                if math.floor(o["ph"] / math.pi) != math.floor(prev_ph / math.pi):
                    cues.append({"t": round(t, 3), "kind": "step", "actor": a, "gait": o["pose"]})
            if o["pose"] == "fly" and c["rig"] != "moth" and prev_pose == "fly":
                if math.floor(o["ph"] / (2 * math.pi)) != math.floor(prev_ph / (2 * math.pi)):
                    cues.append({"t": round(t, 3), "kind": "flap", "actor": a})
            prev_ph, prev_pose = o["ph"], o["pose"]
            e = _expr_at(sim.exprs[a], t)
            if e == "dizzy":   # stars wear off: spiral eyes for the rest of an episode read as a bug, a grumpy look does not
                since = max((x[0] for x in sim.exprs[a] if x[0] <= t + 1e-9), default=0.0)
                if t - since > 2.4 and o["pose"] not in ("lie", "fall"):
                    e = "suspicious"
            asleep = e == "sleepy" and o["pose"] in ("seat", "sit", "lie")   # really asleep: eyes shut, not half open
            blink = 1 if asleep or (e not in ("sleepy", "dizzy") and ((f + seed * 7) % (int(2.6 * FPS) + seed % 23)) < 4) else 0
            if any(s.get("shut") and s["t0"] + 0.15 <= t <= s["t1"] + END_HOLD for s in sim.segs[a][-1:]) or \
                    any(s.get("shut") and s["t0"] + 0.15 <= t < s["t1"] for s in sim.segs[a]):
                blink = 1   # squeezed shut on purpose; the last one stays shut through the end hold
            # eyes: on whoever is acting; otherwise on the nearest other character
            lx = ly = 0.0
            best = (abs(tgt_xy[0] - o["x"]), tgt_xy[0], tgt_xy[1]) if tgt_xy else None
            for b in ([] if best else sim.actors):
                if b == a:
                    continue
                bx = A[b]["x"][f] if b in A else sim.start_pos[b][0]
                by = A[b]["y"][f] if b in A else sim.start_pos[b][1]
                d = abs(bx - o["x"])
                if best is None or d < best[0]:
                    best = (d, bx, by - sim.cast(b)["h"] * 0.6)
            if best:
                lx = max(-1.0, min(1.0, (best[1] - o["x"]) / 250)) * o["fc"]
                ly = max(-1.0, min(1.0, (best[2] - (o["y"] - c["h"] * 0.7)) / 300))
            # still hiding while only talking or pulling faces: a line from behind the sunflower must not put Dad in
            # front of it (sample 49819702305: the flower vanished behind him, so the hiding gag never showed)
            hidden = any(s["k"] == "hide" and s["t1"] - 0.25 <= t and not any(
                s2["t0"] >= s["t1"] - 1e-6 and s2["t0"] <= t for s2 in sim.segs[a] if s2 is not s and s2["k"] != "react")
                for s in sim.segs[a])
            tr["x"].append(round(o["x"], 1))
            tr["y"].append(round(o["y"], 1))
            tr["r"].append(round(o["r"], 2))
            tr["sx"].append(round(o["sx"], 3))
            tr["sy"].append(round(o["sy"], 3))
            tr["pose"].append(POSE_I[o["pose"]])
            tr["expr"].append(EXPR_I[e])
            tr["fc"].append(o["fc"])
            tr["ph"].append(round(o["ph"], 3))
            tr["blink"].append(blink)
            tr["lx"].append(round(lx, 2))
            tr["ly"].append(round(ly, 2))
            tr["z"].append(-1 if hidden else 0)
            tr["gy"].append(round(_ground(sim, a, t, o), 1))
        A[a] = tr
    _unclash(sim, A, N)
    # props
    P: dict[str, dict[str, list]] = {}
    order = sorted(sim.props, key=lambda p: 1 if sim.anchors[p][0][1][0] == "on" else 0)

    def hand_point(a: str, f: int, p: str, anc: tuple) -> tuple[float, float]:
        c = sim.cast(a)
        tr = A[a]
        pose = POSES[tr["pose"][f]]
        fc = tr["fc"][f]
        Pd = S["props"][p]
        if Pd["size"] == "big":   # stays on the ground until the carrier is high enough, then hangs under its feet
            dx0, gy = (anc[2], anc[3]) if len(anc) >= 4 else (fc * c["reach"], tr["y"][f])
            cpx, cpy = c.get("carry", [0, 88])   # where the load hangs from: the gull's beak
            hang = tr["y"][f] + cpy + Pd["h"]
            lift = clamp01((gy - hang) / 60) if hang < gy else 0.0
            return tr["x"][f] + dx0 * (1 - lift) + fc * cpx * lift, min(gy, hang)
        if Pd["h"] > 0.8 * c["h"]:   # tall prop (umbrella, sign, scarecrow): gripped low, its bottom in the hand
            hx, hy = c["hand"]
            return tr["x"][f] + fc * hx * tr["sx"][f], tr["y"][f] + hy * tr["sy"][f] + 40
        # a dog or a cat carries in its mouth, whatever the pose (a jumping cat had the sausage over its head)
        # people hold small things out in front, at the hand (judge 2026-12-15: a "hold" pose put the ball and the hose
        # on Zoe's head); only a cheer or a jump lifts it, and then it sits clearly ABOVE the head, never on it
        if pose in ("celebrate", "jump") and c["rig"] not in ("dog", "cat"):
            hx, hy = c["overhead"]
            return tr["x"][f] + fc * hx * tr["sx"][f], tr["y"][f] + hy * tr["sy"][f] - Pd["h"] / 2 - 12
        hx, hy = c["hand"]
        return tr["x"][f] + fc * hx * tr["sx"][f], tr["y"][f] + hy * tr["sy"][f] + Pd["h"] / 2

    sim_ids = list(sim.actors)   # same order as props.cast
    lifted: dict[str, list] = {}
    for a in A:
        A[a]["carry"] = [0] * N
        A[a]["bald"] = [0] * N   # 1 = wears a bald cap: the 3D rig drops its hair (a cap drawn over hair read as a lump)
    for p in order:
        tr = {k: [] for k in ("x", "y", "r", "s", "st", "front", "own")}
        Pd = S["props"][p]
        for f in range(N):
            t = f / FPS
            anc = sim.anchor_at(p, t)
            r, s, front = 0.0, 1.0, 0
            if anc[0] == "worn":   # on the wearer's head: the cast's "hat" point (top of the head), mirrored by facing
                w = anc[1]
                hx, hy = hat_point(sim.cast(w), POSES[A[w]["pose"][f]], EXPRS[A[w]["expr"][f]])
                fc = 1 if A[w]["fc"][f] >= 0 else -1
                x, y = A[w]["x"][f] + fc * hx * A[w]["sx"][f], A[w]["y"][f] + hy * A[w]["sy"][f]
                r = A[w]["r"][f]
                front = 2   # 2 = worn: the 2D renderer pulls a hat down over the head (held or dropped, it stays whole)
                if sim.S["props"][p].get("dive"):   # he shakes it just before it pops off
                    tp = next((tt for tt, aa in sim.anchors[p] if aa[0] == "pop" and t < tt <= t + 0.4), None)
                    if tp is not None:
                        r += 9 * math.sin(2 * math.pi * 7 * (tp - t))
            elif anc[0] == "pop":   # off one head (or the floor), through the air at full size, over the next head
                w, ta, tb, was_worn = anc[1:]
                hx, hy = hat_point(sim.cast(w), POSES[A[w]["pose"][f]], EXPRS[A[w]["expr"][f]])
                fc = 1 if A[w]["fc"][f] >= 0 else -1
                to = (A[w]["x"][f] + fc * hx * A[w]["sx"][f], A[w]["y"][f] + hy * A[w]["sy"][f])
                f_a = max(0, min(f - 1, math.ceil(ta * FPS) - 1))
                fr = (tr["x"][f_a], tr["y"][f_a]) if tr["x"] else to
                q = clamp01((t - ta) / max(1e-6, tb - ta))
                x = fr[0] + (to[0] - fr[0]) * q
                y = fr[1] + (to[1] - fr[1]) * q - 4 * (150 if was_worn else 60) * q * (1 - q)
                front = 2 if was_worn or q >= 0.5 else 1
            elif anc[0] == "held":
                x, y = hand_point(anc[1], f, p, anc)
                r = A[anc[1]]["r"][f] * 0.5
                front = 1 if Pd["size"] != "big" else 0
                if Pd["size"] != "big":
                    A[anc[1]]["carry"][f] = 2   # a small thing in the hand: the 3D people stretch that arm out to it
                if Pd["size"] == "big":
                    A[anc[1]]["carry"][f] = 1
                    gy0 = anc[3] if len(anc) >= 4 else y
                    if y < gy0 - 4:   # off the ground: it swings, sand pours out, the carrier strains
                        r = 5 * math.sin(2 * math.pi * 1.2 * t)
                        lifted.setdefault(p, []).append((f, x, y, anc[1], gy0))
            elif anc[0] == "fly":
                _, ta, tb, fr, to, arc = anc
                if fr is None:   # starts where it was the frame before
                    fr = (tr["x"][-1], tr["y"][-1]) if tr["x"] else to
                    anc_l = list(anc)
                    anc_l[3] = fr
                    for i, (tt, aa) in enumerate(sim.anchors[p]):
                        if aa is anc:
                            sim.anchors[p][i] = (tt, tuple(anc_l))
                q = clamp01((t - ta) / max(1e-6, tb - ta))
                x = fr[0] + (to[0] - fr[0]) * q
                y = fr[1] + (to[1] - fr[1]) * q - 4 * arc * q * (1 - q) + Pd["h"] / 2 * q * 0
                r = 540 * q * (1 if to[0] >= fr[0] else -1) if arc > 100 else 0
                front = 1
            elif anc[0] == "on":
                pi = P.get(anc[1])
                if pi:
                    x, y = pi["x"][f] + anc[2], pi["y"][f] + anc[3]
                else:
                    x, y = sim.resolve(anc, p, t)
            else:
                x, y = anc[1], anc[2]
            stv = 0
            for tt, v in sim.pstate[p]:
                if tt <= t + 1e-9:
                    stv = v
            if stv == 3:   # being eaten: shrink in three bites
                t3 = next(tt for tt, v in sim.pstate[p] if v == 3)
                t9 = next(tt for tt, v in sim.pstate[p] if v == 9)
                q = clamp01((t - t3) / max(1e-6, t9 - t3))
                s = max(0.05, 1 - math.floor(q * 3) / 3)
            # shake just before a break
            for tt, v in sim.pstate[p]:
                if v == 1 and tt - 0.3 <= t < tt:
                    x += 7 * math.sin(2 * math.pi * 22 * t)
            if anc[0] == "worn" and p.startswith("bald_cap"):
                A[anc[1]]["bald"][f] = 1
                stv = 9
            tr["x"].append(round(x, 1))
            tr["y"].append(round(y, 1))
            tr["r"].append(round(r, 1))
            tr["s"].append(round(s, 3))
            tr["st"].append(stv)
            if not front and anc[0] == "at":
                for b in sim.actors:
                    if sim.cast(b).get("fixed"):
                        bx, by_ = sim.start_pos[b]
                        if math.hypot(x - bx, y - by_) < 150:
                            front = 1
            tr["front"].append(front)
            tr["own"].append(sim_ids.index(anc[1]) if anc[0] in ("held", "worn") and anc[1] in sim_ids else -1)
        P[p] = tr
    fx = list(sim.fx)
    for p, rows in lifted.items():
        f0, x0, _, who, gy0 = rows[0]
        fx.append({"k": "dust", "f0": f0, "f1": f0 + 14, "x": x0, "y": gy0, "a": None})
        fx.append({"k": "sandfall", "f0": f0, "f1": min(N - 1, f0 + 40), "x": 0, "y": 0, "a": None, "p": p})
        fx.append({"k": "sweat", "f0": f0, "f1": rows[-1][0], "x": 0, "y": 0, "a": who})
        cues.append({"t": round(f0 / FPS, 3), "kind": "rattle"})
    # tap drips: the running gag of Night Kettle (stops while something plugs the spout)
    for a in sim.actors:
        if sim.cast(a)["rig"] == "tap":
            x0, y0 = sim.start_pos[a]
            px_, py_ = sim.cast(a).get("plug", [94, 40])
            sx, sy = x0 + px_, y0 + py_
            sink_y = sim.marks.get("sink", {"y": y0 + 250})["y"] - 20
            period = 1.7
            t = 0.4
            while t < sim.total - 0.5:
                fi = min(int(t * FPS), N - 1)
                plugged = any(P[p]["st"][fi] != 9 and (math.hypot(P[p]["x"][fi] - sx, P[p]["y"][fi] - S["props"][p]["h"] / 2 - sy) < 60
                                                     or (S["props"][p].get("cover") and math.hypot(P[p]["x"][fi] - x0, P[p]["y"][fi] - y0) < 90))
                              for p in P)
                if not plugged:
                    fx.append({"k": "drip", "f0": int(t * FPS), "f1": int((t + 0.55) * FPS), "x": sx, "y": sy, "a": None, "y2": sink_y})
                    cues.append({"t": round(t + 0.45, 3), "kind": "drip"})
                t += period
    def direct(VW: int, VH: int) -> dict:
        """Camera for an output view VW x VH px over the stage SW x SH px."""
        ZM = max(VW / SW, VH / SH)
        # camera: eases to each target, then follows it softly; shakes on impacts
        cam = {k: [] for k in ("x", "y", "z")}
        cx, cy, cz = SW / 2, SH / 2, ZM
        ev = sorted(sim.cam, key=lambda c: c["t"])
        first = True
        for f in range(N):
            t = f / FPS
            cur = ev[0]
            for c in ev:
                if c["t"] <= t + 1e-9:
                    cur = c
            tg = cur["target"]
            carried = [q for q in P if S["props"][q]["size"] == "big" and sim.anchor_at(q, t)[0] == "held"]

            def prop_box(q):
                pd = S["props"][q]
                return (P[q]["x"][f] - pd["w"] * 0.55, P[q]["x"][f] + pd["w"] * 0.55, P[q]["y"][f] - pd["h"] - 10, P[q]["y"][f] + 10)
            if tg == "wide":   # the auto director: during a key action, frame just who/what is involved
                fo = [fw for fw in sim.focus if fw[0] - 0.15 <= t <= fw[1] + 0.5]
                if fo:
                    tg = [x for x in fo[-1][2] if x in A or x in P]
                    if not tg:
                        tg = "wide"
            if isinstance(tg, list):   # group framing
                tg = tg + [q for q in carried if q not in tg and any(sim.anchor_at(q, t)[1] == b for b in tg)]
                xs, ys = [], []
                for b in tg:
                    if b in A:
                        hb = sim.cast(b)["h"]
                        xs += [A[b]["x"][f] - hb * 0.6, A[b]["x"][f] + hb * 0.6]
                        ys += [A[b]["y"][f] - hb * 1.2, A[b]["y"][f] + 30]
                    else:
                        pd = S["props"][b]
                        xs += [P[b]["x"][f] - pd["w"] * 0.6, P[b]["x"][f] + pd["w"] * 0.6]
                        ys += [P[b]["y"][f] - pd["h"] - 20, P[b]["y"][f] + 20]
                dz = max(ZM, min(1.5 * ZM, VW * 0.9 / max(1, max(xs) - min(xs) + 80), VH * 0.75 / max(1, max(ys) - min(ys) + 160)))
                dx, dy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2 - 30
            elif tg == "wide":   # auto framing: fit every on-screen character (and carried props) with a margin
                xs, ys = [], []
                for b in A:
                    bx, by_ = A[b]["x"][f], A[b]["y"][f]
                    if -60 <= bx <= SW + 60 and 0 <= by_ <= SH + 40:
                        hb = sim.cast(b)["h"]
                        xs += [bx - hb * 0.7, bx + hb * 0.7]
                        ys += [by_ - hb * 1.25, by_ + 30]
                for q in carried:
                    x0_, x1_, y0_, y1_ = prop_box(q)
                    if -60 <= P[q]["x"][f] <= SW + 60:
                        xs += [x0_, x1_]
                        ys += [y0_, y1_]
                if xs:
                    dz = max(ZM, min((1.32 if len(xs) > 2 else 1.5) * ZM, VW * 0.92 / max(1, max(xs) - min(xs) + 120), VH * 0.8 / max(1, max(ys) - min(ys) + 200)))
                    dx = (min(xs) + max(xs)) / 2
                    dy = (min(ys) + max(ys)) / 2 - 40
                else:
                    dx, dy, dz = SW / 2, SH / 2, ZM
            else:
                if tg in A:
                    dx, dy = A[tg]["x"][f], A[tg]["y"][f] - sim.cast(tg)["h"] * 0.55
                    hh = sim.cast(tg)["h"]
                else:
                    dx, dy = P[tg]["x"][f], P[tg]["y"][f] - S["props"][tg]["h"] * 0.5
                    hh = S["props"][tg]["h"]
                # never crop a character standing right next to the target: widen to include it
                xs, ys = [dx - hh * 0.6, dx + hh * 0.6], [dy - hh * 0.6, dy + hh * 0.6]
                for b in A:
                    if b == tg:
                        continue
                    bx, by_ = A[b]["x"][f], A[b]["y"][f]
                    if abs(bx - dx) < 420 and abs(by_ - (dy + hh * 0.55)) < 500 and -60 <= bx <= SW + 60:
                        hb = sim.cast(b)["h"]
                        xs += [bx - hb * 0.6, bx + hb * 0.6]
                        ys += [by_ - hb * 1.1, by_ + 20]
                dx, dy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
                dz = max(ZM, min(cur["zoom"] * ZM, VW * 0.94 / max(1, max(xs) - min(xs)), VH * 0.9 / max(1, max(ys) - min(ys))))
            # no half-cut characters: anyone partly inside the planned view is brought fully into it (zooming out)
            for _ in range(2):
                hw, hh2 = VW / 2 / dz, VH / 2 / dz
                vx0, vx1, vy0, vy1 = dx - hw, dx + hw, dy - hh2, dy + hh2
                grow = []
                boxes = [(A[b]["x"][f] - sim.cast(b)["h"] * 0.55, A[b]["x"][f] + sim.cast(b)["h"] * 0.55,
                          A[b]["y"][f] - sim.cast(b)["h"] * 1.1, A[b]["y"][f] + 10, A[b]["x"][f]) for b in A]
                boxes += [(*prop_box(q), P[q]["x"][f]) for q in carried]
                for bx0, bx1, by0, by1, bxc in boxes:
                    inside = bx0 >= vx0 and bx1 <= vx1 and by0 >= vy0 and by1 <= vy1
                    touching = bx1 > vx0 and bx0 < vx1 and by1 > vy0 and by0 < vy1
                    if touching and not inside and -100 <= bxc <= SW + 100:
                        grow.append((bx0, bx1, by0, by1))
                if not grow:
                    break
                xs = [vx0 + 40, vx1 - 40] + [g[0] - 30 for g in grow] + [g[1] + 30 for g in grow]
                ys = [vy0 + 60, vy1 - 60] + [g[2] - 30 for g in grow] + [g[3] + 30 for g in grow]
                dx, dy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
                dz = max(ZM, min(dz, VW / max(1, max(xs) - min(xs)), VH / max(1, max(ys) - min(ys))))
            since = t - cur["t"]
            k = 1.0 if first else (0.2 if isinstance(tg, str) and tg != "wide" and since < 0.5 else 0.16 if isinstance(tg, list) else 0.08 if tg == "wide" else 0.12)
            if not first and dz < cz - 0.02:
                k = max(k, 0.3)   # widening to keep someone whole: do it fast, a half-cut character reads as a mistake
            first = False
            cz += (dz - cz) * k
            cx += (dx - cx) * k
            cy += (dy - cy) * k
            hw, hh = VW / 2 / cz, VH / 2 / cz
            cx = min(max(cx, hw), SW - hw)
            cy = min(max(cy, hh), SH - hh)
            sx = sy = 0.0
            for sh in sim.shakes:
                if sh["t"] <= t < sh["t"] + sh["dur"]:
                    q = 1 - (t - sh["t"]) / sh["dur"]
                    sx += sh["amp"] * q * noise(1, f)
                    sy += sh["amp"] * q * noise(2, f)
            cam["x"].append(round(cx + sx, 1))
            cam["y"].append(round(cy + sy, 1))
            cam["z"].append(round(cz, 4))
        return cam
    SW, SH = W, H
    cam = landscape_camera(sim, A, P, S, N) if W > H else direct(W, H)
    cam_v = portrait_camera(sim, A, P, S, N) if W > H else None
    cast = [{"id": a, "rig": sim.cast(a)["rig"], "h": sim.cast(a)["h"], "colors": sim.cast(a)["colors"],
             "head": sim.cast(a)["head"]} for a in sim.actors]
    props_meta = [{"id": p, "kind": p, "h": S["props"][p]["h"], "w": S["props"][p]["w"]} for p in P]
    cues.sort(key=lambda c: c["t"])
    res = {
        "props": {"series": S["key"], "set": ep["set"], "weather": ep.get("weather") or S["weathers"][0],
                  "palette": S["palette"], "frames": N, "seconds": round(N / FPS, 3), "width": W, "height": H,
                  "cast": cast, "propList": props_meta, "A": A, "P": P, "cam": cam, "cam_v": cam_v, "fx": fx,
                  "poses": POSES, "exprs": EXPRS, "seed": sum(map(ord, ep.get("title", "")))},
        "cues": cues, "beats": sim.beats, "total": sim.total, "events": sorted(sim.events),
    }
    if S.get("directed"):
        res["acts"] = sim.acts_t
        res = director.direct(res, S)
    return res
