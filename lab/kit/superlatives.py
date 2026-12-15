"""lab/kit/superlatives.py: records go stale (2026-12-13).

Two real misses: "Saturn V is the most powerful rocket NASA ever flew" (SLS passed it in 2022) and "Apollo 13 still
holds the distance record" (Artemis II passed it on 6 April 2026, 406,771 km). Rule: a superlative or record claim
carries its date ("in 2018", "as of 2026") in the same sentence, or the input lists it in `checked_claims` with a
source and the day it was checked, or it is dropped. Pure text check, no model call.
"""
from __future__ import annotations

import datetime as dt
import re

RULE = ("RECORDS GO STALE: a superlative or record claim (largest, farthest, fastest, most powerful, first, only, never "
        "beaten, still the record) is correct only if it is still true TODAY ({today}). Known misses: 'Saturn V is the most "
        "powerful rocket NASA ever flew' (SLS passed it in 2022); 'Apollo 13 holds the human distance record' (Artemis II "
        "passed it on 6 April 2026 with 406,771 km). If the claim gives no date ('as of <year>', 'in <year>') or you cannot "
        "be sure it still holds, it is NOT correct.")

_SUP = re.compile(
    r"\b(?:the|world's|earth's|nature's|history's|its|humanity's|nasa's|\w+'s)\s+(?:\w+[- ]){0,2}?"
    r"(?:(?:[a-z]+(?:est))|most\s+\w+|least\s+\w+)\b"
    r"|\b(?:record|records|record-breaking|unbeaten|unmatched|never been (?:beaten|matched|broken)|"
    r"than any(?:thing| other)?|more than any|ever (?:flown|built|made|recorded|measured|found|flew|travelled|traveled))\b"
    r"|\bstill (?:the|holds|unbeaten|stands)\b"
    r"|\b(?:largest|biggest|tallest|farthest|furthest|fastest|strongest|heaviest|longest|oldest|smallest|deepest|hottest|"
    r"coldest|loudest|brightest|highest|richest|deadliest|most powerful)\b", re.I)
_NOT = re.compile(r"\b(?:at (?:last|least|most|first|rest)|the (?:rest|west|east|forest|harvest|chest|interest|guest|nest|test|"
                  r"past|crest|finest)|its (?:chest|nest|crest|interest))\b", re.I)
_DATE = re.compile(r"\b(?:1[0-9]{3}|20[0-9]{2})\b|\bas of\b", re.I)


def today() -> str:
    return dt.datetime.now(dt.timezone.utc).date().isoformat()


def rule() -> str:
    return RULE.format(today=today())


def undated(sentences: list[str], checked: list[dict] | None = None) -> list[str]:
    """Sentences with a superlative/record and no date, unless covered by a `checked_claims` entry
    {"phrase": text that appears in the sentence, "source": url, "checked": "YYYY-MM-DD" (at most 90 days old)}."""
    ok = []
    for c in checked or []:
        try:
            age = (dt.date.fromisoformat(today()) - dt.date.fromisoformat(c.get("checked", ""))).days
        except ValueError:
            continue
        if c.get("phrase") and str(c.get("source", "")).startswith("http") and 0 <= age <= 90:
            ok.append(c["phrase"].lower())
    bad = []
    for s in sentences:
        t = _NOT.sub(" ", s)
        if _SUP.search(t) and not _DATE.search(s) and not any(p in s.lower() for p in ok):
            bad.append(s)
    return bad


# Absolute words (golive run 49475646412: "Why do ballpoint pens never leak?" from a fact that says the pen "does not
# leak while it lies unused"). An absolute may only be said when a checked fact uses the same word.
_ABS = re.compile(r"\b(never|always|nobody|no one|everyone|everybody|impossible|forever)\b", re.I)


def absolutes(sentences: list[str], facts_text: str) -> list[tuple[str, str]]:
    """(sentence, word) for every absolute word that no checked fact uses. Pure text check, no model call."""
    have = {m.group(1).lower() for m in _ABS.finditer(facts_text or "")}
    return [(s, m.group(1)) for s in sentences for m in _ABS.finditer(s) if m.group(1).lower() not in have]


# "Hama's norias still turn" (run 49498702505) was in no checked fact, and news says they stopped for years.
# A claim about the present needs a checked fact that makes it.
_NOW = re.compile(r"\b(still|today|to this day|nowadays|currently)\b", re.I)


def present_claims(sentences: list[str], facts_text: str) -> list[tuple[str, str]]:
    """(sentence, word) for every 'still/today/currently' that no checked fact uses. Pure text check."""
    have = {m.group(1).lower() for m in _NOW.finditer(facts_text or "")}
    return [(s, m.group(1)) for s in sentences for m in _NOW.finditer(s) if m.group(1).lower() not in have]
