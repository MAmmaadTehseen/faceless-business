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
          "concrete step ONLY when a checked fact states that step: hook, icon, quote, takeaway; bignum or compare only for a "
          "number the official page states) and How-to (one feature in 2-3 concrete steps, each one stated by a checked fact: "
          "hook, icon, quote, takeaway). A step, button, menu or setting no checked fact names is never said or shown; the "
          "headline promises only what a fact says, in the facts' own words (no 'one tap', 'instantly', 'automatically'). Never "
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


# ------------------------------------------------------------------ claims vs the checked facts (free, pre-render)
# Zero-reject sprint 2026-12-17: the final judge blocked Shorts whose headline or how-to step said more than the checked
# facts: "CHATGPT CAN NOW RUN YOUR DEALS" (49762846650), "YOUR AI CAN NOW ANSWER YOUR EMAIL" (49950304977), "open Plugins
# in ChatGPT and enable Real Estate Agent", "select Talk to Claude" (49752024795), "Open the chat panel" (49293373053),
# "one tap". The headline's promise and every instruction the viewer is told to follow must use the facts' own words.
FILLER = set("""a an the and or but so to of in on at by for from with into onto over under about as than then just now new
only also still even more most very really not no yes this that these those it its itself you your yours yourself we our us
they them their he she his her i me my one's can could will would should may might must do does did done be is are was were
been being am get gets got getting have has had having make makes made making take takes took taken taking use uses used
using let lets help helps helped way ways thing things something anything everything here there what which who whom whose
when where why how all any each every some many much few other another same own up out off back down again once don't can't
won't doesn't isn't aren't become becomes became real ai try go head turn set sign log switch""".split())
# (the last verbs are generic: for 'go to Settings' or 'turn on Memory' the object is what must come from the facts)
UI_VERBS = {"open", "enable", "disable", "tap", "click", "select", "choose", "toggle", "turn", "switch", "go", "head",
            "navigate", "install", "download", "update", "sign", "log", "press", "type", "hover", "upload", "find", "browse",
            "visit", "ask", "search", "pick", "add", "connect", "set", "claim", "forward", "make", "create", "try"}
LEAD_INS = re.compile(r"^(?:(?:then|just|now|first|next|and|or|so|simply|also|please|you|to try it|try it|to start)\b[\s,]*)+")
MODAL = re.compile(r"\b(can now|can|now|lets you|let you|helps you|help you|will)\b")
ABSOLUTE = re.compile(r"\bone (tap|click|step|button|swipe)\b|\binstant(ly)?\b|\bautomatic(ally)?\b|\bin seconds\b|"
                      r"\bno setup\b|\beffortless(ly)?\b")
_SUFFIXES = ("ations", "ation", "ings", "ing", "ers", "er", "ies", "ied", "es", "ed", "ly", "s", "e", "y")


def _stem(w: str) -> str:
    for suf in _SUFFIXES:
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: -len(suf)]
            break
    return w[:-1] if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "aeiou" else w   # shipp -> ship, runn -> run


def _content(text: str) -> list[str]:
    """Plain content words: lower case, possessives and hyphens split off, no numbers (other checks own numbers)."""
    ws = re.findall(r"[a-z0-9]+(?:'[a-z]+)?", norm(text).replace("-", " "))
    ws = [w[:-2] if w.endswith("'s") else w for w in ws]
    return [w for w in ws if w not in FILLER and not re.search(r"\d", w)]


def unsupported(text: str, facts: list[dict]) -> list[str]:
    """Content words of `text` that no checked fact (claim or verbatim quote) contains, inflections allowed."""
    vocab = set(_content(" ".join(f.get("claim", "") + " " + f.get("quote", "") for f in facts)))
    stems = {_stem(v) for v in vocab} | vocab
    out = []
    for w in _content(text):
        if w not in vocab and _stem(w) not in stems and w not in out:
            out.append(w)
    return out


def _clauses(text: str) -> list[str]:
    return [LEAD_INS.sub("", c.strip(" \"'()")) for c in re.split(r"[.!?;:,\"]|\s+(?:and|or|then)\s+", norm(text)) if c.strip()]


def claim_errors(o: dict, facts: list[dict]) -> list[str]:
    """The headline (hook_title, and beat 1's 'X can now ...') and every step the viewer is told to do (open, tap,
    select, enable, ask ... in the narration or on a card) use only words the checked facts contain."""
    errs = []
    fix = "say only what a checked fact says, in the facts' own words, or leave it out"
    bs = o.get("beats") or []
    heads = [("headline", o.get("hook_title", ""), True)] + ([("beat 1", bs[0].get("say", ""), False)] if bs else [])
    for where, t, whole in heads:
        m = MODAL.search(norm(t))
        part = re.split(r"[.!?;:,]", norm(t)[m.end():])[0] if m else (norm(t) if whole else "")
        bad = unsupported(part, facts)
        if bad:
            errs.append(f"{where} {t!r}: {', '.join(repr(w) for w in bad)} is not in the checked facts; {fix}")
    for i, b in enumerate(bs, 1):
        v = b.get("visual") or {}
        texts = [b.get("say", "")] + [str(v.get(k) or "") for k in ("label", "text") if not (k == "text" and v.get("type") == "quote")]
        for t in texts:
            for c in _clauses(t):
                ws = c.split()
                if ws and ws[0] in UI_VERBS:
                    bad = unsupported(c, facts)
                    if bad:
                        errs.append(f"beat {i}: the step {c!r} is not in the checked facts ({', '.join(repr(w) for w in bad)}); "
                                    "give only a step a fact states, in its words, or drop the step")
    ft = norm(" ".join(f.get("claim", "") + " " + f.get("quote", "") for f in facts))
    for where, t in [("title", o.get("title", "")), ("headline", o.get("hook_title", ""))] + \
            [(f"beat {i}", b.get("say", "") + " " + str((b.get("visual") or {}).get("text") or "") + " " +
              str((b.get("visual") or {}).get("label") or "")) for i, b in enumerate(bs, 1)]:
        m = ABSOLUTE.search(norm(t))
        if m and m.group(0) not in ft:
            errs.append(f"{where}: {m.group(0)!r} is a promise the checked facts do not make; remove it")
    return errs


def how_to_try_line(how: str, facts: list[dict]) -> str:
    """The page's how-to step goes to the writer only when the checked facts contain it; otherwise the writer is told
    there is no checked step (the unchecked how_to_try was where most blocked instructions came from)."""
    if how and not unsupported(how, facts):
        return f"How to try it (in the checked facts): {how}"
    return ("How to try it: no step is in the checked facts, so give NO how-to step (no open, tap, select, enable or click "
            "instruction, no menu or button name); end on what the viewer can now do")


def cut_words(s: str, n: int) -> str:
    """At most n characters, cut at a word boundary (a single longer word is kept whole: never cut mid-word)."""
    s = str(s or "").strip()
    if len(s) <= n:
        return s
    head = s[: n + 1]
    return head.rsplit(" ", 1)[0].rstrip(" ,;:-") if " " in head else s.split()[0]


# ------------------------------------------------------------------ acting panel labels (split scenes)
# lab/explain/acting.py cuts a planner's panel label at 9 characters mid-word ('LOOK FIRST' -> 'LOOK FIRS', 'PRINT/SHIP'
# -> 'PRINTSHIP'), and Scene.tsx drew the plate centred on the actor even past its panel or the frame ('3RD PARTY' ran
# over 'NO TRACK', run 49293373053). AI Shift keeps whole words (install_acting_labels), Scene.tsx keeps every plate
# inside its own panel (shrinking a long one), and label_layout_errors() proves it on the real acting.layout() positions
# before the render; a label that still cannot fit fails the try there, never on screen.
LABEL_CHARS, LABEL_WORD_MAX = 12, 18
LABEL_SIZE, LABEL_MIN, LABEL_EM, LABEL_PAD, LABEL_MARGIN = 50, 34, 0.68, 48, 12   # same numbers as Scene.tsx SplitChrome
FRAME_W = 1080


def label_text(s) -> str:
    """Upper-case label of whole words, at most LABEL_CHARS characters; a single longer word (<= LABEL_WORD_MAX) is kept
    whole and the plate shrinks for it; '' when nothing fits."""
    words = re.sub(r"[^A-Z0-9&'-]+", " ", str(s or "").upper()).split()
    out = ""
    for w in words:
        nxt = f"{out} {w}".strip()
        if len(nxt) > LABEL_CHARS:
            break
        out = nxt
    return out or (words[0] if words and len(words[0]) <= LABEL_WORD_MAX else "")


def label_plate(label: str, px: float, pw: float, label_x: float | None) -> tuple[float, float, float]:
    """(font size, plate left, plate width) of a split panel's label exactly as Scene.tsx draws it."""
    room = pw - 2 * LABEL_MARGIN
    size = min(LABEL_SIZE, (room - LABEL_PAD) / max(1, len(label) * LABEL_EM))
    w = len(label) * size * LABEL_EM + LABEL_PAD
    cx = px + pw / 2 if label_x is None else label_x
    cx = min(max(cx, px + LABEL_MARGIN + w / 2), px + pw - LABEL_MARGIN - w / 2)
    return size, cx - w / 2, w


def label_layout_errors(lay: dict) -> list[str]:
    """Every split-scene label inside its own panel and the frame, readable (>= LABEL_MIN px), no two overlapping."""
    errs = []
    for i, sc in enumerate(lay.get("scenes") or [], 1):
        if len(sc.get("panels") or []) < 2:
            continue   # Scene.tsx draws panel labels only in split scenes
        rects = []
        for pn in sc["panels"]:
            if not pn.get("label"):
                continue
            size, x, w = label_plate(pn["label"], pn["x"], pn["w"], pn.get("labelX"))
            if size < LABEL_MIN:
                errs.append(f"scene {i}: label {pn['label']!r} needs {size:.0f} px to fit its panel (min {LABEL_MIN})")
            if x < max(0, pn["x"]) - 0.5 or x + w > min(FRAME_W, pn["x"] + pn["w"]) + 0.5:
                errs.append(f"scene {i}: label {pn['label']!r} runs outside its panel or the frame")
            rects.append((x, x + w, pn["label"]))
        rects.sort()
        for (a0, a1, la), (b0, b1, lb) in zip(rects, rects[1:]):
            if a1 > b0:
                errs.append(f"scene {i}: labels {la!r} and {lb!r} overlap")
    return errs


def install_acting_labels() -> None:
    """Wrap lab/explain/acting.py (not edited: it belongs to the explain engine) so AI Shift's acting plans keep whole-word
    labels and are checked against the drawn label plates before any render."""
    import acting
    if getattr(acting.plan, "_aishift", False):
        return
    base_clean, base_fb, base_plan = acting.clean, acting.fallback, acting.plan

    def by_beat(plan: dict) -> dict:
        got = {}
        for s in plan.get("scenes") or []:
            try:
                got.setdefault(int(s.get("beat", 0)) - 1, s)
            except (TypeError, ValueError, AttributeError):
                continue
        return got

    def fallback(d: dict) -> dict:
        fb = base_fb(d)
        for sc, b in zip(fb["scenes"], d["beats"]):
            v = b.get("visual") or {}
            if len(sc["panels"]) == 2:
                c = list(v.get("countries") or []) + ["A", "B"]
                src = [(v.get("a") or {}).get("label") or c[0], (v.get("b") or {}).get("label") or c[1]]
                for pn, s in zip(sc["panels"], src):
                    pn["label"] = label_text(s)
        return fb

    def clean(plan: dict, d: dict) -> dict:
        res = base_clean(plan, d)
        raw, fb = by_beat(plan), None
        for i, sc in enumerate(res["scenes"]):
            src = (raw.get(i) or {}).get("panels") if isinstance(raw.get(i), dict) else None
            if not src:
                fb = fb or fallback(d)
                src = fb["scenes"][i]["panels"]
            for pn, s in zip(sc["panels"], src[:2]):
                pn["label"] = label_text(s.get("label") if isinstance(s, dict) else "")
        return res

    def plan(d: dict, out, max_usd: float = 0.05, use_model: bool = True) -> dict:
        if d.get("dialogue"):   # two-character explainer: the same two people talk in every scene (no model call)
            res = clean(dialogue_plan(d), d)
            res["planner"] = "dialogue"
        else:
            res = base_plan(d, out, max_usd, use_model)
        n = len(d["beats"])
        lay = acting.layout(res, [(k * 90, (k + 1) * 90) for k in range(n)], d["id"], [None] * n)
        errs = label_layout_errors(lay)
        if errs:
            raise StepFailed(f"acting labels do not fit (pre-render check): {errs[:3]}")
        return res

    plan._aishift = True
    acting.clean, acting.fallback, acting.plan = clean, fallback, plan


def beat_rule_errors(o: dict, facts: list[dict] | None = None) -> list[str]:
    errs = []
    if facts is not None:   # what is shown or said may not claim more than the checked facts (judge: 'every Claude plan')
        errs += claim_errors(o, facts)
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
    install_acting_labels()
    if not getattr(DX.length_rules, "_aishift", False):
        base_lr = DX.length_rules

        def length_rules(cfg):
            mode, nb, rule = base_lr(cfg)
            return (mode, "6-8", rule) if EXPLAINER["on"] and key_is_explainer(cfg) else (mode, nb, rule)
        length_rules._aishift = True
        DX.length_rules = length_rules
    if getattr(DX.beats_check, "_aishift", False):
        return
    base = DX.beats_check

    def beats_check(key, cfg, facts, q, icon_names=None):
        inner = base(key, cfg, facts, q, icon_names)

        def check(o):
            pre = []
            if key == KEY and EXPLAINER["on"]:
                pre = spoken_errors(o)   # before humanize strips the brackets out of a read-out template
                prep_dialogue(o)
            return pre + inner(o) + (beat_rule_errors(o, facts) + (dialogue_errors(o) if EXPLAINER["on"] else []) if key == KEY else [])
        return check
    beats_check._aishift = True
    DX.beats_check = beats_check
    draw = DX.draw_icon

    def draw_icon(cli, name, what):
        return draw(cli, name, f"{what} (a generic everyday object: never a company logo, brand mark, app icon, mascot or app screen)")
    DX.draw_icon = draw_icon


# ------------------------------------------------------------------ two-character explainer (owner 2026-12-23)
# AI Shift alternates days (lab/aishift/live.py): news one day, this explainer the next. A curious everyday person who is
# not into tech asks; a patient tech friend answers with numbered steps (STEP cards above the two of them). One practical
# AI feature from lab/aishift/howto.json; every fact and step quotes the company's own help page and passes the same two
# fact checks as the news Shorts. Two Kokoro voices (one per person), 30-45 s, ends on a question to the viewer.
EXPLAINER = {"on": False}
EXPLAINER_LENGTH = {"words": [85, 125], "target": "95-115", "beats": [6, 9], "seconds": [28, 45]}
VOICES = {"ask": "af_heart", "help": "am_puck"}
CAST = [{"id": "ask", "who": "curious friend who runs a small bakery, not a tech person", "body": "regular", "skin": "tan",
         "hair": "curly", "hair_color": "dark_brown", "outfit": "tshirt", "top": "orange", "bottom": "navy"},
        {"id": "help", "who": "patient friend who knows tech", "body": "slim", "skin": "brown", "hair": "short",
         "hair_color": "black", "outfit": "hoodie", "top": "teal", "bottom": "grey", "glasses": True}]
EXPLAINER_FORMAT = (
    "Two-person how-to (dialogue). Two people talk: ASK, a curious everyday person who is not into tech (runs a small "
    "bakery), and HELP, a patient friend who knows tech. Every beat has \"who\": \"ask\" or \"help\" (who says it). "
    "Beat 1 (who ask, visual hook): ASK's everyday question that names the product and what they want to do, one sentence "
    "ending with '?', at most 10 words ('Can ChatGPT remember how I like my answers?'). Beat 2 (who help, visual quote): what "
    "the feature does, in the page's own words. Then 2-4 STEP beats (who help): visual {\"type\":\"icon\",\"step\":N,"
    "\"label\":\"the step in the page's words, <= 45 chars\"} with N = 1, 2, 3... in order; each step is one a checked fact "
    "states, word for word for every button, menu or setting. ASK speaks at least once more (a short reaction or follow-up "
    "question, at least 5 words, never a new claim). Last beat (visual takeaway): one line that sums it up, and its say "
    "ends with ONE short question to the viewer (<= 9 words, ending with '?', e.g. 'What would you ask it first?'). "
    "Plain spoken English, no names, no jokes at anyone's expense. A step, button, menu or setting no checked fact names is "
    "never said or shown; never 'one tap', 'instantly' or 'automatically' unless a fact says it. Icons are generic everyday "
    "objects (phone, laptop, chat bubble, gear), never a logo, app icon or app screen. hook.badge: one short word from the "
    "page ('HOW TO' is fine). hook_formula: a question formula.")


def key_is_explainer(cfg: dict) -> bool:
    return (cfg.get("length") or {}).get("beats") == EXPLAINER_LENGTH["beats"]


def prep_dialogue(o: dict) -> None:
    """In place, free: a step card needs no picture (acting mode shows only its card), so it gets a namecard instead of
    an icon that would count against the 2-icon limit; 'who' is normalised."""
    for b in o.get("beats") or []:
        w = str(b.get("who") or "").strip().lower()
        b["who"] = {"asker": "ask", "a": "ask", "helper": "help", "h": "help"}.get(w, w)
        v = b.get("visual") or {}
        if v.get("type") == "icon" and v.get("step") is not None:
            try:
                v["step"] = int(v["step"])
            except (TypeError, ValueError):
                pass
            if v.get("icon") not in (o.get("icons") or {}):
                v["icon"] = ""
                v["namecard"] = str(v.get("label") or "")[:24]


def dialogue_errors(o: dict) -> list[str]:
    errs = []
    bs = o.get("beats") or []
    for i, b in enumerate(bs, 1):
        if b.get("who") not in ("ask", "help"):
            errs.append(f"beat {i}: who must be 'ask' or 'help'")
    if not bs:
        return errs
    if bs[0].get("who") != "ask" or not bs[0].get("say", "").strip().endswith("?"):
        errs.append("beat 1: ASK's question (who ask), one sentence ending with '?'")
    steps = [(i, b) for i, b in enumerate(bs, 1) if (b.get("visual") or {}).get("step") is not None]
    nums = [b["visual"]["step"] for _, b in steps]
    uniq = list(dict.fromkeys(nums))   # a long step split over two beats keeps its number
    if uniq != list(range(1, len(uniq) + 1)) or not 2 <= len(uniq) <= 4:
        errs.append(f"give 2-4 step beats numbered 1, 2, 3... in order (visual icon with step N), got {nums}")
    for i, b in steps:
        if b.get("who") != "help":
            errs.append(f"beat {i}: a step is said by HELP (who help)")
        if not str(b["visual"].get("label") or "").strip():
            errs.append(f"beat {i}: a step card needs its label (the step, <= 45 chars)")
        elif len(str(b["visual"]["label"])) > 50:
            errs.append(f"beat {i}: step label over 50 characters; shorten it")
    if sum(b.get("who") == "ask" for b in bs) < 2:
        errs.append("ASK speaks at least twice (beat 1 and one short reaction or follow-up question later)")
    if sum(b.get("who") == "help" for b in bs) < 3:
        errs.append("HELP speaks at least three beats (what it does and the steps)")
    last = bs[-1].get("say", "").strip()
    q = re.split(r"(?<=[.!?])\s+", last)[-1] if last else ""
    if not q.endswith("?") or len(q.split()) > 10:
        errs.append("the last beat's say must end with ONE short question to the viewer (<= 9 words, ending with '?')")
    return errs


def spoken_errors(o: dict) -> list[str]:
    """Run 51158759733 said 'What did we discuss about topic?' (the page's template '[topic]' read out) and opened a
    step with 'Here's the Help Center:'. The narration says what to do in plain words; the cards carry the page's text."""
    errs = []
    for i, b in enumerate(o.get("beats") or [], 1):
        say = str(b.get("say") or "")
        if re.search(r"[\[\]<>{}]", say):
            errs.append(f"beat {i}: never read out a template in brackets like [topic]; say it plainly ('ask about any "
                        "topic you discussed'); the step card may show the page's template")
        if re.search(r"\b(help (page|center|centre|article)|the page says|explains it like this|according to)\b", say, re.I):
            errs.append(f"beat {i}: friends do not quote a help page out loud; say the point itself (the card names the source)")
    return errs


def dialogue_plan(d: dict) -> dict:
    """Both people in every scene, ASK on the left and HELP on the right, the speaker's mouth moving; ASK thinks while
    asking and follows each step on a phone; HELP points through the steps. One set per Short, the camera changes."""
    sets = ["office", "home", "kitchen"]
    st = sets[sum(map(ord, d["id"])) % len(sets)]
    cams = ["push_in", "hold", "pull_out", "pan_right", "hold", "pan_left"]
    scenes, n = [], len(d["beats"])
    for i, b in enumerate(d["beats"]):
        who = b.get("who") if b.get("who") in ("ask", "help") else ("ask" if i == 0 else "help")
        v = b.get("visual") or {}
        step = v.get("step") is not None and v.get("type") == "icon"
        if who == "ask":
            a_act, h_act = ("think" if i == 0 or b["say"].strip().endswith("?") else "talk"), "listen"
        else:
            a_act = "phone" if step else ("nod" if i == n - 1 else "listen")
            h_act = ("point" if (v.get("step") or 0) % 2 else "talk") if step else "talk"
        scenes.append({"beat": i + 1, "time": "day", "camera": cams[i % len(cams)],
                       "acts_out": f"{'ASK' if who == 'ask' else 'HELP'} speaks" + (f", step {v.get('step')}" if step else ""),
                       "panels": [{"set": st, "props": [], "extras": "none", "actors": [
                           {"id": "ask", "action": a_act, "place": "left", "facing": "right", "speaks": who == "ask"},
                           {"id": "help", "action": h_act, "place": "right", "facing": "left", "speaks": who == "help"}]}]})
    return {"cast": [dict(c) for c in CAST], "scenes": scenes}


def howto_items(used: dict) -> list[dict]:
    """Explainer topics, unused first (topic, keyword and slug fixed in howto.json)."""
    items = json.loads((HERE / "howto.json").read_text())["topics"]
    ut, us, uk = {x.lower() for x in used["topics"]}, set(used["slugs"]), set(used.get("keywords", [])[-30:])
    fresh = [t for t in items if t["topic"].lower() not in ut and t["slug"] not in us and t["keyword"] not in uk]
    return [dict(t, id="hx-" + sources.item_id(t["url"]), feed="howto", evergreen=True) for t in fresh]


EXPLAINER_FACTS = (" This is a 35-second two-person HOW-TO. Give 4-5 facts: one says what the feature does; each of the "
                   "others is one step a person takes to use it (2-4 steps, in the page's order), each step its own fact whose "
                   "quote is the page's own instruction words (button, menu and setting names exactly as written). how_to_try: "
                   "the first step.")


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


def facts_for(cli, item: dict, topic: str, res: dict, extra_rule: str = "") -> tuple[list[dict], dict, str]:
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
         "from the page (or '' if the page gives none); when you give one, one of the facts must state that step with "
         "its exact quote (only checked steps reach the video). who: who gets it, in the page's words (or '' if it does not say)."
         + extra_rule)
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
    if getattr(a, "explainer", False):
        return run_explainer(a)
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
                                   f"{how_to_try_line(extra.get('how_to_try') or '', facts)}. Who gets it: "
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
                v["namecard"] = cut_words(label, 24)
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


def run_explainer(a) -> dict:
    """The two-character how-to (see EXPLAINER_FORMAT): howto.json topic -> facts + steps quoted from the help page ->
    the same two fact checks -> dialogue beats with STEP cards -> two voices, two-person acting -> checks -> judge."""
    install_channel_rules()
    EXPLAINER["on"] = True
    DX.FORMATS[KEY] = EXPLAINER_FORMAT
    cfg, text = DX.brief(KEY)
    cfg = {**cfg, "length": EXPLAINER_LENGTH}
    did = a.id
    out = LAB / "out" / f"explain-{did}"
    cli = Client(out, max_usd=a.max_usd)
    res: dict = {"id": did, "channel": KEY, "format": "explainer", "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                 "rejected": []}
    used = used_state()
    items = howto_items(used)
    if not items:
        raise StepFailed("no unused explainer topic left in lab/aishift/howto.json; add more")
    # unused topics in an order that changes from run to run (the run id), so a rejected topic is not retried first
    # tomorrow and parallel samples differ; --nth moves on inside one run
    k = (sum(map(ord, re.sub(r"-t\d+$", "", did))) + getattr(a, "nth", 0)) % len(items)
    items = items[k:] + items[:k]
    for item in items[:2]:
        pk = {"n": 1, "angle": "explainer", "topic": item["topic"], "keyword": item["keyword"], "slug": item["slug"]}
        try:
            facts, extra, page = facts_for(cli, item, pk["topic"], res, EXPLAINER_FACTS)
            beats = DX.write_beats(cli, KEY, cfg, text + "\nA quote card's text must be copied exactly from one of these "
                                   "official quotes (a whole quote or a piece of it, word for word): "
                                   + json.dumps([f["quote"] for f in facts], ensure_ascii=False),
                                   {"topic": pk["topic"], "format": "two-person how-to"}, facts, None, False)
            fix_quote_cards(beats, facts)
            break
        except StepFailed as e:
            res["rejected"].append({"topic": pk["topic"], "why": str(e)[:400]})
            print("rejected", pk["topic"], str(e)[:200], flush=True)
    else:
        raise StepFailed(f"no explainer topic passed: {res['rejected']}")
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
                v["namecard"] = cut_words(label, 24)
    day = time.strftime("%Y-%m-%d", time.gmtime())
    src_url = facts[0]["source_url"]
    pub = sources.official(src_url) or item.get("org")
    hub = HUB + pk["slug"]
    d = {"id": did, "channel": KEY, "channel_name": cfg["name"], "topic": pk["topic"], "format": "explainer",
         "title": beats["title"][:90], "description": beats["description"].strip() + description_tail(pub, day, src_url, human_date(day), hub),
         "hashtags": beats["hashtags"][:7],
         "sources": [{"name": f"{pub}: {item.get('title') or pk['topic']}"[:120], "url": src_url, "publisher": f"{pub}, {human_date(day)}"}],
         "hook_title": beats["hook_title"], "beats": beats["beats"], "icons": icons,
         "facts": [{"claim": f["claim"], "source_name": pub, "source_url": f["source_url"], "quote": f["quote"]} for f in facts],
         "quran": None, "accent2": beats.get("accent2") or "#F5F7FA", "end_question": humanize.fix(beats.get("end_question") or ""),
         "dialogue": True, "voices": VOICES, "length": EXPLAINER_LENGTH,
         "aishift": {"keyword": pk["keyword"], "slug": pk["slug"], "hub_url": hub, "item_url": item["url"], "item_title": item.get("title"),
                     "source_date": day, "as_of": day, "who": extra.get("who", ""), "how_to_try": extra.get("how_to_try", ""),
                     "angle": "explainer", "org": item.get("org"), "evergreen": True, "not_affiliated": NOT_AFFILIATED}}
    humanize.clean_data(d)
    prep_dialogue(d)
    errs = EB.layout_errors(d, cfg) + dialogue_errors(d)
    if errs:
        raise StepFailed(f"layout after icons: {errs[:4]}")
    (EXPLAIN / f"{did}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False))
    res.update({"topic": pk["topic"], "keyword": pk["keyword"], "slug": pk["slug"], "item": item["url"], "data_file": f"lab/explain/{did}.json"})
    return finish(cli, out, d, cfg, text, res, a, used, item, pk)


def resume(a) -> dict:
    """Re-render a saved Short (lab/explain/<id>.json) after a crash: no topic/facts/script spend, judge (+repair) only."""
    install_channel_rules()
    d = json.loads((EXPLAIN / f"{a.id}.json").read_text())
    if d.get("dialogue"):
        EXPLAINER["on"] = True
        DX.FORMATS[KEY] = EXPLAINER_FORMAT
    cfg, text = DX.brief(KEY)
    if d.get("length"):
        cfg = {**cfg, "length": d["length"]}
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
                 "marks (it is the channel's own question to viewers; standard on every channel).") + \
        ("\nFormat (intended, not a defect): two cartoon friends talk, each with their own voice; the curious one asks, the "
         "tech friend answers with numbered STEP cards shown above them. The steps must be the checked facts' steps."
         if d.get("dialogue") else "")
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
    ap.add_argument("--explainer", action="store_true", help="the two-character how-to (lab/aishift/howto.json) instead of news")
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
