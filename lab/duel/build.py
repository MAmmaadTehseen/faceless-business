"""lab/duel/build.py: build a "duel" Short (two options racing through one environment) from lab/duel/<id>.json.

Usage:
  .venv/bin/python lab/duel/build.py <id> validate        # schema + model + script numbers (no TTS)
  .venv/bin/python lab/duel/build.py <id> audio           # TTS (cached), schedule, captions, mix, props
  .venv/bin/python lab/duel/build.py <id> stills 0 300    # half-size PNG stills -> lab/out/duel-<id>/st/
  .venv/bin/python lab/duel/build.py <id> video           # render + mux + checks (lab/kit/check.py + duel checks)
  .venv/bin/python lab/duel/build.py <id> all             # validate, audio, video

The data file carries everything topic-specific; the composition is motion/src/lab/Duel.tsx, environments are one
component each in motion/src/lab/duel/ (registry ENVS). Every number spoken or shown comes from lab/duel/models.py.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import types
from functools import lru_cache
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
LAB = REPO / "lab"
sys.path[:0] = [str(LAB / "kit"), str(LAB / "duel")]
import glob  # noqa: E402

_nodes = sorted(glob.glob(os.path.expanduser("~/.nvm/versions/node/v22*/bin")))
if _nodes and _nodes[-1] not in os.environ["PATH"]:
    os.environ["PATH"] = _nodes[-1] + os.pathsep + os.environ["PATH"]
import build as kit  # noqa: E402
kit.NPX = shutil.which("npx") or "npx"
import models  # noqa: E402

FPS = 30
SEAM = 18
FONT = REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf"
SAFE = {"x0": 56, "x1": 1024, "y0": 120, "y1": 1460}

# ------------------------------------------------------------------ layout (px, 1080x1920)
HEAD = {"x": 56, "y": 120, "w": 968, "h": 240}
NOTE = {"x": 56, "y": 370, "w": 736, "h": 104}
CLOCK = {"x": 808, "y": 370, "w": 216, "h": 104}
METER = {"A": {"x": 56, "y": 482, "w": 476, "h": 210}, "B": {"x": 548, "y": 482, "w": 476, "h": 210}}
GLASS = {"A": {"x": 60, "y": 960, "w": 220, "h": 560}, "B": {"x": 340, "y": 960, "w": 220, "h": 560}}
LANE = {"A": {"ground": 1190, "h": 356}, "B": {"ground": 1690, "h": 476}}
X0, X1 = 190.0, 800.0          # start and shelter (finish) x of the figures' centre
CAP = {"y": 776, "size": 78, "gap": 30, "pad": 14}
CAP_BOX = {"x": 70, "y": 706, "w": 940, "h": 104}


# ------------------------------------------------------------------ numbers
_ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen " \
        "seventeen eighteen nineteen".split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def words(n: int) -> str:
    assert 0 <= n < 1000
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("" if n % 10 == 0 else "-" + _ONES[n % 10])
    rest = n % 100
    return ("a" if n // 100 == 1 else _ONES[n // 100]) + " hundred" + ("" if rest == 0 else " and " + words(rest))


def _norm(s: str) -> str:
    return "".join(c for c in s.lower() if c.isalnum())


@lru_cache(maxsize=None)
def _font(size: int):
    from PIL import ImageFont
    return ImageFont.truetype(str(FONT), size)


def text_box(t: str, x: float, y: float, size: int, anchor: str = "start") -> dict:
    """Real ink box of SVG text drawn at baseline y (PIL bbox with the 'ls' anchor = left/baseline)."""
    l, top, r, b = _font(size).getbbox(t, anchor="ls")
    w = _font(size).getlength(t)
    x0 = x - (w / 2 if anchor == "middle" else w if anchor == "end" else 0)
    return {"x": x0 + l, "y": y + top, "w": r - l, "h": b - top}


# ------------------------------------------------------------------ data file
def load(did: str) -> dict:
    d = json.loads((LAB / "duel" / f"{did}.json").read_text())
    sc = json.loads((LAB / "duel" / "schema.json").read_text())
    err = []
    for k in sc["required"]:
        if k not in d:
            err.append(f"missing {k}")
    tmap = {"str": str, "list": list, "dict": dict, "num": (int, float)}
    for k, t in sc["types"].items():
        if k in d and not isinstance(d[k], tmap[t]):
            err.append(f"{k} must be {t}")
    for k in ("A", "B"):
        o = d.get("options", {}).get(k)
        if not o:
            err.append(f"option {k} missing")
            continue
        err += [f"option {k}.{q} missing" for q in sc["option_keys"] if q not in o]
        if o.get("gait") not in sc["gaits"]:
            err.append(f"option {k} gait")
    if d.get("environment") not in sc["environments"]:
        err.append(f"unknown environment {d.get('environment')}")
    if d.get("model") not in models.MODELS:
        err.append(f"unknown model {d.get('model')}")
    for p in d.get("paragraphs", []):
        err += [f"paragraph {p.get('id')} lacks {q}" for q in sc["paragraph_keys"] if q not in p]
    ids = [p["id"] for p in d.get("paragraphs", [])]
    err += [f"paragraph id {i} required" for i in sc["required_paragraph_ids"] if i not in ids]
    alltext = " ".join(p["text"] for p in d.get("paragraphs", []))
    err += [f"marker {m} required" for m in sc["required_markers"] if m not in alltext]
    if len(d.get("title", "")) > sc["title_max_chars"]:
        err.append("title too long")
    if err:
        raise SystemExit("schema: " + "; ".join(err))
    return d


def compute(d: dict) -> dict:
    m = models.MODELS[d["model"]](d["params"])
    vals = {"distance_m": d["params"]["distance_m"]}
    for k in ("A", "B"):
        for q in ("top", "front", "total"):
            vals[f"{k}.{q}"] = int(round(m["final"][k][q]))
        vals[f"{k}.speed"] = d["params"]["speed_m_s"][k]
    # rounding must stay additive on screen (top + front = total), or the meters would contradict the total
    for k in ("A", "B"):
        assert vals[f"{k}.top"] + vals[f"{k}.front"] == vals[f"{k}.total"], ("rounded parts do not add", k, vals)
    return {"m": m, "vals": vals}


def fill(d: dict, vals: dict) -> tuple[list[dict], dict, dict]:
    """Paragraph templates -> spoken text. Returns (paragraphs, markers {name: (pid, word idx)},
    numbers [{key, digits, pid, idx, n_words}])."""
    paras, marks, nums = [], {}, []
    for p in d["paragraphs"]:
        out_words = []
        for tok in p["text"].split():
            if tok.startswith("@"):
                marks[tok[1:]] = (p["id"], len(out_words))
                continue
            mm = re.match(r"^(.*?)\{([A-Za-z_.]+)\}(.*)$", tok)
            if mm:
                key = mm.group(2)
                if key not in vals:
                    raise SystemExit(f"script number {key} is not a model value")
                v = vals[key]
                if float(v) != int(v):
                    raise SystemExit(f"{key} is not whole")
                w = words(int(v)).split()
                nums.append({"key": key, "digits": str(int(v)), "pid": p["id"], "idx": len(out_words), "n": len(w),
                             "spoken": " ".join(w)})
                if not out_words or out_words[-1][-1] in ".?!":
                    w[0] = w[0][0].upper() + w[0][1:]
                w[0] = mm.group(1) + w[0]
                w[-1] = w[-1] + mm.group(3)
                out_words += w
            else:
                if re.search(r"\d", tok):
                    raise SystemExit(f"typed digits in script: {tok!r} (use a {{model}} marker)")
                out_words.append(tok)
        q = {k: v for k, v in p.items() if k != "text"} | {"text": " ".join(out_words)}
        q["speed"] = round(p["speed"] * d.get("speed_scale", 1.0), 3)
        paras.append(q)
    return paras, marks, nums


def check_typed_numbers(d: dict, vals: dict) -> dict:
    """Every number typed in title/verdict/description/note/hook must be a model value or a parameter."""
    allowed = {str(v) for v in vals.values()} | {f"{float(v):g}" for v in vals.values()}

    def flat(x):
        if isinstance(x, dict):
            for v in x.values():
                yield from flat(v)
        elif isinstance(x, list):
            for v in x:
                yield from flat(v)
        else:
            yield x
    for v in flat(d["params"]):
        allowed.add(f"{float(v):g}")
    bad = {}
    for field in ("title", "verdict", "description", "note"):
        for n in re.findall(r"\d+(?:\.\d+)?", d[field]):
            if f"{float(n):g}" not in allowed and n not in ("2",):   # "m2" units
                bad.setdefault(field, []).append(n)
    if bad:
        raise SystemExit(f"typed numbers not from the model: {bad}")
    return {"allowed": sorted(allowed)}


# ------------------------------------------------------------------ the spec the kit builder consumes
def make_spec(did: str) -> types.SimpleNamespace:
    d = load(did)
    c = compute(d)
    vals = c["vals"]
    check_typed_numbers(d, vals)
    paras, marks, nums = fill(d, vals)
    subs = {n["spoken"]: n["digits"] for n in nums} | {"metres": "m"}
    sp = types.SimpleNamespace()
    sp.ID = f"duel-{did}"
    sp.COMPOSITION = "Duel"
    sp.VOICE = d["voice"]
    sp.SEED = d["seed"]
    sp.FPS = FPS
    sp.SUBS = subs
    sp.CAP = CAP
    sp.paragraphs = lambda: paras
    sp.data, sp.vals, sp.model, sp.marks, sp.nums = d, vals, c["m"], marks, nums
    sp.schedule = lambda timings: schedule(sp, timings)
    sp.text_rects = text_rects
    sp.moving_objects = moving_objects
    sp.extra_checks = lambda props, stats: extra_checks(sp, props, stats)
    tags = [h.lstrip("#") for h in d["hashtags"]]
    sp.META = {"title": d["title"], "description": d["description"] + "\n" + " ".join(d["hashtags"]),
               "hashtags": d["hashtags"], "tags": tags + ["run or walk in the rain"], "sources": d["sources"],
               "verdict": d["verdict"], "note": d["note"], "model": d["model"], "params": d["params"],
               "values": vals, "environment": d["environment"], "category": 27,
               "thumbnail": {"file": "cover.png", "size": [2160, 3840], "state": "pre-arrival, runner ahead"},
               "title_chars": len(d["title"]), "footer": "Animation made in code. Narration is AI-generated."}
    return sp


def _word_frame(timings, pid, idx) -> int:
    t = next(t for t in timings if t["id"] == pid)
    return int(round(t["words"][idx]["start"] * FPS))


def wrap(text: str, size: int, width: float) -> list[str]:
    out, cur = [], ""
    for w in text.split():
        nxt = (cur + " " + w).strip()
        if _font(size).getlength(nxt) <= width or not cur:
            cur = nxt
        else:
            out.append(cur)
            cur = w
    return out + [cur]


def _smooth(u):
    u = np.clip(u, 0, 1)
    return u * u * (3 - 2 * u)


def schedule(sp, timings: list[dict]) -> dict:
    d, vals, m = sp.data, sp.vals, sp.model
    f = lambda t: int(round(t * FPS))  # noqa: E731
    fArrSay = _word_frame(timings, *sp.marks["arriveA"])
    fTurnSay = _word_frame(timings, *sp.marks["turn"])
    num = {}
    for n in sp.nums:
        num.setdefault(n["key"], []).append(_word_frame(timings, n["pid"], n["idx"]))
    ver = next(t for t in timings if t["id"] == "verdict")
    fVer = f(ver["words"][0]["start"]) - 3
    end_t = timings[-1]["words"][-1]["end"] + 0.3
    N = f(end_t) + SEAM
    seam0 = N - SEAM
    fArr = fArrSay - 8               # the runner reaches cover just before it is said
    fTurn = fTurnSay - 5           # the walker arrives and the fronts match ~0.5 s before "Look"
    tA, tB = m["t_end"]["A"], m["t_end"]["B"]
    T0 = 2.0                          # frame 0: both already moving
    fr = np.arange(N)
    sim = np.interp(fr, [0, fArr, fTurn, seam0], [T0, tA, tB, tB])
    back = _smooth((fr - seam0) / (SEAM - 1)) * (fr >= seam0)
    sim = sim * (1 - back) + T0 * back
    rate = np.gradient(np.interp(fr, [0, fArr, fTurn, seam0], [T0, tA, tB, tB])) * FPS
    ser = {k: [m["series"](k, t) for t in sim] for k in ("A", "B")}
    D = d["params"]["distance_m"]
    props = {"frames": N, "seconds": N / FPS, "seed": d["seed"], "env": d["environment"], "seam": seam0,
             "options": d["options"], "maxG": d["meter_max_g"], "lane": LANE, "x0": X0, "x1": X1,
             "head": HEAD, "note": NOTE, "clock": CLOCK, "meter": METER, "cap": CAP, "mode": "video"}
    for k in ("A", "B"):
        props["x" + k] = [round(X0 + (X1 - X0) * s["x"] / D, 2) for s in ser[k]]
        props["top" + k] = [round(s["top"], 3) for s in ser[k]]
        props["front" + k] = [round(s["front"], 3) for s in ser[k]]
        # gait phase from distance walked (stylised stride in px so the cycle tracks the motion), idle when still
        stride = {"run": 150.0, "walk": 120.0}[d["options"][k]["gait"]]
        xs = np.array(props["x" + k])
        moving = np.array([1.0 if (s["x"] < D - 1e-6) else 0.0 for s in ser[k]])
        # ease the stop over 8 frames and the rewind start
        mv = np.convolve(np.pad(moving, (4, 4), mode="edge"), np.ones(9) / 9, mode="valid")
        mv[seam0:] = moving[seam0:] * 0 + _smooth((fr[seam0:] - seam0) / (SEAM - 1))
        ph = np.cumsum(np.abs(np.diff(xs, prepend=xs[0])) * (fr < seam0)) / stride * 2 * np.pi
        ph = ph + 0.9 * (k == "B")
        # during the rewind the legs return to the pose of frame 0, so the loop has no jump
        end, back_to = ph[seam0 - 1], ph[0] + 2 * np.pi * np.round((ph[seam0 - 1] - ph[0]) / (2 * np.pi))
        ph[seam0:] = end + (back_to - end) * _smooth((fr[seam0:] - seam0) / (SEAM - 1))
        props["ph" + k] = [round(float(x), 3) for x in ph]
        props["mv" + k] = [round(float(x), 3) for x in mv]
    props["sim"] = [round(float(x), 2) for x in sim]
    props["rate"] = [round(float(x), 1) for x in rate]
    # displayed meter values: whole grams of the live series (counters always whole)
    for k in ("A", "B"):
        for q in ("top", "front"):
            props[f"{q}{k}Txt"] = [str(int(round(v))) for v in props[q + k]]
    ev = {"arr": fArr, "arrSay": fArrSay, "turn": fTurn, "turnSay": fTurnSay, "verdict": fVer, "seam": seam0,
          "numA": num["A.total"][0], "numA2": num["A.total"][1], "numB": num["B.total"][0],
          "front": num["B.front"][0], "dist": num["distance_m"][0], "wait": _word_frame(timings, "wait", 0)}
    props["ev"] = ev
    props["vals"] = vals
    # ---------------------------------------------------------------- every static/discrete text, measured
    texts = []

    def add(tid, t, x, y, size, fill="text", anchor="start", box=None, show=(0, N), font=None):
        texts.append({"id": tid, "t": t, "x": round(x, 1), "y": round(y, 1), "size": size, "fill": fill,
                      "anchor": anchor, "box": box, "from": show[0], "to": show[1]})
    hb = HEAD
    # hook headline (two rows), shown until the verdict, and again during the seam
    rows = d["hook"]
    ev_numA2 = num["A.total"][1] - 1   # the verdict line replaces the question when its number is spoken
    hs = 90
    for ri, row in enumerate(rows):
        widths = [_font(hs).getlength(w["t"]) for w in row]
        gap = _font(hs).getlength(" ")
        x = hb["x"] + hb["w"] / 2 - (sum(widths) + gap * (len(row) - 1)) / 2
        for wi, w in enumerate(row):
            for span in ((0, ev_numA2), (seam0, N)):
                add(f"head{ri}{wi}", w["t"], x, hb["y"] + 98 + ri * 104, hs, w.get("c", "text"), box="head", show=span)
            x += widths[wi] + gap
    # verdict headline: "RUN WINS" then "42 g vs 60 g", numbers when spoken
    oA, oB = d["options"]["A"], d["options"]["B"]
    add("vw", f"{oA['name']} WINS", hb["x"] + hb["w"] / 2, hb["y"] + 98, 92, "A", "middle", "head", (ev_numA2, seam0))
    vs = 88
    a_txt, mid, b_txt = f"{vals['A.total']} g", " vs ", f"{vals['B.total']} g"
    wa, wm, wb = (_font(vs).getlength(s) for s in (a_txt, mid, b_txt))
    x = hb["x"] + hb["w"] / 2 - (wa + wm + wb) / 2
    add("vA", a_txt, x, hb["y"] + 202, vs, "A", box="head", show=(ev["numA2"], seam0))
    add("vvs", mid.strip(), x + wa + wm / 2, hb["y"] + 202, 56, "muted", "middle", "head", (ev["numB"], seam0))
    add("vB", b_txt, x + wa + wm, hb["y"] + 202, vs, "B", box="head", show=(ev["numB"], seam0))
    # MODEL note (wrapped to the plate)
    ns = 30
    lines = wrap(d["note"], ns, NOTE["w"] - 36)
    assert len(lines) <= 2, ("note too long", lines)
    vt = next(t for t in timings if t["id"] == "verdict")["words"]
    vw = next(p for p in sp.paragraphs() if p["id"] == "verdict")["text"].split()
    ti = next((i for i, w in enumerate(vw) if _norm(w) == _norm(d.get("takeaway_cue", "You"))), None)
    fTake = f(vt[ti]["start"]) if ti is not None and d.get("takeaway") else seam0
    for i, ln in enumerate(lines):
        for span in ((0, fTake), (seam0, N)):
            add(f"note{i}", ln, NOTE["x"] + 18, NOTE["y"] + 43 + i * 46, ns, "muted", box="note", show=span)
    if fTake < seam0:   # the takeaway replaces the model note when it is spoken, so it stays on screen as text
        tl = [x.strip() for x in d["takeaway"].split("|")]
        assert len(tl) <= 2, ("takeaway too long", tl)
        for i, ln in enumerate(tl):
            add(f"take{i}", ln, NOTE["x"] + 18, NOTE["y"] + 42 + i * 44, 32, "A", box="note", show=(fTake, seam0))
    # meter panels
    for k in ("A", "B"):
        mb = METER[k]
        o = d["options"][k]
        add(f"name{k}", o["name"], mb["x"] + 20, mb["y"] + 58, 54, "ink", box=f"meter{k}")
        add(f"spd{k}", f"{vals[k + '.speed']:g} m/s", mb["x"] + 20 + _font(54).getlength(o["name"]) + 14,
            mb["y"] + 56, 32, "ink", box=f"meter{k}")
        for i, q in enumerate(("TOP", "FRONT")):
            add(f"lab{k}{q}", q, mb["x"] + 20, mb["y"] + 130 + i * 54, 34, "muted", box=f"meter{k}")
    props["texts"] = texts
    props["glass"] = GLASS
    props["boxes"] = {"head": HEAD, "note": NOTE, "clock": CLOCK, "meterA": METER["A"], "meterB": METER["B"]}
    # dynamic texts (max strings) for the fit check: values, totals, clock
    props["dyn"] = [
        {"id": "val", "t": f"{max(vals['A.front'], vals['B.front'], vals['B.top'])} g", "size": 42},
        {"id": "tot", "t": f"{max(vals['A.total'], vals['B.total'])} g", "size": 58},
        {"id": "clock", "t": f"{int(tB) // 60}:{int(tB) % 60:02d}", "size": 40},
        {"id": "rate", "t": f"×{max(rate):.1f}", "size": 26},
    ]
    props["thumbFrame"] = int(fArr * 0.8)
    T = lambda x: x / FPS  # noqa: E731
    cues = [{"t": 0.0, "kind": "tick"}, {"t": T(fArr), "kind": "hit", "level": -16.0},
            {"t": T(ev["numA"]), "kind": "chime"}, {"t": T(ev["wait"]), "kind": "blip", "pitch": 520, "level": -22.0},
            {"t": T(fTurn), "kind": "hit"}, {"t": T(fTurn + 1), "kind": "whoosh", "dur": 0.25, "seed": 4},
            {"t": T(ev["front"]), "kind": "blip", "pitch": 760, "level": -20.0},
            {"t": T(fVer + 2), "kind": "hit", "level": -15.0}, {"t": T(ev["numB"]), "kind": "chime"},
            {"t": T(seam0 + 1), "kind": "rewind", "dur": 0.55}]
    last = None
    for fx in range(4, fTurn, 6):    # counter ticks while grams change (max 5/s)
        v = (props["topBTxt"][fx], props["frontBTxt"][fx])
        if v != last:
            cues.append({"t": T(fx), "kind": "tick", "level": -28.0})
            last = v
    return {"props": props, "cues": cues, "frames": N,
            "checks": {"turn_frac": round(fTurn / N, 3), "payoff_frac": round(fVer / N, 3),
                       "arrive_frac": round(fArr / N, 3)}}


# ------------------------------------------------------------------ geometry of the figures (shared with TSX)
def figure_box(props, k, fr) -> dict:
    """Whole-figure bounds incl. swinging hands and feet: centre x, feet on the ground."""
    L = props["lane"][k]
    h = L["h"]
    x = props["x" + k][fr]
    return {"x": x - 0.36 * h, "y": L["ground"] - h - 0.02 * h, "w": 0.72 * h, "h": 1.05 * h}


def text_rects(props: dict) -> list[dict]:
    b = props["boxes"]
    return [{"id": k, **v} for k, v in b.items()] + [{"id": "captions", **CAP_BOX}]


def moving_objects(props: dict) -> list[dict]:
    out = []
    for k in ("A", "B"):
        def at(f, k=k):
            bx = figure_box(props, k, f)
            return bx["x"] + bx["w"] / 2, bx["y"] + bx["h"] / 2, min(bx["w"], bx["h"]) / 2
        out.append({"id": "fig" + k, "at": at, "active": lambda f: True})
    return out


def _hit(a, b, pad=0):
    return a["x"] < b["x"] + b["w"] + pad and b["x"] < a["x"] + a["w"] + pad and \
        a["y"] < b["y"] + b["h"] + pad and b["y"] < a["y"] + a["h"] + pad


def _inside(a, b, margin):
    return a["x"] >= b["x"] + margin and a["y"] >= b["y"] + margin and \
        a["x"] + a["w"] <= b["x"] + b["w"] - margin and a["y"] + a["h"] <= b["y"] + b["h"] - margin


def extra_checks(sp, props: dict, stats: dict) -> dict:
    res = {}
    n = props["frames"]
    vals, m, d = sp.vals, sp.model, sp.data
    # 1) numbers: spoken == model (recomputed independently from the params), counters end on the model values
    m2 = models.MODELS[d["model"]](d["params"])
    spoken_ok, bad = True, []
    for nn in sp.nums:
        k = nn["key"]
        want = vals["distance_m"] if k == "distance_m" else int(round(m2["final"][k[0]][k.split(".")[1]]))
        p = next(p for p in sp.paragraphs() if p["id"] == nn["pid"])
        said = " ".join(p["text"].split()[nn["idx"]:nn["idx"] + nn["n"]])
        if _norm(said) != _norm(words(want)) or nn["digits"] != str(want):
            spoken_ok, bad = False, bad + [(k, said, want)]
    res["spoken_numbers_match_model"] = (spoken_ok, bad or {q: vals[q] for q in ("A.total", "B.total", "B.front")})
    caps = [w["t"] for e in props["captions"] for w in e["w"]]
    need = [nn["digits"] for nn in sp.nums]
    res["caption_digits_present"] = (all(x in " ".join(caps).replace(":", " ").replace(",", " ").split() or
                                         any(x in c for c in caps) for x in need), need)
    # 2) wet meters match the series: last pre-seam frame equals the model finals; every frame equals series(sim)
    err = 0.0
    for fr in range(0, n, 3):
        for k in ("A", "B"):
            s = m2["series"](k, props["sim"][fr])
            err = max(err, abs(s["top"] - props["top" + k][fr]), abs(s["front"] - props["front" + k][fr]))
    s0 = props["seam"] - 1
    finals = {k: (props[f"top{k}Txt"][s0], props[f"front{k}Txt"][s0]) for k in ("A", "B")}
    fin_ok = all(int(finals[k][0]) == vals[k + ".top"] and int(finals[k][1]) == vals[k + ".front"] for k in "AB")
    res["wet_meters_match_series"] = (err < 0.02 and fin_ok, {"max_err_g": round(err, 4), "final": finals})
    ev = props["ev"]
    res["turn_fronts_equal_at_turn"] = (props["frontBTxt"][ev["turn"]] == props["frontATxt"][ev["turn"]] and
                                        props["frontBTxt"][ev["turn"] - 15] != props["frontATxt"][ev["turn"]],
                                        (props["frontBTxt"][ev["turn"] - 15], props["frontBTxt"][ev["turn"]]))
    res["turn_shown_before_said"] = (0 < ev["turnSay"] - ev["turn"] <= 30, ev["turnSay"] - ev["turn"])
    # 3) reveal timing: number texts appear on their spoken word (+-3 frames), never before
    tx = {t["id"]: t for t in props["texts"]}
    rv = {"vA": ev["numA2"], "vB": ev["numB"]}
    dif = {k: tx[k]["from"] - v for k, v in rv.items()}
    dif["totA"] = ev["numA"] - ev["numA"]  # total A in the meter uses ev.numA directly in the TSX
    res["reveal_timing_+-3f"] = (all(0 <= v <= 3 for v in dif.values()), dif)
    # 4) text fit: every glyph box inside its plate with >= 8 px, plates inside the safe area, plates disjoint
    boxes = props["boxes"]
    worst = []
    for t in props["texts"]:
        bb = text_box(t["t"], t["x"], t["y"], t["size"], t["anchor"])
        if not _inside(bb, boxes[t["box"]], 8):
            worst.append((t["id"], {k: round(v) for k, v in bb.items()}))
    # dynamic texts measured at their slot (same formula as TSX)
    for k in ("A", "B"):
        mb = boxes["meter" + k]
        vb = text_box(props["dyn"][0]["t"], mb["x"] + mb["w"] - 20, mb["y"] + 134 + 54, 42, "end")
        tb = text_box(props["dyn"][1]["t"], mb["x"] + mb["w"] - 20, mb["y"] + 60, 58, "end")
        if not _inside(vb, mb, 8):
            worst.append(("val" + k, vb))
        if not _inside(tb, mb, 8):
            worst.append(("tot" + k, tb))
        sp_t = next(t for t in props["texts"] if t["id"] == "spd" + k)
        nb = text_box(sp_t["t"], sp_t["x"], sp_t["y"], sp_t["size"])
        if _hit(nb, tb, 6):
            worst.append(("name-vs-total" + k, nb))
    cb = boxes["clock"]
    for dt, y in ((props["dyn"][2], cb["y"] + 46), (props["dyn"][3], cb["y"] + 72)):
        bb = text_box(dt["t"], cb["x"] + cb["w"] / 2, y, dt["size"], "middle")
        if not _inside(bb, cb, 6):
            worst.append((dt["id"], bb))
    # glyphs of different texts never touch each other (same frame window)
    tt = props["texts"]
    for i in range(len(tt)):
        for j in range(i + 1, len(tt)):
            a, b = tt[i], tt[j]
            if a["to"] <= b["from"] or b["to"] <= a["from"]:
                continue
            if _hit(text_box(a["t"], a["x"], a["y"], a["size"], a["anchor"]),
                    text_box(b["t"], b["x"], b["y"], b["size"], b["anchor"]), 4):
                worst.append(("touch", a["id"], b["id"]))
    names = list(boxes.items()) + [("captions", CAP_BOX)]
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            if _hit(names[i][1], names[j][1], 6):
                worst.append(("plates", names[i][0], names[j][0]))
    for k, b in boxes.items():
        if b["x"] < SAFE["x0"] or b["x"] + b["w"] > SAFE["x1"] or b["y"] < SAFE["y0"] or b["y"] + b["h"] > SAFE["y1"]:
            worst.append(("safe", k))
    res["text_fit_no_touch_safe_area"] = (not worst, worst[:6] or "all glyph boxes inside plates")
    # captions: measured width of every event fits the caption box
    cw = kit.cap_width_fn(CAP["size"], CAP["gap"], CAP["pad"])
    wmax = max(cw([w["t"] for w in e["w"]]) for e in props["captions"])
    res["captions_fit"] = (wmax <= CAP_BOX["w"] - 20, round(wmax))
    # 5) figures: whole and inside the frame; never over text plates/captions
    out, hits = [], []
    for fr in range(n):
        for k in ("A", "B"):
            bx = figure_box(props, k, fr)
            if bx["x"] < 4 or bx["x"] + bx["w"] > 1076 or bx["y"] < 0 or bx["y"] + bx["h"] > 1916:
                out.append((k, fr))
            for r in text_rects(props):
                if _hit(bx, r):
                    hits.append((k, fr, r["id"]))
    # glasses (from the turn to the seam): clear of figures, captions and the right-hand buttons
    gl = []
    for k, g in props["glass"].items():
        zone = {"x": g["x"] - 20, "y": g["y"] - 110, "w": g["w"] + 40, "h": g["h"] + 230}
        if _hit(zone, CAP_BOX) or zone["x"] < 20 or zone["x"] + zone["w"] > 880:
            gl.append((k, "zone"))
        for fr in range(props["ev"]["turn"], props["seam"]):
            if any(_hit(figure_box(props, q, fr), zone) for q in "AB"):
                gl.append((k, fr))
    res["glasses_clear"] = (not gl, gl[:3] or "no overlap")
    full = props["vals"]["B.total"] * 8
    res["glass_scale_fits"] = (full <= GLASS["B"]["h"] - 40, full)
    res["figures_inside_frame"] = (not out, out[:3] or "whole figures in frame")
    res["figures_clear_of_text"] = (not hits, hits[:3] or "no figure/text overlap")
    res["length_24-31s"] = (24 <= stats["seconds"] <= 31, stats["seconds"])
    res["verdict_one_sentence_with_number"] = (
        sum(1 for c in next(p for p in sp.paragraphs() if p["id"] == "verdict")["text"] if c in ".!?") <= 2,
        next(p for p in sp.paragraphs() if p["id"] == "verdict")["text"])
    return res


# ------------------------------------------------------------------ assets + main
def assets() -> None:
    pub = REPO / "motion/public"
    (pub / "fonts").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(FONT, pub / "fonts/Poppins-ExtraBold.ttf")
    shutil.copyfile(LAB / "assets/grain.png", pub / "grain.png")


def main():
    did, cmd, *rest = sys.argv[1:]
    sp = make_spec(did)
    out = LAB / "out" / sp.ID
    out.mkdir(parents=True, exist_ok=True)
    if cmd in ("validate", "all"):
        models._test()
        print(json.dumps({"values": sp.vals, "script": [p["text"] for p in sp.paragraphs()]}, indent=1))
    if cmd in ("audio", "all"):
        assets()
        kit.build_audio(sp, out)
    if cmd == "stills":
        assets()
        scale = 0.5
        frs = []
        for r in rest:
            if r.startswith("--scale="):
                scale = float(r.split("=")[1])
            else:
                frs.append(int(r))
        for p in kit.stills(sp, out, frs, scale):
            print(p)
    if cmd in ("video", "all"):
        assets()
        kit.video(sp, out, concurrency=min(6, os.cpu_count() or 1))
    if cmd == "check":
        import check
        print(json.dumps(check.run(sp, out), indent=1, default=str))


if __name__ == "__main__":
    main()
