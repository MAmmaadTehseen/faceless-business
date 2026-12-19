"""lab/explain/daily.py: one "explain" Short for a channel, with nobody watching.

  python lab/explain/daily.py --channel <key> --id <id> [--max-usd 0.60] [--topic "..."]

topic -> facts (each with a named source whose page must load) -> two independent fact checks (verify2, then
verify) -> beats (script + one typed visual per beat; layout is checked and repaired) -> icons -> voice ->
render -> automatic checks -> AI judge -> lab/out/explain-<id>/result.json. Exit 0 only on pass.
A topic whose facts are doubted after one repair is dropped; after 3 topics the day is skipped (exit 1).
Nothing is ever published from here. Keys come from the environment only.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import time
import traceback
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path[:0] = [str(LAB / "kit")]
from llm import BudgetExceeded, Client, StepFailed, validate  # noqa: E402
from passmark import pass_score  # noqa: E402

PASS_SCORE = pass_score()

sys.path.insert(0, str(HERE))
import importlib.util  # noqa: E402
import factgate as FG  # noqa: E402  (lab/explain/factgate.py: quotes, numbers, superlatives, hedges, distances)
import humanize  # noqa: E402  (lab/explain/humanize.py: caption/script hygiene)

# Free grounding step (zero-reject sprint 2026-12-17): copies the supporting sentence for each fact out of the fetched page.
# Routed here (not in lab/kit/llm_config.json) so it is free in every mode; an env override still wins.
os.environ.setdefault("LAB_STEP_GROUND", "lunaroute:glm-5.3")

_spec = importlib.util.spec_from_file_location("explain_build", HERE / "build.py")
EB = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(EB)

PICTURE = json.loads((LAB / "chant" / "schema.json").read_text())["properties"]["picture"]
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

FORMATS = {
    "worldinnumbers": "Every figure that changes over time (people, money, prices, output, shares, rankings) carries its year (say the year and show it: compare.year); fixed sizes (a planet's day, a building's height, a lake's depth, how much of Earth's water is fresh) need none. Map Battles (country vs country, use map + compare), Then vs Now (a price or thing across time, use timeline + compare), Size Matters (scale comparisons, use scale + bignum)",
    "howitworksdrawn": "At least 60% of the narration explains HOW it works (the mechanism, step by step); no inventor, year or history line unless the question asks who or when. Kitchen Physics (the science of one everyday food or cooking moment) and How Stuff Works (one machine or object); use icon, bignum, compare, verdict for myths",
    "hiddenpowers": "Animal Superpowers (one ability with a measured number and a human comparison: bignum, compare, scale) and Brain Glitch (one well-established perception effect the viewer can try: icon, people, verdict)",
    "whereitallbegan": "One Minute History (one real moment: map + timeline), Word Roots (one English word's documented journey: timeline + map), Myth or Fact (one popular belief: verdict)",
    "escapevelocity": "Mission Numbers (one real mission or spacecraft: bignum, timeline, scale, compare), Planet Facts (one planet or moon: scale, compare, bignum), Sky Facts (one star, rocket or astronomy measurement: bignum, scale, verdict for a popular space myth); only measured or published numbers, never speculation stated as fact, no 'aliens found' or doom clickbait",
    "islamheritage": "History (real events and places with dates: map + timeline), Scholars & Science (a documented scholar and their work: timeline + icon + bignum), Places & Architecture (real sizes and dates: bignum + scale + map), Adab (everyday good manners acted by the two white-line people: people)",
}

CTA = {"worldinnumbers": "Follow for one world comparison every day.",
       "howitworksdrawn": "Follow for one everyday thing explained every day.",
       "hiddenpowers": "Follow for one hidden power every day.",
       "whereitallbegan": "Follow for one true origin story every day.",
       "islamheritage": "Follow for one piece of Islamic heritage every day.",
       "escapevelocity": "Follow for one space fact every day."}

# Question packaging (2026-12-15, YouTube data): the 10 golive Shorts of 12-13/14 whose title IS the spoken first question
# ("How many Earths fit inside Jupiter? 🪐 #worldfacts") got 1,005-1,402 views each; the automatic statement titles of the
# same days ("Octopus anatomy: 3 hearts...", "Nobody tells you that...") got 6-162. Title = hook question + 1 emoji + 1 tag.
TITLE_TAG = {"worldinnumbers": "#worldfacts", "howitworksdrawn": "#howitworks", "hiddenpowers": "#animalfacts",
             "whereitallbegan": "#history", "islamheritage": "#islamicheritage", "escapevelocity": "#space"}
QUESTION_HOOKS = [
    ("This Thing", "How/Why/What did this {concrete thing on screen} {do its surprising thing}?", "How did this noria lift water with no engine?"),
    ("How Does", "How does {everyday or famous thing} {do its surprising thing}?", "How does a lock know your key?"),
    ("Why Did", "Why did {named person, agency or people} {do something that sounds strange}?", "Why did NASA lower a Mars rover on ropes?"),
    ("What Happens", "What happens when {concrete event}?", "What happens when a toad swallows this beetle?"),
    ("How Many", "How many/much {thing} {fit inside / can / does} {other thing}?", "How many Earths fit inside Jupiter?"),
    ("Was It Really", "Was {famous thing} really {surprising true origin or use}?", "Was Bubble Wrap really invented as wallpaper?"),
    ("How Far", "How far/fast/long/old {named thing} {surprising measure}?", "How far will a honeybee fly for flowers?"),
]
_QSTOP = {"the", "a", "an", "of", "to", "in", "on", "for", "is", "are", "was", "does", "did", "do", "how", "why", "what", "when",
          "really", "this", "that", "your", "you", "its", "it", "and", "with", "at", "by", "from", "will", "can", "many", "much"}


def _qwords(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9']+", (s or "").lower()) if w not in _QSTOP and len(w) > 1}


def spoken_question(beats: dict) -> str:
    """The comment question the last beat ends on (growth round 2026-12-17), shown on the closing banner; else the
    model's end_question."""
    say = ((beats.get("beats") or [{}])[-1].get("say") or "").strip()
    last = [x for x in re.split(r"(?<=[.?!])\s+", say) if x]
    q = last[-1] if last and last[-1].endswith("?") else (beats.get("end_question") or "")
    return humanize.fix(q)


def packaging_errors(key: str, o: dict) -> list[str]:
    """Title = the question beat 1 speaks + one emoji + the channel tag; beat 1 opens with that question."""
    errs = []
    title = (o.get("title") or "").strip()
    tag = TITLE_TAG.get(key, "#shorts")
    m = re.fullmatch(r"(?P<q>[^?#]{10,70}\?)\s+(?P<e>[^\w\s#?]{1,4})\s+(?P<t>#\w+)", title)
    if not m:
        errs.append(f"title must be exactly: the hook question (10-70 characters, ending with '?'), one space, ONE emoji that "
                    f"shows the subject, one space, {tag}. Example: 'How many Earths fit inside Jupiter? 🪐 #worldfacts'")
    elif m["t"].lower() != tag:
        errs.append(f"title must end with the channel tag {tag}")
    beats = o.get("beats") or []
    first = re.split(r"(?<=[.?!])\s+", (beats[0].get("say", "") if beats else "").strip())[0]
    if not first.endswith("?"):
        errs.append("beat 1 must OPEN with the hook question (its first sentence ends with '?'); the answer comes in the second half")
    elif m:
        q, s = _qwords(m["q"]), _qwords(first)
        if q and len(q & s) < max(1, (len(q) + 1) // 2):
            errs.append(f"beat 1's first sentence must ask the same question as the title ({m['q']!r}); viewers hear what they clicked")
    if re.match(r"\s*(nobody tells you|stop |you are doing|you do not need)", first, re.I):
        errs.append("beat 1: no marketing hooks ('Nobody tells you...'); ask the curiosity question instead")
    return errs

# Hook sprint (2026-12-17, YouTube Analytics on 112 lab Shorts): plays are lost at the swipe, before the retention curve
# starts. Explain Shorts whose first line was <= 8 words kept 0.40 of plays (median 1,010 views) against 0.28 (263);
# lines that point at the picture ("How did this noria lift water with no engine?") kept 0.52; a number or year in
# the spoken first line kept 0.23 against 0.35. The badge on frame 0 is read in a glance: '670' or '1 bn, 1804' says
# nothing, '1,250 km' does.
HOOK_MAX_WORDS = 9          # hard limit in code; the prompt asks for <= 8
_YEARISH = re.compile(r"(^|,\s*)\d{3,4}\s*(AD|CE|BC|BCE)?\s*$", re.I)
# run 50071963139: '1 September' on the Hejaz hook is a date, not a quantity
_DATEISH = re.compile(r"\b(jan(uary)?|feb(ruary)?|mar(ch)?|apr(il)?|may|june?|july?|aug(ust)?|sep(t(ember)?)?|oct(ober)?|"
                      r"nov(ember)?|dec(ember)?)\b", re.I)


def hook_sentence(o: dict) -> str:
    beats = o.get("beats") or []
    return re.split(r"(?<=[.?!])\s+", (beats[0].get("say", "") if beats else "").strip())[0]


def badge_errors(badge) -> list[str]:
    """The frame-0 sticker must read as a quantity at a glance: a number WITH its unit, never a bare number or a year."""
    b = str(badge or "").strip()
    if not b:
        return []
    if _YEARISH.search(b) or _DATEISH.search(b):
        return [f"hook badge {b!r} is (or ends in) a bare year; frame 0 needs the Short's most surprising QUANTITY with "
                "its unit from the facts (e.g. '1,250 km', '3 hearts', '90%'), never a date"]
    if not re.search(r"[A-Za-z%°×²³]", b):
        return [f"hook badge {b!r} is a bare number; add its unit from the fact (e.g. '3 hearts', '28,000 km/h', '90%')"]
    return []


VAGUE_ASK = re.compile(r"^\W*how (extreme|special|unusual|amazing|impressive|strange|incredible|unique|interesting|remarkable|"
                       r"different|important|significant|notable)\b|^\W*how many\b.*\b(types|kinds|sorts|forms|versions|names)\b", re.I)


QUIZ_ASK = re.compile(r"^\W*(?:(?:which|what|whose)\s+(?:\w+\s+)?(?:caliph|king|queen|sultan|ruler|emperor|dynasty|scholar|scientist|engineer|architect|"
                      r"mathematician|astronomer|year|century|decade)\b|who\s+(?:reigned|ruled|governed)\b|(?:in\s+)?(?:what|which)\s+year\b)", re.I)


def hook_errors(o: dict, badge: bool = True) -> list[str]:
    """Code rules for the first 1.5 s: a short spoken hook with no number or year in it (the number is on the badge),
    the on-screen headline asks the same thing, and the badge is a quantity with its unit."""
    errs = []
    first = hook_sentence(o)
    n = len(first.split())
    if n > HOOK_MAX_WORDS:
        errs.append(f"beat 1's hook question has {n} words; at most 8 (it must be said in about 1.5 s)")
    # a number is allowed only inside a name (Apollo 13, Boeing 747); years and amounts belong on the badge
    rest = re.sub(r"\b[A-Z][\w'-]*\s+\d+\b", "", first)
    if re.search(r"\d", rest) or re.search(r"\b(1[0-9]|20)\d\d\b", first):
        errs.append("beat 1's hook question contains a number or year; ask the question in words (the number is the "
                    "payoff, and frame 0 already shows it on the hook badge)")
    if VAGUE_ASK.match(first):
        errs.append(f"beat 1's hook question {first!r} asks for an opinion or a dull list; ask for the surprising thing itself (how little, how "
                    "long, why, what happens)")
    if QUIZ_ASK.match(first):   # House of Wisdom, 2026-12-18: "Which caliph reigned when this library flourished?"
        errs.append(f"beat 1's hook question {first!r} is an exam question: its answer is a name or date the viewer never heard of; ask about "
                    "the thing itself (how it worked, what was inside, what happened to it, what we still use from it)")
    ht = _qwords(o.get("hook_title", ""))
    if ht and first and len(ht & _qwords(first)) < max(1, (len(ht) + 1) // 2):
        errs.append(f"hook_title {o.get('hook_title')!r} must ask the same question beat 1 speaks ({first!r}): the "
                    "viewer reads and hears one thing")
    v0 = ((o.get("beats") or [{}])[0].get("visual") or {})
    if badge and v0.get("type") == "hook":
        errs += badge_errors(v0.get("badge"))
    return errs


HOOK_SCHEMA = {"type": "object", "required": ["hooks"], "properties": {"hooks": {"type": "array", "items": {
    "type": "object", "required": ["question", "hook_title", "fact", "badge"], "properties": {
        "question": {"type": "string"}, "hook_title": {"type": "string"}, "fact": {"type": "integer"},
        "badge": {"type": "string"}}}}}}
PICK_SCHEMA = {"type": "object", "required": ["scores"], "properties": {"scores": {"type": "array", "items": {
    "type": "object", "required": ["n", "surprise", "clarity", "truth", "why"], "properties": {
        "n": {"type": "integer"}, "surprise": {"type": "integer"}, "clarity": {"type": "integer"},
        "truth": {"type": "integer"}, "why": {"type": "string"}}}}}}


FIT_SCHEMA = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": {
    "type": "object", "required": ["n", "answer", "complete", "central", "missing"], "properties": {
        "n": {"type": "integer"}, "answer": {"type": "string"}, "complete": {"type": "boolean"},
        "central": {"type": "boolean"}, "missing": {"type": "string"}}}}}}
FILLER = re.compile(r"\b(this|these|any|really|ever|actually|just|the)\s+", re.I)


class NoQuestion(StepFailed):
    """The checked facts answer no good question. need: what they lack (the fact step looks for it once), then the topic is
    dropped before anything is written or drawn."""
    need = ""


def tidy_hook(h: dict) -> dict:
    """Round 14: 'How does this gecko stick without any glue?' was thrown away over a 39-character headline and 'How does light
    stay inside this glass cable?' because its sticker had no number; weaker questions survived. Code fixes the form."""
    h = dict(h)
    if not re.search(r"\d", str(h.get("badge") or "")):
        h["badge"] = ""   # a how/why question needs no number on frame 0
    q, ht = h["question"].strip(), str(h.get("hook_title") or "").strip()
    short = FILLER.sub("", q)
    stub = {"hook_title": ht, "beats": [{"say": q}]}
    if len(ht) > 34 or not ht.endswith("?") or hook_errors(stub, badge=False):
        h["hook_title"] = q if len(q) <= 34 else short[:1].upper() + short[1:] if len(short) <= 34 else ht
    return h


def hook_fit(cli, topic: dict, fl: str, cands: list[dict]) -> tuple[list[dict], list[str]]:
    """A second free model answers each question from the checked facts alone. Kept: questions whose answer is complete (a
    'how' needs the mechanism, not a date or a name) and which are about the point of the topic."""
    o = cli.json_step("hookfit", (
        f"Topic: {topic['topic']}\n\nCHECKED FACTS (the only truth you may use)\n{fl}\n\nQUESTIONS\n"
        + "\n".join(f"{i + 1}. {c['question']}" for i, c in enumerate(cands)) +
        "\n\nFor each question: answer = the full answer in one plain sentence of at most 22 words, using ONLY the facts. "
        "complete = true only when that sentence really answers what is asked, so that a curious viewer is satisfied: 'how "
        "does/did X do Y' needs the way it works, not who built it or when; 'why' needs the cause; 'how long/much/many/hot' "
        "needs exactly that quantity (a melting point is not how hot a pan may get); subtract two dates yourself and say the "
        "result ('about 14 years, from March 1959 to October 1973'). central = true when the question is "
        "about the main point of the topic, not a side detail. missing = what the facts lack, or ''."),
        FIT_SCHEMA, max_tokens=8000)
    kept, why = [], []
    for x in o["items"]:
        if 1 <= x["n"] <= len(cands):
            c = cands[x["n"] - 1]
            if x["complete"] and x["central"] and x["answer"].strip():
                kept.append({**c, "answer": x["answer"].strip()[:220]})
            else:
                why.append(f"{c['question']!r}: " + (x["missing"].strip()[:140] or "a side detail of the topic"))
    return kept, why


def best_hook(cli, key: str, topic: dict, facts: list[dict], res: dict | None = None, retry: str = "",
              _unanswered: list[str] | None = None) -> dict | None:
    """Three candidate hooks from the free model, filtered by the code rules, then scored by the free model on surprise,
    clarity and truth (truth is a gate: < 4 is dropped). None when the steps fail: the beats step then writes its own."""
    fl = "\n".join(f"{i + 1}. {f['claim']}" for i, f in enumerate(facts))
    if res is not None:  # a retried topic must not keep the last topic's hooks
        for k in ("hook_candidates", "hook_pick", "hook_pick_failed"):
            res.pop(k, None)
    strict = _strict(key)
    tone = (" This channel is respectful: surprising but calm, never 'shocking', no fear, no sensational words."
            if strict else "")
    try:
        o = cli.json_step("hooks", (
            f"Topic of a 20-second explainer Short: {topic['topic']}.\nChecked facts (the ONLY truth available):\n{fl}\n\n"
            "Write 5 DIFFERENT opening hooks about the main point of the topic. Each is ONE spoken curiosity question of at most 8 words that a viewer "
            "hears in the first 1.5 seconds while the picture already shows the subject. Best pattern on our channels: "
            "'this' + the concrete thing on screen + the surprising part, e.g. 'How did this noria lift water with no "
            "engine?', 'What happens when a toad swallows this beetle?'. Also good: 'How many Earths fit inside Jupiter?'. "
            "Rules: the fact must give the SAME thing the question asks (a question about energy needs an energy fact, one about "
            "age needs an age; never a neighbouring figure); name the real subject (or 'this <subject>'); no number or year in the question; no 'Nobody tells "
            "you', no 'you won't believe', no clickbait; a checked fact must answer it plainly (fact = the list index 1, 2, 3 ... of "
            "that fact, not its value). hook_title: the same question for the screen, <= 34 characters. badge: the quantity "
            "that answers the question WITH its unit, <= 12 characters, copied from the fact (e.g. '1,250 km', '3 hearts', "
            "'90%'), never a bare year; '' when the answer is not a number (how and why questions: choose the best question, "
            "never a duller one just to have a number)." + retry + tone), HOOK_SCHEMA, max_tokens=1500)
        cands = []
        for h in (o.get("hooks") or [])[:5]:
            h = tidy_hook(h)
            stub = {"hook_title": h["hook_title"], "beats": [{"say": h["question"], "visual": {"type": "hook", "badge": h["badge"]}}]}
            errs = hook_errors(stub)
            if not h["question"].strip().endswith("?") or len(h["hook_title"]) > 34:
                errs.append("not a short question")
            n = h.get("fact", 0)
            if not (1 <= n <= len(facts)) or not (_digits(h["badge"]) <= fact_numbers(facts[n - 1]["claim"])):
                # the free model often puts the badge's value here instead of the list index: match by the digits
                n = next((i + 1 for i, f in enumerate(facts) if _digits(h["badge"]) <= fact_numbers(f["claim"])), 0)
                if n:
                    h = {**h, "fact": n}
                else:
                    errs.append("badge number not in its fact")
            cands.append({**h, "errors": errs})
        ok = [c for c in cands if not c["errors"]]
        if res is not None:
            res["hook_candidates"] = cands
        if not ok:
            return None
        try:
            fit, why = hook_fit(cli, topic, fl, ok)
        except StepFailed as e:   # the second model is down: the picked hook is still checked after the script is written
            fit, why = ok, []
            if res is not None:
                res["hook_fit_failed"] = str(e)[:200]
        if why and res is not None:
            res.setdefault("hook_unanswered", []).extend(why)
        if not fit:
            if retry:
                e = NoQuestion(f"the checked facts fully answer no question about the topic: {'; '.join(why)[:400]}")
                e.need = "; ".join(dict.fromkeys(w for w in (_unanswered or []) + why if not w.endswith("a side detail of the topic")))[:500]
                raise e
            _unanswered = why
            return best_hook(cli, key, topic, facts, res, " These questions were rejected because the facts do not fully answer "
                             f"them: {'; '.join(why)[:700]}. Ask only what the facts answer completely.", _unanswered)
        ok = fit
        if len(ok) == 1:
            if res is not None:
                res["hook_pick"] = {"question": ok[0]["question"], "score": None}
            return ok[0]
        lst = "\n".join(f"{i + 1}. {c['question']} (headline on screen: {c['hook_title']!r}; answered by fact {c['fact']}; badge {c['badge']})"
                        for i, c in enumerate(ok))
        sc = cli.json_step("hookpick", (
            f"Checked facts:\n{fl}\n\nCandidate opening questions for a Short (heard in the first 1.5 s over a picture "
            f"of the subject):\n{lst}\n\nScore each 1-5: surprise (would a scrolling viewer stop? a twist, a strange "
            "contrast, 'this' pointing at something odd), clarity (understood instantly with the sound off and at a "
            "glance: concrete words, real subject named; at most 2 when the headline alone does not say what it is about, like "
            "'How much is in Saudi?'), truth (the checked facts answer it exactly, nothing implied "
            "that the facts do not say; 5 = fully true). Give a one-line why." + tone), PICK_SCHEMA, max_tokens=1200)
        scored = []
        for s_ in sc.get("scores") or []:
            if 1 <= s_.get("n", 0) <= len(ok) and s_["truth"] >= 4:
                scored.append((s_["surprise"] + s_["clarity"] + s_["truth"], s_["surprise"], -s_["n"], ok[s_["n"] - 1], s_))
        if not scored:
            raise NoQuestion("no opening question is fully true to the checked facts")
        best = max(scored, key=lambda x: x[:3])
        if res is not None:
            res["hook_pick"] = {"question": best[3]["question"], "score": best[4]}
        return best[3]
    except NoQuestion:
        raise
    except (StepFailed, KeyError, TypeError, IndexError) as e:
        if res is not None:
            res["hook_pick_failed"] = str(e)[:200]
        return None


PART_DOC = """Visual PART types (one per beat; every text short):
- hook: {"type":"hook","icon":NAME,"badge":"<= 12 chars: the Short's most surprising number from the facts, e.g. '24 bn km'","motion":"roll|spin|shiver|bounce|swing|pulse"} (beat 1 only; the head plate already shows hook_title; the picture fills the frame and already moves as the real subject does: roll = a vehicle driving, spin = a disc/wheel/planet turning, shiver = cold or vibration, bounce = an animal or a jump, swing = a pendulum or a hanging thing, pulse = anything else, e.g. a building; the badge pops up big at 0.3 s)
- icon: {"type":"icon","icon":NAME,"label":"<= 28 chars"}
- bignum: {"type":"bignum","value":"<= 9 chars, e.g. '8,849 m' or '1,200'","label":"<= 45 chars"}
- compare: {"type":"compare","unit":"<= 24 chars","year":"e.g. '2023' or ''","a":{"label":"<= 14 chars","value":NUMBER,"display":"<= 9 chars"},"b":{...}}
- scale: {"type":"scale","unit":"...","a":{"label","value":NUMBER,"display","icon":NAME or null},"b":{...}} (ratio between 1:1 and 1:25)
- map: {"type":"map","countries":["Common English country names", 1-4],"label":"<= 40 chars","place":null or {"name":"Town, Region","lat":42.08,"lon":-70.94,"country":"one of countries"}} (a label naming a town/city/site needs place with its real coordinates; otherwise only countries are highlighted)
- timeline: {"type":"timeline","points":[{"year":"1492","label":"<= 20 chars"}, 3-5 points, real years only]} (two dates are a compare or bignum, never a timeline)
- people: {"type":"people","left":POSE,"right":POSE,"label":"<= 30 chars"} POSE one of stand, wave, handshake, talk, listen, give, sit, walk (two plain white-line figures; an everyday scene only)
- quote: {"type":"quote","text":"<= 14 words copied exactly from a source sentence","ref":"who said or wrote it, <= 40 chars"} (only real words of a person or a historical document; never an encyclopedia sentence: a figure goes on a bignum)
- verdict: {"type":"verdict","stamp":"MYTH" or "FACT","claim":"<= 60 chars: a popular belief stated plainly; MYTH = the belief is false, FACT = it is true"}
- takeaway: {"type":"takeaway","text":"<= 60 chars"} (last beat only; stays on screen)
Icons: every NAME used must appear in "icons" as {"NAME": {"what": "the object to draw", "looks": "its REAL appearance in one line, from the facts (e.g. Sputnik 1: a 58 cm polished metal sphere with four long antennas; the Kaaba: a black cube draped in black cloth with a gold band; Pluto: a beige-grey dwarf planet with a pale heart-shaped plain)", "label": "its short name, <= 18 chars"}}; 2 to 4 icons: each icon beat shows the very thing its own line talks about, so a line about another object or moment gets its own icon instead of a repeated one (the gas bottle, then the saw-cut bottle with white wax inside). A specific named object/place/body must be drawn as it really looks, never a generic stand-in. A material, a chemical, a gas or an idea has no shape anyone recognises: draw the everyday thing it is in (Teflon: a black frying pan with a fried egg sliding off; salt: a salt shaker; steel: a beam)."""

FACTS_SCHEMA = {"type": "object", "required": ["facts"], "properties": {
    "facts": {"type": "array", "items": {"type": "object", "required": ["claim", "source_name", "source_url"], "properties": {
        "claim": {"type": "string"}, "source_name": {"type": "string"}, "source_url": {"type": "string"},
        "subject": {"type": "string"}, "quote": {"type": "string"}, "from_place": {"type": "string"},
        "to_place": {"type": "string"}}}},
    "quran_ref": {"type": "string"}, "hadith_ref": {"type": "string"}, "hadith_quote": {"type": "string"}}}
GROUND_SCHEMA = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": {
    "type": "object", "required": ["n", "drop"], "properties": {
        "n": {"type": "integer"}, "drop": {"type": "boolean"}, "quote": {"type": "string"}, "claim": {"type": "string"},
        "subject": {"type": "string"}}}}}}
VSCHEMA = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": {
    "type": "object", "required": ["n", "agree", "note"], "properties": {
        "n": {"type": "integer"}, "agree": {"type": "boolean"}, "note": {"type": "string"}}}}}}
BEATS_SCHEMA = {"type": "object", "required": ["hook_title", "title", "description", "hashtags", "beats", "icons"], "properties": {
    "hook_title": {"type": "string"}, "title": {"type": "string"}, "description": {"type": "string"},
    "hashtags": {"type": "array", "items": {"type": "string"}},
    "beats": {"type": "array", "items": {"type": "object", "required": ["say", "visual"], "properties": {
        "say": {"type": "string"}, "visual": {"type": "object"}}}},
    "icons": {"type": "object"}, "accent2": {"type": "string"}, "end_question": {"type": "string"}}}
JUDGE = {"type": "object", "required": ["score", "blocking", "notes"], "properties": {
    "score": {"type": "number", "minimum": 0, "maximum": 100},
    "blocking": {"type": "array", "items": {"type": "string"}}, "notes": {"type": "string"}}}


def brief(key: str) -> tuple[dict, str]:
    d = HERE / "channels" / key
    cfg = json.loads((d / "channel.json").read_text())
    return cfg, f"Channel: {cfg['name']} — {cfg['tagline']}\nFormats: {FORMATS[key]}\n\n{(d / 'beliefs.md').read_text()}\n{(d / 'style.md').read_text()}"


def _digits(s: str) -> set[str]:
    return {x.replace(",", "") for x in re.findall(r"\d[\d,]*(?:\.\d+)?", s or "")}


def _wiki_json(site: str, params: dict, timeout: float, ua: str):
    """One MediaWiki API call; a 429 is waited out as asked (retry-after, at most 20 s, twice) instead of losing the page."""
    import urllib.parse
    req = urllib.request.Request(f"https://en.{site}.org/w/api.php?{urllib.parse.urlencode({**params, 'format': 'json'})}",
                                 headers={"User-Agent": ua})
    for attempt in (1, 2, 3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 3:
                raise
            wait = str((e.headers or {}).get("retry-after") or "")
            time.sleep(min(20, int(wait) + 1 if wait.isdigit() else 5 * attempt))


def wiki_text(url: str, timeout: float = 15) -> str | None:
    """English Wikipedia article as clean plain text (no reference markers) through the MediaWiki extracts API."""
    import urllib.parse
    m = re.match(r"^https?://en\.(?:m\.)?(wikipedia|wiktionary)\.org/(?:wiki/)?([^#?/][^#?]*)", url or "")   # '/Christmas_lights' too
    if not m or m.group(2).startswith("w/"):
        return None
    title, site = urllib.parse.unquote(m.group(2)).replace("_", " "), m.group(1)

    def api(params: dict):
        err = None
        for ua in (UA_BOT, UA):   # Wikimedia asks automated clients for a descriptive agent (a browser string from a
            try:                  # cloud runner can be refused)
                return _wiki_json(site, params, timeout, ua)
            except Exception as e:
                err = e
        raise err

    try:
        for attempt in (1, 2):
            js = api({"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1, "titles": title})
            pages = list((js.get("query") or {}).get("pages", {}).values())
            txt = pages[0].get("extract") if pages and "missing" not in pages[0] else None
            if txt and len(txt) > 200:
                if site == "wiktionary":   # the English word only, not the same letters in other languages
                    txt = re.split(r"\n== (?!English)[^=\n]+ ==\n", txt[max(0, txt.find("== English ==")):])[0]
                return FG.clean_page(txt)
            if attempt == 1 and pages and "missing" in pages[0]:
                # an invented title ('Echolocation in bats'): the article Wikipedia's own search puts first. The gate
                # still needs the fact quoted on that page, so a wrong article only drops the fact.
                hit = api({"action": "opensearch", "search": title, "limit": 1, "namespace": 0})
                if isinstance(hit, list) and len(hit) > 1 and hit[1]:
                    _FETCH_ERR[url] = f"wikipedia: no such article, read '{hit[1][0]}' instead"
                    title = hit[1][0]
                    continue
            _FETCH_ERR[url] = "wikipedia: no such article" if pages and "missing" in pages[0] else "wikipedia: empty extract"
            return None
    except Exception as e:
        _FETCH_ERR[url] = f"wikipedia api: {type(e).__name__}: {str(e)[:80]}"
    return None


def wiki_search(query: str, n: int = 3, timeout: float = 12) -> list[str]:
    """Article URLs Wikipedia's own search gives for the words; [] when it does not answer."""
    import urllib.parse
    try:
        hits = _wiki_json("wikipedia", {"action": "query", "list": "search", "srsearch": query[:250], "srlimit": n}, timeout, UA_BOT)["query"]["search"]
        return ["https://en.wikipedia.org/wiki/" + urllib.parse.quote(h["title"].replace(" ", "_")) for h in hits]
    except Exception:
        return []


def more_pages(topic: dict, dropped: list[dict], have: dict[str, str], most: int = 3) -> dict[str, str]:
    """Pages that do load and talk about the topic, for a retry whose main fact was lost (r45: NASA's Sahara dust page was a 404,
    Etymonline refuses the reader; both Shorts were then made of side facts or lost). A page counts when one of its
    sentences has at least two of the topic's words; the fact gate still needs every fact quoted on its page."""
    want = {w for w in FG.content(re.sub(r"\([^)]*\)", " ", topic.get("topic", ""))) if not re.search(r"\d", w)}
    urls = []
    if w := topic_word(topic):
        urls.append("https://en.wiktionary.org/wiki/" + w.replace(" ", "_"))
    # the topic's nouns alone find the page named after them (Sahara dust 12-19: the full sentence found 'Trade winds', a page
    # with no figure; 'Saharan dust' and 'Bodele Depression' state the tonnes)
    nouns = [x for x in re.findall(r"[A-Za-z][A-Za-z'-]+", re.sub(r"\([^)]*\)", " ", topic.get("topic", "")))
             if len(x) >= 3 and x.lower() not in FG.STOP][:3]   # the words as written: Wikipedia's search misses stems ('fertiliz')
    for q in [" ".join(nouns), topic.get("topic", "")] + [d["fact"] for d in dropped if "did not load" in d.get("why", "")][:2] + [" ".join(sorted(want))]:
        urls += [u for u in wiki_search(q, 4) if u not in urls]
    scored = []
    for u in [u for u in urls if u not in have][:10]:
        if page := fetch_text(u):
            hits = [(sum(FG._has(x, set(FG.content(t))) for x in want), bool(_measured(t))) for t in FG.sentences(page)]
            best = max((h for h, _ in hits), default=0)
            figures = min(3, sum(m for h, m in hits if h >= 2))   # sentences on the topic that carry a figure
            if best >= 2 or "wiktionary" in u:
                scored.append((("wiktionary" in u) * 100 + best + 2 * figures, u, page))
    return {u: page for _, u, page in sorted(scored, key=lambda x: -x[0])[:most]}


_PAGES: dict[str, str | None] = {}
_FETCH_ERR: dict[str, str] = {}
UA_BOT = "ShortsLabFactCheck/1.0 (educational fact-checking script; python-urllib)"


def fetch_text(url: str, timeout: float = 12) -> str | None:
    """Page text of a source URL (or None when it does not load), cached per run. Never follows non-http schemes."""
    if url in _PAGES:
        return _PAGES[url]
    _PAGES[url] = wiki_text(url) or _fetch_html(url, timeout)
    return _PAGES[url]


def _fetch_html(url: str, timeout: float = 12) -> str | None:
    if not re.match(r"^https?://", url or ""):
        return None
    raw = None
    for ua in ((UA_BOT, UA) if "wikipedia.org" in url else (UA, UA_BOT)):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Language": "en"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                if r.status >= 400:
                    continue
                raw = r.read(3_000_000).decode("utf-8", "replace")
                break
        except Exception as e:
            _FETCH_ERR[url] = (_FETCH_ERR.get(url, "") + f" | html: {type(e).__name__}: {str(e)[:80]}").strip(" |")
    if raw is None:
        return None
    txt = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.S | re.I)
    txt = re.sub(r"</(p|div|li|h[1-6]|tr|br)\s*>|<br\s*/?>", "\n", txt, flags=re.I)
    txt = re.sub(r"<[^>]+>", " ", txt)
    return FG.clean_page(txt)


RELIABLE = re.compile(r"^https?://([a-z0-9-]+\.)*(wikipedia\.org|wiktionary\.org|britannica\.com|nasa\.gov|noaa\.gov|nih\.gov|[a-z0-9-]+\.gov|"
                      r"[a-z0-9-]+\.edu|[a-z0-9-]+\.ac\.uk|un\.org|who\.int|worldbank\.org|oecd\.org|imf\.org|unesco\.org|"
                      r"esa\.int|jaxa\.jp|iau\.org|eso\.org|jpl\.nasa\.gov|nationalgeographic\.com|si\.edu|nhm\.ac\.uk|amnh\.org|metmuseum\.org|britishmuseum\.org|"
                      r"etymonline\.com|oed\.com|merriam-webster\.com|quran\.com|sunnah\.com|ons\.gov\.uk|stats\.oecd\.org|"
                      r"ourworldindata\.org|iucnredlist\.org|royalsociety\.org|nature\.com|science\.org)(/|$)", re.I)


PUBLISHERS = {"wikipedia.org": "Wikipedia", "wiktionary.org": "Wiktionary", "britannica.com": "Britannica", "nasa.gov": "NASA", "esa.int": "ESA",
              "jaxa.jp": "JAXA", "iau.org": "IAU", "eso.org": "ESO", "noaa.gov": "NOAA", "nih.gov": "NIH", "who.int": "WHO",
              "un.org": "United Nations", "worldbank.org": "World Bank", "oecd.org": "OECD", "imf.org": "IMF",
              "unesco.org": "UNESCO", "nationalgeographic.com": "National Geographic", "si.edu": "Smithsonian",
              "nhm.ac.uk": "Natural History Museum", "amnh.org": "AMNH", "metmuseum.org": "The Met",
              "britishmuseum.org": "British Museum", "iranicaonline.org": "Encyclopaedia Iranica", "etymonline.com": "Etymonline", "oed.com": "Oxford English Dictionary",
              "merriam-webster.com": "Merriam-Webster", "quran.com": "Quran.com", "ourworldindata.org": "Our World in Data",
              "iucnredlist.org": "IUCN Red List", "royalsociety.org": "Royal Society", "nature.com": "Nature",
              "science.org": "Science", "ons.gov.uk": "ONS", "census.gov": "US Census Bureau", "usgs.gov": "USGS",
              "cia.gov": "CIA World Factbook", "nps.gov": "US National Park Service", "jpl.nasa.gov": "NASA JPL",
              "loc.gov": "Library of Congress", "smithsonianmag.com": "Smithsonian", "history.com": "History.com"}


def publisher(url: str) -> str | None:
    """The real publisher behind a source URL, from an allow-list (domain -> name); None for anything else, so an
    invented source name ('Balancing') can never reach the screen."""
    host = (re.match(r"^https?://([^/]+)", url or "") or [None, ""])[1].lower().split(":")[0]
    for dom in sorted(PUBLISHERS, key=len, reverse=True):
        if host == dom or host.endswith("." + dom):
            return PUBLISHERS[dom]
    return None


def reliable(url: str) -> bool:
    """A source that blocks automated reading (403) still counts when it is on a well-known reliable domain."""
    return bool(RELIABLE.match(url or ""))


def quran_verse(ref: str) -> dict | None:
    """Arabic (Uthmani) + Sahih International English for 'surah:ayah' from api.alquran.cloud."""
    m = re.fullmatch(r"\s*(\d{1,3}):(\d{1,3})\s*", ref or "")
    if not m:
        return None
    url = f"https://api.alquran.cloud/v1/ayah/{m.group(1)}:{m.group(2)}/editions/quran-uthmani,en.sahih"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=20) as r:
            js = json.loads(r.read())
        ar, en = js["data"][0], js["data"][1]
        return {"arabic": ar["text"].strip(), "english": re.sub(r"\s+", " ", en["text"]).strip(),
                "ref": f"Quran {m.group(1)}:{m.group(2)} (Sahih International)", "surah": ar["surah"]["englishName"]}
    except Exception:
        return None


def bukhari(ref: str, quote: str) -> dict | None:
    """A Sahih al-Bukhari hadith the Short may show: the number must exist and `quote` must be one unbroken, word-for-word
    piece of its published English text (never the model's memory). Bukhari only: its numbers match sunnah.com, while the
    Sahih Muslim numbers in this data set are a different count and would point at the wrong hadith."""
    m = re.fullmatch(r"\s*(?:sahih\s+)?(?:al-)?bukhari[\s:#]*(\d{1,4})\s*", ref or "", re.I)
    words = lambda s: re.findall(r"[a-z0-9']+", re.sub(r"[`‘’]", "'", (s or "").lower()).replace("\ufdfa", " "))  # noqa: E731
    want = words(quote)
    if not m or not 4 <= len(want) <= 25:
        return None
    n = int(m.group(1))
    url = f"https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api@1/editions/eng-bukhari/{n}.json"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=20) as r:
            h = json.loads(r.read())["hadiths"][0]
    except Exception:
        return None
    if int(h["hadithnumber"]) != n or f" {' '.join(want)} " not in f" {' '.join(words(h['text']))} ":
        return None
    return {"arabic": "", "english": re.sub(r"\s+", " ", quote).strip().strip("\"“”"), "ref": f"Sahih al-Bukhari {n}",
            "url": f"https://sunnah.com/bukhari:{n}", "full": re.sub(r"\s+", " ", h["text"]).strip()}


def hadith_for(cli, topic, got, rules, result) -> dict | None:
    """The fetched hadith, once both fact checkers agree the excerpt is fair to the whole text and fits the channel rules."""
    h = bukhari(got.get("hadith_ref", ""), got.get("hadith_quote", ""))
    if h is None or len(h["english"]) > 150:
        result["hadith_skipped"] = got.get("hadith_ref")
        return None
    side = {}   # its own record: a doubt here drops the hadith, never the Short's facts
    doubts = check_facts(cli, topic, [{"claim": f"{h['ref']} contains these words, the excerpt is not misleading out of its "
                                                f"context, and it is about this topic: \"{h['english']}\"",
                                       "source_name": "Sahih al-Bukhari, sunnah.com", "quote": h["full"]}], rules, side)
    if doubts:
        result["hadith_skipped"] = {"ref": h["ref"], "doubts": doubts}
        return None
    return h


# ------------------------------------------------------------------ steps
def beats_retry(cli, p: str, check, fresh: int = 2) -> dict:
    """The beat sheet of a topic whose facts already passed: step_fb, then up to `fresh` new free drafts that are told what
    the code rejected (owner rule: retry $0 steps; hold batch 3 lost IH Aldebaran/al-Idrisi and EV Bennu to hold-time
    rules after three repairs of one draft)."""
    try:
        return step_fb(cli, "beats", p, BEATS_SCHEMA, max_tokens=9000, check=check)
    except StepFailed as e:
        last = e
    for _ in range(fresh):
        print(f"beats: fresh draft after {str(last)[:160]}", flush=True)
        try:
            return cli.json_step("beats", p + "\n\nAn earlier draft was rejected by the code checks: " + str(last)[:1500] +
                                 "\nWrite a NEW draft that keeps every rule. Before replying, count the spoken words of each "
                                 "static beat (hook, icon, name card, bignum, quote, verdict: at most 8) and of the takeaway (at "
                                 "most 14); move longer explanations onto compare, scale, map, timeline or people beats.",
                                 BEATS_SCHEMA, max_tokens=9000, check=check)
        except StepFailed as e:
            last = e
    raise last


def step_fb(cli, step: str, prompt: str, schema: dict, **kw):
    """The cheap model first (llm_config step), then the step's '<step>_fb' model once if the cheap one fails validation."""
    try:
        return cli.json_step(step, prompt, schema, **kw)
    except StepFailed as e:
        if f"{step}_fb" not in cli.cfg["steps"]:
            raise
        print(f"{step}: cheap model failed ({str(e)[:120]}); using {cli.cfg['steps'][step + '_fb']}", flush=True)
        return cli.json_step(f"{step}_fb", prompt, schema, **kw)


_LESSONS: dict[str, str] = {}


def lessons_for(key: str) -> str:
    """Why this channel's recent Shorts failed (lab/kit/lessons.py, written by scripts/lab_retry.py); read once per run."""
    if key not in _LESSONS:
        import lessons
        _LESSONS[key] = lessons.prompt(key)
    return _LESSONS[key]


def pick_topics(cli, key, text, used, suggestions=()) -> list[dict]:
    sch = {"type": "object", "required": ["topics"], "properties": {"topics": {"type": "array", "items": {
        "type": "object", "required": ["topic", "format"], "properties": {"topic": {"type": "string"}, "format": {"type": "string"},
                                                                        "from_suggestion": {"type": "string"}}}}}}
    sug = [x for x in suggestions if x.strip().lower() not in used]

    def ok(o):
        t = [x["topic"].strip().lower() for x in o["topics"]]
        bad = [x.get("from_suggestion") for x in o["topics"] if x.get("from_suggestion") and x["from_suggestion"] not in sug]
        return [f"'{x}' was used before" for x in t if x in used] + (["give 5 different topics"] if len(set(t)) < 5 else []) + \
            [f"from_suggestion {x!r} must be copied exactly from the topic ideas list, or ''" for x in bad]
    extra = ("\nTopic ideas from viewer comments and from what people search for on YouTube: " + json.dumps(sug, ensure_ascii=False) + ". Put the ones that fit this "
             "channel's brief and rules AND are well documented first (you may tighten the wording into a short noun phrase), and "
             "set from_suggestion to the idea text exactly as given; skip any that do not fit. Other topics: from_suggestion ''."
             ) if sug else ""
    got = step_fb(cli, "topic", (
        f"{text}\n\nPick 5 topics for today's 35-second Short on this channel, best first. Each must be one specific, "
        "surprising, well-documented thing (a named place, object, animal, event, word or person) whose key facts are "
        "settled and easy to check in an encyclopaedia, with at least one concrete number or date" + (
            "" if not MIN_MEASURED.get(key, 2) else f" and at least {MIN_MEASURED.get(key, 2)} measured quantit"
            f"{'y' if MIN_MEASURED.get(key, 2) == 1 else 'ies'} on its encyclopaedia page (a count, size, distance, weight, "
            "amount or percentage; dates alone are not enough)") + ". No current news, no "
        "politics, nothing disputed. Avoid topics whose hook is an exact speed, record, 'fastest/biggest/strongest' ranking or a "
        "measurement that sources quote differently (animal speeds, bite forces, top records): fact checkers reject those. "
        "Prefer how/why mechanisms, named discoveries, structures and dates. Prefer what many people search for. Each topic: a short noun phrase (<= 60 chars) + its "
        f"format. Never use: {', '.join(used[-200:]) or 'nothing yet'}." + extra + lessons_for(key)), sch, max_tokens=2500, check=ok)
    return got["topics"][:5]


YEAR_NOTE = {"worldinnumbers": " A figure that changes over time (people, money, prices, output, shares, rankings) needs its year, so for those pick figures whose page sentence itself "
                                "states the year ('As of 2023, ...', 'In the 2021 census, ...'); a year you add yourself ('As of 2023' when the page does not say it) is "
                                "not on the page and the fact is dropped. Figures from tables or infoboxes cannot be quoted."}
YEAR_RE = re.compile(r"\b(1[5-9]|20)\d\d\b")
# Round 13: 'A day on Venus', the Great Pyramid's blocks and Angkor Wat's area were all refused for having no year, and the
# slot stayed empty. Only figures that change need one; a figure counts as fixed only when it clearly is a physical size.
CHANGING = re.compile(r"\b(population|people|inhabitants|residents|speakers|users|visitors|tourists|passengers|workers|students|"
                      r"births?|deaths?|price[sd]?|costs?|gdp|income|wages?|salar(?:y|ies)|sales|sold|revenue|exports?|imports?|produc\w*|"
                      r"output|emissions?|consum\w*|shares?|per cent|percent|per capita|rate|average|annual(?:ly)?|per year|a year|each year|"
                      r"every year|record|rank\w*|largest|biggest|tallest|longest|highest|fastest|most|dollars?|euros?|pounds? sterling|"
                      r"usd|rupees?|currently|today|now|work\w*|spend\w*|farm\w*|crops?|wheat|rice|forests?|harvest\w*)\b|[$€£%]", re.I)
FIXED = re.compile(r"\d\s*-?\s*(?:(?:thousand|million|billion|trillion)\s+)?(?:square\s+|cubic\s+|light[\s-]+|earth\s+)?"
                   r"(?:m|km|cm|mm|metres?|meters?|kilomet(?:re|er)s?|centimet(?:re|er)s?|millimet(?:re|er)s?|feet|foot|ft|inch(?:es)?|"
                   r"miles?|hectares?|acres?|m²|km²|°\s*[CF]?|degrees?|km/h|mph|(?:\w+\s+)?(?:blocks?|stones?|steps?|columns?|bones?|moons?|teeth))(?![\w])", re.I)


# hours and tonnes are also statistics ('Japan 1,611 hours', 'China 900 million tonnes'): fixed only beside such a word
FIXED_IF = (re.compile(r"(?:\d|\b(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty))\s*-?\s*(?:\w+\s+){0,2}(?:seconds?|minutes?|hours?|days?|years?)\b", re.I),
            re.compile(r"\b(rotat\w*|turns?|spins?|orbits?|day length|solstice|equinox|daylight|sunlight|light|sunrise|circles?|planet|moon)\b", re.I)), (
            re.compile(r"\d\s*-?\s*(?:\w+\s+)?(?:kg|kilograms?|tonnes?|tons?|grams?|lit(?:re|er)s?)\b", re.I),
            re.compile(r"\b(weigh\w*|weight|mass|heavy|holds?|volume)\b", re.I))


_MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
CALENDAR = re.compile(rf"\b\d{{1,2}}(?:\s*(?:or|and|to|[-–])\s*\d{{1,2}})?\s+{_MONTH}\b|\b{_MONTH}\s+\d{{1,2}}(?:\s*(?:or|and|to|[-–])\s*\d{{1,2}})?\b(?!,?\s*\d)")


SPAN = re.compile(r"\byears?\s+(?:since|after|before)\b|\b(?:million|billion)\s+years\s+ago\b|\btimes\s+\w+\s+than\s+(?:the\s+)?(?:previous|earlier|older)\b", re.I)


# What the planet itself is made of ('fresh water is 2.5% of all water on Earth', 'oceans cover 70.8% of Earth') is a size, not
# a statistic: with a year demanded the writer made one up and every fact was dropped (water, 2026-12-18).
PLANET = re.compile(r"\b(?:(?:sea|salt|fresh|ground)?\s?water|ocean\w*|lakes?|rivers?|glaciers?|ice\s(?:caps?|sheets?)|seawater|salinity|atmosphere|crust|mantle|core)\b", re.I)
PLANET_OF = re.compile(r"\b(?:on|of|in|the)?\s?(?:Earth|planet)(?:'s|’s)?\b|\b(?:total|average)\s+(?:volume|salinity|depth)\b|\bkm\s?[3³](?!\w)|\bseawater\b", re.I)
HUMAN = re.compile(r"\b(people|population|inhabitants|residents|use[ds]?|users?|using|price[sd]?|costs?|sold|sales|produc\w*|consum\w*|farm\w*|crops?|"
                   r"irrigat\w*|drink\w*|plastic\w*|emissions?|warm\w*|melt\w*|loses?|lost|ris(?:e[sn]?|ing)|per year|a year|each year|every year|annual\w*|"
                   r"countr(?:y|ies)|currently|today|now|carbon|co2|acid\w*|forests?|fish\w*|temperatures?)\b|[$€£]", re.I)


def needs_year(text: str) -> bool:
    """A latitude ('23°26′ N') never changes. A figure that changes over time, or one code cannot tell is fixed, must carry its year."""
    text = CALENDAR.sub("that day", text)   # 'the winter solstice falls on December 21 or 22' is the same every year
    if SPAN.search(text):      # 'in the 12,000 years since farming began', 'eight times higher than previous estimates': says its own when
        return False
    if not re.search(r"\d", text) and re.search(r"\b(solstice|equinox)\b", text, re.I):
        return False
    if PLANET.search(text) and PLANET_OF.search(text) and not HUMAN.search(text):
        return False
    fixed = FIXED.search(text) or re.search(r"\d\s*°\s*\d", text) or any(unit.search(text) and word.search(text) for unit, word in FIXED_IF)
    return bool(CHANGING.search(text) or not fixed)


def undated(facts: list[dict]) -> list[str]:
    return [f["claim"] for f in facts if _measured(f["claim"]) and not YEAR_RE.search(f["claim"]) and needs_year(f["claim"])]


def figure_facts(side: dict, facts: list[dict]) -> list[dict]:
    """The facts that give the figure shown on one side of a compare/scale."""
    nums = _digits(str((side or {}).get("display", ""))) | ({f"{side['value']:g}"} if isinstance((side or {}).get("value"), (int, float)) else set())
    return [f for f in facts if nums & _digits(f["claim"])]


def side_needs_year(v: dict, facts: list[dict]) -> bool:
    got = [figure_facts(v.get(k) or {}, facts) for k in "ab"]
    return any(not g or any(needs_year(f["claim"]) for f in g) for g in got)
# origin stories need a when (round 8: "Why we say amen" had no date at all and the judge failed the finished video)
DATED = {"whereitallbegan"}
DATE_RE = re.compile(r"\b1\d{3}s?\b|\b20\d\ds?\b|\b\d[\d,]*\s*(?:BCE?|CE|AD)\b|\bAD\s*\d+|"
                     r"\b(?:\d+(?:st|nd|rd|th)|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|"
                     r"thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|twentieth)[\s-]+(?:century|centuries|millennium)\b|"
                     r"\b\d[\d,]*\s+years\s+ago\b", re.I)


def _dated(facts: list[dict]) -> bool:
    return any(DATE_RE.search(f["claim"]) for f in facts)


def page_facts(topic: dict, pages: dict[str, str], per_page: int = 14, plain: bool = False) -> str:
    """Real sentences with figures from the pages already loaded, closest to the topic first: a retry that picks from these
    cannot invent a fact the page does not state (round 9 honey: nine invented or misplaced facts in three tries)."""
    want = set(FG.content(topic["topic"]))
    out = []
    for url, page in pages.items():
        scored = []
        for i, t in enumerate(FG.sentences(page)):
            if 40 <= len(t) <= (700 if "wiktionary.org" in url else 260) and (plain or re.search(r"\d", re.sub(r"\[\d+\]", "", t))):   # plain: how a thing works has no figure
                scored.append((2 * sum(w in want for w in set(FG.content(t))) + bool(_measured(t)), -i, t))
        top = sorted(scored, reverse=True)[:per_page]
        if top:
            out.append(f"On {url}:\n" + "\n".join(f"- {t}" for _, _, t in sorted(top, key=lambda x: -x[1])))
    return "\n".join(out)[:7000]


def get_facts(cli, key, text, topic, strict, objections=None, prev=None, on_page: str = "") -> dict:
    extra = ("\nHadith: if (and only if) one Sahih al-Bukhari hadith is directly and plainly about this topic, give hadith_ref as "
             "'bukhari:N' (its sunnah.com number) and hadith_quote = 4-25 words copied exactly, unbroken, from its English text; "
             "otherwise both ''. Code fetches the hadith and drops it when the words differ. Never put hadith in the facts, never "
             "use one about rulings, punishments, sects, end times or miracles of science. If (and only if) one Quran verse is directly and plainly about this "
             "topic's theme, give quran_ref as 'surah:ayah' (a short verse, under 25 words in English); otherwise ''. "
             "Never claim a verse predicted science.") if strict else "\nquran_ref: ''."
    p = (f"{text}\n\nTopic: {topic['topic']} ({topic['format']}).\nGive 3-5 facts for a 35-second Short. Each fact: one short "
         "plain sentence with a concrete number, size or date; at least two facts state the topic's own main point (a punch: how hard, "
         "how fast, how it is thrown), not side details of the same animal, place or thing; a thing named after a person: one fact says what that person did for it; source_name = a reliable named source (encyclopaedia, "
         "museum, university, official statistics, UNESCO, NASA); source_url = the exact page on that source that states "
         "it (prefer an English Wikipedia article URL that really exists: its text is read by code; UNESCO World Heritage "
         "pages (whc.unesco.org) also load; never use britannica.com, iranicaonline.org, metmuseum.org or news sites: they "
         "block the reader and the fact is lost). Only settled facts that any "
         "encyclopaedia agrees on; round numbers the way the source does. Code then looks for the sentence on that page "
         "that states each fact and DROPS any fact whose numbers or words are not on the page: so state numbers exactly as "
         "the page does (keep its 'about', 'over', 'up to', ranges and units), never compute your own ratios, spans or "
         "distances, and never write first/only/oldest/largest/record unless the page says it. quote = that sentence copied "
         "from the page if you know it, else ''. subject = the thing the fact's number describes (1-4 words, e.g. 'egg "
         "white', 'Enceladus', 'Usain Bolt'). For a distance between two places also give from_place and to_place "
         "('Town, Country')." + extra + YEAR_NOTE.get(key, "") + lessons_for(key))
    if objections:
        p += ("\n\nYour last facts were:\n" + json.dumps(prev, ensure_ascii=False) + "\nFact checkers objected:\n" +
              json.dumps(objections, ensure_ascii=False) + "\nRemove or correct every doubted fact; keep only what is certain.")
    if on_page:
        p += ("\n\nThese sentences really are on the source pages. Build the facts from the ones that are about the topic "
              "(quote = the sentence exactly, source_url = its page); a fact that is in none of them will be dropped:\n" + on_page)
    told = []

    def fcheck(o):
        e = [] if 3 <= len(o["facts"]) <= 6 else ["give 3-6 facts"]
        measured = [f for f in o["facts"] if _measured(f["claim"])]
        u = undated(o["facts"]) if key == "worldinnumbers" else []
        left = [f for f in measured if f["claim"] not in u]   # undated figures are dropped later; complain only if too few are left
        # said once: the rounds after this one drop what is still undated and ask again (trees on Earth, 2026-12-18: a second miss here
        # threw the whole topic away with '3.04 trillion' already found on its page)
        if u and not told and (len(o["facts"]) - len(u) < 3 or len(left) < MIN_MEASURED.get(key, 2)):
            e.append("a figure that changes over time must state its year (or 'as of <year>'), e.g. 'In 2023, ...': "
                     + "; ".join(c[:90] for c in u[:3]))
            told.append(1)
        if len(measured) < MIN_MEASURED.get(key, 2):   # the judge blocked a Short whose only number was a year
            e.append(f"at least {MIN_MEASURED.get(key, 2)} facts must give a measured quantity (size, speed, count, "
                     "distance, %), not only a year")
        if key in DATED and not _dated(o["facts"]):
            e.append("at least one fact must say WHEN it began (a year or century its page states, e.g. 'In 1886, ...')")
        return e
    return cli.json_step("facts", p, FACTS_SCHEMA, max_tokens=3000, check=fcheck)


def check_facts(cli, topic, facts, rules, result, steps=("verify2", "verify")) -> list[dict]:
    """Both checkers must agree with every fact. Returns the doubts (empty = all agreed)."""
    lines = []
    for i, f in enumerate(facts):
        seen = f' [the source page says: "{f["quote"]}"]' if f.get("quote") else ""
        where = f' [it stands in the passage: "{f["context"]}"]' if f.get("context") else ""
        lines.append(f"{i + 1}. {f['claim']} (source: {f['source_name']}){seen}{where}")
    doubts = []
    for step in steps:
        items = cli.json_step(step, (
            f"You are a strict fact checker for a short educational video about: {topic['topic']}.\n{rules}\n"
            "For each numbered fact answer agree=true only if it is correct as stated, settled (no serious dispute) and "
            "fairly attributed to that kind of source (Wikipedia, Britannica and official statistics count as reliable); numbers must "
            "match the established figure (rounding is fine); a measured figure that names the species, place or study it was measured "
            "on is not wrong because others were measured differently; a claim that mixes two definitions (land vs total area) is wrong. "
            "Each fact shows the sentence code copied from its source page: agree=false when the claim says more than that "
            "sentence (a detail, a 'first', a cause, a popular legend the sentence does not state), or when the sentence itself "
            "is outdated or a known myth. The passage shows WHICH place, thing or person the sentence describes: agree=false "
            "when the claim does not name it or moves it to another one (a figure from the section on Egypt told about "
            "Iran). Code found the sentence word for word on the page: the passage is only the text just before it, so never answer "
            "false because the passage does not repeat the sentence. If unsure, agree=false. Short note.\n" + "\n".join(lines)), VSCHEMA, max_tokens=5000 if step == "verify2" else 3000)["items"]
        if sorted(x["n"] for x in items) != list(range(1, len(facts) + 1)):
            raise StepFailed(f"{step} did not check every fact")
        doubts += [{"by": step, "fact": facts[x["n"] - 1]["claim"], "note": x["note"]} for x in items if not x["agree"]]
        if doubts:   # the free checker goes first, so a doubt there costs nothing
            break
    result.setdefault("fact_checks", []).append({"topic": topic["topic"], "doubts": doubts})
    return doubts


# facts that must carry a measured quantity (not only a year). Where It All Began tells dated origins (map + timeline):
# one measured number is enough there (the facts rule failed 7 attempts, WIAB topics mostly rest on dates)
# how things work, animal powers and origins need none: "How a pin tumbler lock works" was lost for having no number (2026-12-18)
MIN_MEASURED = {"islamheritage": 0, "whereitallbegan": 0, "hiddenpowers": 0, "howitworksdrawn": 0, "escapevelocity": 1}


def _measured(claim: str) -> bool:
    return bool(re.search(r"\d", re.sub(r"\b(1[0-9]|20)\d\d\b|\b\d{1,4}\s*(BC|BCE|AD|CE)\b", "", claim)))


_GEO: dict[str, tuple[float, float] | None] = {}


def geocode_place(name: str) -> tuple[float, float] | None:
    if name not in _GEO:
        time.sleep(1.1)   # Nominatim: at most one request a second
        _GEO[name] = geocode(name, "")
    return _GEO[name]


def ground_facts(cli, topic, facts: list[dict], result: dict, geo=None) -> tuple[list[dict], list[dict]]:
    """The deterministic fact gate (lab/explain/factgate.py). Each fact needs a quote found verbatim on its fetched page
    that carries every number of the claim; first a code search of the page, then ONE free model call copies the sentence
    for the rest (and may only narrow the claim to what that sentence says), then the gate decides. Returns (kept, dropped)."""
    geo = geo or geocode_place
    kept, dropped, todo = [], [], []
    for f in facts:
        page = f.get("_page")
        if not page:
            dropped.append({"fact": f["claim"], "why": f"source page did not load: {f['source_url']} "
                                                       f"({_FETCH_ERR.get(f['source_url'], 'unknown')})"})
            continue
        q0 = FG.snap_quote(f.get("quote"), page)
        q = q0 if q0 and not FG.gate(f["claim"], q0, page) else FG.find_quote(f["claim"], page)
        if q:
            kept.append({**f, "quote": q})
        else:
            todo.append(f)
    if todo:
        blocks = [f"{i + 1}. FACT: {f['claim']}\n   PASSAGES FROM ITS SOURCE PAGE: {FG.passages(f['claim'], f['_page'])}"
                  for i, f in enumerate(todo)]
        try:
            got = cli.json_step("ground", (
                f"Topic: {topic['topic']}. For each numbered fact you get passages copied from its source page. For each: n; "
                "quote = ONE sentence (or two consecutive sentences) copied EXACTLY, character for character, from those "
                "passages, that states the fact; claim = the fact rewritten to say ONLY what the quote says: every number "
                "exactly as the quote gives it (same unit; keep 'about', 'over', 'up to', 'between', 'estimated'), no "
                "first/only/oldest/largest/record unless the quote says it, keep 'believed/traditionally/disputed' if the "
                "quote has it, no ratio, span or distance the quote does not state; subject = what the number describes "
                "(1-4 words); drop = true when the passages do not state the fact.\n\n" + "\n\n".join(blocks)),
                GROUND_SCHEMA, max_tokens=5000)["items"]
        except StepFailed as e:
            got = []
            result.setdefault("ground_errors", []).append(str(e)[:200])
        by_n = {x["n"]: x for x in got if isinstance(x.get("n"), int)}
        for i, f in enumerate(todo):
            g = by_n.get(i + 1) or {"drop": True}
            claim = (g.get("claim") or f["claim"]).strip()
            gq = FG.snap_quote(g.get("quote", ""), f["_page"]) or g.get("quote", "")
            why = ["the model found no supporting sentence"] if g.get("drop") else FG.gate(claim, gq, f["_page"])
            if why and not g.get("drop") and as_claim(gq) and not FG.gate(as_claim(gq), gq, f["_page"]):
                claim, why = as_claim(gq), []   # the source's own sentence as the claim (a qualifier such as 'around a
                # nominal 2.45 GHz' the rewrite dropped stays; a/hiwd microwave lost its only frequency fact to that)
            if why:
                dropped.append({"fact": f["claim"], "why": "; ".join(why)[:300]})
            else:
                kept.append({**f, "claim": claim, "quote": gq, "subject": g.get("subject") or f.get("subject", ""),
                             "grounded_from": f["claim"] if claim != f["claim"] else None})
    final = []
    for f in kept:   # distances between two named places: computed from coordinates, never trusted from the model
        why, info = FG.distance_problems(f["claim"], f, geo)
        if info:
            result.setdefault("distances", []).append(info)
        if why:
            dropped.append({"fact": f["claim"], "why": why[0]})
        else:
            final.append({**f, "context": FG.context(f.get("quote") or "", f["_page"])})
    result.setdefault("fact_gate", []).append({"topic": topic["topic"], "kept": [f["claim"] for f in final],
                                               "dropped": dropped})
    return final, dropped


def facts_for(cli, key, text, topic, strict, result, need: str = "", had: list[dict] | None = None) -> tuple[list[dict], dict | None]:
    """need: what the first set of facts (had) did not say ('how the gauge measured the flood'); looked up on their pages."""
    # lines marked [script] tell the writer how to tell it; the checkers took 'no inventor line' as a reason to doubt a true fact about
    # the Yale lock and the topic was lost (2026-12-18)
    told = (HERE / "channels" / key / "beliefs.md").read_text()
    rules = ("Channel rules (any fact that breaks them: agree=false):\n" + "\n".join(x for x in told.splitlines() if "[script]" not in x))
    pages: dict[str, str] = {}
    if need:   # round 15 nilometer: five facts on who and when, none on how it measured, though its page says it
        pages = {u: t for u in {f["source_url"] for f in had or []} if (t := fetch_text(u))}
        asked = {**topic, "topic": f"{topic['topic']}. {need}"}
        got = get_facts(cli, key, text, topic, strict, [{"fact": "-", "note": "these facts leave the viewer's question open. Add 2-3 facts "
                        f"that answer it (keep the best of the others): {need}"}], [f["claim"] for f in had or []], page_facts(asked, pages, 20, plain=True))
    else:
        got = get_facts(cli, key, text, topic, strict)
    sure: list[dict] = []   # quoted on their page and not doubted: kept when another fact sends the set back
    # (mantis shrimp punch, 2026-12-18: its good force facts were dropped with a doubted one, the next sets were about its eyes)
    for attempt in (1, 2, 3):   # a third look costs one free call; a lost topic costs the slot (round 6: hiwd lost 3 of 3)
        facts, unnamed = [], []
        for f in got["facts"]:
            if publisher(f["source_url"]) is None:   # the screen and description could not name it (r17 worldinnumbers:
                # judge 62 'timeanddate.com is not on the approved source list ... no source, no number')
                unnamed.append({"fact": f["claim"], "why": f"source {f['source_url'][:60]} is not a named reliable publisher; "
                                "use an encyclopaedia, a statistics office, a space agency or a museum page"})
                continue
            page = fetch_text(f["source_url"])
            if page is None and not reliable(f["source_url"]):
                result.setdefault("dropped_sources", []).append(f["source_url"])
            if page:
                pages[f["source_url"]] = page
            facts.append({**f, "_page": page})
        facts, dropped = ground_facts(cli, topic, facts, result)
        dropped = unnamed + dropped
        facts = keep_sure(facts, sure)
        if unnamed:
            result.setdefault("unnamed_sources", []).extend(unnamed)
        short = []
        if len(facts) < 3:
            short.append(f"only {len(facts)} facts are stated on their source pages (need 3)")
        if sum(_measured(f["claim"]) for f in facts) < MIN_MEASURED.get(key, 2):
            short.append(f"fewer than {MIN_MEASURED.get(key, 2)} quoted facts give a measured quantity")
        if key == "worldinnumbers":   # a figure whose source sentence dates it: the sentence itself is the claim
            # (b/win Burj Khalifa: heights were quoted, their years sat in the same sentences but not in the claims)
            facts = [{**f, "claim": as_claim(f["quote"]), "grounded_from": f["claim"]}
                     if _measured(f["claim"]) and not YEAR_RE.search(f["claim"]) and YEAR_RE.search(f.get("quote") or "")
                     and as_claim(f.get("quote") or "") and _digits(f["claim"]) <= _digits(f["quote"]) else f for f in facts]
        if key == "worldinnumbers":
            late = set(undated(facts))   # an undated changing figure is never used; fixed sizes stand without a year
            dropped += [{"fact": c, "why": "a changing figure without its year"} for c in late]
            facts = [f for f in facts if f["claim"] not in late]
            if sum(bool(_measured(f["claim"])) for f in facts) < 2 or len(facts) < 3 and late:
                short.append("too few figures left: a figure that changes over time needs its year in the quoted sentence "
                             "(fixed sizes do not)")
        if key in DATED and facts and not _dated(facts):
            short.append("no quoted fact says when it began (quote a sentence that states a year or century)")
        if facts and lost_point(topic, facts):
            short.append(f"no quoted fact states the point of the topic itself ({topic['topic'][:120]!r}); quote the sentence that does")
        if short:
            if attempt < 3:
                sure = facts       # each stands in a quoted sentence of its page; the checkers still read them in the next round
                objections = [{"fact": d["fact"], "note": d["why"]} for d in dropped] + [{"fact": "-", "note": s} for s in short]
                lost = not facts or lost_point(topic, facts)
                if lost or any("did not load" in d["why"] for d in dropped):
                    found = more_pages(topic, dropped, pages)
                    pages = {**found, **pages}   # first in the prompt: page_facts cuts the end
                    result.setdefault("pages_found", []).append({"topic": topic["topic"], "pages": list(found)})
                got = get_facts(cli, key, text, topic, strict, objections, [f["claim"] for f in facts] +
                                [d["fact"] for d in dropped], page_facts(topic, pages, plain=lost))
                continue
            raise StepFailed(f"fact gate: {'; '.join(short)}; dropped {[(d['fact'][:60], d['why'][:90]) for d in dropped[:3]]}")
        doubts = check_facts(cli, topic, facts, rules, result)
        if doubts:
            facts, doubts = soften_doubted(cli, topic, facts, doubts, rules, result)
        rest = drop_doubted(key, topic, facts, doubts) if doubts else None
        if rest is not None:
            # the checkers agreed on every other fact (a doubt from the free checker: the paid one still reads the rest)
            more = [] if all(d["by"] == "verify" for d in doubts) else check_facts(cli, topic, rest, rules, result,
                                                                                    steps=("verify",))
            result.setdefault("doubted_dropped", []).append({"topic": topic["topic"], "dropped": doubts, "after": more})
            if not more:
                facts, doubts = rest, []
            else:
                doubts = more
        if not doubts and lost_point(topic, facts):
            doubts = [{"by": "code", "fact": topic["topic"], "note": "no checked fact is left that states the topic's own point"}]
        if not doubts:
            q = None
            if strict and (got.get("quran_ref") or "").strip():
                q = quran_verse(got["quran_ref"])
                if q is None or len(q["english"]) > 150 or len(q["arabic"]) > 120:   # too long to show: no verse today
                    result["quran_skipped"] = got["quran_ref"]
                    q = None
            if strict and q is None and (got.get("hadith_ref") or "").strip():   # one quote card per Short: verse or hadith
                q = hadith_for(cli, topic, got, rules, result)
            return [{k: v for k, v in f.items() if k != "_page"} for f in facts], q
        bad = {d["fact"] for d in doubts}
        sure = [f for f in facts if f["claim"] not in bad]
        if attempt < 3:
            got = get_facts(cli, key, text, topic, strict, doubts + [{"fact": d["fact"], "note": d["why"]} for d in dropped],
                            [f["claim"] for f in facts])
    raise StepFailed(f"fact doubts remain: {doubts[:3]}")


def keep_sure(facts: list[dict], sure: list[dict], most: int = 6) -> list[dict]:
    """The new facts plus the earlier undoubted ones they do not repeat (same quoted sentence or same claim); they are checked again."""
    seen = {x for f in facts for x in (f["claim"], f.get("quote")) if x}
    return facts + [f for f in sure if f["claim"] not in seen and f.get("quote") not in seen][:max(0, most - len(facts))]


def as_claim(quote: str, limit: int = 220) -> str:
    """A verbatim source sentence used as the claim itself (short enough to narrate from), else ''."""
    q = re.sub(r"\s*\[\d+\]", "", (quote or "").strip())
    return q if 20 <= len(q) <= limit else ""


def soften_doubted(cli, topic, facts, doubts, rules, result) -> tuple[list[dict], list[dict]]:
    """A doubted fact says more than its source sentence (wiab quarantine: 'Italian quaranta giorni' where the page says
    Venetian quarantena): its claim becomes the quoted sentence itself, and ONLY those changed facts are checked again.
    Returns (facts, doubts left); a fact without a usable quote keeps its doubt (then drop_doubted decides)."""
    bad = {d["fact"] for d in doubts}
    new, changed, keep = [], [], []
    for f in facts:
        q = as_claim(f.get("quote", ""))
        if f["claim"] in bad and q and q != f["claim"] and (not f.get("_page") or not FG.gate(q, f["quote"], f["_page"])):
            g = {**f, "claim": q, "softened_from": f["claim"]}
            new.append(g)
            changed.append(g)
        else:
            new.append(f)
    keep = [d for d in doubts if d["fact"] not in {c["softened_from"] for c in changed}]
    if not changed:
        return facts, doubts
    again = check_facts(cli, topic, changed, rules, result)
    result.setdefault("softened", []).append({"topic": topic["topic"], "facts": [{"from": c["softened_from"], "to": c["claim"]}
                                                                                for c in changed], "after": again})
    return new, keep + again


def core_facts(topic: dict, facts: list[dict]) -> list[dict]:
    """The facts the topic stands on: any fact carrying a number of the topic line, and the fact closest to its words."""
    tw = set(FG.content(topic.get("topic", "")))
    tn = _digits(topic.get("topic", ""))
    core = [f for f in facts if tn & _digits(f["claim"])]
    if facts and tw:
        best = max(facts, key=lambda f: sum(FG._has(w, set(FG.content(f["claim"] + " " + (f.get("subject") or ""))))
                                            for w in tw))
        if best not in core:
            core.append(best)
    return core


def topic_word(topic: dict) -> str:
    """'clue' from "The word 'clue' — from a ball of thread in Greek myth"; '' for a topic that is not about a word."""
    m = re.search(r"\b(?:word|term|name|phrase)\s+['\"‘’“”]([^'\"‘’“”]{2,30})['\"‘’“”]", topic.get("topic", ""), re.I)
    return m.group(1).strip().lower() if m else ""


def says_word(word: str, text: str) -> bool:
    return bool(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text.lower()))


def lost_point(topic: dict, facts: list[dict]) -> bool:
    """True when the topic promises a figure and no surviving fact is about it. Round 12: 'The Sun loses 4 million tonnes
    every second' lost that fact at the gate and became a Short made of leftovers (the metre, a probe, a sunspot cycle)."""
    if (w := topic_word(topic)) and not any(says_word(w, f["claim"]) for f in facts):
        return True   # r44: the word 'clue' became a Short about Theseus that never says 'clue'
    line = re.sub(r"\([^)]*\)", " ", topic.get("topic", ""))
    want = {float(x) for x in _digits(line) if re.fullmatch(r"\d+(\.\d+)?", x) and not re.fullmatch(r"1[0-9]{3}|20\d\d", x)}
    want |= {float(x) for x in _word_numbers(line)}
    if not want:
        # r43: 'Hours of daylight in London on the winter solstice' lost its 7 h 50 min at the gate and never said a number
        m = re.match(r"\W*(hour|minute|second)s of\b", line, re.I)
        names = {w.lower() for w in re.findall(r"\b[A-Z][a-z]{2,}", line[m.end():])} if m else set()
        if not m:
            # r45: 'Sahara dust fertilizes the Amazon' lost its one dust fact to a dead link and became a Short about rising
            # air. Measured on 11 saved Shorts: that one shared 1 of 4 topic words, every good one at least half
            words = {w for w in FG.content(line) if not re.search(r"\d", w)}
            texts = [set(FG.content(f["claim"] + " " + (f.get("subject") or ""))) for f in facts]
            # and a name in the topic (Amazon) that no fact mentions: 'Days of the week named after gods' has facts about Thor
            gone = [n for n in re.findall(r"(?<=\w )[A-Z][a-z]{2,}", line) if not any(n.lower() in f["claim"].lower() for f in facts)]
            return bool(gone) and len(words) >= 3 and not topic_word(topic) and all(sum(FG._has(w, t) for w in words) < 2 for t in texts) \
                and sum(any(FG._has(w, t) for t in texts) for w in words) < 0.4 * len(words)
        return not any(
            (re.search(rf"\d[\d.,]*[\s-]*(?:\w+\s+)?{m.group(1)}s?\b", f["claim"], re.I) or
             any(re.search(rf"\b{w}\s+{m.group(1)}s?\b", f["claim"], re.I) for w in list(_UNITS_W) + list(_TENS_W)))
            and (not names or any(n in f["claim"].lower() for n in names)) for f in facts)
    words = {w for w in FG.content(line) if not re.search(r"\d", w)}
    for f in facts:
        have = {float(x) for x in _digits(f["claim"]) | set(_word_numbers(f["claim"])) if re.fullmatch(r"\d+(\.\d+)?", x)}
        shared = sum(FG._has(w, set(FG.content(f["claim"] + " " + (f.get("subject") or "")))) for w in words)
        if any(abs(a - b) <= 0.1 * a for a in want for b in have) or (words and shared >= max(2, 0.6 * len(words))):
            return False
    return True


def drop_doubted(key: str, topic: dict, facts: list[dict], doubts: list[dict]) -> list[dict] | None:
    """One or two doubted side facts are dropped instead of the whole topic (hold batch 3: three channels lost all
    topics to a single borderline doubt each). None = reject the topic: the core fact is doubted, more than two are,
    or too few checked facts (3, the measured / dated minimums) remain."""
    bad = {d["fact"] for d in doubts}
    if not bad or len(bad) > 2 or any(f["claim"] in bad for f in core_facts(topic, facts)):
        return None
    rest = [f for f in facts if f["claim"] not in bad]
    if len(rest) < 3 or sum(_measured(f["claim"]) for f in rest) < MIN_MEASURED.get(key, 2):
        return None
    if key == "worldinnumbers" and (undated(rest) or sum(bool(_measured(f["claim"])) for f in rest) < 2):
        return None
    if key in DATED and not _dated(rest):
        return None
    return rest


SMALL_COUNTS = {"1", "2", "3", "4", "5", "10"}   # 'two people', 'one word': only as bare counts, never as a measure
UNIT_AFTER = re.compile(r"\s*(%|percent|mm\b|cm\b|m\b|km|kg|g\b|mg\b|t\b|tons?\b|tonnes?\b|lbs?\b|pounds?\b|ounces?|oz\b|"
                        r"s\b|sec|seconds?|minutes?|min\b|hours?|hrs?\b|h\b|days?\b|weeks?|months?|years?|yrs?\b|°|degrees?|"
                        r"mph|m/s|times\b|x\b|×|met(er|re)s?|kilomet|miles?|mi\b|feet|foot|ft\b|inch|litres?|liters?|ml\b|gallons?|"
                        r"hz|ghz|mhz|watts?|kw\b|volts?|bn\b|billion|million|thousand|light|au\b|millimet|centimet|grams?|kilogram)", re.I)
DERIVED_AFTER = re.compile(r"\s*(times|x\b|×|more|less|fewer|longer|shorter|older|younger|bigger|larger|smaller|faster|slower|"
                           r"heavier|lighter|higher|lower|later|earlier|apart|years?\s+(later|apart|earlier|after|before|on|ago))", re.I)
NO_NUMBER_KEYS = {"icon", "type", "lat", "lon", "variant", "stamp", "quran"}


def _visual_texts(v) -> list[tuple[str, str]]:
    """(key, text) for every string a visual shows (map coordinates, icon names and raw bar values excluded)."""
    out = []
    if isinstance(v, dict):
        for k, x in v.items():
            if k in NO_NUMBER_KEYS:
                continue
            if isinstance(x, str):
                out.append((k, x))
            else:
                out += [(f"{k}.{k2}", t) for k2, t in _visual_texts(x)]
    elif isinstance(v, list):
        for x in v:
            out += _visual_texts(x)
    return out


HEDGE = r"(?:about|approximately|approx\.?|around|roughly|nearly|almost|over|more than|up to|at least|some|estimated|between|less than|under)"


def overclaim_errors(o: dict, facts: list[dict]) -> list[str]:
    """Round 9 comet: 'approximately 60 km/s' became 'every fragment hit at 60 km/s'. 'every / always / never' only when a
    fact says so, and a number every fact hedges is hedged at least once in the Short."""
    ft = " ".join(f["claim"] + " " + (f.get("quote") or "") for f in facts)
    errs, spoken = [], ""
    for i, b in enumerate(o.get("beats") or []):
        v = b.get("visual") or {}
        texts = re.split(r"(?<=[.?!])\s+", b.get("say") or "") + [str(v.get(k) or "") for k in ("text", "label")]
        spoken += " " + " ".join(texts)
        for t in texts:
            m = re.search(r"\b(every|always|never)\b", t, re.I)
            if m and not t.strip().endswith("?") and not re.search(r"\b(every|each|all|always|never|none|no)\b", ft, re.I):
                errs.append(f"beat {i + 1}: no fact says {m.group(1).lower()!r}; say only what the facts say")
                break
    # round 9 galaxy: 'this galaxy' was never named, and a 25-word quote card stood for 3 seconds
    subjects = [set(FG.content(f["subject"])) for f in facts if f.get("subject")]
    if subjects and o.get("beats") and not any(w in spoken.lower() for ws in subjects for w in ws):
        errs.append(f"say the subject's name out loud once ({next(f['subject'] for f in facts if f.get('subject'))})")
    for i, b in enumerate(o.get("beats") or []):
        v = b.get("visual") or {}
        if v.get("type") == "quote" and not v.get("quran") and len(str(v.get("text") or "").split()) > 14:
            errs.append(f"beat {i + 1}: a quote card holds at most 14 words; shorten it to the key words or show a picture")
        # round 12 Philae: a sentence the model wrote itself stood in quotation marks with 'Wikipedia' under it
        if v.get("type") == "quote" and not v.get("quran") and str(v.get("text") or "").strip():
            said = re.sub(r"\W+", " ", v["text"].lower()).strip()
            if f" {said} " not in " " + re.sub(r"\W+", " ", ft.lower()) + " ":
                errs.append(f"beat {i + 1}: a quote card shows words copied exactly from a source sentence; copy them (at most 14 "
                            "words) or use another visual (icon, people, timeline, map)")
        # round 13 camel: '2.15 m tall at the hump' stood on screen while the voice spoke about blood
        if v.get("type") == "icon" and _digits(str(v.get("label") or "")) - _digits(" ".join(
                (x.get("say") or "") for x in (o.get("beats") or [])[max(0, i - 1):i + 1])) - SMALL_COUNTS:
            errs.append(f"beat {i + 1}: the label shows a number the voice does not say; label the picture with what is said")
        if re.search(r"tempting|wrong answer|wrong guess|raises? the stakes|payoff", str(v.get("label") or "") + " " + str(v.get("text") or ""), re.I):
            errs.append(f"beat {i + 1}: the label describes the picture for the viewer, not the script's plan")
        n = str(v.get("value") or "").strip() if v.get("type") == "bignum" else ""
        num = re.match(r"\d[\d,]*(?:\.\d+)?", n)
        if not num:
            continue
        at = [m.start() for m in re.finditer(rf"(?<![\d.,]){re.escape(num.group(0))}(?![\d]|[.,]\d)", ft)]
        hedged = at and all(re.search(HEDGE + r"\W+(?:\w+\W+)?$", ft[max(0, a - 30):a], re.I) for a in at)
        if hedged and not re.search(r"\b" + HEDGE + r"\b", spoken, re.I):
            errs.append(f"beat {i + 1}: the facts give {num.group(0)} as approximate; say 'about' (or the source's own word)")
    return errs


_ONES = dict(zip("six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), range(6, 20)))
_TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
_UNIT = dict(zip("one two three four five six seven eight nine".split(), range(1, 10)))
WORD_NUM = re.compile(r"\b(?:(" + "|".join(_TENS) + r")(?:[- ](" + "|".join(_UNIT) + r"))?|(" + "|".join(_ONES) + r"))\b", re.I)


def _word_numbers(text: str) -> dict[str, str]:
    """{'16': 'Sixteen'}: counts from six up that are written as words (smaller ones are ordinary speech)."""
    out = {}
    for m in WORD_NUM.finditer(text or ""):
        tens, unit, one = (x.lower() if x else None for x in m.groups())
        after = text[m.end():m.end() + 24]
        if re.match(r"\s+times\s+(as|the|\w+er|more|less)\b", after, re.I):
            continue   # 'ten times bigger': the ratio check reads those
        scale = re.match(r"\s+(hundred|thousand|million|billion|trillion)\b", after, re.I)
        n = _ONES[one] if one else _TENS[tens] + _UNIT.get(unit, 0)
        if scale and scale.group(1).lower() in ("hundred", "thousand"):   # 'six hundred' is 600; '150 million' stays 150
            n *= 100 if scale.group(1).lower() == "hundred" else 1000
        out[str(n)] = m.group(0)
    return out


def fact_numbers(text: str) -> set[str]:
    """Digits of a fact plus its numbers written as words, two to five included: 'less than five hours' gives 5. Round 17
    Reykjavik threw away its four best questions ('How little daylight does this capital get?', sticker '5 hours') for this."""
    small = {"two": "2", "three": "3", "four": "4", "five": "5"}
    return _digits(text) | set(_word_numbers(text)) | {small[w.lower()] for w in re.findall(r"\b(two|three|four|five)\b", text or "", re.I)}


def word_number_errors(d: dict, facts: list[dict]) -> list[str]:
    """Round 9 ISS: 'Sixteen sunrises every single day' was in no checked fact, and the digit check cannot see words."""
    ft = " ".join(f["claim"] + " " + (f.get("quote") or "") for f in facts)
    known = _digits(ft) | set(_word_numbers(ft))
    return [f"beat {i + 1}: {w!r} is not in the checked facts; use only numbers the facts give"
            for i, b in enumerate(d.get("beats") or [])
            for n, w in _word_numbers(" . ".join([b.get("say") or ""] + [t for _, t in _visual_texts(b.get("visual"))])).items()
            if n not in known]


LEGEND = re.compile(r"\b(legend\w*|myth\w*|folklore|traditionally|tradition|the story goes|said to|supposedly|reputedly|"
                    r"so the story|story says|apocryphal\w*|tale)\b", re.I)


def legend_errors(o: dict, facts: list[dict]) -> list[str]:
    """Round 12 microwave: 'According to legend' his chocolate melted; the Short told it as what happened (judge 48)."""
    # 'named after the Egyptian mythological bird Bennu' is a plain fact about a name (r45: 'Legend says a third grader named it')
    told = [f for f in facts if LEGEND.search(re.sub(r"\b(?:mythological|mythical)\s+(?=\w)", "", f["claim"] + " " + (f.get("quote") or ""), flags=re.I))]
    plain = set(FG.content(" ".join(f["claim"] for f in facts if f not in told)))
    errs = []
    says = [(b.get("say") or "") + " " + str((b.get("visual") or {}).get("label") or "") for b in o.get("beats") or []]
    for f in told:
        own = [w for w in dict.fromkeys(FG.content(f["claim"])) if w not in plain and not LEGEND.search(w)]
        for i, t in enumerate(says):
            hit = [w for w in own if FG._has(w, set(FG.content(t)))]
            if len(hit) >= 2 and not LEGEND.search(" ".join(says[max(0, i - 1):i + 1])):
                errs.append(f"beat {i + 1}: the source calls this a legend or tradition ({', '.join(hit[:3])}); say 'legend says' "
                            "in that line, or leave the story out")
                break
    return errs


def number_errors(d: dict, facts: list[dict], q: dict | None) -> list[str]:
    """Every number shown or said must come from the checked facts (or the verse reference). A small count (1-5, 10) is
    allowed only as a bare count, never with a unit or on a bar/badge (the octopus Short's '5 mm rice grain' and
    '0.3 s blink' came in through that door); a ratio or difference of two checked numbers only where the text says so
    ('3.5 times', '93 more', '23 years later')."""
    allowed = set()
    for f in facts:
        allowed |= fact_numbers(f["claim"])
    if q:
        allowed |= _digits(q["ref"])
    base = [float(x) for x in allowed if re.fullmatch(r"\d+(\.\d+)?", x) and float(x) > 0]
    derived = set()
    for x in base:   # ratios and differences of two checked numbers (computed, not invented)
        for y in base:
            if x != y:
                for v in (x / y, x - y):
                    if v > 0:
                        derived |= {f"{v:.0f}", f"{v:.1f}"}

    def in_facts(n):
        if n in allowed or any(n == a.split(".")[0] for a in allowed):
            return True
        if "." in n:   # a fact number rounded to fewer decimals (42.195 -> 42.2), as the long-decimal rule asks
            dp = len(n.split(".")[1])
            return any("." in a and len(a.split(".")[1]) > dp and f"{float(a):.{dp}f}" == n for a in allowed)
        return False

    def bad_in(text, where, measure_key=False):
        errs = []
        for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", text or ""):
            n = m.group(0).rstrip(",").replace(",", "")
            after = text[m.end():m.end() + 24]
            if in_facts(n):
                continue
            if n in SMALL_COUNTS and not measure_key and not UNIT_AFTER.match(after):
                continue
            if n in derived and DERIVED_AFTER.match(after):
                continue
            errs.append(f"{where}: number {n} is not in the checked facts; use only those numbers")
        return errs
    bad = []
    for i, b in enumerate(d["beats"]):
        bad += bad_in(b["say"], f"beat {i + 1}")
        base = ratio_base(b["visual"] or {}, facts)
        for k, t in _visual_texts(b["visual"]):
            if base and k == f"{base}.display":
                continue
            bad += bad_in(t, f"beat {i + 1}", measure_key=k.split(".")[-1] in ("display", "badge", "unit", "value") or
                          (b["visual"] or {}).get("type") == "bignum")
    for n in _digits(d.get("hook_title", "")) | _digits(d.get("title", "")):
        if not in_facts(n) and not (n in SMALL_COUNTS):
            bad.append(f"title/hook number {n} is not in the checked facts")
    fnums = [float(x) for x in allowed if re.fullmatch(r"\d+(\.\d+)?", x)]
    for i, b in enumerate(d["beats"]):   # 'tripled' / 'more than doubled' / '3 times' must be the real ratio
        texts = [b["say"]] + [t for _, t in _visual_texts(b["visual"])]
        for t in texts:
            bad += [f"beat {i + 1}: {e}" for e in FG.multiplier_problems(times_digits(t), fnums, " ".join(f["claim"] for f in facts))]
    if not q:
        bad += word_number_errors(d, facts)
    bad += legend_errors(d, facts)
    return sorted(set(bad), key=bad.index)


# ------------------------------------------------------------------ deterministic beat rules (zero-reject sprint)
MEASURE_NOUNS = {"diameter", "radius", "mass", "weight", "speed", "length", "height", "width", "size", "area", "volume",
                 "temperature", "distance", "age", "population", "depth", "altitude", "orbit", "surface", "number", "count",
                 "total", "average", "top", "maximum", "minimum", "record", "year", "rate", "share", "percent", "amount",
                 "wingspan", "lifespan", "span", "capacity", "power", "pressure", "frequency", "wavelength", "duration"}


SYNONYMS = [{"world", "earth", "globe", "planet"}, {"plane", "airplane", "aeroplane", "aircraft", "flyer", "jet", "airliner"},
            {"car", "automobile", "vehicle"}, {"phone", "smartphone", "telephone", "cellphone"}, {"ship", "boat", "vessel"},
            {"sun", "star"}, {"human", "person", "people", "man", "woman"}, {"heart", "hearts"}, {"brain", "brains"}]
PART_WORDS = {"white", "yolk", "shell", "skin", "core", "crust", "mantle", "surface", "peel", "seed", "juice", "root", "leaf",
              "bark", "tip", "tail", "wing", "blade", "lens", "retina", "cell", "atom", "nucleus", "ring", "engine", "battery",
              "screen", "chip", "tooth", "teeth", "bone", "blood", "venom", "egg", "eggs", "cap", "membrane", "fur", "feather"}


def _icon_words(name: str, spec) -> set[str]:
    spec = spec if isinstance(spec, dict) else {"what": str(spec or "")}
    ws = set(FG.content(str(name).replace("_", " ")) + FG.content(spec.get("what", "")) + FG.content(spec.get("label", ""))
             + FG.content(spec.get("looks", "")))
    for group in SYNONYMS:
        if any(FG._has(w, ws) for w in group):
            ws |= group
    return ws


def _facts_with(num: str, facts: list[dict]) -> list[dict]:
    """Facts that give this number, exactly or rounded to the shown decimals (42.195 -> 42.2, 1.39 -> 1.4)."""
    try:
        v = float(num)
    except ValueError:
        return []
    half = 0.5 * 10 ** -(len(num.split(".")[1]) if "." in num else 0)
    out = []
    for f in facts:
        ds = _digits(f["claim"])
        if num in ds or any(re.fullmatch(r"\d+(\.\d+)?", x) and "." in x and abs(float(x) - v) <= half + 1e-9 for x in ds):
            out.append(f)
    return out


def _subject_fits(f: dict, words: set[str]) -> bool:
    """A number belongs on a picture only when the fact's subject is that picture: 44.72 km/h is Usain Bolt, not a
    sailfish; 504 km is Enceladus, not Cassini (no subject word drawn); '90% water' is egg WHITE, not a whole egg (a part
    word of the subject that the picture does not show)."""
    subj = [w for w in FG.content(f.get("subject") or "") if w not in MEASURE_NOUNS]
    if subj:
        hit = [w for w in subj if FG._has(w, words)]
        missing = [w for w in subj if not FG._has(w, words)]
        return bool(hit) and not any(w in PART_WORDS for w in missing)
    return any(FG._has(w, words) for w in FG.content(f["claim"]) if w not in MEASURE_NOUNS)


HEDGE_BEFORE = [(re.compile(r"\b(up to|as much as|as many as|as long as|as far as|as high as)\s*$", re.I), "up to ", "≤"),
                (re.compile(r"\b(over|more than|above|at least)\s*$", re.I), "over ", ">"),
                (re.compile(r"\b(about|around|roughly|approximately|nearly|almost|some|an estimated|estimated)\s*$", re.I),
                 "~", "~")]


def hedged_badge(badge: str, facts: list[dict]) -> str:
    """The hook badge keeps its fact's qualifier (hp owls, judge 62: '270°' on screen for 'as much as 270 degrees')."""
    if not badge or BOUND.search(badge) or badge.lstrip().startswith("~"):
        return badge
    m = re.search(r"\d[\d,]*(?:\.\d+)?", badge)
    if not m:
        return badge
    for f in facts:
        for hit in re.finditer(re.escape(m.group(0)) + r"(?![\d,])", f["claim"]):
            before = f["claim"][max(0, hit.start() - 30):hit.start()]
            for rx, long, short in HEDGE_BEFORE:
                if rx.search(before):
                    return long + badge if len(long + badge) <= 12 else short + badge
    return badge


def _badge_from(f: dict) -> str | None:
    """'<number> <unit>' from a fact for the hook sticker (<= 12 characters), e.g. '12 seconds', '1,250 km', '90%'."""
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*(%|[A-Za-z°/²³]+(?:/[a-z]+)?)?", f["claim"]):
        num, unit = m.group(1).rstrip(","), (m.group(2) or "")
        if unit.lower() in ("in", "and", "of", "the", "to", "a", "by", "from", "on", "at", "or", "bc", "bce", "ad", "ce",
                            "is", "was", "were", "are", "people", "it", "main", "major", "large", "small", "different",
                            "new", "old", "other", "great", "more", "known", "separate", "individual", "he", "she", "they", "that", "which", "when"):
            unit = ""
        if re.fullmatch(r"(1[5-9]|20)\d\d", num.replace(",", "")) and not unit:
            continue   # a bare year is a weak hook number
        if unit.lower() in ("million", "billion", "trillion", "thousand"):
            unit = {"million": "m", "billion": "bn", "trillion": "tn", "thousand": "k"}[unit.lower()]
        b = (num + ("" if unit in ("%", "") else " ") + unit).strip()
        if len(b) <= 12:
            return b
    return None


def tag_errors(o: dict, facts: list[dict]) -> list[str]:
    errs = []
    icons = o.get("icons") or {}
    for i, b in enumerate(o.get("beats") or []):
        v = b.get("visual") or {}
        if v.get("type") not in ("hook", "icon") or v.get("namecard") or v.get("icon") not in icons:
            continue
        words = _icon_words(v["icon"], icons[v["icon"]])
        for k in ("badge", "label"):
            for n in _digits(str(v.get(k) or "")):
                fs = _facts_with(n, facts)
                if fs and not any(_subject_fits(f, words) for f in fs):
                    subj = fs[0].get("subject") or fs[0]["claim"][:40]
                    errs.append(f"beat {i + 1}: the {k} number {n} is about {subj!r}, but it sits on the {v['icon']!r} "
                                f"picture; use a number from a fact about {v['icon']!r} instead, or make the icon (its "
                                f"'what') the thing the number is about")
    return errs


BOUND = re.compile(r"[<>≤≥+]|\b(under|over|up to|less than|more than|at least|at most|nearly|almost)\b", re.I)


def _unit_of(display: str) -> str:
    m = re.search(r"\d[\d,]*(?:\.\d+)?\s*([A-Za-z%°/²³]+)", display or "")
    u = (m.group(1) if m else "").lower()
    return {"sec": "s", "secs": "s", "second": "s", "seconds": "s", "hrs": "h", "hr": "h", "hour": "h", "hours": "h",
            "day": "days", "yr": "years", "yrs": "years", "year": "years", "kilometres": "km", "kilometers": "km",
            "metres": "m", "meters": "m", "minute": "min", "minutes": "min", "mins": "min"}.get(u, u)


DATEWORD = re.compile(r"\b(jan(uary)?|feb(ruary)?|mar(ch)?|apr(il)?|may|june?|july?|aug(ust)?|sep(t|tember)?|oct(ober)?|"
                      r"nov(ember)?|dec(ember)?|date|day of|year (of|it)|AD|BC|BCE|CE)\b", re.I)


def ratio_base(v: dict, facts: list[dict]) -> str | None:
    """The side ('a' or 'b') that is the '1' of a checked ratio ('Olympus Mons is about 2.5 times the height of Everest':
    bars 2.5 and 1), else None. The 1 is not a number of its own, so it needs no fact (run 50251059807)."""
    if v.get("type") not in ("compare", "scale"):
        return None
    nums = {k: _digits(str((v.get(k) or {}).get("display", ""))) for k in "ab"}
    for k, other in (("a", "b"), ("b", "a")):
        if nums[k] == {"1"} and any(
                re.search(rf"(?<![\d.]){re.escape(n)}\s*(times|x\b|×)", times_digits(f["claim"]), re.I)
                for n in nums[other] for f in _facts_with(n, facts)):
            return k
    return None


def compare_errors(o: dict, facts: list[dict]) -> list[str]:
    """Bars are measurements: each bar's value comes from a fact about that bar's object, both bars use one unit, the
    height follows the value, and a bound ('<1 s') is never a bar (the octopus blink chart, the 1.3 s vs 4 days bars)."""
    errs = []
    for i, b in enumerate(o.get("beats") or []):
        v = b.get("visual") or {}
        if v.get("type") not in ("compare", "scale"):
            continue
        sides = [v.get(k) or {} for k in "ab"]
        dtxt = " ".join([str(v.get("unit", ""))] + [str(s.get("display", "")) for s in sides])
        if DATEWORD.search(dtxt):
            errs.append(f"beat {i + 1}: bars measure amounts; a date or year ({DATEWORD.search(dtxt).group(0)!r}) is not "
                        "a bar height: put dates on a timeline")
            continue
        units = [_unit_of(str(s.get("display", ""))) for s in sides]
        if all(units) and units[0] != units[1]:
            errs.append(f"beat {i + 1}: the two bars use different units ({units[0]} vs {units[1]}); bars must share one "
                        "unit, or use a bignum")
        vals, base = [], ratio_base(v, facts)
        for k, s in zip("ab", sides):
            disp = str(s.get("display", ""))
            if BOUND.search(disp):
                errs.append(f"beat {i + 1}: bar {k} shows a bound ({disp!r}); a bar needs one measured value from the facts")
            dn = [float(x) for x in _digits(disp) if re.fullmatch(r"\d+(\.\d+)?", x)]
            try:
                val = float(s.get("value"))
            except (TypeError, ValueError):
                continue
            vals.append(val)
            if k == base and val == 1:
                continue
            if dn and not any(abs(val - x) <= 0.011 * max(abs(x), 1e-9) or abs(val - x * sc) <= 0.011 * x * sc
                              for x in dn for sc in (1e3, 1e6, 1e9)):
                errs.append(f"beat {i + 1}: bar {k} value {val:g} does not match its display {disp!r}")
            nums = _digits(disp) or {f"{val:g}"}
            fs = [f for n in nums for f in _facts_with(n, facts)]
            label_words = set(FG.content(str(s.get("label", ""))))
            if not fs:
                errs.append(f"beat {i + 1}: bar {k} ({s.get('label')!r} {disp!r}) has no checked fact giving that number")
            elif label_words and not any(any(FG._has(w, set(FG.content(f['claim'] + ' ' + (f.get('subject') or ''))))
                                             for w in label_words) for f in fs):
                errs.append(f"beat {i + 1}: bar {k} is labelled {s.get('label')!r}, but no checked fact gives "
                            f"{s.get('label')!r} that number; draw only objects whose size is in a fact")
        if v.get("type") == "compare" and len(vals) == 2 and min(vals) > 0 and max(vals) / min(vals) > 40:
            errs.append(f"beat {i + 1}: a 1:{max(vals) / min(vals):.0f} ratio cannot be seen as two bars; say it as "
                        "'N times' in a bignum")
    return errs


def _num_words(tok: str) -> int:
    s = tok.replace(",", "")
    if "." in s:
        a, b2 = s.split(".", 1)
        return _num_words(a) + 1 + len(b2)
    if not s.isdigit():
        return 1
    n = int(s)
    if len(s) == 4 and 1100 <= n <= 2099:
        return 3
    if n < 20:
        return 1
    if n < 100:
        return 1 if n % 10 == 0 else 2
    if n < 1000:
        return 2 + (_num_words(str(n % 100)) if n % 100 else 0)
    for scale in (10 ** 12, 10 ** 9, 10 ** 6, 10 ** 3):
        if n >= scale:
            return _num_words(str(n // scale)) + 1 + (_num_words(str(n % scale)) if n % scale else 0)
    return 1


def spoken_seconds(say: str) -> float:
    """Estimated narration time (~177 words a minute after re-voicing; numbers are said as words)."""
    n = 0
    for tok in (say or "").split():
        m = re.search(r"\d[\d,]*(?:\.\d+)?", tok)
        n += _num_words(m.group(0)) if m else 1
    return n / 3.0 + 0.1


TITLE_GENERIC = {"how", "why", "what", "many", "much", "fit", "inside", "far", "fast", "long", "old", "big", "work", "make",
                 "happen", "really", "does", "did", "use", "keep", "know", "get", "can", "turn", "start", "begin", "come",
                 "stay", "need", "take", "invent", "name", "real", "true", "actual", "everyday", "today", "people", "most",
                 "first", "ever", "world", "earth", "thing", "things", "time", "times", "years", "year"}


# a map fills whole countries: it cannot draw a latitude band, a hemisphere or a polar region (escapevelocity 12-17:
# 'northern half' and 'above 84 N' shown as Canada/Russia fills, judge 38 then 48)
LATITUDE = re.compile(r"\b(latitudes?|hemispheres?|(northern|southern) half|(ant)?arctic circle|polar (circle|night|day|"
                      r"region|cap)s?|equator|tropics? of|degrees? (north|south))\b|\d\s*°", re.I)
REGIONS = ("north america", "south america", "latin america", "central america", "the americas", "europe", "africa", "asia",
           "oceania", "middle east", "scandinavia", "caribbean", "balkans", "arabia", "mediterranean", "arctic", "antarctica")
DEMONYMS = {"france": ("french",), "netherlands": ("dutch", "holland"), "united kingdom": ("british", "britain", "english",
            "england", "scottish", "scotland", "welsh", "wales", "uk"), "spain": ("spanish",), "turkey": ("turkish", "ottoman",
            "anatolia", "türkiye"), "switzerland": ("swiss",), "greece": ("greek",), "iran": ("persian", "persia"),
            "united states of america": ("american", "united states", "usa", "u.s."), "china": ("chinese",),
            "germany": ("german",), "japan": ("japanese",), "ireland": ("irish",), "denmark": ("danish",),
            "sweden": ("swedish",), "norway": ("norwegian",), "finland": ("finnish",), "poland": ("polish",),
            "portugal": ("portuguese",), "thailand": ("thai",), "philippines": ("filipino",), "iraq": ("mesopotamia",
            "baghdad"), "saudi arabia": ("mecca", "makkah", "medina", "madinah", "hejaz"), "egypt": ("egyptian", "cairo")}


def map_errors(o: dict, facts: list[dict]) -> list[str]:
    """A map beat shows only countries the facts (or the beat itself) name, and never a latitude idea."""
    ftxt = " ".join(f"{f.get('claim', '')} {f.get('quote', '')}" for f in facts).lower()
    errs = []
    for i, b in enumerate(o.get("beats") or []):
        v = b.get("visual") or {}
        if v.get("type") != "map":
            continue
        own = f"{b.get('say', '')} {v.get('label', '')}".lower()
        m = LATITUDE.search(v.get("label") or "")   # the label is what the map claims to show
        if m:
            errs.append(f"beat {i + 1}: a map can only fill whole countries, it cannot show {m.group(0)!r}; use an icon, "
                        "scale or bignum for latitudes, hemispheres and polar regions")
            continue
        if v.get("place") or any(r in own or r in ftxt for r in REGIONS):
            continue   # a named place is checked against its country by the build; a region names many countries
        for c in v.get("countries") or []:
            f = EB.country(c)
            names = {c.lower()} | ({f["properties"].get(k, "").lower() for k in ("NAME", "NAME_LONG", "ADMIN")} if f else set())
            names |= {x for n in list(names) for x in DEMONYMS.get(n, ())}
            if not any(re.search(rf"(?<![a-z]){re.escape(n)}(?:e?s)?(?![a-z])", own + " " + ftxt) for n in names if n):
                errs.append(f"beat {i + 1}: the map fills {c}, but no fact and not this beat names it; show only the "
                            "countries the facts are about")
                break
    return errs


# publishers a Short may name as its source: only when a checked fact comes from (or mentions) them. whereitallbegan
# 12-17: narration 'Etymonline traces it...' and a quote card 'Etymonline, entry robot' with every fact from Wikipedia
SOURCE_NAMES = sorted({*(v for v in PUBLISHERS.values() if v not in ("Science", "Nature", "The Met")), "Etymonline", "Online Etymology Dictionary", "OED", "Oxford English Dictionary",
                       "Merriam-Webster", "Britannica", "Encyclopaedia Britannica", "Wikipedia", "Smithsonian",
                       "National Geographic", "Guinness", "Cambridge Dictionary"}, key=len, reverse=True)
# icons are drawn from shapes: letters come out mirrored or garbled ('ROBOT' drawn as '5OECTO', judge 38)
ICON_TEXT = re.compile(r"\b(the word|words|letters|lettering|text|written|spell(s|ed|ing)|inscri\w*|captions?|"
                       r"sign reading|reads|logos?|headline|banner reading)\b|[\"“][^\"”]{2,}[\"”]", re.I)


def source_errors(o: dict, facts: list[dict]) -> list[str]:
    """A source named on screen or aloud must be a source of the checked facts; a quote card quotes a fact."""
    ftxt = " ".join(f"{f.get('claim', '')} {f.get('quote', '')} {f.get('source_name', '')} {f.get('source_url', '')}"
                    for f in facts).lower()
    errs = []
    for i, b in enumerate(o.get("beats") or []):
        v = b.get("visual") or {}
        texts = [b.get("say", "")] + [t for _, t in _visual_texts(v)]
        for name in SOURCE_NAMES:
            if any(re.search(rf"(?<![A-Za-z]){re.escape(name)}(?![A-Za-z])", t) for t in texts) and \
                    name.lower() not in ftxt and not (name == "OED" and "oxford english dictionary" in ftxt):
                errs.append(f"beat {i + 1}: names {name} as a source, but no checked fact comes from {name}; name only "
                            f"the facts' sources ({', '.join(sorted({f.get('source_name', '') for f in facts}))[:80]})")
                break
        if v.get("type") == "quote" and not v.get("quran"):
            qt = str(v.get("text", ""))
            best = max(facts, key=lambda f: FG.coverage(qt, f"{f.get('quote', '')} {f.get('claim', '')}"), default=None)
            if best is None or FG.coverage(qt, f"{best.get('quote', '')} {best.get('claim', '')}") < 0.8:
                errs.append(f"beat {i + 1}: a quote card must quote a checked fact's source sentence")
            elif (publisher(best.get("source_url", "")) or re.split(r"\s+[-—–:,(]\s*", best.get("source_name", "") or "?")[0]
                  ).lower() not in str(v.get("ref", "")).lower():
                errs.append(f"beat {i + 1}: the quote card's ref {v.get('ref')!r} must name its fact's source "
                            f"({best.get('source_name')})")
    for n, spec in (o.get("icons") or {}).items():
        sp = spec if isinstance(spec, dict) else {}
        m = ICON_TEXT.search(f"{sp.get('what', '')} {sp.get('looks', '')}")
        if m:
            errs.append(f"icon {n!r}: icons are drawn from shapes and cannot show letters or words ({m.group(0)!r}); "
                        "describe the object only (its label is written below it in a real font)")
    return errs


# 'first time / only in / not until / took N years / N years later' (worldinnumbers 12-17, judge 84, human-rejected:
# 'London passed its 1939 record only in 2021, 82 years later' worked out from three census figures; the GLA had it
# above 8.6M in 2015). Such a claim must be stated by a checked fact, never worked out from the facts' dates.
TIMING = [(re.compile(r"\bonly (in|after|since|by|when|once|then)\b", re.I), re.compile(r"\bonly\b", re.I)),
          (re.compile(r"\b(for the )?first time\b|\bfirst[- ]ever\b|\bnever before\b", re.I),
           re.compile(r"\bfirst\b|\bnever\b", re.I)),
          (re.compile(r"\b(not|n't) until\b|\bwas(n't| not) until\b", re.I), re.compile(r"\buntil\b", re.I))]
SPAN_CLAIM = re.compile(r"\b(?:took|takes|taking|needed)\s+(?:only\s+|just\s+|about\s+|nearly\s+|over\s+)?"
                        r"(?P<a>[\w,-]+(?:\s[\w-]+)?)\s+years?\b|\b(?P<b>[\w,-]+(?:[\s-][\w-]+)?)\s+years?\s+"
                        r"(?:later|after(?:wards)?|on)\b", re.I)
_UNITS_W = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                       "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_TENS_W = {w: 10 * i for i, w in enumerate("_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()) if w != "_"}


def spoken_int(s: str) -> int | None:
    """'82', '1,000', 'eighty-two', 'a hundred', 'twenty one' -> int; anything else None."""
    t = (s or "").lower().replace(",", "").strip()
    if re.fullmatch(r"\d+", t):
        return int(t)
    words = [w for w in re.split(r"[\s-]+", t) if w and w != "and"]
    if not words or words in (["a"], ["an"]):
        return None
    total, cur = 0, 0
    for w in words:
        if w in ("a", "an"):
            cur = cur or 1
        elif w in _UNITS_W:
            cur += _UNITS_W[w]
        elif w in _TENS_W:
            cur += _TENS_W[w]
        elif w == "hundred":
            cur = (cur or 1) * 100
        elif w == "thousand":
            total, cur = total + (cur or 1) * 1000, 0
        elif w in ("million", "billion"):
            total, cur = (total + (cur or 1)) * (10 ** 6 if w == "million" else 10 ** 9), 0
        else:
            return None
    return total + cur


def times_digits(text: str) -> str:
    """'eight million times' -> '8000000 times', so the ratio check sees spoken multipliers too (d/ev Saturn said 'eight
    million times wider' = 80,000 km above the equator / 10 m, not a width over a thickness)."""
    def sub(m):
        words = m.group(1).split()
        for k in range(len(words)):
            n = spoken_int(" ".join(words[k:]))
            if n is not None and n >= 2 and not re.fullmatch(r"\d+", words[k]):
                return " ".join(words[:k] + [str(n)]) + " times"
        return m.group(0)
    return re.sub(r"((?:[A-Za-z-]+\s+){1,5})times\b", sub, text or "")


def timing_errors(o: dict, facts: list[dict]) -> list[str]:
    ftexts = [f"{f.get('claim', '')} {f.get('quote', '')}" for f in facts]
    errs = []
    spots = [("title", o.get("title", "")), ("hook_title", o.get("hook_title", ""))]
    for i, b in enumerate(o.get("beats") or []):
        spots += [(f"beat {i + 1}", b.get("say", ""))] + [(f"beat {i + 1}", t) for _, t in _visual_texts(b.get("visual"))]
    for where, t in spots:
        if not t:
            continue
        sw = set(FG.content(t))
        for pat, need in TIMING:
            m = pat.search(t)
            if m and not any(need.search(ft) and set(FG.content(ft)) & sw for ft in ftexts):
                errs.append(f"{where}: {m.group(0)!r} is a timing claim no checked fact states; say only what the facts "
                            "say (remove it)")
        for m in SPAN_CLAIM.finditer(t):
            raw = m.group("a") or m.group("b")
            n = None
            for k in range(len(raw.split()), 0, -1):   # the number is the end of the phrase: 'later, eighty-two'
                n = spoken_int(" ".join(raw.split()[-k:]))
                if n is not None:
                    break
            if n is None:
                continue
            if not any(re.search(rf"(?<![\d,.]){n:,}(?![\d])\s*(-|\s)?years?|(?<![\d,.]){n}(?![\d])\s*(-|\s)?years?", ft)
                       for ft in ftexts):
                errs.append(f"{where}: {m.group(0)!r} works out a span the facts never state; drop it (say the two "
                            "dates, or only what a fact says)")
    return errs


SUPERL = re.compile(r"\b(fastest|slowest|largest|biggest|smallest|tallest|shortest|longest|highest|lowest|oldest|youngest|"
                    r"newest|earliest|deepest|hottest|coldest|heaviest|lightest|strongest|weakest|brightest|darkest|"
                    r"loudest|richest|poorest|busiest|widest|farthest|furthest|greatest|best|worst|rarest|record)\b", re.I)


def superlative_errors(o: dict, facts: list[dict]) -> list[str]:
    """A superlative said or shown must be in a checked fact (c/win said 'the fastest doubling yet' for 4 to 8 billion in
    48 years, while 2 to 4 billion took 47: judge 87, a wrong fact)."""
    fx = " ".join(f["claim"] for f in facts).lower()
    errs = []
    texts = [("title", o.get("title", "")), ("hook_title", o.get("hook_title", ""))]
    texts += [(f"beat {i + 1}", b.get("say", "") + " " + " ".join(t for _, t in _visual_texts(b.get("visual") or {})))
              for i, b in enumerate(o.get("beats") or [])]
    for where, t in texts:
        for w in {m.group(1).lower() for m in SUPERL.finditer(t or "")}:
            if not re.search(rf"\b{w}\b", fx):
                errs.append(f"{where}: '{w}' is a superlative no checked fact states; say only what the facts say")
    return errs


def visual_errors(key: str, o: dict, facts: list[dict]) -> list[str]:
    beats = o.get("beats") or []
    errs = EB.hold_errors(beats, [spoken_seconds(b.get("say", "")) for b in beats], margin=0.4) + map_errors(o, facts) + \
        source_errors(o, facts) + timing_errors(o, facts) + superlative_errors(o, facts)
    icons = o.get("icons") or {}
    if key == "howitworksdrawn":
        diag = [n for n, s in icons.items() if EB.DIAGRAM.search(json.dumps(s, ensure_ascii=False) + " " + n)]
        shown = {(b.get("visual") or {}).get("icon") for b in beats if (b.get("visual") or {}).get("type") in ("hook", "icon")}
        if not diag or not set(diag) & shown:
            errs.append("howitworksdrawn: draw the mechanism. One icon must be a cutaway diagram of the working parts (its "
                        "'what' starts with 'cutaway diagram of ...' and names the 3-5 parts) and an icon beat must show it "
                        "while the narration explains how it works")
    m = re.match(r"([^?]+)\?", o.get("title") or "")
    if m:
        want = [w for w in FG.content(m.group(1)) if w not in TITLE_GENERIC and len(w) >= 4]
        seen = set()
        for n, s in icons.items():
            seen |= _icon_words(n, s)
        for b in beats:
            v = b.get("visual") or {}
            for k, t in _visual_texts(v):
                if v.get("type") != "takeaway":
                    seen |= set(FG.content(t))
        if want and not any(FG._has(w, seen) for w in want):
            errs.append(f"the title promises {', '.join(want[:3])} but no picture or label shows it; draw it (icon) or "
                        "show it on a compare/scale/map label")
    return errs


def _strict(key: str) -> bool:
    try:
        return bool(json.loads((HERE / "channels" / key / "channel.json").read_text()).get("strict_sources"))
    except (OSError, ValueError):
        return False


def _cut(text: str, n: int) -> str:
    """At most n characters, cut at a word boundary (never mid-word)."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    if len(t) <= n:
        return t
    t = t[:n + 1].rsplit(" ", 1)[0]
    return re.sub(r"[\s,;:.\-–—]+(of|the|and|a|an|in|to|for|with)?$", "", t).strip()


def drop_non_quran_quotes(o: dict) -> None:
    """Strict-source channels (islamheritage) show a quote card only for the fetched Quran verse. Any other quote beat
    becomes plain narration in code (no second model call; hold batch 3 crashed in repair on exactly this): the words
    are kept without quote marks and the beat shows the Short's own icon, or joins the beat before it."""
    beats = o.get("beats") or []
    icons = list((o.get("icons") or {}).keys())
    hook_icon = next(((b.get("visual") or {}).get("icon") for b in beats if (b.get("visual") or {}).get("type") == "hook"),
                     None) or (icons[0] if icons else None)
    out = []
    for b in beats:
        v = b.get("visual") or {}
        if v.get("type") == "quote" and not v.get("quran"):
            say = re.sub(r"[\"“”‘’]|(?<![A-Za-z])'|'(?![A-Za-z])", "", b.get("say", "")).strip()
            if hook_icon:
                label = _cut(str(v.get("ref") or "") or re.sub(r"[\"“”]", "", str(v.get("text", ""))), 28)
                out.append({**b, "say": say, "visual": {"type": "icon", "icon": hook_icon, "label": label}})
            elif out:
                out[-1] = {**out[-1], "say": (out[-1].get("say", "").rstrip() + " " + say).strip()}
            continue
        out.append(b)
    o["beats"] = out


_METRES = re.compile(r"(?<![\d.,])(\d{1,3}(?:,\d{3})+|\d{4,6})(?:\.\d+)?\s?(?:m|metres|meters)\b(?!\s*(?:per|/|above|below)?\s*(?:second|s\b))(?! \()")


def with_km(claim: str) -> str:
    """'8,849 m' -> '8,849 m (8.85 km)': the writer may use either unit and code still finds the number in the fact
    (run 50249145428: Everest's '8.849 km' beside Olympus Mons in km was rejected as an unchecked number)."""
    def sub(m):
        km = float(re.match(r"[\d,]+(?:\.\d+)?", m.group(0)).group(0).replace(",", "")) / 1000
        return f"{m.group(0)} ({km:.2f}".rstrip("0").rstrip(".") + " km)"
    return _METRES.sub(sub, claim)


def _round_km(x, known: set[str]):
    """'8.849 km' -> '8.85 km' wherever the checked facts hold the rounded figure."""
    if isinstance(x, str):
        def sub(m):
            r = f"{float(m.group(1)):.2f}".rstrip("0").rstrip(".")
            return r + m.group(2) if r in known else m.group(0)
        return re.sub(r"(?<![\d.,])(\d+\.\d{3,})(\s?(?:km|kilomet))", sub, x)
    if isinstance(x, dict):
        return {k: _round_km(v, known) for k, v in x.items()}
    return [_round_km(v, known) for v in x] if isinstance(x, list) else x


GUESS = re.compile(r"\b(?:most|many) people(?= (?:would )?(?:guess|think|believe|assume|expect|say|imagine)\b)", re.I)
PERSON = re.compile(r"\b(people|person|man|men|woman|women|child(?:ren)?|kids?|boys?|girls?|friends?|neighbou?rs?|guests?|parents?|mother|father|"
                    r"someone|somebody|anyone|everyone|he|she|scientists?|engineers?|doctors?|"
                    r"patients?|workers?|traders?|merchants?|farmers?|sailors?|soldiers?|kings?|queens?|emperors?|monks?|scholars?|"
                    r"poets?|inventors?|explorers?|astronauts?|crews?|humans?|viewers?)\b", re.I)
OFF_EARTH = re.compile(r"\b(mars|martian|olympus mons|moon|lunar|venus|venusian|mercury|io|titan|pluto|vesta|ceres|asteroid|comet)\b", re.I)


ENCYCLOPEDIA = re.compile(r"wikipedia|britannica|encyclop|wiktionary", re.I)


def plain_quote(v: dict, say: str, icon: str | None) -> dict:
    """An encyclopedia sentence is nobody's quote: the Bennu Short showed '"the successful collection of material"
    Wikipedia' at its payoff (2026-12-18). Its figure becomes the big number, else the Short's own picture."""
    if v.get("type") != "quote" or v.get("quran") or not (ENCYCLOPEDIA.search(str(v.get("ref") or "")) or not v.get("ref")):
        return v
    m = next((m for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*((?:million|billion|trillion)\s+)?([A-Za-z%°]+)?", say)
              if not YEAR_RE.fullmatch(m.group(1))), None)
    if m and m.group(3) and len(m.group(1)) <= 9:
        return {"type": "bignum", "value": m.group(1), "label": ((m.group(2) or "") + m.group(3)).strip()}
    if icon:
        return {"type": "icon", "icon": icon, "label": _cut(re.sub(r"[\"“”]", "", str(v.get("text") or "")), 28)}
    return v


def whole_title(o: dict) -> None:
    """'How did palace get water uphill?' (Alhambra 2026-12-18): a headline shortened by dropping 'this' or 'the' is broken
    English; the spoken question goes on the screen whole when it still fits the two lines."""
    say = ((o.get("beats") or [{}])[0].get("say") or "").strip()
    ht = (o.get("hook_title") or "").strip()
    a, b = say.lower().split(), ht.lower().split()
    if ht and a != b and len(say) <= 40 and [w for w in a if w not in ("this", "the", "a", "an")] == [w for w in b if w not in ("this", "the", "a", "an")] \
            and EB.fit(say.upper(), EB.HEAD["w"] - 80, 2, range(96, 55, -4)):
        o["hook_title"] = say


HISTORY = re.compile(r"\b(?:in|since|by|until|from)\s+(?:1\d{3}|20[0-2]\d)\b(?=\s*(?:[.,;:]|$|(?:and|but|by|when|it|the|that|this|these|as|with|for|is|was|still|a|an)\b))|\b(BC|BCE|century|centuries|patent(?:s|ed)?|invent(?:or|ed|s))\b", re.I)


def no_history(o: dict) -> None:
    """How It Works Drawn: 'England patented this design in 1805' in a Short about why wrong keys fail cost a good lock video
    (2026-12-18). A middle beat of history leaves in code, unless the question asks who or when."""
    beats = o.get("beats") or []
    if not beats or re.search(r"\b(who|when|invent\w*|old|year)\b", beats[0].get("say", ""), re.I):
        return
    for b in beats[1:-1]:
        if len(beats) > 5 and HISTORY.search(b.get("say", "")):
            beats.remove(b)


def one_map(o: dict) -> None:
    """The same map with the same pin twice in a row stood still for 8 seconds (Alhambra 2026-12-18): the second becomes the
    least shown drawing, under its own label."""
    beats = o.get("beats") or []
    for p, b in zip(beats, beats[1:]):
        v, w = p.get("visual") or {}, b.get("visual") or {}
        if v.get("type") == w.get("type") == "map" and v.get("countries") == w.get("countries") and \
                (v.get("place") or {}).get("name") == (w.get("place") or {}).get("name"):
            shown = [(x.get("visual") or {}).get("icon") for x in beats]
            pics = list(dict.fromkeys([*(o.get("icons") or {}), *(n for n in shown if n)]))
            if not pics:
                continue
            text = " ".join(FG.content(f"{b.get('say', '')} {w.get('label', '')}"))
            pic = min(pics, key=lambda n: (-sum(t[:5] in text for t in str(n).split("_")), shown.count(n)))
            b["visual"] = {"type": "icon", "icon": pic, "label": w.get("label") or ""}


ENDS = re.compile(r"(?:(?:low|high|lower|upper|top|bottom)(?:est)?(?: (?:end|estimate|bound|limit|range))?|min(?:imum)?|max(?:imum)?)", re.I)


BEGINS = re.compile(r"\s*\b(?:begins?|began|starts?|started|launch(?:es)? begins?|ends?|ended)\s*$", re.I)


def not_perfect(o: dict, facts: list[dict]) -> None:
    """'A city built as a perfect circle' from a fact that says round (Baghdad 2026-12-18): 'perfect' needs a source."""
    if re.search(r"\bperfect", " ".join(f"{f.get('claim', '')} {f.get('quote') or ''}" for f in facts), re.I):
        return

    def cut(t: str) -> str:
        t = re.sub(r"\b(an?)\s+perfect(?:ly)?\s+([a-z])", lambda m: ("an " if m[2] in "aeiou" else "a ") + m[2], t)
        return re.sub(r"\bperfectly\s+(?=(?:round|circular|square|straight|flat|spherical|smooth|still)\b)", "", t)
    for b in o.get("beats") or []:
        v = b.get("visual") or {}
        b["say"] = cut(b.get("say") or "")
        for k in ("label", "text", "claim"):
            if isinstance(v.get(k), str):
                v[k] = cut(v[k])


DENIED = re.compile(r"\b(myths?|misconceptions?|false|not|no|never|contrary|incorrect\w*|wrongly|mistaken\w*|popular(?:ly)?|legends?|although|however|debunk\w*)\b|n't\b", re.I)


def true_is_no_myth(o: dict, facts: list[dict]) -> None:
    """MYTH stood over 'Wrong key: pins misaligned so plug cannot turn', which is exactly what the source says (lock
    2026-12-18): a claim one fact states, with no denial in that fact, is stamped FACT."""
    for b in o.get("beats") or []:
        v = b.get("visual") or {}
        if v.get("type") != "verdict" or str(v.get("stamp", "")).upper() != "MYTH":
            continue
        want = set(FG.content(str(v.get("claim") or "")))
        for f in facts:
            t = f"{f.get('claim', '')} {f.get('quote') or ''}"
            if want and not DENIED.search(t) and len(want & set(FG.content(t))) >= max(3, 0.6 * len(want)):
                v["stamp"] = "FACT"
                break


def badge_is_told(o: dict) -> None:
    """'?? million' hung on 'Why can't this lock turn with the wrong key?' and the number never came (lock 2026-12-18): a
    badge whose number the Short neither says nor shows later comes off."""
    beats = o.get("beats") or []
    v0 = (beats[0].get("visual") or {}) if beats else {}
    if len(beats) > 1 and v0.get("badge"):
        rest = " ".join([b.get("say") or "" for b in beats] + [str(t) for b in beats[1:] for _, t in _visual_texts(b.get("visual") or {})])
        rest += " ".join(str((b.get("visual") or {}).get("value") or "") for b in beats[1:])
        if re.search(r"\b(?:its?|the|an?|and|or|of|in|by|on|at|to|was|is|were|are|this|that|with|for|from)\W*$", str(v0["badge"]), re.I):
            v0.pop("badge")   # '2020 its' (Betelgeuse 2026-12-18): half a phrase is no quantity
        elif _digits(str(v0["badge"])) and not _digits(str(v0["badge"])) & _digits(rest):
            v0.pop("badge")


def clean_takeaway(o: dict) -> None:
    """'Wrong key, misaligned pins, plug stuck. That is the whole secret.' / '... stacking bricks. Could you?': the closing card
    holds the point only."""
    v = ((o.get("beats") or [{}])[-1].get("visual") or {})
    if v.get("type") == "takeaway" and isinstance(v.get("text"), str):
        parts = re.split(r"(?<=[.!?])\s+", v["text"].strip())
        while len(parts) > 1 and (parts[-1].endswith("?") or re.match(r"(?:that|this|it)(?:'s| is| was)\s+(?:the|all|it|how|why)\b", parts[-1], re.I)):
            parts.pop()
        v["text"] = " ".join(parts)


def no_made_up_start(o: dict, facts: list[dict]) -> None:
    """'1969: Apollo missions begin' on a timeline, from a fact about 1969-1972 that tells no beginning (Velcro 2026-12-18):
    a beginning or an end no source states leaves the label."""
    ft = " ".join(f"{f.get('claim', '')} {f.get('quote') or ''}" for f in facts)
    if re.search(r"\b(beg[iau]n\w*|start\w*|first|end(?:s|ed)?|last|final\w*|launch\w*|found\w*|open\w*)\b", ft, re.I):
        return
    for b in o.get("beats") or []:
        v = b.get("visual") or {}
        for x in [v, *(p for p in v.get("points") or [] if isinstance(p, dict))]:
            if isinstance(x.get("label"), str) and (cut := BEGINS.sub("", x["label"])).strip():
                x["label"] = cut


def no_figure_twice(o: dict) -> None:
    """'... fresh water just 2.5. Of 1.39 billion cubic kilometres, fresh water holds just 2.5 percent.' over the same two bars
    (water 2026-12-18): a second sentence that only brings the percentage back is cut."""
    for b in (o.get("beats") or [])[1:-1]:
        if (b.get("visual") or {}).get("type") != "compare":
            continue
        keep: list[str] = []
        for t in re.split(r"(?<=[.!?])\s+", b.get("say") or ""):
            pct = set(re.findall(r"\d+(?:\.\d+)?(?=\s*(?:%|percent|per cent))", t))
            if keep and pct and pct <= set(re.findall(r"\d+(?:\.\d+)?", " ".join(keep))):
                continue
            keep.append(t)
        b["say"] = " ".join(keep)


def honest_lines(o: dict, key: str) -> None:
    """In place, never a reason to lose the topic (round 6, 2026-12-18): 'Most people guess a stadium's worth' is a claim no
    source backs -> 'You might guess ...'; white-line people standing for two chemicals -> the Short's own picture; 'height
    above sea level' over a bar for a mountain on Mars -> 'height'."""
    beats = o.get("beats") or []
    hook = next((b["visual"] for b in beats if (b.get("visual") or {}).get("type") == "hook"), {})
    shown = [(b.get("visual") or {}).get("icon") for b in beats]
    for b in beats:
        b["say"] = GUESS.sub(lambda m: "You might" if m.group(0)[0].isupper() else "you might", b.get("say", "")).replace("might would", "might")
        v = b.get("visual") or {}
        if v.get("type") == "quote":
            v = b["visual"] = plain_quote(v, b["say"], hook.get("icon"))
        # only a noun for a person counts: 'You might guess sharp studs pierce the ice' put two stick people under snow
        # chains, 'it relays signals' two of them for a Mars orbiter (round 7)
        if v.get("type") == "people" and key != "islamheritage" and hook.get("icon") and \
                not PERSON.search(f"{b['say']} {v.get('label', '')}"):
            pics = list(dict.fromkeys([*(o.get("icons") or {}), hook["icon"]]))
            pic = min(pics, key=lambda n: (shown.count(n), n == hook["icon"]))   # the least shown drawing
            shown.append(pic)
            b["visual"] = {"type": "icon", "icon": pic, "label": v.get("label") or ""}
        if v.get("type") == "icon":   # 'Heat shield facing the Sun' under a drawing of the Sun: show the thing the label names first
            lab = " " + " ".join(re.findall(r"[a-z0-9]+", str(v.get("label") or "").lower())) + " "
            at = {n: lab.find(" " + str(n).lower().replace("_", " ") + " ") for n in o.get("icons") or {}}
            first = min((n for n in at if at[n] >= 0), key=lambda n: (at[n], -len(n)), default=None)
            if first and first != v.get("icon"):
                v["icon"] = first
        place = v.get("place") if v.get("type") == "map" else None
        if isinstance(place, dict) and place.get("country") in (v.get("countries") or []) and \
                (str(place.get("name") or "").strip().lower() == str(place["country"]).strip().lower()
                 or (EB._num(place.get("lat")) is not None and EB._num(place.get("lon")) is not None and EB.country(place["country"]) is not None
                     and not EB.place_in_country(EB._num(place["lon"]), EB._num(place["lat"]), place["country"]))):
            v.pop("place")   # Velcro 2026-12-18: a pin for 'Switzerland' stood in Indiana; the lit-up country is the true part
        if v.get("type") in ("compare", "scale") and all(ENDS.fullmatch(str((v.get(k) or {}).get("label") or "").strip()) for k in "ab"):
            # 'Low end' beside 'High end' of one estimate is a range, not two things to compare (trees 2026-12-18)
            lo, hi = sorted(("a", "b"), key=lambda k: EB._num(v[k].get("value")) or 0)
            lo, hi = (str(v[k].get("display") or v[k].get("value") or "") for k in (lo, hi))
            v = b["visual"] = {"type": "bignum", "value": f"{re.match(r'[^ ]*', lo).group(0)} to {hi}",
                               "label": str(v.get("metric") or v.get("label") or v.get("title") or "The estimated range")}
        if v.get("type") == "bignum" and re.match(r"0,\d{3}", str(v.get("value", ""))):
            v["value"] = re.sub(r"^0,0*", "", str(v["value"]))   # a patent's padded '0,768,495' reads as a broken number
        if v.get("type") in ("compare", "scale") and OFF_EARTH.search(json.dumps(v, ensure_ascii=False)):
            for k in ("label", "title", "metric", "unit", "caption"):
                if isinstance(v.get(k), str):
                    v[k] = re.sub(r"\s*\(?\babove (?:mean )?sea level\)?", "", v[k], flags=re.I).strip() or "height"


def normalise_beats(o: dict, key: str, facts: list[dict], q: dict | None = None) -> dict:
    """Deterministic fixes before any rule is checked (zero-reject sprint), applied in the step's check AND on the
    object it returns (lab/kit/llm.py re-parses the reply, so fixes made inside a check alone are lost):
    beat 1 is the hook; the hook badge is a number from the facts; a compared figure gets its year from the fact;
    narration over 75 words is trimmed in code."""
    if _strict(key):
        drop_non_quran_quotes(o)
    honest_lines(o, key)
    no_made_up_start(o, facts)
    not_perfect(o, facts)
    true_is_no_myth(o, facts)
    clean_takeaway(o)
    no_figure_twice(o)
    whole_title(o)
    one_map(o)
    if key == "howitworksdrawn":
        no_history(o)
    known = set().union(*(_digits(f["claim"]) for f in facts)) if facts else set()
    for b in o.get("beats") or []:
        b["say"], b["visual"] = _round_km(b.get("say", ""), known), _round_km(b.get("visual") or {}, known)
    beats = o.get("beats") or []
    if not beats:
        return o
    icons = list((o.get("icons") or {}).keys())
    v0 = beats[0].get("visual") or {}
    if v0.get("type") != "hook":
        j = next((k for k, b in enumerate(beats) if (b.get("visual") or {}).get("type") == "hook"), None)
        if j is not None:
            beats[0]["visual"], beats[j]["visual"] = beats[j]["visual"], v0
        elif v0.get("type") == "icon" and v0.get("icon"):
            v0["type"] = "hook"
        elif icons:
            beats[0]["visual"] = {"type": "hook", "icon": icons[0]}
    for b in beats[1:]:   # exactly one hook: a later one becomes a plain icon
        v = b.get("visual") or {}
        if v.get("type") == "hook":
            v["type"] = "icon"
            v.pop("badge", None)
    v0 = beats[0].get("visual") or {}
    if v0.get("type") == "hook" and not (isinstance(v0.get("badge"), str) and 1 <= len(v0["badge"]) <= 12 and re.search(r"\d", v0["badge"])):
        cands = []
        for b in beats[1:]:
            v = b.get("visual") or {}
            if v.get("type") == "bignum":
                cands.append(str(v.get("value", "")))
            for k in "ab":
                cands.append(str((v.get(k) or {}).get("display", "")))
        cands = [c.strip() for c in cands if c and re.search(r"\d", c) and len(c.strip()) <= 12 and not BOUND.search(c)]
        if cands:
            v0["badge"] = cands[0]
    v0 = beats[0].get("visual") or {}
    spec0 = (o.get("icons") or {}).get(v0.get("icon"))
    if v0.get("type") == "hook" and spec0 is not None and not v0.get("namecard"):
        words = _icon_words(v0["icon"], spec0)
        nums = _digits(str(v0.get("badge") or ""))
        fs = [f for n in nums for f in _facts_with(n, facts)]
        if not fs or not any(_subject_fits(f, words) for f in fs):
            for f in sorted(facts, key=lambda f: not _measured(f["claim"])):
                nb = _badge_from(f) if _subject_fits(f, words) else None
                if nb:
                    v0["badge"] = nb
                    break
    if v0.get("type") == "hook" and isinstance(v0.get("badge"), str):
        v0["badge"] = hedged_badge(v0["badge"], facts)
    if v0.get("type") == "hook" and badge_errors(v0.get("badge")):
        # hook sprint: a bare number or year on frame 0 gets its unit from the fact that gives it, else another quantity
        nums = _digits(str(v0.get("badge")))
        pool = [f for f in facts if nums and nums <= fact_numbers(f["claim"])] + sorted(facts, key=lambda f: not _measured(f["claim"]))
        if spec0 is not None and not v0.get("namecard"):
            # only a number about the drawn subject (tag_errors): run 50242940409 swapped a date for the Hejaz line's
            # '810 km' main-line fact and the topic was rejected; a weak badge is better than a rejected Short
            words = _icon_words(v0["icon"], spec0)
            pool = [f for f in pool if _subject_fits(f, words)]
        for f in pool:
            nb = _badge_from(f)
            if nb and not badge_errors(nb):
                v0["badge"] = hedged_badge(nb, facts)
                break
        if badge_errors(v0.get("badge")) and not v0.get("namecard"):
            # '1 September' over "How far did this railway stretch?" answers nothing: no badge beats a weak one (the
            # zoom cut still changes the frame; a name card has no zoom, so it keeps its badge)
            v0.pop("badge")
    if v0.get("type") == "hook" and "badge" in v0 and not (isinstance(v0["badge"], str) and 1 <= len(v0["badge"]) <= 12
                                                          and re.search(r"\d", v0["badge"])):
        v0.pop("badge")   # wordy or empty with no better number in the facts: never a reason to lose the topic
    if len(beats) >= 5 and not v0.get("namecard"):   # the whole Short, not a stub
        badge_is_told(o)
    ranges = [m.groups() for f in facts for m in re.finditer(r"(?<![\d.,])(\d+(?:\.\d+)?)\s*%?\s*(?:-|–|to)\s*(\d+(?:\.\d+)?)\s*(?:%|percent)",
                                                             f["claim"] + " " + (f.get("quote") or ""))]
    for b in beats:   # round 12/13: a bar labelled '80' or '12%' where the source gives 70 to 80% or 12-14%
        for k in "ab":
            side = (b.get("visual") or {}).get(k)
            if isinstance(side, dict) and (m := re.fullmatch(r"\W*(\d+(?:\.\d+)?)\s*(%?)", str(side.get("display") or "").strip())):
                for lo, hi in ranges:
                    if m.group(1) in (lo, hi) and "%" in m.group(2) + str((b.get("visual") or {}).get("unit") or ""):
                        side["display"] = f"{lo}–{hi}%"
                        break
    for b in beats:   # a compared figure's year from the fact that gives it (any channel; required on worldinnumbers)
        v = b.get("visual") or {}
        if v.get("type") in ("compare", "scale") and not re.search(r"\b(1[5-9]|20)\d\d\b", str(v.get("year", ""))):
            yrs = set()
            for k in "ab":
                s = v.get(k) or {}
                nums = _digits(str(s.get("display", ""))) | ({f"{s['value']:g}"} if isinstance(s.get("value"), (int, float)) else set())
                for f in facts:
                    if nums & _digits(f["claim"]):   # the fact that gives THIS figure (c/ev: a 'Saturn' label pulled
                        # Galileo's 1610 onto a km scale, judge 62)
                        yrs |= set(re.findall(r"\b(?:1[5-9]|20)\d\d\b", f["claim"]))
            yrs = sorted(yrs)
            if yrs:
                v["year"] = yrs[-1] if len(yrs) == 1 else f"{yrs[0]}-{yrs[-1]}"
    split_static(beats)
    trim_words(beats)
    ease_takeaway(beats)
    return o


def ease_takeaway(beats: list[dict], target: float = 4.6) -> None:
    """The closing takeaway card is held at most 5 s (r14 Bennu lost the topic on '~5.8 s'): when its narration is
    longer, its leading sentences move onto the beat before it if that one is a moving picture (no hold limit there),
    keeping the last sentence (the payoff line and question) on the card."""
    if len(beats) < 2:
        return
    last, prev = beats[-1], beats[-2]
    v, pv = last.get("visual") or {}, prev.get("visual") or {}
    if v.get("type") != "takeaway" or pv.get("type") in EB.STATIC or EB.text_only(pv) or pv.get("type") == "takeaway":
        return
    sents = [x for x in re.split(r"(?<=[.!?])\s+", (last.get("say") or "").strip()) if x]
    moved = []
    while len(sents) > 1 and spoken_seconds(" ".join(sents)) > target:
        moved.append(sents.pop(0))
    if moved:
        prev["say"] = (prev.get("say") or "").rstrip() + " " + " ".join(moved)
        last["say"] = " ".join(sents)


def ask_only(d: dict, problems: list[str]) -> dict | None:
    """The draft with only the closing question spoken over the takeaway card, when the real voice runs past the card's
    limit: the card's own text already shows the payoff. The writer cannot hear seconds, and this one rule lost the
    mantis shrimp, the thermos (twice) and Venus on 2026-12-18. None = the closing card is not the problem."""
    beats = d.get("beats") or []
    if not beats or not any("closing takeaway card holds" in p for p in problems):
        return None
    last = beats[-1]
    v = last.get("visual") or {}
    sents = [x for x in re.split(r"(?<=[.!?])\s+", (last.get("say") or "").strip()) if x]
    if v.get("type") != "takeaway" or not str(v.get("text") or "").strip() or len(sents) < 2 or not sents[-1].endswith("?"):
        return None
    return {**d, "beats": [*beats[:-1], {**last, "say": sents[-1]}]}


FILLERS = [r"\bactually,?\s+", r"\breally\s+", r"\bjust\s+", r"\bvery\s+", r"\bin fact,?\s+", r"\bbasically,?\s+",
           r"\bsimply\s+", r"\bliterally\s+", r"\bof course,?\s+", r"\btruly\s+", r"\bindeed,?\s+"]


def _words(beats) -> int:
    return sum(len(b.get("say", "").split()) for b in beats)


def split_static(beats: list[dict]) -> None:
    """An icon held too long for its line becomes two beats, the second a tilted close-up of the same drawing. The thermos
    topic (2026-12-18) was lost over a 5.8 s icon after twelve drafts: the writer cannot count seconds, code can."""
    i = 0
    while i < len(beats) and len(beats) < 8:
        b = beats[i]
        v = b.get("visual") or {}
        if i and v.get("type") == "icon" and not (v.get("closeup") or v.get("namecard") or v.get("variant")) and \
                spoken_seconds(b.get("say", "")) > EB.PUNCH_MAX_S.get("icon", EB.STATIC_MAX_S) + 0.3:
            two = EB._split_say(b["say"])
            if two and min(len(x.split()) for x in two) >= 5:
                beats[i:i + 1] = [{**b, "say": two[0]}, {**b, "say": two[1], "visual": {**v, "closeup": True}}]
                i += 1
        i += 1


def trim_words(beats: list[dict], hi: int = 75, lo: int = 55) -> None:
    """Narration over 75 words: filler words first, then whole number-free sentences of middle beats that have two."""
    if _words(beats) <= hi or len(beats) < 3:
        return
    for i in range(1, len(beats) - 1):
        for pat in FILLERS:
            if _words(beats) <= hi:
                return
            beats[i]["say"] = re.sub(pat, "", beats[i]["say"], count=1, flags=re.I).strip()
            beats[i]["say"] = beats[i]["say"][:1].upper() + beats[i]["say"][1:]
    while _words(beats) > hi:
        opts = []
        for i in range(1, len(beats) - 1):
            ss = [x for x in re.split(r"(?<=[.?!])\s+", beats[i].get("say", "").strip()) if x]
            if len(ss) < 2:
                continue
            for k, s in enumerate(ss):
                rest = " ".join(ss[:k] + ss[k + 1:])
                if re.search(r"\d", s) or len(rest.split()) < 5 or s.endswith("?"):
                    continue
                left = _words(beats) - len(s.split())
                if left >= lo:
                    opts.append((left <= hi, -abs(left - hi), i, rest))
        if not opts:
            return
        _, _, i, rest = max(opts)
        beats[i]["say"] = rest



BEAT_RULES = ("PRE-RENDER RULES (code checks these before anything is drawn; a draft that breaks one is sent back): "
              "5-8 beats. A static picture (hook, icon, name card, bignum, quote, verdict) is on screen only while its own "
              "beat is spoken, so its 'say' is at most 8 spoken words (a number counts as the words said aloud: 1,250 = "
              "'one thousand two hundred fifty' = 5 words); put longer explanations on MOVING visuals: compare, scale, map, "
              "timeline, people. Never two text-only cards (bignum, quote, verdict) in a row. The last beat (takeaway) says "
              "at most 14 words. No superlative (fastest, largest, oldest, best, record...) unless a checked fact says it. A number on a picture (hook badge, icon label) must be a fact ABOUT that pictured thing "
              "(a fact about egg white never sits on a whole egg; a sprinter's speed never sits on a fish). compare/scale: "
              "each bar is an object whose number a checked fact gives, both bars use the same unit, 'display' is exactly "
              "that number (never '<1 s', '>5' or 'up to'), and the bigger is at most 40 times the smaller (else say "
              "'N times' in a bignum). Multipliers ('doubled', 'tripled', '3 times') must be the real ratio of two fact "
              "numbers. The object the title asks about is drawn (an icon) or named on a compare/scale/map label. A map fills "
              "whole countries: only countries the facts name (or a continent they name), never for latitudes, "
              "hemispheres, polar regions or the equator. Name a source (aloud, on a quote card) only if a checked fact "
              "comes from it; a quote card quotes a checked fact. Icons never contain letters, words or logos. Never say "
              "'first time', 'only in', 'not until', 'took N years' or 'N years later' unless a checked fact says exactly that.")
DIAGRAM_RULE = {"howitworksdrawn": " This channel shows HOW things work: one of the icons is a cutaway diagram of the "
                                   "mechanism (its 'what' starts with 'cutaway diagram of' and names its 3-5 working parts) "
                                   "and an icon beat shows it while the narration explains the mechanism."}


def write_beats(cli, key, cfg, text, topic, facts, q, strict, res: dict | None = None) -> dict:
    fl = "\n".join(f"- {f['claim']} [{f['source_name']}]" + (f" (about: {f['context'][:260]})" if f.get("context") and
                   re.match(r"(The|It|Its|This|These|They|Their)\b", f["claim"]) else "") for f in facts)
    kind = "hadith" if q and q.get("url") else "Quran verse"
    qtxt = (f"\nA checked {kind} is available: {q['ref']}: \"{q['english']}\". You may use it in ONE quote beat as "
            '{"type":"quote","quran":true,"text":"","ref":""} and say in English what it means (never recite Arabic)'
            + (", naming it aloud as 'a hadith in Sahih al-Bukhari'; add nothing the quoted words do not say." if q.get("url") else ".")) if q else ""
    p = (f"{text}\n\nWrite today's Short about: {topic['topic']} ({topic['format']}).\nChecked facts (use ONLY these facts "
         f"and numbers; nothing else):\n{fl}{qtxt}\n\n{PART_DOC}\nIcons already drawn for this channel (free to reuse by exactly this name): "
         f"{', '.join(sorted(icon_library(key))) or 'none yet'}.\n\n"
         + BEAT_RULES + DIAGRAM_RULE.get(key, "") + "\n"
         "Rules: 5-8 beats; each beat = one or two spoken sentences of at most 20 words (a picture held longer looks static) ('say', plain spoken English, numbers as digits) + one "
         "visual that shows exactly what is said; every label reads as a complete phrase (e.g. '600 times heavier than a human "
         "heart', never a clipped fragment). Count-up numbers: put the number in a bignum beat that lasts at least 2 sentences "
         "only if the number is the point. Total 55-70 words (count them; 20-25 seconds); the first 2 seconds carry the whole hook. Beat 1 is the hook: its first "
         "is ONE sentence only: the curiosity question (at most 8 words, no number or year in it, said in about 1.5 s) that names the real subject or points at it ('this noria'); visual type hook, whose badge is the most surprising quantity WITH its unit. "
         "Keep the payoff for the second half. Vary the visuals (no type more than twice, except people on manners topics). "
         "The last beat: visual takeaway (one line that sums it up) and its say lands THE PAYOFF, the most surprising number or twist, then ENDS on ONE short question to the viewer (<= 9 words, e.g. 'Did you guess that high?' or 'Which one would you pick?') that they answer in the comments; no 'Follow for' line (the Short loops straight back into its hook question). Beat 2 is the hardest-working line: it must NOT answer. It raises the stakes: a tempting answer that the facts prove wrong (never one that is partly right), a 'but', or a twist that makes the answer feel urgent (vary it from Short to Short: a wrong guess like 'You might guess half. It is not even close.' (never claim what 'most people' think: no source says it), a 'but' like 'But that is not the strange part.', or a twist; never the same opening words every day). No dates, sources, estimates or caveats in beats 1-2; put a needed year later in the Short. Every beat must make the viewer want the next one. "
         "Write like a top science communicator: every sentence adds a fact, a comparison a viewer can picture, or the "
         "payoff. No filler ('here is the number', 'let's see', 'we will use', 'in this video'). Two quantities = one "
         "compare or scale beat, not two bignum beats. Use the exact metric names from the facts (if a fact says 'total area', "
         "never write 'land area'); compare like with like (same year, same metric). Units written the same way everywhere (km/h, never kph). An icon may appear "
         "in at most 2 beats; prefer bignum/compare/scale/map/timeline for the middle. Build curiosity: the hook asks, the middle adds tension, the "
         "answer lands in the second half with the most surprising comparison. "
         "Hook: beat 1 OPENS with one curiosity question (<= 9 words) built from ONE of these formulas, and hook_formula is "
         "its name. The question names the real subject, a viewer can picture it with the sound off, and the facts answer it "
         "in the second half (never invent a person, cost or result): "
         + "; ".join(f"{n}: {t} (e.g. '{e}')" for n, t, e in QUESTION_HOOKS) + ". "
         "end_question: the same question the last beat ends on, word for word (<= 8 words if possible). "
         "hook_title: the question on screen, <= 34 characters, names the subject. title: EXACTLY the question beat 1 "
         f"speaks (10-70 characters, ending with '?'), then one space, ONE emoji that shows the subject, one space, "
         f"{TITLE_TAG.get(key, '#shorts')} (e.g. 'How many Earths fit inside Jupiter? 🪐 #worldfacts'); no other emoji, "
         "no clickbait the facts do not pay off. description: 1-3 plain sentences. hashtags: #shorts plus 3-6 "
         "relevant ones. accent2: a hex colour for the second option that contrasts with the channel colour "
         f"rgb{tuple(cfg['style']['accent'])} on a dark background." + lessons_for(key))
    if strict:
        p += ("\nThis channel's rules are strict (see above): respectful, no rulings, no sects, no politics, never a prophet or "
              "companion as a figure; people beats are only for everyday good manners. Say 'peace be upon him' after the "
              "Prophet's name if you mention him.")

    plain = p   # a rejected draft is rewritten without the picked hook: the hook may be what the facts cannot answer
    hk = best_hook(cli, key, topic, facts, res)
    if hk:   # the picked hook (3 free candidates, scored on surprise + clarity + truth) opens the Short word for word
        p += (f"\nUse this opening, already checked: beat 1 starts with exactly {hk['question']!r} (visual hook with "
              + (f"badge {hk['badge']!r}" if hk["badge"] else "badge null: the answer is not a number")
              + f"); hook_title {hk['hook_title']!r}; the title is that question + one emoji + the tag. "
              + (f"THE ANSWER, which the second half must say plainly: {hk['answer']} Every other line leads to it or proves it."
                 if hk.get("answer") else f"The answer comes from fact: {facts[hk['fact'] - 1]['claim']}"))
        if hk.get("answer"):
            plain = p   # a second model already answered this question from the facts: rewrites keep it
    beats = normalise_beats(beats_retry(cli, p, beats_check(key, cfg, facts, q)), key, facts, q)
    # free pre-render check: the on-screen question must be answered by the narration (the judge blocked a Hubble Short
    # whose headline asked 'why' and never said); one rewrite with the reason when it is not
    check = beats_check(key, cfg, facts, q)
    for attempt in range(1, 9):
        why, wrong = broken_promise(cli, beats), unsupported(cli, beats, facts)
        w = topic_word(topic)
        if not why and w and not says_word(w, " ".join(b["say"] for b in beats["beats"])):
            why = f"This Short is about the word {w!r} and where it comes from, but no line says the word {w!r}."
        unclear = None if why or wrong else review(cli, beats, facts)   # only a script whose facts hold is read as a viewer
        if not why and not wrong and not unclear:
            return beats
        if res is not None and unclear:
            res.setdefault("review", []).append(unclear)
        if res is not None and why:
            res.setdefault("promise", []).append(why)
        if res is not None and wrong:
            res.setdefault("support", []).append(wrong)
        # one bad middle line is cut rather than the whole script rewritten again (Velcro lost six drafts to its 1955 patent
        # line, 2026-12-18); the shorter script goes through every check from the top
        cut = cut_lines(beats, wrong or unclear, check) if attempt >= 2 and not why else None
        if cut:
            beats = cut
            continue
        if attempt >= 6:
            break
        note = "\n\nA reviewer rejected your previous draft:"
        if why:
            note += (f" {why} Either ask a question the checked facts answer exactly, or answer the question plainly with the "
                     "right fact.")
        if wrong:
            note += (f" These lines are not what the sources say: {wrong}. Correct or remove them; keep every line that was "
                     "right. Previous lines: " + " / ".join(b["say"] for b in beats["beats"]))
        if unclear:
            note += (f" A first-time viewer stumbled: {unclear}. Fix exactly these, keep the rest. Previous lines: "
                     + " / ".join(b["say"] for b in beats["beats"]))
        again = beats_retry(cli, plain + note, beats_check(key, cfg, facts, q))
        beats = normalise_beats(again, key, facts, q)
    # round 8 honey: 'how much energy is in honey?' was answered with a glycemic index; the judge let it through
    if why:
        raise StepFailed(f"the narration never answers its own question: {why[:200]}")
    if wrong:
        raise StepFailed(f"the narration says more than its sources: {wrong[:300]}")
    raise StepFailed(f"a first-time viewer cannot follow it: {unclear[:300]}")


def cut_lines(o: dict, complaint: str | None, check) -> dict | None:
    """A copy of the script without the one or two middle lines the complaint names, when it still holds every rule. Never the
    hook, the tease after it or the last line; None when the complaint is about the whole script."""
    beats, bad = o.get("beats") or [], set()
    for part in re.split(r"; (?=line \d+ \(|beat \d+ \(|the question )", complaint or ""):
        m = re.match(r"(?:line|beat) (\d+) \(", part)
        if not m:
            return None
        bad.add(int(m.group(1)) - 1)
    if not bad or len(bad) > 2 or min(bad) < 2 or max(bad) >= len(beats) - 1 or len(beats) - len(bad) < 5:
        return None
    new = json.loads(json.dumps({**o, "beats": [b for i, b in enumerate(beats) if i not in bad]}))
    return None if check(new) else new


PROMISE_SCHEMA = {"type": "object", "required": ["asks_for", "answer_said", "same_thing", "why"], "properties": {
    "asks_for": {"type": "string"}, "answer_said": {"type": "string"}, "same_thing": {"type": "boolean"}, "why": {"type": "string"}}}


SUPPORT_SCHEMA = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": {
    "type": "object", "required": ["n", "supported", "source", "why"], "properties": {
        "n": {"type": "integer"}, "supported": {"type": "boolean"}, "source": {"type": "string"}, "why": {"type": "string"}}}}}}


ABSOLUTE = re.compile(r"\b(any|every|all|always|never|nobody|no one|everyone|everything|nothing|instantly)\b", re.I)


def over_claims(say: str, source: str) -> str | None:
    """The absolute word of a statement that its source words do not share: 'Any predator that gets hit backs away fast'
    passed with no source (bombardier beetle, 2026-12-18). Questions and lines to the viewer are free."""
    for s in re.split(r"(?<=[.!?])\s+", say):
        m = ABSOLUTE.search(s)
        if re.match(r"\W*(myth|wrong|false|many (people )?(think|believe)|people (think|believe)|the myth)\b", s, re.I):
            continue   # the mistake itself, said to be corrected ('Myth: any key that fits will open it.', lock 2026-12-18)
        if m and not s.rstrip().endswith("?") and not re.search(r"\byou(r|'\w+)?\b|\bnot at all\b|\ball (?:the|its|their|of the|because)\b|\b(?:almost|nearly) (?:any|every|all)\b", s, re.I) \
                and not ABSOLUTE.search(source):
            return m.group(1)
    return None


def unsupported(cli, beats: dict, facts: list[dict]) -> str | None:
    """One free call before any drawing: every line against its source passages. Round 11 told an Egyptian tunnel's size
    about Iran, and turned '70 to 80%' into 'about 80'; the picture judge cannot see either."""
    src = "\n".join(f"- {f['claim']}" + (f' | source sentence: "{f["quote"]}"' if f.get("quote") else "")
                    + (f' | just before it: "{f["context"]}"' if f.get("context") else "") for f in facts)
    lines, more = [], []
    for i, b in enumerate(beats["beats"]):
        shown = "; ".join(t for _, t in _visual_texts(b.get("visual")))
        lines.append(f"{i + 1}. SAYS: {b['say']} | ON SCREEN: {shown}")
        for url in dict.fromkeys(f.get("source_url") for f in facts):
            if _PAGES.get(url):
                more.append(FG.passages(b["say"], _PAGES[url], 700))
    extra = "\n".join(dict.fromkeys(m for m in more if m))[:7000]
    try:
        items = cli.json_step("support", (
            "You check a short video script against its sources, line by line. supported=false ONLY for a real error:\n"
            "a) a figure or detail that the source gives for a DIFFERENT place, thing, person or time than the script does;\n"
            "b) a range given as one end ('70 to 80%' told as 'about 80%'), or an estimate told as exact;\n"
            "c) a factual claim, cause or step that no source text below states or plainly implies, or that contradicts it.\n"
            "d) two DIFFERENT places or things are ranked by a figure that changes over time (people, money, output) with "
            "years more than 5 apart (Delhi 2011 against Tokyo 2023).\n"
            "e) a line that claims more than the source: 'any', 'every', 'all', 'always', 'never', 'instantly' where the source "
            "says 'some', 'in some cases' or nothing of the kind.\n"
            "f) a tempting wrong answer ('You might guess a rich queen.') that is in truth right or partly right by what you know or "
            "the sources say (the road is named after the queen who paid for it), or its correction ('But no single builder could "
            "finish this.') that no source states. A teasing line that is not such a guess is fine.\n"
            "g) words the script adds to explain a term or a figure that are wrong by what you know ('one sunrise-to-sunset solar "
            "day: 116.75 days' on Venus: a solar day runs from one sunrise to the NEXT sunrise, sunset is half of it).\n"
            "h) ON SCREEN words that say something else than the source, a direction or a from/to turned round above all ('6.1 km "
            "route east FROM the river' when the source puts the river's intake 6.1 km east of the palace); a dated label that gives an event another year than it had ('1969: Apollo missions begin').\n"
            "supported=true for questions, a common mistake named as one ('Myth: ...') that the next line corrects, a guess that really is wrong, calls to the viewer, simple arithmetic or "
            "comparison of sourced figures, rounding, and plain paraphrase. source: the source words that support the line, "
            "copied, or ''. why: one sentence, only when false, with the correct wording.\n\nSCRIPT\n" + "\n".join(lines)
            + "\n\nCHECKED FACTS\n" + src + ("\n\nMORE TEXT FROM THE SAME PAGES\n" + extra if extra else "")),
            SUPPORT_SCHEMA, max_tokens=3000)["items"]
    except StepFailed:
        return None
    bad = [f"beat {x['n']} ({beats['beats'][x['n'] - 1]['say'][:60]!r}): {x['why'].strip()[:220]}" for x in items
           if not x["supported"] and x["why"].strip() and 1 <= x["n"] <= len(beats["beats"])]
    for x in items:
        if x["supported"] and 1 <= x["n"] <= len(beats["beats"]) and (w := over_claims(beats["beats"][x["n"] - 1]["say"], x.get("source") or "")):
            bad.append(f"beat {x['n']} ({beats['beats'][x['n'] - 1]['say'][:60]!r}): no source says {w!r}; say only what the facts say, without {w!r}")
    return "; ".join(bad) or None


REVIEW_SCHEMA = {"type": "object", "required": ["question", "true_answer", "script_answer", "answers_it", "problems"], "properties": {
    "question": {"type": "string"}, "true_answer": {"type": "string"}, "script_answer": {"type": "string"},
    "answers_it": {"type": "boolean"}, "problems": {"type": "array", "items": {
        "type": "object", "required": ["n", "kind", "blocking", "fix"], "properties": {
            "n": {"type": "integer"}, "kind": {"type": "string"}, "blocking": {"type": "boolean"}, "fix": {"type": "string"}}}}}}


def review(cli, beats: dict, facts: list[dict]) -> str | None:
    """One free call by a second model (not the writer), reading the whole script as a first-time viewer. Round 13: a probe
    'chased its asteroid for six years' (it arrived after 3.5), a price list nobody introduced, stick people as cold air."""
    lines, what = [], {n: (s.get("what") if isinstance(s, dict) else str(s)) or n for n, s in (beats.get("icons") or {}).items()}
    for i, b in enumerate(beats["beats"]):
        v = b.get("visual") or {}
        drawn = f"simple drawing of {str(what.get(v.get('icon'), v.get('icon')))[:110]}"
        shown = "; ".join(t for k, t in _visual_texts(v) if k not in ("motion", "badge", "left", "right", "place.country"))
        if v.get("badge") and re.search(r"\d", str(v["badge"])):
            shown += "; a teaser sticker with the number hidden as '??'"
        pic = {"icon": drawn, "hook": drawn, "people": "two stick people",
               "map": f"map of {', '.join(v.get('countries') or [])}"}.get(v.get("type"), v.get("type"))
        lines.append(f"{i + 1}. SAYS: {b['say']} | PICTURE: {pic} | TEXT ON IT: {shown}")
    try:
        o = cli.json_step("review", (
            "You see a 20-second video script for the first time. You know nothing about the subject. Headline: "
            f"{beats.get('hook_title')!r}. Title: {beats.get('title')!r}.\n\nSCRIPT\n" + "\n".join(lines) + "\n\nCHECKED FACTS\n"
            + "\n".join(f"- {f['claim']}" for f in facts) +
            "\n\nFirst work out: question = what line 1 asks; true_answer = the correct answer from the facts alone (do the "
            "arithmetic on the dates: from which event to which event does the asked time run?); script_answer = what the "
            "script answers; answers_it = the script's answer is that true answer, not a neighbouring figure.\n"
            "Then problems, one per fault, n = line number, blocking = true only for these:\n"
            "- 'unclear': a line uses a thing, name or number that was never introduced, so a newcomer is lost;\n"
            "- 'unrelated': a line has nothing to do with the headline question (a leftover fact);\n"
            "- 'picture': the picture or the text on it shows something else than the words being said (people standing in for "
            "air, a height label while the voice talks about blood). A still drawing cannot show an action or a named person: a "
            "picture of the object the line is about is right; text on it that names a different thing is not;\n"
            "- 'contradiction': two lines or two numbers contradict each other;\n"
            "- 'repeat': a line says again what an earlier line said (the last line may sum up).\n"
            "- 'source': a line says where a figure is written ('the mission log lists', 'records show', 'a study found') and no "
            "checked fact names that document; fix = state the figure plainly;\n"
            "- 'jargon': a technical word or a part ('setae', 'cladding', 'each hair') a 12-year-old does not know and no line "
            "explains;\n- 'broken': a sentence is cut short or is not correct spoken English ('Near 100 degrees, vaporizing a fifth of "
            "it.'); short punchy phrases ('Not even close.', '121 grams.') are fine.\nLine 1 shows the subject and the question on purpose; never ask to change line 1's picture or sticker.\n"
            "A plain but correct script has no problems: return an empty list. Taste, style and missing detail are never "
            "blocking. fix = one concrete sentence: what to say or show instead."), REVIEW_SCHEMA, max_tokens=8000)
    except StepFailed:
        return None
    out = [] if o["answers_it"] else [f"the question {o['question'][:90]!r} has the answer {o['true_answer'][:90]!r}, but the script "
                                      f"answers {o['script_answer'][:90]!r}"]
    out += [f"line {x['n']} ({x['kind'][:20]}): {x['fix'].strip()[:180]}" for x in o["problems"] if x["blocking"] and x["fix"].strip()
            and 1 <= x["n"] <= len(beats["beats"])]
    return "; ".join(out) or None


def broken_promise(cli, beats: dict) -> str | None:
    """One free call before any drawing or render: the reason the narration does not answer its headline, or None."""
    try:
        v = cli.json_step("promise", (
            f"On-screen headline for the whole Short: {beats['hook_title']!r}. Title: {beats['title']!r}. Narration: "
            + " ".join(b["say"] for b in beats["beats"]) + "\n\nasks_for: what exactly the headline and title ask for, in a few "
            "words (a cause, a place, a name, or which quantity: energy, age, height, speed ...). answer_said: the words of the "
            "narration that answer it, copied exactly, or '' if nothing does. same_thing: true only if answer_said gives exactly "
            "what is asked. A neighbouring figure is NOT an answer (asked for energy, told the glycemic index: false; asked how "
            "old, told how big: false). If the headline is a statement, same_thing = the narration delivers it. A correct short "
            "answer is enough; do not ask for more detail. why: one sentence."), PROMISE_SCHEMA, max_tokens=900)
    except StepFailed:
        return None
    if v["same_thing"] and v["answer_said"].strip():
        return None
    return f"it asks for {v['asks_for'].strip()[:80]!r} but: {v['why'].strip()[:200]}"


METRIC_WORDS = ("land", "total", "water", "surface", "nominal", "ppp", "per capita", "gdp", "population", "metro", "metropolitan",
                "urban", "city proper", "average", "median", "mean", "peak", "maximum", "minimum", "record", "annual", "daily",
                "net", "gross", "dry", "wet", "sea level", "orbital", "diameter", "radius", "circumference", "mass", "weight")


def metric_errors(o: dict, facts: list[dict]) -> list[str]:
    """A metric word on screen or in the title (land, total, GDP, average...) must be the one the checked facts use,
    so 'land area' can never label a total-area figure."""
    ft = " ".join(f["claim"] for f in facts).lower()
    shown = [("title", o.get("title", "")), ("hook_title", o.get("hook_title", "")), ("description", o.get("description", ""))]
    for i, b in enumerate(o.get("beats") or []):
        v = b.get("visual") or {}
        shown.append((f"beat {i + 1} visual", json.dumps({k: v[k] for k in v if k not in ("icon", "type")}, ensure_ascii=False)))
    errs = []
    for where, t in shown:
        for w in METRIC_WORDS:
            if re.search(rf"\b{re.escape(w)}\b", t.lower()) and not re.search(rf"\b{re.escape(w)}\b", ft):
                errs.append(f"{where} says '{w}' but the checked facts never do; use the facts' exact metric (compare like with like)")
    return errs


def salvage_pictures(o: dict, check) -> dict | None:
    """A whole script was thrown away for one bad picture (2026-12-18: a two-date timeline under the trees, a number label on
    the wrong drawing under Voyager). When every complaint left after the repairs is about single beats, those beats show
    one of the Short's own drawings without a label, and the full check runs again. None = it still does not hold."""
    for _ in range(4):
        errs = check(o)
        if not errs:
            return o
        bad, beats, tagged = set(), o.get("beats") or [], False
        for e in errs:
            m = re.match(r"beats? (\d+)(?:-(\d+))?: (?:the (badge|label) number)?", e)
            if not m:
                return None
            n = int(m.group(2) or m.group(1)) - 1
            if m.group(3) and n < len(beats):   # a right number on the wrong drawing (gecko, Voyager): the drawing stays, the number goes
                beats[n]["visual"].pop("badge", None) if m.group(3) == "badge" else beats[n]["visual"].update(label="")
                tagged = True
            else:
                bad.add(n)
        if tagged:
            continue
        if len(bad) > 2 or 0 in bad or max(bad) >= len(beats) - 1:
            return None
        for i in bad:
            shown = [(b.get("visual") or {}).get("icon") for b in beats]
            near = {shown[i - 1], shown[i + 1]}
            pics = [n for n in dict.fromkeys([*(o.get("icons") or {}), *(x for x in shown if x)]) if shown.count(n) < 3]
            if not pics:
                return None
            line = " ".join(FG.content(beats[i].get("say", "")))
            beats[i]["visual"] = {"type": "icon", "label": "", "icon": min(pics, key=lambda n: (
                -sum(len(t) > 3 and t[:5] in line for t in str(n).split("_")), n in near, shown.count(n)))}
    return None


def beats_check(key, cfg, facts, q, icon_names=None):
    def check(o):
        humanize.clean_data(o)   # free fixes first (em dashes, invisible characters, stock words)
        normalise_beats(o, key, facts, q)
        d = {**o, "id": "check", "channel": key, "quran": q}
        d["icons"] = {k: {"shapes": [{"t": "circle", "cx": 100, "cy": 100, "r": 80, "fill": "#FFFFFF"}]} for k in (o.get("icons") or {})}
        errs = EB.layout_errors(d, cfg)
        errs += number_errors(d, facts, q)
        if len(o.get("icons") or {}) > MAX_ICONS:
            errs.append(f"at most {MAX_ICONS} icons")
        if len(o.get("title", "")) > 90:
            errs.append("title over 90 characters")
        # the badge is fixed in normalise_beats when any fact gives a quantity with a unit; when none does (run
        # 50059498027: al-Jazari's dates only) the bare number stays rather than rejecting the topic
        errs += packaging_errors(key, o) + hook_errors(o, badge=False)
        if not (o.get("hashtags") and o["hashtags"][0].lower() == "#shorts"):
            errs.append("hashtags must start with #shorts")
        if o.get("accent2") and not re.fullmatch(r"#[0-9A-Fa-f]{6}", o["accent2"]):
            errs.append("accent2 must be #RRGGBB")
        errs += metric_errors(o, facts) + overclaim_errors(o, facts) + broken_errors(o.get("beats") or [])
        errs += theory_errors(o.get("beats") or [], facts)
        # rounds 13/14: two stick people stood in for cold air, for uranium pipes and for a gecko's hairs. They fit only a line
        # about two people doing something to each other (manners Shorts build their scenes elsewhere)
        errs += [f"beat {i + 1}: two stick people do not show {b.get('say', '')[:60]!r}; use an icon of the thing said, a bignum, "
                 "compare, map or timeline" for i, b in enumerate(o.get("beats") or [])
                 if (b.get("visual") or {}).get("type") == "people" and not (key != "islamheritage" and re.search(
                     r"\b(shak\w*|handshakes?|greet\w*|wav(?:e[sd]?|ing)|hug\w*|kiss\w*|bow(?:s|ed|ing)?|guests?|strangers?|friends?|"
                     r"neighbou?rs?|gifts?|couples?|talk\w*|whisper\w*)\b", b.get("say", ""), re.I))]
        bs = o.get("beats") or []
        if key == "howitworksdrawn" and bs and not re.search(r"\b(who|when|invent\w*|old|year)\b", bs[0].get("say", ""), re.I):
            errs += [f"beat {i + 1}: no year, inventor or history in a how-it-works Short: say the next step of how it works instead"
                     for i, b in enumerate(bs) if HISTORY.search(b.get("say", ""))]   # what no_history could not cut (short script, last beat)
        errs += tag_errors(o, facts) + compare_errors(o, facts) + visual_errors(key, o, facts)
        if key == "worldinnumbers":
            for i, b in enumerate(o.get("beats") or []):
                v = b.get("visual") or {}
                if v.get("type") in ("compare", "scale") and side_needs_year(v, facts) and not re.search(
                        r"\b(1[5-9]|20)\d\d\b", str(v.get("year", "")) + str(v.get("unit", ""))):
                    errs.append(f"beat {i + 1}: a compared figure needs its year on screen (compare.year) and in the narration")
            used = _digits(json.dumps(o.get("beats") or [], ensure_ascii=False))
            if any(_measured(f["claim"]) and needs_year(f["claim"]) and used & _digits(f["claim"]) for f in facts) and not re.search(
                    r"\b(1[5-9]|20)\d\d\b", " ".join(b.get("say", "") for b in o.get("beats") or [])):
                errs.append("say the year of the figures in the narration")
        if key in DATED and not DATE_RE.search(" ".join(b.get("say", "") for b in o.get("beats") or [])):
            errs.append("say when it began (the year or century from the checked facts) in a middle beat")
        if re.search(r"\b(disputed|contested|uncertain|unproven|legend|traditionally|may have|possibly|probably)\b",
                     " ".join(f["claim"] for f in facts), re.I) and any((b.get("visual") or {}).get("type") == "verdict"
                                                                         for b in o.get("beats") or []):
            errs.append("the facts say this is disputed/uncertain: no MYTH/FACT stamp; say plainly that historians disagree")
        for k in ("title", "description", "hook_title"):
            errs += [f"{k}: {e}" for e in humanize.structure_errors(o.get(k, ""))]
        first = re.split(r"(?<=[.?!])\s", (o.get("description") or "").strip())[0]
        if len(first) > 125:
            errs.append("description: the first sentence must be under 125 characters (it is all the feed shows) and name the subject")
        if icon_names is not None:
            errs += [f"icon {n!r} does not exist; use only {sorted(icon_names)}" for n in (o.get("icons") or {}) if n not in icon_names]
        return errs
    check.salvage = lambda o: salvage_pictures(o, check)
    return check


MAX_ICONS = 4   # two (until 2026-12-18) forced a saw to stand for a gas bottle, a lab assistant and a waxy coating


def draw_icon(cli, name, what) -> dict:
    return step_fb(cli, "icon", (
        f"Draw '{what}' as a bold, flat-shaded, emoji-like icon made of simple SVG shapes in a 200x200 box (origin top-left, "
        "keep it inside roughly x 10-190, y 10-195). 8-22 shapes (short path data), painted back to front: a soft ground shadow first, main "
        "forms, a darker shade shape on one side, a light highlight, a dark outline stroke (sw 4-6) on the main silhouette. "
        "Colours #RRGGBB, bright and clear on a dark background. No text, no letters, no faces of real people, no religious "
        "figures. Shape keys: t (circle|ellipse|rect|path|polygon), fill, optional stroke, sw, opacity, cx, cy, r, rx, ry, "
        "x, y, w, h, d (path commands, numbers only), points, anim (none|bob|pulse|spin; at most 2 small parts animated). "
        f"It must read instantly as {what} at 300 px."), {"type": "object", "required": ["picture"], "properties": {"picture": PICTURE}},
        max_tokens=7000)["picture"]


def icon_png(shapes: list[dict], out: Path, name: str) -> Path | None:
    """Rasterise an icon (shape data) with headless Chrome on a mid-grey card; None when Chrome is missing."""
    import html as H
    import shutil
    import tempfile
    chrome = next((c for c in ("google-chrome", "chromium", "chromium-browser") if shutil.which(c)), None)
    if not chrome:
        return None
    el = []
    for sh in shapes:
        a = {"fill": sh.get("fill"), "stroke": sh.get("stroke"), "stroke-width": sh.get("sw"), "opacity": sh.get("opacity")}
        geo = {"circle": ("cx", "cy", "r"), "ellipse": ("cx", "cy", "rx", "ry"), "rect": ("x", "y", "w", "h", "rx"),
               "path": ("d",), "polygon": ("points",)}.get(sh.get("t"), ())
        for k in geo:
            a[{"w": "width", "h": "height"}.get(k, k)] = sh.get(k)
        attrs = " ".join(f'{k}="{H.escape(str(v))}"' for k, v in a.items() if v is not None)
        el.append(f"<{sh.get('t')} {attrs}/>")
    page = out / f"_icon_{name}.html"
    png = out / f"_icon_{name}.png"
    page.write_text(f'<body style="margin:0;background:#3A4150"><svg width="400" height="400" viewBox="0 0 200 200">{"".join(el)}</svg></body>')
    prof = tempfile.mkdtemp()
    try:
        subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--window-size=400,400",
                        "--host-resolver-rules=MAP * 127.0.0.1", f"--user-data-dir={prof}", f"--screenshot={png}", page.resolve().as_uri()],
                       check=True, timeout=60, capture_output=True)
    except Exception:
        return None
    finally:
        shutil.rmtree(prof, ignore_errors=True)
    return png if png.exists() else None


ICON_DIR = HERE / "icons"


def icon_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def icon_library(key: str) -> dict:
    f = ICON_DIR / f"{key}.json"
    return json.loads(f.read_text()) if f.exists() else {}


def save_icons(key: str, icons: dict, checks: list[dict]) -> None:
    """After a pass: icons a vision check confirmed are kept per channel, so the next Short reuses them for free."""
    ok = {c["icon"] for c in checks if c.get("matches")}
    lib = icon_library(key)
    for name, pic in icons.items():
        if name in ok and icon_key(name) not in lib:
            lib[icon_key(name)] = {"shapes": pic["shapes"]}
    if lib:
        ICON_DIR.mkdir(exist_ok=True)
        (ICON_DIR / f"{key}.json").write_text(json.dumps(dict(list(lib.items())[-80:]), separators=(",", ":")))


def out_key(res: dict) -> str:
    return str(res.get("channel") or "")


def icon_matches(cli, name, what, looks, pic, out: Path, res: dict) -> bool | None:
    """Free vision check against the REAL look (judge blocks: Pluto drawn as Earth, a domed mosque for the Kaaba,
    Sputnik 1 as a rocket). None when it cannot be checked."""
    png = icon_png(pic["shapes"], out, name)
    if png is None:
        return None
    sch = {"type": "object", "required": ["looks_like", "matches"], "properties": {"looks_like": {"type": "string"}, "matches": {"type": "boolean"}}}
    try:
        v = cli.json_step("iconcheck", (
            f"What does this simple icon show, in 2-6 words? It is meant to be '{what}', which really looks like: {looks or what}. "
            "matches=true only if a viewer would instantly read it as that specific thing AND its shape and colours fit that "
            "real look (a generic planet for a specific planet, a rocket for a satellite, any other building for a named "
            "building = false)."), sch, images=[png], max_tokens=400)
    except StepFailed:
        return None
    res.setdefault("icon_checks", []).append({"icon": name, "what": what, **v})
    # an animal only has to read as that animal: 'a dark beetle spraying mist from its rear' was turned down as 'a bombardier beetle'
    animal = out_key(res) == "hiddenpowers" and any(w in v["looks_like"].lower() for w in name.lower().split("_") if len(w) > 3)
    return bool(v["matches"]) or animal, v["looks_like"]


def checked_icon(cli, name, what, out: Path, res: dict, key: str = "", looks: str = "") -> dict | None:
    """Library icon if this channel already has a confirmed one; else draw + vision check, one redraw with the feedback;
    None when it still does not look like the real thing (the beat then shows a name card instead of a wrong picture)."""
    lib = icon_library(key) if key else {}
    if icon_key(name) in lib:
        res.setdefault("icons_reused", []).append(name)
        return lib[icon_key(name)]
    want = f"{what}, which really looks like: {looks}" if looks else what
    try:
        pic = draw_icon(cli, name, want)
        m = icon_matches(cli, name, what, looks, pic, out, res)
        if m is None or m[0]:
            return pic
        pic = draw_icon(cli, name, f"{want} (a previous drawing looked like '{m[1]}' instead; make the defining features of "
                                   "the real thing obvious: silhouette, proportions, colours, the one detail everyone recognises)")
    except StepFailed as e:   # an icon that cannot be drawn becomes a name card, not a lost Short
        res.setdefault("icons_replaced_by_namecard", []).append(name)
        res.setdefault("icon_errors", []).append(f"{name}: {str(e)[:160]}")
        return None
    m = icon_matches(cli, name, what, looks, pic, out, res)
    if m is None or m[0]:
        return pic
    res.setdefault("icons_replaced_by_namecard", []).append(name)
    return None


def judge(cli, out, d, facts, rules) -> dict:
    extra = ""
    if d.get("format") == "manners":
        r = d["ref"]
        extra = ("\nThis is a MANNERS SCENE: two plain white-line people act one everyday manner (Sami does it wrong, Rayan "
                 "does it well, Rayan kindly says the Prophet ﷺ taught it, a reference card, Sami does it right). The "
                 f"reference card must show exactly this text, fetched from the source by code: \"{r['text']}\" with the "
                 f"reference '{r['reference']}'" + (" and the Arabic of the verse" if r.get("arabic") else "") + ". Block if "
                 "the card shows a different text or reference, if any figure could be read as the Prophet, a companion or "
                 "his family, if Sami is mocked, if the actions on screen do not match what is said, or if anything states a "
                 "ruling. Judge the scene as a simple, friendly line-figure animation.")
    return cli.json_step("judge", (
        "You judge a 9:16 YouTube Short from its one-frame-per-second contact sheet (first image, timestamps top-left) and "
        f"its frame 0 (second image). Channel: {d['channel_name']}. Title: {d['title']}. Narration: "
        + " ".join(b["say"] for b in d["beats"]) + "\nChecked facts: " + "; ".join(f["claim"] for f in facts) +
        "\nThe named sources are shown on screen under the picture ('Source: ...') and listed in the description. Every "
        "fact above was copied word for word from its source page by code and passed two fact checks: an encyclopaedia "
        "such as Wikipedia quoted this way IS an acceptable reliable source on every channel; never block or mark down "
        "'Source: Wikipedia' for that reason. A '??' on the opening sticker ('?? min') is a deliberate teaser that the Short "
        "answers later, not a missing value." +
        extra + f"\n{rules}\nScore 0-100 for professional quality and clarity for a scrolling viewer; 75 is good enough to publish. "
        "blocking = defects that must stop release: overlapping, cropped or unreadable text; a picture or chart that shows "
        "something different from what is said or misleads (a Short whose subject is never drawn, people standing in for things that are not people, wrong country highlighted, bars in the wrong order of size); "
        "numbers that contradict each other or the facts; broken or empty frames; anything breaking the channel rules above. "
        "Empty list if none. Do not list taste. notes: at most 80 words."), JUDGE, images=[out / "sheet_judge.jpg", out / "frame0_judge.jpg"],
        max_tokens=1500)


_LAST_RES: list[dict] = []
KEEP_ON_ERROR = ("topic", "looked_up", "hook_candidates", "hook_unanswered", "hook_fit_failed", "promise", "support", "review", "rejected", "fact_gate", "fact_checks", "distances", "ground_errors", "prerender", "first_try",
                 "judge", "checks_failed", "repair_failed", "icons_replaced_by_namecard", "icon_errors", "places")


def run(a) -> dict:
    key, did = a.channel, a.id
    cfg, text = brief(key)
    strict = bool(cfg.get("strict_sources"))
    out = LAB / "out" / f"explain-{did}"
    cli = Client(out, max_usd=a.max_usd)
    res: dict = {"id": did, "channel": key, "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rejected": []}
    _LAST_RES.clear()
    _LAST_RES.append(res)   # main() keeps the fact-gate / pre-render diagnosis when the run raises
    uf = HERE / f"used_{key}.json"
    used = [x.lower() for x in (json.loads(uf.read_text()) if uf.exists() else [])]
    if key == "islamheritage":
        import manners
        mann, forced = manners.wanted(a.topic, cfg)
        if mann:
            return run_manners(a, cli, cfg, text, out, res, used, forced)
    import suggest   # lab/kit/suggest.py: viewer ideas from comments (skipped quietly without Supabase env)
    sug = [] if a.topic else suggest.new_topics(key)
    res["suggestions_offered"] = len(sug)
    topics = [{"topic": a.topic, "format": "any"}] if a.topic else pick_topics(cli, key, text, used, sug)
    drawn, spare = {}, None
    for topic in topics[:5]:
        try:
            facts, q = facts_for(cli, key, text, topic, strict, res)
            facts = [{**f, "claim": with_km(f["claim"])} for f in facts]
            try:
                beats = write_beats(cli, key, cfg, text, topic, facts, q, strict, res)
            except NoQuestion as e:
                if not e.need:
                    raise
                res.setdefault("looked_up", []).append(e.need)
                facts, q = facts_for(cli, key, text, topic, strict, res, e.need, facts)
                facts = [{**f, "claim": with_km(f["claim"])} for f in facts]
                beats = write_beats(cli, key, cfg, text, topic, facts, q, strict, res)
            hero = (beats["beats"][0].get("visual") or {}).get("icon")
            spec = (beats.get("icons") or {}).get(hero)
            if hero and spec and not spare:   # the subject itself must be drawable: a Short about a beetle that never
                # shows a beetle (round 6) gives way to the next topic, and is only used when every other topic fails
                s = spec if isinstance(spec, dict) else {"what": str(spec)}
                drawn[hero] = checked_icon(cli, hero, s.get("what") or hero, out, res, key, s.get("looks", ""))
                if drawn[hero] is None:
                    spare = (topic, facts, q, beats)
                    drawn = {}   # a later topic may use the same icon name; the spare gets fresh tries
                    res["rejected"].append({"topic": topic["topic"], "why": f"its subject ({hero}) could not be drawn"})
                    continue
            break
        except StepFailed as e:
            res["rejected"].append({"topic": topic["topic"], "why": str(e)[:400]})
            print("rejected", topic["topic"], str(e)[:200], flush=True)
    else:
        if spare is None:
            raise StepFailed(f"no topic passed the fact checks: {res['rejected']}")
        topic, facts, q, beats = spare
    icons, specs = {}, list((beats.get("icons") or {}).items())[:MAX_ICONS]

    def drawing(item):
        name, spec = item
        s = spec if isinstance(spec, dict) else {"what": str(spec)}
        return checked_icon(cli, name, s.get("what") or name, out, res, key, s.get("looks", ""))
    todo = [x for x in specs if x[0] not in drawn]
    with ThreadPoolExecutor(2) as ex:
        drawn.update(zip([n for n, _ in todo], ex.map(drawing, todo)))
    for name, spec in specs:
        what = spec.get("what") if isinstance(spec, dict) else str(spec)
        pic = drawn[name]
        if pic is not None:
            icons[name] = pic
            continue
        label = (spec.get("label") if isinstance(spec, dict) else "") or (what or name)
        for b in beats["beats"]:   # no wrong picture: those beats show the name as a card (whole words, never cut)
            v = b.get("visual") or {}
            if v.get("icon") == name:
                v["namecard"] = EB.namecard_text([label, name.replace("_", " "), what])
    if not stand_ins(beats["beats"], icons):
        raise StepFailed("no drawing came out right, so the video would open on text")
    sources = []
    for f in sorted(facts, key=lambda f: "wikipedia" in f["source_url"]):   # named institutions first
        f = {**f, "publisher": publisher(f["source_url"])}
        if f["source_url"] not in [s["url"] for s in sources]:
            sources.append({"name": f["source_name"], "url": f["source_url"], "publisher": f["publisher"]})
    if q:
        sources.append({"name": q["ref"], "url": q.get("url") or "https://quran.com/" + q["ref"].split()[1].replace(":", "/")})
    desc = beats["description"].strip() + "\n\nSources:\n" + "\n".join(f"- {s['name']}: {s['url']}" for s in sources)
    d = {"id": did, "channel": key, "channel_name": cfg["name"], "topic": topic["topic"], "format": topic["format"],
         "title": beats["title"][:90], "description": desc, "hashtags": beats["hashtags"][:7], "sources": sources,
         "hook_title": beats["hook_title"], "beats": beats["beats"], "icons": icons, "facts": facts, "quran": q,
         "accent2": beats.get("accent2") or "#F5F7FA", "end_question": spoken_question(beats)}
    humanize.clean_data(d)
    d["description"] = humanize.fix(d["description"])
    errs = EB.layout_errors(d, cfg)
    if errs:
        raise StepFailed(f"layout after icons: {errs[:4]}")
    (HERE / f"{did}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False))
    res.update({"topic": topic["topic"], "data_file": f"lab/explain/{did}.json", "facts": len(facts),
                "suggestion": topic.get("from_suggestion") or None})
    rules = "Channel rules:\n" + (HERE / "channels" / key / "beliefs.md").read_text()

    def apply(fixed: dict, base: dict) -> tuple[dict, list[str]]:
        """A rewritten draft on a copy of `base` (the current version is kept when the rewrite breaks a rule)."""
        humanize.clean_data(fixed)
        nd = json.loads(json.dumps(base))
        nd.update({k: fixed[k] for k in ("hook_title", "beats") if k in fixed})
        cards = namecards_of(base)
        for b in nd["beats"]:   # a failed drawing stays a name card in the rewrite
            v = b.get("visual") or {}
            if v.get("icon") in cards and v["icon"] not in nd["icons"]:
                v["namecard"] = cards[v["icon"]]
        nd["title"] = fixed.get("title", nd["title"])[:90]
        if fixed.get("description"):
            nd["description"] = fixed["description"].strip() + "\n\nSources:\n" + "\n".join(f"- {s['name']}: {s['url']}" for s in sources)
        nd["end_question"] = spoken_question({**fixed, "beats": nd["beats"]}) or nd.get("end_question")
        return nd, EB.layout_errors(nd, cfg)

    def with_margin(d: dict) -> dict:
        res["hold_margin"] = 0.6
        return {**d, "hold_margin": 0.6}

    def rewritten(d: dict, problems: list[str]) -> dict:
        """The draft rewritten for the pre-render problems and checked again; StepFailed when no rewrite holds up."""
        fixed = rewrite_beats(cli, key, cfg, text, d, facts, q, problems)
        wrong = unsupported(cli, fixed, facts)   # a shortened line must still say what its source says
        lost = None if wrong else review(cli, {**d, **fixed}, facts)   # round 14 gecko: the rewrite put two stick people on the hairs
        if wrong or lost:
            res.setdefault("support" if wrong else "review", []).append(wrong or lost)
            fixed = rewrite_beats(cli, key, cfg, text, d, facts, q, problems + [
                f"not what the sources say: {wrong}" if wrong else f"a first-time viewer stumbled: {lost}"])
            if unsupported(cli, fixed, facts):
                raise StepFailed(f"the narration says more than its sources after a rewrite: {(wrong or lost)[:300]}")
            if review(cli, {**d, **fixed}, facts):
                raise StepFailed(f"a first-time viewer cannot follow the rewrite: {(lost or wrong)[:300]}")
        nd, errs = apply(fixed, d)
        if errs:
            raise StepFailed(f"layout after pre-render rewrite: {errs[:4]}")
        return nd

    def built(d: dict) -> dict:
        """Build + judge; a pre-render failure (timings, static pictures, empty parts) is rewritten by the free beats
        step up to twice, before any render or paid call. Returns the version that was rendered."""
        for rnd in range(3):
            try:
                build_and_judge(cli, out, d, facts, rules, res)
                return d
            except PreRender as e:
                res.setdefault("prerender", []).append(str(e)[:700])
                if not d.get("hold_margin") and near_holds(e.problems, 0.6 if rnd == 2 else 0.3):
                    # c/ih checkmate (3.1 s bignum), b/ev Venus (3.4 s icon): a hold a few tenths over its limit is
                    # rendered and judged; a rewrite for 0.2 s lost the whole Parker Solar Probe topic (2026-12-18)
                    nd = with_margin(d)
                    try:
                        build_and_judge(cli, out, nd, facts, rules, res)
                        return nd
                    except PreRender as e2:
                        res["prerender"].append(str(e2)[:700])
                        e = e2
                short = ask_only(d, e.problems)
                if short:
                    d = with_margin(short) if rnd == 2 else short
                    res["closing_question_only"] = True
                    try:
                        build_and_judge(cli, out, d, facts, rules, res)
                        return d
                    except PreRender as e3:
                        res["prerender"].append(str(e3)[:700])
                        e = e3
                if rnd == 2:
                    raise StepFailed(f"pre-render checks still fail after 2 free rewrites: {str(e)[:400]}")
                try:
                    d = rewritten(d, e.problems)
                except StepFailed as bad:   # a failed rewrite does not cost the topic: the draft is still whole
                    res.setdefault("rewrite_failed", []).append(str(bad)[:400])
                    if near_holds(e.problems) and not d.get("hold_margin"):
                        d = with_margin(d)
        return d

    d = built(d)
    if not res["pass"]:
        # ONE automatic repair round: the judge's blocking items and failed checks go back to the script step, the
        # Short is rebuilt, re-checked and re-judged once. A second failure skips the day (never published). A repair
        # that breaks a rule keeps the first version (no second render, no crash).
        res["first_try"] = {k: res[k] for k in ("judge", "checks_pass", "checks_failed")}
        try:
            fixed = repair(cli, key, cfg, text, d, facts, q, res)
            wrong = unsupported(cli, fixed, facts)
            if wrong:
                raise StepFailed(f"the repair says more than its sources: {wrong[:300]}")
        except StepFailed as e:
            res["repair_failed"] = str(e)[:400]
            (HERE / f"{did}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False))
            return res
        nd, errs = apply(fixed, d)
        if errs:
            res["repair_failed"] = f"layout after repair: {errs[:4]}"
            (HERE / f"{did}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False))
            return res
        res["repaired"] = True
        try:
            built(nd)
        except StepFailed as e:
            res["repair_failed"] = str(e)[:400]
            res.update({k: res["first_try"][k] for k in ("judge", "checks_pass", "checks_failed")})
            res["pass"] = False
            (HERE / f"{did}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False))
    return res


def run_manners(a, cli, cfg, text, out, res, used, forced) -> dict:
    """The manners scene Short (lab/explain/manners.py): curated topic -> reference fetched and matched (free, before
    any model call) -> the model writes the scene lines (free) -> code builds the beats -> render, checks, judge."""
    import manners
    import manners_src as MS
    key, did = a.channel, a.id
    res["format"] = "manners"
    d = entry = None
    for k, entry in enumerate(manners.candidates(used, forced)[:3]):
        ref = MS.verified(entry)
        if not ref:
            res["rejected"].append({"topic": f"manners:{entry['key']}", "why": "reference fetch failed or text did not match"})
            print("manners: reference not verified, topic dropped:", entry["key"], flush=True)
            continue
        p = manners.prompt(text, entry, ref)
        sources = [{"name": ref["reference"], "url": ref["url"], "publisher": ref["reference"]}]

        def assemble(o):
            dd = manners.build(entry, ref, o, k)
            dd.update({"id": did, "channel": key, "channel_name": cfg["name"], "topic": f"manners:{entry['key']}",
                       "format": "manners", "sources": sources, "icons": {}, "facts": [], "quran": None,
                       "accent2": "#FFD9A0", "_fetched_text": ref["text"]})
            ref_say = next(b["say"] for b in dd["beats"] if b["visual"]["type"] == "ref")
            humanize.clean_data(dd)
            for b in dd["beats"]:   # the reference is read exactly as fetched (no style fixes on it)
                if b["visual"]["type"] == "ref":
                    b["say"] = ref_say
            dd["description"] = humanize.fix(dd["description"]) + "\n\nReference:\n- " + ref["reference"] + ": " + ref["url"]
            return dd

        def check(o):
            errs = manners.line_errors(o)
            if errs:
                return errs
            dd = assemble(o)
            return manners.built_errors(dd) + EB.layout_errors(dd, cfg) + packaging_errors(key, dd)

        try:
            o = cli.json_step("beats", p, manners.SCHEMA, max_tokens=3000, check=check)
        except StepFailed as e:
            res["rejected"].append({"topic": f"manners:{entry['key']}", "why": str(e)[:400]})
            continue
        d = assemble(o)
        break
    if d is None:
        raise StepFailed(f"no manners topic passed: {res['rejected']}")
    (HERE / f"{did}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False))
    res.update({"topic": d["topic"], "data_file": f"lab/explain/{did}.json", "reference": d["ref"]["reference"],
                "reference_url": d["ref"]["url"], "reference_text": d["ref"]["text"]})
    rules = "Channel rules:\n" + (HERE / "channels" / key / "beliefs.md").read_text()
    facts = [{"claim": f"{d['ref']['reference']}: {d['ref']['text']}", "source_name": d["ref"]["reference"],
              "source_url": d["ref"]["url"]}]
    for rnd in range(3):   # pre-render failures (timings) and one judge repair: the lines are rewritten for free
        try:
            build_and_judge(cli, out, d, facts, rules, res)
        except PreRender as e:
            res.setdefault("prerender", []).append(str(e)[:700])
            if rnd == 2:
                raise StepFailed(f"pre-render checks still fail: {str(e)[:400]}")
            probs = e.problems
        else:
            if res["pass"] or res.get("repaired"):
                return res
            res["first_try"] = {k: res[k] for k in ("judge", "checks_pass", "checks_failed")}
            res["repaired"] = True
            probs = list(res["judge"].get("blocking") or []) + [f"judge notes: {res['judge'].get('notes', '')[:600]}"] + \
                [f"automatic check failed: {k} = {v}" for k, v in (res.get("checks_failed") or {}).items()]
        p2 = manners.prompt(text, entry, ref) + "\n\nA reviewer rejected the previous version. Fix every problem below " \
            "by changing your lines (shorter, clearer, matching what the people do); the scene and reference stay:\n- " + \
            "\n- ".join(probs) + "\nPrevious lines: " + json.dumps({k: o[k] for k in manners.SCHEMA["required"]}, ensure_ascii=False)
        try:
            o = cli.json_step("beats", p2, manners.SCHEMA, max_tokens=3000, check=check)
        except StepFailed as e2:
            res["repair_failed"] = str(e2)[:400]
            if "judge" in res and not res.get("pass"):
                return res
            raise
        d = assemble(o)
    return res


def geocode(name: str, country_name: str) -> tuple[float, float] | None:
    """OpenStreetMap Nominatim lookup (one request, generic client name). None when unreachable or not found."""
    import urllib.parse
    text = name if (not country_name or country_name.lower() in name.lower()) else f"{name}, {country_name}"
    # a town first (r22: 'Kairouan, Tunisia, Tunisia' found a street in Tunis, 150 km off), then anything by that name
    for extra in ({"featureType": "settlement"}, {}):
        q = urllib.parse.urlencode({"q": text, "format": "json", "limit": 1, **extra})
        try:
            r = urllib.request.Request(f"https://nominatim.openstreetmap.org/search?{q}", headers={"User-Agent": "shorts-lab/1.0"})
            with urllib.request.urlopen(r, timeout=15) as resp:
                js = json.loads(resp.read())
            if js:
                return float(js[0]["lat"]), float(js[0]["lon"])
        except Exception:
            return None
        time.sleep(1.1)
    return None


def verify_places(d: dict, res: dict) -> None:
    """Every map marker is checked against OpenStreetMap: a model coordinate more than 100 km off is replaced by the
    looked-up one; when the place cannot be looked up the marker is dropped (countries stay highlighted)."""
    for b in d["beats"]:
        v = b.get("visual") or {}
        pl = v.get("place") if v.get("type") == "map" else None
        if not pl:
            continue
        got = geocode(pl["name"], pl["country"])
        log = {"place": pl["name"], "model": [pl.get("lat"), pl.get("lon")], "osm": got}
        if got is None:
            v["place"] = None
            log["action"] = "dropped"
        else:
            dist = math.dist((float(pl["lat"]), float(pl["lon"]) * math.cos(math.radians(got[0]))),
                             (got[0], got[1] * math.cos(math.radians(got[0])))) * 111
            if dist > 100:
                pl["lat"], pl["lon"] = round(got[0], 4), round(got[1], 4)
                log["action"] = f"corrected ({dist:.0f} km off)"
        res.setdefault("places", []).append(log)


class PreRender(Exception):
    """build.py stopped before Remotion: the real TTS timings broke a picture rule (fixable by a free rewrite)."""

    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


def no_tiny_beats(beats: list[dict]) -> None:
    """A late cut can leave a line under 5 words, which build.py refuses after everything else passed (r40 snowblower:
    the last beat was only "Which one works harder?"). A short closing question gets a spoken lead-in; any other short
    line joins its neighbour and gives up its own picture. No new claim is added."""
    i = 1
    while i < len(beats):
        say = beats[i].get("say", "").strip()
        n = len(say.split())
        if not say or n >= 5:
            i += 1
            continue
        if i == len(beats) - 1:
            if say.endswith("?"):
                lead = "Now you tell me:"
                beats[i]["say"] = f"{lead} {say[0].lower() + say[1:] if say.split()[0].lower() in ASK_WORDS else say}"
            i += 1
            continue
        for j in ((i - 1, i + 1) if i > 1 else (i + 1,)):
            if j < len(beats) and len(beats[j].get("say", "").split()) + n <= 20 and len(beats) > 5:
                a, b = beats[min(i, j)], beats[max(i, j)]
                beats[j]["say"] = f"{a['say'].strip()} {b['say'].strip()}"
                del beats[i]
                break
        else:
            i += 1


ASK_WORDS = set("which what who where when why how would could should do does did is are can will have has".split())


# r43 bombardier beetle closed on "Near 100 °C, vaporizing about a fifth of it.": an amount, then an -ing word, no verb
BROKEN_SAY = re.compile(r"(?:^|[.!?]\s+)((?:(?:near|about|around|nearly|over|almost|at|up to|just|only)\s+)?\d[^.!?,]{0,30},\s+(?!during|morning|evening|king|spring)\w{2,}ing\b[^.!?]*)(?=[.!?]|$)", re.I)


def broken_errors(beats: list[dict]) -> list[str]:
    out = []
    for i, b in enumerate(beats):
        if m := BROKEN_SAY.search(re.sub(r"(?<=\d)[.,](?=\d)", "", b.get("say", ""))):
            out.append(f"beat {i + 1}: {m.group(1).strip()[:70]!r} is not a full sentence; say who or what does it "
                       "(e.g. 'The spray hits 100 °C, and a fifth of it turns to steam.')")
        if m := re.search(r"\bhow (?:many|much)\s+(?:will|would|do|does|did|can|could|has|have|is|are)\s+(?:it|they|he|she|this|that|these|those)\b[^?]*\?", b.get("say", ""), re.I):
            if not re.search(r"\b(?:weigh|cost|earn|eat|drink|know|hold|carry|lift|sleep|grow|pay|charge|change)\b", m.group(0), re.I):
                out.append(f"beat {i + 1}: {m.group(0)[:60]!r} does not say how many of WHAT; name the thing (e.g. 'How many galaxies will it see?')")
    return out


IN_THEORY = re.compile(r"\b(would(?!\s+(?:later|become|go on))|considering only|assuming|in theory|theoretical(?:ly)?|hypothetical(?:ly)?)\b", re.I)


def theory_errors(beats: list[dict], facts: list[dict]) -> list[str]:
    """r45: 'considering only angular momentum, air WOULD reach 134 m/s' became 'it reaches 134 m/s'; real air never does.
    A figure that only a what-if fact gives must be said as a what-if."""
    sure = set().union(*[fact_numbers(f["claim"]) for f in facts if not IN_THEORY.search(f["claim"])] or [set()])
    out = []
    for f in facts:
        if not IN_THEORY.search(f["claim"]):
            continue
        nums = {n for n in fact_numbers(f["claim"]) if n not in sure and n not in SMALL_COUNTS}
        for i, b in enumerate(beats):
            say = b.get("say", "")
            if (hit := nums & fact_numbers(say)) and not re.search(r"\b(would|could|if|imagine|in theory|on paper|suppose)\b", say, re.I):
                out.append(f"beat {i + 1}: {sorted(hit)[0]} is only what WOULD happen ({f['claim'][:110]!r}); say 'would' or "
                           "'in theory' in this line, or use another checked fact")
    return out


def fit_tag(d: dict) -> None:
    """Hidden Powers also covers illusions and the brain; '#animalfacts' on a spinning disk (r44) sends it to the wrong viewers."""
    if d.get("channel") == "hiddenpowers" and re.search(r"\b(illusions?|optical|your (?:brain|eyes?))\b", " ".join(
            [str(d.get("title", "")), str(d.get("hook_title", ""))] + [b.get("say", "") for b in d.get("beats") or []]), re.I):
        d["title"] = str(d.get("title", "")).replace("#animalfacts", "#illusion")


def show_named_subject(d: dict) -> None:
    """'How hot does this beetle's spray get?' opened on a spray nozzle while the beetle came two seconds later (r43): the
    opening shows the thing the question points at, when it is already drawn for this Short. The old picture must still be
    used by another line, so nothing drawn is left over."""
    beats, icons = d.get("beats") or [], d.get("icons") or {}
    v = (beats[0].get("visual") or {}) if beats else {}
    m = re.search(r"\b(?:this|these)\s+([a-z]{3,})", beats[0].get("say", ""), re.I) if beats else None
    if not m or v.get("type") != "hook" or v.get("namecard") or v.get("icon") not in icons:
        return
    noun = set(FG.content(m.group(1)))
    def named(n):
        return any(FG._has(w, set(FG.content(n.replace("_", " ")))) for w in noun)
    if not noun or named(v["icon"]) or any(FG._has(w, _icon_words(v["icon"], icons[v["icon"]])) for w in noun):
        return
    fits = [n for n in icons if named(n)]
    if len(fits) == 1 and any((b.get("visual") or {}).get("icon") == v["icon"] for b in beats[1:]):
        v["icon"] = fits[0]


def build_and_judge(cli, out, d, facts, rules, res) -> None:
    verify_places(d, res)
    show_named_subject(d)
    fit_tag(d)
    no_tiny_beats(d["beats"])
    (HERE / f"{d['id']}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False))
    t0 = time.time()
    p = subprocess.run([sys.executable, str(HERE / "build.py"), d["id"], "all"], capture_output=True, text=True)
    res["build_seconds"] = round(res.get("build_seconds", 0) + time.time() - t0, 1)
    if p.returncode:
        m = re.search(r"prerender: (.+)", (p.stderr or "") + "\n" + (p.stdout or ""))
        if m:
            raise PreRender([x.strip() for x in m.group(1).split(" | ") if x.strip()])
        raise StepFailed(f"build failed: {(p.stderr or p.stdout)[-1500:]}")
    d["beats"] = json.loads((HERE / f"{d['id']}.json").read_text())["beats"]   # build may merge a too-short beat
    checks = json.loads((out / "checks.json").read_text())
    res["checks_pass"] = bool(checks["_all_ok"])
    res["checks_failed"] = {k: v["value"] for k, v in checks.items() if not k.startswith("_") and not v["ok"]}
    res["judge"] = judge(cli, out, d, facts, rules)
    res["pass"] = bool(res["checks_pass"] and res["judge"]["score"] >= PASS_SCORE and not res["judge"]["blocking"])
    res["pass_score"] = PASS_SCORE


def repair(cli, key, cfg, text, d, facts, q, res) -> dict:
    """Fix the data file (retitle, re-beat, swap visuals) from the judge's blocking items and failed checks."""
    cur = {k: d[k] for k in ("hook_title", "title", "beats")}
    cur["beats"] = unsplit(cur["beats"])
    cur["description"] = d["description"].split("\n\nSources:")[0]
    cur["hashtags"], cur["icons"] = d["hashtags"], {n: {"what": n} for n in icon_choice(d)[0]}
    probs = list(res["judge"].get("blocking") or [])
    if res["judge"]["score"] < PASS_SCORE:
        probs.append(f"judge score {res['judge']['score']} < {PASS_SCORE}; notes: {res['judge'].get('notes', '')[:900]}")
    probs += [f"automatic check failed: {k} = {v}" for k, v in (res.get("checks_failed") or {}).items()]
    fl = "\n".join(f"- {f['claim']} [{f['source_name']}]" for f in facts)
    p = (f"{text}\n\nThis Short was rejected before publishing. Fix every problem below by changing the data: retitle, "
         "rewrite or re-order beats, swap a visual for a better PART, shorten text. Keep what works. Use ONLY the checked facts "
         f"and their exact metrics.\nChecked facts:\n{fl}\n\nProblems:\n- " + "\n- ".join(probs) +
         f"\n\n{PART_DOC}\n{BEAT_RULES}{DIAGRAM_RULE.get(key, '')}\nOnly these icons exist (no new ones): {icon_choice(d)[1]}.\nSame rules as before: 5-8 beats, beat 1 "
         f"opens with the curiosity question (<= 9 words) with visual hook, title = that question + one emoji + "
         f"{TITLE_TAG.get(key, '#shorts')}, beat 2 raises the stakes without answering (no date/source/estimate), last beat takeaway ends on the payoff with no 'Follow for' line, 55-70 words.\n"
         "Current data:\n" + json.dumps(cur, ensure_ascii=False))
    return normalise_beats(cli.json_step("repair", p, BEATS_SCHEMA, max_tokens=7000,
                                         check=beats_check(key, cfg, facts, q, icon_choice(d)[0])), key, facts, q)


def near_holds(problems: list[str], within: float = 0.6) -> bool:
    """Every pre-render problem is a static/takeaway hold at most `within` seconds over its limit."""
    if not problems:
        return False
    for p in problems:
        for part in [x for x in re.split(r"; (?=beats? \d)", p) if x.strip()]:
            m = re.search(r"holds ~([\d.]+) s \(max ([\d.]+) s\)", part)
            if not m or float(m.group(1)) - float(m.group(2)) > within + 1e-9:
                return False
    return True


def stand_ins(beats: list[dict], icons: dict) -> bool:
    """In place: a beat whose own drawing failed shows a drawing that did come out when it fits: the opening always takes
    the next drawn picture (Teflon 2026-12-18 opened on the word PTFE), another beat takes a close-up of the same kind of
    thing (cut_cylinder -> gas_cylinder). False = the opening is left without any picture."""
    ok = True
    for i, b in enumerate(beats):
        v = b.get("visual") or {}
        if v.get("type") not in ("hook", "icon") or not v.get("namecard") or not v.get("icon") or v["icon"] in icons:
            continue
        if v["type"] == "hook":
            pic = next((w["icon"] for c in beats[1:] for w in [c.get("visual") or {}] if w.get("icon") in icons), next(iter(icons), None))
            ok = pic is not None
        else:
            kind = v["icon"].split("_")[-1]
            pic = next((n for n in icons if n.split("_")[-1] == kind), None)
            if sum((c.get("visual") or {}).get("icon") == pic for c in beats) > 2:   # shown often enough already
                pic = None
            # a name card beside a big number, or under a long line, fails the still-picture rule whatever the writer does (zipper
            # 2026-12-18: 'The clasp-locker' before '1893'): show the Short's own subject up close, without the other thing's label
            main = (beats[0].get("visual") or {}).get("icon")
            near = [c.get("visual") or {} for c in beats[max(0, i - 1):i] + beats[i + 1:i + 2]]
            if pic is None and main in icons and sum((c.get("visual") or {}).get("icon") == main for c in beats) < 3 and \
                    (any(EB.text_only(c) for c in near) or spoken_seconds(b.get("say", "")) > EB.STATIC_MAX_S - 0.3):
                pic = main
                v.pop("label", None)
        if pic:
            v["icon"] = pic
            v.pop("namecard")
            if v["type"] == "icon":
                v["closeup"] = True
    return ok


def namecards_of(d: dict) -> dict:
    """{icon name: name-card text} for icons whose drawing failed (their beats show the name as a text card)."""
    return {v["icon"]: v["namecard"] for b in d.get("beats") or [] for v in [b.get("visual") or {}]
            if v.get("icon") and v.get("namecard") and v["icon"] not in (d.get("icons") or {})}


def icon_choice(d: dict) -> tuple[set, str]:
    """Icon names a rewrite may use: drawn icons and name cards (a failed drawing is still a usable name card)."""
    nc = namecards_of(d)
    names = set(d.get("icons") or {}) | set(nc)
    txt = ", ".join(sorted(d.get("icons") or {}) + [f"{n} (a NAME CARD: text only, counts as a text card)" for n in sorted(nc)])
    return names, txt or "none"


def unsplit(beats: list[dict]) -> list[dict]:
    """Beats as the writer made them: a held second half (visual.variant, from build.split_long_beats) rejoins its beat."""
    out = []
    for b in beats:
        if (b.get("visual") or {}).get("variant") and out:
            out[-1] = {**out[-1], "say": out[-1]["say"].rstrip() + " " + b["say"].strip()}
        else:
            out.append(json.loads(json.dumps(b)))
    return out


def rewrite_beats(cli, key, cfg, text, d, facts, q, problems: list[str]) -> dict:
    """Free rewrite (the 'beats' step) of a draft that failed the pre-render checks on real TTS timings."""
    cur = {k: d[k] for k in ("hook_title", "title", "beats")}
    cur["description"] = d["description"].split("\n\nSources:")[0]
    cur["hashtags"], cur["icons"] = d["hashtags"], {n: {"what": n} for n in icon_choice(d)[0]}
    cur["beats"] = unsplit(cur["beats"])
    fl = "\n".join(f"- {f['claim']} [{f['source_name']}]" for f in facts)
    p = (f"{text}\n\nThe voice-over of this Short was timed, and the pictures break these rules (measured seconds):\n- "
         + "\n- ".join(problems) + "\nFix them by changing the data: shorten the narration of a static beat, move "
         "explanation onto a moving visual (compare, scale, map, timeline, people), or swap a card for a picture. Keep the "
         f"topic, title question, hook and payoff. Use ONLY the checked facts.\nChecked facts:\n{fl}\n\n{PART_DOC}\n"
         f"{BEAT_RULES}{DIAGRAM_RULE.get(key, '')}\nOnly these icons exist (no new ones): {icon_choice(d)[1]}.\n"
         "Narration 55-75 words in total; beat 1 is the one-sentence hook question; the last beat is the takeaway that "
         "ends on one short question.\nCurrent data:\n" + json.dumps(cur, ensure_ascii=False))
    return normalise_beats(step_fb(cli, "beats", p, BEATS_SCHEMA, max_tokens=7000,
                                   check=beats_check(key, cfg, facts, q, icon_choice(d)[0])), key, facts, q)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True)
    ap.add_argument("--id", required=True)
    ap.add_argument("--max-usd", type=float, default=0.60)
    ap.add_argument("--topic", default="")
    a = ap.parse_args()
    out = LAB / "out" / f"explain-{a.id}"
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    try:
        res = run(a)
    except (BudgetExceeded, StepFailed, Exception) as e:  # fail loudly, but always write result.json
        res = {"id": a.id, "channel": a.channel, "pass": False, "error": f"{type(e).__name__}: {e}",
               "trace": traceback.format_exc()[-2000:]}
        if _LAST_RES:
            res.update({k: _LAST_RES[0][k] for k in KEEP_ON_ERROR if k in _LAST_RES[0]})
    costs = json.loads((out / "costs.json").read_text()) if (out / "costs.json").exists() else []
    res["usd"] = round(sum(c.get("usd", 0) for c in costs), 4)
    res["seconds"] = round(time.time() - t0, 1)
    if res.get("pass") and res.get("topic"):   # remember the topic so the channel never repeats it
        uf = HERE / f"used_{a.channel}.json"
        used = json.loads(uf.read_text()) if uf.exists() else []
        if res["topic"].lower() not in [x.lower() for x in used]:
            uf.write_text(json.dumps(used + [res["topic"]], indent=0, ensure_ascii=False))
        if res.get("icon_checks"):
            d = json.loads((HERE / f"{a.id}.json").read_text())
            save_icons(a.channel, d.get("icons") or {}, res["icon_checks"])
        if res.get("suggestion"):   # a viewer's idea became a passing Short: close it in the suggestion box
            sys.path.insert(0, str(LAB / "kit"))
            import suggest
            res["suggestion_marked"] = suggest.mark_used(a.channel, res["suggestion"])
    (out / "result.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in res.items() if k != "trace"}, indent=1, ensure_ascii=False))
    sys.exit(0 if res.get("pass") else 1)


if __name__ == "__main__":
    main()
