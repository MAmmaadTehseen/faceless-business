"""lab/s_planet.py: spec for Short S1 'planet' (lab/rnd/scripts.md S1, lab/judge/kit-art.md S1,
lab/build/refs-plan.md items 1-4 and 7).

Departures from scripts.md, and why:
- One orrery in Earth's rotating frame (Earth fixed at the bottom, the stars turn once a year).
  Both distance lines leave the same Earth, so the comparison is a single glance. The distances
  are exactly those of the circular model.
- Distances on screen in million km, whole numbers (art direction: counters whole or 1-decimal).
  1.14 / 1.04 AU = 170 / 156 million km (AU x 149.6); our 8-year sim gives 170 / 155 (1.136 / 1.039 AU),
  and the screen and voice use the sim's own numbers (lab/facts_planet.py).
- Verdict is two-part (refs-plan 2): on average Mercury; Venus only wins the closest pass.
- The coda "closest to every other planet" is cut so the Turn lands at ~70% of the runtime.

The build (lab/kit/build.py) calls paragraphs(), then schedule(timings) to get props + SFX cues.
"""
from __future__ import annotations

import math

import numpy as np

import facts_planet as fp

ID = "planet"
COMPOSITION = "Planet"
VOICE = "bf_emma"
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
    return [
        {"id": "hook", "speed": 0.95, "text": HOOKS["H1"] + " Most people say Venus. It does come closest of all. "
         "And right now, it's winning easily."},
        {"id": "run", "speed": 1.0, "text": "But planets move. So let's run the clock, and keep an average. "
         "Venus swings away, round behind the Sun, and its average climbs fast. Mercury never gets that close. "
         "But it never gets that far, either, because it never strays far from the Sun."},
        {"id": "turn", "speed": 1.0, "text": "Now watch the averages. Closer. Closer. There. They've crossed."},
        {"id": "verdict", "speed": 0.97, "lead": 0.4, "text": "On average, Mercury wins. "
         "A hundred and fifty-five million kilometres, to a hundred and seventy. "
         "So, next time you're asked:"},
    ]


SUBS = {"a hundred and fifty-five": "155", "a hundred and seventy": "170", "kilometres": "km"}

# ---------------------------------------------------------------- geometry (screen px)
SUN = (610.0, 834.0)
S = 366.0                     # px per AU
EARTH = (SUN[0], SUN[1] + S)  # fixed at 6 o'clock
RAD = {"Sun": 50, "Earth": 34, "Venus": 28, "Mercury": 20}
MKM = fp.AU_1e6KM
R0 = 0.15                     # sim days per frame before the run (hook + commit)
PRE = 24                      # pre-roll frames (trails exist at frame 0)
SEAM = 30                     # loop seam frames
COLS = {"x": 56, "w": 244}    # chip column
SLOTS = {"legend": 548, "top": 632, "tag": 806, "bottom": 916}
CARD_H = 164


def _word(timings, text, nth=1, para=None):
    k = 0
    for t in timings:
        if para and t["id"] != para:
            continue
        for w in t["words"]:
            if fp_norm(w["text"]) == fp_norm(text):
                k += 1
                if k == nth:
                    return w
    raise KeyError(text)


def fp_norm(s: str) -> str:
    return "".join(c for c in s.lower() if c.isalnum())


def screen(body: str, day: float) -> tuple[float, float]:
    rel = fp.angle(body, day) - fp.angle("Earth", day)
    phi = math.pi / 2 - rel
    r = fp.R[body] * S
    return SUN[0] + r * math.cos(phi), SUN[1] + r * math.sin(phi)


def cross_day_exact() -> float:
    days = np.arange(200.0, 320.0, 0.01)
    av_v = fp.running("Venus", days, step=0.01)[0]
    av_m = fp.running("Mercury", days, step=0.01)[0]
    return float(days[int(np.argmax(av_v - av_m > 0))])


def schedule(timings: list[dict]) -> dict:
    f = lambda t: int(round(t * FPS))  # noqa: E731
    w_most = _word(timings, "Most")
    w_but = _word(timings, "But")
    w_keep = _word(timings, "keep")
    w_swings = _word(timings, "swings")
    w_merc2 = _word(timings, "Mercury", 1, para="run")
    w_watch = _word(timings, "watch")
    w_there = _word(timings, "There")
    w_crossed = _word(timings, "crossed")
    verdict = next(t for t in timings if t["id"] == "verdict")
    w_156 = _word(timings, "fifty-five")
    w_so = _word(timings, "So", para="verdict")
    end_t = timings[-1]["words"][-1]["end"] + 0.3
    N = f(end_t)

    fRun = f(w_but["start"])
    crossF = f(w_there["start"] - 0.5)
    fWhip = f(w_crossed["end"]) + 1
    fCard = f(verdict["words"][0]["start"]) - 1
    fWhipEnd = max(fWhip + 16, fCard - 1)
    seam0 = N - SEAM
    cd = cross_day_exact()
    d1 = R0 * fRun
    rate = (cd - d1) / (crossF - fRun)

    frames = np.arange(-PRE, N)
    day = np.empty(len(frames))
    for i, fr in enumerate(frames):
        if fr <= fRun:
            d = R0 * fr
        elif fr <= fWhip:
            d = d1 + (fr - fRun) * rate
        elif fr <= fWhipEnd:
            dw = d1 + (fWhip - fRun) * rate
            d = dw + (fr - fWhip) / (fWhipEnd - fWhip) * (fp.RUN_DAYS - dw)
        else:
            d = fp.RUN_DAYS
        day[i] = d

    pos_days = np.maximum(day, 0)
    av_v, mn_v, mx_v, now_v = fp.running("Venus", pos_days)
    av_m, mn_m, mx_m, now_m = fp.running("Mercury", pos_days)
    # before day 0 (pre-roll) only positions exist; values are the day-0 values
    vx, vy, mx_, my_ = [], [], [], []
    for d in day:
        a = screen("Venus", d)
        b = screen("Mercury", d)
        vx.append(a[0]); vy.append(a[1]); mx_.append(b[0]); my_.append(b[1])
    star = 2 * math.pi * day / fp.P["Earth"]
    # whip: smooth the star rotation (decoration) so it does not strobe
    i0, i1 = fWhip + PRE, fWhipEnd + PRE
    s0, s1 = star[i0], star[i1]
    for i in range(i0, i1 + 1):
        u = (i - i0) / (i1 - i0)
        star[i] = s0 + (s1 - s0 - 2 * math.pi * round((s1 - s0) / (2 * math.pi))) * (0.5 - 0.5 * math.cos(math.pi * u))
    # (after the whip the raw angle differs by whole turns only, which looks identical)

    # loop seam: every value returns to its frame-0 value
    vx0, vy0, mx0, my0 = vx[PRE], vy[PRE], mx_[PRE], my_[PRE]
    m_ang0 = math.atan2(my0 - SUN[1], mx0 - SUN[0])
    m_angE = math.atan2(my_[seam0 + PRE] - SUN[1], mx_[seam0 + PRE] - SUN[0])
    dang = (m_ang0 - m_angE + math.pi) % (2 * math.pi) - math.pi   # shortest way back (a rewind)
    rM = fp.R["Mercury"] * S
    v_ang0 = math.atan2(vy0 - SUN[1], vx0 - SUN[0])
    v_angE = math.atan2(vy[seam0 + PRE] - SUN[1], vx[seam0 + PRE] - SUN[0])
    vdang = (v_ang0 - v_angE + math.pi) % (2 * math.pi) - math.pi
    rV = fp.R["Venus"] * S
    star_end = star[seam0 + PRE]
    sdang = (star[PRE] - star_end + math.pi) % (2 * math.pi) - math.pi
    seam = np.zeros(len(frames))
    for i, fr in enumerate(frames):
        if fr >= seam0:
            u = (fr - seam0) / (SEAM - 1)
            s = 0.5 - 0.5 * math.cos(math.pi * min(1, u))
            seam[i] = s
            a = m_angE + dang * s
            mx_[i], my_[i] = SUN[0] + rM * math.cos(a), SUN[1] + rM * math.sin(a)
            a = v_angE + vdang * s
            vx[i], vy[i] = SUN[0] + rV * math.cos(a), SUN[1] + rV * math.sin(a)
            star[i] = star_end + sdang * s
            dd = lambda x, y: math.hypot(x - EARTH[0], y - EARTH[1]) / S  # noqa: E731
            now_v[i] = dd(vx[i], vy[i])
            now_m[i] = dd(mx_[i], my_[i])
    clock_day = np.where(frames >= seam0, fp.RUN_DAYS * (1 - seam), np.maximum(day, 0))

    # cross check: the frame where the displayed (rounded) averages first flip
    k = PRE + crossF
    assert av_v[k] >= av_m[k] and av_v[k - 2] < av_m[k - 2], "cross frame mismatch"

    r2 = lambda a: [round(float(x), 2) for x in a]  # noqa: E731
    props = {
        "seed": SEED, "seconds": N / FPS, "frames": N, "pre": PRE, "seam": SEAM,
        "sun": SUN, "earth": EARTH, "S": S, "rad": RAD, "rV": rV, "rM": rM,
        "headline": HEADLINE,
        "cols": COLS, "slots": SLOTS, "cardH": CARD_H,
        "ev": {"tag": f(w_most["start"]), "run": fRun, "avg": f(w_keep["start"]), "swing": f(w_swings["start"]),
               "merc": f(w_merc2["start"]), "watch": f(w_watch["start"]), "cross": crossF,
               "there": f(w_there["start"]), "whip": fWhip, "whipEnd": fWhipEnd, "card": fCard,
               "num": f(w_156["start"]), "v170": f(_word(timings, "seventy")["start"]),"loop": f(w_so["start"]), "seam": seam0},
        "day": r2(clock_day), "vx": r2(vx), "vy": r2(vy), "mx": r2(mx_), "my": r2(my_),
        "star": [round(float(x), 4) for x in star],
        "nowV": r2(now_v * MKM), "nowM": r2(now_m * MKM), "avgV": r2(av_v * MKM), "avgM": r2(av_m * MKM),
        "mnV": r2(mn_v * MKM), "mxV": r2(mx_v * MKM), "mnM": r2(mn_m * MKM), "mxM": r2(mx_m * MKM),
        "final": {"V": round(float(av_v[-1]) * MKM), "M": round(float(av_m[-1]) * MKM),
                  "closest": round((1 - fp.R["Venus"]) * MKM), "cycleDays": fp.SYN_VENUS},
    }
    from camera import camera
    props["cam"] = camera(N, SEAM, SEED, shakes=[crossF], whips=[fRun, fWhip], dim=(fCard, 18, seam0))
    # G1: the spoken verdict numbers must equal the sim's final counters
    assert props["final"]["M"] == 155 and props["final"]["V"] == 170, props["final"]
    # thumbnail: the most divergent pre-turn state (Venus far round, its average still lower)
    props["thumbFrame"] = int(frames[int(np.argmax(day >= 225))])
    assert props["thumbFrame"] < crossF
    # ------------------------------------------------------------ SFX cues (voice.md s5)
    T = lambda fr: fr / FPS  # noqa: E731
    cues = [{"t": 0.0, "kind": "tick"}, {"t": T(f(w_most["start"])), "kind": "blip", "pitch": 700},
            {"t": T(fRun), "kind": "sweep", "dur": 0.5}, {"t": T(props["ev"]["avg"]), "kind": "blip", "pitch": 980},
            {"t": T(props["ev"]["avg"] + 3), "kind": "blip", "pitch": 1180},
            {"t": T(crossF), "kind": "hit"}, {"t": T(crossF + 1), "kind": "whoosh", "dur": 0.22, "seed": 5},
            {"t": T(fWhipEnd), "kind": "sweep", "dur": max(0.5, (fWhipEnd - fWhip) / FPS + 0.1)},
            {"t": T(fCard + 4), "kind": "hit", "level": -16.0},
            {"t": T(f(w_156["start"])), "kind": "chime"},
            {"t": T(seam0 + 6), "kind": "rewind", "dur": 0.75}, {"t": T(N - 1) + 0.02, "kind": "tick"}]
    # counter ticks while the AVG counters run (at most ~6/s), skipping the whip
    last = None
    for fr in range(props["ev"]["avg"] + 6, crossF, 5):
        val = (round(av_v[fr + PRE] * MKM), round(av_m[fr + PRE] * MKM))
        if val != last:
            cues.append({"t": T(fr), "kind": "tick"})
            last = val
    # cycle dots: a blip as each Venus cycle completes during the whip
    for c in range(1, 6):
        target = c * fp.SYN_VENUS
        idx = int(np.argmax(day >= target - 1e-6))
        if day[idx] >= target - 1e-6:
            cues.append({"t": T(frames[idx]), "kind": "blip", "pitch": 800 + 120 * c, "level": -24.0})
    return {"props": props, "cues": cues, "frames": N,
            "checks": {"turn_frac": round(crossF / N, 3), "payoff_frac": round(fCard / N, 3),
                       "cross_day": round(cd, 2), "run_rate_days_per_frame": round(rate, 3)}}


def text_rects(props: dict) -> list[dict]:
    """Fixed text rects (for the collision check with planets)."""
    c = props["cols"]
    return [
        {"id": "legend", "x": c["x"], "y": SLOTS["legend"], "w": c["w"], "h": 74},
        {"id": "chipTop", "x": c["x"], "y": SLOTS["top"], "w": c["w"], "h": CARD_H},
        {"id": "tag", "x": c["x"], "y": SLOTS["tag"], "w": c["w"], "h": 92},
        {"id": "chipBottom", "x": c["x"], "y": SLOTS["bottom"], "w": c["w"], "h": CARD_H},
        {"id": "clockRow", "x": 56, "y": 474, "w": 832, "h": 44},
        {"id": "headline", "x": 72, "y": 200, "w": 936, "h": 270},
        {"id": "captions", "x": 90, "y": 1266, "w": 810, "h": 174},
    ]


def moving_objects(props: dict) -> list[dict]:
    """Planets and Earth in screen space (camera applied), for the collision check."""
    from camera import to_screen
    pre, ev, cam = props["pre"], props["ev"], props["cam"]
    # planets fade to 15 % during the whip, and the verdict card covers the stage after it
    active = lambda f: not (ev["whip"] <= f <= ev["seam"])  # noqa: E731

    def obj(name, xs, ys, r):
        def at(f):
            x, y = to_screen(cam, f, xs[f + pre], ys[f + pre])
            return x, y, r * cam["zoom"][f]
        return {"id": name, "at": at, "active": active}
    ex, ey = props["earth"]
    n = props["frames"]
    return [obj("Venus", props["vx"], props["vy"], RAD["Venus"]),
            obj("Mercury", props["mx"], props["my"], RAD["Mercury"]),
            obj("Earth", [ex] * (n + pre), [ey] * (n + pre), RAD["Earth"])]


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
    "thumbnail": {"file": "cover.png", "size": [2160, 3840], "state": "sim day 225, pre-turn (Venus NOW 241, AVG 145 vs Mercury 154)",
                  "set": "after processing succeeds (thumbnails.set), never at insert"},
    "title_chars": len(TITLE),
    "footer": "Animation made in code. Narration is AI-generated.",
}
