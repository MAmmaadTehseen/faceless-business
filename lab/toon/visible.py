"""lab/toon/visible.py: can the viewer SEE who is talking? (cartoon quality sprint 2026-12-16)

The Claude final judge turned down most cartoon episodes for "the speaker is not on screen" (lab_skips 2026-12-14..16:
seven of eighteen). This reads the directed props (no render, no model) and measures, for every character line, the
share of its frames where the speaker's head is inside the picture and not covered by a card, a cutaway, a name card
of someone else or another character's solo cut-in. build.checks_step turns it into the automatic check
`speakers_visible`, so an episode that would lose the paid verdict is repaired for free first.
"""
from __future__ import annotations

import math

HEAD_R = {"kid": 0.19, "adult": 0.128, "dog": 0.2, "cat": 0.19}
FACE = {"dog": (1.4, 0.0), "cat": (1.3, 0.15), "kid": (1.25, 0.0), "adult": (1.2, 0.0)}   # director.FACE
MIN_SHARE = 0.75     # of a line's frames; the judge's sheet samples the middle of every line


def head(pr: dict, i: str, f: int) -> tuple[float, float, float]:
    """the same head point the director frames (director.direct.head)"""
    c = next(x for x in pr["cast"] if x["id"] == i)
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


def hidden_by(pr: dict, who: str, f: int) -> str | None:
    """what covers the speaker in frame f, or None"""
    for o in pr.get("ov") or []:
        if o["f0"] <= f < o["f1"]:
            if o["k"] in ("cut", "card"):
                return o["k"]
            if o["k"] == "name" and o.get("who") != who:
                return "name card"
    bg = [b for b in pr.get("bgs") or [] if b["f0"] <= f < b["f1"]]
    if bg and (bg[-1].get("bare") or bg[-1]["who"] != who):
        return "solo cut-in"
    return None


def report(pr: dict, cam: dict, VW: int, VH: int) -> list[dict]:
    """one row per character line: speaker, start time, share of frames seen, the main reason when not seen"""
    rows = []
    ids = {c["id"] for c in pr["cast"]}
    for x in pr["fx"]:
        if x["k"] != "say" or x.get("a") not in ids:
            continue
        who, f0, f1 = x["a"], max(0, x["f0"]), min(pr["frames"], x["f1"])
        if f1 - f0 < 6:
            continue
        seen, why = 0, {}
        for f in range(f0, f1):
            cover = hidden_by(pr, who, f)
            if cover is None:
                hx, hy, R = head(pr, who, f)
                z = cam["z"][f]
                sx, sy = VW / 2 + (hx - cam["x"][f]) * z, VH / 2 + (hy - cam["y"][f]) * z
                r = R * z * 0.6            # most of the face, not all of it
                if r <= sx <= VW - r and r <= sy <= VH - r:
                    seen += 1
                    continue
                cover = "out of frame"
            why[cover] = why.get(cover, 0) + 1
        rows.append({"who": who, "t": round(f0 / 30, 1), "line": str(x.get("text") or x.get("line") or "")[:40],
                     "share": round(seen / (f1 - f0), 2), "why": max(why, key=why.get) if why else ""})
    return rows


def failures(rows: list[dict]) -> list[str]:
    return [f"{r['who']} at {r['t']}s ({r['line']!r}) is visible for only {int(r['share'] * 100)}% of the line: {r['why']}"
            for r in rows if r["share"] < MIN_SHARE]


def _inside(sx: float, sy: float, r: float, VW: int, VH: int) -> float:
    """share of a head's box that is inside the picture (0..1)"""
    fx = max(0.0, min(sx + r, VW) - max(sx - r, 0)) / (2 * r)
    fy = max(0.0, min(sy + r, VH) - max(sy - r, 0)) / (2 * r)
    return fx * fy


def frame_audit(pr: dict, cam: dict, VW: int, VH: int) -> dict:
    """Frame by frame, what a viewer sees as a broken picture (judge 2026-12-16: faces cut by the frame edge, a solo
    cut-in with nobody in it). half: a face between 15% and 85% inside the picture (big enough to notice);
    empty: a solo cut-in whose character is mostly outside. Returns the share of frames and the worst moments."""
    N, ids = pr["frames"], [c["id"] for c in pr["cast"]]
    half, empty, bad = 0, 0, []
    for f in range(N):
        if any(o["f0"] <= f < o["f1"] and o["k"] in ("cut", "card", "name") for o in pr.get("ov") or []):
            continue
        bg = [b for b in pr.get("bgs") or [] if b["f0"] <= f < b["f1"]]
        drawn = ([] if bg[-1].get("bare") else [bg[-1]["who"]]) if bg else ids
        z = cam["z"][f]
        cut = []
        for i in drawn:
            if i not in pr["A"]:
                continue
            hx, hy, R = head(pr, i, f)
            sx, sy, r = VW / 2 + (hx - cam["x"][f]) * z, VH / 2 + (hy - cam["y"][f]) * z, R * z
            q = _inside(sx, sy, r, VW, VH)
            if bg and i == drawn[0] and q < 0.6:
                empty += 1
                cut.append(f"{i} missing from own cut-in")
            elif r > VW * 0.05 and 0.15 < q < 0.85:
                cut.append(f"{i} face {int(q * 100)}% in")
        if cut:
            half += 1
            bad.append((round(f / 30, 1), cut))
    worst, last = [], -9.0
    for t, c in bad:
        if t - last >= 1.0:
            worst.append(f"{t}s: " + ", ".join(c))
            last = t
    return {"half_share": round(half / N, 3), "empty_frames": empty, "moments": worst}
