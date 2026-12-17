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
import re
import subprocess
import sys
import time
import traceback
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path[:0] = [str(LAB / "kit")]
from llm import BudgetExceeded, Client, StepFailed, validate  # noqa: E402
from passmark import pass_score  # noqa: E402

PASS_SCORE = pass_score()

sys.path.insert(0, str(HERE))
import importlib.util  # noqa: E402
import humanize  # noqa: E402  (lab/explain/humanize.py: caption/script hygiene)

_spec = importlib.util.spec_from_file_location("explain_build", HERE / "build.py")
EB = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(EB)

PICTURE = json.loads((LAB / "chant" / "schema.json").read_text())["properties"]["picture"]
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

FORMATS = {
    "worldinnumbers": "Every compared figure carries its year (say the year and show it: compare.year); facts must give the year of each figure. Map Battles (country vs country, use map + compare), Then vs Now (a price or thing across time, use timeline + compare), Size Matters (scale comparisons, use scale + bignum)",
    "howitworksdrawn": "At least 60% of the narration explains HOW it works (the mechanism, step by step); history or trivia at most one beat. Kitchen Physics (the science of one everyday food or cooking moment) and How Stuff Works (one machine or object); use icon, bignum, timeline (steps as years is wrong: only real years), compare, verdict for myths",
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

PART_DOC = """Visual PART types (one per beat; every text short):
- hook: {"type":"hook","icon":NAME,"badge":"<= 12 chars: the Short's most surprising number from the facts, e.g. '24 bn km'"} (beat 1 only; the head plate already shows hook_title; the badge is a sticker on the picture so frame 0 already shows the number)
- icon: {"type":"icon","icon":NAME,"label":"<= 28 chars"}
- bignum: {"type":"bignum","value":"<= 9 chars, e.g. '8,849 m' or '1,200'","label":"<= 45 chars"}
- compare: {"type":"compare","unit":"<= 24 chars","year":"e.g. '2023' or ''","a":{"label":"<= 14 chars","value":NUMBER,"display":"<= 9 chars"},"b":{...}}
- scale: {"type":"scale","unit":"...","a":{"label","value":NUMBER,"display","icon":NAME or null},"b":{...}} (ratio between 1:1 and 1:25)
- map: {"type":"map","countries":["Common English country names", 1-4],"label":"<= 40 chars","place":null or {"name":"Town, Region","lat":42.08,"lon":-70.94,"country":"one of countries"}} (a label naming a town/city/site needs place with its real coordinates; otherwise only countries are highlighted)
- timeline: {"type":"timeline","points":[{"year":"1492","label":"<= 20 chars"}, 3-5 points, real years only]} (two dates are a compare or bignum, never a timeline)
- people: {"type":"people","left":POSE,"right":POSE,"label":"<= 30 chars"} POSE one of stand, wave, handshake, talk, listen, give, sit, walk (two plain white-line figures; an everyday scene only)
- quote: {"type":"quote","text":"<= 160 chars","ref":"named source, <= 40 chars"}
- verdict: {"type":"verdict","stamp":"MYTH" or "FACT","claim":"<= 60 chars: a popular belief stated plainly; MYTH = the belief is false, FACT = it is true"}
- takeaway: {"type":"takeaway","text":"<= 60 chars"} (last beat only; stays on screen)
Icons: every NAME used must appear in "icons" as {"NAME": {"what": "the object to draw", "looks": "its REAL appearance in one line, from the facts (e.g. Sputnik 1: a 58 cm polished metal sphere with four long antennas; the Kaaba: a black cube draped in black cloth with a gold band; Pluto: a beige-grey dwarf planet with a pale heart-shaped plain)", "label": "its short name, <= 18 chars"}}; at most 2 icons. A specific named object/place/body must be drawn as it really looks, never a generic stand-in."""

FACTS_SCHEMA = {"type": "object", "required": ["facts"], "properties": {
    "facts": {"type": "array", "items": {"type": "object", "required": ["claim", "source_name", "source_url"], "properties": {
        "claim": {"type": "string"}, "source_name": {"type": "string"}, "source_url": {"type": "string"}}}},
    "quran_ref": {"type": "string"}}}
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


def fetch_text(url: str, timeout: float = 12) -> str | None:
    """Page text of a source URL (or None when it does not load). Never follows non-http schemes."""
    if not re.match(r"^https?://", url or ""):
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if r.status >= 400:
                return None
            raw = r.read(3_000_000).decode("utf-8", "replace")
    except Exception:
        return None
    txt = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.S | re.I)
    txt = re.sub(r"<[^>]+>", " ", txt)
    return re.sub(r"\s+", " ", txt)


RELIABLE = re.compile(r"^https?://([a-z0-9-]+\.)*(wikipedia\.org|britannica\.com|nasa\.gov|noaa\.gov|nih\.gov|[a-z0-9-]+\.gov|"
                      r"[a-z0-9-]+\.edu|[a-z0-9-]+\.ac\.uk|un\.org|who\.int|worldbank\.org|oecd\.org|imf\.org|unesco\.org|"
                      r"esa\.int|jaxa\.jp|iau\.org|eso\.org|jpl\.nasa\.gov|nationalgeographic\.com|si\.edu|nhm\.ac\.uk|amnh\.org|metmuseum\.org|britishmuseum\.org|"
                      r"etymonline\.com|oed\.com|merriam-webster\.com|quran\.com|sunnah\.com|ons\.gov\.uk|stats\.oecd\.org|"
                      r"ourworldindata\.org|iucnredlist\.org|royalsociety\.org|nature\.com|science\.org)(/|$)", re.I)


PUBLISHERS = {"wikipedia.org": "Wikipedia", "britannica.com": "Britannica", "nasa.gov": "NASA", "esa.int": "ESA",
              "jaxa.jp": "JAXA", "iau.org": "IAU", "eso.org": "ESO", "noaa.gov": "NOAA", "nih.gov": "NIH", "who.int": "WHO",
              "un.org": "United Nations", "worldbank.org": "World Bank", "oecd.org": "OECD", "imf.org": "IMF",
              "unesco.org": "UNESCO", "nationalgeographic.com": "National Geographic", "si.edu": "Smithsonian",
              "nhm.ac.uk": "Natural History Museum", "amnh.org": "AMNH", "metmuseum.org": "The Met",
              "britishmuseum.org": "British Museum", "etymonline.com": "Etymonline", "oed.com": "Oxford English Dictionary",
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


# ------------------------------------------------------------------ steps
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
        "settled and easy to check in an encyclopaedia, with at least one concrete number or date. No current news, no "
        "politics, nothing disputed. Avoid topics whose hook is an exact speed, record, 'fastest/biggest/strongest' ranking or a "
        "measurement that sources quote differently (animal speeds, bite forces, top records): fact checkers reject those. "
        "Prefer how/why mechanisms, named discoveries, structures and dates. Prefer what many people search for. Each topic: a short noun phrase (<= 60 chars) + its "
        f"format. Never use: {', '.join(used[-200:]) or 'nothing yet'}." + extra + lessons_for(key)), sch, max_tokens=2500, check=ok)
    return got["topics"][:5]


def get_facts(cli, key, text, topic, strict, objections=None, prev=None) -> dict:
    extra = ("\nOn this channel: no hadith at all. If (and only if) one Quran verse is directly and plainly about this "
             "topic's theme, give quran_ref as 'surah:ayah' (a short verse, under 25 words in English); otherwise ''. "
             "Never claim a verse predicted science.") if strict else "\nquran_ref: ''."
    p = (f"{text}\n\nTopic: {topic['topic']} ({topic['format']}).\nGive 3-5 facts for a 35-second Short. Each fact: one short "
         "plain sentence with a concrete number, size or date; source_name = a reliable named source (encyclopaedia, "
         "museum, university, official statistics, UNESCO, NASA); source_url = the exact page on that source that states "
         "it (prefer an English Wikipedia or Britannica article URL that really exists). Only settled facts that any "
         "encyclopaedia agrees on; round numbers the way the source does." + extra + lessons_for(key))
    if objections:
        p += ("\n\nYour last facts were:\n" + json.dumps(prev, ensure_ascii=False) + "\nFact checkers objected:\n" +
              json.dumps(objections, ensure_ascii=False) + "\nRemove or correct every doubted fact; keep only what is certain.")
    def fcheck(o):
        e = [] if 3 <= len(o["facts"]) <= 6 else ["give 3-6 facts"]
        measured = [f for f in o["facts"] if re.search(r"\d", re.sub(r"\b(1[0-9]|20)\d\d\b|\b\d{1,4}\s*(BC|BCE|AD|CE)\b", "", f["claim"]))]
        if key == "worldinnumbers" and any(not re.search(r"\b(1[5-9]|20)\d\d\b", f["claim"]) for f in o["facts"]):
            e.append("every fact must state the year (or 'as of <year>') of its figure, e.g. 'In 2023, ...'")
        if key != "islamheritage" and len(measured) < 2:   # the judge blocked a Short whose only number was a year
            e.append("at least 2 facts must give a measured quantity (size, speed, count, distance, %), not only a year")
        return e
    return cli.json_step("facts", p, FACTS_SCHEMA, max_tokens=3000, check=fcheck)


def check_facts(cli, topic, facts, rules, result) -> list[dict]:
    """Both checkers must agree with every fact. Returns the doubts (empty = all agreed)."""
    lines = []
    for i, f in enumerate(facts):
        page = f.get("_page")
        seen = ""
        if page is not None:
            nums = _digits(f["claim"])
            flat = page.replace(",", "")
            seen = f" [source page loaded; its numbers {'all appear' if all(n in flat for n in nums) else 'do NOT all appear'} on it]"
        lines.append(f"{i + 1}. {f['claim']} (source: {f['source_name']}){seen}")
    doubts = []
    for step in ("verify2", "verify"):
        items = cli.json_step(step, (
            f"You are a strict fact checker for a short educational video about: {topic['topic']}.\n{rules}\n"
            "For each numbered fact answer agree=true only if it is correct as stated, settled (no serious dispute) and "
            "fairly attributed to that kind of source (Wikipedia, Britannica and official statistics count as reliable); numbers must "
            "match the established figure (rounding is fine); a claim that mixes two definitions (land vs total area) is wrong. "
            "If unsure, agree=false. Short note.\n" + "\n".join(lines)), VSCHEMA, max_tokens=5000 if step == "verify2" else 3000)["items"]
        if sorted(x["n"] for x in items) != list(range(1, len(facts) + 1)):
            raise StepFailed(f"{step} did not check every fact")
        doubts += [{"by": step, "fact": facts[x["n"] - 1]["claim"], "note": x["note"]} for x in items if not x["agree"]]
        if doubts:   # the free checker goes first, so a doubt there costs nothing
            break
    result.setdefault("fact_checks", []).append({"topic": topic["topic"], "doubts": doubts})
    return doubts


def facts_for(cli, key, text, topic, strict, result) -> tuple[list[dict], dict | None]:
    rules = ("Channel rules (any fact that breaks them: agree=false):\n" + (HERE / "channels" / key / "beliefs.md").read_text())
    got = get_facts(cli, key, text, topic, strict)
    for attempt in (1, 2):
        facts = []
        for f in got["facts"]:
            page = fetch_text(f["source_url"])
            if page is None and not reliable(f["source_url"]):
                result.setdefault("dropped_sources", []).append(f["source_url"])
                continue
            facts.append({**f, "_page": page})
        if len(facts) < 3:
            raise StepFailed(f"fewer than 3 facts with a loading source: {result.get('dropped_sources', [])[-5:]}")
        doubts = check_facts(cli, topic, facts, rules, result)
        if not doubts:
            q = None
            if strict and (got.get("quran_ref") or "").strip():
                q = quran_verse(got["quran_ref"])
                if q is None or len(q["english"]) > 150 or len(q["arabic"]) > 120:   # too long to show: no verse today
                    result["quran_skipped"] = got["quran_ref"]
                    q = None
            return [{k: v for k, v in f.items() if k != "_page"} for f in facts], q
        if attempt == 1:
            got = get_facts(cli, key, text, topic, strict, doubts, [f["claim"] for f in facts])
    raise StepFailed(f"fact doubts remain: {doubts[:3]}")


def number_errors(d: dict, facts: list[dict], q: dict | None) -> list[str]:
    """Every number shown or said must come from the checked facts (or the verse reference)."""
    allowed = set()
    for f in facts:
        allowed |= _digits(f["claim"])
    if q:
        allowed |= _digits(q["ref"])
    allowed |= {"1", "2", "3", "4", "5", "10"}   # counts like 'two people', 'one word'
    base = [float(x) for x in allowed if re.fullmatch(r"\d+(\.\d+)?", x) and float(x) > 0]
    for x in base:   # ratios and differences of two checked numbers (computed, not invented): '3.5 times', '93 more'
        for y in base:
            if x != y:
                for v in (x / y, x - y):
                    if v > 0:
                        allowed |= {f"{v:.0f}", f"{v:.1f}"}

    def ok(n):
        if n in allowed or any(n == a.split(".")[0] for a in allowed):
            return True
        if "." in n:   # a fact number rounded to fewer decimals (42.195 -> 42.2), as the long-decimal rule asks
            dp = len(n.split(".")[1])
            return any("." in a and len(a.split(".")[1]) > dp and f"{float(a):.{dp}f}" == n for a in allowed)
        return False
    bad = []
    for i, b in enumerate(d["beats"]):
        for n in _digits(b["say"]) | _digits(json.dumps(b["visual"], ensure_ascii=False)):
            if not ok(n):
                bad.append(f"beat {i + 1}: number {n} is not in the checked facts; use only those numbers")
    for n in _digits(d.get("hook_title", "")) | _digits(d.get("title", "")):
        if not ok(n):
            bad.append(f"title/hook number {n} is not in the checked facts")
    return bad


def write_beats(cli, key, cfg, text, topic, facts, q, strict) -> dict:
    fl = "\n".join(f"- {f['claim']} [{f['source_name']}]" for f in facts)
    qtxt = (f"\nA checked Quran verse is available: {q['ref']}: \"{q['english']}\". You may use it in ONE quote beat as "
            '{"type":"quote","quran":true,"text":"","ref":""} and say in English what it means (never recite Arabic).') if q else ""
    p = (f"{text}\n\nWrite today's Short about: {topic['topic']} ({topic['format']}).\nChecked facts (use ONLY these facts "
         f"and numbers; nothing else):\n{fl}{qtxt}\n\n{PART_DOC}\nIcons already drawn for this channel (free to reuse by exactly this name): "
         f"{', '.join(sorted(icon_library(key))) or 'none yet'}.\n\n"
         "Rules: 4-6 beats; each beat = one or two spoken sentences of at most 20 words (a picture held longer looks static) ('say', plain spoken English, numbers as digits) + one "
         "visual that shows exactly what is said; every label reads as a complete phrase (e.g. '600 times heavier than a human "
         "heart', never a clipped fragment). Count-up numbers: put the number in a bignum beat that lasts at least 2 sentences "
         "only if the number is the point. Total 55-70 words (count them; 20-25 seconds); the first 2 seconds carry the whole hook. Beat 1 is the hook: its first "
         "is ONE sentence only: the curiosity question (at most 9 words, said in under 3 s) that names the real subject; visual type hook. "
         "Keep the payoff for the second half. Vary the visuals (no type more than twice, except people on manners topics). "
         "The last beat: visual takeaway (one line that sums it up) and its say lands THE PAYOFF, the most surprising number or twist, then ENDS on ONE short question to the viewer (<= 9 words, e.g. 'Did you guess that high?' or 'Which one would you pick?') that they answer in the comments; no 'Follow for' line (the Short loops straight back into its hook question). Beat 2 is the hardest-working line: it must NOT answer. It raises the stakes: the wrong answer most people guess, a 'but', or a twist that makes the answer feel urgent (vary it from Short to Short: a wrong guess like 'Most people guess half. It is not even close.', a 'but' like 'But that is not the strange part.', or a twist; never the same opening words every day). No dates, sources, estimates or caveats in beats 1-2; put a needed year later in the Short. Every beat must make the viewer want the next one. "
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

    beats = step_fb(cli, "beats", p, BEATS_SCHEMA, max_tokens=9000, check=beats_check(key, cfg, facts, q))
    # free pre-render check: the on-screen question must be answered by the narration (the judge blocked a Hubble Short
    # whose headline asked 'why' and never said); one rewrite with the reason when it is not
    sch = {"type": "object", "required": ["delivers", "why"], "properties": {"delivers": {"type": "boolean"}, "why": {"type": "string"}}}
    try:
        v = cli.json_step("promise", (
            f"On-screen headline for the whole Short: {beats['hook_title']!r}. Title: {beats['title']!r}. Narration: "
            + " ".join(b["say"] for b in beats["beats"]) + "\nDoes the narration clearly deliver what the headline and title "
            "promise (if they ask a question, is the answer said plainly)? delivers=false with a one-sentence reason if not."),
            sch, max_tokens=600)
    except StepFailed:
        return beats
    if v["delivers"]:
        return beats
    return step_fb(cli, "beats", p + f"\n\nA reviewer rejected your previous draft: {v['why']} Make the headline and title "
                         "promise exactly what the narration delivers, or answer the question plainly.", BEATS_SCHEMA,
                         max_tokens=7000, check=beats_check(key, cfg, facts, q))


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


def beats_check(key, cfg, facts, q, icon_names=None):
    def check(o):
        humanize.clean_data(o)   # free fixes first (em dashes, invisible characters, stock words)
        d = {**o, "id": "check", "channel": key, "quran": q}
        d["icons"] = {k: {"shapes": [{"t": "circle", "cx": 100, "cy": 100, "r": 80, "fill": "#FFFFFF"}]} for k in (o.get("icons") or {})}
        errs = EB.layout_errors(d, cfg)
        errs += number_errors(d, facts, q)
        if len(o.get("icons") or {}) > 2:
            errs.append("at most 2 icons")
        if len(o.get("title", "")) > 90:
            errs.append("title over 90 characters")
        errs += packaging_errors(key, o)
        if not (o.get("hashtags") and o["hashtags"][0].lower() == "#shorts"):
            errs.append("hashtags must start with #shorts")
        if o.get("accent2") and not re.fullmatch(r"#[0-9A-Fa-f]{6}", o["accent2"]):
            errs.append("accent2 must be #RRGGBB")
        errs += metric_errors(o, facts)
        if key == "worldinnumbers":
            for i, b in enumerate(o.get("beats") or []):
                v = b.get("visual") or {}
                if v.get("type") in ("compare", "scale") and not re.search(r"\b(1[5-9]|20)\d\d\b", str(v.get("year", ""))):
                    yrs = sorted({y for f in facts for y in re.findall(r"\b(?:1[5-9]|20)\d\d\b", f["claim"])
                                  if any(str((v.get(k) or {}).get("label", "")).lower()[:5] in f["claim"].lower() for k in "ab")})
                    if yrs:   # deterministic: the year the checked facts give for these figures
                        v["year"] = yrs[-1] if len(yrs) == 1 else f"{yrs[0]}-{yrs[-1]}"
                if v.get("type") in ("compare", "scale") and not re.search(r"\b(1[5-9]|20)\d\d\b", str(v.get("year", "")) + str(v.get("unit", ""))):
                    errs.append(f"beat {i + 1}: a compared figure needs its year on screen (compare.year) and in the narration")
            if not re.search(r"\b(1[5-9]|20)\d\d\b", " ".join(b.get("say", "") for b in o.get("beats") or [])):
                errs.append("say the year of the figures in the narration")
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
    return check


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
    return bool(v["matches"]), v["looks_like"]


def checked_icon(cli, name, what, out: Path, res: dict, key: str = "", looks: str = "") -> dict | None:
    """Library icon if this channel already has a confirmed one; else draw + vision check, one redraw with the feedback;
    None when it still does not look like the real thing (the beat then shows a name card instead of a wrong picture)."""
    lib = icon_library(key) if key else {}
    if icon_key(name) in lib:
        res.setdefault("icons_reused", []).append(name)
        return lib[icon_key(name)]
    want = f"{what}, which really looks like: {looks}" if looks else what
    pic = draw_icon(cli, name, want)
    m = icon_matches(cli, name, what, looks, pic, out, res)
    if m is None or m[0]:
        return pic
    pic = draw_icon(cli, name, f"{want} (a previous drawing looked like '{m[1]}' instead; make the defining features of the "
                               "real thing obvious: silhouette, proportions, colours, the one detail everyone recognises)")
    m = icon_matches(cli, name, what, looks, pic, out, res)
    if m is None or m[0]:
        return pic
    res.setdefault("icons_replaced_by_namecard", []).append(name)
    return None


def judge(cli, out, d, facts, rules) -> dict:
    return cli.json_step("judge", (
        "You judge a 9:16 YouTube Short from its one-frame-per-second contact sheet (first image, timestamps top-left) and "
        f"its frame 0 (second image). Channel: {d['channel_name']}. Title: {d['title']}. Narration: "
        + " ".join(b["say"] for b in d["beats"]) + "\nChecked facts: " + "; ".join(f["claim"] for f in facts) +
        "\nThe named sources are shown on screen under the picture ('Source: ...') and listed in the description." +
        f"\n{rules}\nScore 0-100 for professional quality and clarity for a scrolling viewer; 75 is good enough to publish. "
        "blocking = defects that must stop release: overlapping, cropped or unreadable text; a picture or chart that shows "
        "something different from what is said or misleads (wrong country highlighted, bars in the wrong order of size); "
        "numbers that contradict each other or the facts; broken or empty frames; anything breaking the channel rules above. "
        "Empty list if none. Do not list taste. notes: at most 80 words."), JUDGE, images=[out / "sheet_judge.jpg", out / "frame0_judge.jpg"],
        max_tokens=1500)


def run(a) -> dict:
    key, did = a.channel, a.id
    cfg, text = brief(key)
    strict = bool(cfg.get("strict_sources"))
    out = LAB / "out" / f"explain-{did}"
    cli = Client(out, max_usd=a.max_usd)
    res: dict = {"id": did, "channel": key, "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rejected": []}
    uf = HERE / f"used_{key}.json"
    used = [x.lower() for x in (json.loads(uf.read_text()) if uf.exists() else [])]
    import suggest   # lab/kit/suggest.py: viewer ideas from comments (skipped quietly without Supabase env)
    sug = [] if a.topic else suggest.new_topics(key)
    res["suggestions_offered"] = len(sug)
    topics = [{"topic": a.topic, "format": "any"}] if a.topic else pick_topics(cli, key, text, used, sug)
    for topic in topics[:3]:
        try:
            facts, q = facts_for(cli, key, text, topic, strict, res)
            beats = write_beats(cli, key, cfg, text, topic, facts, q, strict)
            break
        except StepFailed as e:
            res["rejected"].append({"topic": topic["topic"], "why": str(e)[:400]})
            print("rejected", topic["topic"], str(e)[:200], flush=True)
    else:
        raise StepFailed(f"no topic passed the fact checks: {res['rejected']}")
    icons = {}
    for name, spec in list((beats.get("icons") or {}).items())[:2]:
        what = spec.get("what") if isinstance(spec, dict) else str(spec)
        looks = spec.get("looks", "") if isinstance(spec, dict) else ""
        pic = checked_icon(cli, name, what or name, out, res, key, looks)
        if pic is not None:
            icons[name] = pic
            continue
        label = (spec.get("label") if isinstance(spec, dict) else "") or (what or name)
        for b in beats["beats"]:   # no wrong picture: those beats show the name as a card
            v = b.get("visual") or {}
            if v.get("icon") == name:
                v["namecard"] = label[:24]
    sources = []
    for f in sorted(facts, key=lambda f: "wikipedia" in f["source_url"]):   # named institutions first
        f = {**f, "publisher": publisher(f["source_url"])}
        if f["source_url"] not in [s["url"] for s in sources]:
            sources.append({"name": f["source_name"], "url": f["source_url"], "publisher": f["publisher"]})
    if q:
        sources.append({"name": q["ref"], "url": "https://quran.com/" + q["ref"].split()[1].replace(":", "/")})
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
    build_and_judge(cli, out, d, facts, rules, res)
    if not res["pass"]:
        # ONE automatic repair round: the judge's blocking items and failed checks go back to the script step, the
        # Short is rebuilt, re-checked and re-judged once. A second failure skips the day (never published).
        res["first_try"] = {k: res[k] for k in ("judge", "checks_pass", "checks_failed")}
        fixed = repair(cli, key, cfg, text, d, facts, q, res)
        humanize.clean_data(fixed)
        d.update({k: fixed[k] for k in ("hook_title", "beats") if k in fixed})
        d["title"] = fixed.get("title", d["title"])[:90]
        if fixed.get("description"):
            d["description"] = fixed["description"].strip() + "\n\nSources:\n" + "\n".join(f"- {s['name']}: {s['url']}" for s in sources)
        errs = EB.layout_errors(d, cfg)
        if errs:
            raise StepFailed(f"layout after repair: {errs[:4]}")
        (HERE / f"{did}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False))
        res["repaired"] = True
        build_and_judge(cli, out, d, facts, rules, res)
    return res


def geocode(name: str, country_name: str) -> tuple[float, float] | None:
    """OpenStreetMap Nominatim lookup (one request, generic client name). None when unreachable or not found."""
    import urllib.parse
    q = urllib.parse.urlencode({"q": f"{name}, {country_name}", "format": "json", "limit": 1})
    try:
        r = urllib.request.Request(f"https://nominatim.openstreetmap.org/search?{q}", headers={"User-Agent": "shorts-lab/1.0"})
        with urllib.request.urlopen(r, timeout=15) as resp:
            js = json.loads(resp.read())
        return (float(js[0]["lat"]), float(js[0]["lon"])) if js else None
    except Exception:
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


def build_and_judge(cli, out, d, facts, rules, res) -> None:
    verify_places(d, res)
    (HERE / f"{d['id']}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False))
    t0 = time.time()
    p = subprocess.run([sys.executable, str(HERE / "build.py"), d["id"], "all"], capture_output=True, text=True)
    res["build_seconds"] = round(res.get("build_seconds", 0) + time.time() - t0, 1)
    if p.returncode:
        raise StepFailed(f"build failed: {(p.stderr or p.stdout)[-1500:]}")
    checks = json.loads((out / "checks.json").read_text())
    res["checks_pass"] = bool(checks["_all_ok"])
    res["checks_failed"] = {k: v["value"] for k, v in checks.items() if not k.startswith("_") and not v["ok"]}
    res["judge"] = judge(cli, out, d, facts, rules)
    res["pass"] = bool(res["checks_pass"] and res["judge"]["score"] >= PASS_SCORE and not res["judge"]["blocking"])
    res["pass_score"] = PASS_SCORE


def repair(cli, key, cfg, text, d, facts, q, res) -> dict:
    """Fix the data file (retitle, re-beat, swap visuals) from the judge's blocking items and failed checks."""
    cur = {k: d[k] for k in ("hook_title", "title", "beats")}
    cur["description"] = d["description"].split("\n\nSources:")[0]
    cur["hashtags"], cur["icons"] = d["hashtags"], {n: {"what": n} for n in d["icons"]}
    probs = list(res["judge"].get("blocking") or [])
    if res["judge"]["score"] < PASS_SCORE:
        probs.append(f"judge score {res['judge']['score']} < {PASS_SCORE}; notes: {res['judge'].get('notes', '')[:900]}")
    probs += [f"automatic check failed: {k} = {v}" for k, v in (res.get("checks_failed") or {}).items()]
    fl = "\n".join(f"- {f['claim']} [{f['source_name']}]" for f in facts)
    p = (f"{text}\n\nThis Short was rejected before publishing. Fix every problem below by changing the data: retitle, "
         "rewrite or re-order beats, swap a visual for a better PART, shorten text. Keep what works. Use ONLY the checked facts "
         f"and their exact metrics.\nChecked facts:\n{fl}\n\nProblems:\n- " + "\n- ".join(probs) +
         f"\n\n{PART_DOC}\nOnly these icons exist (no new ones): {sorted(d['icons'])}.\nSame rules as before: 4-6 beats, beat 1 "
         f"opens with the curiosity question (<= 9 words) with visual hook, title = that question + one emoji + "
         f"{TITLE_TAG.get(key, '#shorts')}, beat 2 raises the stakes without answering (no date/source/estimate), last beat takeaway ends on the payoff with no 'Follow for' line, 55-70 words.\n"
         "Current data:\n" + json.dumps(cur, ensure_ascii=False))
    return cli.json_step("repair", p, BEATS_SCHEMA, max_tokens=7000, check=beats_check(key, cfg, facts, q, set(d["icons"])))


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
