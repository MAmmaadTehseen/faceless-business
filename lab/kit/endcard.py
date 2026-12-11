"""lab/kit/endcard.py: the ~2 s end card every lab Short closes on (owner 2026-12-06).

Logo, "FOLLOW • SUBSCRIBE • COMMENT", one short question for the comments (<= 8 words) and the channel's three
platform marks with handles (YouTube @handle, Instagram handle, Facebook Page name; a platform the channel is not on
is left out). Layout is measured here with the real font; motion/src/lab/kit/endcard.tsx only draws it.
Card box: x 70-890, y 540-1250 (clear of the head plate, the captions band and the Shorts buttons on the right).
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CFG = REPO / "lab/assets/endcard.json"
FONT = REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf"
BOX = {"x": 70, "y": 540, "w": 820, "h": 710}
SECONDS = 2.0
# Growth sprint A (2026-12-11): the full ~2 s card broke the loop (end retention 3-20% on explain Shorts). Shorts now
# close on a compact card (no logo, no handles: the follow line + the comment question) for at most 0.5 s, so the
# last line runs straight back into the first. layout(..., compact=True).
COMPACT_SECONDS = 0.5
# a slim banner over the top chip (text zone, never over a picture: sample run 48700041957's judge blocked a compact
# card that sat on the chant picture); the comment question is shown only when the box is tall enough for it
COMPACT_BOX = {"x": 56, "y": 96, "w": 968, "h": 96}          # explain: over the channel chip, above the head plate
CHANT_COMPACT_BOX = {"x": 140, "y": 110, "w": 800, "h": 100}  # chant: over the series chip, above the word card


@lru_cache(maxsize=None)
def _font(size: int):
    from PIL import ImageFont
    return ImageFont.truetype(str(FONT), size)


def tw(t: str, size: int) -> float:
    return _font(size).getlength(t)


def ink(t: str, x: float, y: float, size: int, anchor: str) -> dict:
    l, top, r, b = _font(size).getbbox(t, anchor="ls")
    w = _font(size).getlength(t)
    x0 = x - (w / 2 if anchor == "middle" else 0)
    return {"x": x0 + l, "y": y + top, "w": r - l, "h": b - top}


def _fit(t: str, width: float, sizes) -> int | None:
    return next((s for s in sizes if tw(t, s) <= width), None)


def _wrap2(t: str, width: float, sizes) -> tuple[int, list[str]] | None:
    for s in sizes:
        words, lines, cur = t.split(), [], ""
        for w in words:
            nxt = (cur + " " + w).strip()
            if tw(nxt, s) <= width or not cur:
                cur = nxt
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
        if len(lines) <= 2 and all(tw(x, s) <= width for x in lines):
            return s, lines
    return None


def question_ok(q: str) -> bool:
    return bool(q) and len(q.split()) <= 8 and q.strip().endswith("?")


CHANT_BOX = {"x": 70, "y": 808, "w": 820, "h": 700}   # chant: under the roundup list (judge: the card hid 'chuva'/'مطر')


def _check_inside(texts: list[dict], BOX: dict) -> None:
    for t in texts:   # every text inside the card with a margin, no two touching
        b = ink(t["t"], t["x"], t["y"], t["size"], t["anchor"])
        if not (b["x"] >= BOX["x"] + 12 and b["x"] + b["w"] <= BOX["x"] + BOX["w"] - 12 and
                b["y"] >= BOX["y"] + 12 and b["y"] + b["h"] <= BOX["y"] + BOX["h"] - 12):
            raise ValueError(f"end card text {t['t']!r} outside the card")


def compact_layout(key: str, question: str, start: int, end: int, box: dict | None = None, line: str = "") -> dict:
    """The short closing card: 'FOLLOW • SUBSCRIBE • COMMENT' and the comment question on one small plate, no logo,
    no handles, all text visible from its first frame (it is on screen for at most COMPACT_SECONDS)."""
    c = json.loads(CFG.read_text())[key]
    B = box or COMPACT_BOX
    cx = B["x"] + B["w"] / 2
    texts = []
    head = "FOLLOW • SUBSCRIBE • COMMENT"
    hs = _fit(head, B["w"] - 80, range(52, 31, -2))
    if hs is None:
        raise ValueError("end card headline does not fit")
    banner = B["h"] < 200
    texts.append({"id": "ec_head", "t": head, "x": round(cx, 1),
                  "y": round(B["y"] + B["h"] / 2 + hs * 0.36 if banner else B["y"] + 30 + hs, 1), "size": hs,
                  "fill": "text", "anchor": "middle", "from": start})
    q = (question or "").strip()
    if line.strip() and not banner:   # aishift Instagram copy: 'Comment WATCH for the link' instead of the question
        r = _wrap2(line.strip(), B["w"] - 100, range(46, 29, -2))
        if r is None:
            raise ValueError(f"end card line {line!r} does not fit")
        qs, lines = r
        y0 = B["y"] + 30 + hs + 24
        for i, ln in enumerate(lines):
            texts.append({"id": f"ec_q{i}", "t": ln, "x": round(cx, 1), "y": round(y0 + qs + i * qs * 1.15, 1), "size": qs,
                          "fill": "accent", "anchor": "middle", "from": start})
    elif question_ok(q) and not banner:
        r = _wrap2(f"“{q}”", B["w"] - 100, range(46, 29, -2))
        if r is None:
            raise ValueError(f"end card question {q!r} does not fit")
        qs, lines = r
        y0 = B["y"] + 30 + hs + 24
        for i, ln in enumerate(lines):
            texts.append({"id": f"ec_q{i}", "t": ln, "x": round(cx, 1), "y": round(y0 + qs + i * qs * 1.15, 1), "size": qs,
                          "fill": "accent", "anchor": "middle", "from": start})
    _check_inside(texts, B)
    return {"from": start, "to": end, "box": B, "logo": None, "texts": texts, "marks": [], "accent": c["accent"],
            "compact": True}


def layout(key: str, question: str, start: int, end: int, box: dict | None = None, compact: bool = False, line: str = "") -> dict:
    """Props for the end card shown on frames [start, end). Raises ValueError when something cannot fit.
    line: a plain call-to-action shown instead of the question, without quote marks (aishift Instagram copy:
    'Comment WATCH for the link')."""
    if compact:
        return compact_layout(key, question, start, end, box, line=line)
    c = json.loads(CFG.read_text())[key]
    BOX = box or globals()["BOX"]
    cx = BOX["x"] + BOX["w"] / 2
    texts = []

    def add(tid, t, x, y, size, fill, anchor="middle", delay=0):
        texts.append({"id": tid, "t": t, "x": round(x, 1), "y": round(y, 1), "size": size, "fill": fill, "anchor": anchor,
                      "from": start + delay})
    head = "FOLLOW • SUBSCRIBE • COMMENT"
    hs = _fit(head, BOX["w"] - 80, range(56, 31, -2))
    if hs is None:
        raise ValueError("end card headline does not fit")
    add("ec_head", head, cx, BOX["y"] + 270, hs, "text", delay=2)
    q = (question or "").strip()
    if line.strip():
        r = _wrap2(line.strip(), BOX["w"] - 100, range(50, 33, -2))
        if r is None:
            raise ValueError(f"end card line {line!r} does not fit")
        qs, lines = r
        for i, ln in enumerate(lines):
            add(f"ec_q{i}", ln, cx, BOX["y"] + 345 + i * qs * 1.15, qs, "accent", delay=5)
    elif question_ok(q):
        r = _wrap2(f"“{q}”", BOX["w"] - 100, range(50, 33, -2))
        if r is None:
            raise ValueError(f"end card question {q!r} does not fit")
        qs, lines = r
        for i, ln in enumerate(lines):
            add(f"ec_q{i}", ln, cx, BOX["y"] + 345 + i * qs * 1.15, qs, "accent", delay=5)
    rows = [("youtube", c["youtube"]), ("instagram", c.get("instagram")), ("facebook", c.get("facebook"))]
    rows = [(k, v) for k, v in rows if v]
    marks = []
    y0 = BOX["y"] + 470
    for i, (kind, handle) in enumerate(rows):
        y = y0 + i * 66
        s = _fit(handle, BOX["w"] - 200, range(44, 27, -2))
        if s is None:
            raise ValueError(f"end card handle {handle!r} does not fit")
        marks.append({"kind": kind, "x": BOX["x"] + 120, "y": y - 32, "s": 44, "from": start + 8 + 3 * i})
        add(f"ec_r{i}", handle, BOX["x"] + 180, y, s, "text", "start", delay=8 + 3 * i)
    hub = "Read more: hub.ammaad.online"
    add("ec_hub", hub, cx, y0 + len(rows) * 66 + 10, _fit(hub, BOX["w"] - 120, range(34, 25, -2)) or 26, "muted", delay=8 + 3 * len(rows))
    _check_inside(texts, BOX)
    return {"from": start, "to": end, "box": BOX, "logo": {"src": c["logo"], "cx": cx, "cy": BOX["y"] + 130, "r": 92},
            "texts": texts, "marks": marks, "accent": c["accent"]}


def default_question(key: str, word: str = "") -> str:
    """Deterministic comment question when the model gave none (chant: per word)."""
    if key == "tentongues":
        return "Which one sounds closest to yours?"
    return "What should we explain next?"


def clean_question(q: str) -> str:
    q = re.sub(r"\s+", " ", (q or "").strip().strip('"“”'))
    return q if question_ok(q) else ""


def install_assets() -> None:
    """Channel logos into motion/public/brand (served by staticFile)."""
    import shutil
    dst = REPO / "motion/public/brand"
    dst.mkdir(parents=True, exist_ok=True)
    for f in (REPO / "lab/assets/brand").glob("*.png"):
        shutil.copyfile(f, dst / f.name)
