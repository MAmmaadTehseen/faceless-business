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


def _no_new_numbers(text: str, source: str) -> bool:
    """A metadata line may not bring a number the Short does not say (no invented facts)."""
    have = {x.replace(",", "") for x in DIGITS.findall(source)}
    return all(x.replace(",", "").rstrip(".") in have for x in DIGITS.findall(text))


def _clean(s: str, n: int) -> str:
    s = " ".join(str(s or "").replace("#", "").replace("<", "").replace(">", "").split())
    return s[:n].rstrip()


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
        "phrase the video does not relate to, never celebrities, brands, news or other creators.\n"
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
    main = _clean(got.get("main"), 80)
    if not main or not lt.allowed(key, main):
        return None
    stretch = []
    for s in got.get("stretch") or []:
        ph, link = _clean(s.get("phrase"), 80).lower(), _clean(s.get("link"), 160)
        if not ph or not link or lt.is_junk(ph) or not lt.allowed(key, ph) or lt.similar(ph, main.lower(), 0.8):
            continue
        if not is_searched(ph, pool):
            print(f"stretch: dropped {ph!r} (nobody searches it)", flush=True)
            continue
        stretch.append({"phrase": ph, "link": link})
        if len(stretch) >= MAX_STRETCH:
            break
    tags, total = [], 0
    for t in [main.lower()] + [s["phrase"] for s in stretch] + [_clean(x, 60).lower() for x in got.get("tags") or []]:
        if not t or t in tags or not lt.allowed(key, t) or total + len(t) + 1 > MAX_TAG_CHARS:
            continue
        tags.append(t)
        total += len(t) + 1
        if len(tags) >= MAX_TAGS:
            break
    lines = {k: _clean(got.get(k), n) for k, n in (("yt_line", 120), ("ig_line", 110), ("fb_question", 100))}
    for k, v in list(lines.items()):
        if not v or not _no_new_numbers(v, said) or not lt.allowed(key, v):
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
