"""Weekly content strategist for the daily Shorts channels (2026-12-17).

    python scripts/lab_strategy.py run                          # every channel
    python scripts/lab_strategy.py run --channel islamheritage --dry-run --report out/strategy

Does, on its own and once a week, what a human analyst did by hand for Islam Heritage on 2026-12-17:

1. Performance: views per lab Short (content ids with "-lab-") from the latest `metrics` snapshot of each
   publication (YouTube + Instagram + Facebook), grouped into topic families (FAMILIES regexes first, one free
   model call for the leftovers; labels are remembered in strategy_<key>.post_families).
2. Learning: each family's median views per post over the last 28 days (posts at least 2 days old) against the
   channel median. weight = 1 + (ratio - 1) * n / (n + 2), clamped to 0.5..2.0, so one lucky post moves little.
   Winners: n >= 2 and ratio >= 1.5. Losers: n >= 3 and ratio <= 0.5.
3. Demand: YouTube/Google autocomplete through scripts/lab_trends.py (same seeds, filters and request budget).
4. Competitors: YouTube search.list (100 units) + videos.list (1 unit) for one niche query per channel, at most
   `strategy_search_calls_per_week` (default 10) search calls per run, booked through pipeline/publish/quota.py
   with 3,000 units kept back; skipped when quota is short, when there is no token, and on dry runs.
5. Season: fixed sky events and holidays plus the tabular Islamic calendar (approximate, +-1-2 days).
6. Topics: ONE free LunaRoute call per channel (never Claude) with the channel's own rules text (beliefs.md on
   shorts-test, series tone for the cartoons), the stats, demand, competitors and season. Code then drops
   anything that breaks rules (Islam Heritage: rulings, sects, politics, end-times, "science in the Quran",
   depictions of prophets/companions), duplicates and topics whose Wikipedia page (Wiktionary for Ten Tongues)
   does not exist. Score = family weight x (1 + 0.3 demand + 0.3 season) x model-order decay.
7. Queue: the best `strategy_per_week` (default 5) go into setting topic_suggestions_<key> with platform
   "strategy" (same shape engage.py and lab_trends.py write, 50 kept). Topics are suggestions only: the engines
   still run every fact check and the judge. Open strategy items are re-ordered by score each week (the engines
   offer the LAST item first), strategy/trend items of loser families are dismissed, viewer ideas are only
   dismissed when they clearly break the channel's rules.
8. Report: setting strategy_<key> = {updated_at, winners, losers, family_stats, season, queued, dismissed, notes,
   ...}, a markdown report (workflow artifact) and one short Jarvis report.

Gates: setting `lab_strategy_enabled` must be JSON true (default false). `lab_paused` true stops it. --dry-run
reads but writes nothing (no settings, no quota bookings, no Jarvis) and skips the competitor search.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import statistics
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import lab_trends as T  # noqa: E402

PLATFORM = "strategy"
CHANNELS = ["escapevelocity", "worldinnumbers", "howitworksdrawn", "hiddenpowers", "whereitallbegan",
            "islamheritage", "tentongues", "aishift", "leomia", "pets"]
CARTOONS = {"leomia", "pets"}
WINDOW_DAYS = 28
MATURE_DAYS = 2
STRATEGY_TTL_DAYS = 21
DEFAULT_PER_WEEK = 5
DEFAULT_SEARCH_CALLS = 10
SEARCH_COST = 101            # search.list 100 + videos.list 1
QUOTA_KEEP = 3000            # same floor the comment engine keeps
SEASON_AHEAD_DAYS = 42
WIKI_API = "https://en.wikipedia.org/w/api.php"
WIKT_API = "https://en.wiktionary.org/w/api.php"

# ---------- topic families (first match wins; the model labels what is left) ----------
FAMILIES: dict[str, list[tuple[str, str]]] = {
    "escapevelocity": [
        ("what-if scenarios", r"what if|what happens if|fall into|could you survive"),
        ("size comparisons", r"how many|fit in|fit inside|how big|bigger than|size of|scale"),
        ("sky events", r"meteor|shower|aurora|comet|eclipse|solstice|equinox|supermoon|geminid|perseid"),
        ("missions & spacecraft", r"apollo|voyager|webb|hubble|nasa|rocket|\biss\b|space station|artemis|mission|"
                                  r"astronaut|spacex|telescope|probe|rover"),
        ("black holes & stars", r"black hole|\bstars?\b|supernova|neutron|galaxy|nebula|universe"),
        ("planets", r"mars|jupiter|saturn|venus|mercury|neptune|uranus|pluto|planet"),
        ("moon & sun", r"\bmoon\b|\bsun\b|solar"),
    ],
    "worldinnumbers": [
        ("how many fit / what if", r"how many .* fit|fit in|what if everyone|stacked|lined up|if all"),
        ("population", r"people|population|populated|live in|humans"),
        ("earth & oceans", r"ocean|water|\bsea\b|trench|desert|river|mountain|volcano|glacier|ice"),
        ("money & economy", r"\bgdp\b|money|dollar|economy|billion|trillion|richest|poorest"),
        ("rankings", r"largest|smallest|biggest|tallest|longest|deepest|oldest|\bmost\b|fastest"),
        ("countries & places", r"country|countries|border|flag|island|city|cities"),
    ],
    "howitworksdrawn": [
        ("old machines & inventions", r"ancient|antique|medieval|steam|mechanical|automaton|loom|printing press|"
                                      r"telegraph|pendulum|clock|old"),
        ("home appliances", r"fridge|refrigerator|microwave|toaster|washing|air conditioner|air fryer|kettle|toilet|"
                            r"\block\b|zipper|vacuum|heat pump|dishwasher"),
        ("vehicles & flight", r"plane|\bcar\b|engine|train|ship|submarine|helicopter|rocket|bike|bicycle|"
                              r"transmission|\bfly\b|flies"),
        ("electronics & signals", r"wifi|wi-fi|gps|phone|battery|batteries|internet|bluetooth|radio|computer|chip|"
                                  r"screen|camera|barcode|\bqr\b|laser"),
        ("body & nature", r"heart|\beye\b|brain|body|lungs|rainbow|lightning|ear"),
    ],
    "hiddenpowers": [
        ("pets", r"\bcats?\b|\bdogs?\b|kitten|puppy"),
        ("ocean animals", r"octopus|shark|whale|squid|jellyfish|\bfish\b|dolphin|ocean|seahorse|eel"),
        ("insects & tiny", r"\bants?\b|\bbees?\b|spider|mantis|insect|beetle|tardigrade|fly\b|mosquito"),
        ("senses", r"sense|\bsee\b|hear|smell|echolocation|vision|magnetic|electric|infrared|ultraviolet"),
        ("speed & strength", r"fastest|strongest|bite|speed|power|jump|lift"),
        ("survival tricks", r"surviv|freeze|regenerat|immortal|never dies|hibernat|camouflage|poison|venom"),
    ],
    "whereitallbegan": [
        ("holidays & customs", r"christmas|new year|valentine|halloween|birthday|tradition|custom|handshake|"
                               r"thanksgiving|april fool"),
        ("food origins", r"pizza|burger|chocolate|coffee|\btea\b|food|ice cream|fries|sandwich|cake|pasta|sushi|"
                         r"ketchup|bread|candy"),
        ("word origins", r"\bword\b|called|\bname\b|named|why do we say|phrase|comes? from|meaning"),
        ("inventions", r"invent|first|who made"),
    ],
    "islamheritage": [
        ("machines & inventions", r"machine|clock|automat|astrolabe|device|invent|engine|pump|jazari|mechani|"
                                  r"water[- ]?wheel|camera obscura"),
        ("manners & daily life", r"adab|manners|salam|smile|parents|neighbou?r|guest|kindness|gratitude"),
        ("journeys & trade", r"battuta|journey|travel|caravan|silk road|trade|voyage|map"),
        ("buildings & places", r"mosque|minaret|dome|palace|alhambra|city|university|library|madrasa|qarawiyyin|"
                               r"cordoba|córdoba|samarra|istanbul|fez|timbuktu"),
        ("books & manuscripts", r"\bbook\b|manuscript|calligraph|blue quran|muqaddimah|canon of|kitab"),
        ("science & numbers", r"algebra|algorithm|optic|astronom|\bstars?\b|medicine|radius|zero|numeral|"
                              r"chemistry|circulation|surgery"),
        ("scholar biographies", r"\bibn\b|\bal-|scholar|who was|life of"),
    ],
    "tentongues": [
        ("greetings & phrases", r"\b(hello|goodbye|thanks|thank|sorry|please|welcome|cheers|congratulations|yes|no)\b"),
        ("animals", r"\b(cat|dog|crocodile|lion|tiger|bear|horse|cow|duck|frog|panda|monkey|elephant|rabbit|snake|"
                    r"turtle|dolphin|bird|fish|chicken|butterfly|owl|shark|whale|penguin|giraffe|zebra)\b"),
        ("food & drink", r"\b(water|milk|bread|rice|apple|banana|mango|orange|egg|cheese|coffee|tea|tomato|grapes|"
                         r"pizza|chocolate|sugar|salt|soup|cake|honey|lemon)\b"),
        ("nature & sky", r"\b(sun|moon|star|sky|cloud|rain|snow|rainbow|tree|flower|mountain|fire|river|sea|wind)\b"),
        ("family & people", r"\b(mother|father|friend|brother|sister|baby|family|teacher|king|queen)\b"),
        ("feelings & adjectives", r"\b(love|beautiful|happy|sad|angry|hungry|tired|cute|crazy|good|bad)\b"),
        ("home & objects", r"\b(key|window|house|book|phone|door|car|chair|table|bed|cup|spoon|mirror|shoe|ball|"
                           r"pencil|bell|guitar|money|crown|clock)\b"),
    ],
    "aishift": [
        ("how-to tips", r"how to|tip|trick|prompt|use |hack|guide|step"),
        ("tool comparisons", r"\bvs\b|versus|best|compare|better than"),
        ("jobs & future", r"\bjobs?\b|career|replace|future|work"),
        ("new features & news", r"\bnow\b|\bnew\b|launch|update|released|announc|adds?\b"),
    ],
    "leomia": [
        ("bullies backfire", r"teas|bully|rex|mean|laugh at|exclud"),
        ("food gags", r"cake|cone|cookie|ice cream|pizza|food|eat|lunch|snack|birthday"),
        ("sports & games", r"ball|game|race|hide|seek|play|team"),
        ("home & parents", r"dad|mum|mom|chore|bath|bed|house|car"),
    ],
    "pets": [
        ("food heist", r"food|treat|eat|steal|snack|sausage|cake|dinner"),
        ("bath & grooming", r"bath|wash|groom|splash|water"),
        ("play & fetch", r"fetch|\bball\b|toy|play|trick"),
        ("sleep & boxes", r"\bbox\b|sleep|\bbed\b|dream|nap"),
        ("rivalry & pranks", r"\bvs\b|distract|prank|chase|hide"),
    ],
}

COMPETITOR_QUERY = {
    "escapevelocity": "space facts", "worldinnumbers": "world facts numbers comparison",
    "howitworksdrawn": "how it works animation", "hiddenpowers": "animal facts",
    "whereitallbegan": "origin of everyday things", "islamheritage": "islamic history golden age",
    "tentongues": "how to say in different languages", "aishift": "ai tools tips",
    "leomia": "animated family comedy cartoon", "pets": "cat and dog cartoon funny",
}

LOCAL_RULES = {
    "tentongues": "Ten Tongues: one everyday English word per Short, said in five of ten languages. A topic is ONE "
                  "English word of 3-9 letters (letters only), kid-safe, concrete or a common feeling/greeting.",
    "aishift": "AI Shift Today: practical, accurate AI tool tips and settled product facts for ordinary people. "
               "No rumours, no stock tips, no fear-mongering, no claims about unreleased products.",
    "leomia": "Leo & Mia: warm wordless family comedy. Mia (6) is bald from treatment and wears a beanie; slapstick "
              "happens around her, never at her; a teaser's meanness backfires; no hospitals, needles or medicine; "
              "Leo out-thinks, never hits; warm or funny payoff.",
    "pets": "Biscuit & Pepper: wordless pet slapstick comedy for all ages, no cruelty, no injury, no gross-out.",
}

# Islam Heritage: whole families the strategist never proposes (code filter, before and after the model).
IH_BANNED = {
    "rulings": r"\b(halal|haram|fatwa|ruling|rulings|permissible|allowed|forbidden|sins?|makruh|obligatory|fard|"
               r"should muslims|can muslims|is it (ok|okay|allowed))\b",
    "sects": r"\b(sunni|shia|shi'a|shiite|salafi|wahhabi|ahmadi|ahmadiyya|qadiani|deobandi|barelvi|ismaili|"
             r"(?<!al-)(?<!al )sufi|sufism|madhab|madhhab|school of thought|sects?)\b",
    "politics": r"\b(politic\w*|government|election|president|minister|parliament|caliphate (today|now|return)|"
                r"israel\w*|palestin\w*|gaza|jerusalem|aqsa|iran|syria|iraq|afghanistan|taliban|isis|war|wars|"
                r"conflict|jihad|terror\w*)\b",
    "end-times": r"\b(end times|end of (the )?world|day of judge?ment|judge?ment day|qiyamah|qayamat|dajjal|mahdi|"
                 r"signs of the hour|antichrist|apocalypse|gog|magog|yajuj|majuj)\b",
    "science in the Quran": r"(\b(quran|qur'an|koran)\b.*\b(science|scientific|predict\w*|miracle\w*|embryo|"
                            r"big bang|expanding)\b)|\bscientific miracles?\b|\bmiracles? (of|in) the (quran|qur'an)\b",
    "depictions": r"\b(prophets?|messenger of|rasul\w*|nabi|companions?|sahaba|sahabi|abu bakr|umar ibn|uthman|"
                  r"ali ibn abi|aisha|khadija|fatima bint|hamza|bilal|face of|portrait of|depict\w*)\b",
}
# Every other channel: no religion (that stays on the strict channel) and no adult/violent subjects.
GENERAL_BLOCK = re.compile(
    r"\b(allah|god|gods|prophet|jesus|bible|quran|religion|religious|sex|sexy|porn|nude|naked|suicide|murder|"
    r"killed|killing|shooting|bomb|terror\w*|drugs?|cocaine|casino|gambling|betting|crypto|bitcoin|stock tips?|"
    r"diet pill|weight loss|cure|cancer|make money|making money|earn money|income|passive|get rich|side hustle)\b")
# Leo & Mia: the series tone forbids these.
TOON_BLOCK = re.compile(r"\b(hospital|needle|needles|medicine|chemo|cancer|doctor|injection|blood|hit|hits|punch|"
                        r"cries alone|crying alone|bald joke)\b")
WORD = re.compile(r"^[a-z]{3,9}$")


def _norm(s) -> str:
    return T._norm(s)


def banned_reason(key: str, text: str) -> str | None:
    """Why a topic breaks the channel's rules (None when fine)."""
    t = _norm(text)
    if key == "islamheritage":
        for name, pat in IH_BANNED.items():
            if re.search(pat, t):
                return name
        if T.MUHAMMAD.search(t):
            return "depictions"
        if not T.islam_ok(t):
            return "channel rules"
        return None
    if GENERAL_BLOCK.search(t):
        return "religion or unsafe subject"
    if key in CARTOONS and TOON_BLOCK.search(t):
        return "series tone"
    if key == "tentongues" and not WORD.match(t):
        return "not one word"
    return None


# ---------- 1. performance ----------
def _t(s) -> datetime | None:
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def latest_views(db, pub_ids: list, now: datetime) -> dict:
    """{publication_id: views} from recent snapshots (cheap, one paged query per 100 ids); older ones one by one."""
    out: dict = {}
    since = (now - timedelta(hours=14)).isoformat()
    for i in range(0, len(pub_ids), 100):
        chunk = pub_ids[i:i + 100]
        try:
            rows = db.select("metrics", in_={"publication_id": chunk}, gte={"captured_at": since},
                             cols="publication_id,views")
        except Exception as e:
            print(f"metrics read skipped ({type(e).__name__})", flush=True)
            rows = []
        for r in rows:
            pid = r.get("publication_id")
            out[pid] = max(out.get(pid, 0), int(r.get("views") or 0))
    for pid in [p for p in pub_ids if p not in out][:400]:
        try:
            m = db.latest_metrics(pid)
        except Exception:
            m = None
        if m:
            out[pid] = int(m.get("views") or 0)
    return out


def performance(db, key: str, now: datetime, days: int = WINDOW_DAYS + 7) -> list[dict]:
    """This channel's lab Shorts: [{id, title, topic, published, age_days, views, yt_views}], newest first."""
    since = (now - timedelta(days=days)).isoformat()
    content = db.select("content", {"channel": key}, like={"id": "*-lab-*"}, gte={"created_at": since},
                        cols="id,title,topic,created_at")
    if not content:
        return []
    ids = [c["id"] for c in content]
    pubs: list[dict] = []
    for i in range(0, len(ids), 80):
        pubs += db.select("publications", in_={"content_id": ids[i:i + 80]},
                          cols="id,content_id,platform,status,published_at,publish_at")
    pubs = [p for p in pubs if p.get("platform") in ("youtube", "instagram", "facebook") and p.get("status") == "live"]
    views = latest_views(db, [p["id"] for p in pubs], now)
    posts = []
    for c in content:
        mine = [p for p in pubs if p["content_id"] == c["id"]]
        if not mine:
            continue
        yt = [p for p in mine if p["platform"] == "youtube"]
        t0 = min((_t(p.get("published_at") or p.get("publish_at")) for p in mine
                  if _t(p.get("published_at") or p.get("publish_at"))), default=_t(c.get("created_at")))
        if not t0 or t0 > now:
            continue
        posts.append({"id": c["id"], "title": str(c.get("title") or ""), "topic": str(c.get("topic") or ""),
                      "published": t0.isoformat(timespec="seconds"),
                      "age_days": round((now - t0).total_seconds() / 86400, 1),
                      "views": sum(views.get(p["id"], 0) for p in mine),
                      "yt_views": sum(views.get(p["id"], 0) for p in yt)})
    return sorted(posts, key=lambda p: p["published"], reverse=True)


# ---------- 2. families and learning ----------
def regex_family(key: str, text: str) -> str | None:
    t = _norm(text)
    for name, pat in FAMILIES.get(key, []):
        if re.search(pat, t):
            return name
    return None


FAMILY_SCHEMA = {"type": "object", "required": ["labels"], "properties": {"labels": {"type": "array", "items": {
    "type": "object", "required": ["index", "family"],
    "properties": {"index": {"type": "integer"}, "family": {"type": "string"}}}}}}


def label_families(key: str, posts: list[dict], known: dict, cli=None) -> dict:
    """{content_id: family}: remembered labels, then regexes, then one model call for the rest ('other' if none)."""
    out = {}
    left = []
    for p in posts:
        if p["id"] in known:
            out[p["id"]] = known[p["id"]]
            continue
        fam = regex_family(key, f"{p['topic']} {p['title']}")
        if fam:
            out[p["id"]] = fam
        else:
            left.append(p)
    if left and cli is not None:
        names = [n for n, _ in FAMILIES.get(key, [])]
        listing = "\n".join(f"{i}. {p['title'] or p['topic']}" for i, p in enumerate(left[:60]))
        prompt = (f"Group these YouTube Shorts titles of the channel '{key}' into topic families. Use one of these "
                  f"families when it fits: {', '.join(names)}. Otherwise give a new family name of 2-4 lowercase "
                  f"words describing the subject type (not the single subject).\n\n{listing}\n\n"
                  "Return labels: one {index, family} per title.")
        try:
            got = cli.run("lab_strategy", prompt, schema=FAMILY_SCHEMA, use_persona=False, max_tokens=3000,
                          retries=1)[0] or {}
            for lab in got.get("labels", []) or []:
                try:
                    i = int(lab.get("index"))
                except (TypeError, ValueError):
                    continue
                fam = " ".join(str(lab.get("family", "")).lower().split())[:40]
                if 0 <= i < len(left[:60]) and fam:
                    out[left[i]["id"]] = fam
        except Exception as e:
            print(f"{key}: family labels by model failed ({type(e).__name__})", flush=True)
    for p in left:
        out.setdefault(p["id"], "other")
    return out


def family_stats(posts: list[dict], labels: dict, now: datetime) -> tuple[dict, float]:
    """Per family over mature posts in the window: n, median, mean, best, ratio to channel median, weight."""
    mature = [p for p in posts if MATURE_DAYS <= p["age_days"] <= WINDOW_DAYS]
    if not mature:
        return {}, 0.0
    chan_median = float(statistics.median(p["views"] for p in mature))
    groups: dict[str, list[dict]] = {}
    for p in mature:
        groups.setdefault(labels.get(p["id"], "other"), []).append(p)
    stats = {}
    for fam, ps in groups.items():
        v = [p["views"] for p in ps]
        med = float(statistics.median(v))
        ratio = med / chan_median if chan_median > 0 else (1.0 if med == 0 else 2.0)
        n = len(ps)
        weight = max(0.5, min(2.0, 1 + (ratio - 1) * n / (n + 2)))
        best = max(ps, key=lambda p: p["views"])
        stats[fam] = {"n": n, "median": round(med), "mean": round(sum(v) / n), "ratio": round(ratio, 2),
                      "weight": round(weight, 2), "best": {"title": best["title"] or best["topic"],
                                                           "views": best["views"]}}
    return dict(sorted(stats.items(), key=lambda kv: -kv[1]["ratio"])), chan_median


def winners_losers(stats: dict) -> tuple[list[str], list[str]]:
    win = [f for f, s in stats.items() if s["n"] >= 2 and s["ratio"] >= 1.5 and f != "other"]
    lose = [f for f, s in stats.items() if s["n"] >= 3 and s["ratio"] <= 0.5 and f != "other"]
    return win, lose


# ---------- 3. demand (reuses lab_trends) ----------
def demand(key: str, cfg: dict) -> list[str]:
    if key in CARTOONS:
        return []
    try:
        if key == "tentongues":
            return [f"{c['topic']} ({c['phrase']})" for c in T.gather_words()[:25]]
        return [c["phrase"] for c in T.gather(key, {}, cfg)[:25]]
    except Exception as e:
        print(f"{key}: demand skipped ({type(e).__name__})", flush=True)
        return []


# ---------- 4. competitors (quota-booked, at most N search calls per run) ----------
def competitors(db, key: str, now: datetime, *, query: str | None = None) -> list[dict]:
    from pipeline.common import Channel
    from pipeline.publish import quota, youtube
    q = query or COMPETITOR_QUERY.get(key)
    if not q:
        return []
    if not quota.reserve(db, SEARCH_COST, keep_reserve=QUOTA_KEEP):
        print(f"{key}: competitor search skipped (YouTube quota short)", flush=True)
        return []
    youtube.use_channel(Channel(key))
    api = youtube.yt()
    res = api.search().list(part="snippet", q=q, type="video", videoDuration="short", order="viewCount",
                            maxResults=15, relevanceLanguage="en",
                            publishedAfter=(now - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")).execute()
    items = [(i["id"]["videoId"], i["snippet"]) for i in res.get("items", []) if i.get("id", {}).get("videoId")]
    if not items:
        return []
    stats = api.videos().list(part="statistics", id=",".join(v for v, _ in items)).execute()
    views = {it["id"]: int(it.get("statistics", {}).get("viewCount", 0)) for it in stats.get("items", [])}
    out = [{"title": str(s.get("title", ""))[:120], "channel": str(s.get("channelTitle", ""))[:60],
            "views": views.get(v, 0)} for v, s in items]
    return sorted(out, key=lambda c: -c["views"])[:12]


# ---------- 5. season ----------
def hijri_to_date(y: int, m: int, d: int) -> date:
    """Tabular (arithmetic) Islamic calendar; real moon-sighting dates differ by about a day or two."""
    jd = d + math.ceil(29.5 * (m - 1)) + (y - 1) * 354 + (3 + 11 * y) // 30 + 1948439.5 - 1
    return date.fromordinal(int(jd - 1721424.5))


ISLAMIC_EVENTS = [  # (month, day, label, safe heritage angle)
    (7, 1, "Rajab begins", "history of the Hijri calendar, sacred months in travel history"),
    (8, 1, "Sha'ban begins", "how cities prepared for Ramadan: lanterns, markets"),
    (9, 1, "Ramadan begins", "Ramadan lanterns (fanous), the iftar cannon, historic suhoor callers, moon sighting "
                             "and astronomy; no rulings"),
    (10, 1, "Eid al-Fitr", "historic Eid markets, sweets and calligraphy greetings; no rulings"),
    (12, 1, "Dhul Hijjah begins", "history of pilgrim caravans, the kiswa, old maps of Mecca; no rulings"),
    (12, 10, "Eid al-Adha", "history of pilgrim routes and caravanserais"),
    (1, 1, "Islamic New Year", "the Hijri calendar's origin and Islamic astronomy"),
]
# (channels, month, day, label)
FIXED_EVENTS = [
    ({"escapevelocity"}, 1, 3, "Quadrantid meteor shower peak / Earth at perihelion"),
    ({"escapevelocity"}, 3, 20, "March equinox"), ({"escapevelocity"}, 4, 22, "Lyrid meteor shower peak"),
    ({"escapevelocity"}, 5, 6, "Eta Aquariid meteor shower peak"), ({"escapevelocity"}, 6, 21, "June solstice"),
    ({"escapevelocity"}, 7, 4, "Earth at aphelion"), ({"escapevelocity"}, 8, 12, "Perseid meteor shower peak"),
    ({"escapevelocity"}, 9, 22, "September equinox"), ({"escapevelocity"}, 10, 21, "Orionid meteor shower peak"),
    ({"escapevelocity"}, 11, 17, "Leonid meteor shower peak"), ({"escapevelocity"}, 12, 14, "Geminid meteor shower peak"),
    ({"escapevelocity", "worldinnumbers"}, 12, 21, "December solstice (shortest day north)"),
    ({"whereitallbegan", "tentongues", "leomia", "pets", "worldinnumbers"}, 1, 1, "New Year"),
    ({"whereitallbegan", "tentongues", "leomia", "pets"}, 2, 14, "Valentine's Day"),
    ({"worldinnumbers", "howitworksdrawn"}, 3, 14, "Pi Day"),
    ({"hiddenpowers"}, 3, 3, "World Wildlife Day"),
    ({"whereitallbegan", "leomia", "pets"}, 4, 1, "April Fools' Day"),
    ({"worldinnumbers", "hiddenpowers"}, 4, 22, "Earth Day"),
    ({"worldinnumbers"}, 7, 11, "World Population Day"),
    ({"hiddenpowers", "pets"}, 10, 4, "World Animal Day"),
    ({"whereitallbegan", "leomia", "pets"}, 10, 31, "Halloween"),
    ({"aishift"}, 1, 6, "CES week (new gadgets and AI features)"),
    ({"aishift"}, 5, 19, "Google I/O season"), ({"aishift"}, 6, 8, "Apple WWDC season"),
    ({"aishift", "howitworksdrawn"}, 9, 9, "new iPhone season"),
]
DATED_EVENTS = [  # one-off sky events
    ({"escapevelocity"}, date(2027, 2, 6), "annular solar eclipse (South America, Africa)"),
    ({"escapevelocity"}, date(2027, 2, 20), "penumbral lunar eclipse"),
    ({"escapevelocity", "worldinnumbers"}, date(2027, 8, 2), "total solar eclipse over Spain, North Africa, Egypt "
                                                             "(6 min 23 s at Luxor)"),
]


def season(key: str, today: date, ahead: int = SEASON_AHEAD_DAYS) -> list[dict]:
    end = today + timedelta(days=ahead)
    out = []
    for chans, m, d, label in FIXED_EVENTS:
        if key not in chans:
            continue
        for y in (today.year, today.year + 1):
            day = date(y, m, d)
            if today <= day <= end:
                out.append({"date": day.isoformat(), "event": label})
    for chans, day, label in DATED_EVENTS:
        if key in chans and today <= day <= end:
            out.append({"date": day.isoformat(), "event": label})
    if key == "islamheritage":
        hy = int((today.toordinal() - date(622, 7, 16).toordinal()) / 354.367) + 1
        for y in (hy - 1, hy, hy + 1):
            for m, d, label, angle in ISLAMIC_EVENTS:
                try:
                    day = hijri_to_date(y, m, d)
                except (ValueError, OverflowError):
                    continue
                if today <= day <= end:
                    out.append({"date": day.isoformat(), "event": f"{label} (approx.)", "angle": angle})
    return sorted(out, key=lambda e: e["date"])


# ---------- rules text and used topics ----------
def _raw(branch: str, path: str) -> str:
    repo = os.getenv("GITHUB_REPOSITORY", "").strip()
    if not repo:
        return ""
    try:
        r = T._get(f"https://raw.githubusercontent.com/{repo}/{branch}/{path}", timeout=15)
        return r.text if r.status_code == 200 else ""
    except Exception:
        return ""


def rules_text(key: str) -> str:
    if key in ("escapevelocity", "worldinnumbers", "howitworksdrawn", "hiddenpowers", "whereitallbegan",
               "islamheritage"):
        text = _raw("shorts-test", f"lab/explain/channels/{key}/beliefs.md")
    elif key in CARTOONS:
        text = ""
        raw = _raw("toon-live", f"lab/toon/series/{key}.json")
        try:
            s = json.loads(raw) if raw else {}
            text = f"{s.get('logline', '')}\n{s.get('tone', '')}".strip()
        except ValueError:
            pass
        text = text or LOCAL_RULES[key]
    else:
        text = LOCAL_RULES.get(key, "")
    if key == "islamheritage":
        text = (text or "") + ("\nStrategist rules (stricter than the channel): no rulings, no sects, no politics or "
                               "current conflicts, no end-times, no 'science in the Quran', never a prophet, companion "
                               "or the Prophet's family as the subject. History, science, buildings, books, places, "
                               "objects, journeys and everyday manners only.")
    return (text or LOCAL_RULES.get(key, ""))[:3000]


def used_topics(key: str) -> list[str]:
    if key == "aishift":
        raw = _raw("aishift-live", "lab/aishift/used.json")
        try:
            v = json.loads(raw) if raw else {}
            return [str(x) for x in (v.get("topics") if isinstance(v, dict) else v) or []]
        except ValueError:
            return []
    if key in CARTOONS:
        return []
    return T.used_topics(key)


# ---------- 6. topic proposals ----------
PROPOSE_SCHEMA = {"type": "object", "required": ["topics"], "properties": {"topics": {"type": "array", "items": {
    "type": "object", "required": ["topic", "family"],
    "properties": {"topic": {"type": "string"}, "family": {"type": "string"}, "hook_number": {"type": "string"},
                   "source_title": {"type": "string"}, "demand_phrase": {"type": "string"},
                   "season_event": {"type": "string"}, "why": {"type": "string"}}}}}}


def _fmt_stats(stats: dict, median: float) -> str:
    if not stats:
        return "No mature posts yet."
    lines = [f"Channel median views per post (posts 2-28 days old): {median:.0f}"]
    for f, s in stats.items():
        lines.append(f"- {f}: {s['n']} posts, median {s['median']}, {s['ratio']}x channel median; best: "
                     f"{s['best']['title']} ({s['best']['views']})")
    return "\n".join(lines)


def build_prompt(key: str, cfg: dict, ctx: dict) -> str:
    kind = {"tentongues": "ONE English word (3-9 letters, letters only) per topic.",
            "leomia": "a one-sentence wordless episode premise per topic (setup, comic turn, warm payoff).",
            "pets": "a one-sentence wordless episode premise per topic (setup, comic turn, payoff).",
            "aishift": "one practical AI tool tip or settled product fact per topic."}.get(
        key, "one specific explainer subject per topic, with a concrete number for the hook.")
    parts = [
        f"You are the content strategist for the YouTube Shorts channel '{cfg.get('name', key)}'. "
        f"{cfg.get('tagline', '')}",
        "CHANNEL RULES (never break them):\n" + ctx["rules"],
        "OUR PERFORMANCE BY TOPIC FAMILY:\n" + _fmt_stats(ctx["stats"], ctx["median"]),
        "Winner families: " + (", ".join(ctx["winners"]) or "none yet") + ". Loser families: "
        + (", ".join(ctx["losers"]) or "none yet") + ".",
    ]
    if ctx["demand"]:
        parts.append("WHAT PEOPLE SEARCH NOW (YouTube/Google autocomplete):\n" + "\n".join(
            f"- {d}" for d in ctx["demand"]))
    if ctx["competitors"]:
        parts.append("SIMILAR CHANNELS' TOP SHORTS (last 30 days):\n" + "\n".join(
            f"- {c['title']} ({c['views']:,} views)" for c in ctx["competitors"]))
    if ctx["season"]:
        parts.append("COMING UP (next 6 weeks):\n" + "\n".join(
            f"- {e['date']}: {e['event']}" + (f" - angle: {e['angle']}" if e.get("angle") else "")
            for e in ctx["season"]))
    if ctx["avoid"]:
        parts.append("ALREADY DONE OR QUEUED (do not repeat):\n" + "; ".join(ctx["avoid"][-80:]))
    src = ("source_title: the exact English Wiktionary entry title (the word itself)." if key == "tentongues" else
           "source_title: the exact title of ONE existing English Wikipedia article a bot can load to check the "
           "facts." if key not in CARTOONS else "source_title: leave empty.")
    parts.append(
        f"Propose 12 topics, best first: {kind} Lean on winner families and real search demand; use the season "
        "where it fits; avoid loser families unless the angle is clearly different. Only settled, encyclopaedia-level "
        "facts; nothing disputed, no breaking news, no advice. Each item: topic (at most 80 characters, as a viewer "
        "would search it), family (one of the families above or a new 2-4 word name), hook_number (the striking "
        f"number or fact for the first second, empty for cartoons), {src} demand_phrase (the search phrase it "
        "answers, or empty), season_event (the event it fits, or empty), why (one short sentence).")
    return "\n\n".join(p for p in parts if p)


def lunaroute_client(key: str, db=None):
    """Free gateway only, never the paid Claude API (same setup as lab_trends.py)."""
    os.environ["LLM_PROVIDER"] = "lunaroute"
    os.environ.setdefault("LLM_MODEL_LAB_STRATEGY", "glm-5.3")
    os.environ["LUNAROUTE_THINKING_BUDGET"] = "0"
    from pipeline.common import Channel, Claude
    return Claude(db, channel=Channel(key))


def propose(cli, key: str, cfg: dict, ctx: dict) -> list[dict]:
    got = cli.run("lab_strategy", build_prompt(key, cfg, ctx), schema=PROPOSE_SCHEMA, use_persona=False,
                  max_tokens=6000, retries=1)[0] or {}
    out = []
    for i, p in enumerate(got.get("topics", []) or []):
        topic = " ".join(str(p.get("topic", "")).split())[:120]
        if key == "tentongues":
            topic = topic.lower().strip(" .!?\"'")
        if len(topic) < 3:
            continue
        if key == "tentongues":
            p["hook_number"] = ""   # the chant has no number hook; the model invents one otherwise
        out.append({"topic": topic, "family": " ".join(str(p.get("family", "")).lower().split())[:40] or "other",
                    "hook": " ".join(str(p.get("hook_number", "")).split())[:80],
                    "source_title": " ".join(str(p.get("source_title", "")).split())[:120],
                    "demand": " ".join(str(p.get("demand_phrase", "")).split())[:120],
                    "season": " ".join(str(p.get("season_event", "")).split())[:120],
                    "why": " ".join(str(p.get("why", "")).split())[:200], "rank": i})
    return out


def verify_pages(titles: list[str], wiktionary: bool = False) -> dict:
    """{asked title: page url} for pages that exist and are not disambiguation pages (one request per 50)."""
    api = WIKT_API if wiktionary else WIKI_API
    host = "en.wiktionary.org" if wiktionary else "en.wikipedia.org"
    out: dict = {}
    titles = [t for t in dict.fromkeys(titles) if t]
    for i in range(0, len(titles), 50):
        chunk = titles[i:i + 50]
        try:
            r = T._get(api, {"action": "query", "format": "json", "formatversion": "2", "redirects": "1",
                             "prop": "pageprops", "titles": "|".join(chunk)}, timeout=15)
            r.raise_for_status()
            q = (r.json() or {}).get("query", {})
        except Exception as e:
            print(f"page check skipped ({type(e).__name__})", flush=True)
            continue
        hop = {}
        for x in (q.get("normalized") or []) + (q.get("redirects") or []):
            hop[x.get("from")] = x.get("to")
        pages = {p.get("title"): p for p in q.get("pages") or []}
        for t in chunk:
            final, seen = t, set()
            while final in hop and final not in seen:
                seen.add(final)
                final = hop[final]
            p = pages.get(final)
            if not p or p.get("missing") or p.get("invalid") or "disambiguation" in (p.get("pageprops") or {}):
                continue
            out[t] = f"https://{host}/wiki/" + final.replace(" ", "_")
    return out


def score(c: dict, weights: dict) -> float:
    w = weights.get(c["family"], 1.0)
    return round(w * (1 + 0.3 * bool(c.get("demand")) + 0.3 * bool(c.get("season"))) * (1 - 0.03 * c["rank"]), 3)


def select(key: str, cands: list[dict], weights: dict, losers: list[str], items: list[dict], avoid: list[str],
           per_week: int) -> tuple[list[dict], list[dict]]:
    """(kept best first, rejected with reasons). Rules, losers, duplicates and missing pages are rejected."""
    words = key == "tentongues"
    pages = {} if key in CARTOONS else verify_pages(
        [c["topic"] if words else c["source_title"] for c in cands], wiktionary=words)
    kept, rejected = [], []
    for c in cands:
        why = banned_reason(key, c["topic"]) or (banned_reason(key, c["source_title"])
                                                 if key == "islamheritage" and c["source_title"] else None)
        if not why and c["family"] in losers:
            why = "loser family"
        if not why and key not in CARTOONS:
            url = pages.get(c["topic"] if words else c["source_title"])
            if not url:
                why = "no source page"
            c["source_url"] = url
        if not why and T.is_duplicate(c["topic"], c["topic"], items + kept, avoid, words=words):
            why = "duplicate"
        if why:
            rejected.append({"topic": c["topic"], "reason": why})
            continue
        c["base"] = score(c, {})
        c["score"] = score(c, weights)
        kept.append(c)
    kept.sort(key=lambda c: -c["score"])
    return kept[:per_week], rejected


# ---------- 7. queue ----------
def item_id(key: str, topic: str) -> str:
    return "strategy:" + hashlib.sha1(f"{key}|{_norm(topic)}".encode()).hexdigest()[:12]


def to_item(key: str, c: dict, now: datetime) -> dict:
    bits = [c.get("why") or "", f"hook: {c['hook']}" if c.get("hook") else "",
            f"source: {c['source_url']}" if c.get("source_url") else "",
            f"search: {c['demand']}" if c.get("demand") else "", f"season: {c['season']}" if c.get("season") else ""]
    return {"topic": c["topic"][:140], "comment_id": item_id(key, c["topic"]), "platform": PLATFORM,
            "comment": " | ".join(b for b in bits if b)[:300], "at": now.isoformat(timespec="seconds"),
            "status": "new", "family": c["family"], "score": c["score"], "base": c["base"]}


def apply_queue(key: str, items: list[dict], new: list[dict], weights: dict, losers: list[str],
                now: datetime) -> tuple[list[dict], list[dict]]:
    """New list + dismissed items. Viewer ideas keep their place; open strategy items are re-scored by this week's
    family weights and moved to the end, best last (the engines offer the last item first)."""
    cutoff = (now - timedelta(days=STRATEGY_TTL_DAYS)).isoformat()
    dismissed = []
    out, open_strategy = [], []
    for i in items:
        i = dict(i)
        if i.get("status") == "new":
            plat = i.get("platform")
            topic = str(i.get("topic", ""))
            if key == "tentongues":   # viewer/trend words are single words already; only unsafe ones go
                why = "unsafe subject" if GENERAL_BLOCK.search(_norm(topic)) else None
            else:
                why = banned_reason(key, topic)
            if not why and plat in (PLATFORM, T.PLATFORM) and (i.get("family") or regex_family(key, topic)) in losers:
                why = "loser family"
            if why:
                i.update(status="dismissed", dismissed_by=PLATFORM, dismissed_reason=why)
                dismissed.append({"topic": topic, "platform": plat, "reason": why})
            elif plat == PLATFORM:
                if str(i.get("at", "")) < cutoff:
                    continue   # stale unused strategy idea: drop
                if i.get("base") is not None:
                    i["score"] = round(float(i["base"]) * weights.get(i.get("family"), 1.0), 3)
                open_strategy.append(i)
                continue
        out.append(i)
    have = {_norm(i.get("topic", "")) for i in out + open_strategy}
    open_strategy += [n for n in new if _norm(n["topic"]) not in have]
    open_strategy.sort(key=lambda i: float(i.get("score") or 0))
    out += open_strategy
    return T.prune(out, now), dismissed


# ---------- one channel ----------
def run_channel(db, key: str, *, now: datetime, dry_run: bool, cli=None, search_left: list | None = None) -> dict:
    cfg = T.channel_cfg(key)
    prev = (db.setting(f"strategy_{key}", {}) if db else {}) or {}
    posts = performance(db, key, now) if db else []
    labels = label_families(key, posts, dict(prev.get("post_families") or {}), cli)
    stats, median = family_stats(posts, labels, now)
    winners, losers = winners_losers(stats)
    weights = {f: s["weight"] for f, s in stats.items()}
    comp: list[dict] = []
    notes: list[str] = []
    if dry_run:
        notes.append("dry run: competitor search skipped (it books YouTube quota)")
    elif search_left and search_left[0] > 0:
        search_left[0] -= 1
        try:
            comp = competitors(db, key, now, query=cfg.get("strategy_competitor_query"))
        except Exception as e:
            notes.append(f"competitor search failed ({type(e).__name__})")
    else:
        notes.append("competitor search skipped (weekly call cap)")
    items = list((db.setting(f"topic_suggestions_{key}", []) if db else []) or [])
    avoid = used_topics(key) + ([str(p["topic"] or p["title"]) for p in posts])
    avoid += [str(i.get("topic", "")) for i in items]
    ctx = {"rules": rules_text(key), "stats": stats, "median": median, "winners": winners, "losers": losers,
           "demand": demand(key, cfg), "competitors": comp, "season": season(key, now.date()), "avoid": avoid}
    cands: list[dict] = []
    if cli is not None:
        try:
            cands = propose(cli, key, cfg, ctx)
            events = " ".join(e["event"] for e in ctx["season"])
            for c in cands:
                # the code's own family regex beats the model's label, so a topic cannot borrow a winner's weight
                c["family"] = regex_family(key, c["topic"]) or c["family"]
                # the season bonus is only for an event that is really on the calendar
                if c["season"] and not (T.content_words(c["season"]) & T.content_words(events)):
                    c["season"] = ""
        except Exception as e:
            notes.append(f"topic model failed ({type(e).__name__}); nothing new queued")
    else:
        notes.append("no model client; nothing new queued")
    per_week = _int_setting(db, "strategy_per_week", DEFAULT_PER_WEEK)
    kept, rejected = select(key, cands, weights, losers, items, avoid, per_week)
    new_items = [to_item(key, c, now) for c in kept]
    if not dry_run and db is not None:
        fresh = list(db.setting(f"topic_suggestions_{key}", []) or [])   # re-read: engage may have written
        final, dismissed = apply_queue(key, fresh, new_items, weights, losers, now)
        db.set_setting(f"topic_suggestions_{key}", final)
    else:
        _, dismissed = apply_queue(key, items, new_items, weights, losers, now)
    known = dict(prev.get("post_families") or {})
    known.update(labels)
    keep_ids = {p["id"] for p in posts}
    state = {"updated_at": now.isoformat(timespec="seconds"), "winners": winners, "losers": losers,
             "family_stats": stats, "channel_median": round(median), "posts": len(posts),
             "season": ctx["season"], "queued": [{k: i[k] for k in ("topic", "family", "score", "comment")}
                                                 for i in new_items],
             "dismissed": dismissed, "rejected": rejected[:30], "demand_top": ctx["demand"][:10],
             "competitors": comp[:8], "notes": notes,
             "post_families": {k: v for k, v in known.items() if k in keep_ids}}
    if not dry_run and db is not None:
        db.set_setting(f"strategy_{key}", state)
    return state


def _int_setting(db, name: str, default: int) -> int:
    try:
        return max(0, int(db.setting(name, default) if db else default))
    except (TypeError, ValueError):
        return default


# ---------- 8. report ----------
def report_md(results: dict, now: datetime, dry_run: bool) -> str:
    out = [f"# Weekly topic strategy, {now.date().isoformat()}" + (" (dry run: nothing written)" if dry_run else ""),
           ""]
    for key, s in results.items():
        out.append(f"## {key}")
        if s.get("error"):
            out += [f"Failed: {s['error']}", ""]
            continue
        out.append(f"{s['posts']} lab Shorts in the window; channel median {s['channel_median']} views per mature post.")
        out.append(f"Winners: {', '.join(s['winners']) or 'none'}. Losers: {', '.join(s['losers']) or 'none'}.")
        if s["family_stats"]:
            out += ["", "| family | posts | median | x channel | weight | best |", "|---|---|---|---|---|---|"]
            for f, st in s["family_stats"].items():
                out.append(f"| {f} | {st['n']} | {st['median']} | {st['ratio']} | {st['weight']} | "
                           f"{st['best']['title'][:50]} ({st['best']['views']}) |")
        if s["season"]:
            out += ["", "Season: " + "; ".join(f"{e['date']} {e['event']}" for e in s["season"])]
        if s["demand_top"]:
            out += ["", "Searched now: " + "; ".join(s["demand_top"][:6])]
        if s["competitors"]:
            out += ["", "Competitors: " + "; ".join(f"{c['title'][:60]} ({c['views']:,})" for c in s["competitors"][:5])]
        out += ["", "Queued:" if s["queued"] else "Queued: nothing"]
        out += [f"{n}. {q['topic']} [{q['family']}, score {q['score']}] {q['comment']}"
                for n, q in enumerate(s["queued"], 1)]
        if s["dismissed"]:
            out += ["", "Dismissed: " + "; ".join(f"{d['topic']} ({d['reason']})" for d in s["dismissed"])]
        if s["rejected"]:
            out += ["", "Rejected proposals: " + "; ".join(f"{r['topic']} ({r['reason']})" for r in s["rejected"][:10])]
        if s["notes"]:
            out += ["", "Notes: " + "; ".join(s["notes"])]
        out.append("")
    return "\n".join(out)


def jarvis_text(results: dict) -> str:
    lines = []
    for key, s in results.items():
        if s.get("error"):
            lines.append(f"{key}: failed")
            continue
        top = s["queued"][0]["topic"] if s["queued"] else "nothing new"
        bits = [f"+{len(s['queued'])}"]
        if s["winners"]:
            bits.append("up: " + ", ".join(s["winners"][:2]))
        if s["losers"]:
            bits.append("down: " + ", ".join(s["losers"][:2]))
        lines.append(f"{key}: {'; '.join(bits)}. Top: {top}")
    return "\n".join(lines)


def run(db, channels: list[str], *, dry_run: bool, use_llm: bool = True, now: datetime | None = None,
        cli_factory=None) -> dict:
    now = now or datetime.now(timezone.utc)
    search_left = [_int_setting(db, "strategy_search_calls_per_week", DEFAULT_SEARCH_CALLS)]
    results = {}
    for key in channels:
        cli = None
        if use_llm:
            try:
                cli = (cli_factory or lunaroute_client)(key, None if dry_run else db)   # dry run: no cost rows
            except Exception as e:
                print(f"{key}: model client unavailable ({type(e).__name__})", flush=True)
        try:
            results[key] = run_channel(db, key, now=now, dry_run=dry_run, cli=cli, search_left=search_left)
        except Exception as e:   # one channel never stops the others
            print(f"::warning::{key}: strategy failed ({type(e).__name__}: {str(e)[:200]})", flush=True)
            results[key] = {"error": type(e).__name__}
    return results


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--channel", default="")
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--no-llm", action="store_true")
    r.add_argument("--report", default="out/strategy", help="folder for report.md and results.json")
    a = ap.parse_args(argv)
    db = None
    try:
        from pipeline.db import DB
        db = DB()
    except Exception as e:
        if not a.dry_run:
            raise
        print(f"db unavailable ({type(e).__name__}); dry run without data", flush=True)
    if not a.dry_run and (db is None or db.setting("lab_strategy_enabled", False) is not True):
        print("lab_strategy_enabled is not true: nothing to do", flush=True)
        return 0
    if not a.dry_run and db.setting("lab_paused", False) is True:
        print("lab_paused is true: nothing to do", flush=True)
        return 0
    channels = [a.channel] if a.channel else CHANNELS
    now = datetime.now(timezone.utc)
    results = run(db, channels, dry_run=a.dry_run, use_llm=not a.no_llm, now=now)
    md = report_md(results, now, a.dry_run)
    out = Path(a.report)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.md").write_text(md)
    (out / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False, default=str))
    print(md, flush=True)
    print(f"requests used: {T._requests}", flush=True)
    if not a.dry_run:
        from pipeline.publish import jarvis
        week = now.strftime("%G-W%V")
        jarvis.report(f"strategy-{week}", "Weekly topic strategy", jarvis_text(results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
