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
TAIL = 24                      # frames after the last word (the takeaway stays)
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
HOOK_SIZE, HOOK_TOP = 1000, -26  # unlabelled hook picture: 1000 px box centred on the frame (art ~85 % of the width),
#                                 from just under the head plate into the caption band (round 3: no empty lower half)
HOOK_CX = 540
HOOK_CLEAR_F = 60               # channel chip and source line fade in at 2 s: the first 1.5 s show only subject + hook text
HOOK_BADGE_F = 9                # the big hook badge pops in at 0.3 s (second focal point)
HOOK_POP_F = 33                 # hard zoom cut to the badge/detail at 1.1 s: a visual change by 1.5 s
HOOK_MOTIONS = ("roll", "spin", "shiver", "bounce", "swing", "pulse")   # loop on the hook picture from frame 0
STRICT_MOTIONS = {"islamheritage": ("roll", "pulse")}   # buildings and people never bounce or spin
# Kokoro speed per voice so every channel lands near 170-180 wpm (af_nicole is a slow, breathy voice: ~108 wpm at 1.0)
VOICE_SPEED = {"bf_emma": 1.15, "af_sarah": 1.1, "am_onyx": 1.05, "bm_fable": 1.2, "am_adam": 1.16, "af_aoede": 1.12, "af_heart": 1.2}
PARTS = ("hook", "icon", "bignum", "compare", "map", "timeline", "scale", "people", "quote", "verdict", "takeaway", "scene", "ref")
SCENES = ("door", "greet", "smile", "road", "parent", "voice", "food", "animal", "yawn", "tap")   # motion/src/lab/explain/Manners.tsx
SCENE_PHASES = ("bad", "good", "teach", "fixed", "end")
MANNERS_WORDS = (70, 115)   # manners scene Shorts: 25-38 s (the reference is read in full)
# manners scene: figures fill the stage (h 520 of 780; was 420), feet low, name tags just above the source line
SCENE_H, SCENE_GROUND, SCENE_DX = 520, 712, 222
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
    words = text.split()
    for i in range(len(words) - 1, 0, -1):   # a number stays with its unit or month: '... daylight, 2 / Dec-10 Jan' (2026-12-18)
        if re.fullmatch(r"[~<>$€£]?\d[\d.,]*\d|\d", words[i - 1]) and words[i][:1].isalpha() and \
                tw(words[i - 1] + " " + words[i], size) <= width:
            words[i - 1:i + 1] = [words[i - 1] + " " + words[i]]
    for w in words:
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


def data_errors(d: dict, strict: bool = False) -> list[str]:
    """Structure + content rules (no layout). Returned as plain-language errors for the model repair."""
    if d.get("format") == "manners":
        return manners_errors(d)
    e = []
    beats = d.get("beats") or []
    if not 4 <= len(beats) <= 8:   # 20-25 s Shorts (2026-12-06: viewers leave around 6 s whatever the length)
        e.append(f"need 4-8 beats, got {len(beats)}")
    if beats and beats[0].get("visual", {}).get("type") != "hook":
        e.append("beat 1 visual must be type 'hook'")
    if beats and beats[-1].get("visual", {}).get("type") != "takeaway":
        e.append("the last beat visual must be type 'takeaway'")
    # Hindi twins (lab/hindi/twin.py): the English original passed these rules; Hindi says the same in ~1.4x the words.
    k = 1.4 if d.get("lang") else 1
    words = sum(len(b.get("say", "").split()) for b in beats)
    if not 46 <= words <= 77 * k:   # the ask stays 55-75; a word or two off never costs a topic (54 words, run 50251059807;
        # 48 words, about 18 s, lost the Parker Solar Probe after twelve free drafts, 2026-12-18)
        e.append(f"narration must be 55-75 words in total (20-25 s), got {words}")
    if beats:
        sents = [x for x in re.split(r"(?<=[.?!।])\s+", beats[0].get("say", "").strip()) if x]
        if len(sents) != 1 or len(sents[0].split()) > 12 * k:
            e.append(f"beat 1 must be exactly one sentence of at most 12 words (it is said in under 4 s): {beats[0].get('say')!r}")
        # Retention curves (Dec 2026): a third of viewers left at 20-30% of the Short, right where beat 2 gave the
        # answer or a dry date/source, and the 'Follow for ...' outro stopped the loop. Hold the payoff, end on it.
        # Growth round 2026-12-17: winners get ~1 comment and 0.13 shares per 1,000 views; nothing tells YouTube to widen.
        # The last beat lands the payoff, then asks the viewer ONE short question they answer in the comments.
        last = [x for x in re.split(r"(?<=[.?!।])\s+", beats[-1].get("say", "").strip()) if x]
        if len(beats) > 1 and not (last and last[-1].endswith("?") and len(last[-1].split()) <= 9 * k):
            e.append("the last beat must say the payoff, then end on ONE short question to the viewer (<= 9 words, ending "
                     f"with '?', e.g. 'Did you guess that high?'): {beats[-1].get('say')!r}")
        if any(re.search(r"\bFollow (for|us)\b", b.get("say", ""), re.I) for b in beats):
            e.append("no 'Follow for ...' line: end on the payoff itself so the Short loops straight back into its question")
        said = [" ".join((re.findall(r"[a-z0-9]+", x.lower()) or re.sub(r"[^\w\s]", "", x).split())[:5]) for b in beats
                for x in re.split(r"(?<=[.?!।])\s+", b.get("say", "")) if len(x.split()) >= 5]
        rep = sorted({x for x in said if said.count(x) > 1})
        if rep:
            e.append(f"a sentence is said twice (cut the repeat): {rep[0]!r}")
        if len(beats) > 1:
            two = beats[1].get("say", "")
            if re.search(r"\b(1[0-9]{3}|20[0-9]{2})\b", two) or re.search(r"\b(estimate|according to|source|study|survey)\b", two, re.I):
                e.append("beat 2 must build tension (a common wrong guess, a 'but', a twist), not a date, source or estimate; "
                         f"move those later: {two!r}")
            dig = lambda t: {x.replace(",", "") for x in re.findall(r"\d[\d,]*(?:\.\d+)?", t)}
            early = dig(beats[0].get("say", "")) | dig(two)
            late = dig(" ".join(b.get("say", "") for b in beats[-2:])) if len(beats) > 3 else set()
            if early & late:
                e.append(f"beats 1-2 give away the payoff number(s) {sorted(early & late)}; keep the answer for the end")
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
        vis = {k: x for k, x in (b.get("visual") or {}).items() if k != "place"}   # map coordinates are not shown
        # (r22 islamheritage Kairouan: the geocoded pin lat 36.8898 failed the build after every check had passed)
        if re.search(r"\d\.\d{3,}", b.get("say", "") + json.dumps(vis)):
            e.append(f"beat {n}: round long decimals (say 42.2 km, not 42.195 km); keep at most 2 decimals")
        if len(b.get("say", "").split()) > 20 * (1.4 if d.get("lang") else 1):
            e.append(f"beat {n}: say is longer than 20 words (a picture held over ~6 s looks static); split it into two beats")
        if t in ("hook", "icon") and not v.get("namecard") and v.get("icon") not in (d.get("icons") or {}):
            e.append(f"beat {n}: icon {v.get('icon')!r} is not in icons")
        if t == "hook" and v.get("badge") is not None and not (isinstance(v["badge"], str) and 1 <= len(v["badge"]) <= 12 and re.search(r"\d", v["badge"])):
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
            elif (all(x is not None and 500 <= x <= 2100 for x in vals) and all(re.fullmatch(r"\d{3,4}", y) for y in disp)
                  and not re.search(r"(s|\bm|km|cm|mm|kg|ft|°\s*[CF]?|%|[$€£])\s*$", str(v.get("unit") or "").strip())):
                # round 14 nilometer: bars 715 and 861 under 'nilometer on Roda Island' were two dates
                e.append(f"beat {n}: {t} values look like years (unit {v.get('unit')!r} measures nothing); use a timeline for dates")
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
                elif country(pl["country"]) is not None and not place_in_country(lon, lat, pl["country"]):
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
                  and not b.get("visual", {}).get("variant") and not b.get("visual", {}).get("namecard")
                  and not b.get("visual", {}).get("closeup")]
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
                e.append(f"beat {i + 1}: on this channel a quote must be the fetched Quran verse or hadith (quran: true) or removed")
            if v.get("type") == "people" and re.search(r"prophet|companion|caliph|sahab", json.dumps(v), re.I):
                e.append(f"beat {i + 1}: people scenes may never show a prophet or companion")
    return e


def manners_errors(d: dict) -> list[str]:
    """Manners scene Shorts (islamheritage): acted scenes, one reference card read aloud, a takeaway with the question.
    Structure is built by code (lab/explain/manners.py); these rules catch a bad rewrite."""
    e = []
    beats = d.get("beats") or []
    types = [(b.get("visual") or {}).get("type") for b in beats]
    if not 5 <= len(beats) <= 9:
        e.append(f"need 5-9 beats, got {len(beats)}")
    if types and types[0] != "scene":
        e.append("beat 1 must be an acted scene (type 'scene')")
    if types and types[-1] != "takeaway":
        e.append("the last beat visual must be type 'takeaway'")
    if types.count("ref") != 1:
        e.append("exactly one reference card (type 'ref')")
    if types.count("takeaway") != 1:
        e.append("exactly one takeaway beat (the last)")
    if not d.get("ref") or not d["ref"].get("text") or not d["ref"].get("reference"):
        e.append("the fetched reference is missing")
    words = sum(len(b.get("say", "").split()) for b in beats)
    lo, hi = MANNERS_WORDS
    if not lo <= words <= hi:
        e.append(f"narration must be {lo}-{hi} words in total, got {words}")
    if beats:
        sents = [x for x in re.split(r"(?<=[.?!।])\s+", beats[0].get("say", "").strip()) if x]
        if len(sents) != 1 or len(sents[0].split()) > 12 or not sents[0].endswith("?"):
            e.append(f"beat 1 must be exactly one question of at most 12 words: {beats[0].get('say')!r}")
        last = [x for x in re.split(r"(?<=[.?!।])\s+", beats[-1].get("say", "").strip()) if x]
        if not (last and last[-1].endswith("?") and len(last[-1].split()) <= 9):
            e.append(f"the last beat must end on ONE short question to the viewer (<= 9 words): {beats[-1].get('say')!r}")
    for i, b in enumerate(beats):
        v, n = b.get("visual") or {}, i + 1
        t = v.get("type")
        if not b.get("say", "").strip():
            e.append(f"beat {n}: empty say")
        if t == "scene":
            if v.get("scene") not in SCENES or v.get("phase") not in SCENE_PHASES:
                e.append(f"beat {n}: scene needs scene in {list(SCENES)} and phase in {list(SCENE_PHASES)}")
            if len(b.get("say", "").split()) > 22:
                e.append(f"beat {n}: say is longer than 22 words; shorten it")
            if len(b.get("say", "").split()) < 4 and i > 0:
                e.append(f"beat {n}: say has under 4 words")
        elif t == "takeaway":
            if not v.get("text"):
                e.append(f"beat {n}: takeaway needs text")
        elif t != "ref":
            e.append(f"beat {n}: a manners Short uses only scene, ref and takeaway visuals")
        if re.search(r"prophet|companion|caliph|sahab", json.dumps(v), re.I):
            e.append(f"beat {n}: a scene may never show a prophet or companion")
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


def _seg_km(lon, lat, a, b) -> float:
    """Approximate distance (km) from a point to a ring segment (local equirectangular projection)."""
    k = math.cos(math.radians(lat))
    px, py = lon * k, lat
    ax, ay, bx, by = a[0] * k, a[1], b[0] * k, b[1]
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy) * 111.2


def place_in_country(lon: float, lat: float, name: str, tol_km: float = 60) -> bool:
    """Inside the country, or a coastal city just outside Natural Earth's coarse 1:110m outline (Istanbul at 41.0 N
    28.96 E falls in the Bosphorus gap) and not inside any other country."""
    if in_country(lon, lat, name):
        return True
    f = country(name)
    if f is None:
        return False
    near = min((_seg_km(lon, lat, a, b) for r in _rings(f) for a, b in zip(r, list(r[1:]) + list(r[:1]))), default=1e9)
    if near > tol_km:
        return False
    if near <= 25:     # the coarse outline puts Geneva itself in France
        return True
    return not any(g is not f and any(_in_ring(lon, lat, r) for r in _rings(g)) for g in {id(x): x for x in _geo().values()}.values())


def _region(plon: float, plat: float) -> list[tuple]:
    """The view around a pinned place: 22 x 14 degrees, wider when it holds almost no coast or border (the Bennu
    Short's Utah pin sat in an empty grey box, 2026-12-18)."""
    kk = math.cos(math.radians(max(-60, min(60, plat))))
    for m in (1, 1.5, 2, 2.6):
        dx, dy = 11 * m / kk, 7 * m
        if sum(abs(x - plon) < dx and abs(y - plat) < dy
               for f in {id(g): g for g in _geo().values()}.values() for r in _rings(f) for x, y in r) >= 60:
            break
    return [(plon - dx, plat - dy), (plon + dx, plat + dy)]


def map_geometry(names: list[str], box: dict, place: dict | None = None, route: bool = False) -> dict:
    """Equirectangular view framed on the named countries (largest polygon each), paths in screen px."""
    if place and not route:   # a pinned place: only the country that holds it is filled (b/wiab: Italy filled
        # beside Croatia for 'The Republic of Ragusa', judge 42); no holder = the pin alone is the highlight
        names = [n for n in names if place_in_country(float(place["lon"]), float(place["lat"]), n)] or names[:0]
        if not names:
            names = [place["country"]] if place.get("country") and place_in_country(float(place["lon"]), float(place["lat"]),
                                                                                       place["country"]) else []
    feats = [f for f in (country(n) for n in names) if f]
    pts = []
    pring = None
    if place:   # frame on the island/region that holds the place (Hawaii, not the mainland US)
        pf = country(place["country"])
        pring = next((r for r in _rings(pf) if _in_ring(float(place["lon"]), float(place["lat"]), r)), None) if pf else None
    zoom = False
    if pring is not None and len(feats) == 1:
        pts = list(pring)
        kk = math.cos(math.radians(max(-60, min(60, float(place["lat"])))))
        if (max(p[0] for p in pts) - min(p[0] for p in pts)) * kk > 30 or max(p[1] for p in pts) - min(p[1] for p in pts) > 20:
            # a city in a big country (New York in the US, judge 58: 'map highlights the entire USA for a New York
            # event'): frame the place's own region, the country's fill runs off the edges of the view
            plon, plat = float(place["lon"]), float(place["lat"])
            pts, zoom = _region(plon, plat), True
    if not feats and not pts and place:   # nothing to fill: frame the pin's region
        plon, plat = float(place["lon"]), float(place["lat"])
        pts, zoom = _region(plon, plat), True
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
    span_x = max((lon1 - lon0) * k, 7 if island else 24) * (1.0 if zoom else 1.35)   # an island frame zooms in close
    span_y = max(lat1 - lat0, 4 if island else 14) * (1.0 if zoom else 1.35)        # enough to see it
    scale = min(box["w"] / span_x, box["h"] / span_y)

    def P(lon, lat):
        return (box["x"] + box["w"] / 2 + (lon - cx) * k * scale, box["y"] + box["h"] / 2 - (lat - cy) * scale)
    # zoomed on a city: the pin is the highlight; a country fill would still read as 'the eastern half of the USA'
    # (r16 judge 62: 'map highlights the eastern half of the USA while narration says ... NYC')
    hi = {} if zoom else {id(f): i for i, f in enumerate(feats)}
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
        r, base_lead = None, lead
        for sz in sizes:
            ls = wrap(text, sz, width)
            # accents under a comma's tail (Reykjavík, 2026-12-18) need more room than 1.18: open the lines up in code
            lead = next((ld for ld in (base_lead, 1.26, 1.34, 1.42, 1.5) if ld >= base_lead and not any(
                _hit(text_box(p, cx, 0, sz, "middle"), text_box(q, cx, sz * ld, sz, "middle"), 4)
                for p, q in zip(ls, ls[1:]))), base_lead)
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


REF_LEAD = 1.34      # the reference card's English lines: brackets and quote marks need more than 1.18
REF_AR_LEAD = 1.78   # Uthmani Arabic: marks above and below the letters


def ref_plan(r: dict, reserve: int = 240):
    """Sizes for the manners reference card (header, Arabic, English, reference line): the largest English size whose
    whole card fits the stage, the Arabic a little larger than the English. First try leaving `reserve` px under the
    card for the two people (no empty band under a long hadith); then the whole stage. None when nothing fits."""
    if reserve:
        p = _ref_plan(r, STAGE["y"] + STAGE["h"] - 10 - reserve, min_size=34, min_ar=38)
        if p:
            return p
    return _ref_plan(r, STAGE["y"] + STAGE["h"] - 10)


def _ref_plan(r: dict, bottom: float, min_size: int = 26, min_ar: int = 28):
    text = f"\u201c{r.get('text', '')}\u201d"
    hd = fit(r.get("header", ""), 800, 1, range(46, 29, -2))
    rf = fit(r.get("reference", ""), 800, 1, range(40, 23, -2))
    if hd is None or rf is None:
        return None
    for es in range(50, min_size - 1, -2):
        en = fit(text, 800, 10, (es,))
        if en is None:
            continue
        rest = 14 + es * 0.92 + (len(en[1]) - 1) * es * REF_LEAD + es * 0.3 + 18 + rf[0] * 1.22
        y0 = STAGE["y"] + 40 + hd[0] * 1.22
        if not r.get("arabic"):
            if y0 + rest <= bottom:
                return hd[0], None, es, rf[0]
            continue
        for a in range(min(56, es + 8), max(min_ar - 1, es - 11), -2):   # the Arabic shrinks with the English, never far below it
            ar = fit(r["arabic"], 800, 3, (a,))
            if ar and y0 + 10 + len(ar[1]) * a * REF_AR_LEAD + 18 + rest <= bottom:
                return hd[0], ar, es, rf[0]
    return None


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
    sents = [x for x in re.split(r"(?<=[.?!।])\s+", say.strip()) if x]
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
            first = re.split(r"(?<=[.?!।])\s+", v["text"])[0]
            if not fit(v["text"], 760, 3, range(84, 47, -4)) and fit(first, 760, 3, range(84, 47, -4)):
                v["text"] = first


def _shape_box(s: dict) -> tuple[float, float, float, float] | None:
    """x0, y0, x1, y1 of an icon shape in its 200 x 200 box (control points count for a path); None when unknown."""
    try:
        t = s.get("t")
        if t in ("circle", "ellipse"):
            rx, ry = (s["r"], s["r"]) if t == "circle" else (s["rx"], s["ry"])
            return s["cx"] - rx, s["cy"] - ry, s["cx"] + rx, s["cy"] + ry
        if t == "rect":
            return s["x"], s["y"], s["x"] + s["w"], s["y"] + s["h"]
        txt = s.get("points") if t == "polygon" else s.get("d")
        if not txt or (t == "path" and re.search(r"[a-yAHV]", txt)):   # relative, arc, H and V commands: not pairs of points
            return None
        n = [float(x) for x in re.findall(r"-?\d*\.?\d+", txt)]
        return min(n[::2]), min(n[1::2]), max(n[::2]), max(n[1::2])
    except (KeyError, TypeError, ValueError):
        return None


def art_box(shapes: list[dict]) -> tuple[float, float, float, float] | None:
    """The box of an icon's solid drawing (faint shadows and hollow lines left out)."""
    bs = [b for s in shapes or [] if s.get("fill") not in (None, "none") and (s.get("opacity") or 1) >= 0.5 for b in [_shape_box(s)] if b]
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)) if bs else None


def drop_loose_outline(shapes: list[dict]) -> list[dict]:
    """The drawing model sometimes adds a hollow silhouette around a finished solid drawing; it never fits and floats
    beside the body (naked mole-rat, run 50251074577). The theme draws its own outline, so that shape goes."""
    art = art_box(shapes)
    if not art:
        return shapes
    w, h = art[2] - art[0], art[3] - art[1]
    out = []
    for s in shapes:
        b = _shape_box(s) if s.get("t") in ("path", "polygon") and s.get("fill") == "none" else None
        closed = s.get("t") == "polygon" or str(s.get("d", "")).strip()[-1:] in "Zz"
        if b and closed and b[2] - b[0] >= 0.85 * w and b[3] - b[1] >= 0.7 * h:
            continue
        out.append(s)
    return out


ASKS_AMOUNT = re.compile(r"^\W*How (long|many|much|far|fast|tall|high|big|large|deep|old|heavy|hot|cold|loud|wide|small|strong|often|close|short|little|low|few|thin|young|quickly|soon)\b", re.I)


def teased_badge(badge: str, beats: list[dict]) -> str | None:
    """The opening sticker as drawn. '18 min' under "How long can it survive?" answers the question at 0.3 s; '?? min'
    holds the viewer for it. A number that does not answer the question gets no sticker (None): '30 years' over "Was
    eggnog really medicine?" read as a mistake (judge 58, run 50251085683)."""
    if not beats or not ASKS_AMOUNT.match(beats[0].get("say", "")):
        return None
    dig = lambda t: {x.replace(",", "") for x in re.findall(r"\d[\d,]*(?:\.\d+)?", t)}   # noqa: E731
    later = dig(" ".join(b.get("say", "") + " " + json.dumps(b.get("visual") or {}, ensure_ascii=False) for b in beats[1:]))
    if not dig(badge) & later:
        return None
    many = re.match(r"^\W*how many\s+(.+?)(?:\s+(?:do|does|did|can|could|are|is|were|was|will|would|have|has|had|in|on|at|per)\b|\?|$)",
                    beats[0].get("say", ""), re.I)
    if many:   # round 9 ISS: '?? bn' (its cost) under "How many sunrises ...?"; the number must count the thing asked about
        stems = [w[:5] for w in re.findall(r"[a-z]{3,}", many.group(1).lower())]
        near = [badge] + [t for b in beats[1:] for t in [b.get("say", "") + " " + json.dumps(b.get("visual") or {}, ensure_ascii=False)]
                          if dig(badge) & dig(t)]
        if stems and not any(st in t.lower() for st in stems for t in near):
            return None
    if re.search(r"\btimes\b|×|\dx\b", badge) and not re.match(r"^\W*How (many times|much)\b", beats[0].get("say", ""), re.I):
        return None   # '?? times' under "How far does it rise?" is no answer to the question
    if re.match(r"^\W*how much of\b", beats[0].get("say", ""), re.I) and not re.search(r"%|/|per ?cent", badge):
        return None   # '?? main' (27 main stations) under "How much of this route ...?" (Darb Zubaydah, 2026-12-18)
    unit = re.sub(r"^[^\d]*\d[\d,.]*\+?(\s*(to|-|–)\s*\d[\d,.]*)?", "", badge).strip()
    return f"??{unit}" if unit[:1] in "%°×" and unit else f"?? {unit}".strip()


def cap_icon_reuse(d: dict) -> None:
    """In place: an icon shown in more than 2 beats (held halves count once): its third use becomes one bigger, tilted
    close-up (the ballpoint Short lost its rolling ball to a text card at the key line, 2026-12-18), later ones name
    cards."""
    seen: dict = {}
    for b in d.get("beats") or []:
        v = b.get("visual") or {}
        if v.get("type") in ("hook", "icon") and v.get("icon") and not v.get("variant") and not v.get("namecard"):
            seen[v["icon"]] = seen.get(v["icon"], 0) + 1
            if seen[v["icon"]] == 3 and v["type"] == "icon":
                v["closeup"] = True
            elif seen[v["icon"]] > 2:
                v.pop("closeup", None)
                v["namecard"] = namecard_text([v.get("label"), str(v["icon"]).replace("_", " ")])


NC_WIDTH, NC_LINES, NC_SIZES = 720, 2, range(120, 59, -6)   # the name-card block in part_geometry
NC_TAIL = re.compile(r"(?:\s+|^)(of|the|a|an|and|or|to|in|on|at|for|with|from|by|its|their|as|than|into|out|is|are)$", re.I)


def namecard_text(cands) -> str:
    """A name card that fits its plate as whole words (the old [:24] cut printed 'LET GO: RAW EGG CREEPS O' and
    'THOUSANDS TO MILLIONS OF'): the first candidate that fits whole, else the first one cut at a word boundary,
    without a dangling 'of/the/and' or trailing punctuation."""
    cands = [re.sub(r"\s+", " ", str(c or "")).strip(" .,;:-") for c in cands]
    cands = [c for c in cands if c]
    if not cands:
        return ""
    for c in cands:
        if fit(c.upper(), NC_WIDTH, NC_LINES, NC_SIZES) and len(c) <= 32:
            return c
    words = cands[0].split()
    while len(words) > 1 and not (fit(" ".join(words).upper(), NC_WIDTH, NC_LINES, NC_SIZES) and len(" ".join(words)) <= 32):
        words.pop()
    t = " ".join(words)
    while True:
        u = NC_TAIL.sub("", t).strip(" .,;:-")
        if u == t or not u:
            break
        t = u
    return t


def split_long_beats(d: dict) -> None:
    """In place: a beat whose narration is over 20 words becomes two beats (the picture is held over the second half
    with a gentle variation), instead of failing the 20-word rule. Max 10 beats."""
    beats = d.get("beats") or []
    if d.get("format") == "manners":   # its beats are built whole by code; the reference is never split
        return
    if d.get("lang"):   # Hindi twin: keeps the English Short's beats (Hindi needs more words; the voice is per beat)
        return
    i = 0
    while i < len(beats):
        b = beats[i]
        hook_multi = i == 0 and (b.get("visual") or {}).get("type") == "hook" and \
            len([x for x in re.split(r"(?<=[.?!।])\s+", b.get("say", "").strip()) if x]) > 1
        if (len(b.get("say", "").split()) > 20 or hook_multi) and len(beats) < 8:
            if hook_multi:   # the hook is its first sentence only; the rest is held over the same picture
                sents = [x for x in re.split(r"(?<=[.?!।])\s+", b["say"].strip()) if x]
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
        # hook sprint 2026-12-17: the hook picture fills the stage (winners' subject filled the frame; ours was a
        # 600 px icon in an empty stage); a labelled hook keeps the old size so its label still fits
        size = (HOOK_SIZE if not v.get("label") else 540) if t == "hook" else 620 if v.get("closeup") and not v.get("namecard") else 480
        g["icon"] = v.get("icon")
        g["closeup"] = bool(v.get("closeup")) and not v.get("namecard")
        top = S["y"] + (30 if g["closeup"] else 60 if v.get("label") else (HOOK_TOP if t == "hook" else 110))
        big = t == "hook" and not v.get("label")
        g["box"] = {"x": (HOOK_CX if big else cx) - size / 2, "y": top, "w": size, "h": size}
        if t == "hook":
            ok = STRICT_MOTIONS.get(d.get("channel"), HOOK_MOTIONS)
            g["motion"] = v.get("motion") if v.get("motion") in ok else "pulse"
        if v.get("namecard"):   # no picture that could be wrong: the name itself, big, on a plate
            g["namecard"] = True
            nb = L.block(f"b{i}nc", v["namecard"].upper(), cx, top + size * 0.32, 800 if big else 720, 2,
                         range(150 if big else 120, 59, -6), fill="accent",
                         show=show, what=what + " name card")
            g["box"] = {"x": cx - 380, "y": top + size * 0.32 - 60, "w": 760, "h": round(nb - (top + size * 0.32) + 120, 1)}
        badge = None
        if t == "hook" and v.get("badge"):
            badge = teased_badge(v["badge"], d.get("beats") or [])
        if badge:   # frame 0 shows the most surprising number as a sticker on the picture
            if big:   # round 3: the number is the second focal point, ~2x, low on the picture, clear of the captions
                bs = fit(badge, 600, 1, range(156, 83, -6)) or (84, [badge])   # 600: still on frame at the zoom cut
                bw = tw(badge, bs[0]) + 70
                bh = bs[0] * 1.25
                g["badge"] = {"x": round(max(S["x"] + 14, min(TEXT_X1 - 14 - bw, HOOK_CX + 40 - bw / 2)), 1),
                              "y": round(S["y"] + S["h"] - 14 - bh, 1), "w": round(bw, 1), "h": round(bh, 1)}
                art = None if g.get("namecard") else art_box((d.get("icons") or {}).get(v.get("icon"), {}).get("shapes") or [])
                if art:   # the drawing moves up, so the badge sits under it and not on its face (mole-rat 2026-12-18)
                    low = g["box"]["y"] + art[3] * size / 200 - (g["badge"]["y"] - 20)          # how far it reaches into the badge
                    room = g["box"]["y"] + art[1] * size / 200 - (S["y"] + 30)                  # free height above it
                    g["box"]["y"] = round(g["box"]["y"] - max(0, min(low, room)), 1)
            else:
                bs = fit(badge, 360, 1, range(84, 47, -4)) or (48, [badge])
                bw = tw(badge, bs[0]) + 56
                g["badge"] = {"x": round(min(TEXT_X1 - 20 - bw, cx + size * 0.12), 1),
                              "y": round(top + size - (150 if v.get("label") else 70), 1), "w": round(bw, 1),   # clear of a label below
                              "h": round(bs[0] * 1.25, 1)}
            L.text(f"b{i}badge", badge, g["badge"]["x"] + bw / 2, g["badge"]["y"] + bs[0] * 0.95, bs[0], "ink", "middle", show=show)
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
        # a route ('Kufa to Makkah pilgrim road') runs through both countries: one filled country told half of it
        route = len(v["countries"]) > 1 and re.search(r"\b(to|from|between|across|through)\b", str(v.get("label") or ""), re.I)
        g.update(map_geometry(v["countries"], box, v.get("place"), bool(route)))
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
            sz = fit(p["label"], TEXT_X1 - (lx + 50 + ywid + 30) - 10, 1, range(44, 27, -2))
            if sz is None:
                sz2 = fit(p["label"], TEXT_X1 - (lx + 50) - 10, 1, range(40, 27, -2))
                if sz2 is None or n == 5 and step < 120:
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
    elif t == "scene":
        g.update({"kind": v["scene"], "phase": v["phase"], "variant": v.get("variant"), "watch": bool(v.get("watch")),
                  "hook": i == 0,
                  "ground": S["y"] + SCENE_GROUND, "h": SCENE_H, "xl": SCX - SCENE_DX, "xr": SCX + SCENE_DX})
    elif t == "ref":
        r = d.get("ref") or {}
        plan = ref_plan(r)
        if plan is None:
            L.errors.append(f"{what}: this reference is too long to show on one card; choose a shorter one")
            plan = (34, (30, wrap(r.get("arabic", ""), 30, 800)[:3]) if r.get("arabic") else None, 26, 24)
        hs, ar, es, rs = plan
        y = S["y"] + 40
        y = L.block(f"b{i}hd", r.get("header", ""), cx, y, 800, 1, (hs,), fill="accent", show=show, what=what + " header")
        if ar:
            s_, lines = ar
            y += 10
            for j, ln in enumerate(lines):
                y += s_ * REF_AR_LEAD
                L.text(f"b{i}ar{j}", ln, cx, y, s_, "text", "middle", show=show, arabic=True)
            y += 18
        y = L.block(f"b{i}q", f"\u201c{r.get('text', '')}\u201d", cx, y + 14, 800, 10, (es,), show=show, lead=REF_LEAD, what=what + " text")
        yb = L.block(f"b{i}ref", r.get("reference", ""), cx, y + 18, 800, 1, (rs,), fill="accent", show=show, what=what + " reference")
        bottom = round(yb + 46, 1)
        g["plate"] = {"x": S["x"] + 10, "y": S["y"] + 10, "w": TEXT_X1 - S["x"] - 10, "h": round(bottom - S["y"] - 10, 1)}
        room = S["y"] + S["h"] - 4 - bottom
        if room >= 190:   # the two people stay on screen under the card (A explaining, B listening)
            mh = min(330, room - 30)
            g["mini"] = {"ground": S["y"] + S["h"] - 14, "h": mh, "xl": SCX - 190, "xr": SCX + 190}
    elif t == "quote":
        y = S["y"] + 70
        q = d.get("quran") if v.get("quran") else None
        if q:
            r = fit(q["arabic"], 800, 3, range(64, 39, -4)) if q["arabic"] else (40, [])   # a hadith card is English only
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
        if v.get("scene"):   # manners: the two friends together under the card
            top = S["y"] + 90
        bot = L.block(f"b{i}tk", v["text"], cx, top, 760, 3, range(84, 47, -4), fill="text", show=(show[0], tail_to),
                      what=what + " text")
        if v.get("scene"):   # as big as the room under the card allows (plate bottom = bot + 60)
            mh = max(220, min(360, S["y"] + S["h"] - 14 - (bot + 60) - 150))
            g["mini"] = {"ground": S["y"] + S["h"] - 14, "h": mh, "xl": SCX - 190, "xr": SCX + 190}
        g["plate"] = {"x": S["x"] + 20, "y": round(top - 70, 1), "w": TEXT_X1 - S["x"] - 20, "h": round(bot - top + 130, 1)}
    return g


# ------------------------------------------------------------------ the spec the kit audio builder consumes
def load(did: str) -> dict:
    return json.loads((HERE / f"{did}.json").read_text())


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def make_spec(did: str) -> types.SimpleNamespace:
    d = load(did)
    cfg = channel_cfg(d["channel"])
    sp = types.SimpleNamespace()
    sp.ID = f"explain-{did}"
    sp.COMPOSITION = "Explain"
    sp.VOICE = cfg["voice"]["kokoro"]
    if cfg["voice"].get("engine") == "human":   # opt-in human-sounding narration (lab/kit/voice_human.py)
        sp.VOICE = f"human:{d['channel']}:{sp.VOICE}"
    if d.get("lang"):   # Hindi twin (lab/hindi/twin.py): same pictures, narration in the twin channel's voice
        sp.VOICE = f"human:{d['voice_channel']}:{cfg['voice']['kokoro']}"
    sp.SEED = did
    sp.FPS = FPS
    sp.SUBS = {}
    sp.CAP = CAP
    sp.data, sp.cfg = d, cfg
    sp.eb = sys.modules[__name__]
    paras = [{"id": f"b{i}", "text": b["say"].strip(), "speed": float(d.get("speed", VOICE_SPEED.get(cfg["voice"]["kokoro"], 1.08)))} for i, b in enumerate(d["beats"])]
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


def head_layout(L: Layout, d: dict, cfg: dict, N: int):
    """Hook title in the head plate (2 lines max) and the channel chip."""
    r = fit(d["hook_title"].upper(), HEAD["w"] - 80, 2, range(96, 55, -4))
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
        L.text("src", line[0], SRC["x"] + SRC["w"] / 2, SRC["y"] + 32, line[1], "muted", "middle", "src", (HOOK_CLEAR_F, N))
    chip = cfg["name"].upper()
    L.text("chip", chip, CHIP["x"] + 30, CHIP["y"] + 41, 32, "text", "start", "chip", (HOOK_CLEAR_F, N))
    return {**CHIP, "w": round(tw(chip, 32) + 30 + 26, 1), "from": HOOK_CLEAR_F}


def build_layout(d: dict, cfg: dict, beat_frames: list[tuple[int, int]], N: int) -> tuple[Layout, list[dict], dict]:
    L = Layout()
    chip = head_layout(L, d, cfg, N)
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
    split_long_beats(d)   # deterministic fixes first (in place), so a repair call is never spent on them
    tidy_visual_texts(d)
    cap_icon_reuse(d)
    for ic in (d.get("icons") or {}).values():
        if isinstance(ic, dict) and ic.get("shapes"):
            ic["shapes"] = drop_loose_outline(ic["shapes"])
    e = data_errors(d, bool(cfg.get("strict_sources")))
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


MIN_BEAT, MAX_SHIFT = 49, 12   # frames: every beat >= 1.6 s (a post-render check); a cut moves at most 0.4 s


def even_cuts(starts: list[int], N: int) -> list[int]:
    """Move beat cuts so every beat lasts >= MIN_BEAT frames, by at most MAX_SHIFT frames per cut, taking time only
    from a neighbour that stays >= MIN_BEAT (escapevelocity's 1.53 s hook beat failed after a full render)."""
    s = list(starts) + [N]
    n = len(starts)
    for i in range(n):
        need = MIN_BEAT - (s[i + 1] - s[i])
        if need <= 0:
            continue
        if i + 1 < n:   # trail into the next beat
            room = min(need, MAX_SHIFT - (s[i + 1] - starts[i + 1]), s[i + 2] - s[i + 1] - MIN_BEAT)
            if room > 0:
                s[i + 1] += room
                need -= room
        if need > 0 and i > 0:   # lead into the previous beat
            room = min(need, MAX_SHIFT - (starts[i] - s[i]), s[i] - s[i - 1] - MIN_BEAT)
            if room > 0:
                s[i] -= room
    return s[:n]


def schedule(sp, timings: list[dict]) -> dict:
    d, cfg = sp.data, sp.cfg
    f = lambda t: int(round(t * FPS))  # noqa: E731
    end_t = timings[-1]["words"][-1]["end"]
    N = f(end_t) + TAIL
    starts = [0] + [max(0, f(t["words"][0]["start"]) - 4) for t in timings[1:]]
    starts = even_cuts(starts, N)
    beat_frames = [(starts[i], starts[i + 1] if i + 1 < len(starts) else N) for i in range(len(starts))]
    L, parts, chip = build_layout(d, cfg, beat_frames, N)
    for i, cut in punch_frames(d["beats"], beat_frames).items():
        parts[i]["punch"] = cut
    accent = rgbhex(cfg["style"]["accent"])
    bg = rgbhex(cfg["style"]["bg"])
    icons = {k: {"shapes": v["shapes"]} for k, v in (d.get("icons") or {}).items()}
    props = {"frames": N, "seed": d["id"], "accent": accent, "accent2": d.get("accent2") or "#F5F7FA", "bg": bg,
             "chip": chip, "head": HEAD, "stage": STAGE, "texts": L.texts, "parts": parts, "icons": icons,
             "cap": {"y": CAP["y"], "size": CAP["size"], "gap": CAP["gap"]}, "mode": "video", "arabic": any(t["ar"] for t in L.texts),
             "theme": THEMES[CHANNEL_THEME.get(d["channel"], "flat")]}
    props["progress"] = {"y": 1500, "starts": [a for a, _ in beat_frames]}
    props["hookPop"] = HOOK_POP_F if beat_frames[0][1] > HOOK_POP_F + 8 else None
    props["hookBadgeFrom"] = HOOK_BADGE_F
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
    for p in parts:
        if p["type"] in ("bignum", "verdict"):
            cues.append({"t": T(p["from"] + 8), "kind": "hit", "level": -16.0})
        if p["type"] in ("compare", "scale"):
            cues.append({"t": T(p["from"] + 6), "kind": "sweep", "dur": 0.4})
        if p["type"] == "takeaway":
            cues.append({"t": T(p["from"] + 6), "kind": "chime"})
    hook = next(t for t in timings if t["id"] == "b0")
    checks = {"hook_end_s": round(hook["words"][-1]["end"], 2), "beats": len(parts),
              "speech_start_s": round(hook["words"][0]["start"], 3),
              "hook_words": len(hook["words"]) if hook.get("words") else 0,
              "beat_seconds": [round((b - a) / FPS, 2) for a, b in beat_frames], "layout_errors": L.errors}
    return {"props": props, "cues": cues, "frames": N, "checks": checks}


# ------------------------------------------------------------------ pre-render gate (zero-reject sprint 2026-12-17)
STATIC = ("hook", "icon", "bignum", "quote", "verdict")
TEXT_ONLY = ("bignum", "quote", "verdict")
STATIC_MAX_S, HOOK_MAX_S, TAKEAWAY_MAX_S = 3.0, 3.5, 5.0
# round 8 (2026-12-18): a drawn icon or a big number held over 2.9 s gets a hard close-up cut in its middle (punch_frames ->
# Explain.tsx), so no framing of it is on screen longer than about 2.6 s; 4 of 6 topics were lost on 3.2-5.1 s holds
PUNCH_MAX_S = {"icon": 5.2, "bignum": 4.2}
PUNCH_FROM_S = 2.9
QUOTE_MAX_S = 4.4   # a 14-word quote takes about 4 s to read, and a light runs along its rim (round 11 'amen' was lost at 4.1 s)


def punch_frames(beats: list[dict], beat_frames: list[tuple[int, int]]) -> dict[int, int]:
    """beat index -> frame of its close-up cut; a held second half (visual.variant) shares the cut of its beat."""
    out, i = {}, 0
    while i < len(beats):
        v, j = beats[i].get("visual") or {}, i
        while j + 1 < len(beats) and (beats[j + 1].get("visual") or {}).get("variant"):
            j += 1
        a, b = beat_frames[i][0], beat_frames[j][1]
        if v.get("type") in PUNCH_MAX_S and not v.get("namecard") and b - a > PUNCH_FROM_S * FPS:
            for k in range(i, j + 1):
                out[k] = (a + b) // 2
        i = j + 1
    return out
DIAGRAM = re.compile(r"cut-?away|cross[- ]section|diagram|inside view|interior|exploded|mechanism|internal|labell?ed parts", re.I)


def text_only(v: dict) -> bool:
    return (v.get("type") in TEXT_ONLY and not v.get("quran")) or (v.get("type") in ("hook", "icon") and bool(v.get("namecard")))


def hold_errors(beats: list[dict], seconds: list[float], margin: float = 0.0) -> list[str]:
    """One picture held too long reads as static (howitworksdrawn judged 70-72: 'one static window icon covers 5-14 s',
    ''504 km' sits static for 4 s'): a static picture (icon, name card, big number, quote, stamp) is on screen at most
    3.0 s, counting the held half of a split beat (visual.variant); the hook 3.5 s; the closing takeaway 5.0 s; never two
    text-only cards in a row. `seconds` are real schedule() timings in build (margin 0), word estimates in the beat check
    (a margin, so an estimate a little over does not cost the topic: the real timings decide before the render)."""
    errs = []
    i = 0
    while i < len(beats):
        v = beats[i].get("visual") or {}
        j, total = i, seconds[i]
        while j + 1 < len(beats) and (beats[j + 1].get("visual") or {}).get("variant"):
            j += 1
            total += seconds[j]
        t = v.get("type")
        if t == "takeaway":
            if total > TAKEAWAY_MAX_S + margin and not v.get("scene"):   # a manners takeaway keeps its people moving
                errs.append(f"beat {i + 1}: the closing takeaway card holds ~{total:.1f} s (max {TAKEAWAY_MAX_S:.0f} s): land the "
                            "payoff in the beat before it; the last beat says one short payoff line + the question")
        elif (t in STATIC or v.get("namecard")) and not v.get("quran") and t != "ref":
            lim = HOOK_MAX_S if t == "hook" else STATIC_MAX_S if v.get("namecard") else \
                QUOTE_MAX_S if t == "quote" else PUNCH_MAX_S.get(t, STATIC_MAX_S)
            if total > lim + 0.05 + margin:
                what = "name card" if v.get("namecard") else ("hook picture" if t == "hook" else t)
                errs.append(f"beat {i + 1}: one static {what} holds ~{total:.1f} s (max {lim:g} s): cut its narration to <= 8 "
                            "spoken words, or show it with a moving visual (compare, scale, map, timeline, people), or "
                            "split it into two beats with DIFFERENT visuals")
        i = j + 1
    for k in range(len(beats) - 1):
        a, c = beats[k].get("visual") or {}, beats[k + 1].get("visual") or {}
        if text_only(a) and text_only(c) and not c.get("variant"):
            errs.append(f"beats {k + 1}-{k + 2}: two text-only cards in a row ({a.get('type')}, {c.get('type')}); make one "
                        "of them a picture (icon, compare, scale, map, timeline, people)")
    return errs


def empty_parts(parts: list[dict]) -> list[str]:
    """Every beat must draw something in the picture zone (islamheritage failed 'picture zone never empty' at 0.84 %)."""
    bad = []
    for i, p in enumerate(parts):
        t = p.get("type")
        ok = {"hook": bool(p.get("icon") or p.get("namecard")), "icon": bool(p.get("icon") or p.get("namecard")),
              "compare": len(p.get("cols") or []) == 2, "scale": len(p.get("cols") or []) == 2,
              "map": bool(p.get("high") or p.get("land")), "timeline": len(p.get("dots") or []) >= 2,
              "people": bool(p.get("left") and p.get("right")), "verdict": bool(p.get("stamp"))}.get(t, True)
        if not ok:
            bad.append(f"beat {i + 1}: the {t} part draws nothing")
    return bad


def prerender_errors(d: dict, beat_seconds: list[float], parts: list[dict]) -> list[str]:
    """Checks that used to fail only after a full render, now on the real TTS timings before Remotion runs."""
    beats = d.get("beats") or []
    errs = [f"beat {i + 1} is on screen {s:.2f} s (< 1.6 s); merge its words into a neighbouring beat"
            for i, s in enumerate(beat_seconds) if s < 1.6]
    if len(beat_seconds) == len(beats):
        # hold_margin: set by daily.py only after two free rewrites left nothing but holds a few tenths over the limit
        # Hindi twins say each beat ~1.4x longer over the same pictures: allow 1.5 s more per hold
        errs += hold_errors(beats, beat_seconds, margin=1.5 if d.get("lang") else min(0.6, float(d.get("hold_margin") or 0)))
    return errs + empty_parts(parts)


def hook_timing_errors(st: dict, d: dict) -> list[str]:
    """First 1.5 s on the real TTS timings (hook sprint 2026-12-17): narration starts within 0.2 s, the hook question
    is <= 9 spoken words, and something on screen changes by 1.5 s (the hook pop, or beat 2 if it comes first)."""
    errs = []
    if st.get("speech_start_s", 0) > 0.2:
        errs.append(f"narration starts at {st['speech_start_s']:.2f} s (max 0.2 s): no silence or intro before the hook")
    first = re.split(r"(?<=[.?!।])\s+", ((d.get("beats") or [{}])[0].get("say") or "").strip())[0]
    if len(first.split()) > 9:
        errs.append(f"beat 1's hook question is {len(first.split())} words (max 8-9): cut it to a short question")
    bs = st.get("beat_seconds") or [0]
    v0 = (d.get("beats") or [{}])[0].get("visual") or {}
    # an acted scene (manners) moves from frame 0: its people walk, carry and turn (run 50256197581 was refused for it)
    if bs[0] > 1.5 and v0.get("type") != "scene" and not (HOOK_POP_F <= 45 and v0.get("type") == "hook"):
        errs.append("nothing changes on screen in the first 1.5 s: beat 1 must be the hook picture")
    return errs


def merge_short_beats(d: dict, beat_seconds: list[float]) -> bool:
    """In place: a middle beat still under 1.6 s after the cut shift gives its words to a neighbour (the previous beat
    unless that is the hook or would pass 24 words, else the next one) and is removed. True when anything changed."""
    beats = d["beats"]
    if len(beat_seconds) != len(beats) or len(beats) <= 4:
        return False
    for i in range(1, len(beats) - 1):
        if beat_seconds[i] >= 1.6 or (beats[i].get("visual") or {}).get("variant"):
            continue
        prev, nxt = beats[i - 1], beats[i + 1]
        if i - 1 > 0 and len((prev["say"] + " " + beats[i]["say"]).split()) <= 24:
            prev["say"] = prev["say"].rstrip() + " " + beats[i]["say"].strip()
        else:
            nxt["say"] = beats[i]["say"].strip() + " " + nxt["say"].lstrip()
        del beats[i]
        return True
    return False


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


def main():
    did, cmd, *rest = sys.argv[1:]
    sp = make_spec(did)
    out = LAB / "out" / sp.ID
    out.mkdir(parents=True, exist_ok=True)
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
        # growth round 2026-12-17: stayed (not swiped at once) >= 0.40 passed YouTube's first test 74% of the time,
        # < 0.40 13%: the spoken hook is done by ~2.7 s (was 3.9), the hook sentence alone is sped up (max 1.3x)
        if st["hook_end_s"] > 2.9 and not sp.data.get("lang"):   # speed/re-voice tricks are Kokoro-only
            h0 = sp.paragraphs()[0]
            h0["speed"] = round(min(1.3, h0["speed"] * st["hook_end_s"] / 2.7), 3)
            st = kit.build_audio(sp, out)
        for _ in range(0 if sp.data.get("lang") else 2):
            paras = sp.paragraphs()
            body = paras[1:] or paras
            fast = st["wpm_all"] > 194   # production 47365574296: af_aoede at 1.2 spoke 202 wpm; 47670690131: 214.9
            cap_s, aim_s = (38, 36) if sp.data.get("format") == "manners" else (30, 28)
            slow = not fast and (st["wpm_all"] < 160 or st["seconds"] > cap_s)
            if not (slow or fast) or (slow and body[0]["speed"] >= 1.35):
                break
            k = 178 / max(st["wpm_all"], 1) if fast else max(178 / max(st["wpm_all"], 1), st["seconds"] / aim_s)
            for p in body:   # the hook keeps its own speed (set above for the 4 s hook rule)
                p["speed"] = round(min(1.35, p["speed"] * k), 3)
            print(f"re-voicing at speed {sp.paragraphs()[0]['speed']} (wpm {st['wpm_all']}, {st['seconds']} s)", flush=True)
            st = kit.build_audio(sp, out)
        if merge_short_beats(sp.data, st["beat_seconds"]):   # rare: a beat still under 1.6 s after the cut shift
            paras = sp.paragraphs()
            keep = {p["id"]: p["speed"] for p in paras}
            paras[:] = [{"id": f"b{i}", "text": b["say"].strip(), "speed": keep.get(f"b{i}", paras[-1]["speed"])}
                        for i, b in enumerate(sp.data["beats"])]
            (HERE / f"{did}.json").write_text(json.dumps(sp.data, indent=1, ensure_ascii=False))
            print("merged a beat under 1.6 s into its neighbour", flush=True)
            st = kit.build_audio(sp, out)
        props = json.loads((out / "props.json").read_text())
        pre = prerender_errors(sp.data, st["beat_seconds"], props["parts"]) + ([] if sp.data.get("lang") else hook_timing_errors(st, sp.data))
        (out / "prerender.json").write_text(json.dumps({"errors": pre, "beat_seconds": st["beat_seconds"]}, indent=1))
        if pre and cmd == "all":
            raise SystemExit("prerender: " + " | ".join(pre[:6]))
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
