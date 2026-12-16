"""lab/aishift/sources.py: the AI Shift Today source watcher (official pages only).

  python lab/aishift/sources.py poll            # poll every feed that is due, print new items
  python lab/aishift/sources.py top [N]         # best N candidate items (scored), no network
  python lab/aishift/sources.py poll --force    # ignore the per-feed interval (still robots.txt + cache)

Feeds are the companies' own pages: RSS/Atom feeds, release-note pages and GitHub release Atom feeds. Rules:
- low frequency: each feed at most once per `every_h` hours (default 6), one request per feed per poll;
- robots.txt is read (and cached for a day) before any page of a host; a disallowed path is skipped;
- conditional GET (ETag / Last-Modified), so an unchanged feed costs the publisher nothing;
- every item is deduped by its canonical URL and by its normalised title (the same launch on two pages is one item);
- a generic client name in the User-Agent (no personal details).
State lives in lab/aishift/state/ (git-ignored): seen.json (items), feeds.json (ETags, last poll), robots/.
Nothing here calls a model or costs money.
"""
from __future__ import annotations

import email.utils
import hashlib
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE = HERE / "state"
UA = "Mozilla/5.0 (compatible; shorts-lab-feedwatcher/1.0; +https://hub.ammaad.online)"
BROWSER_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

# kind: rss (RSS 2.0 or Atom), claude_changelog (claude.com/changelog cards), dated_sections (h2/h3 date headings),
# cc_changelog (code.claude.com changelog.md). weight: how useful a typical item is to a general "use AI better" viewer.
FEEDS = [
    {"id": "openai-news", "kind": "rss", "url": "https://openai.com/news/rss.xml", "org": "OpenAI", "weight": 1.3},
    {"id": "openai-release-notes", "kind": "rss", "url": "https://openai.com/products/release-notes/rss.xml", "org": "OpenAI", "weight": 1.5},
    {"id": "claude-changelog", "kind": "claude_changelog", "url": "https://claude.com/changelog", "org": "Anthropic", "weight": 1.2},
    {"id": "claude-api-release-notes", "kind": "dated_sections", "url": "https://platform.claude.com/docs/en/release-notes/overview",
     "org": "Anthropic", "weight": 0.4},
    {"id": "claude-code-changelog", "kind": "cc_changelog", "url": "https://code.claude.com/docs/en/changelog.md", "org": "Anthropic",
     "weight": 0.4, "page": "https://code.claude.com/docs/en/changelog"},
    # github.com/*.atom is disallowed in github.com/robots.txt, so releases come from the REST API (api.github.com has no
    # robots rules; 60 unauthenticated requests/hour, we make 3 every 6 hours). Claude Code is covered by its changelog.
    {"id": "gh-codex", "kind": "github_api", "url": "https://api.github.com/repos/openai/codex/releases?per_page=10",
     "org": "OpenAI", "weight": 0.25, "release": True},
    {"id": "gh-gemini-cli", "kind": "github_api", "url": "https://api.github.com/repos/google-gemini/gemini-cli/releases?per_page=10",
     "org": "Google", "weight": 0.25, "release": True},
    {"id": "google-ai-blog", "kind": "rss", "url": "https://blog.google/technology/ai/rss/", "org": "Google", "weight": 1.3},
    {"id": "deepmind-blog", "kind": "rss", "url": "https://deepmind.google/blog/rss.xml", "org": "Google DeepMind", "weight": 0.6},
    {"id": "huggingface-blog", "kind": "rss", "url": "https://huggingface.co/blog/feed.xml", "org": "Hugging Face", "weight": 0.3},
]

# Only these hosts count as a primary source for a fact (the company's own page). Used by the engine as well.
OFFICIAL_HOSTS = {
    "openai.com": "OpenAI", "help.openai.com": "OpenAI Help Center", "platform.openai.com": "OpenAI",
    "developers.openai.com": "OpenAI",
    "anthropic.com": "Anthropic", "claude.com": "Anthropic", "platform.claude.com": "Claude docs",
    "support.claude.com": "Claude Help Center", "code.claude.com": "Claude Code docs", "docs.anthropic.com": "Claude docs",
    "docs.claude.com": "Claude docs",
    "blog.google": "Google", "deepmind.google": "Google DeepMind", "ai.google.dev": "Google AI for Developers",
    "developers.googleblog.com": "Google for Developers", "support.google.com": "Google Help", "gemini.google": "Google",
    "huggingface.co": "Hugging Face",
}
OFFICIAL_GITHUB_ORGS = {"anthropics": "Anthropic", "openai": "OpenAI", "google-gemini": "Google", "huggingface": "Hugging Face"}


def official(url: str) -> str | None:
    """Publisher name when the URL is on a company's own site (or its own GitHub org), else None."""
    p = urllib.parse.urlparse(url or "")
    if p.scheme != "https":
        return None
    host = (p.hostname or "").lower()
    if host in ("github.com", "raw.githubusercontent.com"):
        org = p.path.strip("/").split("/")[0].lower()
        return f"{OFFICIAL_GITHUB_ORGS[org]} on GitHub" if org in OFFICIAL_GITHUB_ORGS else None
    for dom in sorted(OFFICIAL_HOSTS, key=len, reverse=True):
        if host == dom or host.endswith("." + dom):
            return OFFICIAL_HOSTS[dom]
    return None


# ------------------------------------------------------------------ state
def _load(name: str, default):
    f = STATE / name
    try:
        return json.loads(f.read_text())
    except (OSError, ValueError):
        return default


def _save(name: str, obj) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    tmp = STATE / (name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False))
    tmp.replace(STATE / name)


def norm_title(t: str) -> str:
    t = re.sub(r"[^a-z0-9 ]+", " ", (t or "").lower())
    return re.sub(r"\s+", " ", re.sub(r"\b(now|is|are|the|a|an|available|introducing|new)\b", " ", t)).strip()


def canon(url: str) -> str:
    p = urllib.parse.urlparse(url)
    q = [(k, v) for k, v in urllib.parse.parse_qsl(p.query) if not k.lower().startswith("utm_")]
    return urllib.parse.urlunparse((p.scheme, (p.hostname or "").lower(), p.path.rstrip("/") or "/", "",
                                    urllib.parse.urlencode(q), p.fragment))


def item_id(url: str) -> str:
    return hashlib.sha1(canon(url).encode()).hexdigest()[:16]


# ------------------------------------------------------------------ robots.txt (wildcard-aware, Google rules)
def _robots_rules(text: str, agent: str = "*") -> list[tuple[bool, str]]:
    groups, cur, in_rules = [], None, False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        k, v = (x.strip() for x in line.split(":", 1))
        k = k.lower()
        if k == "user-agent":
            if cur is None or in_rules:
                cur = {"agents": [], "rules": []}
                groups.append(cur)
                in_rules = False
            cur["agents"].append(v.lower())
        elif k in ("allow", "disallow") and cur is not None:
            in_rules = True
            if v:
                cur["rules"].append((k == "allow", v))
    mine = [g for g in groups if agent.lower() in g["agents"]] or [g for g in groups if "*" in g["agents"]]
    return [r for g in mine for r in g["rules"]]


def _rule_re(path: str) -> re.Pattern:
    end = path.endswith("$")
    body = re.escape(path.rstrip("$")).replace(r"\*", ".*")
    return re.compile("^" + body + ("$" if end else ""))


def robots_allows(robots_text: str, url: str) -> bool:
    """Longest matching rule wins; Allow wins a tie (RFC 9309)."""
    p = urllib.parse.urlparse(url)
    path = (p.path or "/") + (("?" + p.query) if p.query else "")
    best = None
    for allow, rule in _robots_rules(robots_text):
        if _rule_re(rule).match(path):
            if best is None or len(rule) > len(best[1]) or (len(rule) == len(best[1]) and allow):
                best = (allow, rule)
    return True if best is None else best[0]


def allowed(url: str, timeout: float = 15) -> bool:
    host = urllib.parse.urlparse(url).hostname or ""
    f = STATE / "robots" / f"{host}.txt"
    if not f.exists() or time.time() - f.stat().st_mtime > 86400:
        text = ""
        try:
            req = urllib.request.Request(f"https://{host}/robots.txt", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                text = r.read(500_000).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            text = "" if 400 <= e.code < 500 else "User-agent: *\nDisallow: /\n"   # 4xx = no rules; 5xx = stay away
        except Exception:
            if f.exists():
                text = f.read_text()
            else:
                return False   # cannot read robots.txt and never could: do not fetch
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    return robots_allows(f.read_text(), url)


# ------------------------------------------------------------------ fetching
def get(url: str, meta: dict | None = None, timeout: float = 30, browser: bool = False) -> tuple[int, str]:
    """(status, body). 304 -> (304, ''). meta keeps etag/last_modified between polls."""
    if not allowed(url):
        return 999, ""
    h = {"User-Agent": BROWSER_UA if browser else UA, "Accept-Language": "en"}
    if meta:
        if meta.get("etag"):
            h["If-None-Match"] = meta["etag"]
        if meta.get("last_modified"):
            h["If-Modified-Since"] = meta["last_modified"]
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
            body = r.read(6_000_000).decode("utf-8", "replace")
            if meta is not None:
                meta["etag"] = r.headers.get("ETag") or ""
                meta["last_modified"] = r.headers.get("Last-Modified") or ""
            return r.status, body
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:
        return 0, ""


def page_text(raw: str) -> str:
    t = re.sub(r"<script.*?</script>|<style.*?</style>|<noscript.*?</noscript>", " ", raw, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


# ------------------------------------------------------------------ parsers -> [{url, title, summary, published}]
def _date(s: str) -> str | None:
    s = (s or "").strip()
    if not s:
        return None
    try:
        return email.utils.parsedate_to_datetime(s).astimezone(timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d", "%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(s.replace("Z", "+0000") if "%z" in fmt else s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    m = re.match(r"(\d{4}-\d{2}-\d{2})", s)
    return m.group(1) if m else None


def parse_rss(body: str) -> list[dict]:
    body = re.sub(r"^\s*<\?xml[^>]*\?>", "", body)
    try:
        root = ET.fromstring(body.encode())
    except ET.ParseError:
        return []
    out = []
    A = "{http://www.w3.org/2005/Atom}"
    for it in root.iter("item"):
        out.append({"url": (it.findtext("link") or "").strip(), "title": html.unescape((it.findtext("title") or "").strip()),
                    "summary": page_text(it.findtext("description") or "")[:600], "published": _date(it.findtext("pubDate") or "")})
    for e in root.iter(A + "entry"):
        link = next((l.get("href") for l in e.findall(A + "link") if l.get("rel", "alternate") == "alternate"), None)
        content = e.findtext(A + "content") or e.findtext(A + "summary") or ""
        out.append({"url": (link or "").strip(), "title": html.unescape((e.findtext(A + "title") or "").strip()),
                    "summary": page_text(content)[:1500],
                    "published": _date(e.findtext(A + "published") or e.findtext(A + "updated") or "")})
    return [x for x in out if x["url"].startswith("https://") and x["title"]]


def parse_claude_changelog(body: str, base: str) -> list[dict]:
    out = []
    for art in re.findall(r"<article\b.*?</article>", body, flags=re.S):
        d = re.search(r"postDate[^>]*>([^<]+)<", art)
        a = re.search(r'<h2[^>]*>\s*<a href="([^"]+)"[^>]*>(.*?)</a>', art, flags=re.S)
        if not a:
            continue
        s = re.search(r"summary[^>]*>(.*?)</div>", art, flags=re.S)
        tags = re.findall(r'href="/changelog\?[a-z]+=([^"]+)"', art)
        out.append({"url": urllib.parse.urljoin(base, a.group(1)), "title": page_text(a.group(2)),
                    "summary": page_text(s.group(1)) if s else "", "published": _date(d.group(1) if d else ""), "tags": tags})
    return out


def parse_dated_sections(body: str, base: str) -> list[dict]:
    """A page whose h2/h3 headings are dates ('December 4, 2026'); each date section is one item, its bullet
    points the summary. The URL is the page with the heading's anchor."""
    out = []
    heads = list(re.finditer(r'<h([23])[^>]*?(?:id="([^"]*)")?[^>]*>(.*?)</h\1>', body, flags=re.S))
    for i, m in enumerate(heads):
        title = page_text(m.group(3))
        day = _date(title)
        if not day:
            continue
        end = heads[i + 1].start() if i + 1 < len(heads) else len(body)
        text = page_text(body[m.end():end])
        anchor = m.group(2) or re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        out.append({"url": f"{base}#{anchor}", "title": f"{title}: {text[:90]}", "summary": text[:1500], "published": day})
    return out


def parse_cc_changelog(body: str, page: str) -> list[dict]:
    """code.claude.com changelog.md: '**2.1.337**' then a date line, then sections."""
    out = []
    parts = re.split(r"^\*\*(\d+\.\d+\.\d+)\*\*\s*$", body, flags=re.M)
    for k in range(1, len(parts) - 1, 2):
        ver, text = parts[k], parts[k + 1]
        dm = re.search(r"^\s*([A-Z][a-z]+ \d{1,2}, \d{4})\s*$", text, flags=re.M)
        added = re.findall(r"^\* (Added .+)$", text, flags=re.M)
        out.append({"url": f"{page}#{ver.replace('.', '')}", "title": f"Claude Code {ver}",
                    "summary": " ".join(added)[:1500] or re.sub(r"\s+", " ", text)[:600],
                    "published": _date(dm.group(1)) if dm else None, "version": ver, "added": len(added)})
    return out


def parse_github_api(body: str) -> list[dict]:
    try:
        rel = json.loads(body)
    except ValueError:
        return []
    return [{"url": r["html_url"], "title": f"{r.get('name') or r['tag_name']}", "summary": re.sub(r"\s+", " ", r.get("body") or "")[:1500],
             "published": _date(r.get("published_at") or ""), "prerelease": bool(r.get("prerelease"))}
            for r in rel if isinstance(r, dict) and r.get("html_url") and not r.get("draft") and not r.get("prerelease")]


def parse(feed: dict, body: str) -> list[dict]:
    k = feed["kind"]
    if k == "github_api":
        return parse_github_api(body)
    if k == "rss":
        return parse_rss(body)
    if k == "claude_changelog":
        return parse_claude_changelog(body, feed["url"])
    if k == "dated_sections":
        return parse_dated_sections(body, feed["url"])
    if k == "cc_changelog":
        return parse_cc_changelog(body, feed.get("page", feed["url"]))
    raise ValueError(k)


# ------------------------------------------------------------------ poll
def poll(force: bool = False, now: float | None = None, fetch=get) -> list[dict]:
    """Poll the due feeds; returns the NEW items (also stored in seen.json)."""
    now = now or time.time()
    feeds_state = _load("feeds.json", {})
    seen = _load("seen.json", {})
    titles = {norm_title(v["title"]) for v in seen.values()}
    new = []
    for feed in FEEDS:
        st = feeds_state.setdefault(feed["id"], {})
        if not force and now - st.get("polled", 0) < feed.get("every_h", 6) * 3600:
            continue
        status, body = fetch(feed["url"], st, browser=feed["kind"] not in ("rss", "github_api")) if fetch is get else fetch(feed["url"], st)
        st["polled"], st["status"] = now, status
        if status == 304 or status != 200:
            continue
        for it in parse(feed, body)[:40]:
            iid = item_id(it["url"])
            nt = norm_title(it["title"])
            if iid in seen or (nt and nt in titles):
                continue
            rec = {**it, "id": iid, "feed": feed["id"], "org": feed["org"], "weight": feed["weight"],
                   "release": bool(feed.get("release")), "first_seen": time.strftime("%Y-%m-%d", time.gmtime(now)),
                   "used": False}
            seen[iid] = rec
            titles.add(nt)
            new.append(rec)
    _save("feeds.json", feeds_state)
    _save("seen.json", seen)
    return new


# ------------------------------------------------------------------ scoring
USEFUL = re.compile(r"\b(now available|available|launch\w*|introduc\w*|new|rolling out|generally available|beta|"
                    r"you can|lets you|how to|feature|mode|agent\w*|skills?|memory|projects?|voice|search|app|plugin\w*|"
                    r"connectors?|canvas|artifacts?|code|codex|cli|model)\b", re.I)
SKIP = re.compile(r"\b(joint statement|ipo|initial public offering|s-1|roadshow|board|trust|hires|joins|appoint\w*|"
                  r"policy|election|midterm\w*|partnership|partners with|investment|funding|office|government|public servants|"
                  r"csam|classifier|retired?|deprecat\w*|leaves the model selector|security fix|cve|enterprise organizations?|"
                  r"admin\w*|terraform|sensitivity label|marketplace|bedrock|vertex|research paper|alignment|interpretability)\b", re.I)


# views sprint 2026-12-16: AI Shift's developer-changelog Shorts drew 40-70 views; mass-interest app features first
MASS = re.compile(r"\b(chatgpt|gemini app|claude app|iphone|android|phone|mobile|voice|images?|photos?|video|sora|memory|"
                  r"search|shopping|homework|study|students?|write|writing|email|gmail|docs|maps|youtube|chrome|translat\w*|"
                  r"everyone|free|personal|health|travel|music)\b", re.I)
DEV = re.compile(r"\b(api|sdk|cli|endpoint|tokens?|rate limits?|developers?|headers?|batch|webhooks?|schema|json|"
                 r"terminal|ide|vs ?code|github|repos?|pull requests?|model id|fine.?tun\w*|embedding\w*)\b", re.I)


def trend_hit(text: str, trends: list[str] | None) -> bool:
    """True when the item shares a real word (not 'ai', 'how', 'use' ...) with a phrase people search for now."""
    stop = {"ai", "how", "to", "use", "the", "a", "an", "for", "best", "what", "is", "can", "you", "with", "in", "on", "of",
            "and", "free", "new", "tool", "tools", "app"}
    words = {w for t in trends or [] for w in re.findall(r"[a-z0-9]+", t.lower()) if w not in stop and len(w) > 2}
    return bool(words & set(re.findall(r"[a-z0-9]+", text.lower())))


def score(it: dict, today: str | None = None, trends: list[str] | None = None) -> float:
    """Higher = better candidate. Fresh, useful to an everyday user, from a high-weight feed, not corporate news."""
    today = today or time.strftime("%Y-%m-%d", time.gmtime())
    day = it.get("published") or it.get("first_seen") or today
    try:
        age = (datetime.strptime(today, "%Y-%m-%d") - datetime.strptime(day, "%Y-%m-%d")).days
    except ValueError:
        age = 30
    if age > 21 or age < -1:
        return 0.0
    text = f"{it['title']} {it.get('summary', '')}"
    s = it.get("weight", 1.0) * (1.0 - age / 24)
    s *= 1 + 0.15 * min(4, len(USEFUL.findall(text)))
    s *= 1 + 0.2 * min(3, len(MASS.findall(text)))
    if len(DEV.findall(text)) >= 2:
        s *= 0.5
    if trend_hit(it["title"], trends):
        s *= 1.4
    if SKIP.search(it["title"]):
        s *= 0.1
    if it.get("release"):   # a GitHub release is mostly fixes: only one with real "Added"/"New" lines counts
        s *= 0.3 if re.search(r"\b(added|new|introduc)", it.get("summary", ""), re.I) else 0.05
        if re.search(r"(alpha|beta|rc|nightly|preview)\.?\d*$", it["title"], re.I):
            s *= 0.2
    if it.get("feed") == "claude-code-changelog" and it.get("added", 0) < 2:
        s *= 0.3
    return round(max(0.0, s), 3)


def candidates(n: int = 10, today: str | None = None, recent: list[str] | None = None, trends: list[str] | None = None) -> list[dict]:
    """recent: item ids of the last Shorts (newest last); their companies score x0.6 so the channel rotates."""
    seen = _load("seen.json", {})
    orgs = [seen[i]["org"] for i in (recent or [])[-2:] if i in seen]
    live = [dict(v, score=round(score(v, today, trends) * (0.6 if v.get("org") in orgs else 1), 3)) for v in seen.values() if not v.get("used")]
    return sorted([x for x in live if x["score"] > 0], key=lambda x: -x["score"])[:n]


def mark_used(iid: str, short_id: str) -> None:
    seen = _load("seen.json", {})
    if iid in seen:
        seen[iid]["used"] = short_id
        _save("seen.json", seen)


# ------------------------------------------------------------------ evergreen fallback
def evergreen(used: list[str]) -> list[dict]:
    """How-to topics from lab/aishift/evergreen.json (each with its official help page), unused first."""
    items = json.loads((HERE / "evergreen.json").read_text())["topics"]
    u = {x.lower() for x in used}
    return [dict(t, id="ev-" + item_id(t["url"]), feed="evergreen", evergreen=True) for t in items if t["topic"].lower() not in u]


def main(argv: list[str]) -> None:
    cmd = argv[0] if argv else "top"
    if cmd == "poll":
        new = poll(force="--force" in argv)
        print(json.dumps([{k: x[k] for k in ("feed", "published", "title", "url")} for x in new], indent=1, ensure_ascii=False))
        print(f"{len(new)} new items", file=sys.stderr)
    elif cmd == "top":
        n = int(argv[1]) if len(argv) > 1 else 10
        for x in candidates(n):
            print(f"{x['score']:.2f}  {x.get('published')}  {x['feed']:<26} {x['title'][:90]}")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
