"""Search-demand topic feed for the daily Shorts (reach sprint, 2026-12-15).

    python scripts/lab_trends.py fill                          # every topic channel
    python scripts/lab_trends.py fill --channel hiddenpowers --dry-run
    python scripts/lab_trends.py fill --no-llm                 # keyword filter only, no model call

Finds what people are typing right now in each channel's niche and drops a few of those phrases into the
EXISTING suggestion box, setting `topic_suggestions_<key>` (the same list engage.py fills from comments:
{topic, comment_id, platform, comment, at, status:"new"}, newest last, 50 kept). The lab engines
(lab/kit/suggest.py on shorts-test) already offer status "new" items to the topic picker first; the facts are
still checked and the judge still runs, so a trend never bypasses anything.

Sources (all free, keyless, read-only; a generic User-Agent, a pause between calls, MAX_REQUESTS per run):
- YouTube search autocomplete (suggestqueries, ds=yt) for per-channel seed phrases (SEEDS below, or channel.json
  `trend_seeds`). These are the words viewers actually type, mostly question form ("how many earths fit in the sun").
- Google web autocomplete for a few question seeds per channel.
- Google Trends daily RSS (US) and Wikipedia's most-read pages: news-heavy, so they only count when they hit
  the channel's niche keywords (KEYWORDS, or channel.json `trend_keywords`).

Honesty: a phrase is only kept when it is about the channel's subject (keyword overlap, then optionally ONE batched
free LunaRoute call per channel that drops off-niche phrases and rewrites the keepers as a question-form topic that
keeps the searched words). The topic must share a content word with the searched phrase, so a trend is never used
as an unrelated hook. Islam Heritage also drops politics, sects, rulings, theology, prophets and companions,
living people and current conflicts, before and after the model.

Gates and limits: setting `lab_trends_enabled` must be JSON true (default false: nothing runs; --dry-run still
works and writes nothing). Setting `lab_trends_per_day` (default 3) caps new trend items per channel per UTC day.
Trend items still "new" after TREND_TTL_DAYS are dropped, and when the list is full old trend items go before
viewer suggestions. The cartoon channels (leomia, pets) are wordless: no topic feed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import requests  # noqa: E402

UA = {"User-Agent": "Mozilla/5.0 (compatible; topic-research/1.0)"}
AUTOCOMPLETE = "https://suggestqueries.google.com/complete/search"
TRENDS_RSS = "https://trends.google.com/trending/rss?geo=US"
WIKI_TOP = "https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikipedia/all-access/{d:%Y/%m/%d}"
PAUSE_S = 0.5
MAX_REQUESTS = 250
SUGGESTION_CAP = 50          # same cap as pipeline/engage.py
TREND_TTL_DAYS = 14
POSTED_DAYS = 30
DEFAULT_PER_DAY = 3
LLM_CANDIDATES = 40
PLATFORM = "trends"
MACHINE = ("trends", "strategy")   # bot-written ideas (this script, scripts/lab_strategy.py): trimmed before viewers'

TOPIC_CHANNELS = ["tentongues", "escapevelocity", "worldinnumbers", "howitworksdrawn", "hiddenpowers",
                  "whereitallbegan", "islamheritage", "aishift"]
WORDLESS = {"leomia", "pets"}

SEEDS = {
    "tentongues": ["how to say", "how do you say", "in different languages"],
    "escapevelocity": ["why is space", "how big is the", "what if the sun", "what if the moon", "how many earths",
                       "how far is", "why is the moon", "what happens if you fall into", "how hot is the",
                       "planet that", "biggest star", "james webb", "what is inside a", "how long would it take to reach"],
    "worldinnumbers": ["how many people live in", "how many countries", "largest country", "smallest country in",
                       "most populated", "richest country", "how long is the", "how tall is", "how deep is the",
                       "what if everyone", "what percentage of", "how big is", "how much water"],
    "howitworksdrawn": ["how does a", "how does the", "how do planes", "how does wifi", "how does gps",
                        "how do batteries", "how do microwaves", "how does a fridge", "how do they make",
                        "how does an", "why does a", "how is glass", "how do they"],
    "hiddenpowers": ["animals that can", "animal that never", "fastest animal", "animal with the strongest",
                     "smartest animal", "how do octopus", "how do bats", "how do bees", "can animals sense",
                     "why do cats", "why do dogs", "how do birds", "what animal can"],
    "whereitallbegan": ["who invented the", "who invented", "where did", "why is it called", "where does the word",
                        "when was the first", "who made the first", "origin of", "why do we say", "first ever",
                        "history of the"],
    "islamheritage": ["islamic golden age", "muslim scientists", "oldest mosque", "islamic architecture",
                      "house of wisdom", "al andalus", "who was ibn", "first university in the world",
                      "islamic inventions", "al khwarizmi", "ibn battuta", "history of cordoba"],
    "aishift": ["chatgpt", "how to use ai", "ai that can", "best ai", "claude ai", "gemini ai", "ai tools",
                "free ai", "ai video generator", "is ai going to", "how to use chatgpt"],
}
GOOGLE_SEEDS = {
    "escapevelocity": ["why is space", "what if the moon"],
    "worldinnumbers": ["how many people in", "what percentage of"],
    "howitworksdrawn": ["how does", "how do they make"],
    "hiddenpowers": ["why do animals", "what animal can"],
    "whereitallbegan": ["who invented", "where does the word"],
    "islamheritage": ["islamic golden age", "who was ibn"],
    "aishift": ["how to use chatgpt", "how to use claude"],
}
KEYWORDS = {
    "escapevelocity": ["space", "planet", "planets", "sun", "moon", "mars", "jupiter", "saturn", "venus", "mercury",
                       "neptune", "uranus", "pluto", "earth", "earths", "star", "stars", "galaxy", "black hole",
                       "universe", "nasa", "spacex", "rocket", "astronaut", "astronauts", "telescope", "james webb",
                       "hubble", "asteroid", "comet", "meteor", "orbit", "solar system", "light year", "iss",
                       "space station", "artemis", "starship", "milky way", "andromeda", "nebula", "supernova",
                       "eclipse", "geminid", "aurora", "satellite", "voyager", "cosmic"],
    "worldinnumbers": ["country", "countries", "world", "population", "populated", "city", "cities", "largest",
                       "biggest", "smallest", "tallest", "longest", "deepest", "richest", "oldest", "percentage",
                       "percent", "earth", "ocean", "continent", "island", "building", "mountain", "everest", "river",
                       "gdp", "great wall", "amazon", "sahara", "antarctica", "desert", "lake", "volcano", "water"],
    "howitworksdrawn": ["work", "works", "made", "make", "engine", "fridge", "refrigerator", "wifi", "gps",
                        "battery", "batteries", "plane", "planes", "microwave", "microwaves", "toilet", "internet",
                        "car", "phone", "computer", "lock", "elevator", "escalator", "bridge", "camera", "bulb",
                        "air conditioner", "washing machine", "printer", "atm", "watch", "clock", "radio",
                        "bluetooth", "solar panel", "glass", "magnet", "zipper", "air fryer", "satellite", "train",
                        "ship", "submarine", "helicopter", "fly", "float"],
    "hiddenpowers": ["animal", "animals", "cat", "cats", "dog", "dogs", "bird", "birds", "octopus", "shark", "sharks",
                     "bat", "bats", "bee", "bees", "ant", "ants", "whale", "whales", "dolphin", "dolphins", "snake",
                     "snakes", "spider", "spiders", "lion", "tiger", "eagle", "owl", "frog", "fish", "elephant",
                     "crocodile", "insect", "insects", "mantis", "tardigrade", "chameleon", "camel", "nature",
                     "illusion", "bite force", "fastest", "strongest", "smartest", "jellyfish", "squid", "gecko",
                     "axolotl", "regenerate", "migrate", "hibernate", "camouflage", "echolocation"],
    "whereitallbegan": ["invented", "invent", "inventor", "invention", "origin", "originate", "originated", "first",
                        "history", "called", "word", "come from", "began", "begin", "named", "say", "started",
                        "ancient", "oldest"],
    "islamheritage": ["islamic", "islam", "muslim", "muslims", "mosque", "mosques", "golden age", "andalus",
                      "cordoba", "baghdad", "house of wisdom", "ibn", "khwarizmi", "sina", "avicenna", "battuta",
                      "haytham", "khaldun", "rushd", "jazari", "ottoman", "mughal", "abbasid", "umayyad", "mamluk",
                      "alhambra", "timbuktu", "samarkand", "fez", "qarawiyyin", "al azhar", "calligraphy",
                      "astrolabe", "algebra", "kaaba", "mecca", "medina", "university"],
    "aishift": ["ai", "chatgpt", "claude", "gemini", "copilot", "midjourney", "sora", "llm", "openai", "anthropic",
                "perplexity", "grok", "deepseek", "prompt", "prompts", "agent", "agents", "veo", "notebooklm"],
}
QUESTION = re.compile(r"^(how|why|what|who|where|when|which|can|do|does|did|is|are|was|were)\b")
# Search junk that is never a channel topic: entertainment, local-language tutorials, school exam material,
# shopping, personal questions, adult content and violent news.
JUNK = re.compile(
    r"\b(song|songs|lyrics|remix|slowed|edit|edits|meme|memes|movie|movies|film|episode|drama|series|season|trailer|"
    r"live stream|livestream|asmr|filter|challenge|tiktok|game|games|gta|fortnite|minecraft|roblox|nether|peppa|cocomelon|kaise|kya|"
    r"hai|banaye|banate|matlab|hindi|urdu|tamil|bangla|telugu|class \d+|1st year|pairing scheme|mcq|pdf|notes|sex|"
    r"porn|xxx|nude|naked|kill|killed|killing|murder|shooting|shot|crush|girlfriend|boyfriend|stock|stocks|price|"
    r"cost|restaurant|hotel|mall|buffet|horoscope|tarot|astrology|zodiac|down|my|me|your|i|i'm|mod|apk|crack|hack|"
    r"login|download|near)\b")
ISLAM_EXCLUDE = re.compile(
    r"\b(election|elections|government|minister|president|party|politics|political|parliament|protest|ban|"
    r"sunni|shia|shiite|salafi|wahhabi|ahmadi|ahmadiyya|qadiani|deobandi|barelvi|ismaili|sect|sects|"
    r"halal|haram|fatwa|ruling|rulings|permissible|allowed|forbidden|sin|sins|makruh|should muslims|can muslims|"
    r"hadith|hadees|prophet|prophets|rasool|rasoolullah|rasulullah|nabi|sahaba|sahabi|companion|companions|"
    r"abu bakr|umar|uthman|usman|ali|aisha|khadija|fatima|hamza|bilal|"
    r"allah|god|jinn|angel|angels|qayamat|judgment day|judgement day|hell|heaven|jannah|jahannam|dajjal|mahdi|"
    r"gaza|israel|israeli|palestine|palestinian|jerusalem|aqsa|temple mount|iran|syria|iraq|afghanistan|taliban|"
    r"isis|al qaeda|hamas|hezbollah|houthi|yemen|kashmir|war|wars|terror|terrorist|terrorism|attack|bomb|jihad|"
    r"conflict|israr|mirza|zakir|naik|menk|nouman|jameel|tariq|dr|engineer|imran|erdogan|"
    r"taymiyyah|taymiyya|qayyim|baz|wahhab|arabi|kathir|bukhari|tafsir|myth|debunked|fake|exposed|israelites)\b")
MUHAMMAD = re.compile(r"\bmuhammad\b(?!\s+(ibn|al|bin)\b)")
STOP = {"the", "a", "an", "of", "in", "on", "for", "to", "and", "or", "is", "are", "was", "were", "how", "why", "what",
        "who", "where", "when", "which", "do", "does", "did", "can", "it", "its", "this", "that", "with", "from", "by",
        "at", "be", "as", "you", "so", "if", "into", "there", "they", "their", "has", "have", "had", "many", "much",
        "most", "first", "ever", "make", "made", "work", "works"}
WORD_STOP = {"the", "you", "and", "for", "are", "this", "that", "what", "how", "say", "something", "anything"}

_requests = 0


def _get(url: str, params: dict | None = None, timeout: float = 10.0):
    """One polite GET (shared request budget, pause after every call). Tests replace this function."""
    global _requests
    if _requests >= MAX_REQUESTS:
        raise RuntimeError("request budget used")
    _requests += 1
    try:
        return requests.get(url, params=params, headers=UA, timeout=timeout)
    finally:
        time.sleep(PAUSE_S)


# ---------- parsing ----------
def parse_autocomplete(payload) -> list[str]:
    """suggestqueries client=firefox JSON: [query, [completion, ...], ...] -> lowercased unique completions."""
    try:
        items = payload[1] or []
    except (IndexError, KeyError, TypeError):
        return []
    out = []
    for x in items:
        s = " ".join(str(x if isinstance(x, str) else (x[0] if x else "")).lower().split())
        if s and s not in out:
            out.append(s)
    return out


def parse_trends_rss(text: str) -> list[dict]:
    """Google Trends daily RSS -> [{title, news: [headline, ...]}]."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return []
    ns = {"ht": "https://trends.google.com/trending/rss"}
    out = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        if not title:
            continue
        news = [(n.findtext("ht:news_item_title", default="", namespaces=ns) or "").strip()
                for n in item.findall("ht:news_item", ns)]
        out.append({"title": title, "news": [n for n in news if n]})
    return out


def parse_wiki_top(payload) -> list[str]:
    """Wikimedia pageviews top -> readable article titles, without the site's own pages."""
    try:
        arts = payload["items"][0]["articles"]
    except (KeyError, IndexError, TypeError):
        return []
    out = []
    for a in arts:
        t = str(a.get("article", ""))
        if not t or t == "Main_Page" or re.match(r"^(Special|Wikipedia|File|Portal|Help|Talk|Category|Template):", t):
            continue
        if t.startswith(("Deaths_in", "Killing_of", "Murder_of")):
            continue
        out.append(t.replace("_", " "))
    return out


# ---------- fetching (fail soft: a dead source is an empty list) ----------
def autocomplete(q: str, youtube: bool = True) -> list[str]:
    params = {"client": "firefox", "hl": "en", "gl": "us", "q": q}
    if youtube:
        params["ds"] = "yt"
    try:
        r = _get(AUTOCOMPLETE, params)
        r.raise_for_status()
        return parse_autocomplete(r.json())
    except Exception as e:
        print(f"autocomplete {q!r}: skipped ({type(e).__name__})", flush=True)
        return []


def trends_rss() -> list[dict]:
    try:
        r = _get(TRENDS_RSS, timeout=15)
        r.raise_for_status()
        return parse_trends_rss(r.text)
    except Exception as e:
        print(f"trends rss: skipped ({type(e).__name__})", flush=True)
        return []


def wiki_top(days: int = 2) -> list[str]:
    out: list[str] = []
    today = datetime.now(timezone.utc).date()
    for n in range(1, days + 1):
        try:
            r = _get(WIKI_TOP.format(d=today - timedelta(days=n)), timeout=15)
            r.raise_for_status()
            out += [t for t in parse_wiki_top(r.json()) if t not in out]
        except Exception as e:
            print(f"wikipedia top: skipped ({type(e).__name__})", flush=True)
    return out


# ---------- filters ----------
def _norm(s: str) -> str:
    return " ".join(re.sub(r"[^\w\s'-]", " ", str(s or "").lower()).split())


def _has(text: str, term: str) -> bool:
    return re.search(r"\b" + re.escape(term) + r"\b", text) is not None


def niche_hits(text: str, keywords: list[str]) -> int:
    t = _norm(text)
    return sum(1 for k in keywords if _has(t, k.lower()))


def is_junk(text: str) -> bool:
    return JUNK.search(_norm(text)) is not None


def islam_ok(text: str) -> bool:
    t = _norm(text)
    return not ISLAM_EXCLUDE.search(t) and not MUHAMMAD.search(t)


def content_words(text: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z0-9]+", _norm(text)) if w not in STOP and len(w) > 2}


def similar(a: str, b: str, threshold: float = 0.6) -> bool:
    """Same subject: most content words shared (catches 'Peregrine falcon dive speed' vs 'peregrine falcon speed')."""
    x, y = content_words(a), content_words(b)
    if not x or not y:
        return _norm(a) == _norm(b)
    return len(x & y) / min(len(x), len(y)) >= threshold


def channel_cfg(key: str) -> dict:
    p = ROOT / "channels" / key / "channel.json"
    return json.loads(p.read_text()) if p.exists() else {}


def seeds_for(key: str, cfg: dict | None = None) -> list[str]:
    cfg = channel_cfg(key) if cfg is None else cfg
    return list(cfg.get("trend_seeds") or SEEDS.get(key, []))


def keywords_for(key: str, cfg: dict | None = None) -> list[str]:
    cfg = channel_cfg(key) if cfg is None else cfg
    return list(cfg.get("trend_keywords") or KEYWORDS.get(key, []))


SENSITIVE = re.compile(r"\b(allah|god|prophet|jesus|bible|quran|religion|religious)\b")


def allowed(key: str, text: str) -> bool:
    if is_junk(text):
        return False
    if key != "islamheritage" and SENSITIVE.search(_norm(text)):
        return False   # religion stays on the channel with the strict rules
    return islam_ok(text) if key == "islamheritage" else True


def heuristic_topic(phrase: str) -> str:
    p = " ".join(phrase.split())
    p = p[:1].upper() + p[1:]
    return p + "?" if QUESTION.match(phrase) and not p.endswith("?") else p


# ---------- candidates ----------
def gather(key: str, shared: dict, cfg: dict | None = None) -> list[dict]:
    """Scored candidates [{phrase, source, score, hits}] for one explainer channel, best first."""
    cfg = channel_cfg(key) if cfg is None else cfg
    kws = keywords_for(key, cfg)
    found: dict[str, dict] = {}

    def add(phrase, source, rank_bonus):
        phrase = _norm(phrase)
        if len(phrase) < 8 or len(phrase) > 120 or not allowed(key, phrase):
            return
        hits = niche_hits(phrase, kws)
        if hits == 0:
            return
        c = found.setdefault(phrase, {"phrase": phrase, "source": source, "score": 0.0, "hits": hits, "sources": set()})
        c["sources"].add(source)
        c["score"] = max(c["score"], 2.0 * hits + (2.0 if QUESTION.match(phrase) else 0.0) + rank_bonus)

    for seed in seeds_for(key, cfg):
        for i, s in enumerate(autocomplete(seed)):
            if s != _norm(seed):
                add(s, "youtube-search", max(0.0, (10 - i) / 5))
    for seed in GOOGLE_SEEDS.get(key, []):
        for i, s in enumerate(autocomplete(seed, youtube=False)):
            if s != _norm(seed):
                add(s, "google-search", max(0.0, (10 - i) / 10))
    for t in shared.get("trends", []):
        add(t["title"], "google-trends", 0.0)
    for t in shared.get("wiki", []):
        add(t, "wikipedia-top", 0.0)
    out = []
    for c in found.values():
        c["score"] += len(c["sources"]) - 1
        c["sources"] = sorted(c["sources"])
        out.append(c)
    return sorted(out, key=lambda c: (-c["score"], c["phrase"]))


WORD_PATTERNS = [re.compile(r"^how (?:to|do you|do u) say ([a-z]{3,9}) in\b"),
                 re.compile(r"^([a-z]{3,9}) in different languages\b"),
                 re.compile(r"^how (?:to|do you) say ([a-z]{3,9})$")]


def gather_words(seeds: list[str] | None = None) -> list[dict]:
    """Ten Tongues: single everyday words people ask to translate ('how to say hello in korean' -> hello).

    The chant engine only accepts one-word suggestions ([A-Za-z]{3,9}), so the topic is the bare word and the
    comment keeps the searched phrase. Score = how many completions ask for that word.
    """
    seeds = seeds or (SEEDS["tentongues"] + [f"how to say {c}" for c in "abcdefghilmnprstw"])
    counts: dict[str, dict] = {}
    for seed in seeds:
        for s in autocomplete(seed):
            if is_junk(s.replace(" in hindi", "").replace(" in urdu", "")):
                continue
            for pat in WORD_PATTERNS:
                m = pat.match(s)
                if m and m.group(1) not in WORD_STOP:
                    c = counts.setdefault(m.group(1), {"phrase": s, "topic": m.group(1), "score": 0.0,
                                                       "source": "youtube-search"})
                    c["score"] += 1
                    break
    return sorted(counts.values(), key=lambda c: (-c["score"], c["topic"]))


# ---------- optional free model filter ----------
PICK_SCHEMA = {"type": "object", "required": ["picks"], "properties": {"picks": {"type": "array", "items": {
    "type": "object", "required": ["index", "topic"],
    "properties": {"index": {"type": "integer"}, "topic": {"type": "string"}}}}}}


def _channel_brief(key: str, cfg: dict) -> str:
    bits = [f"Channel: {cfg.get('name', key)}."]
    if cfg.get("niche_keywords"):
        bits.append("Niche: " + ", ".join(cfg["niche_keywords"]) + ".")
    if cfg.get("description"):
        bits.append(str(cfg["description"])[:400])
    if key == "islamheritage":
        bits.append("Strict rules: Islamic history, science, architecture and culture only. Drop anything about "
                    "politics, sects, religious rulings (halal/haram), hadith, theology, prophets or companions, "
                    "living people, or current conflicts and wars.")
    return " ".join(bits)


def llm_picks(cli, key: str, cfg: dict, cands: list[dict]) -> list[dict]:
    """One free batched call: which searched phrases fit the niche, rewritten as a question-form topic.

    Returns [{phrase, topic, source}]; anything off-niche, unsafe or not sharing the searched words is dropped here.
    """
    cands = cands[:LLM_CANDIDATES]
    listing = "\n".join(f"{i}. {c['phrase']}" for i, c in enumerate(cands))
    prompt = (
        f"{_channel_brief(key, cfg)}\n\nThese are real phrases people typed into YouTube/Google search, or trending "
        f"page titles:\n{listing}\n\nPick up to 8 that are genuinely about this channel's subject and could be "
        "answered by a 35-second fact-checked explainer Short with settled, encyclopaedia-level facts (no rumours, "
        "no breaking news, no personal advice, no product prices). For each, give its index and topic: ONE question "
        "of at most 70 characters that keeps the searched words as typed (fix only spelling and capitals), e.g. "
        "'how many earths can fit in the sun' -> 'How many Earths can fit in the Sun?'. Do not change the subject. "
        "Return an empty list if none fit.")
    kw = dict(schema=PICK_SCHEMA, use_persona=False, max_tokens=3000, retries=1)
    try:
        got = cli.run("lab_trends", prompt, **kw)[0]
    except Exception as e:
        print(f"{key}: model filter failed ({type(e).__name__}), keyword filter only", flush=True)
        return []
    out, seen = [], set()
    for p in (got or {}).get("picks", []) or []:
        try:
            i = int(p.get("index"))
        except (TypeError, ValueError):
            continue
        topic = " ".join(str(p.get("topic", "")).split())[:90]
        if not (0 <= i < len(cands)) or i in seen or len(topic) < 8:
            continue
        c = cands[i]
        if not content_words(topic) & content_words(c["phrase"]) or not allowed(key, topic):
            continue   # honesty: the topic must be about what was searched
        seen.add(i)
        out.append({"phrase": c["phrase"], "topic": topic, "source": c["source"]})
    return out


def lunaroute_client(key: str, db=None):
    """Free gateway only, never the paid Claude API (same setup as pipeline/lab_articles.py)."""
    os.environ["LLM_PROVIDER"] = "lunaroute"
    os.environ.setdefault("LLM_MODEL_LAB_TRENDS", "glm-5.3")
    os.environ["LUNAROUTE_THINKING_BUDGET"] = "0"
    from pipeline.common import Channel, Claude
    return Claude(db, channel=Channel(key))   # db: rows in `costs` (model lunaroute/..., 0 USD)


# ---------- dedupe and writing ----------
def trend_id(key: str, phrase: str) -> str:
    return "trend:" + hashlib.sha1(f"{key}|{_norm(phrase)}".encode()).hexdigest()[:12]


def used_topics(key: str) -> list[str]:
    """The lab engine's own used list on branch shorts-test (public repo, read over HTTPS; [] if unavailable)."""
    repo = os.getenv("GITHUB_REPOSITORY", "").strip()
    if not repo:
        return []
    path = "lab/chant/used.json" if key == "tentongues" else f"lab/explain/used_{key}.json"
    try:
        r = _get(f"https://raw.githubusercontent.com/{repo}/shorts-test/{path}", timeout=15)
        if r.status_code != 200:
            return []
        v = r.json()
        return [str(x) for x in v] if isinstance(v, list) else []
    except Exception as e:
        print(f"{key}: used list skipped ({type(e).__name__})", flush=True)
        return []


def posted_topics(db, key: str) -> list[str]:
    """Topics/titles of this channel's lab Shorts from the last POSTED_DAYS days."""
    since = (datetime.now(timezone.utc) - timedelta(days=POSTED_DAYS)).isoformat()
    try:
        rows = db.select("content", {"channel": key}, like={"id": "*-lab-*"}, gte={"created_at": since},
                         cols="topic,title")
    except Exception as e:
        print(f"{key}: posted topics skipped ({type(e).__name__})", flush=True)
        return []
    return [str(r.get(k) or "") for r in rows for k in ("topic", "title") if r.get(k)]


def is_duplicate(topic: str, phrase: str, items: list[dict], taken: list[str], words: bool = False) -> bool:
    if words:   # Ten Tongues: exact word match only
        t = topic.lower()
        return any(str(i.get("topic", "")).lower() == t for i in items) or t in {x.lower() for x in taken}
    for i in items:
        if similar(topic, str(i.get("topic", ""))) or (i.get("platform") == PLATFORM and _norm(i.get("comment", "")) == _norm(phrase)):
            return True
    return any(similar(topic, x) for x in taken)


def today_count(items: list[dict], day: str) -> int:
    return sum(1 for i in items if i.get("platform") == PLATFORM and str(i.get("at", ""))[:10] == day)


def prune(items: list[dict], now: datetime) -> list[dict]:
    """Drop stale unused trend items, then trim to SUGGESTION_CAP taking old bot items (trends, strategy) before
    viewer ones."""
    cutoff = (now - timedelta(days=TREND_TTL_DAYS)).isoformat()
    items = [i for i in items if not (i.get("platform") == PLATFORM and i.get("status") == "new"
                                      and str(i.get("at", "")) < cutoff)]
    while len(items) > SUGGESTION_CAP:
        idx = next((n for n, i in enumerate(items) if i.get("platform") in MACHINE), 0)
        items.pop(idx)
    return items


def per_day(db) -> int:
    v = db.setting("lab_trends_per_day", DEFAULT_PER_DAY) if db else DEFAULT_PER_DAY
    try:
        return max(0, int(v))
    except (TypeError, ValueError):
        return DEFAULT_PER_DAY


def fill_channel(db, key: str, shared: dict, *, dry_run: bool = False, use_llm: bool = True, cli=None,
                 now: datetime | None = None) -> list[dict]:
    """Add up to `lab_trends_per_day` new trend items for one channel. Returns the items added (or that would be)."""
    now = now or datetime.now(timezone.utc)
    day = now.date().isoformat()
    cfg = channel_cfg(key)
    name = f"topic_suggestions_{key}"
    items = list((db.setting(name, []) if db else []) or [])
    room = per_day(db) - today_count(items, day)
    if room <= 0:
        print(f"{key}: daily cap reached ({per_day(db)})", flush=True)
        return []
    taken = used_topics(key) + (posted_topics(db, key) if db else [])
    words = key == "tentongues"
    if words:
        picks = [{"phrase": c["phrase"], "topic": c["topic"], "source": c["source"]} for c in gather_words()]
    else:
        cands = gather(key, shared, cfg)
        picks = []
        if use_llm and cands:
            try:
                picks = llm_picks(cli or lunaroute_client(key, db), key, cfg, cands)
            except Exception as e:   # no key / gateway down: keyword filter only
                print(f"{key}: model filter unavailable ({type(e).__name__})", flush=True)
        if not picks:
            picks = [{"phrase": c["phrase"], "topic": heuristic_topic(c["phrase"]), "source": c["source"]}
                     for c in cands if QUESTION.match(c["phrase"]) and c["source"] != "wikipedia-top"]
    added: list[dict] = []
    for p in picks:
        if len(added) >= room:
            break
        if not allowed(key, p["topic"]) and not words:
            continue
        if is_duplicate(p["topic"], p["phrase"], items + added, taken, words=words):
            continue
        added.append({"topic": p["topic"][:140], "comment_id": trend_id(key, p["phrase"]), "platform": PLATFORM,
                      "comment": p["phrase"][:300], "at": now.isoformat(timespec="seconds"), "status": "new"})
    for a in added:
        print(f"{key}: + {a['topic']}  <- {a['comment']}", flush=True)
    if added and not dry_run and db:
        fresh = list(db.setting(name, []) or [])   # re-read: engage may have written meanwhile
        fresh += [a for a in added if not any(str(i.get("topic", "")).lower() == a["topic"].lower() for i in fresh)]
        db.set_setting(name, prune(fresh, now))
    return added


def fill(db, channels: list[str], *, dry_run: bool = False, use_llm: bool = True) -> dict:
    shared = {"trends": trends_rss(), "wiki": wiki_top()} if any(k != "tentongues" for k in channels) else {}
    out = {}
    for key in channels:
        if key in WORDLESS or key not in TOPIC_CHANNELS:
            print(f"{key}: no topic feed (wordless or not a topic channel)", flush=True)
            continue
        try:
            out[key] = fill_channel(db, key, shared, dry_run=dry_run, use_llm=use_llm)
        except Exception as e:   # one channel never stops the others
            print(f"::warning::{key}: trends fill failed ({type(e).__name__}: {str(e)[:200]})", flush=True)
            out[key] = []
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fill")
    f.add_argument("--channel", default="")
    f.add_argument("--dry-run", action="store_true")
    f.add_argument("--no-llm", action="store_true")
    a = ap.parse_args(argv)
    db = None
    try:
        from pipeline.db import DB
        db = DB()
    except Exception as e:
        if not a.dry_run:
            raise
        print(f"db unavailable ({type(e).__name__}); dry run without settings", flush=True)
    if not a.dry_run and (db is None or db.setting("lab_trends_enabled", False) is not True):
        print("lab_trends_enabled is not true: nothing to do", flush=True)
        return 0
    if db is not None and db.setting("lab_paused", False) is True and not a.dry_run:
        print("lab_paused is true: nothing to do", flush=True)
        return 0
    channels = [a.channel] if a.channel else TOPIC_CHANNELS
    res = fill(db, channels, dry_run=a.dry_run, use_llm=not a.no_llm)
    print(json.dumps({k: [i["topic"] for i in v] for k, v in res.items()}, ensure_ascii=False), flush=True)
    print(f"requests used: {_requests}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
