"""lab/explain/build.py: build an "explain" Short from lab/explain/<id>.json (written by daily.py).

Usage:
  .venv/bin/python lab/explain/build.py <id> validate     # data checks + layout (no TTS)
  .venv/bin/python lab/explain/build.py <id> audio        # TTS (cached), schedule, captions, mix, props
  .venv/bin/python lab/explain/build.py <id> stills 0 300 # half-size PNG stills -> lab/out/explain-<id>/st/
  .venv/bin/python lab/explain/build.py <id> video        # render + mux + sheet + checks
  .venv/bin/python lab/explain/build.py <id> all          # validate, audio, video

One data file = one Short: hook title, 6-10 beats, each {say, visual}. A visual is one typed PART
(hook, icon, bignum, compare, map, timeline, scale, people, quote, verdict, takeaway). Python owns
the layout: every text is measured here (PIL, the real fonts) and placed in a box; motion/src/lab/Explain.tsx
only draws. layout_errors() is also the model-repair check in daily.py, so text that cannot fit is
rewritten by the model instead of being squeezed.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import sys
import types
from functools import lru_cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LAB = REPO / "lab"
HERE = LAB / "explain"
sys.path[:0] = [str(LAB / "kit"), str(HERE)]
import glob  # noqa: E402

_nodes = sorted(glob.glob(os.path.expanduser("~/.nvm/versions/node/v22*/bin")))
if _nodes and _nodes[-1] not in os.environ["PATH"]:
    os.environ["PATH"] = _nodes[-1] + os.pathsep + os.environ["PATH"]
import build as kit  # noqa: E402

kit.NPX = shutil.which("npx") or "npx"

FPS = 30
TAIL = 9                       # frames after the last word: short, so the last line runs straight into the first
                               # (growth sprint A 2026-12-11; was 24 + a 2 s end card)


ACTING_MAX_S = 40.0            # hard stop for acting Shorts: nothing longer is ever rendered


def length_mode(cfg: dict) -> dict:
    """Acting Shorts (LAB_ACTING=1): always 18-35 s. Run 4 rendered two 78 s samples because channel.json "story": true asked
    for 60-90 s here and every length check read the same mode; a held cartoon scene does not carry a minute.
    Otherwise: script/length targets per channel (growth sprint A, report item 4): Shorts are 45-65 words / 15-28 s; channels
    with channel.json "story": true (islamheritage, whereitallbegan) tell 60-90 s sourced stories."""
    if os.environ.get("LAB_ACTING") == "1":
        return {"story": False, "acting": True, "words": (50, 84), "target": "58-74", "beats": (4, 8), "seconds": (18, 35), "max": ACTING_MAX_S}
    if cfg.get("story") and os.environ.get("LAB_LENGTH") != "short":   # LAB_LENGTH=short: 3D slots (every beat acted, 15-28 s)
        return {"story": True, "words": (190, 250), "target": "200-240", "beats": (8, 16), "seconds": (60, 90)}
    return {"story": False, "words": (45, 65), "target": "50-60", "beats": (4, 8), "seconds": (15, 28)}
FONT = REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf"
AR_FONTS = [REPO / "lab/assets/NotoNaskhArabic-Bold.ttf", Path("/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf")]

# ------------------------------------------------------------------ layout (px, 1080x1920)
CHIP = {"x": 56, "y": 118, "w": 0, "h": 58}
HEAD = {"x": 56, "y": 196, "w": 968, "h": 250}
STAGE = {"x": 56, "y": 476, "w": 968, "h": 780}
TEXT_X1 = 920                   # no stage text right of this (Shorts buttons)
SCX = 488                       # stage text centre: middle of x 56..920 (captions use 495)
SRC = {"x": 56, "y": 1262, "w": 864, "h": 46}
CAP = {"y": 1392, "size": 72, "gap": 38, "pad": 14}   # gap > 2 x pad: the highlight box never touches a neighbour
CAP_BOX = {"x": 70, "y": 1318, "w": 850, "h": 110}
# Kokoro speed per voice so every channel lands near 170-180 wpm (af_nicole is a slow, breathy voice: ~108 wpm at 1.0)
VOICE_SPEED = {"bf_emma": 1.15, "af_sarah": 1.1, "am_onyx": 1.05, "bm_fable": 1.2, "am_adam": 1.16, "af_aoede": 1.12, "af_heart": 1.2}
PARTS = ("hook", "icon", "bignum", "compare", "map", "timeline", "scale", "people", "quote", "verdict", "takeaway")
POSES = ("stand", "wave", "handshake", "talk", "listen", "give", "sit", "walk")


# One visual theme per channel (YouTube's inauthentic-content rule: channels must look distinct). Drawn in code only.
# outline: drawn around icons/bars/plates; lines: icon strokes kept (True) or removed (flat, lineless);
# bg: background pattern; plate: head/stage plate fill alpha; blob: soft colour glows on/off.
THEMES = {
    "flat": {"name": "flat", "outline": None, "ow": 0, "lines": False, "bg": "planes", "plateA": 0.55, "blob": False, "soft": False},
    "blueprint": {"name": "blueprint", "outline": "#DCEBFF", "ow": 2, "lines": False, "bg": "grid", "plateA": 0.5, "blob": False, "soft": False},
    "cartoon": {"name": "cartoon", "outline": "#0B0B10", "ow": 9, "lines": True, "bg": "dots", "plateA": 0.85, "blob": True, "soft": False},
    "storybook": {"name": "storybook", "outline": "#4A2E14", "ow": 5, "lines": True, "bg": "paper", "plateA": 0.6, "blob": True, "soft": True},
    "space": {"name": "space", "outline": None, "ow": 0, "lines": False, "bg": "space", "plateA": 0.6, "blob": False, "soft": False},
    "geometric": {"name": "geometric", "outline": None, "ow": 0, "lines": False, "bg": "stars", "plateA": 0.6, "blob": False, "soft": False},
}
CHANNEL_THEME = {"worldinnumbers": "flat", "howitworksdrawn": "blueprint", "hiddenpowers": "cartoon",
                 "whereitallbegan": "storybook", "islamheritage": "geometric", "escapevelocity": "space"}


def channel_cfg(key: str) -> dict:
    return json.loads((HERE / "channels" / key / "channel.json").read_text())


# ------------------------------------------------------------------ fonts + measuring
@lru_cache(maxsize=None)
def _font(size: int, arabic: bool = False):
    from PIL import ImageFont
    if arabic:
        p = next(p for p in AR_FONTS if p.exists())
        return ImageFont.truetype(str(p), size, layout_engine=ImageFont.Layout.RAQM)
    return ImageFont.truetype(str(FONT), size)


def is_arabic(t: str) -> bool:
    return bool(re.search(r"[؀-ۿ]", t))


def tw(t: str, size: int) -> float:
    if is_arabic(t):
        return _font(size, True).getlength(t, direction="rtl")
    return _font(size).getlength(t)


def text_box(t: str, x: float, y: float, size: int, anchor: str = "start") -> dict:
    """Ink box of text drawn at baseline y (PIL 'ls' anchor = left/baseline)."""
    ar = is_arabic(t)
    f = _font(size, ar)
    kw = {"direction": "rtl"} if ar else {}
    l, top, r, b = f.getbbox(t, anchor="ls", **kw)
    w = f.getlength(t, **kw)
    x0 = x - (w / 2 if anchor == "middle" else w if anchor == "end" else 0)
    return {"x": x0 + l, "y": y + top, "w": r - l, "h": b - top}


def wrap(text: str, size: int, width: float) -> list[str]:
    out, cur = [], ""
    for w in text.split():
        nxt = (cur + " " + w).strip()
        if tw(nxt, size) <= width or not cur:
            cur = nxt
        else:
            out.append(cur)
            cur = w
    return out + ([cur] if cur else [])


def fit(text: str, width: float, max_lines: int, sizes) -> tuple[int, list[str]] | None:
    """Largest size whose wrap has <= max_lines lines and no line wider than width."""
    for s in sizes:
        ls = wrap(text, s, width)
        if len(ls) <= max_lines and all(tw(x, s) <= width for x in ls):
            return s, ls
    return None


# ------------------------------------------------------------------ data checks
def _num(x) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def data_errors(d: dict, strict: bool = False, mode: dict | None = None) -> list[str]:
    """Structure + content rules (no layout). Returned as plain-language errors for the model repair."""
    e = []
    mode = mode or length_mode({})
    beats = d.get("beats") or []
    b0, b1 = mode["beats"]
    if not b0 <= len(beats) <= b1:
        e.append(f"need {b0}-{b1} beats, got {len(beats)}")
    if beats and beats[0].get("visual", {}).get("type") != "hook":
        e.append("beat 1 visual must be type 'hook'")
    if beats and beats[-1].get("visual", {}).get("type") != "takeaway":
        e.append("the last beat visual must be type 'takeaway'")
    words = sum(len(b.get("say", "").split()) for b in beats)
    w0, w1 = mode["words"]
    if not w0 <= words <= w1:   # growth sprint A: word count was the strongest negative factor for views (rho -0.41)
        s0, s1 = mode["seconds"]
        e.append(f"narration must be {w0}-{w1} words in total ({s0}-{s1} s), got {words}")
    if beats:
        sents = [x for x in re.split(r"(?<=[.?!])\s+", beats[0].get("say", "").strip()) if x]
        if len(sents) != 1 or len(sents[0].split()) > 12:
            e.append(f"beat 1 must be exactly one sentence of at most 12 words (it is said in under 4 s): {beats[0].get('say')!r}")
        openers = [m.group(0).lower() for b in beats for m in re.finditer(r"(?:^|(?<=[.?!]\s))(In|By|Since|Back in) (1[0-9]|20)\d\d\b", b.get("say", ""))]
        if len(openers) != len(set(openers)):   # run4 r3: "In 2023, ..." opened two sentences
            e.append(f"do not open two sentences with the same year phrase: {sorted(set(x for x in openers if openers.count(x) > 1))}")
        last = beats[-1].get("say", "")
        if not re.search(r"\bFollow for\b[^.?!]*[.?!]?\s*$", last):
            e.append("the last beat's narration must end with one sentence starting 'Follow for ...'")
        if sum(len(re.findall(r"\bFollow\b", b.get("say", ""))) for b in beats) != 1:
            e.append("say 'Follow for ...' exactly once, at the very end")
        fl = re.search(r"\bFollow for\b[^.?!]*[.?!]?\s*$", last)
        if fl and len(fl.group(0).split()) > 4:   # loop ending: the spoken follow line is at most 4 words
            e.append(f"the closing follow line must be at most 4 words (e.g. 'Follow for more space.'), got {fl.group(0).strip()!r}")
    used = [b.get("visual", {}).get("type") for b in beats]
    for i, b in enumerate(beats):
        v, n = b.get("visual") or {}, i + 1
        t = v.get("type")
        if t not in PARTS:
            e.append(f"beat {n}: unknown visual type {t!r}")
            continue
        if not b.get("say", "").strip():
            e.append(f"beat {n}: empty say")
        elif len(b["say"].split()) < 5 and i > 0:
            e.append(f"beat {n}: say has under 5 words (on screen under ~1.6 s); merge it with a neighbouring beat")
        if re.search(r"\d\.\d{3,}", b.get("say", "") + json.dumps(b.get("visual") or {})):
            e.append(f"beat {n}: round long decimals (say 42.2 km, not 42.195 km); keep at most 2 decimals")
        if len(b.get("say", "").split()) > 20:
            e.append(f"beat {n}: say is longer than 20 words (a picture held over ~6 s looks static); split it into two beats")
        if t in ("hook", "icon") and not v.get("namecard") and v.get("icon") not in (d.get("icons") or {}):
            e.append(f"beat {n}: icon {v.get('icon')!r} is not in icons")
        if t == "hook" and not (isinstance(v.get("badge"), str) and 1 <= len(v["badge"]) <= 12 and re.search(r"\d", v["badge"])):
            e.append(f"beat {n}: hook.badge must be the most surprising number of the Short, <= 12 characters (e.g. '24 bn km')")
        if t == "bignum" and not (v.get("value") and v.get("label")):
            e.append(f"beat {n}: bignum needs value and label")
        if t in ("compare", "scale"):
            for k in ("a", "b"):
                o = v.get(k) or {}
                if not o.get("label") or _num(o.get("value")) is None or not o.get("display"):
                    e.append(f"beat {n}: {t}.{k} needs label, numeric value and display")
                elif _num(o["value"]) <= 0:
                    e.append(f"beat {n}: {t}.{k}.value must be > 0")
            vals = [_num((v.get(k) or {}).get("value")) for k in "ab"]
            disp = [str((v.get(k) or {}).get("display", "")).strip() for k in "ab"]
            if all(x is not None and 1000 <= x <= 2100 for x in vals) and all(re.fullmatch(r"(1[0-9]|20)\d\d", y) for y in disp):
                e.append(f"beat {n}: {t} bars would show years as heights (meaningless); use a timeline for dates")
            if t == "scale" and all(_num((v.get(k) or {}).get("value")) for k in "ab"):
                a, b2 = _num(v["a"]["value"]), _num(v["b"]["value"])
                lim = 0.15 if any((v.get(k) or {}).get("icon") for k in "ab") else 0.04
                if min(a, b2) / max(a, b2) < lim:
                    e.append(f"beat {n}: scale ratio below 1:{round(1 / lim)} is too small to see; use compare or bignum")
        if t == "map":
            cs = v.get("countries") or []
            if not 1 <= len(cs) <= 4:
                e.append(f"beat {n}: map needs 1-4 countries")
            for c in cs:
                if country(c) is None:
                    e.append(f"beat {n}: unknown country {c!r} (use the common English name)")
            pl = v.get("place")
            if pl:   # a named town/city gets its own marker, which must lie inside its country
                lat, lon = _num(pl.get("lat")), _num(pl.get("lon"))
                if not pl.get("name") or lat is None or lon is None or pl.get("country") not in cs:
                    e.append(f"beat {n}: map.place needs name, numeric lat and lon, and a country from map.countries")
                elif country(pl["country"]) is not None and not in_country(lon, lat, pl["country"]):
                    e.append(f"beat {n}: map.place {pl['name']!r} at lat {lat}, lon {lon} is not inside {pl['country']}; give its real coordinates")
        if t == "timeline":
            pts = v.get("points") or []
            if not 3 <= len(pts) <= 5:
                e.append(f"beat {n}: timeline needs 3-5 points (with 2 dates use compare or bignum instead)")
            ys = [p.get("year") for p in pts]
            if any(not re.fullmatch(r"-?\d{1,4}( BCE| BC| CE| AD| AH)?", str(y or "")) for y in ys):
                e.append(f"beat {n}: timeline years must be numbers like '1492' or '622 CE'")
        if t == "people":
            for k in ("left", "right"):
                if v.get(k) not in POSES:
                    e.append(f"beat {n}: people.{k} must be one of {list(POSES)}")
        if t == "quote" and not (v.get("text") and v.get("ref")):
            e.append(f"beat {n}: quote needs text and ref")
        if t == "verdict" and v.get("stamp") not in ("MYTH", "FACT"):
            e.append(f"beat {n}: verdict.stamp must be MYTH or FACT")
        if t == "takeaway" and not v.get("text"):
            e.append(f"beat {n}: takeaway needs text")
    icons_used = [b.get("visual", {}).get("icon") for b in beats if b.get("visual", {}).get("type") in ("hook", "icon")
                  and not b.get("visual", {}).get("variant") and not b.get("visual", {}).get("namecard")]
    for name in set(icons_used):
        if icons_used.count(name) > 2:
            e.append(f"icon {name!r} is shown in more than 2 beats; use a different visual (bignum, compare, scale, map, timeline)")
    if used.count("takeaway") != 1:
        e.append("exactly one takeaway beat (the last)")
    if used.count("hook") != 1:
        e.append("exactly one hook beat (the first)")
    if strict:
        for i, b in enumerate(beats):
            v = b.get("visual") or {}
            if v.get("type") == "quote" and not v.get("quran"):
                e.append(f"beat {i + 1}: on this channel a quote must be the fetched Quran verse (quran: true) or removed")
            if v.get("type") == "people" and re.search(r"prophet|companion|caliph|sahab", json.dumps(v), re.I):
                e.append(f"beat {i + 1}: people scenes may never show a prophet or companion")
    return e


# ------------------------------------------------------------------ geography
ALIASES = {"us": "united states of america", "usa": "united states of america", "united states": "united states of america",
           "america": "united states of america", "uk": "united kingdom", "britain": "united kingdom",
           "great britain": "united kingdom", "england": "united kingdom", "south korea": "south korea", "korea": "south korea",
           "uae": "united arab emirates", "czech republic": "czechia", "holland": "netherlands", "ivory coast": "côte d'ivoire",
           "turkey": "turkey", "türkiye": "turkey", "drc": "dem. rep. congo", "congo": "dem. rep. congo",
           "bosnia": "bosnia and herz.", "palestine": "palestine"}


@lru_cache(maxsize=1)
def _geo() -> dict:
    g = json.loads((REPO / "assets/geo/ne_110m_countries.geojson").read_text())
    out = {}
    for f in g["features"]:
        p = f["properties"]
        for k in ("NAME", "NAME_LONG", "ADMIN", "NAME_EN"):
            if p.get(k):
                out.setdefault(p[k].lower(), f)
    return out


def country(name: str):
    n = (name or "").strip().lower()
    return _geo().get(ALIASES.get(n, n)) or _geo().get(n)


def _rings(f) -> list[list[tuple[float, float]]]:
    g = f["geometry"]
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    return [ring for poly in polys for ring in poly[:1]]


def _in_ring(lon: float, lat: float, ring) -> bool:
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, list(ring[1:]) + list(ring[:1])):
        if (y1 > lat) != (y2 > lat) and lon < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def in_country(lon: float, lat: float, name: str) -> bool:
    """Point-in-polygon (ray casting) over every outer ring of the Natural Earth country."""
    f = country(name)
    return f is not None and any(_in_ring(lon, lat, r) for r in _rings(f))


def map_geometry(names: list[str], box: dict, place: dict | None = None) -> dict:
    """Equirectangular view framed on the named countries (largest polygon each), paths in screen px."""
    feats = [country(n) for n in names]
    pts = []
    pring = None
    if place:   # frame on the island/region that holds the place (Hawaii, not the mainland US)
        pf = country(place["country"])
        pring = next((r for r in _rings(pf) if _in_ring(float(place["lon"]), float(place["lat"]), r)), None) if pf else None
    if pring is not None and len(feats) == 1:
        pts = list(pring)
    for f in (feats if not pts else []):
        rings = sorted(_rings(f), key=len, reverse=True)
        main = rings[0]
        mx = sum(p[0] for p in main) / len(main)
        for r in rings:  # far-away islands (e.g. Alaska for the US is fine, overseas territories are not)
            cx = sum(p[0] for p in r) / len(r)
            if abs(cx - mx) < 30:
                pts += r
    lon0, lon1 = min(p[0] for p in pts), max(p[0] for p in pts)
    lat0, lat1 = min(p[1] for p in pts), max(p[1] for p in pts)
    k = math.cos(math.radians(max(-60, min(60, (lat0 + lat1) / 2))))
    cx, cy = (lon0 + lon1) / 2, (lat0 + lat1) / 2
    island = pring is not None and len(feats) == 1
    span_x = max((lon1 - lon0) * k, 7 if island else 24) * 1.35   # an island frame zooms in close enough to see it
    span_y = max(lat1 - lat0, 4 if island else 14) * 1.35
    scale = min(box["w"] / span_x, box["h"] / span_y)

    def P(lon, lat):
        return (box["x"] + box["w"] / 2 + (lon - cx) * k * scale, box["y"] + box["h"] / 2 - (lat - cy) * scale)
    hi = {id(f): i for i, f in enumerate(feats)}
    land, high, seen = [], [], set()
    for f in _geo().values():
        if id(f) in seen:
            continue
        seen.add(id(f))
        d = []
        rings = _rings(f)
        if id(f) in hi:   # a highlighted country shows its mainland only (no overseas territories far away)
            main = max(rings, key=len)
            mx = sum(p[0] for p in main) / len(main)
            rings = [r for r in rings if abs(sum(p[0] for p in r) / len(r) - mx) < 30 or r is pring]
        for r in rings:
            q = [P(*p) for p in r]
            if max(x for x, _ in q) < box["x"] - 50 or min(x for x, _ in q) > box["x"] + box["w"] + 50 or \
               max(y for _, y in q) < box["y"] - 50 or min(y for _, y in q) > box["y"] + box["h"] + 50:
                continue
            d.append("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in q) + " Z")
        if not d:
            continue
        item = {"f": f, "d": " ".join(d)}
        if id(f) in hi:
            item["hi"] = hi[id(f)]
            high.append(item)
        else:
            land.append(item)
    uniq = [{"d": it["d"]} for it in land]
    # a marker only for a named place with checked coordinates (production run 47326134747 put 'Whitman,
    # Massachusetts' at the centre of the US: country centroids are never drawn as pins any more)
    anchors = []
    if place:
        x, y = P(float(place["lon"]), float(place["lat"]))
        anchors.append([round(x, 1), round(y, 1)])
    return {"land": uniq, "high": [{"d": h["d"], "i": h["hi"]} for h in sorted(high, key=lambda h: h["hi"])],
            "anchors": anchors, "clip": box}


# ------------------------------------------------------------------ layout per part
class Layout:
    """Collects texts (measured) and shape rects for one Short; errors are plain language for the model."""

    def __init__(self):
        self.texts: list[dict] = []
        self.rects: list[dict] = []
        self.errors: list[str] = []

    def text(self, tid, t, x, y, size, fill="text", anchor="middle", box="stage", show=(0, 10 ** 6), arabic=False):
        self.texts.append({"id": tid, "t": t, "x": round(x, 1), "y": round(y, 1), "size": size, "fill": fill,
                           "anchor": anchor, "box": box, "from": show[0], "to": show[1], "ar": bool(arabic)})

    def block(self, tid, text, cx, top, width, max_lines, sizes, fill="text", show=(0, 10 ** 6), lead=1.18, what=""):
        """Wrapped, centred text block starting at `top`; returns its bottom y. The size is the largest that fits the
        width AND keeps the block above the bottom of the stage (a 2-line label at the largest size ran off the stage)."""
        bottom = STAGE["y"] + STAGE["h"] - 10
        r = None
        for sz in sizes:
            ls = wrap(text, sz, width)
            if len(ls) <= max_lines and all(tw(x, sz) <= width for x in ls) and \
                    top + sz * 0.92 + (len(ls) - 1) * sz * lead + sz * 0.3 <= bottom:
                r = (sz, ls)
                break
        if r is None:
            self.errors.append(f"{what or tid}: text {text!r} is too long; shorten it")
            r = (sizes[-1], wrap(text, sizes[-1], width)[:max_lines])
        s, lines = r
        y = top
        for i, ln in enumerate(lines):
            y += s * (0.92 if i == 0 else lead)
            self.text(f"{tid}{i}", ln, cx, y, s, fill, "middle", show=show, arabic=is_arabic(ln))
        return y + s * 0.3


def shorten(text: str, width: float, lines: int, sizes) -> str:
    """Make a label fit before any layout failure: smallest font and wrapping are tried by fit(); if it still does not
    fit, drop a trailing date part ('…, 490 BC', '(1908)'), then parentheses, then words from the end (keeps >= 1)."""
    t = (text or "").strip()
    sizes = list(sizes)
    if not t or fit(t, width, lines, sizes):
        return t
    for pat in (r",?\s*\(?\b(c\.\s*)?\d{1,4}\s*(BC|BCE|AD|CE|AH)?\)?\s*$", r"\s*\([^)]*\)", r",[^,]*$"):
        u = re.sub(pat, "", t).strip(" ,;-")
        if u and u != t:
            t = u
            if fit(t, width, lines, sizes):
                return t
    words = t.split()
    while len(words) > 1 and not fit(" ".join(words), width, lines, sizes):
        words.pop()
    return " ".join(words).strip(" ,;-")


def _split_say(say: str) -> tuple[str, str] | None:
    """Two halves of a long narration line: at the sentence break nearest the middle, else at a clause break."""
    sents = [x for x in re.split(r"(?<=[.?!])\s+", say.strip()) if x]
    if len(sents) >= 2:
        best = min(range(1, len(sents)), key=lambda k: abs(len(" ".join(sents[:k]).split()) - len(" ".join(sents[k:]).split())))
        return " ".join(sents[:best]), " ".join(sents[best:])
    w = say.split()
    cuts = [i + 1 for i, x in enumerate(w[:-1]) if x.endswith((",", ";", ":"))] + \
           [i for i, x in enumerate(w) if x.lower() in ("and", "but", "so", "while", "because", "which") and 3 <= i <= len(w) - 3]
    if not cuts:
        return None
    k = min(cuts, key=lambda c: abs(c - len(w) / 2))
    left = " ".join(w[:k]).rstrip(",;:")
    right = " ".join(w[k:])
    return left + ".", right[0].upper() + right[1:]


def tidy_visual_texts(d: dict) -> None:
    """In place: the spoken 'Follow for ...' line never belongs on a card, and a takeaway card keeps one sentence."""
    for b in d.get("beats") or []:
        v = b.get("visual") or {}
        for k in ("text", "label", "claim"):
            if isinstance(v.get(k), str):
                v[k] = re.sub(r"\s*Follow for\b[^.?!]*[.?!]?\s*$", "", v[k]).strip()
        if v.get("type") == "takeaway" and isinstance(v.get("text"), str):
            first = re.split(r"(?<=[.?!])\s+", v["text"])[0]
            if not fit(v["text"], 760, 3, range(84, 47, -4)) and fit(first, 760, 3, range(84, 47, -4)):
                v["text"] = first


def cap_icon_reuse(d: dict) -> None:
    """In place: an icon shown in more than 2 beats (held halves count once) turns its later uses into name cards."""
    seen: dict = {}
    for b in d.get("beats") or []:
        v = b.get("visual") or {}
        if v.get("type") in ("hook", "icon") and v.get("icon") and not v.get("variant") and not v.get("namecard"):
            seen[v["icon"]] = seen.get(v["icon"], 0) + 1
            if seen[v["icon"]] > 2:
                v["namecard"] = (v.get("label") or str(v["icon"]).replace("_", " "))[:24]


def split_long_beats(d: dict, max_beats: int = 8) -> None:
    """In place: a beat whose narration is over 20 words becomes two beats (the picture is held over the second half
    with a gentle variation), instead of failing the 20-word rule. Max 10 beats."""
    beats = d.get("beats") or []
    i = 0
    while i < len(beats):
        b = beats[i]
        hook_multi = i == 0 and (b.get("visual") or {}).get("type") == "hook" and \
            len([x for x in re.split(r"(?<=[.?!])\s+", b.get("say", "").strip()) if x]) > 1
        if (len(b.get("say", "").split()) > 20 or hook_multi) and len(beats) < max_beats:
            if hook_multi:   # the hook is its first sentence only; the rest is held over the same picture
                sents = [x for x in re.split(r"(?<=[.?!])\s+", b["say"].strip()) if x]
                parts = (sents[0], " ".join(sents[1:]))
                if len(parts[1].split()) < 6 and len(beats) > 1:   # too short to stand alone: it opens the next beat
                    b["say"] = parts[0]
                    beats[1]["say"] = parts[1] + " " + beats[1].get("say", "")
                    continue
            else:
                parts = _split_say(b["say"])
                if parts and min(len(parts[0].split()), len(parts[1].split())) < 6:   # a half under ~1.6 s fails a check
                    parts = None
            if parts:
                v = b.get("visual") or {}
                if v.get("type") == "hook":
                    first, second = v, {"type": "icon", "icon": v.get("icon"), "variant": 1}
                elif v.get("type") == "takeaway":
                    prev = beats[i - 1].get("visual") if i > 0 else None
                    first = {**prev, "variant": 1} if prev and prev.get("type") not in ("hook", "takeaway") else \
                        {"type": "icon", "icon": next(iter(d.get("icons") or {"": 0})), "variant": 1}
                    second = v
                else:
                    first, second = v, {**v, "variant": 1}
                beats[i:i + 1] = [{"say": parts[0], "visual": first}, {"say": parts[1], "visual": second}]
                continue
        i += 1


def part_geometry(L: Layout, i: int, v: dict, d: dict, show: tuple[int, int], tail_to: int) -> dict:
    """Geometry for beat i's visual. Text goes into L; returns the drawing data for Explain.tsx."""
    S = STAGE
    cx = SCX
    t = v["type"]
    g: dict = {"type": t, "variant": v.get("variant")}
    what = f"beat {i + 1} ({t})"
    if t in ("hook", "icon"):
        size = (600 if not v.get("label") else 540) if t == "hook" else 480
        g["icon"] = v.get("icon")
        top = S["y"] + (60 if v.get("label") else 110)
        g["box"] = {"x": cx - size / 2, "y": top, "w": size, "h": size}
        if v.get("namecard"):   # no picture that could be wrong: the name itself, big, on a plate
            g["namecard"] = True
            nb = L.block(f"b{i}nc", v["namecard"].upper(), cx, top + size * 0.32, 720, 2, range(120, 59, -6), fill="accent",
                         show=show, what=what + " name card")
            g["box"] = {"x": cx - 380, "y": top + size * 0.32 - 60, "w": 760, "h": round(nb - (top + size * 0.32) + 120, 1)}
        if t == "hook" and v.get("badge"):   # frame 0 shows the most surprising number as a sticker on the picture
            bs = fit(v["badge"], 360, 1, range(84, 47, -4)) or (48, [v["badge"]])
            bw = tw(v["badge"], bs[0]) + 56
            g["badge"] = {"x": round(min(TEXT_X1 - 20 - bw, cx + size * 0.12), 1),
                          "y": round(top + size - (150 if v.get("label") else 70), 1), "w": round(bw, 1),   # clear of a label below
                          "h": round(bs[0] * 1.25, 1)}
            L.text(f"b{i}badge", v["badge"], g["badge"]["x"] + bw / 2, g["badge"]["y"] + bs[0] * 0.95, bs[0], "ink", "middle", show=show)
            L.texts[-1]["own"] = True   # drawn on the tilted sticker by Explain.tsx
        if v.get("label"):
            L.block(f"b{i}lab", v.__setitem__("label", shorten(v["label"], 800, 2, range(64, 39, -4))) or v["label"], cx, top + size + 30, 800, 2, range(64, 39, -4), show=show, what=what + " label")
    elif t == "bignum":
        val = str(v["value"]).strip()
        r = fit(val, 800, 1, range(230, 95, -10))
        if r is None:
            L.errors.append(f"{what}: value {val!r} is too long for one line; shorten it (max ~9 characters)")
            r = (100, [val])
        s = r[0]
        g["value"], g["size"], g["y"] = val, s, S["y"] + 380
        L.texts.append({"id": f"b{i}val", "t": val, "x": cx, "y": S["y"] + 380, "size": s, "fill": "accent", "anchor": "middle",
                        "box": "stage", "from": show[0], "to": show[1], "ar": False, "dyn": True})
        L.block(f"b{i}lab", v.__setitem__("label", shorten(v["label"], 800, 3, range(60, 37, -4))) or v["label"], cx, S["y"] + 470, 800, 3, range(60, 37, -4), show=show, what=what + " label")
    elif t in ("compare", "scale"):
        a, b = v["a"], v["b"]
        va, vb = _num(a["value"]), _num(b["value"])
        top = S["y"] + 70
        if v.get("year") or v.get("unit"):
            cap = " · ".join(x for x in (str(v.get("unit") or "").strip(), str(v.get("year") or "").strip()) if x)
            L.block(f"b{i}cap", cap, cx, S["y"] + 6, 800, 1, range(40, 27, -2), fill="muted", show=show, what=what + " unit/year")
        base = S["y"] + 640
        hmax = 470 if t == "compare" else 490
        m = max(va, vb)
        cols = []
        for k, o, val, x in (("a", a, va, SCX - 200), ("b", b, vb, SCX + 200)):
            h = max(10.0, hmax * val / m)
            w = 230 if t == "compare" else 230 * h / hmax   # scale: an exact bar (its icon is drawn inside it)
            w = max(w, 24) if t == "scale" else w
            cols.append({"k": k, "x": x, "h": round(h, 1), "w": round(min(w, 330), 1), "base": base, "icon": o.get("icon")})
            L.block(f"b{i}{k}val", str(o["display"]), x, base - h - 92, 370, 1, range(64, 35, -4),
                    fill="accent" if k == "a" else "accent2", show=(show[0] + (26 if k == "a" else 38), show[1]), what=what + f" {k}.display")
            L.block(f"b{i}{k}lab", o["label"], x, base + 18, 370, 2, range(46, 29, -2), show=show, what=what + f" {k}.label")
        g["cols"], g["top"] = cols, top
        # the value text must stay above the stage top and the unit caption
        for c in cols:
            if c["base"] - c["h"] - 92 < S["y"] + 50:
                L.errors.append(f"{what}: internal layout (bar too tall)")
    elif t == "map":
        box = {"x": S["x"] + 10, "y": S["y"] + 20, "w": S["w"] - 20, "h": 600}
        g.update(map_geometry(v["countries"], box, v.get("place")))
        for x, y in g["anchors"]:
            if not (box["x"] + 20 <= x <= box["x"] + box["w"] - 20 and box["y"] + 20 <= y <= box["y"] + box["h"] - 20):
                L.errors.append(f"{what}: the place marker falls outside the map view")
        v["label"] = shorten(v.get("label") or ", ".join(v["countries"]), 800, 2, range(58, 35, -4))
        L.block(f"b{i}lab", v["label"], cx, S["y"] + 650, 800, 2, range(58, 35, -4),
                show=show, what=what + " label")
    elif t == "timeline":
        pts = v["points"]
        n = len(pts)
        step = min(190.0, 600 / max(1, n - 1))          # compact: no long empty line between two far-apart dots
        y0 = S["y"] + 390 - step * (n - 1) / 2
        y0 = max(S["y"] + 50, min(y0, S["y"] + S["h"] - 100 - step * (n - 1)))   # the last label (2nd line) stays inside
        lx = 200
        g["line"] = {"x": lx, "y0": y0, "y1": y0 + step * (n - 1)}
        g["dots"] = []
        dur = show[1] - show[0] if show[1] < 10 ** 6 else 90
        for j, p in enumerate(pts):
            y = y0 + step * j
            fr = show[0] + int(min(dur * 0.7, 30 * n) * j / max(1, n))
            g["dots"].append({"y": round(y, 1), "from": fr})
            yr = str(p["year"])
            L.text(f"b{i}y{j}", yr, lx + 50, y - 4 + 20, 58 if n <= 4 else 50, "accent", "start", show=(fr, show[1]))
            ywid = tw(yr, 58 if n <= 4 else 50)
            p["label"] = shorten(p["label"], TEXT_X1 - (lx + 50) - 10, 1, range(40, 27, -2))
            if not str(p.get("label") or "").strip():   # a year with no label (run4 r3 islamheritage IndexError)
                L.errors.append(f"{what}: point {j + 1} needs a label")
                continue
            sz = fit(p["label"], TEXT_X1 - (lx + 50 + ywid + 30) - 10, 1, range(44, 27, -2))
            if sz is None or not sz[1]:
                sz2 = fit(p["label"], TEXT_X1 - (lx + 50) - 10, 1, range(40, 27, -2))
                if sz2 is None or not sz2[1] or n == 5 and step < 120:
                    L.errors.append(f"{what}: point label {p['label']!r} is too long; max ~22 characters")
                    sz2 = (28, [p["label"]])
                L.text(f"b{i}l{j}", sz2[1][0], lx + 50, y + 16 + 20 + sz2[0], sz2[0], "text", "start", show=(fr, show[1]))
            else:
                L.text(f"b{i}l{j}", sz[1][0], lx + 50 + ywid + 30, y - 4 + 20, sz[0], "text", "start", show=(fr, show[1]))
    elif t == "people":
        g["left"], g["right"] = v["left"], v["right"]
        g["ground"], g["h"], g["xl"], g["xr"] = S["y"] + 620, 500, SCX - 200, SCX + 200
        if v.get("label"):
            L.block(f"b{i}lab", v.__setitem__("label", shorten(v["label"], 800, 2, range(58, 35, -4))) or v["label"], cx, S["y"] + 665, 800, 2, range(58, 35, -4), show=show, what=what + " label")
    elif t == "quote":
        y = S["y"] + 70
        q = d.get("quran") if v.get("quran") else None
        if q:
            r = fit(q["arabic"], 800, 3, range(64, 39, -4))
            if r is None:
                L.errors.append(f"{what}: this verse is too long to show; choose a shorter verse")
                r = (40, wrap(q["arabic"], 40, 820)[:3])
            s, lines = r
            for j, ln in enumerate(lines):
                y += s * 1.5
                L.text(f"b{i}ar{j}", ln, cx, y, s, "text", "middle", show=show, arabic=True)
            y += 30
            text, ref = q["english"], q["ref"]
        else:
            text, ref = v["text"], v["ref"]
        y = L.block(f"b{i}q", f"“{text}”", cx, y, 800, 5 if not q else 4, range(54, 31, -2), show=show, what=what + " text")
        yb = L.block(f"b{i}ref", ref, cx, y + 24, 800, 1, range(40, 27, -2), fill="accent", show=show, what=what + " ref")
        g["plate"] = {"x": S["x"] + 10, "y": S["y"] + 20, "w": TEXT_X1 - S["x"] - 10, "h": round(min(yb + 40, S["y"] + S["h"]) - S["y"] - 20, 1)}
    elif t == "verdict":
        stamp = v["stamp"]
        g["stamp"], g["stampBox"] = stamp, {"x": cx - 250, "y": S["y"] + 130, "w": 500, "h": 210}
        L.text(f"b{i}st", stamp, cx, S["y"] + 130 + 158, 150, "myth" if stamp == "MYTH" else "fact", "middle", show=show)
        L.texts[-1]["own"] = True   # drawn rotated inside the stamp by Explain.tsx; measured here
        if v.get("claim"):
            L.block(f"b{i}cl", v["claim"], cx, S["y"] + 410, 800, 3, range(58, 35, -4), show=show, what=what + " claim")
    elif t == "takeaway":
        r = fit(v["text"], 760, 3, range(84, 47, -4)) or (48, ["x"] * 3)
        th = r[0] * 0.92 + (len(r[1]) - 1) * r[0] * 1.18 + r[0] * 0.3
        top = S["y"] + 360 - th / 2
        bot = L.block(f"b{i}tk", v["text"], cx, top, 760, 3, range(84, 47, -4), fill="text", show=(show[0], tail_to),
                      what=what + " text")
        g["plate"] = {"x": S["x"] + 20, "y": round(top - 70, 1), "w": TEXT_X1 - S["x"] - 20, "h": round(bot - top + 130, 1)}
    return g


# ------------------------------------------------------------------ the spec the kit audio builder consumes
def _ent(label) -> str:
    return re.sub(r"[^a-z0-9]", "", str(label or "").split(",")[0].split("(")[0].lower())


def steady_order(beats: list[dict]) -> None:
    """In place: two things compared in several beats keep their sides (run4 r3: McDonald's was the top bar, then
    Canada was, in the next beat). The first compare/scale beat fixes the order; later ones are swapped to match."""
    first = None
    for b in beats:
        v = b.get("visual") or {}
        if v.get("type") not in ("compare", "scale") or not isinstance(v.get("a"), dict) or not isinstance(v.get("b"), dict):
            continue
        ka, kb = _ent(v["a"].get("label")), _ent(v["b"].get("label"))
        if first is None:
            first = (ka, kb)
            continue
        if ka and kb and (ka, kb) == (first[1], first[0]):
            v["a"], v["b"] = v["b"], v["a"]


def load(did: str) -> dict:
    d = json.loads((HERE / f"{did}.json").read_text())
    steady_order(d.get("beats") or [])
    return d


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def make_spec(did: str) -> types.SimpleNamespace:
    d = load(did)
    if d.get("acting"):
        os.environ["LAB_ACTING"] = "1"   # the acting length limits apply to every acting data file, whatever the caller set
    cfg = channel_cfg(d["channel"])
    sp = types.SimpleNamespace()
    sp.ID = f"explain-{did}"
    sp.COMPOSITION = "Explain"
    sp.VOICE = cfg["voice"]["kokoro"]
    lux = os.environ.get("EXPLAIN_VOICE") == "lux"
    if lux:   # LuxTTS cloning the channel's own designed narrator (lab/assets/voices/channels.json; storyteller fallback)
        import luxvoice
        sp.VOICE = "lux-" + luxvoice.ref_for(d["channel"])[1]
    sp.SEED = did
    sp.FPS = FPS
    sp.SUBS = {}
    sp.CAP = CAP
    sp.data, sp.cfg = d, cfg
    sp.eb = sys.modules[__name__]
    base = float(os.environ.get("LUX_SPEED", "1.0")) if lux else float(d.get("speed", VOICE_SPEED.get(cfg["voice"]["kokoro"], 1.08)))
    paras = [{"id": f"b{i}", "text": b["say"].strip(), "speed": base} for i, b in enumerate(d["beats"])]
    if d.get("acting"):   # a number said as the very last word of a beat stays readable: a short breath before the cut
        for i in range(1, len(paras)):
            if re.search(r"\d\S*\s*$", paras[i - 1]["text"]):
                paras[i]["lead"] = 0.06   # run5 r1: 0.28 s pushed the pause to 0.78 s (limit 0.6)
    sp.paragraphs = lambda: paras
    sp.schedule = lambda timings: schedule(sp, timings)
    tags = [h.lstrip("#") for h in d.get("hashtags", [])]
    sp.META = {"title": d["title"], "description": d.get("description", ""), "hashtags": d.get("hashtags", []), "tags": tags,
               "sources": d.get("sources", []), "channel": d["channel"], "topic": d.get("topic"), "category": 27,
               "footer": "Animation made in code. Narration is AI-generated."}
    return sp


def rgbhex(c) -> str:
    return "#" + "".join(f"{int(x):02X}" for x in c)


def source_names(sources: list[dict]) -> list[str]:
    """Short, unique source names: 'Encyclopaedia Britannica – Nile River' -> 'Britannica'. Names the model joined
    ('Britannica / Wikipedia', 'Britannica, Wikipedia') are split, and each source appears once."""
    out, seen = [], set()
    if any("publisher" in x for x in sources or []):   # new data: only allow-listed publishers from the URLs
        for x in sources:
            n = x.get("publisher") if "publisher" in x else x.get("name")
            if n and n.lower() not in seen:
                seen.add(n.lower())
                out.append(n)
        return out
    for x in sources or []:
        for part in re.split(r"\s*[/,;|&]\s*|\s+and\s+", re.sub(r"\s*\(.*?\)", "", str(x.get("name", "")))):
            n = re.split(r"\s+[–—-]\s+|:\s*", part.strip())[0].replace("Encyclopaedia ", "").replace("Encyclopedia ", "").strip()
            if n and n.lower() not in seen:
                seen.add(n.lower())
                out.append(n)
    return out


def source_line(d: dict) -> tuple[str, int] | None:
    """The on-screen source line that passes the layout check: all names if they fit, else drop names from the end
    (keep at least one), else abbreviate the one that is left. None only when there are no sources."""
    names = source_names(d.get("sources") or [])
    if not names:
        return None
    box = SRC
    x, y = SRC["x"] + SRC["w"] / 2, SRC["y"] + 32

    def fits(t, size):
        return _inside(text_box(t, x, y, size, "middle"), box, 6)
    for k in range(len(names), 0, -1):
        t = ("Source: " if k == 1 else "Sources: ") + ", ".join(names[:k])
        for size in range(30, 21, -2):
            if fits(t, size):
                return t, size
    n = names[0]
    while len(n) > 4:
        n = n[:-2].rstrip()
        t = f"Source: {n}…"
        if fits(t, 22):
            return t, 22
    return None


def head_layout(L: Layout, d: dict, cfg: dict, N: int, chip_from: int = 0):
    """Hook title in the head plate (2 lines max) and the channel chip. The chip (channel name) only appears after the
    hook beat (growth sprint A: no logo or title card in the first 1.5 s; frame 0 is the question and the subject)."""
    r = fit(d["hook_title"].upper(), HEAD["w"] - 80, 2, range(96, 55, -4))
    two = re.findall(r"[^.!?]+[.!?]+", d["hook_title"].upper())
    if r and len(two) == 2:   # two sentences: one per line ("HE WAS 26. HE / SAID GO." read badly)
        two = [x.strip() for x in two]
        size = next((s for s in range(96, 55, -4) if all(tw(x, s) <= HEAD["w"] - 80 for x in two)), None)
        r = (size, two) if size else r
    if r is None:
        L.errors.append(f"hook_title {d['hook_title']!r} is too long for two lines; max ~34 characters")
        r = (56, wrap(d["hook_title"].upper(), 56, HEAD["w"] - 80)[:2])
    s, lines = r
    pitch = s * 1.1
    top = HEAD["y"] + (HEAD["h"] - pitch * len(lines)) / 2
    for j, ln in enumerate(lines):
        L.text(f"head{j}", ln, 540, top + j * pitch + s * 0.86, s, "text" if j == 0 else "accent", "middle", "head", (0, N))
    line = source_line(d)
    if line:   # 'No source, no number': the named sources stay on screen under the stage
        L.text("src", line[0], SRC["x"] + SRC["w"] / 2, SRC["y"] + 32, line[1], "muted", "middle", "src", (0, N))
    chip = cfg["name"].upper()
    L.text("chip", chip, CHIP["x"] + 30, CHIP["y"] + 41, 32, "text", "start", "chip", (chip_from, N))
    return {**CHIP, "w": round(tw(chip, 32) + 30 + 26, 1), "from": chip_from}


def build_layout(d: dict, cfg: dict, beat_frames: list[tuple[int, int]], N: int) -> tuple[Layout, list[dict], dict]:
    L = Layout()
    chip = head_layout(L, d, cfg, N, beat_frames[1][0] if len(beat_frames) > 1 else 0)
    parts = []
    for i, b in enumerate(d["beats"]):
        s0, s1 = beat_frames[i]
        parts.append({"from": s0, "to": s1, **part_geometry(L, i, b["visual"], d, (s0, s1), N)})
    # stagger (motion rules): the texts a beat brings in land 4 frames apart, never all at once
    for part in parts:
        same = [t for t in L.texts if t["box"] == "stage" and not t.get("own") and t["from"] == part["from"] and part["from"] > 0]
        for k, t in enumerate(same[2:5], start=1):   # the first two land together, so the first frame is never bare
            t["from"] = part["from"] + 4 * k
    return L, parts, chip


def layout_errors(d: dict, cfg: dict | None = None) -> list[str]:
    """Layout check without TTS (beats get nominal 90-frame windows). Used as the model's repair check."""
    cfg = cfg or channel_cfg(d["channel"])
    mode = length_mode(cfg)
    split_long_beats(d, mode["beats"][1])   # deterministic fixes first (in place), so a repair call is never spent on them
    tidy_visual_texts(d)
    cap_icon_reuse(d)
    e = data_errors(d, bool(cfg.get("strict_sources")), mode)
    if e:
        return e
    n = len(d["beats"])
    L, _, _ = build_layout(d, cfg, [(i * 90, (i + 1) * 90) for i in range(n)], n * 90 + TAIL)
    return L.errors + fit_errors(L.texts)


def _hit(a, b, pad=0):
    return a["x"] < b["x"] + b["w"] + pad and b["x"] < a["x"] + a["w"] + pad and \
        a["y"] < b["y"] + b["h"] + pad and b["y"] < a["y"] + a["h"] + pad


def _inside(a, b, margin):
    return a["x"] >= b["x"] + margin and a["y"] >= b["y"] + margin and \
        a["x"] + a["w"] <= b["x"] + b["w"] - margin and a["y"] + a["h"] <= b["y"] + b["h"] - margin


def fit_errors(texts: list[dict]) -> list[str]:
    boxes = {"head": HEAD, "stage": {**STAGE, "w": TEXT_X1 - STAGE["x"]}, "chip": {**CHIP, "w": 1000}, "src": SRC}
    bad = []
    for t in texts:
        bb = text_box(t["t"], t["x"], t["y"], t["size"], t["anchor"])
        if not _inside(bb, boxes[t["box"]], 6):
            bad.append(f"text {t['t']!r} does not fit its area; shorten it")
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            a, b = texts[i], texts[j]
            if a["to"] <= b["from"] or b["to"] <= a["from"]:
                continue
            if _hit(text_box(a["t"], a["x"], a["y"], a["size"], a["anchor"]), text_box(b["t"], b["x"], b["y"], b["size"], b["anchor"]), 4):
                bad.append(f"texts {a['t']!r} and {b['t']!r} overlap; shorten one of them")
    return bad


def schedule(sp, timings: list[dict]) -> dict:
    d, cfg = sp.data, sp.cfg
    f = lambda t: int(round(t * FPS))  # noqa: E731
    end_t = timings[-1]["words"][-1]["end"]
    N = f(end_t) + TAIL
    starts = [0] + [max(0, f(t["words"][0]["start"]) - 4) for t in timings[1:]]
    beat_frames = [(starts[i], starts[i + 1] if i + 1 < len(starts) else N) for i in range(len(starts))]
    L, parts, chip = build_layout(d, cfg, beat_frames, N)
    accent = rgbhex(cfg["style"]["accent"])
    bg = rgbhex(cfg["style"]["bg"])
    icons = {k: {"shapes": v["shapes"]} for k, v in (d.get("icons") or {}).items()}
    props = {"frames": N, "seed": d["id"], "accent": accent, "accent2": d.get("accent2") or "#F5F7FA", "bg": bg,
             "chip": chip, "head": HEAD, "stage": STAGE, "texts": L.texts, "parts": parts, "icons": icons,
             "cap": {"y": CAP["y"], "size": CAP["size"], "gap": CAP["gap"]}, "mode": "video", "arabic": any(t["ar"] for t in L.texts),
             "theme": THEMES[CHANNEL_THEME.get(d["channel"], "flat")]}
    props["progress"] = {"y": 1500, "starts": [a for a, _ in beat_frames]}
    cards = []
    if d.get("acting"):   # acting scenes (lab/explain/acting.py): a cartoon cast acts each sentence, visuals become cards
        import acting
        theme = CHANNEL_THEME.get(d["channel"], "flat")
        cards, bottoms = acting.cards(d, parts, beat_frames, timings, sys.modules[__name__], accent, d.get("accent2") or "#F5F7FA", theme)
        acting.period_fix(d["acting"], d)   # saved plans too (rerender without a replan)
        props["acting"] = acting.layout(d["acting"], beat_frames, d["id"], bottoms, timings, faceless=d["channel"] in acting.FACELESS_CHANNELS,
                                         colours=d.pop("_colours", None), channel=d["channel"])
        props["acting"]["cards"] = cards
        if acting.tint(theme):
            props["acting"]["tint"] = acting.tint(theme)
    import endcard   # lab/kit/endcard.py: logo, follow/subscribe/comment, question, handles, hub link
    lastw = timings[-1]["words"]
    fi = next((i for i, w in enumerate(lastw) if _norm(w["text"]) == "follow"), None)
    # compact closing card for the last <= 0.5 s only (growth sprint A, ported 2026-12-15): the full ~2-4 s card ate
    # ~18% of a 22 s Short and broke the loop; the takeaway and follow line stay visible, the last frame flows into the hook
    e0 = f(lastw[fi]["start"]) - 3 if fi is not None else N - 15
    e0 = max(beat_frames[-1][0] + 15, e0, N - int(endcard.COMPACT_SECONDS * FPS))
    q = endcard.clean_question(d.get("end_question", "")) or endcard.default_question(d["channel"])
    props["endcard"] = endcard.layout(d["channel"], q, e0, N, compact=True)
    props["thumbFrame"] = min(N - 1, beat_frames[0][1] - 10)
    T = lambda x: x / FPS  # noqa: E731
    cues = [{"t": 0.0, "kind": "tick"}]
    for s0, _ in beat_frames[1:]:
        cues.append({"t": T(s0 + 2), "kind": "whoosh", "dur": 0.22, "seed": s0 % 7})
    if d.get("acting"):   # hits on the frames the cards reveal a number/answer; foley per scene (soundkit.py)
        hits = sorted({e["at"] for c in cards if c for e in c["els"] if e["k"] in ("bar", "stamp", "badge") or e.get("num")})
        cues += [{"t": T(h + 1), "kind": "hit", "level": -16.0} for h in hits]
        for sc, (s0, s1) in zip(d["acting"]["scenes"], beat_frames):
            cues.append({"t": T(s0), "kind": "scene", "dur": (s1 - s0) / FPS, "actions": [a["action"] for pn in sc["panels"] for a in pn["actors"]],
                         "sets": [pn["set"] for pn in sc["panels"]]})
    for p in parts if not d.get("acting") else []:
        if p["type"] in ("bignum", "verdict"):
            cues.append({"t": T(p["from"] + 8), "kind": "hit", "level": -16.0})
        if p["type"] in ("compare", "scale"):
            cues.append({"t": T(p["from"] + 6), "kind": "sweep", "dur": 0.4})
        if p["type"] == "takeaway":
            cues.append({"t": T(p["from"] + 6), "kind": "chime"})
    hook = next(t for t in timings if t["id"] == "b0")
    checks = {"hook_end_s": round(hook["words"][-1]["end"], 2), "beats": len(parts),
              "beat_seconds": [round((b - a) / FPS, 2) for a, b in beat_frames], "layout_errors": L.errors}
    return {"props": props, "cues": cues, "frames": N, "checks": checks}


# ------------------------------------------------------------------ video + checks
def assets() -> None:
    pub = REPO / "motion/public"
    (pub / "fonts").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(FONT, pub / "fonts/Poppins-ExtraBold.ttf")
    ar = next((p for p in AR_FONTS if p.exists()), None)
    if ar:
        shutil.copyfile(ar, pub / "fonts/NotoNaskhArabic-Bold.ttf")
    shutil.copyfile(LAB / "assets/grain.png", pub / "grain.png")
    import endcard
    endcard.install_assets()


def video(sp, out: Path, concurrency: int = 6) -> dict:
    import time
    props = json.loads((out / "props.json").read_text())
    n = props["frames"]
    silent = out / "silent.mp4"
    t0 = time.time()
    kit.sh([kit.NPX, "remotion", "render", "src/Root.tsx", sp.COMPOSITION, silent, f"--props={out / 'props.json'}",
            f"--frames=0-{n - 1}", f"--concurrency={concurrency}", "--codec=h264", "--crf=17",
            "--pixel-format=yuv420p", "--log=error", "--overwrite"], cwd=kit.MOTION)
    render_s = time.time() - t0
    final = out / "final.mp4"
    kit.sh(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", out / "mix.wav", "-map", "0:v", "-map", "1:a",
            "-c:v", "copy", "-af", "alimiter=limit=0.79:level=false:attack=1:release=50",   # -2 dB peak ceiling before AAC
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", final])
    kit.sh([kit.NPX, "remotion", "still", "src/Root.tsx", sp.COMPOSITION, out / "frame0.png", f"--props={out / 'props.json'}",
            "--frame=0", "--log=error", "--overwrite"], cwd=kit.MOTION)
    import numpy as np
    secs = n / FPS
    cols = 6
    rows = int(np.ceil(int(secs) / cols))
    kit.sh(["ffmpeg", "-y", "-v", "error", "-i", final, "-vf",
            f"fps=1,scale=270:-1,drawtext=fontfile={FONT}:text='%{{pts\\:hms}}':x=8:y=8:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6,"
            f"tile={cols}x{rows}", "-frames:v", "1", "-q:v", "3", out / "sheet.jpg"])
    judge_images(out)
    stats = json.loads((out / "audio_stats.json").read_text())
    stats["render_seconds"] = round(render_s, 1)
    kit.write_meta(sp, out, stats)
    import check_explain
    res = check_explain.run(sp, out)
    print(json.dumps(res, indent=1, default=str))
    return res


def judge_images(out: Path) -> None:
    """Smaller copies for the AI judge (fewer image tokens, same content): the contact sheet at most 1400 px on its long
    side, frame 0 at 540x960."""
    from PIL import Image
    sh = Image.open(out / "sheet.jpg").convert("RGB")
    k = 1400 / max(sh.size)
    if k < 1:
        sh = sh.resize((round(sh.width * k), round(sh.height * k)), Image.LANCZOS)
    sh.save(out / "sheet_judge.jpg", quality=85)
    Image.open(out / "frame0.png").convert("RGB").resize((540, 960), Image.LANCZOS).save(out / "frame0_judge.jpg", quality=88)


def _patch_audio(sp, out: Path) -> None:
    """Round 4: the channel sound kit replaces synthesised SFX (soundkit.py); EXPLAIN_VOICE=lux swaps the narrator."""
    import soundkit
    synth = kit.audio.sfx_track
    if not getattr(synth, "_kit", False):
        f = lambda cues, total: soundkit.track(cues, total, sp.data["channel"], synth)  # noqa: E731
        f._kit = True
        kit.audio.sfx_track = f
    (out / "sound_kit.txt").write_text(str(soundkit.kit_dir(sp.data["channel"]) or ("none (silence: strict natural channel)" if sp.data["channel"] in soundkit.STRICT_NATURAL else "none (synthesised SFX)")) + "\n")
    if sp.VOICE.startswith("lux-") and not getattr(kit.audio.build_voice, "_lux", False):
        import luxvoice
        kokoro_voice, kokoro_build = sp.cfg["voice"]["kokoro"], kit.audio.build_voice

        def bv(paragraphs, voice, gap=0.12):
            try:
                res = luxvoice.build_voice(paragraphs, voice, gap, channel=sp.data["channel"])
                (out / "voice_model.txt").write_text(luxvoice.LAST["model"] + "\n")
                return res
            except Exception as e:   # noqa: BLE001  (never lose the Short over the voice)
                (out / "voice_model.txt").write_text(f"kokoro {kokoro_voice} (LuxTTS failed: {str(e)[:600]})\n")
                ps = [{**q, "speed": VOICE_SPEED.get(kokoro_voice, 1.1) * q.get("speed", 1.0)} for q in paragraphs]
                return kokoro_build(ps, kokoro_voice, gap)
        bv._lux = True
        kit.audio.build_voice = bv


def preview(sp, out: Path) -> None:
    """Layout proof without narration (nominal word timings): 3 stills per beat -> preview.jpg. Cheap, for art direction."""
    t, timings = 0.1, []
    for p in sp.paragraphs():
        ws = []
        for w in p["text"].split():
            n = 0.2 + 0.035 * len(w)
            ws.append({"text": w, "start": round(t, 3), "end": round(t + n, 3)})
            t += n + 0.02
        timings.append({"id": p["id"], "text": p["text"], "start": ws[0]["start"], "end": ws[-1]["end"], "words": ws})
        t += 0.15
    sch = sp.schedule(timings)
    props = sch["props"]
    props["captions"] = kit.audio.caption_events(timings, None, width_fn=kit.cap_width_fn(CAP["size"], CAP["gap"], CAP["pad"]))
    (out / "props.json").write_text(json.dumps(props))
    assets()
    frs = []
    for s0, s1 in [(q["from"], q["to"]) for q in props["acting"]["scenes"]]:
        frs += [s0 + int((s1 - s0) * k) for k in (0.25, 0.6, 0.94)]
    kit.stills(sp, out, frs, 0.4)
    from PIL import Image
    ims = [Image.open(out / "st" / f"f{f:04d}.png").convert("RGB") for f in frs]
    w, h = ims[0].size
    cols = 9
    sheet = Image.new("RGB", (w * cols, h * -(-len(ims) // cols)))
    for i, im in enumerate(ims):
        sheet.paste(im, (i % cols * w, i // cols * h))
    sheet.save(out / "preview.jpg", quality=85)


def main():
    did, cmd, *rest = sys.argv[1:]
    sp = make_spec(did)
    out = LAB / "out" / sp.ID
    out.mkdir(parents=True, exist_ok=True)
    _patch_audio(sp, out)
    if cmd in ("validate", "all"):
        errs = layout_errors(sp.data, sp.cfg)
        print(json.dumps({"layout_errors": errs, "words": sum(len(p["text"].split()) for p in sp.paragraphs())}, indent=1))
        if errs:
            raise SystemExit("layout: " + "; ".join(errs[:6]))
    if cmd in ("audio", "all"):
        assets()
        st = kit.build_audio(sp, out)
        # free pre-render fix: a slow voice/script is re-voiced faster once (Kokoro is local), so the speech-rate,
        # length and hook-time checks pass without a paid repair; never above 1.35x
        if st["hook_end_s"] > 3.9:   # only the hook is too slow: speed up that sentence alone (max 1.4x)
            h0 = sp.paragraphs()[0]
            h0["speed"] = round(min(1.4, h0["speed"] * st["hook_end_s"] / 3.6), 3)
            st = kit.build_audio(sp, out)
        lo, hi = length_mode(sp.cfg)["seconds"]
        hist = []   # (body speed, wpm): run5 r1 a re-voiced Lux Short came out at 219.7 wpm; check the voice really slowed
        for _ in range(3):
            paras = sp.paragraphs()
            body = paras[1:] or paras
            hist.append((body[0]["speed"], st["wpm_all"]))
            with open(out / "voice_speed.txt", "a") as fh:
                fh.write(f"speed {body[0]['speed']} wpm {st['wpm_all']} seconds {st['seconds']}\n")
            fast = st["wpm_all"] > 194   # production 47365574296: af_aoede at 1.2 spoke 202 wpm; 47670690131: 214.9
            slow = not fast and (st["wpm_all"] < 160 or st["seconds"] > hi)
            short = not fast and not slow and st["seconds"] < lo + 0.3 and st["wpm_all"] > 166   # 45-word script, fast voice
            if not (slow or fast or short) or (slow and body[0]["speed"] >= 1.35):
                break
            if short:   # slow the body a little (never under ~162 wpm) so the Short reaches the length floor
                k = max(162 / max(st["wpm_all"], 1), st["seconds"] / (lo + 0.8))
            else:
                k = 178 / max(st["wpm_all"], 1) if fast else max(178 / max(st["wpm_all"], 1), st["seconds"] / (hi - 2))
            if len(hist) >= 2 and hist[-1][0] != hist[-2][0]:   # the engine's own answer to the last change decides the next one
                (s1, w1), (s2, w2) = hist[-2], hist[-1]
                slope = (w2 - w1) / (s2 - s1)
                target = 178 if (fast or slow) else max(162, st["wpm_all"] * st["seconds"] / (lo + 0.8))
                if abs(slope) > 5:
                    k = (s2 + (target - w2) / slope) / s2
            for p in body:   # the hook keeps its own speed (set above for the 4 s hook rule)
                p["speed"] = round(min(1.35, max(0.6, p["speed"] * k)), 3)
            print(f"re-voicing at speed {sp.paragraphs()[0]['speed']} (wpm {st['wpm_all']}, {st['seconds']} s)", flush=True)
            st = kit.build_audio(sp, out)
        top = length_mode(sp.cfg).get("max")
        if top and st["seconds"] > top:   # fail before the render, so a long file can never exist
            raise SystemExit(f"too long: {st['seconds']} s of narration, the limit is {top:.0f} s; cut the script")
    if cmd == "preview":
        preview(sp, out)
    if cmd == "stills":
        assets()
        scale, frs = 0.5, []
        for r in rest:
            if r.startswith("--scale="):
                scale = float(r.split("=")[1])
            else:
                frs.append(int(r))
        for p in kit.stills(sp, out, frs, scale):
            print(p)
    if cmd in ("video", "all"):
        assets()
        video(sp, out, concurrency=min(6, os.cpu_count() or 1))
    if cmd == "check":
        import check_explain
        print(json.dumps(check_explain.run(sp, out), indent=1, default=str))


if __name__ == "__main__":
    main()
