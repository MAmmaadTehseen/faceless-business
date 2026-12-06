"""Plainsight Media articles for the daily lab Shorts (all seven daily channels).

One article per posted Short, built ONLY from that Short's checked facts and their sources.
Written by the free LunaRoute GLM model (never Claude), validated locally, one repair call.
Code (not the model) adds the video embed, the source list and the channel links.

    python -m pipeline.lab_articles [--limit 6] [--content-id ID] [--dry-run]
    python -m pipeline.lab_articles --backfill-inputs DIR   # attach facts from daily-* artifacts (fetched if DIR is empty)

Inputs live in content.qa_notes.lab.article_input. Each run attaches missing ones from the Short's
daily-shorts artifact (3-day retention; only the small JSON entries are read with HTTP range requests),
matched by title; older Ten Tongues Shorts fall back to the translations in their description. After saving, the Short's YouTube description gets one
"Read the article" link (setting lab_article_links_enabled, default true; quota reserved first).
Kill switch for writing: setting lab_articles_enabled = false.
"""
from __future__ import annotations

import argparse
import inspect
import io
import json
import os
import re
import tempfile
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

from .common import Channel, Claude, log, now_iso, slugify
from .db import DB
from .script import BANNED_TITLE

SITE = "https://hub.ammaad.online"
MIN_WORDS, MAX_WORDS = 300, 500
MAX_ATTEMPTS = 3
STEP = "lab_article"

ISLAM_RULES = (
    "Islam Heritage rules: respectful, factual, history and manners only. No religious rulings or advice "
    "(never say something is halal, haram, permitted, forbidden, obligatory or recommended), no sects or "
    "schools compared, no politics or current conflicts, never describe the appearance of any prophet or "
    "companion. Quote the Quran only if a verse is in the facts, with its reference. For religious "
    "questions the reader should ask a qualified local scholar.")
ISLAM_BANNED = re.compile(
    r"\b(fatwa|ruling|halal|haram|permissible|impermissible|forbidden|obligatory|makruh|mustahab|"
    r"sunni|shia|shi'a|shiite|salafi|wahhabi|deobandi|barelvi|sect|sects|sectarian|israel|palestin\w*|"
    r"zionis\w*|politic\w*|jihad\w*|you must|you should)\b", re.I)
AI_PHRASES = re.compile(
    r"\b(delve|tapestry|in today's world|in conclusion|fascinating journey|let's dive|dive into|"
    r"unlock the secrets|game[- ]changer|testament to|rich history of)\b", re.I)

SCHEMA = {"type": "object", "additionalProperties": False,
          "required": ["title", "slug", "meta_description", "excerpt", "intro", "sections", "closing"],
          "properties": {
              "title": {"type": "string"}, "slug": {"type": "string"},
              "meta_description": {"type": "string"}, "excerpt": {"type": "string"},
              "intro": {"type": "string"},
              "sections": {"type": "array", "items": {
                  "type": "object", "additionalProperties": False, "required": ["heading", "body"],
                  "properties": {"heading": {"type": "string"}, "body": {"type": "string"}}}},
              "closing": {"type": "string"}}}


# ---------------------------------------------------------------- inputs

def input_from_data(d: dict, style: str) -> dict:
    """Compact article input from a lab data file (lab/explain/<id>.json or lab/chant/<id>.json)."""
    if style == "chant":
        word = d.get("word") or d.get("id") or ""
        facts = [{"claim": f"{L['name']}: {L['native']}" + (f" (pronounced roughly {L['guide']})" if L.get("guide") else ""),
                  "source_name": f"Wiktionary: {word}", "source_url": f"https://en.wiktionary.org/wiki/{word}"}
                 for L in d.get("languages", []) if L.get("name") and L.get("native")]
        desc = (d.get("description") or "").split("\n")[0]   # drop the voice licence credit lines
        return {"style": "chant", "word": word, "title": d.get("title", ""), "description": desc,
                "facts": facts, "narration": []}
    facts = [{k: f[k] for k in ("claim", "source_name", "source_url") if f.get(k)} for f in d.get("facts", [])]
    q = d.get("quran")
    if isinstance(q, dict) and q.get("ref"):
        text = q.get("text") or q.get("translation") or q.get("en") or ""
        if text:
            ref = q["ref"]
            facts.append({"claim": f"{ref}: {text}", "source_name": ref,
                          "source_url": "https://quran.com/" + ref.split()[-1].replace(":", "/")})
    say = [b.get("say", "") for b in d.get("beats", []) if isinstance(b, dict) and b.get("say")]
    return {"style": "explain", "topic": d.get("topic", ""), "title": d.get("title", ""),
            "description": (d.get("description") or "").split("\n\nSources:")[0], "facts": facts, "narration": say}


LANGS = ("Spanish|French|Italian|Hindi|Japanese|German|Arabic|Mandarin|Chinese|Russian|Portuguese|Urdu|"
         "Turkish|Bengali|Korean|Indonesian|Swahili")


def chant_input_from_description(row: dict) -> dict | None:
    """Ten Tongues fallback when the data file is gone: 'Spanish luna (LOO-na)' or 'Spanish: sol (SOHL)'."""
    first = (row.get("description") or "").split("\n")[0]
    pairs = re.findall(rf"\b({LANGS}):?\s+([^\s,(]+?)[.,]?(?:\s*\(([^)]+)\))?(?=[\s,.]|$)", first)
    word = (row.get("topic") or row.get("script") or "").strip()
    if len(pairs) < 3 or not word:
        return None
    langs = [{"name": n, "native": w.strip(), "guide": g.strip()} for n, w, g in pairs if w.lower() != "and"]
    inp = input_from_data({"word": word, "title": row.get("title", ""), "description": first, "languages": langs}, "chant")
    return inp


def article_input(row: dict) -> dict | None:
    notes = row.get("qa_notes")
    if isinstance(notes, str):
        try:
            notes = json.loads(notes)
        except ValueError:
            return None
    got = ((notes or {}).get("lab") or {}).get("article_input")
    return got if isinstance(got, dict) and got.get("facts") else None


def attach_input(db: DB, row: dict, inp: dict) -> None:
    notes = row.get("qa_notes")
    if isinstance(notes, str):
        try:
            notes = json.loads(notes)
        except ValueError:
            notes = {}
    notes = dict(notes or {})
    notes["lab"] = {**(notes.get("lab") or {}), "article_input": inp}
    db.update("content", {"id": row["id"]}, {"qa_notes": json.dumps(notes, ensure_ascii=False)})


# ---------------------------------------------------------------- prompt + validation

def build_prompt(ch: Channel, inp: dict) -> str:
    facts = "\n".join(f"{i + 1}. {f['claim']} [source: {f['source_name']} | {f['source_url']}]"
                      for i, f in enumerate(inp["facts"]))
    narration = " ".join(inp.get("narration") or [])
    if inp.get("style") == "chant":
        task = (f"Write a short learner's article about how to say the English word \"{inp['word']}\" in the languages "
                "below: each translation, how to say it using the pronunciation guide, and simple practice tips "
                "(say it aloud, chant along with the Short, loop it). Do NOT write about where the word comes from "
                "(no etymology), its history, grammar, gender or other meanings, and link no website except the "
                "Wiktionary URL listed.")
    else:
        task = (f"Write a short explainer article that expands this YouTube Short: \"{inp['title']}\". "
                f"Topic: {inp.get('topic') or inp['title']}.")
    extra = ISLAM_RULES + "\n" if ch.key == "islamheritage" else ""
    return f"""You write for Plainsight Media, the blog of the channel {ch.name} ({ch.cfg.get('tagline', '')}).
{task}

CHECKED FACTS (the ONLY facts you may state; every number, date, name and claim must come from them):
{facts}
{('Narration of the Short (built from the same facts): ' + narration) if narration else ''}
{('Short description: ' + inp['description']) if inp.get('description') else ''}

Rules:
- {MIN_WORDS + 40}-{MAX_WORDS - 40} words in total across intro, sections and closing.
- No new facts, numbers, dates, names, quotes or sources. You may explain, compare and give context in plain words, but never add a claim the facts do not support. Use only digits that appear in the facts.
- Cite as you go: link at least two different facts to their sources inline as Markdown links, e.g. [Britannica](URL), using ONLY the URLs listed above.
- Plain, warm, specific English for a curious 14-year-old. Short paragraphs. No em or en dashes. No filler openers, no "in conclusion", no hype, no questions to the reader except at most one.
- No medical, legal, financial or religious advice.
{extra}- title: under 70 characters, specific, no clickbait, not a question copy of the video title.
- slug: 3-7 lowercase words joined by hyphens.
- meta_description: under 155 characters, plain summary.
- excerpt: one sentence under 160 characters.
- intro: one paragraph, 50-90 words. Do not start with "Did you know".
- sections: 2-4 sections, each a Title Case heading (no question marks needed) and a body of 1-3 paragraphs.
- closing: one short paragraph (30-60 words) that sums up what the reader now knows. No call to subscribe (we add that).
Return JSON only."""


def prose(art: dict) -> str:
    return "\n\n".join([art.get("intro", "")] + [s.get("body", "") for s in art.get("sections", [])] + [art.get("closing", "")])


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def fix_dashes(art: dict) -> dict:
    def fix(v):
        if isinstance(v, str):
            v = re.sub(r"\s*[—–]\s*(?=\d)", "-", v)
            return re.sub(r"\s*[—–]\s*", ", ", v)
        if isinstance(v, list):
            return [fix(x) for x in v]
        if isinstance(v, dict):
            return {k: fix(x) for k, x in v.items()}
        return v
    return fix(art)


def validation_errors(art: dict, inp: dict, channel_key: str) -> list[str]:
    errs = []
    text = prose(art)
    words = len(re.sub(r"\]\([^)]*\)", "]", text).split())
    if not MIN_WORDS <= words <= MAX_WORDS:
        errs.append(f"total words {words}; write {MIN_WORDS}-{MAX_WORDS}")
    if not 2 <= len(art.get("sections", [])) <= 4:
        errs.append("use 2-4 sections")
    if any(not s.get("heading", "").strip() or not s.get("body", "").strip() for s in art.get("sections", [])):
        errs.append("every section needs a heading and a body")
    allowed_urls = {f["source_url"] for f in inp["facts"]}
    urls = re.findall(r"\]\((https?://[^)\s]+)\)", text) + re.findall(r"(?<!\()https?://[^\s)\]]+", text)
    bad = sorted({u for u in urls if u not in allowed_urls})
    if bad:
        errs.append(f"links not in the fact sources (use only the listed URLs): {bad[:3]}")
    if len({u for u in re.findall(r"\]\((https?://[^)\s]+)\)", text) if u in allowed_urls}) < min(2, len(allowed_urls)):
        errs.append("link at least two different listed sources inline")
    known = _numbers(" ".join(f["claim"] for f in inp["facts"]) + " " + inp.get("title", "") + " "
                     + " ".join(inp.get("narration") or []) + " " + inp.get("description", ""))
    known |= {str(n) for n in range(0, 11)}
    all_text = " ".join([art.get("title", ""), art.get("meta_description", ""), art.get("excerpt", ""),
                         re.sub(r"\]\([^)]*\)", "]", text)] + [s.get("heading", "") for s in art.get("sections", [])])
    unknown = sorted(_numbers(all_text) - known)
    if unknown:
        errs.append(f"numbers not in the checked facts: {unknown[:6]}; remove them or use the facts' numbers")
    if len(art.get("title", "")) > 70 or not art.get("title", "").strip():
        errs.append("title must be 1-70 characters")
    if BANNED_TITLE.search(art.get("title", "")):
        errs.append("title makes a banned claim")
    if len(art.get("meta_description", "")) > 160 or not art.get("meta_description", "").strip():
        errs.append("meta_description must be 1-160 characters")
    if len(art.get("excerpt", "")) > 200 or not art.get("excerpt", "").strip():
        errs.append("excerpt must be one sentence under 160 characters")
    if re.search(r"[–—]", json.dumps(art, ensure_ascii=False)):
        errs.append("remove em/en dashes")
    if AI_PHRASES.search(all_text):
        errs.append(f"remove stock phrase: {AI_PHRASES.search(all_text).group(0)!r}")
    if re.match(r"\s*did you know", art.get("intro", ""), re.I):
        errs.append("do not open with 'Did you know'")
    if channel_key == "islamheritage":
        allowed_words = " ".join(f["claim"] for f in inp["facts"])
        hits = sorted({m.group(0).lower() for m in ISLAM_BANNED.finditer(all_text)
                       if not re.search(r"\b" + re.escape(m.group(0)) + r"\b", allowed_words, re.I)})
        if hits:
            errs.append(f"Islam Heritage rules: remove {hits[:5]} (no rulings, sects, politics or advice)")
    return errs


# ---------------------------------------------------------------- model

def lunaroute_client(db: DB, ch: Channel) -> Claude:
    # Articles always use the free gateway; never fall back to the paid Claude API.
    os.environ["LLM_PROVIDER"] = "lunaroute"
    os.environ.setdefault("LLM_MODEL_LAB_ARTICLE", "glm-5.3")
    # GLM thinks to max_tokens on schema prompts; 0 turns thinking off (older Claude.run has no `thinking`).
    os.environ["LUNAROUTE_THINKING_BUDGET"] = "0"
    return Claude(db, channel=ch)


def _call(cli, prompt: str, content_id: str) -> dict:
    kw = dict(schema=SCHEMA, use_persona=False, max_tokens=6000, content_id=content_id, retries=1)
    try:
        if "thinking" in inspect.signature(cli.run).parameters:
            kw["thinking"] = {"type": "disabled"}
    except (TypeError, ValueError):
        pass
    return cli.run(STEP, prompt, **kw)[0]


def generate(cli, ch: Channel, inp: dict, content_id: str) -> tuple[dict | None, list[str]]:
    prompt = build_prompt(ch, inp)
    art = _call(cli, prompt, content_id)
    art = fix_dashes(art)
    errs = validation_errors(art, inp, ch.key)
    if not errs:
        return art, []
    log.info("lab article %s: repairing (%s)", content_id, "; ".join(errs))
    fixed = _call(cli, prompt + "\n\nYour draft:\n" + json.dumps(art, ensure_ascii=False)
                  + "\n\nFix ALL of these problems and return the whole corrected JSON:\n- " + "\n- ".join(errs),
                  content_id)
    fixed = fix_dashes(fixed)
    errs = validation_errors(fixed, inp, ch.key)
    return (None if errs else fixed), errs


# ---------------------------------------------------------------- assembly + save

def sources_md(inp: dict) -> str:
    seen, lines = set(), []
    for f in inp["facts"]:
        if f["source_url"] in seen:
            continue
        seen.add(f["source_url"])
        lines.append(f"- [{f['source_name']}]({f['source_url']})")
    return "## Sources\n\n" + "\n".join(lines)


def assemble(art: dict, inp: dict, ch: Channel) -> str:
    yt = ch.cfg.get("youtube_url") or f"https://www.youtube.com/@{ch.handle}"
    note = ("\n\nThis article is general information about history and culture, not a religious ruling. "
            "For religious questions, please ask a qualified local scholar." if ch.key == "islamheritage" else "")
    parts = [art["intro"].strip(), "{{YOUTUBE}}"]
    parts += [f"## {s['heading'].strip().rstrip('?:.')}\n\n{s['body'].strip()}" for s in art["sections"]]
    parts += [art["closing"].strip() + note, sources_md(inp),
              f"This article expands a Short from [{ch.name}]({yt}?sub_confirmation=1). Watch it above, and "
              f"subscribe for a new one every day. More stories: [{ch.name} on Plainsight](/c/{ch.key})."]
    return "\n\n".join(parts)


def unique_slug(db: DB, raw: str, title: str) -> str:
    base = slugify(raw or title, max_len=60).strip("-") or slugify(title, max_len=60).strip("-") or "story"
    base = base[:60].strip("-")
    slug, n = base, 2
    while db.one("articles", {"slug": slug}):
        tail = f"-{n}"
        slug = base[:60 - len(tail)].rstrip("-") + tail
        n += 1
    return slug


def save(db: DB, row: dict, ch: Channel, art: dict, inp: dict, youtube_id: str) -> dict:
    excerpt = art["excerpt"].strip()
    record = {
        "id": row["id"], "content_id": row["id"], "channel": ch.key,
        "slug": unique_slug(db, art.get("slug", ""), art["title"]), "title": art["title"].strip(),
        "excerpt": excerpt, "summary_for_og": excerpt[:160], "body_md": assemble(art, inp, ch),
        "meta_title": art["title"].strip()[:65], "meta_description": art["meta_description"].strip()[:160],
        "primary_keyword": None, "faqs": None, "entities": [], "quick_answer": None, "takeaways": None,
        "thumbnail_path": None, "youtube_id": youtube_id, "published_at": now_iso(), "updated_at": now_iso(),
    }
    return db.upsert("articles", record, on="id")


# ---------------------------------------------------------------- YouTube description link

def add_youtube_link(db: DB, content_id: str) -> str:
    """Append the article link to the Short's YouTube description once. Returns what happened."""
    try:
        if db.setting("lab_article_links_enabled", True) is not True:
            return "disabled"
        article = db.one("articles", {"id": content_id})
        pub = db.one("publications", {"content_id": content_id, "platform": "youtube"}) or {}
        vid = pub.get("platform_id")
        if not article or not article.get("slug") or not vid:
            return "missing"
        if db.setting("yt_article_link_" + vid, False) is True:
            return "done"
        from .publish import youtube
        from .publish.quota import reserve
        url = f"{SITE}/a/{article['slug']}"
        youtube.use_channel(Channel(article["channel"]))
        if not reserve(db, 1):
            return "quota"
        items = youtube.yt().videos().list(part="snippet", id=vid).execute().get("items") or []
        if not items:
            return "missing"
        snippet = items[0]["snippet"]
        desc = snippet.get("description", "")
        if url not in desc:
            new = desc.rstrip() + "\n\nRead the article: " + url
            if len(new.encode("utf-8")) > 4900:
                return "too_long"
            if not reserve(db, 50):
                return "quota"
            body = {k: v for k, v in snippet.items() if k in (
                "title", "categoryId", "tags", "defaultLanguage", "defaultAudioLanguage")}
            body["description"] = new
            # Only writable snippet fields; status (privacy) is never sent.
            youtube.yt().videos().update(part="snippet", body={"id": vid, "snippet": body}).execute()
        db.set_setting("yt_article_link_" + vid, True)
        return "linked"
    except Exception as exc:
        log.warning("lab article link skipped for %s (%s: %s)", content_id, type(exc).__name__, str(exc)[:160])
        return "error"


# ---------------------------------------------------------------- runner

def candidates(db: DB, since_days: int = 30) -> list[dict]:
    since = (datetime.now(timezone.utc) - timedelta(days=since_days)).isoformat()
    rows = db.select("content", {"kind": "short", "status": "published"}, gte={"created_at": since}, order="created_at")
    return [r for r in rows if "-lab-" in r["id"]]


def live_youtube(db: DB, content_id: str) -> str | None:
    pub = db.one("publications", {"content_id": content_id, "platform": "youtube"}) or {}
    if pub.get("status") == "live" and pub.get("privacy") == "public" and pub.get("platform_id"):
        return pub["platform_id"]
    return None


def write_one(db: DB, row: dict, *, dry_run: bool = False, cli=None) -> str:
    inp = article_input(row)
    if not inp:
        return "no_input"
    vid = live_youtube(db, row["id"])
    if not vid:
        return "not_public"
    ch = Channel(row["channel"])
    cli = cli or lunaroute_client(db, ch)
    art, errs = generate(cli, ch, inp, row["id"])
    if not art:
        log.warning("lab article %s failed validation after repair: %s", row["id"], "; ".join(errs))
        return "invalid"
    if dry_run:
        print(json.dumps({"title": art["title"], "words": len(prose(art).split())}, ensure_ascii=False))
        print(assemble(art, inp, ch))
        return "dry_run"
    saved = save(db, row, ch, art, inp, vid)
    try:
        from .article import ping_indexnow
        ping_indexnow(saved["slug"])
    except Exception:
        pass
    log.info("lab article saved: %s -> /a/%s", row["id"], saved["slug"])
    return "saved"


def run(db: DB, limit: int = 6, content_id: str | None = None, dry_run: bool = False) -> dict:
    if not dry_run and db.setting("lab_articles_enabled", True) is not True:
        return {"skipped": "lab_articles_enabled is false"}
    if not content_id and any(not article_input(r) and not db.one("articles", {"id": r["id"]}) for r in candidates(db)):
        with tempfile.TemporaryDirectory() as tmp:
            fetch_artifact_data(Path(tmp))
            log.info("lab articles: inputs %s", backfill_inputs(db, Path(tmp)))
    rows = [db.one("content", {"id": content_id})] if content_id else candidates(db)
    attempts = db.setting("lab_article_attempts", {}) or {}
    stats: dict[str, int] = {}
    written = 0
    for row in rows:
        if not row:
            continue
        existing = db.one("articles", {"id": row["id"]})
        if existing and existing.get("published_at"):
            if not dry_run:
                r = add_youtube_link(db, row["id"])
                stats["link_" + r] = stats.get("link_" + r, 0) + 1
            continue
        if written >= limit or (attempts.get(row["id"], 0) >= MAX_ATTEMPTS and not content_id):
            continue
        try:
            result = write_one(db, row, dry_run=dry_run)
        except Exception as exc:
            log.warning("lab article %s error: %s: %s", row["id"], type(exc).__name__, str(exc)[:200])
            result = "error"
        stats[result] = stats.get(result, 0) + 1
        if result in ("invalid", "error"):
            attempts[row["id"]] = attempts.get(row["id"], 0) + 1
            if not dry_run:
                db.set_setting("lab_article_attempts", attempts)
        if result in ("saved", "invalid", "error", "dry_run"):
            written += 1
        if result == "saved":
            r = add_youtube_link(db, row["id"])
            stats["link_" + r] = stats.get("link_" + r, 0) + 1
    return stats


def backfill_inputs(db: DB, folder: Path) -> dict:
    """Attach article inputs from downloaded daily-* artifacts (lab-src/lab/{explain,chant}/<id>.json)."""
    by_title: dict[str, tuple[dict, str]] = {}
    for p in folder.rglob("*.json"):
        if p.parent.name not in ("explain", "chant") or "/out/" in str(p) or p.name.startswith("used_"):
            continue
        try:
            d = json.loads(p.read_text())
        except ValueError:
            continue
        if isinstance(d, dict) and d.get("title") and (d.get("facts") or d.get("languages")):
            by_title[d["title"][:100]] = (d, p.parent.name)
    stats = {"matched": 0, "already": 0, "unmatched": 0}
    for row in candidates(db):
        if article_input(row):
            stats["already"] += 1
            continue
        hit = by_title.get(row.get("title") or "")
        if not hit and row.get("channel") == "tentongues":
            inp = chant_input_from_description(row)
            if inp:
                attach_input(db, row, inp)
                stats["matched"] += 1
                continue
        if not hit:
            stats["unmatched"] += 1
            log.info("no artifact data for %s", row["id"])
            continue
        attach_input(db, row, input_from_data(*hit))
        stats["matched"] += 1
    return stats


class _RangeFile(io.RawIOBase):
    """Seekable read-only view of a remote zip, so only the small JSON entries are downloaded."""

    def __init__(self, url: str):
        self.url, self.pos = url, 0
        self.size = int(requests.head(url, timeout=30).headers["Content-Length"])

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def readinto(self, buf):
        if self.pos >= self.size or not len(buf):
            return 0
        end = min(self.size, self.pos + len(buf)) - 1
        data = requests.get(self.url, headers={"Range": f"bytes={self.pos}-{end}"}, timeout=60).content
        buf[:len(data)] = data
        self.pos += len(data)
        return len(data)


def _github() -> tuple[str, dict] | None:
    import subprocess
    token = os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
    repo = os.getenv("GITHUB_REPOSITORY")
    try:
        token = token or subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=20).stdout.strip()
        repo = repo or subprocess.run(["gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"],
                                      capture_output=True, text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    if not token or not repo:
        return None
    return repo, {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}


def fetch_artifact_data(folder: Path, max_artifacts: int = 120) -> int:
    """Save lab data files (explain/<id>.json, chant/<id>.json) from unexpired daily-* artifacts."""
    gh = _github()
    if not gh:
        log.warning("lab articles: no GitHub token, artifact facts not fetched")
        return 0
    repo, headers = gh
    arts, page = [], 1
    while len(arts) < max_artifacts:
        got = requests.get(f"https://api.github.com/repos/{repo}/actions/artifacts", headers=headers,
                           params={"per_page": 100, "page": page}, timeout=30).json().get("artifacts", [])
        arts += [a for a in got if a["name"].startswith("daily-") and not a["expired"] and a["size_in_bytes"] > 50000]
        if len(got) < 100:
            break
        page += 1
    saved = 0
    for a in arts[:max_artifacts]:
        run_id = a["name"].rsplit("-", 1)[-1]
        dest_dir = folder / a["name"]
        if dest_dir.exists():
            continue
        try:
            loc = requests.get(a["archive_download_url"], headers=headers, allow_redirects=False, timeout=30).headers.get("Location")
            if not loc:
                continue
            with zipfile.ZipFile(io.BufferedReader(_RangeFile(loc), 1 << 16)) as z:
                for info in z.infolist():
                    parts = info.filename.split("/")
                    if (len(parts) == 2 and parts[0] in ("explain", "chant") and parts[1].endswith(".json")
                            and run_id in parts[1] and not parts[1].startswith("used_")):
                        out = dest_dir / parts[0] / parts[1]
                        out.parent.mkdir(parents=True, exist_ok=True)
                        out.write_bytes(z.read(info))
                        saved += 1
            dest_dir.mkdir(parents=True, exist_ok=True)
        except Exception as exc:
            log.warning("lab articles: artifact %s skipped (%s)", a["name"], type(exc).__name__)
    return saved


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=6)
    ap.add_argument("--content-id")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--backfill-inputs", type=Path)
    a = ap.parse_args()
    db = DB()
    if a.backfill_inputs:
        if not any(a.backfill_inputs.rglob("*.json")):
            print(json.dumps({"fetched": fetch_artifact_data(a.backfill_inputs)}))
        print(json.dumps(backfill_inputs(db, a.backfill_inputs)))
        return
    print(json.dumps(run(db, a.limit, a.content_id, a.dry_run)))


if __name__ == "__main__":
    main()
