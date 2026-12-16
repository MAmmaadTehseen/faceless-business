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
    drop = abs(math.sin(r)) * c["h"] * 0.3
    return (t["x"][f] + x * math.cos(r) - y * math.sin(r), t["y"][f] - c["h"] / 2 + drop + x * math.sin(r) + y * math.cos(r),
            c["h"] * HEAD_R.get(c["rig"], 0.18))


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
