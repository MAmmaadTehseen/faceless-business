"""Plainsight Media articles for the daily lab Shorts (all seven daily channels).

One 800-1,100 word article per posted Short that goes beyond the Short (background, how/why, numbers,
what people get wrong, FAQ, further reading). Facts may come ONLY from supplied source text: the Short's
checked facts plus the fetched text of its sources and up to two English Wikipedia pages on the topic.
Free LunaRoute GLM only (never Claude): write -> one structural repair -> code drops sentences with
unknown numbers or banned content -> a separate free-model check lists unsupported sentences, which are
dropped -> saved only if >= 650 supported words remain. Code adds citations, the Short embed, sources,
FAQ (hub FAQ block + JSON-LD) and channel links. First-version (short) articles are rewritten once.

    python -m pipeline.lab_articles [--limit 6] [--content-id ID] [--dry-run]
    python -m pipeline.lab_articles --backfill-inputs DIR   # attach facts from daily-* artifacts (fetched if DIR is empty)

Inputs live in content.qa_notes.lab.article_input. Each run attaches missing ones from the Short's
daily-shorts artifact (3-day retention; only the small JSON entries are read with HTTP range requests),
matched by title; older Ten Tongues Shorts fall back to the translations in their description.
After saving: "Read more: <url>" at the top of the YouTube description (quota reserved first), in the
YouTube question comment (publish.first_comment.add_read_more, when available) and appended to the
Facebook Reel text (one attempt). Setting lab_article_links_enabled (default true) gates all three.
Each run also posts the newest unshared articles to the channel's Facebook Page as link posts, at most
lab_fb_article_posts_per_day (default 2) per Page per day (publish.hub_share; fb_article_posts_enabled).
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


# ---------------------------------------------------------------- helpers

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


# ---------------------------------------------------------------- research: supplied source text

UA = {"User-Agent": "PlainsightMediaBot/1.0 (+https://hub.ammaad.online/editorial)"}
SOURCE_CHARS = 5000        # per Short source
EXTRA_CHARS = 3000         # per extra encyclopaedia page
LANG_CHARS = 1200          # per language page (Ten Tongues)
MAX_EXTRA = 2


def _terms(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]{4,}", text.lower())}


def _excerpt(text: str, query: str, limit: int) -> str:
    """Lead paragraph plus the paragraphs that share most words with the topic, in page order."""
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n(?==+ )", text) if len(p.strip()) > 60]
    paras = [re.sub(r"^=+\s*[^=]+\s*=+\s*", "", p).strip() for p in paras]
    if not paras:
        return text[:limit]
    q = _terms(query)
    ranked = sorted(range(1, len(paras)), key=lambda i: -len(q & _terms(paras[i])))
    keep, size = {0}, len(paras[0])
    for i in ranked:
        if size + len(paras[i]) > limit:
            continue
        keep.add(i)
        size += len(paras[i])
    return "\n\n".join(paras[i] for i in sorted(keep))[:limit]


def _wiki_title(url: str) -> tuple[str, str] | None:
    p = urlparse(url)
    m = re.match(r"^([a-z]{2,3})\.(m\.)?wikipedia\.org$", p.hostname or "")
    if m and p.path.startswith("/wiki/"):
        from urllib.parse import unquote
        return m.group(1), unquote(p.path[6:]).replace("_", " ")
    return None


def _wiki_extract(lang: str, title: str) -> str:
    r = requests.get(f"https://{lang}.wikipedia.org/w/api.php", headers=UA, timeout=20, params={
        "action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1, "format": "json", "titles": title})
    pages = r.json().get("query", {}).get("pages", {})
    return next(iter(pages.values()), {}).get("extract", "") if pages else ""


def _html_text(html: str) -> str:
    import html as htmllib
    html = re.sub(r"(?is)<(script|style|nav|header|footer|aside|form|noscript|svg)\b.*?</\1>", " ", html)
    html = re.sub(r"(?i)</(p|h[1-6]|li|div|section|article|tr|blockquote)>|<br\s*/?>", "\n\n", html)
    text = htmllib.unescape(re.sub(r"<[^>]+>", " ", html))
    return "\n\n".join(re.sub(r"[ \t\r\f\v]+", " ", p).strip() for p in re.split(r"\n\s*\n", text) if p.strip())


def fetch_text(url: str) -> str:
    try:
        wiki = _wiki_title(url)
        if wiki:
            return _wiki_extract(*wiki)
        r = requests.get(url, headers=UA, timeout=20)
        if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
            return ""
        return _html_text(r.text[:2_000_000])
    except Exception as exc:
        log.info("source fetch failed for %s (%s)", url, type(exc).__name__)
        return ""


def wiki_search(query: str, n: int = 3) -> list[str]:
    try:
        r = requests.get("https://en.wikipedia.org/w/api.php", headers=UA, timeout=20, params={
            "action": "query", "list": "search", "srsearch": query, "srlimit": n, "format": "json"})
        return [h["title"] for h in r.json().get("query", {}).get("search", [])]
    except Exception:
        return []


def research(inp: dict) -> list[dict]:
    """Supplied sources [{id, name, url, text}]: the Short's own sources first, then a few encyclopaedia pages."""
    query = " ".join([inp.get("topic") or "", inp.get("title") or "", inp.get("word") or ""]
                     + [f["claim"] for f in inp["facts"]])
    sources: list[dict] = []
    for f in inp["facts"]:
        if any(s["url"] == f["source_url"] for s in sources):
            continue
        claims = " ".join(x["claim"] for x in inp["facts"] if x["source_url"] == f["source_url"])
        fetched = "" if inp.get("style") == "chant" else _excerpt(fetch_text(f["source_url"]), query, SOURCE_CHARS)
        sources.append({"name": f["source_name"], "url": f["source_url"],
                        "text": ("Checked facts: " + claims + ("\n\n" + fetched if fetched else "")).strip()})
    seen = {s["url"] for s in sources}
    extras: list[tuple[str, int]] = []
    if inp.get("style") == "chant":
        extras += [(t, EXTRA_CHARS) for t in wiki_search(inp.get("word", ""), 1)]
        langs = [f["claim"].split(":")[0] for f in inp["facts"]]
        extras += [(f"{lang} language", LANG_CHARS) for lang in langs if lang]
    else:
        extras += [(t, EXTRA_CHARS) for t in wiki_search(inp.get("topic") or inp.get("title", ""), 3)][:MAX_EXTRA + 1]
    added = 0
    for title, limit in extras:
        url = "https://en.wikipedia.org/wiki/" + title.replace(" ", "_")
        if url in seen or (inp.get("style") != "chant" and added >= MAX_EXTRA):
            continue
        text = _excerpt(_wiki_extract("en", title), query, limit) if title else ""
        if len(text) < 200:
            continue
        seen.add(url)
        added += 1
        sources.append({"name": f"Wikipedia: {title}", "url": url, "text": text})
    for i, s in enumerate(sources, 1):
        s["id"] = f"S{i}"
    return sources


# ---------------------------------------------------------------- writing

PARA = {"type": "object", "additionalProperties": False, "required": ["text", "sources"],
        "properties": {"text": {"type": "string"}, "sources": {"type": "array", "items": {"type": "string"}}}}
SCHEMA = {"type": "object", "additionalProperties": False,
          "required": ["title", "slug", "meta_description", "excerpt", "intro", "sections", "faqs", "closing"],
          "properties": {
              "title": {"type": "string"}, "slug": {"type": "string"},
              "meta_description": {"type": "string"}, "excerpt": {"type": "string"},
              "intro": PARA,
              "sections": {"type": "array", "items": {
                  "type": "object", "additionalProperties": False, "required": ["heading", "paragraphs"],
                  "properties": {"heading": {"type": "string"}, "paragraphs": {"type": "array", "items": PARA}}}},
              "faqs": {"type": "array", "items": {
                  "type": "object", "additionalProperties": False, "required": ["question", "answer", "sources"],
                  "properties": {"question": {"type": "string"}, "answer": {"type": "string"},
                                 "sources": {"type": "array", "items": {"type": "string"}}}}},
              "closing": {"type": "string"}}}
CHECK_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["unsupported"], "properties": {
    "unsupported": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                               "required": ["p", "sentence"],
                                               "properties": {"p": {"type": "string"}, "sentence": {"type": "string"}}}}}}
WRONG_HEADING = re.compile(r"\b(wrong|myth|myths|misconception|misconceptions|mistake|mistakes|mix[- ]?up|confus\w*|"
                           r"get wrong|believe|actually)\b", re.I)


def sources_block(sources: list[dict]) -> str:
    return "\n\n".join(f"[{s['id']}] {s['name']} ({s['url']})\n{s['text']}" for s in sources)


def build_prompt(ch: Channel, inp: dict, sources: list[dict]) -> str:
    if inp.get("style") == "chant":
        task = (f"Write a learner's article about the English word \"{inp['word']}\" and how to say it in these languages: "
                "each translation with its pronunciation guide, background on the thing itself, the writing system "
                "or sound of each language where the sources describe it, practice tips (say it aloud, chant along "
                "with the Short, loop it), what learners get wrong, a short FAQ.")
    else:
        task = (f"Write an article that goes BEYOND this YouTube Short: \"{inp['title']}\" (topic: "
                f"{inp.get('topic') or inp['title']}). Cover the background, how and why it works, the related "
                "numbers, what people get wrong, and a short FAQ.")
    extra = ISLAM_RULES + "\n" if ch.key == "islamheritage" else ""
    return f"""You write for Plainsight Media, the blog of the channel {ch.name} ({ch.cfg.get('tagline', '')}).
{task}

SUPPLIED SOURCES. They are the ONLY information you may use. Every fact, number, date, name and claim must be
stated in the supplied text of a source you cite. Never use outside knowledge. If the sources do not say it, leave it out.
{sources_block(sources)}

Rules:
- 800-1,100 words in total (intro + all paragraphs + FAQ answers + closing).
- Every paragraph and FAQ answer lists the ids of the sources that support it in "sources" (e.g. ["S1","S3"]).
  Do not put links or URLs in the text; we add the citations.
- sections: 4-6 sections with Title Case headings, 1-3 paragraphs each. One section must be about what people get
  wrong (heading with "Wrong", "Myth" or "Misconception"), stating only corrections the sources support.
- faqs: 3-5 short practical questions (sentence case), answers of 30-70 words, each answer supported by the sources.
- intro: one paragraph, 60-110 words, why this matters and what the article covers. Never open with "Did you know".
- closing: one paragraph, 30-70 words, what the reader now knows. No call to subscribe (we add that).
- Plain, warm, specific English for a curious 14-year-old. No em or en dashes, no filler, no hype, no "in conclusion".
- No medical, legal, financial or religious advice.
{extra}- title: under 70 characters, specific, no clickbait, different from the Short's title.
- slug: 3-7 lowercase words joined by hyphens. meta_description: under 155 characters. excerpt: one sentence under 160 characters.
Return JSON only."""


def paragraphs(art: dict) -> list[dict]:
    """Every checkable text block, labelled P1..Pn: intro, section paragraphs, FAQ answers."""
    out = [{"ref": art.get("intro") or {}, "key": "text"}]
    for s in art.get("sections", []):
        out += [{"ref": p, "key": "text"} for p in s.get("paragraphs", [])]
    out += [{"ref": f, "key": "answer"} for f in art.get("faqs", [])]
    return out


def word_count(art: dict) -> int:
    blocks = [b["ref"].get(b["key"], "") for b in paragraphs(art)] + [art.get("closing", "")]
    return sum(len(b.split()) for b in blocks)


def structure_errors(art: dict) -> list[str]:
    errs = []
    words = word_count(art)
    if not 750 <= words <= 1250:
        errs.append(f"total words {words}; write 800-1,100")
    secs = art.get("sections", [])
    if not 4 <= len(secs) <= 6:
        errs.append("use 4-6 sections")
    if any(not s.get("heading", "").strip() or not s.get("paragraphs") for s in secs):
        errs.append("every section needs a heading and paragraphs")
    if not any(WRONG_HEADING.search(s.get("heading", "")) for s in secs):
        errs.append("add a section about what people get wrong (heading with Wrong, Myth or Misconception)")
    if not 3 <= len(art.get("faqs", [])) <= 5:
        errs.append("give 3-5 FAQs")
    for key, limit in (("title", 70), ("meta_description", 160), ("excerpt", 200)):
        if not art.get(key, "").strip() or len(art.get(key, "")) > limit:
            errs.append(f"{key} must be 1-{limit} characters")
    if BANNED_TITLE.search(art.get("title", "")):
        errs.append("title makes a banned claim")
    return errs


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(؀-ۿऀ-ॿ぀-鿿])", text.strip()) if s]


def scrub(art: dict, sources: list[dict], inp: dict, channel_key: str) -> list[str]:
    """Deterministic clean-up: remove links, and drop sentences with unknown numbers or banned content."""
    known_text = " ".join(s["text"] for s in sources) + " " + inp.get("title", "")
    known = _numbers(known_text) | {str(n) for n in range(0, 11)}
    has_quran = any("quran.com" in s["url"] for s in sources)
    dropped = []

    def bad(sentence: str) -> str | None:
        plain = re.sub(r"\]\([^)]*\)", "]", sentence)
        if _numbers(plain) - known:
            return "number"
        if AI_PHRASES.search(plain):
            return "phrase"
        if channel_key == "islamheritage":
            if ISLAM_BANNED.search(plain) and not re.search(re.escape(ISLAM_BANNED.search(plain).group(0)), known_text, re.I):
                return "islam"
            if re.search(r"\b(hadith|ahadith|narrated by|the prophet said|sunnah\.com)\b", plain, re.I):
                return "hadith"
            if not has_quran and re.search(r"\b(surah|surat|ayah|ayat|verse)\b|\bQur'?an\s+\d+:\d+", plain, re.I):
                return "quran"
        return None

    def clean(text: str) -> str:
        text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)          # links: keep the words, drop the URL
        text = re.sub(r"https?://\S+", "", text)
        keep = []
        for s in _sentences(text):
            why = bad(s)
            if why:
                dropped.append(f"{why}: {s[:120]}")
            else:
                keep.append(s)
        return " ".join(keep).strip()

    for b in paragraphs(art):
        b["ref"][b["key"]] = clean(b["ref"].get(b["key"], ""))
    art["closing"] = clean(art.get("closing", ""))
    _prune(art)
    return dropped


def _prune(art: dict) -> None:
    for s in art.get("sections", []):
        s["paragraphs"] = [p for p in s.get("paragraphs", []) if len(p.get("text", "").split()) >= 8]
    art["sections"] = [s for s in art.get("sections", []) if s["paragraphs"]]
    art["faqs"] = [f for f in art.get("faqs", []) if len(f.get("answer", "").split()) >= 8]


def check_prompt(art: dict, sources: list[dict]) -> str:
    blocks = paragraphs(art)
    numbered = "\n\n".join(f"P{i + 1} (cites {', '.join(b['ref'].get('sources') or []) or 'none'}): "
                           f"{b['ref'].get(b['key'], '')}" for i, b in enumerate(blocks))
    return f"""You are a strict fact checker. Below are SUPPLIED SOURCES and the paragraphs of an article.
For every sentence that states a fact (a name, number, date, place, cause, comparison or claim about the world),
check that the supplied text of the sources says it. List every sentence that is NOT clearly supported by the
supplied text (copy the sentence exactly). Opinions, advice to practise, and plain transitions need no source.

SUPPLIED SOURCES:
{sources_block(sources)}

ARTICLE PARAGRAPHS:
{numbered}

Return JSON: {{"unsupported": [{{"p": "P3", "sentence": "..."}}]}} (empty list when everything is supported)."""


def drop_unsupported(art: dict, unsupported: list[dict]) -> int:
    from difflib import SequenceMatcher
    blocks = paragraphs(art)
    n = 0
    for u in unsupported:
        m = re.match(r"P(\d+)$", str(u.get("p", "")).strip())
        targets = [blocks[int(m.group(1)) - 1]] if m and 0 < int(m.group(1)) <= len(blocks) else blocks
        want = " ".join(str(u.get("sentence", "")).split())
        if len(want) < 8:
            continue
        for b in targets:
            sents = _sentences(b["ref"].get(b["key"], ""))
            best = max(range(len(sents)), key=lambda i: SequenceMatcher(None, sents[i], want).ratio(), default=None)
            if best is not None and SequenceMatcher(None, sents[best], want).ratio() >= 0.75:
                del sents[best]
                b["ref"][b["key"]] = " ".join(sents)
                n += 1
                break
    _prune(art)
    return n


def lunaroute_client(db: DB, ch: Channel) -> Claude:
    # Articles always use the free gateway; never fall back to the paid Claude API.
    os.environ["LLM_PROVIDER"] = "lunaroute"
    os.environ.setdefault("LLM_MODEL_LAB_ARTICLE", "glm-5.3")
    os.environ.setdefault("LLM_MODEL_LAB_ARTICLE_CHECK", "glm-5.3")
    # GLM thinks to max_tokens on schema prompts; 0 turns thinking off (older Claude.run has no `thinking`).
    os.environ["LUNAROUTE_THINKING_BUDGET"] = "0"
    return Claude(db, channel=ch)


def _call(cli, prompt: str, content_id: str, step: str = STEP, schema: dict = SCHEMA) -> dict:
    kw = dict(schema=schema, use_persona=False, max_tokens=10000, content_id=content_id, retries=1)
    try:
        if "thinking" in inspect.signature(cli.run).parameters:
            kw["thinking"] = {"type": "disabled"}
    except (TypeError, ValueError):
        pass
    return cli.run(step, prompt, **kw)[0]


def generate(cli, ch: Channel, inp: dict, content_id: str, sources: list[dict] | None = None
             ) -> tuple[dict | None, list[str], list[dict]]:
    """research -> write -> (one repair) -> deterministic scrub -> free-model claim check -> drop unsupported."""
    sources = sources if sources is not None else research(inp)
    prompt = build_prompt(ch, inp, sources)
    art = fix_dashes(_call(cli, prompt, content_id))
    errs = structure_errors(art)
    if errs:
        log.info("lab article %s: repairing (%s)", content_id, "; ".join(errs))
        art = fix_dashes(_call(cli, prompt + "\n\nYour draft:\n" + json.dumps(art, ensure_ascii=False)
                               + "\n\nFix ALL of these problems and return the whole corrected JSON:\n- " + "\n- ".join(errs),
                               content_id))
    dropped = scrub(art, sources, inp, ch.key)
    check = _call(cli, check_prompt(art, sources), content_id, STEP + "_check", CHECK_SCHEMA)
    removed = drop_unsupported(art, check.get("unsupported") or [])
    log.info("lab article %s: %d sentences dropped by rules, %d unsupported by the check", content_id, len(dropped), removed)
    errs = [e for e in structure_errors(art) if not e.startswith("total words")]
    words = word_count(art)
    if words < 650:
        errs.append(f"only {words} supported words left after the fact check")
    return (None if errs else art), errs, sources


# ---------------------------------------------------------------- assembly + save

def _cite(ids: list[str], sources: list[dict]) -> str:
    by_id = {s["id"]: s for s in sources}
    used = [by_id[i] for i in dict.fromkeys(ids or []) if i in by_id]
    if not used:
        return ""
    return " (" + ", ".join(f"[{s['name'].replace('Wikipedia: ', 'Wikipedia, ')}]({_safe(s['url'])})" for s in used) + ")"


def _safe(url: str) -> str:
    from urllib.parse import quote
    return quote(url, safe=":/?=&%#~+,;@!$'*")


def sources_md(sources: list[dict], art: dict) -> str:
    cited = {i for b in paragraphs(art) for i in (b["ref"].get("sources") or [])}
    lines = [f"- [{s['name']}]({_safe(s['url'])})" for s in sources if s["id"] in cited or s["text"].startswith("Checked facts")]
    return "## Sources and Further Reading\n\n" + "\n".join(lines)


def assemble(art: dict, inp: dict, ch: Channel, sources: list[dict]) -> str:
    yt = ch.cfg.get("youtube_url") or f"https://www.youtube.com/@{ch.handle}"
    note = ("\n\nThis article is general information about history and culture, not a religious ruling. "
            "For religious questions, please ask a qualified local scholar." if ch.key == "islamheritage" else "")
    intro = art["intro"]
    parts = [intro["text"].strip() + _cite(intro.get("sources"), sources), "{{YOUTUBE}}"]
    for s in art["sections"]:
        body = "\n\n".join(p["text"].strip() + _cite(p.get("sources"), sources) for p in s["paragraphs"])
        parts.append(f"## {s['heading'].strip().rstrip('?:.')}\n\n{body}")
    parts += [art["closing"].strip() + note, sources_md(sources, art),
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


def save(db: DB, row: dict, ch: Channel, art: dict, inp: dict, youtube_id: str, sources: list[dict]) -> dict:
    existing = db.one("articles", {"id": row["id"]}) or {}
    excerpt = art["excerpt"].strip()
    record = {
        "id": row["id"], "content_id": row["id"], "channel": ch.key,
        "slug": existing.get("slug") or unique_slug(db, art.get("slug", ""), art["title"]),   # URLs never change
        "title": art["title"].strip(), "excerpt": excerpt, "summary_for_og": excerpt[:160],
        "body_md": assemble(art, inp, ch, sources),
        "meta_title": art["title"].strip()[:65], "meta_description": art["meta_description"].strip()[:160],
        "primary_keyword": None, "faqs": [{"question": f["question"].strip(), "answer": f["answer"].strip()}
                                          for f in art.get("faqs", [])] or None,
        "entities": [], "quick_answer": None, "takeaways": None, "thumbnail_path": None, "youtube_id": youtube_id,
        "published_at": existing.get("published_at") or now_iso(), "updated_at": now_iso(),
    }
    return db.upsert("articles", record, on="id")


def is_current(article: dict) -> bool:
    """Articles from the first (300-500 word) version are rewritten once with the longer, sourced format."""
    return "## Sources and Further Reading" in (article.get("body_md") or "")


# ---------------------------------------------------------------- "Read more" links on the platforms

def add_youtube_link(db: DB, content_id: str) -> str:
    """Put 'Read more: <article>' at the top of the Short's YouTube description, once."""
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
            new = f"Read more: {url}\n\n{desc.lstrip()}"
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


def add_youtube_comment(db: DB, content_id: str) -> str:
    """One pinned-style first comment: the channel question plus 'Read more' (owned by publish.first_comment)."""
    try:
        from .publish import first_comment
        helper = getattr(first_comment, "add_read_more", None)
        article = db.one("articles", {"id": content_id})
        pub = db.one("publications", {"content_id": content_id, "platform": "youtube"}) or {}
        if not helper or not article or not pub.get("platform_id"):
            return "unavailable"
        if db.setting("lab_article_links_enabled", True) is not True:
            return "disabled"
        return str(helper(db, Channel(article["channel"]), pub["platform_id"], f"{SITE}/a/{article['slug']}"))
    except Exception as exc:
        log.warning("lab article comment skipped for %s (%s)", content_id, type(exc).__name__)
        return "error"


def add_facebook_link(db: DB, content_id: str) -> str:
    """Add 'Read more: <article>' to the Facebook Reel's text when the Page allows editing it."""
    try:
        if db.setting("lab_article_links_enabled", True) is not True:
            return "disabled"
        article = db.one("articles", {"id": content_id})
        pub = db.one("publications", {"content_id": content_id, "platform": "facebook"}) or {}
        vid = pub.get("platform_id")
        if not article or not vid or pub.get("status") != "live":
            return "missing"
        marker = "fb_article_link_" + str(vid)
        if db.setting(marker):
            return "done"
        from .publish import meta
        meta.use_channel(Channel(article["channel"]))
        if not meta.fb_configured():
            return "missing"
        url = f"{SITE}/a/{article['slug']}"
        token = meta._tok()
        cur = requests.get(f"{meta.G}/{vid}", params={"fields": "description", "access_token": token}, timeout=30).json()
        desc = cur.get("description") or ""
        db.set_setting(marker, {"attempted_at": now_iso()})   # one attempt only, even when Facebook refuses
        if url in desc:
            return "done"
        r = requests.post(f"{meta.G}/{vid}", data={"description": f"{desc.rstrip()}\n\nRead more: {url}".strip()[:5000],
                                                   "access_token": token}, timeout=30)
        ok = r.ok and r.json().get("success", True) is not False
        db.set_setting(marker, {"attempted_at": now_iso(), "ok": bool(ok)})
        return "linked" if ok else "refused"
    except Exception as exc:
        log.warning("facebook article link skipped for %s (%s)", content_id, type(exc).__name__)
        return "error"


def promote(db: DB, content_id: str, stats: dict) -> None:
    for name, fn in (("link", add_youtube_link), ("comment", add_youtube_comment), ("fb", add_facebook_link)):
        r = fn(db, content_id)
        stats[f"{name}_{r}"] = stats.get(f"{name}_{r}", 0) + 1


# ---------------------------------------------------------------- runner

def candidates(db: DB, since_days: int = 30) -> list[dict]:
    since = (datetime.now(timezone.utc) - timedelta(days=since_days)).isoformat()
    rows = db.select("content", {"kind": "short", "status": "published"}, gte={"created_at": since}, order="created_at")
    no_articles = {k for k in Channel.keys() if Channel(k).cfg.get("articles") is False}   # cartoons and AI Shift: no blog
    return [r for r in rows if "-lab-" in r["id"] and r["channel"] not in no_articles]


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
    art, errs, sources = generate(cli, ch, inp, row["id"])
    if not art:
        log.warning("lab article %s not saved: %s", row["id"], "; ".join(errs))
        return "invalid"
    if dry_run:
        print(json.dumps({"title": art["title"], "words": word_count(art)}, ensure_ascii=False))
        print(assemble(art, inp, ch, sources))
        print(json.dumps(art.get("faqs"), ensure_ascii=False, indent=1))
        return "dry_run"
    saved = save(db, row, ch, art, inp, vid, sources)
    try:
        from .article import ping_indexnow
        ping_indexnow(saved["slug"])
    except Exception:
        pass
    log.info("lab article saved: %s -> /a/%s (%d words)", row["id"], saved["slug"], word_count(art))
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
    todo = []
    for row in rows:
        if not row:
            continue
        existing = db.one("articles", {"id": row["id"]})
        live = bool(existing and existing.get("published_at"))
        if live and not dry_run:
            promote(db, row["id"], stats)
        if live and is_current(existing) and not content_id:
            continue
        key = ("v2:" if live else "") + row["id"]
        if attempts.get(key, 0) >= MAX_ATTEMPTS and not content_id:
            continue
        todo.append((live, key, row))
    todo.sort(key=lambda t: t[0])          # new Shorts first, then rewrites of first-version articles
    for live, key, row in todo[:limit]:
        try:
            result = write_one(db, row, dry_run=dry_run)
        except Exception as exc:
            log.warning("lab article %s error: %s: %s", row["id"], type(exc).__name__, str(exc)[:200])
            result = "error"
        stats[("rewrite_" if live else "") + result] = stats.get(("rewrite_" if live else "") + result, 0) + 1
        if result in ("invalid", "error") and not dry_run:
            attempts[key] = attempts.get(key, 0) + 1
            db.set_setting("lab_article_attempts", attempts)
        if result == "saved" and not live:
            promote(db, row["id"], stats)
    if not dry_run and not content_id:
        share_on_facebook(db, {r["channel"] for r in rows if r}, stats)
    return stats


def share_on_facebook(db: DB, channel_keys: set[str], stats: dict) -> None:
    """Link post for the newest unshared articles on each Page, at most lab_fb_article_posts_per_day (default 2)
    per Page per UTC day, sharing hub_share's day counter (sync adds its own 1/day only under that cap)."""
    try:
        per_day = int(db.setting("lab_fb_article_posts_per_day", 2) or 0)
    except (TypeError, ValueError):
        per_day = 2
    if per_day <= 0:
        return
    from .publish.hub_share import backfill_articles
    for key in sorted(channel_keys):
        try:
            n = backfill_articles(db, Channel(key), max_per_day=per_day)
            if n:
                stats["fb_article_posts"] = stats.get("fb_article_posts", 0) + n
        except Exception as exc:
            log.warning("facebook article post skipped for %s (%s)", key, type(exc).__name__)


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
