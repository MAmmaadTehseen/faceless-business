"""lab/explain/writing_rules.py: deterministic writing checker for Short narrations (no model calls).

check(lines, facts_text) -> list of violations ({rule, detail, line}); report(...) adds words and reading grade.

Rule sources (all MIT licensed; the rules are adapted and re-written here as our own regexes, no code copied):
  - blader/humanizer (MIT): 26 AI-writing patterns; used here: §1 not-X-but-Y, §2 one-line closers and
    dramatic fragments, §3 sayings that sound deep, §4 staged run-ups, §6 forced triads, §8 dashes,
    §12 overused AI words, §13 inflated significance.
  - artemnovitckii/content-skills (MIT): anti-ai-writing (negative parallelism, dead openings, engagement
    bait, em dashes, rule of three), dumbify (~8th grade body, one idea per sentence), viral-hooks
    (banned openers, four hook killers; the killers are judged by the model in hooks_lab.py).
  - MohamedAbdallah-14/unslop (MIT): the idea of a deterministic regex-only mode before any model pass.
  - Jakeschincariol/instagram-agent-skill (MIT): ig-reel loop rule (the last line echoes the hook so the
    replay lands clean).
Our own additions: audio-only visual references, numbers must come from the checked facts, Flesch-Kincaid.
"""
from __future__ import annotations

import re

MAX_GRADE = 8.0          # dumbify: ~8th grade body
MAX_SENTENCE_WORDS = 16
FIRST_LINE_MAX = 9       # first line must be under 10 words

# (rule name, regex, short fix hint). Case-insensitive, matched against each line.
PATTERNS: list[tuple[str, str, str]] = [
    # humanizer §1 / anti-ai-writing negative parallelism
    ("not-x-but-y", r"\bnot (?:just|only|merely|simply)\b|\bit'?s not\b[^.?!]*?[,;.]\s*it'?s\b|"
                    r"\bisn'?t (?:about|just)\b|\b(?:is|was|are) not \w+(?: \w+){0,3},? but\b|"
                    r"\bless \w+,? more \w+\b|\bit was never about\b",
     "state the positive claim directly"),
    # humanizer §2 / anti-ai-writing engagement bait
    ("closer-bait", r"\blet that sink in\b|\bread that again\b|\bthis changes everything\b|"
                    r"\bthat'?s the (?:real )?(?:win|point|secret)\b|\bthe message was clear\b|"
                    r"\bmind[- ]?blowing\b|\bwild,? right\b",
     "cut it or replace with a fact"),
    # humanizer §2 dramatic fragment pair: "One tiny dancer, one living map."
    ("dramatic-fragment", r"^\s*(?:one|no|same|zero) \w+(?: \w+)?, (?:one|no|same|zero) \w+(?: \w+)?[.!]",
     "merge into a sentence with a specific claim"),
    # humanizer §3 sayings
    ("deep-saying", r"\bat its core\b|\bthe real question\b|\bwhat really matters\b|\bthe heart of\b|"
                    r"\bfundamentally\b|\bthe language of\b|\bthe currency of\b",
     "replace with the specific claim"),
    # humanizer §4 run-ups / viral-hooks banned openers / anti-ai dead openings
    ("run-up", r"\bhere'?s the thing\b|\bthe thing is\b|\blet'?s (?:dive|explore|break|talk|unpack)\b|"
               r"\blet me explain\b|\bhere'?s what you need\b|\bwithout further ado\b|\breal talk\b|"
               r"\bnobody (?:tells you|talks about)\b|\bwhat no one tells you\b|\bmost people don'?t (?:realize|know)\b|"
               r"\bwait (?:till|until) you\b|\byou won'?t believe\b|\bstory time\b|\bthe (?:hard|crazy|wild) part\b",
     "delete the run-up and say the point"),
    ("dead-opening", r"\bin today'?s (?:world|age|society)\b|\bin a world where\b|\bat the end of the day\b|"
                     r"\bit'?s important to note\b|\bever wondered\b",
     "start on the subject"),
    ("did-you-know", r"\bdid you know\b", "lead with the fact itself"),
    ("imagine-opener", r"^\s*imagine\b", "state the real situation instead of 'Imagine'"),
    # humanizer §12 / anti-ai-writing vocab tells
    ("ai-word", r"\b(?:delve|delves|delving|testament|tapestry|pivotal|crucial|intricate|intricacies|showcase[sd]?|"
                r"underscore[sd]?|vibrant|robust|seamless(?:ly)?|realm|harness(?:es|ed)?|unlock(?:s|ed)?|"
                r"landscape|enduring|meticulous(?:ly)?|game[- ]changer|revolutioni[sz]e[sd]?|groundbreaking|"
                r"furthermore|moreover|additionally|transformative|unparalleled|elevate[sd]?|foster(?:s|ed)?)\b",
     "use a plain word"),
    # humanizer §13 inflated significance / anti-ai bloated verbs
    ("inflated", r"\bstands as\b|\bserves as\b|\bplays? a (?:key|vital|crucial|major) role\b|\b(?:lasting|enduring) legacy\b|"
                 r"\bindelible mark\b|\bsetting the stage\b|\bmarks? a (?:turning point|new era|milestone)\b",
     "keep the fact, drop the significance"),
    # humanizer §8 / anti-ai formatting: dashes
    ("em-dash", r"—|–| -- | - ", "use a period, comma or colon"),
    # audio-only: the viewer may be listening, the narration must not point at pictures
    ("visual-reference", r"\bas you can see\b|\byou can see\b|\bhere you can\b|\b(?:this|the) (?:chart|graph|map|diagram|image|picture|photo)\b|"
                         r"\blook at (?:this|that|these|the)\b|\bshown here\b|\bon (?:the )?screen\b|\bpictured\b|\bseen here\b|\bwatch (?:this|how)\b",
     "say it in words that work without the picture"),
]
_COMPILED = [(n, re.compile(p, re.I), h) for n, p, h in PATTERNS]

# rule-of-three: "fast, cheap and easy" style triads of lower-case items (named lists such as
# "Lovell, Swigert and Haise" are facts, not a rhythm tic, so all-capitalised triads are allowed).
TRIAD = re.compile(r"\b([A-Za-z][\w'-]*(?: [\w'-]+)?), ([A-Za-z][\w'-]*(?: [\w'-]+)?),? (?:and|or) ([A-Za-z][\w'-]*)\b")

SPELLED = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split())}
SPELLED.update({"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
                "hundred": 100, "thousand": 1000, "million": 1000000, "billion": 1000000000, "dozen": 12,
                "half": 0.5, "twice": 2, "once": 1, "double": 2, "triple": 3})
# spelled words that are almost always not a quantity in narration
NOT_QUANTITY = {"once", "half", "double"}
STOP = set("""a an the and or but of to in on at by for with from as is are was were be been it its it's this that these
those there their they them he she his her you your we our i my me so if then than not no yes do does did done
have has had can could will would just about into over under after before when what which who how why where
every each one first last only more most very also still really""".split())

WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9,.'\-]*")


def words(text: str) -> int:
    return len(WORD_RE.findall(text))


def nums(text: str) -> set[str]:
    """Numbers in a text as digit strings; spelled numbers count as digits ('ten' == '10')."""
    out = {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}
    for w in re.findall(r"[a-z]+", text.lower()):
        if w in SPELLED and w not in NOT_QUANTITY:
            v = SPELLED[w]
            out.add(str(int(v)) if float(v).is_integer() else str(v))
    return out


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.?!])\s+(?=[A-Z0-9\"'])", text.strip())
    return [p for p in parts if words(p)]


def is_cta(sentence: str) -> bool:
    return bool(re.match(r"\s*(?:follow|subscribe)\b", sentence, re.I))


def syllables(word: str) -> int:
    w = word.lower().strip(".,'-")
    if not w:
        return 0
    if w[0].isdigit():                # a spoken number: about two syllables per digit group
        return 2 * max(1, len(re.findall(r"\d+", w)))
    w = re.sub(r"[^a-z]", "", w)
    if not w:
        return 0
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    return max(1, len(re.findall(r"[aeiouy]{1,2}", w)))


def fk_grade(text: str) -> float:
    """Flesch-Kincaid grade level: 0.39 * words/sentence + 11.8 * syllables/word - 15.59."""
    sents = sentences(text) or [text]
    toks = WORD_RE.findall(text)
    if not toks:
        return 0.0
    syl = sum(syllables(t) for t in toks)
    return round(0.39 * len(toks) / len(sents) + 11.8 * syl / len(toks) - 15.59, 1)


def key_terms(line: str) -> set[str]:
    """Numbers and content words (4+ letters, not stop words) of a line, lower-cased and crudely stemmed."""
    terms = set(nums(line))
    for w in re.findall(r"[A-Za-z][A-Za-z']+", line):
        lw = w.lower().strip("'")
        if len(lw) >= 4 and lw not in STOP and lw not in SPELLED:
            terms.add(re.sub(r"(?:'s|s)$", "", lw))
    return terms


def loop_line(lines: list[str]) -> str:
    """The last spoken line with follow/subscribe sentences removed (falls back to the line before)."""
    for ln in reversed(lines):
        body = " ".join(s for s in sentences(ln) if not is_cta(s))
        if words(body):
            return body
    return ""


def check(lines: list[str], facts_text: str) -> list[dict]:
    v: list[dict] = []
    lines = [ln.strip() for ln in lines if ln.strip()]
    if not lines:
        return [{"rule": "empty", "detail": "no narration", "line": 0}]

    def add(rule, detail, i):
        v.append({"rule": rule, "detail": detail, "line": i + 1})

    for i, ln in enumerate(lines):
        for name, rx, hint in _COMPILED:
            for m in rx.finditer(ln):
                add(name, f"'{m.group(0).strip()}' ({hint})", i)
        for m in TRIAD.finditer(ln):
            items = [m.group(1), m.group(2), m.group(3)]
            if not all(x[0].isupper() for x in items) and not any(ch.isdigit() for x in items for ch in x):
                add("rule-of-three", f"'{m.group(0)}' (real counts are uneven; keep 2 or say why 3)", i)
        for s in sentences(ln):
            n = words(s)
            if n > MAX_SENTENCE_WORDS and not is_cta(s):
                add("long-sentence", f"{n} words (max {MAX_SENTENCE_WORDS}): '{s[:60]}...'", i)

    if words(lines[0]) > FIRST_LINE_MAX:
        add("long-first-line", f"first line has {words(lines[0])} words (must be under 10)", 0)

    body = " ".join(s for ln in lines for s in sentences(ln) if not is_cta(s))
    g = fk_grade(body)
    if g > MAX_GRADE:
        add("reading-grade", f"Flesch-Kincaid grade {g} (max {MAX_GRADE:g}); plainer words, shorter sentences", 0)

    first = key_terms(lines[0])
    last = loop_line(lines)
    if len(lines) > 1 and not (first & key_terms(last)):
        add("no-loop", "last line does not echo the first line's key number or phrase "
                       f"(first line terms: {', '.join(sorted(first)[:6])})", len(lines) - 1)

    extra = nums(body) - nums(facts_text)
    if extra:
        add("number-not-in-facts", f"numbers not in the facts: {sorted(extra)}", 0)
    return v


def report(lines: list[str], facts_text: str) -> dict:
    body = " ".join(s for ln in lines for s in sentences(ln) if not is_cta(s))
    return {"words": words(" ".join(lines)), "grade": fk_grade(body), "violations": check(lines, facts_text)}


def summary(violations: list[dict]) -> str:
    return "; ".join(f"line {x['line']}: {x['rule']} {x['detail']}" for x in violations)


if __name__ == "__main__":
    import json
    import sys
    for p in sys.argv[1:]:
        d = json.load(open(p))
        r = report(d["narration"], " ".join(f["claim"] for f in d["facts"]))
        print(p, r["words"], "words, grade", r["grade"])
        for x in r["violations"]:
            print("  ", x["rule"], "|", x["detail"])
