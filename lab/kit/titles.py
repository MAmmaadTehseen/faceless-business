"""lab/kit/titles.py: title packaging rules for lab Shorts (growth sprint A, 2026-12-11).

From the YouTube study (out/yt-growth/report.md): in the 100k-1M band 51% of Short titles carry an emoji, 59% a
hashtag and 29% are questions; ours had 0%, 0% and 4%. Every lab title now carries exactly one emoji and exactly one
niche hashtag (at the end, from the channel's list below), leads with the surprise, and uses a question or 'X vs Y'
form where it fits (prompted, not enforced). The banned-title rule is the pipeline's own BANNED_TITLE regex, read from
pipeline/script.py so the two can never drift apart.

title_errors(title, key) -> plain-language errors for the model's repair loop ([] = fine).
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

NICHE_TAGS = {
    "tentongues": ["#languages", "#learnlanguages", "#language", "#polyglot"],
    "escapevelocity": ["#space", "#astronomy", "#spacefacts"],
    "worldinnumbers": ["#geography", "#worldfacts", "#economics", "#maps"],
    "howitworksdrawn": ["#science", "#howitworks", "#physics", "#engineering"],
    "hiddenpowers": ["#animals", "#animalfacts", "#brain", "#psychology"],
    "whereitallbegan": ["#history", "#etymology", "#historyfacts"],
    "islamheritage": ["#islamichistory", "#islamicheritage", "#history"],
}

# single-codepoint pictographs (variation selector U+FE0F is allowed after one, never counted)
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿⌀-⏿]")


@lru_cache(maxsize=1)
def banned_title() -> re.Pattern:
    """pipeline/script.py BANNED_TITLE (income, medical, 'while you sleep' claims), compiled case-insensitive."""
    src = (REPO / "pipeline" / "script.py").read_text()
    m = re.search(r'BANNED_TITLE = re\.compile\(\s*r"(.*?)",\s*re\.I', src, re.S)
    if not m:
        raise RuntimeError("BANNED_TITLE not found in pipeline/script.py")
    return re.compile(m.group(1), re.I)


def emoji_count(t: str) -> int:
    return len(EMOJI.findall(t or ""))


def title_errors(title: str, key: str) -> list[str]:
    t = (title or "").strip()
    tags = NICHE_TAGS.get(key, [])
    errs = []
    if banned_title().search(t):
        errs.append("title makes a banned claim (income, medical, 'while you sleep', guarantees); rewrite it plainly")
    n = emoji_count(t)
    if n != 1:
        errs.append(f"title must contain exactly one emoji (a single-character one like 🚀 🌍 🐋), found {n}")
    found = re.findall(r"#\w+", t)
    if len(found) != 1:
        errs.append(f"title must contain exactly one hashtag, found {len(found)}: put one of {tags} at the very end")
    elif tags and found[0].lower() not in tags:
        errs.append(f"title hashtag {found[0]} must be one of {tags}")
    elif not t.endswith(found[0]):
        errs.append(f"the hashtag {found[0]} must be the last thing in the title")
    if len(t) > 90:
        errs.append(f"title is {len(t)} characters; keep it under 70 (90 at most)")
    if not re.sub(r"#\w+|" + EMOJI.pattern + "|️", "", t).strip():
        errs.append("title needs words, not only an emoji and a hashtag")
    return errs


def prompt_rules(key: str) -> str:
    """The title instructions both engines give the model (the checks above enforce the countable parts)."""
    return ("title: the YouTube title, under 70 characters. Lead with the surprise (the most surprising number, "
            "twist or comparison), not the label; phrase it as a question or as 'X vs Y' when that fits the content "
            "honestly. Exactly one emoji that fits the topic (one single-character emoji, e.g. 🚀 🌍 🐋 🧠 📜), placed "
            f"right after the words. End with exactly one hashtag from {NICHE_TAGS.get(key, [])}. Never #shorts in "
            "the title, no clickbait, no income or medical claims, never promise anything the Short does not show.")
