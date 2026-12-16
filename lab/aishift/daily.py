"""lab/aishift/daily.py: one AI Shift Today Short (YouTube version + Instagram "comment KEYWORD" version).

  python lab/aishift/daily.py --id <id> [--max-usd 0.60] [--url <official page>] [--no-poll] [--evergreen]

watcher (lab/aishift/sources.py, official pages only) -> pick (cheap model: most useful item, keyword, slug) ->
facts from the official page text only, each with a VERBATIM quote that must be found on the page (deterministic) and
claims that add nothing the quote does not say (numbers, prices, plans, dates, regions, "free", "beta"/"rolling out")
-> two independent fact checks (verify2 then verify) -> lab/explain beats/icons/voice/render/checks/judge (+ one repair)
-> an Instagram copy whose last line and takeaway say "Comment KEYWORD for the link" (re-voiced, re-rendered, checked,
no model call). Output: lab/out/explain-<id>/ and lab/out/explain-<id>-ig/, summary in out/aishift/<id>/.
Nothing is published from here. Keys come from the environment only.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
REPO = LAB.parent
EXPLAIN = LAB / "explain"
sys.path[:0] = [str(LAB / "kit"), str(HERE), str(EXPLAIN)]
from llm import BudgetExceeded, Client, StepFailed  # noqa: E402
import sources  # noqa: E402
import suggest  # noqa: E402

_spec = importlib.util.spec_from_file_location("explain_daily", EXPLAIN / "daily.py")
DX = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(DX)
EB = DX.EB
humanize = DX.humanize

KEY = "aishift"
HUB = "https://hub.ammaad.online/go/"
OUT = REPO / "out" / "aishift"
CTA_YT = ""   # hook sprint 2026-12-16: no spoken follow line; the Short ends on the payoff and loops (retention cliff
# at 20-30% and a follow outro that breaks the replay were the views wall on every channel)
NOT_AFFILIATED = "Independent channel, not affiliated with any AI company."
ALLOWED_PARTS = {"hook", "icon", "bignum", "compare", "quote", "takeaway"}
BRAND_WORDS = {"CLAUDE", "CHATGPT", "GPT", "OPENAI", "ANTHROPIC", "GEMINI", "GOOGLE", "CODEX", "DEEPMIND", "COPILOT",
               "HUGGING", "META", "LLAMA", "SORA"}
FORMAT = ("News (one official update: what changed, who gets it exactly as the source says, how to try it in one "
          "concrete step: hook, icon, quote, takeaway; bignum or compare only for a number the official page states) and "
          "How-to (one feature in 2-3 concrete steps from the official help page: hook, icon, quote, takeaway). Never "
          "map, people, timeline, scale or verdict. Icons are generic everyday objects (phone, watch, laptop, folder, chat "
          "bubble, gear, plain terminal window), never a company logo, app icon, mascot or a drawing of a real app screen. "
          "hook.badge: a number from the facts if there is one, else one short word the page itself uses ('BETA', 'PREVIEW'). "
          "HOOK (views sprint 2026-12-16): beat 1 says what the VIEWER can now do, benefit first, in everyday words "
          "('ChatGPT can now ...', 'You can now ...', 'Your phone's Gemini now ...'); never 'X released / announced / launched Y', "
          "never a version number or model id in beat 1. Beat 2 raises the stakes (what this replaces, the old annoying way, "
          "or the catch) without giving the how-to; the how-to step is the payoff in the second half.")

# limits the claim may only state when the quote states them too (the owner's rule: no prices, dates or regions
# unless the source says so)
GUARDED = [
    ("a price", r"[$€£]\s?\d|\bper (month|year|user|seat)\b|\bprice[ds]?\b|\bcosts?\b"),
    ("'free'", r"\bfree\b"),
    ("a plan name", r"\b(free|plus|pro|max|ultra|team|teams|enterprise|business|edu)\s+(plan|plans|users|tier|subscribers)\b"),
    ("a date", r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{1,2}\b|\b(today|tomorrow|next week|this week)\b"),
    ("a country or region", r"\b(us|u\.s\.|usa|united states|uk|eu|europe\w*|india|canada|australia|japan|worldwide|global(ly)?|"
                            r"countries|regions?)\b"),
    ("'everyone'", r"\b(everyone|all users|every user|anyone|every (claude |chatgpt |gemini )?plan|all (paid )?plans)\b"),
]
STAGE_WORDS = ("beta", "preview", "research preview", "rolling out", "gradually", "experimental", "early access", "waitlist")
SPECULATION = re.compile(r"\b(soon|will replace|leak\w*|rumou?r\w*|insiders?|reportedly|could replace|game.?changer|"
                         r"revolution\w*|secret|hack)\b", re.I)


def norm(s: str) -> str:
    s = (s or "").replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("–", "-").replace("—", "-").replace(" ", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def human_date(day: str) -> str:
    try:
        return datetime.strptime(day, "%Y-%m-%d").strftime("%-d %b %Y")
    except (TypeError, ValueError):
        return ""


# ------------------------------------------------------------------ deterministic fact rules
def fact_errors(facts: list[dict], page: str, allowed_urls: set[str]) -> list[str]:
    """Each fact: quote found verbatim on the official page; every number, price, plan, date, region, 'free' or
    'everyone' in the claim also in its quote; a stage word in the quote ('beta', 'rolling out') kept in the claim;
    no speculation; the source URL is the official page itself."""
    P = norm(page)
    errs = []
    for i, f in enumerate(facts, 1):
        c, q = f.get("claim", ""), f.get("quote", "")
        nq, nc = norm(q), norm(c)
        if len(nq) < 12:
            errs.append(f"fact {i}: quote too short; copy a full phrase from the page")
        elif nq.strip(" .\"'") not in P:
            errs.append(f"fact {i}: the quote {q[:80]!r} is not on the official page word for word; copy it exactly")
        if f.get("source_url") not in allowed_urls:
            errs.append(f"fact {i}: source_url must be exactly one of {sorted(allowed_urls)}")
        for n in DX._digits(c):
            if n not in {x for x in DX._digits(q)}:
                errs.append(f"fact {i}: number {n} is not in its quote; only numbers the page states")
        for what, rx in GUARDED:
            if re.search(rx, nc) and not re.search(rx, nq):
                errs.append(f"fact {i}: the claim states {what} but its quote does not; remove it")
        for w in STAGE_WORDS:
            if w in nq and w not in nc and not (w == "gradually" and "rolling out" in nc):
                errs.append(f"fact {i}: the quote says '{w}', so the claim must say '{w}' too")
        if SPECULATION.search(c):
            errs.append(f"fact {i}: no speculation or hype words ({SPECULATION.search(c).group(0)!r})")
    if not 3 <= len(facts) <= 5:
        errs.append("give 3-5 facts")
    return errs


def pick_errors(o: dict, n_items: int, used: dict) -> list[str]:
    errs = []
    for p in o.get("picks") or []:
        if not (isinstance(p.get("n"), int) and 1 <= p["n"] <= n_items):
            errs.append(f"n must be 1..{n_items}")
        kw = p.get("keyword", "")
        if not re.fullmatch(r"[A-Z]{3,10}", kw):
            errs.append(f"keyword {kw!r}: one English word, 3-10 capital letters A-Z")
        elif kw in BRAND_WORDS:
            errs.append(f"keyword {kw!r} is a company or product name; use a plain word for the feature")
        elif kw in used.get("keywords", [])[-30:]:
            errs.append(f"keyword {kw!r} was used recently")
        sl = p.get("slug", "")
        if not (re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+){1,7}", sl) and len(sl) <= 50):
            errs.append(f"slug {sl!r}: 2-8 lowercase words joined by hyphens, at most 50 characters")
        elif sl in used.get("slugs", []):
            errs.append(f"slug {sl!r} already exists")
        if p.get("angle") not in ("news", "howto"):
            errs.append("angle must be news or howto")
    if not o.get("picks"):
        errs.append("give 1-3 picks")
    return errs


def _words(t: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", norm(t))


def verbatim_quote(text: str, facts: list[dict]) -> str | None:
    """The card text itself when it is a verbatim piece of a checked quote; else the clause of a checked quote it
    paraphrases (>= 60% of its words), which then replaces it; None when it matches no quote at all."""
    t = norm(text).strip(" .\"'")
    if t and any(t in norm(f.get("quote", "")) for f in facts):
        return text
    want = set(_words(text))
    best, score = None, 0.0
    for f in facts:
        q = f.get("quote", "").strip()
        for part in [q] + [x.strip() for x in re.split(r"(?<=[.;:!?])\s+|,\s+(?=[a-z])", q) if len(x.split()) >= 4]:
            if not part or len(part) > 160:
                continue
            got = set(_words(part))
            sc = len(want & got) / max(1, len(want | got) ** 0.5 * len(want) ** 0.5)
            if sc > score:
                best, score = part, sc
    return best if best and score >= 0.6 else None


def fix_quote_cards(o: dict, facts: list[dict]) -> None:
    for b in o.get("beats") or []:
        v = b.get("visual") or {}
        if v.get("type") == "quote":
            q = verbatim_quote(v.get("text", ""), facts)
            if q:
                v["text"] = q


def beat_rule_errors(o: dict, facts: list[dict] | None = None) -> list[str]:
    errs = []
    if facts is not None:   # what is shown or said may not claim more than the checked facts (judge: 'every Claude plan')
        ft = norm(" ".join(f["claim"] + " " + f.get("quote", "") for f in facts))
        for i, b in enumerate(o.get("beats") or [], 1):
            v = b.get("visual") or {}
            shown = norm(b.get("say", "") + " " + " ".join(str(x) for k, x in v.items() if k not in ("type", "icon")))
            for what, rx in GUARDED:
                if re.search(rx, shown) and not re.search(rx, ft):
                    errs.append(f"beat {i}: states {what}, which the checked facts do not; remove it")
            if v.get("type") == "quote" and verbatim_quote(v.get("text", ""), facts) is None:
                errs.append(f"beat {i}: a quote card must copy words from one fact's quote exactly (no paraphrase in quotation marks)")
    for i, b in enumerate(o.get("beats") or [], 1):
        t = (b.get("visual") or {}).get("type")
        if t not in ALLOWED_PARTS:
            errs.append(f"beat {i}: visual type {t!r} is not used on this channel; use one of {sorted(ALLOWED_PARTS)}")
        if SPECULATION.search(b.get("say", "")):
            errs.append(f"beat {i}: no speculation or hype words")
    bs = o.get("beats") or []
    if len(bs) > 1 and (bs[1].get("visual") or {}).get("type") == "icon":
        errs.append("beat 2: use a quote, bignum or compare card, not an icon card (its label lands where the hook badge is "
                    "still fading out)")
    for name, spec in (o.get("icons") or {}).items():
        txt = json.dumps(spec).lower()
        if re.search(r"\blogo|brand|app icon|screenshot|interface|\bui\b|mascot", txt):
            errs.append(f"icon {name!r}: no logos, app icons or app screens; draw a generic everyday object")
    if bs:
        b1 = bs[0].get("say", "")
        if re.search(r"\b(releas\w*|announc\w*|launch\w*|introduc\w*|unveil\w*|ships?|shipped)\b", b1, re.I):
            errs.append("beat 1: say what the viewer can now do (benefit first, e.g. 'ChatGPT can now ...'), not that a company "
                        "released or announced something")
        if re.search(r"\b(v?\d+\.\d+(\.\d+)?|gpt-\S+|claude-\S+|gemini-\S+)\b", b1, re.I):
            errs.append("beat 1: no version number or model id in the hook; name the product in everyday words")
    said = [" ".join(re.findall(r"[a-z0-9]+", x.lower())[:5]) for b in bs
            for x in re.split(r"(?<=[.?!])\s+", b.get("say", "")) if len(x.split()) >= 5]
    rep = sorted({x for x in said if said.count(x) > 1})
    if rep:
        errs.append(f"a sentence is said twice (cut the repeat): {rep[0]!r}")
    allt = " ".join([o.get("title", ""), o.get("hook_title", ""), o.get("description", "")] + [b.get("say", "") for b in o.get("beats") or []])
    if SPECULATION.search(allt):
        errs.append(f"no speculation or hype words ({SPECULATION.search(allt).group(0)!r})")
    return errs


def install_channel_rules() -> None:
    """Register the channel with the explain engine and add this channel's beat rules to its checks."""
    DX.FORMATS[KEY] = FORMAT
    DX.CTA[KEY] = CTA_YT
    if getattr(DX.beats_check, "_aishift", False):
        return
    base = DX.beats_check

    def beats_check(key, cfg, facts, q, icon_names=None):
        inner = base(key, cfg, facts, q, icon_names)

        def check(o):
            return inner(o) + (beat_rule_errors(o, facts) if key == KEY else [])
        return check
    beats_check._aishift = True
    DX.beats_check = beats_check
    draw = DX.draw_icon

    def draw_icon(cli, name, what):
        return draw(cli, name, f"{what} (a generic everyday object: never a company logo, brand mark, app icon, mascot or app screen)")
    DX.draw_icon = draw_icon


# ------------------------------------------------------------------ item -> official page text
def page_for(item: dict) -> tuple[str, str]:
    """(url to cite, page text). Anchored release-note sections are cut to their own section; the feed's own summary
    is appended (it is the publisher's text too)."""
    url = item["url"]
    base = url.split("#")[0]
    if item.get("feed") == "claude-code-changelog":
        st, raw = sources.get("https://code.claude.com/docs/en/changelog.md")
        m = re.search(rf"^\*\*{re.escape(item.get('version', ''))}\*\*\s*$(.*?)(?=^\*\*\d+\.\d+\.\d+\*\*\s*$|\Z)", raw, re.M | re.S)
        text = (m.group(1) if m else "")
        text = re.sub(r"[*`\\]", "", text)
        return url, re.sub(r"\s+", " ", text) + " " + item.get("summary", "")
    st, raw = sources.get(base, browser=True)
    if st != 200:
        if item.get("summary"):
            return url, item.get("title", "") + ". " + item["summary"]
        raise StepFailed(f"official page did not load ({st}): {base}")
    text = sources.page_text(raw)
    if "#" in url and item.get("summary"):   # one dated section of a long page
        text = item["summary"]
    else:
        t0 = norm(text).find(norm(item.get("title", ""))[:40]) if item.get("title") else -1
        if t0 > 0:
            text = text[max(0, t0 - 200):]
    return url, (item.get("title", "") + ". " + text[:14000] + " " + item.get("summary", "")).strip()


# ------------------------------------------------------------------ steps
FACTS = {"type": "object", "required": ["facts", "how_to_try", "who"], "properties": {
    "facts": {"type": "array", "items": {"type": "object", "required": ["claim", "quote", "source_url"], "properties": {
        "claim": {"type": "string"}, "quote": {"type": "string"}, "source_url": {"type": "string"}}}},
    "how_to_try": {"type": "string"}, "who": {"type": "string"}}}
PICK = {"type": "object", "required": ["picks"], "properties": {"picks": {"type": "array", "items": {
    "type": "object", "required": ["n", "angle", "keyword", "slug", "topic"], "properties": {
        "n": {"type": "integer"}, "angle": {"type": "string"}, "keyword": {"type": "string"}, "slug": {"type": "string"},
        "topic": {"type": "string"}, "why": {"type": "string"}}}}}}


def pick(cli, items: list[dict], used: dict, trends: list[str] | None = None) -> list[dict]:
    hot = ("\nWhat people are searching for right now (YouTube/Google autocomplete): " + "; ".join(trends[:12]) +
           ". Prefer a candidate that answers one of these searches.\n") if trends else ""
    lines = [f"{i}. [{it.get('org')}, {it.get('published') or 'undated'}] {it['title']} :: {(it.get('summary') or '')[:300]}"
             for i, it in enumerate(items, 1)]
    got = DX.step_fb(cli, "topic", (
        "You choose today's 25-second Short for AI Shift Today, a channel that tells everyday users of ChatGPT, Claude and "
        "Gemini what just changed and how to use it. Candidates (from the companies' own pages):\n" + "\n".join(lines) +
        "\n" + hot + "\nPick up to 3, best first: a change an ordinary user (student, office worker, small business, developer at most "
        "for one pick) can try or will notice, explained from the official page alone. Views come from MASS interest: a new "
        "thing the ChatGPT, Gemini or Claude app can do on a phone or in the browser (voice, images, video, memory, search, "
        "shopping, homework, writing) beats any developer, API, SDK, CLI or coding-tool change; pick a developer item only "
        "when nothing else is usable. Skip corporate news, partnerships, "
        "funding, admin-only or enterprise-only settings, deprecations, research papers, case studies about one customer, "
        "and fix-only releases. For each: n (its number), angle (news or howto), topic (<= 60 chars, names the product and "
        "the change), keyword (one plain English word in CAPITALS, 3-10 letters, that a viewer comments to get the link: "
        "the feature in one word, e.g. WATCH, SKILLS, MEMORY; never a company or product name), slug (the hub page "
        "address: 2-8 lowercase words with hyphens, <= 50 chars, e.g. 'claude-apple-watch'), why (one line)."),
        PICK, max_tokens=1500, check=lambda o: pick_errors(o, len(items), used))
    return got["picks"][:3]


def facts_for(cli, item: dict, topic: str, res: dict) -> tuple[list[dict], dict, str]:
    url, page = page_for(item)
    allowed = {url}
    res.setdefault("pages", []).append({"url": url, "chars": len(page)})
    rules = "Channel rules:\n" + (EXPLAIN / "channels" / KEY / "beliefs.md").read_text()
    p = (f"{rules}\n\nTopic: {topic}\nOfficial page ({url}), the ONLY source you may use:\n<<<\n{page[:14000]}\n>>>\n\n"
         "Give 3-5 facts for a 25-second Short. Each fact: claim = one short plain sentence a viewer understands; quote = "
         "the exact words from the page above that state it (copy them character for character, 12-200 characters, one "
         "sentence or phrase); source_url = " + url + ". A claim says nothing its quote does not: no price, plan, date, "
         "country, region, 'free' or 'everyone' unless the quote says it; keep 'beta', 'preview' or 'rolling out' when the "
         "quote says it; numbers exactly as the quote gives them; no opinions or predictions. how_to_try: one concrete step "
         "from the page (or '' if the page gives none). who: who gets it, in the page's words (or '' if it does not say).")
    got = cli.json_step("facts", p, FACTS, max_tokens=3000, check=lambda o: fact_errors(o["facts"], page, allowed))
    for attempt in (1, 2):
        doubts = check_facts(cli, topic, got["facts"], rules, res)
        if not doubts:
            pub = sources.official(url) or item.get("org") or "Official page"
            return [{**f, "source_name": pub} for f in got["facts"]], got, page
        if attempt == 1:
            got = cli.json_step("facts", p + "\n\nFact checkers objected to your last facts:\n" + json.dumps(doubts, ensure_ascii=False)
                                + "\nRemove or correct every doubted fact.", FACTS, max_tokens=3000,
                                check=lambda o: fact_errors(o["facts"], page, allowed))
    raise StepFailed(f"fact doubts remain: {doubts[:3]}")


VSCHEMA = DX.VSCHEMA


def check_facts(cli, topic, facts, rules, res) -> list[dict]:
    lines = [f"{i}. CLAIM: {f['claim']}\n   QUOTE from the official page: \"{f['quote']}\"" for i, f in enumerate(facts, 1)]
    doubts = []
    for step in ("verify2", "verify"):
        items = cli.json_step(step, (
            f"You are a strict fact checker for a short video about: {topic}.\n{rules}\n"
            "Each claim must say no more than its quote from the company's official page supports: agree=false if it adds or "
            "changes a number, price, plan, date, country/region, 'free', 'everyone' or availability; drops 'beta', 'preview' "
            "or 'rolling out'; overstates (a test becomes a launch, some users become all users); or speculates. Rewording is "
            "fine. If unsure, agree=false. Short note.\n" + "\n".join(lines)), VSCHEMA, max_tokens=4000)["items"]
        if sorted(x["n"] for x in items) != list(range(1, len(facts) + 1)):
            raise StepFailed(f"{step} did not check every fact")
        doubts += [{"by": step, "fact": facts[x["n"] - 1]["claim"], "note": x["note"]} for x in items if not x["agree"]]
        if doubts:
            break
    res.setdefault("fact_checks", []).append({"topic": topic, "doubts": doubts})
    return doubts


def description_tail(pub: str, day: str, src_url: str, as_of: str, hub: str) -> str:
    """Starts with '\n\nSources:' so lab/explain's repair step strips it before rewriting the description."""
    return (f"\n\nSources:\n- {pub} ({human_date(day)}): {src_url}\n\nAs of {as_of}.")   # the go/ page (hub) is not built yet; the channel footer says the rest


# ------------------------------------------------------------------ Instagram copy
def ig_variant(d: dict, keyword: str) -> dict:
    """Same Short; the last line says 'Comment KEYWORD for the link.' instead of the follow line (spoken + captioned)
    and the end card shows 'Comment KEYWORD for the link' where the comment question usually is. The takeaway card
    keeps its how-to text. Instagram only (YouTube has no DMs)."""
    ig = json.loads(json.dumps(d))
    ig["id"] = d["id"] + "-ig"
    last = ig["beats"][-1]
    line = f"Comment {keyword.capitalize()} for the link."
    say = last["say"].strip()
    say = say[: -len(CTA_YT)].rstrip() if CTA_YT and say.endswith(CTA_YT) else say
    last["say"] = (say + " " + line).strip()
    ig["end_question"] = ""
    ig["endcard_line"] = f"Comment {keyword} for the link"
    ig["ig_keyword_line"] = line
    return ig


def build_only(did: str) -> dict:
    p = subprocess.run([sys.executable, str(EXPLAIN / "build.py"), did, "all"], capture_output=True, text=True)
    out = LAB / "out" / f"explain-{did}"
    if p.returncode:
        raise StepFailed(f"build failed for {did}: {(p.stderr or p.stdout)[-1200:]}")
    checks = json.loads((out / "checks.json").read_text())
    return {"checks_pass": bool(checks["_all_ok"]),
            "checks_failed": {k: v["value"] for k, v in checks.items() if not k.startswith("_") and not v["ok"]}}


# ------------------------------------------------------------------ run
def used_state() -> dict:
    f = HERE / "used.json"
    return json.loads(f.read_text()) if f.exists() else {"topics": [], "keywords": [], "slugs": [], "items": []}


def run(a) -> dict:
    install_channel_rules()
    cfg, text = DX.brief(KEY)
    did = a.id
    out = LAB / "out" / f"explain-{did}"
    cli = Client(out, max_usd=a.max_usd)
    res: dict = {"id": did, "channel": KEY, "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rejected": []}
    used = used_state()
    trends: list[str] = []
    if a.url:
        pub = sources.official(a.url)
        if not pub:
            raise StepFailed(f"{a.url} is not an official company page")
        items = [{"url": a.url, "title": a.topic or "", "summary": "", "org": pub, "feed": "manual",
                  "published": time.strftime("%Y-%m-%d", time.gmtime())}]
    else:
        if not a.no_poll:
            res["new_items"] = len(sources.poll())
        trends = suggest.new_topics(KEY, 12) if not a.evergreen else []
        res["trends"] = trends
        items = [] if a.evergreen else [x for x in sources.candidates(10, recent=used["items"], trends=trends) if x["id"] not in used["items"]]
        if len(items) < 2:
            items += sources.evergreen(used["topics"])[:6]
            res["evergreen_fallback"] = True
    picks = pick(cli, items, used, trends)
    picks = picks[getattr(a, "nth", 0):] or picks
    for pk in picks:
        item = items[pk["n"] - 1]
        try:
            facts, extra, page = facts_for(cli, item, pk["topic"], res)
            topic = {"topic": pk["topic"], "format": pk["angle"]}
            beats = DX.write_beats(cli, KEY, cfg, text + f"\nOfficial page date: {item.get('published') or 'not stated'}. "
                                   f"How to try it (from the page): {extra.get('how_to_try') or 'not stated'}. Who gets it: "
                                   f"{extra.get('who') or 'not stated'}.\nA quote card's text must be copied exactly from one of "
                                   "these official quotes (a whole quote or a piece of it, word for word): "
                                   + json.dumps([f["quote"] for f in facts], ensure_ascii=False), topic, facts, None, False)
            fix_quote_cards(beats, facts)
            break
        except StepFailed as e:
            res["rejected"].append({"topic": pk["topic"], "why": str(e)[:400]})
            print("rejected", pk["topic"], str(e)[:200], flush=True)
    else:
        raise StepFailed(f"no pick passed: {res['rejected']}")
    icons = {}
    for name, spec in list((beats.get("icons") or {}).items())[:2]:
        what = spec.get("what") if isinstance(spec, dict) else str(spec)
        looks = spec.get("looks", "") if isinstance(spec, dict) else ""
        pic = DX.checked_icon(cli, name, what or name, out, res, KEY, looks)
        if pic is not None:
            icons[name] = pic
            continue
        label = (spec.get("label") if isinstance(spec, dict) else "") or (what or name)
        for b in beats["beats"]:
            v = b.get("visual") or {}
            if v.get("icon") == name:
                v["namecard"] = label[:24]
    day = item.get("published") or time.strftime("%Y-%m-%d", time.gmtime())
    src_url = facts[0]["source_url"]
    pub = sources.official(src_url) or item.get("org")
    sources_l = [{"name": f"{pub}: {item.get('title') or pk['topic']}"[:120], "url": src_url, "publisher": f"{pub}, {human_date(day)}"}]
    as_of = human_date(time.strftime("%Y-%m-%d", time.gmtime()))
    hub = HUB + pk["slug"]
    desc_tail = description_tail(pub, day, src_url, as_of, hub)
    d = {"id": did, "channel": KEY, "channel_name": cfg["name"], "topic": pk["topic"], "format": pk["angle"],
         "title": beats["title"][:90], "description": beats["description"].strip() + desc_tail, "hashtags": beats["hashtags"][:7],
         "sources": sources_l, "hook_title": beats["hook_title"], "beats": beats["beats"], "icons": icons,
         "facts": [{"claim": f["claim"], "source_name": pub, "source_url": f["source_url"], "quote": f["quote"]} for f in facts],
         "quran": None, "accent2": beats.get("accent2") or "#F5F7FA", "end_question": humanize.fix(beats.get("end_question") or ""),
         "aishift": {"keyword": pk["keyword"], "slug": pk["slug"], "hub_url": hub, "item_url": item["url"], "item_title": item.get("title"),
                     "source_date": day, "as_of": time.strftime("%Y-%m-%d", time.gmtime()), "who": extra.get("who", ""),
                     "how_to_try": extra.get("how_to_try", ""), "angle": pk["angle"], "org": item.get("org"),
                     "evergreen": bool(item.get("evergreen")), "not_affiliated": NOT_AFFILIATED}}
    humanize.clean_data(d)
    errs = EB.layout_errors(d, cfg)
    if errs:
        raise StepFailed(f"layout after icons: {errs[:4]}")
    (EXPLAIN / f"{did}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False))
    res.update({"topic": pk["topic"], "keyword": pk["keyword"], "slug": pk["slug"], "item": item["url"], "data_file": f"lab/explain/{did}.json"})
    return finish(cli, out, d, cfg, text, res, a, used, item, pk)


def resume(a) -> dict:
    """Re-render a saved Short (lab/explain/<id>.json) after a crash: no topic/facts/script spend, judge (+repair) only."""
    install_channel_rules()
    cfg, text = DX.brief(KEY)
    d = json.loads((EXPLAIN / f"{a.id}.json").read_text())
    out = LAB / "out" / f"explain-{a.id}"
    cli = Client(out, max_usd=a.max_usd)
    s = d["aishift"]
    res = {"id": a.id, "channel": KEY, "resumed": True, "topic": d["topic"], "keyword": s["keyword"], "slug": s["slug"],
           "item": s["item_url"], "data_file": f"lab/explain/{a.id}.json"}
    pk = {"topic": d["topic"], "keyword": s["keyword"], "slug": s["slug"]}
    return finish(cli, out, d, cfg, text, res, a, used_state(), {"url": s["item_url"], "evergreen": s.get("evergreen")}, pk)


def judge_facts(facts: list[dict]) -> list[dict]:
    """The judge sees each claim WITH the official page's exact words, so a verbatim quote card is not mistaken for a
    paraphrase (it only saw the claims before and blocked real quotes)."""
    return [{**f, "claim": f"{f['claim']} [official page wording, checked by code: \"{f['quote']}\"]"} for f in facts]


def finish(cli, out, d, cfg, text, res, a, used, item, pk) -> dict:
    did = d["id"]
    s = d["aishift"]
    desc_tail = description_tail(d["sources"][0]["publisher"].split(",")[0], s["source_date"], d["sources"][0]["url"],
                                 human_date(s["as_of"]), s["hub_url"])
    rules = "Channel rules:\n" + (EXPLAIN / "channels" / KEY / "beliefs.md").read_text() + \
        ("\nAlso blocking: a logo or brand mark of an AI company or AI product (OpenAI, Anthropic, Claude, ChatGPT, Google, "
                 "Gemini...), an app screen or menu drawn as if real, words in quotation marks that are not the source's own "
                 "words, or a claim not in the checked facts. NOT blocking: the end card's small YouTube, Instagram and "
                 "Facebook marks next to this channel's own handles, and the end card's comment question shown in quotation "
                 "marks (it is the channel's own question to viewers; standard on every channel).")
    DX.build_and_judge(cli, out, d, judge_facts(d["facts"]), rules, res)
    if not res["pass"]:
        res["first_try"] = {k: res[k] for k in ("judge", "checks_pass", "checks_failed")}
        fixed = DX.repair(cli, KEY, cfg, text, d, d["facts"], None, res)
        fix_quote_cards(fixed, d["facts"])
        humanize.clean_data(fixed)
        d.update({k: fixed[k] for k in ("hook_title", "beats") if k in fixed})
        d["title"] = fixed.get("title", d["title"])[:90]
        if fixed.get("description"):
            d["description"] = fixed["description"].split("\n\nSources:")[0].strip() + desc_tail
        errs = EB.layout_errors(d, cfg)
        if errs:
            raise StepFailed(f"layout after repair: {errs[:4]}")
        (EXPLAIN / f"{did}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False))
        res["repaired"] = True
        DX.build_and_judge(cli, out, d, judge_facts(d["facts"]), rules, res)
    if res["pass"] and not a.no_ig:
        ig = ig_variant(d, pk["keyword"])
        errs = EB.layout_errors(ig, cfg)
        if errs:
            res["ig"] = {"error": f"layout: {errs[:3]}"}
        else:
            (EXPLAIN / f"{ig['id']}.json").write_text(json.dumps(ig, indent=1, ensure_ascii=False))
            try:
                res["ig"] = {"id": ig["id"], **build_only(ig["id"])}
            except StepFailed as e:
                res["ig"] = {"error": str(e)[:600]}
    if res["pass"]:
        used["topics"].append(pk["topic"])
        used["keywords"].append(pk["keyword"])
        used["slugs"].append(pk["slug"])
        used["items"].append(item.get("id", item["url"]))
        (HERE / "used.json").write_text(json.dumps(used, indent=1, ensure_ascii=False))
        if item.get("id") and not item.get("evergreen"):
            sources.mark_used(item["id"], did)
    return res


def go_row(d: dict) -> dict:
    """The hub landing-page row (main repo table go_pages, see docs/research/aishift-wiring.md) for this Short:
    3-line summary from the checked facts, the official link(s), sources with their quotes, dates, keyword."""
    a = d["aishift"]
    links = [{"label": f"{s.get('publisher', '').split(',')[0] or 'Official page'}: {a.get('item_title') or d['topic']}"[:120], "url": s["url"]}
             for s in d.get("sources") or []]
    if a.get("item_url") and a["item_url"] not in [x["url"] for x in links]:
        links.append({"label": "Official announcement", "url": a["item_url"]})
    return {"slug": a["slug"], "channel": d["channel"], "keyword": a["keyword"], "title": d["title"],
            "summary": [f["claim"] for f in d["facts"][:3]], "how_to_try": a.get("how_to_try") or None, "who": a.get("who") or None,
            "official_links": links, "sources": [{"url": f["source_url"], "quote": f["quote"], "publisher": f["source_name"]} for f in d["facts"]],
            "source_date": a["source_date"], "as_of": a["as_of"], "not_affiliated": a["not_affiliated"], "content_id": d["id"],
            "youtube_id": None, "ig_media_id": None, "fb_video_id": None, "correction": None}


def collect(did: str, res: dict) -> None:
    """Copy the finished files to out/aishift/<id>/ (git-ignored)."""
    dst = OUT / did
    dst.mkdir(parents=True, exist_ok=True)
    yt, ig = LAB / "out" / f"explain-{did}", LAB / "out" / f"explain-{did}-ig"
    for src, name in ((yt / "final.mp4", "youtube.mp4"), (ig / "final.mp4", "instagram.mp4"), (yt / "sheet.jpg", "sheet.jpg"),
                      (yt / "frame0.png", "frame0.png"), (EXPLAIN / f"{did}.json", "data.json"), (yt / "costs.json", "costs.json")):
        if src.exists():
            shutil.copyfile(src, dst / name)
    (dst / "result.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    if res.get("pass") and (EXPLAIN / f"{did}.json").exists():
        (dst / "go_page.json").write_text(json.dumps(go_row(json.loads((EXPLAIN / f"{did}.json").read_text())), indent=1, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--max-usd", type=float, default=0.60)
    ap.add_argument("--url", default="", help="force one official page")
    ap.add_argument("--topic", default="", help="title for --url")
    ap.add_argument("--no-poll", action="store_true")
    ap.add_argument("--evergreen", action="store_true")
    ap.add_argument("--nth", type=int, default=0, help="skip the first N picks (parallel samples pick different items)")
    ap.add_argument("--no-ig", action="store_true")
    ap.add_argument("--resume", action="store_true", help="re-render the saved lab/explain/<id>.json (no new script)")
    a = ap.parse_args()
    out = LAB / "out" / f"explain-{a.id}"
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    try:
        res = resume(a) if a.resume else run(a)
    except (BudgetExceeded, StepFailed, Exception) as e:
        res = {"id": a.id, "channel": KEY, "pass": False, "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-2000:]}
    costs = json.loads((out / "costs.json").read_text()) if (out / "costs.json").exists() else []
    res["usd"] = round(sum(c.get("usd", 0) for c in costs), 4)
    res["usd_by_step"] = {}
    for c in costs:
        res["usd_by_step"][c.get("step", "?")] = round(res["usd_by_step"].get(c.get("step", "?"), 0) + c.get("usd", 0), 4)
    res["seconds"] = round(time.time() - t0, 1)
    if res.get("pass") and res.get("icon_checks"):
        d = json.loads((EXPLAIN / f"{a.id}.json").read_text())
        DX.save_icons(KEY, d.get("icons") or {}, res["icon_checks"])
    (out / "result.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    collect(a.id, res)
    print(json.dumps({k: v for k, v in res.items() if k != "trace"}, indent=1, ensure_ascii=False))
    sys.exit(0 if res.get("pass") else 1)


if __name__ == "__main__":
    main()
