"""Sprint 3 item 3: every video ends with one spoken follow/subscribe line.

The line is the LAST thing spoken, after the answer, never cut off, shown in captions, varied
deterministically per video and channel, and never the same line on two channels. The file is
cross-posted as a Reel, so the wording says "Follow or subscribe" (item 3's rule). It is added in
code after script generation when the model omits it, duplicates are stripped, it counts in the
word limits, and it applies to daily Shorts, child Shorts, long videos and every Ten Tongues
Short. A matching 1-2 s branded end card (item 3, render side) plays after the last word.

No model calls: the lines live here, per channel, deterministic by (channel, content id).

Sprint 4 (C): no money/false-promise wording ("the AI news that pays", "before the markets
move", "the mission nobody covers", "before your next job hunt", "one work shift a week" are
gone) and no exact cadence promises unless schedule-true. `has_cta` matches a follow/subscribe
APPEAL sentence only ("the jobs that follow" is not one), and the word-limit trim drops WHOLE
sentences instead of cutting the narration mid-sentence.
"""
from __future__ import annotations

import hashlib
import re

# "Follow or subscribe" wording: the same file is cross-posted as a Reel (item 3).
# 4-9 words for Shorts; one sentence for long videos. Every line names a general reason that
# is true of the channel (what it covers), never money, never urgency, never a cadence the
# schedule does not guarantee verbatim.
SHORT_LINES = {
    "futurework": [
        "Follow or subscribe for the future of work.",
        "Follow or subscribe for what AI changes next.",
        "Follow or subscribe for the next big shift.",
    ],
    "tradewinds": [
        "Follow or subscribe for one trade story daily.",
        "Follow or subscribe for the story under the map.",
        "Follow or subscribe for the next shift explained.",
    ],
    "escapevelocity": [
        "Follow or subscribe for one space discovery a day.",
        "Follow or subscribe for the next mission explained.",
        "Follow or subscribe for daily space science.",
    ],
    "tentongues": [
        "Follow or subscribe for one new word daily.",
        "Follow or subscribe and learn ten languages.",
        "Follow or subscribe for tomorrow's word.",
    ],
    # channels without their own list draw from this generic pool; entries are unique to it
    "generic": [
        "Follow or subscribe for tomorrow's story.",
        "Follow or subscribe for one discovery a day.",
        "Follow or subscribe and keep learning.",
    ],
}

# Long videos: one sentence, same follow-or-subscribe rule.
LONG_LINES = {
    "futurework": [
        "Follow or subscribe so your next career move is an informed one.",
        "Follow or subscribe for how work keeps changing.",
    ],
    "tradewinds": [
        "Follow or subscribe so the next global shift never surprises you.",
        "Follow or subscribe and read the world one story at a time.",
    ],
    "escapevelocity": [
        "Follow or subscribe so you never miss the next mission.",
        "Follow or subscribe and watch the frontier open.",
    ],
    "tentongues": [
        "Follow or subscribe and learn one word in ten languages every day.",
        "Follow or subscribe so tomorrow's word lands in your feed.",
    ],
    "generic": [
        "Follow or subscribe so the next story finds you.",
        "Follow or subscribe and keep the whole story coming.",
    ],
}

_CTA = re.compile(r"\b(follow|subscribe)\b", re.I)
_MAX_SHORT_WORDS = 9  # item 3: Shorts 4-9 words


def _pick(lines: list[str], channel: str, content_id: str) -> str:
    """Deterministic per (channel, content id): the same video always gets the same line, and
    consecutive videos rotate through the list."""
    digest = hashlib.sha256(f"{channel}/{content_id}".encode("utf-8")).hexdigest()
    return lines[int(digest[:8], 16) % len(lines)]


def cta_line(channel_key: str, content_id: str, *, long: bool = False) -> str:
    """The spoken follow/subscribe line for this video (channel-specific, never shared)."""
    table = LONG_LINES if long else SHORT_LINES
    lines = table.get(channel_key) or table["generic"]
    line = _pick(lines, channel_key, content_id or "")
    if not long:
        while len(line.split()) > _MAX_SHORT_WORDS and lines:
            lines = [l for l in lines if l != line] or [line]
            line = _pick(lines, channel_key, content_id or "") if len(lines) > 1 else lines[0]
    return line


def is_appeal(sentence: str) -> bool:
    """True when a sentence is a follow/subscribe APPEAL: it asks the viewer to act (the verb
    is imperative - at the head of the sentence or after please/and/so/then) rather than
    merely containing the word. "Subscribe for more space stories." yes; "The jobs that follow
    will surprise you." no; "Our subscribers grew this week." no."""
    s = str(sentence or "").strip()
    if not _CTA.search(s):
        return False
    words = [w.strip(".,!?;:()'\"").lower() for w in s.split()[:6]]
    if not words:
        return False
    if words[0] in ("follow", "subscribe", "please", "and", "also", "then", "so", "or",
                    "just", "hit"):
        return True
    return bool(re.search(r"\b(?:please\s+(?:follow|subscribe)|hit\s+subscribe"
                          r"|and\s+(?:follow|subscribe)|so\s+(?:follow|subscribe))\b", s, re.I))


def has_cta(text: str) -> bool:
    """True when the narration already ends with a follow/subscribe APPEAL sentence (sprint 4 C:
    only a real appeal counts - 'the jobs that follow' is not one)."""
    s = str(text or "").strip()
    if not s:
        return False
    sents = re.split(r"(?<=[.!?])\s+", s)
    tail = sents[-6:] if len(sents) > 6 else sents
    return any(is_appeal(x) for x in tail)


def strip_existing_cta(text: str) -> str:
    """Remove trailing follow/subscribe appeal sentences so the deterministic line never
    duplicates one the model wrote (item 3: avoid duplicates)."""
    s = str(text or "").strip()
    sents = re.split(r"(?<=[.!?])\s+", s)
    while sents and is_appeal(sents[-1]) and len(sents) > 1:
        sents.pop()
    return " ".join(sents).strip()


def add_cta(text: str, channel_key: str, content_id: str, *, long: bool = False,
            max_words: int | None = None) -> str:
    """Return narration that ends with exactly one spoken CTA line.

    The line is the last thing spoken. A model-written trailing follow/subscribe sentence is
    replaced by the deterministic one (same slot, never two), and when `max_words` is given the
    total (including the line) stays inside the limit by dropping WHOLE sentences from the end
    (sprint 4 C: never cutting mid-sentence)."""
    body = strip_existing_cta(text)
    line = cta_line(channel_key, content_id, long=long)
    if max_words:
        sents = re.split(r"(?<=[.!?])\s+", body)
        while sents and len(" ".join(sents).split()) + len(line.split()) > max_words:
            sents.pop()
        body = " ".join(sents).strip()
    return f"{body} {line}".strip()


def end_card_text(channel_key: str) -> str:
    """The end card's big text (sprint 4 C: a clean full-frame design; the channel name rides
    beside it through the render's channel_name parameter)."""
    table = {
        "futurework": "FOLLOW OR SUBSCRIBE",
        "tradewinds": "FOLLOW OR SUBSCRIBE",
        "escapevelocity": "FOLLOW OR SUBSCRIBE",
        "tentongues": "FOLLOW OR SUBSCRIBE",
    }
    return table.get(channel_key, "FOLLOW OR SUBSCRIBE")
