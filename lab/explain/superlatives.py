"""lab/explain/superlatives.py: records and superlatives go stale (owner rule, 2026-12-13).

"The most powerful rocket NASA ever flew" (Saturn V) stopped being true in 2022, and "still the distance record"
(Apollo 13) on 6 April 2026. So a sentence with a superlative or a record claim must carry its date ("as of 2026",
"in 1968") or lose the claim. RULE goes into the fact prompts; undated() is the code check. "First" is settled history
and is allowed; "most of", "at least" and the like are not superlatives.
"""
from __future__ import annotations

import re

RULE = ("Records and superlatives (most powerful, farthest, largest, fastest, tallest, oldest, 'still the record', 'ever') go stale: "
        "only state one if it is true TODAY according to a current source, and then put its date in the same sentence "
        "('as of 2026', 'in 1968'); otherwise drop the superlative and state the plain figure. Two real mistakes: 'Saturn V is the "
        "most powerful rocket NASA ever flew' (SLS passed it in 2022) and 'Apollo 13 still holds the distance record' (Artemis II "
        "passed it on 6 April 2026).")
_EST = ("large|big|great|high|tall|long|deep|old|young|fast|slow|heavi|light|small|tini|rich|poor|hot|cold|strong|weak|bright|dark|near|close|"
        "wide|dens|dri|wett|loud|busi|safe|deadli|rar|short|thick|thin|hard|soft|clean|dirti|new|earli|late")
SUPER = re.compile(
    rf"\b(?:{_EST})(?:e?st)\b|\b(?:biggest|hottest|wettest|thinnest|farthest|furthest|best|worst)\b"
    r"|\b(?:most|least)\s+(?!of\b|people\b|likely\b|days\b|of\s)(?:[a-z-]+ly\s+)?[a-z-]{4,}\b"
    r"|\b(?:world|all-time|distance|speed|current|the|a|holds?|set|broke) record\b|\brecord[- ](?:holder|breaking|high|low)\b|\bstill holds?\b"
    r"|\b(?:ever (?:built|flown|flew|made|recorded|launched|found|seen|measured))\b|\bunmatched\b|\bunbeaten\b", re.I)
# fixed phrases that use a superlative form without claiming a record
FINE = re.compile(r"\bat (?:least|most|best|worst)\b|\b(?:most|least) (?:of|people)\b|\b(?:latest|best[- ]known|nearest (?:whole|hundred|thousand)|near(?:est)? to)\b|\brest\b", re.I)
DATED = re.compile(r"\b(?:1[0-9]|20)\d\d\b|\bas of\b", re.I)


def undated(text: str) -> list[str]:
    """Superlative or record words in sentences that carry no date."""
    bad = []
    for s in re.split(r"(?<=[.!?])\s+", text or ""):
        if DATED.search(s):
            continue
        bad += [m.group(0) for m in SUPER.finditer(FINE.sub(" ", s))]
    return bad


def errors(d: dict) -> list[str]:
    """Data-file check: every spoken beat plus title, hook title and description."""
    out = []
    for i, b in enumerate(d.get("beats") or []):
        out += [f"beat {i + 1} says {w!r} without a date: records go stale; add 'as of <year>' from a current fact, or drop it" for w in undated(b.get("say", ""))]
    for k in ("title", "hook_title", "description"):
        out += [f"{k} says {w!r} without a date: drop the superlative or date it" for w in undated(d.get(k, ""))]
    return out
