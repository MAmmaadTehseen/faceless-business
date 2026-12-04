"""lab/explain/humanize.py: caption and script hygiene from instagram-agent-skill (MIT, vendor/ig/LICENSE).

fix(text)            deterministic, free: delete invisible characters, typography (em dash -> comma, curly quotes ->
                     straight...), replace stock 'slop' words/phrases with the plain ones from vendor/ig/slop.json.
structure_errors(t)  sentence patterns that cannot be fixed by replacement ("It's not just X, it's Y"): sent back to
                     the model as errors.
hook_formulas()      the 26 hook formulas (vendor/ig/hooks.json), minus the first-person ones that would be untrue for a
                     faceless explainer channel.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

V = Path(__file__).resolve().parent / "vendor" / "ig"
PERSONAL = {"Cost Confession", "The Receipt", "The Flop Record", "Someone Else's Result", "The Steal", "Insider Leak",
            "Permission", "The Callout"}   # need a real person's own story or results: not true for this channel


@lru_cache(maxsize=1)
def _slop() -> dict:
    return json.loads((V / "slop.json").read_text())


def _case(src: str, rep: str) -> str:
    return rep[:1].upper() + rep[1:] if src[:1].isupper() else rep


def fix(text: str) -> str:
    if not isinstance(text, str) or not text:
        return text
    s = _slop()
    for c in s["invisible"]:   # "U+200B" or a range "U+E0000-U+E007F"
        ends = [int(x.strip()[2:], 16) for x in c["cp"].split("-")]
        lo, hi = ends[0], ends[-1]
        text = "".join(ch for ch in text if not lo <= ord(ch) <= hi)
    for t in s["typographic"]:
        text = text.replace(t["from"], t["to"])
    text = re.sub(r"\s+,", ",", text)
    text = re.sub(r",\s*,", ",", text)
    for w in sorted(s["phrases"] + s["words"], key=lambda x: -len(x["find"])):
        pat = re.compile(rf"\b{re.escape(w['find'])}\b", re.I)
        text = pat.sub(lambda m: _case(m.group(0), w["replace"]), text)
    return re.sub(r"  +", " ", text).strip()


def structure_errors(text: str) -> list[str]:
    out = []
    for st in _slop()["structures"]:
        if re.search(st["regex"], text or ""):   # each pattern carries its own flags; caps rules must stay case-sensitive
            out.append(f"stock AI phrasing {st['name']}: {st['fix']}")
    return out


@lru_cache(maxsize=1)
def hook_formulas() -> list[dict]:
    return [h for h in json.loads((V / "hooks.json").read_text())["hooks"] if h["name"] not in PERSONAL]


def clean_data(d: dict) -> None:
    """In place: fix() every text a viewer reads or hears (title, description, headline, narration, labels)."""
    for k in ("title", "description", "hook_title"):
        if d.get(k):
            d[k] = fix(d[k])
    for b in d.get("beats") or []:
        b["say"] = fix(b.get("say", ""))
        v = b.get("visual") or {}
        for k in ("label", "claim", "text", "unit"):
            if isinstance(v.get(k), str):
                v[k] = fix(v[k])
