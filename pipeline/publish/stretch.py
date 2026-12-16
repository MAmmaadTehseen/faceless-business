"""Stretch keywords for daily (lab) Shorts: real, bigger search phrases that are honestly connected to the video.

Owner 2026-12-16: "stretch keywords", built after the reach research (docs/keyword-research.md). Example: a fridge
Short also targets "how does an air conditioner work" (same physics, far more searches). Every phrase must be
(a) typed by real people (it comes back from YouTube autocomplete) and (b) really explained by or connected to the
video, so no platform treats it as misleading metadata.

build(channel_key, d, cli) -> dict | None, one free LunaRoute call plus a few autocomplete requests:
  main      the searched phrase for this exact topic
  stretch   up to 3 {phrase, link}: adjacent searches and the true one-line connection
  yt_tags   YouTube tags (<= 15, <= 450 characters)
  yt_line   first line of the YouTube description
  ig_line   first line of the Instagram caption (Instagram ranks caption keywords more than hashtags)
  fb_question  the question line of the Facebook caption
None when anything fails: the caller keeps its normal metadata. Gated by setting `stretch_keywords_enabled`
(JSON true; default false). The Short itself (title, video, facts) is never changed here.

Sample without posting: python -m pipeline.publish.stretch --sample 3   (recent lab Shorts, prints results only)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
import lab_trends as lt  # noqa: E402  (autocomplete, junk/Islam filters, LunaRoute client)

MAX_TAGS = 15
MAX_TAG_CHARS = 450          # YouTube's limit is 500 for all tags together
MAX_STRETCH = 3
DIGITS = re.compile(r"\d[\d,.]*")

SCHEMA = {"type": "object", "required": ["main", "stretch", "tags", "yt_line", "ig_line", "fb_question"], "properties": {
    "main": {"type": "string"},
    "stretch": {"type": "array", "items": {"type": "object", "required": ["phrase", "link"], "properties": {
        "phrase": {"type": "string"}, "link": {"type": "string"}}}},
    "tags": {"type": "array", "items": {"type": "string"}},
    "yt_line": {"type": "string"}, "ig_line": {"type": "string"}, "fb_question": {"type": "string"}}}


def enabled(db) -> bool:
    try:
        return db.setting("stretch_keywords_enabled", False) is True
    except Exception:
        return False


def _words(s: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9']+", s.lower())]


def seeds(d: dict) -> list[str]:
    """Autocomplete prefixes from the Short's own subject."""
    title = lt._norm(re.sub(r"#\w+", "", d.get("title") or ""))
    topic = lt._norm(d.get("word") or d.get("topic") or "")
    out = []
    for s in (" ".join(_words(title)[:3]), " ".join(_words(title)[:5]), topic,
              (f"how to say {topic} in" if d.get("word") else "")):
        s = s.strip()
        if len(s) >= 4 and s not in out:
            out.append(s)
    return out[:4]


def is_searched(phrase: str, pool: list[str]) -> bool:
    """True when people really type this: it is in the autocomplete results we hold, or autocomplete returns it
    (or something very close) for its own first words."""
    p = lt._norm(phrase).rstrip("?")
    if any(lt.similar(p, c, 0.8) for c in pool):
        return True
    w = _words(p)
    if len(w) < 2:
        return False
    for n in (3, 2):
        got = lt.autocomplete(" ".join(w[:n]))
        pool.extend(got)
        if any(lt.similar(p, c, 0.8) for c in got):
            return True
    return False


# Words that make two searches look alike without being about the same thing ("how HIGH does a dome rise" vs
# "how HIGH does a balloon fly"). A stretch phrase must share a word outside this list with the Short itself.
GENERIC = {"high", "work", "works", "first", "many", "much", "long", "big", "bigger", "biggest", "large", "largest",
           "small", "smallest", "fast", "fastest", "old", "oldest", "new", "world", "people", "made", "make", "way",
           "thing", "things", "history", "fact", "facts", "explained", "year", "years", "time", "inside", "rise",
           "fly", "far", "deep", "best", "top", "real", "really", "happen", "happens", "mean", "means", "word",
           "say", "called", "invented", "day", "days", "per", "night", "week", "month", "today", "now", "right", "invent", "start", "started", "begin", "began", "come", "from", "guess",
           "can", "you", "your", "does", "doe", "did", "get", "use", "used", "keep", "know", "why", "how", "what"}


def key_words(text: str) -> set[str]:
    return {w for w in lt.content_words(text) if w not in GENERIC and not w.isdigit()}


def connected(phrase: str, said: str) -> bool:
    """The phrase names something the Short itself talks about (not only a shared generic word)."""
    return bool(key_words(phrase) & key_words(said))


def _line(s: str, n: int) -> str:
    """A whole sentence or nothing: never cut mid-word."""
    s = _clean(s, 400)
    if len(s) <= n:
        return s
    cut = max(s.rfind(c, 0, n + 1) for c in ".?!")
    return s[:cut + 1] if cut >= 20 else ""


def _no_new_numbers(text: str, source: str) -> bool:
    """A metadata line may not bring a number the Short does not say (no invented facts)."""
    have = {x.replace(",", "") for x in DIGITS.findall(source)}
    return all(x.replace(",", "").rstrip(".") in have for x in DIGITS.findall(text))


def _clean(s: str, n: int) -> str:
    s = " ".join(str(s or "").replace("#", "").replace("<", "").replace(">", "").split())
    return s[:n].rstrip()


CHECK_SCHEMA = {"type": "object", "required": ["answers"], "properties": {"answers": {"type": "array", "items": {
    "type": "object", "required": ["index", "answer"], "properties": {"index": {"type": "integer"},
                                                                     "answer": {"type": "string"}}}}}}
NONE = re.compile(r"^\W*(none|no|n/?a|not (answered|covered|mentioned)|unknown|nothing)\b", re.I)


def verify(cli, d: dict, phrases: list[str]) -> set[str]:
    """For each phrase the model must quote the answer THIS Short gives to that search, or write "none". A yes/no
    question was too easy to wave through ('how many flights per day in the world' for a Mars helicopter Short).
    Any failure = nothing vouched for."""
    listing = "\n".join(f"{i}. {p}" for i, p in enumerate(phrases))
    prompt = (f"Short title: {d.get('title')}\nWhat it says: {str(d.get('script') or d.get('description') or '')[:1500]}"
              f"\n\nSearch phrases:\n{listing}\n\nFor each phrase, give the answer to that search that THIS Short "
              "itself states, in a few words taken from what it says. If the Short does not answer that exact search "
              "(different subject, a shared word only, a vague comparison, or the same word meaning something else, "
              "e.g. airline flights vs a helicopter's flights), answer \"none\". When unsure, \"none\".")
    try:
        got = cli.run("lab_stretch_check", prompt, schema=CHECK_SCHEMA, use_persona=False, max_tokens=800,
                      retries=1)[0] or {}
    except Exception as e:
        print(f"stretch: check failed ({type(e).__name__}); unsure phrases dropped", flush=True)
        return set()
    said = " ".join(str(x) for x in (d.get("title"), d.get("script"), d.get("description")) if x)
    out = set()
    for a in got.get("answers") or []:
        try:
            i, ans = int(a.get("index")), " ".join(str(a.get("answer") or "").split())
        except (TypeError, ValueError):
            continue
        # the quoted answer must be real words from the Short, not the model's own knowledge
        if (0 <= i < len(phrases) and len(ans) > 2 and not NONE.match(ans) and key_words(ans) & key_words(said)
                and _no_new_numbers(ans, said)):
            out.add(phrases[i])
    return out


def build(key: str, d: dict, cli, cfg: dict | None = None) -> dict | None:
    cfg = cfg or lt.channel_cfg(key)
    pool: list[str] = []
    for s in seeds(d):
        pool.extend(lt.autocomplete(s))
    pool = [p for p in dict.fromkeys(pool) if not lt.is_junk(p) and lt.allowed(key, p)][:40]
    said = " ".join(str(x) for x in (d.get("title"), d.get("script"), d.get("description"), d.get("word"),
                                     json.dumps(d.get("facts") or "", ensure_ascii=False)) if x)
    listing = "\n".join(f"- {p}" for p in pool) or "(none)"
    prompt = (
        f"{lt._channel_brief(key, cfg)}\n\nA Short is about to be posted.\nTitle: {d.get('title')}\n"
        f"What it says: {str(d.get('script') or d.get('description') or d.get('word') or '')[:1500]}\n\n"
        f"Real YouTube search phrases near this topic:\n{listing}\n\n"
        "Choose search keywords for it.\n"
        "main: the phrase people type for exactly this topic (prefer one from the list).\n"
        f"stretch: up to {MAX_STRETCH} BIGGER, popular searches that this Short genuinely answers or is directly "
        "connected to (same mechanism, same object, same event, the same word in another language...), each with "
        "link = one true sentence saying how it connects. Common short search phrases only (2-8 words), e.g. a fridge "
        "Short -> 'how does an air conditioner work' (link: both move heat with the same refrigerant cycle). Never a "
        "phrase the video does not relate to, never celebrities, brands, news or other creators. Sharing one word is "
        "NOT a connection: a dome Short -> 'how high does a helium balloon fly' is wrong (only 'high' is shared). If "
        "nothing bigger is truly connected, return an empty stretch list.\n"
        "tags: up to 12 YouTube tags: the main phrase, the stretch phrases, and plain subject words.\n"
        "yt_line: one sentence (max 120 chars) for the top of the YouTube description that naturally contains the main "
        "phrase and one stretch phrase.\n"
        "ig_line: one sentence (max 110 chars) to open the Instagram caption, using the main phrase as people type it.\n"
        "fb_question: one short question (max 100 chars) for Facebook viewers built on a stretch phrase.\n"
        "Lines must not state any fact or number the Short does not say. No hashtags, no emojis.")
    try:
        got = cli.run("lab_stretch", prompt, schema=SCHEMA, use_persona=False, max_tokens=2500, retries=1)[0] or {}
    except Exception as e:
        print(f"stretch: model failed ({type(e).__name__}); normal metadata", flush=True)
        return None
    subject = d.get("word") or ""          # Ten Tongues: every phrase must carry the word itself
    def about(ph: str) -> bool:
        return (subject.lower() in ph.lower()) if subject else connected(ph, said)

    word_re = re.compile(rf"\bsay {re.escape(subject.lower())}\b|^{re.escape(subject.lower())}$") if subject else None

    def close(ph: str) -> bool:
        """A long phrase must share two key words with the Short ('how many flights' alone is airline traffic,
        not a Mars helicopter); Ten Tongues phrases must carry the word."""
        return bool(word_re.search(ph.lower())) if subject else len(key_words(ph) & key_words(said)) >= 2

    main = _clean(got.get("main"), 80).lower()
    if not main or not lt.allowed(key, main) or not close(main) or not is_searched(main, pool):
        # fall back to the closest real search that is about this Short, else the plain title
        near = [p for p in pool if close(p) and lt.similar(p, lt._norm(d.get("title") or ""), 0.5)]
        main = near[0] if near else lt._norm(re.sub(r"#\w+", "", d.get("title") or ""))
    if not main or not lt.allowed(key, main):
        return None
    stretch, dropped = [], []
    raw = [(_clean(s.get("phrase"), 80).lower(), _clean(s.get("link"), 160)) for s in got.get("stretch") or []]
    raw = [(ph, link) for ph, link in raw if ph and link and not lt.similar(ph, main, 0.8)]
    # No shared key word (fridge -> air conditioner): a strict second question decides, else dropped.
    # Every stretch phrase (except Ten Tongues' "say <word>") must get a quoted answer from the Short itself.
    unsure = [ph for ph, _ in raw if not subject]
    vouched = verify(cli, d, unsure) if unsure else set()
    for ph, link in raw:
        why = ("blocked" if lt.is_junk(ph) or not lt.allowed(key, ph) else
               "not about this Short" if not ((subject and close(ph)) or (ph in vouched and about(ph))) else
               "nobody searches it" if not is_searched(ph, pool) else "")
        if why:
            print(f"stretch: dropped {ph!r} ({why})", flush=True)
            dropped.append(ph)
            continue
        if len(stretch) < MAX_STRETCH:
            stretch.append({"phrase": ph, "link": link})
    bad = set().union(*(key_words(p) - key_words(said) for p in dropped)) if dropped else set()
    tags, total = [], 0
    for t in [main] + [s["phrase"] for s in stretch] + [_clean(x, 60).lower() for x in got.get("tags") or []]:
        kept = t == main or t in {x["phrase"] for x in stretch}
        if (not t or t in tags or not lt.allowed(key, t) or re.fullmatch(r"[\d\s]+s?", t) or key_words(t) & bad
                or not _no_new_numbers(t, said) or (not kept and len(t.split()) >= 3 and not close(t))
                or total + len(t) + 1 > MAX_TAG_CHARS):
            continue
        tags.append(t)
        total += len(t) + 1
        if len(tags) >= MAX_TAGS:
            break
    lines = {k: _line(got.get(k), n) for k, n in (("yt_line", 120), ("ig_line", 110), ("fb_question", 100))}
    for k, v in list(lines.items()):
        if not v or not _no_new_numbers(v, said) or not lt.allowed(key, v) or key_words(v) & bad:
            lines[k] = ""
    return {"main": main, "stretch": stretch, "yt_tags": tags, **lines}


def _recent(db, n: int) -> list[tuple[str, dict]]:
    """Recent public lab Shorts, one per channel, as (channel, data-like dict)."""
    rows = db.select("content", {"kind": "short"}, order="created_at", desc=True, limit=200,
                     like={"id": "%-lab-%"}, cols="id,channel,title,script,description,topic")
    out, seen = [], set()
    for r in rows:
        if r["channel"] in seen or r["channel"] in lt.WORDLESS:
            continue
        seen.add(r["channel"])
        d = {"title": r.get("title"), "script": r.get("script"), "description": r.get("description")}
        if r["channel"] == "tentongues":
            d["word"] = r.get("topic")
        out.append((r["channel"], d))
        if len(out) >= n:
            break
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, default=3)
    a = ap.parse_args()
    from pipeline.db import DB
    db = DB()
    for key, d in _recent(db, a.sample):
        cli = lt.lunaroute_client(key, db)
        r = build(key, d, cli)
        print(f"\n===== {key}: {d['title']}")
        print(json.dumps(r, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
