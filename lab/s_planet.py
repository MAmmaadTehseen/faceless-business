"""lab/s_planet.py: spec for Short S1 'planet' (lab/rnd/scripts.md S1, lab/judge/kit-art.md S1,
lab/build/refs-plan.md, judge notes lab/judge/planet-r1.md).

Round 2 layout (top to bottom, text only where gate G5 allows, y 200-1460):
  headline 224-464 | race bars + DAY clock 470-690 (they become the verdict) | captions 700-790 |
  orrery 800-1600 in Earth's rotating frame (Earth fixed at the bottom, Sun above it, the stars
  turning once a year) | foreground: Mars' faint orbit ring, Earth glow (no text).
Departures from scripts.md, and why:
- Distances on screen in million km, whole numbers (art direction: counters whole or 1-decimal).
  Physics Today's 1.14 / 1.04 AU = 170 / 156 million km; our 8-year sim gives 170 / 155
  (1.136 / 1.039 AU) and screen + voice use the sim's own numbers (lab/facts_planet.py).
- The averages cross at day ~255 for this start (Mercury at 210 deg); the crossing is shown as an
  event, and the result is the 8-year (5 whole Venus cycles) average, shown after a 1.7 s fast-forward.
- Two-part verdict (refs-plan 2): on average Mercury; Venus only wins the closest pass.
"""
from __future__ import annotations

import math

import numpy as np

import facts_planet as fp

ID = "planet"
COMPOSITION = "Planet"
VOICE = "am_michael"
SEED = "planet-s1"
FPS = 30

TITLE = "Which planet is closest to Earth?"
HEADLINE = [[{"t": "Closest to Earth:"}], [{"t": "Venus", "c": "A"}, {"t": "or"}, {"t": "Mercury?", "c": "B"}]]
HOOKS = {
    "H1": "Which planet is closest to Earth? Venus, or Mercury?",
    "H2": "Your textbook says Venus. Your calculator says Mercury. Who's right?",
    "H3": "Venus gets closer to Earth than any other planet. So why isn't it our closest?",
}


def paragraphs() -> list[dict]:
    """Directed per sentence (owner-voice-feedback.md): own speed, planned silence (`lead`, added to
    the ~0.24 s sentence join) before the turn and before the answer, reactive short lines."""
    L = lambda i, sp, text, lead=0.0: {"id": i, "speed": sp, "lead": lead, "text": text}  # noqa: E731
    return [
        L("hook", 1.04, "Which planet is closest to Earth?"),
        L("hook2", 0.98, "Venus, or Mercury?"),
        L("hook3", 1.06, "Most people say Venus."),
        L("run", 1.1, "And right now? It's winning."),
        L("run2", 1.1, "Let's keep an average."),
        L("run3", 1.12, "Venus swings away, behind the Sun, and its average climbs."),
        L("wait", 0.94, "But wait.", 0.16),
        L("run4", 1.1, "Mercury never gets that close. But it never gets that far. It hugs the Sun."),
        L("turn", 0.98, "Now watch the averages.", 0.4),
        L("turn2", 0.96, "Closer."),
        L("turn3", 1.04, "There!"),
        L("turn4", 1.12, "Fast forward, eight years."),
        L("verdict", 1.06, "On average, Mercury wins: a hundred fifty-five, to a hundred seventy.", 0.36),
        L("loop", 1.02, "Venus only wins the closest pass."),
    ]


SUBS = {"a hundred fifty-five": "155", "a hundred seventy": "170", "a hundred and fifty-five": "155",
        "a hundred and seventy": "170", "kilometres": "km"}

# ---------------------------------------------------------------- geometry (screen px)
S = 450.0                       # px per AU (round 3: wider so 1.3x planets clear Earth at Venus' inferior conjunction)
SUN = (540.0, 1188.0)
EARTH = (SUN[0], SUN[1] + S)    # fixed at 6 o'clock
RAD = {"Sun": 80, "Earth": 62, "Venus": 56, "Mercury": 39}   # round 3: ~1.3x (Earth less, so Venus clears it)
MKM = fp.AU_1e6KM
R0 = 0.15                       # sim days per frame for the first 1.2 s and after the fast-forward
PRE = 24                        # pre-roll frames (trails exist at frame 0)
SEAM = 20                       # loop seam frames
BARS = {"x": 56, "y": 470, "w": 832, "h": 220, "x0": 290, "x1": 590, "max": 210}
CAP = {"y": 762, "size": 76, "top": 700, "bottom": 792, "gap": 36, "pad": 14}
LEGAL = {"x0": 56, "x1": 888, "y0": 800, "y1": 1458}   # where planet labels may sit
LABEL_H = 44
EARTH_LABEL = {"x": EARTH[0] - RAD["Earth"] - 2 - 132, "y": 1488, "w": 132, "h": LABEL_H}   # above-left of Earth, out of the Shorts UI band
CHART = {"x0": 70, "x1": 1010, "y0": 1732, "y1": 1892, "max": 270, "step": 2.0}       # bottom band: distance-vs-time strip (no text)
RING_TAG = {"M": ("MERCURY AVG", -140.0), "V": ("VENUS AVG", -65.0)}                   # tag text, angle (deg) from Earth


def _word(timings, text, nth=1, para=None):
    k = 0
    for t in timings:
        if para and not t["id"].startswith(para):
            continue
        for w in t["words"]:
            if _norm(w["text"]) == _norm(text):
                k += 1
                if k == nth:
                    return w
    raise KeyError(text)


def _norm(s: str) -> str:
    return "".join(c for c in s.lower() if c.isalnum())


def screen_angle(body: str, day: float) -> float:
    """Screen angle (SVG, y down) of a body around the Sun in Earth's rotating frame."""
    return math.pi / 2 - (fp.angle(body, day) - fp.angle("Earth", day))


def cross_day_exact() -> float:
    days = np.arange(200.0, 320.0, 0.01)
    av_v = fp.running("Venus", days, step=0.01)[0]
    av_m = fp.running("Mercury", days, step=0.01)[0]
    return float(days[int(np.argmax(av_v - av_m > 0))])


def _smooth(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


@__import__("functools").lru_cache(maxsize=None)
def _label_width(text: str, size: int = 32) -> float:
    from PIL import ImageFont
    from pathlib import Path
    font = ImageFont.truetype(str(Path(__file__).resolve().parents[1] / "assets/fonts/ofl/Poppins-ExtraBold.ttf"), size)
    return font.getlength(text) + 28


def schedule(timings: list[dict]) -> dict:
    from camera import camera, to_screen
    f = lambda t: int(round(t * FPS))  # noqa: E731
    w_most = _word(timings, "Most")
    w_avg = _word(timings, "average", para="run")
    w_swings = _word(timings, "swings")
    w_merc = _word(timings, "Mercury", 1, para="run")
    w_watch = _word(timings, "watch")
    w_there = _word(timings, "There")
    w_fast = _word(timings, "Fast")
    verdict = next(t for t in timings if t["id"] == "verdict")
    loop = next(t for t in timings if t["id"] == "loop")
    w_155 = _word(timings, "fifty-five")
    w_170 = _word(timings, "seventy")
    end_t = timings[-1]["words"][-1]["end"] + 0.25
    N = f(end_t)

    fGo = 36                                     # 1.2 s: the planets race off (▶▶)
    crossF = f(w_there["start"] - 0.45)          # shown before it is said
    fFF = f(w_fast["start"]) - 2                 # fast-forward to year 8
    fV = f(verdict["words"][0]["start"]) - 3     # verdict
    fFFend = fV - 2
    assert fFFend - fFF >= 45, ("fast-forward too short", fFFend - fFF)
    seam0 = N - SEAM
    cd = cross_day_exact()
    d_go = R0 * fGo
    rate = (cd - d_go) / (crossF - fGo)
    d_ff0 = d_go + (fFF - fGo) * rate

    frames = np.arange(-PRE, N)
    day = np.empty(len(frames))
    for i, fr in enumerate(frames):
        if fr <= fGo:
            d = R0 * fr
        elif fr <= fFF:
            d = d_go + (fr - fGo) * rate
        elif fr <= fFFend:
            d = d_ff0 + _smooth((fr - fFF) / (fFFend - fFF)) * (fp.RUN_DAYS - d_ff0)   # a time-lapse speed ramp
        else:
            d = fp.RUN_DAYS + R0 * (fr - fFFend)
        day[i] = d

    # averages: running from day 0, frozen at the 8-year value after the fast-forward
    avg_days = np.minimum(np.maximum(day, 0), fp.RUN_DAYS)
    av_v, _, _, _ = fp.running("Venus", avg_days)
    av_m, _, _, _ = fp.running("Mercury", avg_days)
    ang_v = np.array([screen_angle("Venus", d) for d in day])
    ang_m = np.array([screen_angle("Mercury", d) for d in day])
    star = 2 * np.pi * day / fp.P["Earth"]

    # loop seam: angles return to frame 0 the short way (a rewind), values to their frame-0 values
    seam = np.zeros(len(frames))
    k0 = PRE
    for arr in (ang_v, ang_m, star):
        e = arr[seam0 + PRE]
        back = (arr[k0] - e + math.pi) % (2 * math.pi) - math.pi
        for i, fr in enumerate(frames):
            if fr >= seam0:
                arr[i] = e + back * _smooth((fr - seam0) / (SEAM - 1))
    for i, fr in enumerate(frames):
        if fr >= seam0:
            seam[i] = _smooth((fr - seam0) / (SEAM - 1))
    rV, rM = fp.R["Venus"] * S, fp.R["Mercury"] * S
    vx, vy = SUN[0] + rV * np.cos(ang_v), SUN[1] + rV * np.sin(ang_v)
    mx, my = SUN[0] + rM * np.cos(ang_m), SUN[1] + rM * np.sin(ang_m)
    now_v = np.hypot(vx - EARTH[0], vy - EARTH[1]) / S
    now_m = np.hypot(mx - EARTH[0], my - EARTH[1]) / S
    # displayed averages: at the seam they return to the frame-0 values (avg over zero time = now)
    shown_v = av_v * MKM * (1 - seam) + av_v[PRE] * MKM * seam
    shown_m = av_m * MKM * (1 - seam) + av_m[PRE] * MKM * seam
    clock = np.where(frames >= seam0, (fp.RUN_DAYS + R0 * (seam0 - fFFend)) * (1 - seam), np.maximum(day, 0))

    k = PRE + crossF
    assert av_v[k] >= av_m[k] and av_v[k - 2] < av_m[k - 2], "cross frame mismatch"
    final = {"V": round(float(av_v[PRE + fFFend + 1]) * MKM), "M": round(float(av_m[PRE + fFFend + 1]) * MKM),
             "closest": round((1 - fp.R["Venus"]) * MKM)}
    assert final["M"] == 155 and final["V"] == 170, final       # G1: voice == sim
    # whirl: angle swept per frame (for motion streaks during the fast-forward)
    dv = np.diff(ang_v, prepend=ang_v[0])
    dm = np.diff(ang_m, prepend=ang_m[0])

    cam = camera(N, SEAM, SEED, shakes=[crossF, fV + 4], whips=[fGo, fFF], punch=0.05, drift=0.03)

    # ------------------------------------------------------------ verdict rings (round 3)
    # 8-year average distance from Earth, drawn as rings centred on Earth; radii from the sim's own
    # averages (AU * px/AU), never hand numbers. Tags sit on the rings, fixed in screen space.
    ring_au = {k: float(fp.running(b, np.array([fp.RUN_DAYS]))[0][0]) for k, b in (("V", "Venus"), ("M", "Mercury"))}
    rings = {k: round(v * S, 2) for k, v in ring_au.items()}
    tf = min(N - 1, fV + 12)
    tags = {}
    for k, (text, deg) in RING_TAG.items():
        a = math.radians(deg)
        wx, wy = EARTH[0] + rings[k] * math.cos(a), EARTH[1] + rings[k] * math.sin(a)
        cx, cy = to_screen(cam, tf, wx, wy)
        w = _label_width(text)
        tx = min(max(cx - w / 2, LEGAL["x0"]), LEGAL["x1"] - w)       # stays on the ring, inside the frame
        tags[k] = {"x": round(tx, 1), "y": round(cy - LABEL_H / 2, 1), "w": round(w, 1), "h": LABEL_H, "text": text,
                   "from": fV + 6, "to": seam0}
    # distance-vs-time strip for the bottom band: true distance and running average, every 2 days
    cd_days = np.arange(0.0, fp.RUN_DAYS + 1e-9, CHART["step"])
    chart = {**CHART, "n": len(cd_days)}
    for k, body in (("V", "Venus"), ("M", "Mercury")):
        avg_c, _, _, now_c = fp.running(body, cd_days)
        chart["d" + k] = [round(float(x) * MKM, 1) for x in now_c]
        chart["a" + k] = [round(float(x) * MKM, 1) for x in avg_c]

    # ------------------------------------------------------------ planet labels (screen space)
    labels = place_labels(N, cam, vx, vy, mx, my, ev_loop=f(loop["words"][0]["start"]), seam0=seam0, ff=((fGo - 2, fGo + 12), (fFF, fFFend + 4)),
                          tags=tags)

    r2 = lambda a: [round(float(x), 2) for x in a]  # noqa: E731
    props = {
        "seed": SEED, "seconds": N / FPS, "frames": N, "pre": PRE, "seam": SEAM,
        "sun": SUN, "earth": EARTH, "S": S, "rad": RAD, "rV": rV, "rM": rM, "headline": HEADLINE,
        "bars": BARS, "cap": CAP, "earthLabel": EARTH_LABEL,
        "ev": {"go": fGo, "most": f(w_most["start"]), "avg": f(w_avg["start"]), "swing": f(w_swings["start"]),
               "merc": f(w_merc["start"]), "watch": f(w_watch["start"]), "cross": crossF,
               "there": f(w_there["start"]), "wait": f(_word(timings, "wait")["start"]), "ff": fFF, "ffEnd": fFFend, "verdict": fV,
               "sayM": f(next(w for w in verdict["words"] if w["text"] == "a")["start"]), "sayV": f([w for w in verdict["words"] if w["text"] == "a"][1]["start"]),
               "num": f(w_155["start"]), "v170": f(w_170["start"]), "loop": f(loop["words"][0]["start"]),
               "seam": seam0},
        "day": r2(clock), "vx": r2(vx), "vy": r2(vy), "mx": r2(mx), "my": r2(my),
        "dv": [round(float(x), 4) for x in dv], "dm": [round(float(x), 4) for x in dm],
        "angV": [round(float(x), 4) for x in ang_v], "angM": [round(float(x), 4) for x in ang_m],
        "star": [round(float(x), 4) for x in star],
        "avgV": r2(shown_v), "avgM": r2(shown_m), "nowV": r2(now_v * MKM), "nowM": r2(now_m * MKM),
        "final": final, "cam": cam, "labels": labels, "rings": rings, "ringAU": ring_au, "tags": tags, "chart": chart,
    }
    props["thumbFrame"] = int(frames[int(np.argmax(day >= 225))])
    assert props["thumbFrame"] < crossF
    # ------------------------------------------------------------ SFX cues (voice.md s5)
    T = lambda fr: fr / FPS  # noqa: E731
    cues = [{"t": 0.0, "kind": "tick"}, {"t": T(fGo), "kind": "sweep", "dur": 0.5},
            {"t": T(f(w_most["start"])), "kind": "blip", "pitch": 700},
            {"t": T(crossF), "kind": "hit"}, {"t": T(crossF + 1), "kind": "whoosh", "dur": 0.22, "seed": 5},
            {"t": T(fFFend), "kind": "sweep", "dur": (fFFend - fFF) / FPS},
            {"t": T(fV + 4), "kind": "hit", "level": -15.0},
            {"t": T(f(w_155["start"])), "kind": "chime"},
            {"t": T(f(_word(timings, "wait")["start"])), "kind": "blip", "pitch": 520, "level": -22.0},
            {"t": T(f(w_watch["start"])) - 0.3, "kind": "whoosh", "dur": 0.3, "seed": 9},
            {"t": T(seam0 + 2), "kind": "rewind", "dur": 0.6}, {"t": T(N - 1) + 0.02, "kind": "tick"}]
    last = None
    for fr in range(fGo + 6, crossF, 5):         # counter ticks, at most 6/s
        val = (round(av_v[fr + PRE] * MKM), round(av_m[fr + PRE] * MKM))
        if val != last:
            cues.append({"t": T(fr), "kind": "tick"})
            last = val
    for c in range(1, 6):                        # one blip per completed Venus cycle (fast-forward)
        idx = int(np.argmax(day >= c * fp.SYN_VENUS - 1e-6))
        if day[idx] >= c * fp.SYN_VENUS - 1e-6:
            cues.append({"t": T(frames[idx]), "kind": "blip", "pitch": 800 + 120 * c, "level": -24.0})
    return {"props": props, "cues": cues, "frames": N,
            "checks": {"turn_frac": round(fFFend / N, 3), "cross_frac": round(crossF / N, 3), "payoff_frac": round(fV / N, 3),
                       "cross_day": round(cd, 2), "run_rate_days_per_frame": round(rate, 3),
                       "fast_forward_s": round((fFFend - fFF) / FPS, 2),
                       "verdict_to_end_s": round((N - fV) / FPS, 2)}}


def _rect_hits(a, b, pad=6):
    return a[0] < b[0] + b[2] + pad and b[0] < a[0] + a[2] + pad and a[1] < b[1] + b[3] + pad and b[1] < a[1] + a[3] + pad


def place_labels(N, cam, vx, vy, mx, my, ev_loop, seam0, ff=(), tags=None):
    """Name labels for Venus and Mercury, placed per frame in screen space: keep the previous side
    while it is clear, else take the first clear side; positions glide (no jumps). Every candidate
    is checked against the other planets, the Sun, Earth, the Earth label, the other label and the
    text zones."""
    from camera import to_screen
    sides = ["right", "left", "below", "above", "above-right", "above-left", "below-right", "below-left"]
    sides += [f"{b}:{d}" for d in (40, -40, 80, -80, 120, -120) for b in ("below", "above")]   # shifted along x
    out = {"V": [], "M": []}
    prev = {"V": "right", "M": "below"}
    pos = {}
    er = (EARTH_LABEL["x"], EARTH_LABEL["y"], EARTH_LABEL["w"], EARTH_LABEL["h"])
    for fr in range(N):
        z = cam["zoom"][fr]
        sv = to_screen(cam, fr, vx[fr + PRE], vy[fr + PRE])
        sm = to_screen(cam, fr, mx[fr + PRE], my[fr + PRE])
        ss = to_screen(cam, fr, *SUN)
        se = to_screen(cam, fr, *EARTH)
        discs = {"V": (sv, RAD["Venus"] * z), "M": (sm, RAD["Mercury"] * z), "S": (ss, RAD["Sun"] * z + 10),
                 "E": (se, RAD["Earth"] * z)}
        placed = [er] + [(t["x"], t["y"] - 4, t["w"], t["h"] + 8) for t in (tags or {}).values() if t["from"] - 8 <= fr < t["to"]]
        for key in ("V", "M"):
            text = "VENUS" if key == "V" else "MERCURY"
            w = _label_width(text)
            (cx, cy), r = discs[key]
            def cand(side):
                g = 12
                if ":" in side:
                    base, d = side.split(":")
                    y = cy + r + g if base == "below" else cy - r - g - LABEL_H
                    return (cx - w / 2 + int(d), y, w, LABEL_H)
                if side == "right":
                    return (cx + r + g, cy - LABEL_H / 2, w, LABEL_H)
                if side == "left":
                    return (cx - r - g - w, cy - LABEL_H / 2, w, LABEL_H)
                if side == "below":
                    return (cx - w / 2, cy + r + g, w, LABEL_H)
                if side == "above-right":
                    return (cx + 0.2 * r, cy - r - g - LABEL_H, w, LABEL_H)
                if side == "above-left":
                    return (cx - 0.2 * r - w, cy - r - g - LABEL_H, w, LABEL_H)
                if side == "below-right":
                    return (cx + 0.2 * r, cy + r + g, w, LABEL_H)
                if side == "below-left":
                    return (cx - 0.2 * r - w, cy + r + g, w, LABEL_H)
                return (cx - w / 2, cy - r - g - LABEL_H, w, LABEL_H)

            def ok(rc):
                if rc[0] < LEGAL["x0"] or rc[0] + rc[2] > LEGAL["x1"] or rc[1] < LEGAL["y0"] or rc[1] + rc[3] > LEGAL["y1"]:
                    return False
                for k2, ((dx, dy), dr) in discs.items():
                    if _rect_hits(rc, (dx - dr, dy - dr, 2 * dr, 2 * dr), pad=4):
                        return False
                return not any(_rect_hits(rc, p) for p in placed)
            order = [prev[key]] + [s for s in sides if s != prev[key]]
            choice = next((s for s in order if ok(cand(s))), None)
            if choice is None:
                choice = prev[key]
                vis = 0.0
            else:
                vis = 1.0
            prev[key] = choice
            target = cand(choice)
            if key in pos:
                px, py, pv = pos[key]
                # glide: follow the planet exactly, ease only the side offset
                ox, oy = target[0] - cx, target[1] - cy
                pox, poy = pos[key + "o"]
                k = 1.0 if any(a <= fr <= b for a, b in ff) else 0.5    # no lag in whips / whirl
                ox, oy = pox + (ox - pox) * k, poy + (oy - poy) * k
                pv = pv + (vis - pv) * 0.4
            else:
                ox, oy, pv = target[0] - cx, target[1] - cy, vis
            pos[key + "o"] = (ox, oy)
            pos[key] = (cx + ox, cy + oy, pv)
            rect = (cx + ox, cy + oy, w, LABEL_H)
            placed.append(rect)
            out[key].append([round(rect[0], 1), round(rect[1], 1), round(w, 1), round(pv, 2), text])
    return out


def text_rects(props: dict) -> list[dict]:
    b = props["bars"]
    return [
        {"id": "bars", "x": b["x"], "y": b["y"], "w": b["w"], "h": b["h"]},
        {"id": "captions", "x": 90, "y": CAP["top"], "w": 810, "h": CAP["bottom"] - CAP["top"]},
        {"id": "headline", "x": 72, "y": 200, "w": 936, "h": 270},
        {"id": "earthLabel", **{k: EARTH_LABEL[k] for k in ("x", "y", "w", "h")}},
    ] + [{"id": "tag" + k, "x": t["x"], "y": t["y"], "w": t["w"], "h": t["h"],
          "active": (lambda fr, t=t: t["from"] <= fr < t["to"])} for k, t in props.get("tags", {}).items()]


def moving_objects(props: dict) -> list[dict]:
    """Planets in screen space (camera applied), for the collision check. During the fast-forward
    the planets are motion streaks; they are still checked."""
    from camera import to_screen
    pre, cam = props["pre"], props["cam"]

    def obj(name, xs, ys, r):
        def at(f):
            x, y = to_screen(cam, f, xs[f + pre], ys[f + pre])
            return x, y, r * cam["zoom"][f]
        return {"id": name, "at": at, "active": lambda f: True}
    return [obj("Venus", props["vx"], props["vy"], RAD["Venus"]),
            obj("Mercury", props["mx"], props["my"], RAD["Mercury"])]


def extra_checks(props: dict, stats: dict) -> dict:
    """Labels: never off the legal zone, never over a planet, the Sun or another label (> 6 frames)."""
    from camera import to_screen
    n, pre, cam = props["frames"], props["pre"], props["cam"]
    worst, where, run = 0, None, {"V": 0, "M": 0}
    for f in range(n):
        z = cam["zoom"][f]
        discs = [(to_screen(cam, f, props["vx"][f + pre], props["vy"][f + pre]), RAD["Venus"] * z),
                 (to_screen(cam, f, props["mx"][f + pre], props["my"][f + pre]), RAD["Mercury"] * z),
                 (to_screen(cam, f, *SUN), RAD["Sun"] * z),
                 (to_screen(cam, f, *EARTH), RAD["Earth"] * z)]
        lv, lm = props["labels"]["V"][f], props["labels"]["M"][f]
        rects = {"V": (lv[0], lv[1], lv[2], LABEL_H, lv[3]), "M": (lm[0], lm[1], lm[2], LABEL_H, lm[3])}
        er = (EARTH_LABEL["x"], EARTH_LABEL["y"], EARTH_LABEL["w"], EARTH_LABEL["h"])
        for k, rc in rects.items():
            if rc[4] < 0.5:
                run[k] = 0
                continue
            bad = rc[0] < 56 or rc[0] + rc[2] > 888 or rc[1] + rc[3] > 1460 or rc[1] < CAP["bottom"]
            bad |= any(_rect_hits(rc[:4], ((x - r), (y - r), 2 * r, 2 * r), pad=0) for (x, y), r in discs)
            other = rects["M" if k == "V" else "V"]
            bad |= other[4] >= 0.5 and _rect_hits(rc[:4], other[:4], pad=0)
            bad |= _rect_hits(rc[:4], er, pad=0)
            run[k] = run[k] + 1 if bad else 0
            if run[k] > worst:
                worst, where = run[k], (k, f)
    # round 3: the verdict rings must be the sim's 8-year averages (recomputed here, independently of props)
    ring_err = {}
    for k, body in (("V", "Venus"), ("M", "Mercury")):
        days = np.arange(0.0, fp.RUN_DAYS + 0.005, 0.01)
        d = fp.dist(body, days)
        mean_au = float(np.sum((d[1:] + d[:-1]) / 2 * np.diff(days)) / (days[-1] - days[0]))
        ring_err[k] = round(abs(props["rings"][k] / S - mean_au) * MKM, 3)          # million km
    rings_ok = (max(ring_err.values()) < 0.5 and props["rings"]["M"] < props["rings"]["V"]
                and round(props["rings"]["M"] / S * MKM) == props["final"]["M"]
                and round(props["rings"]["V"] / S * MKM) == props["final"]["V"])
    hidden = sum(1 for f in range(n) for k in ("V", "M") if props["labels"][k][f][3] < 0.5)
    return {"labels_clear_<=6_frames": (worst <= 6, {"worst_run": worst, "at": where}),
            "labels_hidden_frames": (hidden < 0.05 * n * 2, hidden),
            "fast_forward_1.5-2s": (1.5 <= stats["fast_forward_s"] <= 2.1, stats["fast_forward_s"]),
            # 4.5 s + the owner's planned ~0.5 s beat before the numbers ("Mercury wins: ... 155")
            "verdict_section_<=5.0s_before_loop_line": (
                (props["ev"]["loop"] - props["ev"]["verdict"]) / FPS <= 5.0,
                round((props["ev"]["loop"] - props["ev"]["verdict"]) / FPS, 2)),
            "length_27-31s": (27 <= stats["seconds"] <= 31.0, stats["seconds"]),
            "verdict_rings_match_computed_averages": (rings_ok, {"err_million_km": ring_err, "rings_px": props["rings"]})}


META = {
    "title": TITLE,
    "hooks": HOOKS,
    "description": (
        "Which planet is closest to Earth: Venus or Mercury? A simulation of both orbits over 8 years.\n"
        "On average Mercury is closer (155 million km, 1.04 AU) than Venus (170 million km, 1.14 AU). "
        "Venus only wins the closest pass (41 million km).\n"
        "Sources: https://physicstoday.aip.org/opinion/venus-is-not-earths-closest-neighbor · "
        "https://nssdc.gsfc.nasa.gov/planetary/factsheet/\n"
        "Model: circular, flat orbits, five Venus cycles. Animation made in code. Narration is AI-generated.\n"
        "#space #planets #astronomy"),
    "hashtags": ["#space", "#planets", "#astronomy"],
    "tags": ["which planet is closest to earth", "closest planet to earth", "mercury", "venus",
             "mercury closest planet"],
    "pinned_comment": "Venus or Mercury: which did you pick before the averages crossed?",
    "category": 27,
    "autocomplete": {"phrase": "which planet is closest to earth", "D": 2, "suggestions": 6,
                     "checked": "2026-12-03", "log": "lab/rnd/ideas.md (demand evidence)"},
    "thumbnail": {"file": "cover.png", "size": [2160, 3840], "state": "sim day 225, pre-turn",
                  "set": "after processing succeeds (thumbnails.set), never at insert"},
    "title_chars": len(TITLE),
    "footer": "Animation made in code. Narration is AI-generated.",
}
