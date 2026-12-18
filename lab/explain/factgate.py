"""lab/explain/factgate.py: deterministic fact gate (zero-reject sprint 2026-12-17). No model calls, no network
(the page text and the geocoder are passed in).

A fact may reach the fact checkers, the beats and the screen only when:
- it carries a QUOTE: one or two consecutive sentences found verbatim in the fetched source text;
- every number in the claim is in that quote (1,250 = 1250 = "1.25 thousand"; a claim may round to within 2.5 %,
  years and small counts exactly), or is computed in code from the quote's numbers: a year span ("23 years" from
  1863 and 1886), "N years ago", "N times" / doubled / tripled as a ratio of two quoted numbers;
- first / earliest / only / most / record / oldest / largest ... appear in the quote with the same words after them
  (the Starlink "first phone call" was really the first text);
- a quoted "about / up to / over / between / estimated" stays a qualifier in the claim, and a quoted
  "believed / traditionally / disputed / legend" stays a hedge (no range or legend stated as one settled value);
- the claim's content words are mostly in the quote (a red suit the quoted poem never mentions is dropped);
- a distance between two named places is within [0.9, 1.6] x their great-circle distance (Myra -> Bari is
  ~1,250 km, not 1,000).
"""
from __future__ import annotations

import html
import math
import re
import time

# ------------------------------------------------------------------ text normalisation
_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-",
                         "−": "-", " ": " ", " ": " ", " ": " ", "​": "", "­": ""})


def clean_page(txt: str | None) -> str | None:
    """Page text as the gate reads it: entities decoded, Wikipedia reference markers removed, one space."""
    if txt is None:
        return None
    t = html.unescape(txt).translate(_QUOTES)
    t = re.sub(r"\[\s*(?:\d{1,3}|[a-z]|citation needed|note \d+|nb \d+)\s*\]", " ", t, flags=re.I)
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    return re.sub(r"\s*\n\s*", "\n", t).strip()


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").translate(_QUOTES)).strip().lower()


def in_page(quote: str, page: str) -> bool:
    """Verbatim (after quote/dash/space normalisation and ignoring reference markers) inside the page text."""
    q = norm(clean_page(quote) or "").strip(" .\"'")
    return len(q) >= 20 and q in norm(page)


_ABBR = re.compile(r"(?:\b(?:St|Mt|Dr|Mr|Mrs|Ms|Jr|Sr|Prof|Gen|Col|Capt|Lt|Rev|c|ca|vs|No|approx|est|Fig|Vol|Ch|Inc|Ltd|Co|al)\.|\b[A-Z]\.|\b[A-Z]\.[A-Z]\.)$")


def sentences(page: str) -> list[str]:
    out = []
    for para in re.split(r"\n+", page or ""):
        para = para.strip()
        if not para or para.startswith("=="):
            continue
        # split after . ! ? followed by a capital/digit/quote, then re-join pieces cut after an abbreviation or initial
        parts, cur = [], ""
        for piece in re.split(r"(?<=[.!?])\s+(?=[\"'(A-Z0-9])", para):
            cur = f"{cur} {piece}".strip() if cur else piece
            if not _ABBR.search(cur):
                parts.append(cur)
                cur = ""
        if cur:
            parts.append(cur)
        out += [p.strip() for p in parts if len(p.strip()) > 1]
    return out


# ------------------------------------------------------------------ numbers
_UNITS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
          "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
          "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
          "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "dozen": 12}
_SCALE = {"hundred": 100, "thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12, "bn": 1e9}
_NUM_RE = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?:\s*(st|nd|rd|th)\b)?(?:\s*-?\s*(hundred|thousand|million|billion|trillion|bn)\b)?", re.I)


def numbers(s: str, words: bool = True) -> list[dict]:
    """Numbers in a text: [{v, raw, at, year, small_word}]. Digits with commas/decimals and a scale word ('1.3 million'),
    ordinals ('4th'), and spelled numbers ('eight', 'one thousand', 'a million')."""
    s = (s or "").translate(_QUOTES)
    out = []
    for m in _NUM_RE.finditer(s):
        whole, dec, _, scale = m.group(1), m.group(2) or "", m.group(3), m.group(4)
        v = float(whole.replace(",", "") + dec)
        if scale:
            v *= _SCALE[scale.lower()]
        raw = m.group(0)
        out.append({"v": v, "raw": raw, "at": m.start(), "end": m.end(),
                    "year": not scale and not dec and "," not in whole and 1000 <= v <= 2100 and len(whole) == 4,
                    "int": not dec and not scale})
    if words:
        toks = list(re.finditer(r"[A-Za-z]+", s))
        i = 0
        while i < len(toks):
            w = toks[i].group(0).lower()
            if w in _UNITS or (w == "a" and i + 1 < len(toks) and toks[i + 1].group(0).lower() in ("hundred", "thousand", "million", "billion", "dozen")):
                total, cur, j, used = 0.0, 0.0, i, False
                while j < len(toks):
                    t = toks[j].group(0).lower()
                    if t in _UNITS:
                        cur += _UNITS[t]
                    elif t == "a" and j == i:
                        cur = 1
                    elif t in _SCALE:
                        cur = max(cur, 1) * _SCALE[t]
                        if _SCALE[t] >= 1000:
                            total += cur
                            cur = 0
                    elif t == "and" and used and j + 1 < len(toks) and toks[j + 1].group(0).lower() in _UNITS:
                        pass
                    else:
                        break
                    used = True
                    j += 1
                v = total + cur
                start = toks[i].start()
                # 'one' alone is usually a pronoun ('one of the ...'): it is matched in quotes, never required in claims
                out.append({"v": v, "raw": s[start:toks[j - 1].end()], "at": start, "end": toks[j - 1].end(),
                            "year": False, "int": True, "word": True, "small_word": v <= 1})
                i = j
                continue
            i += 1
    return out


def _sig_close(c: float, q: float) -> bool:
    if c == q:
        return True
    if q == 0:
        return False
    return abs(c - q) / abs(q) <= 0.025


def num_match(c: dict, qs: list[dict]) -> dict | None:
    """The quote number a claim number stands for: years and small whole counts exactly, others within 2.5 %."""
    for q in qs:
        if c["year"] or q["year"] or (c["int"] and c["v"] < 100):
            if c["v"] == q["v"]:
                return q
        elif _sig_close(c["v"], q["v"]):
            return q
    return None


# ------------------------------------------------------------------ words
STOP = set("""a an the of to in on at by for from with and or but nor as is are was were be been being has have had do does
did it its it's this that these those their there they them he she his her him we our you your i which who whom whose what
when where why how than then so such not no can could will would may might must shall should into onto over under about
around after before during while also only just very more most less least some any each every all both either neither one
other another same own up down out off again further once here s per via within without upon among across through
because if until""".split())
GENERIC = set("""called known named made make makes making call calls take takes took get gets got use used uses using found
find finds says said say like way ways thing things part parts kind type lot lots time times year years""".split())
_BRIT = [(r"colour", "color"), (r"metre", "meter"), (r"litre", "liter"), (r"centre", "center"), (r"isation", "ization"),
         (r"ise\b", "ize"), (r"ised\b", "ized"), (r"ising\b", "izing"), (r"grey", "gray"), (r"favour", "favor"),
         (r"behaviour", "behavior"), (r"harbour", "harbor"), (r"armour", "armor"), (r"tonne", "ton")]


def _stem(w: str) -> str:
    w = w.lower().strip("'-")
    for a, b in _BRIT:
        w = re.sub(a, b, w)
    w = re.sub(r"'s$", "", w)
    for suf in ("ies", "ied", "ing", "ed", "es", "s", "ly"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: -len(suf)] + ("y" if suf in ("ies", "ied") else "")
            break
    return w


def content(s: str) -> list[str]:
    ws = re.findall(r"[A-Za-z][A-Za-z'-]*", (s or "").translate(_QUOTES))
    out = []
    for w in ws:
        lw = w.lower().strip("'-")
        if lw in STOP or lw in GENERIC or lw in _UNITS or lw in _SCALE or len(lw) < 3:
            continue
        for part in lw.split("-"):
            if len(part) >= 3 and part not in STOP:
                out.append(_stem(part))
    return out


def _has(word: str, bag: set[str]) -> bool:
    if word in bag:
        return True
    if len(word) >= 5:
        return any(len(b) >= 5 and (b.startswith(word[:5]) and word.startswith(b[:5])) for b in bag)
    return False


def coverage(claim: str, quote: str) -> float:
    cw = content(claim)
    if not cw:
        return 1.0
    qb = set(content(quote))
    return sum(_has(w, qb) for w in cw) / len(cw)


# ------------------------------------------------------------------ rules
SUPERLATIVES = ("first", "earliest", "oldest", "only", "most", "least", "record", "largest", "biggest", "smallest",
                "longest", "shortest", "tallest", "highest", "lowest", "deepest", "fastest", "slowest", "heaviest",
                "lightest", "hottest", "coldest", "brightest", "strongest", "loudest", "nearest", "closest", "farthest",
                "furthest", "best", "worst", "ever", "unique", "sole", "never", "youngest", "newest", "last")
QUALIFIERS = ("about", "around", "approximately", "approx", "roughly", "some", "nearly", "almost", "up to", "as many as",
              "as much as", "as few as", "estimated", "an estimated", "est", "c.", "ca.", "circa", "~", "over", "more than",
              "less than", "fewer than", "under", "at least", "at most", "between", "upwards of", "or so", "+", "<", ">")
TRUTH_HEDGES = ("believed", "thought to", "thought that", "traditionally", "tradition", "legend", "legendary",
                "reportedly", "said to", "is said", "was said", "disputed", "contested", "uncertain", "unclear",
                "may have", "might have", "possibly", "probably", "claimed to", "allegedly",
                "often called", "often cited", "often credited", "often described", "often considered",
                "sometimes called", "sometimes credited", "apocryphal", "myth", "debated", "speculat")
CLAIM_HEDGES = TRUTH_HEDGES + ("may", "might", "often", "credited", "said", "thought", "believe", "historians",
                               "some sources", "sources", "disagree", "about", "around", "roughly", "up to",
                               "typically", "usually", "customarily", "generally", "according to")


def _before(text: str, at: int, n_words: int = 4) -> str:
    return " ".join(re.findall(r"\S+", text[:at])[-n_words:]).lower()


def _qualified(text: str, num: dict) -> bool:
    pre = " " + _before(text, num["at"], 4) + " "
    raw = num["raw"]
    tail = text[num["end"]:num["end"] + 14].lower()
    if re.search(r"^\s*(\+|or more|or so|and up|-\s*\d|to \d)", tail):
        return True
    for qw in QUALIFIERS:
        if qw in ("+", "<", ">", "~"):
            if qw in pre[-4:] or qw in raw:
                return True
        elif re.search(rf"(?<![a-z]){re.escape(qw)}(?![a-z])", pre):
            return True
    return False


def _ratio_ok(target: float, qs: list[float], lo: float, hi: float) -> bool:
    vals = [x for x in qs if x > 0]
    return any(lo <= a / b <= hi for a in vals for b in vals if a != b)


MULT_WORDS = {"doubled": (1.8, 2.25), "twice": (1.8, 2.25), "double": (1.8, 2.25), "tripled": (2.7, 3.35),
              "triple": (2.7, 3.35), "three times": (2.7, 3.35), "quadrupled": (3.6, 4.45), "four times": (3.6, 4.45),
              "halved": (1.8, 2.25), "half": (1.8, 2.25)}


def multiplier_problems(text: str, nums: list[float], quote_text: str = "") -> list[str]:
    """'doubled', 'tripled', 'more than doubled', 'N times' must be the real ratio of two of the given numbers."""
    probs = []
    low = (text or "").lower()
    ql = (quote_text or "").lower()
    for w, (lo, hi) in MULT_WORDS.items():
        for m in re.finditer(rf"\b(more than |over |nearly |almost |about )?{w}\b", low):
            if w in ("half", "double") and not re.search(rf"\b{w}\b\s+(as|the|its)\b|\b(by|in) {w}\b|\b{w}d\b", low[m.start():m.end() + 12]):
                continue   # 'half' as in 'half of the people' is not a ratio claim
            if w in ql:
                continue
            q = (m.group(1) or "").strip()
            a, b = lo, hi
            if q in ("more than", "over"):
                a, b = hi * 0.98, lo * 1.5   # more than doubled: above 2, below 3 (else it would say tripled)
            elif q in ("nearly", "almost"):
                a, b = lo * 0.85, hi * 0.995
            if not _ratio_ok(0, nums, a, b):
                probs.append(f"'{(q + ' ' + w).strip()}' is not the ratio of two checked numbers; compute it from the facts")
    for m in re.finditer(r"\b(about |nearly |almost |over |more than )?(\d+(?:\.\d+)?)\s*(?:times|x|×)\b", low):
        n = float(m.group(2))
        if re.search(rf"\b{re.escape(m.group(2))}\s*(?:times|x|×)", ql):
            continue
        tol = 0.10 if m.group(1) else 0.05
        lo, hi = n * (1 - tol), n * (1 + tol)
        if n == int(n) and n >= 2:   # a whole 'N times' is the ratio rounded (8 / 2.5 = 3.2 -> '3 times')
            lo, hi = min(lo, n - 0.25), max(hi, n + 0.25)
        if not _ratio_ok(n, nums, lo, hi):
            probs.append(f"'{m.group(0).strip()}' is not the ratio of two checked numbers (computed ratios only)")
    return probs


def derived_ok(c: dict, claim: str, quote_nums: list[dict], claim_nums: list[dict], today_year: int) -> bool:
    """A claim number that is not in the quote but computed from it: a year span, 'N years ago', 'N times'."""
    tail = claim[c["end"]:c["end"] + 24].lower()
    hedge = _qualified(claim, c)
    tol = 0.03 if hedge else 0.0
    yrs = sorted({q["v"] for q in quote_nums if q["year"]} | {x["v"] for x in claim_nums if x["year"]})
    if re.match(r"\s*(-\s*)?years?\b", tail):
        if re.match(r"\s*(-\s*)?years?\s+ago\b", tail) or re.match(r"\s*(-\s*)?years?\s+(on|later|since)\b", tail) and "ago" in tail:
            return any(abs((today_year - y) - c["v"]) <= max(1, c["v"] * max(tol, 0.03)) for y in yrs if y < today_year)
        spans = [b - a for a in yrs for b in yrs if b > a]
        # 'N years' after a year range: the span; BCE/CE spans are not computed here (dropped instead)
        return any(abs(s - c["v"]) <= max(1, c["v"] * tol) for s in spans)
    if re.match(r"\s*(times|x\b|×)", tail):
        vals = [q["v"] for q in quote_nums if q["v"] > 0]
        tol = c["v"] * (0.10 if hedge else 0.05)
        if c["v"] == int(c["v"]) and c["v"] >= 2:
            tol = max(tol, 0.25)
        return any(abs(a / b - c["v"]) <= tol for a in vals for b in vals if a != b)
    return False


def gate(claim: str, quote: str, page: str, today_year: int | None = None) -> list[str]:
    """Why (claim, quote) is not allowed on screen; [] = allowed."""
    today_year = today_year or time.gmtime().tm_year
    probs = []
    if not quote or not in_page(quote, page or ""):
        return ["no quote copied word for word from the source page"]
    q = clean_page(quote)
    cn = [x for x in numbers(claim) if not x.get("small_word")]
    qn = numbers(q)
    for c in cn:
        m = num_match(c, qn)
        if m is None:
            if not derived_ok(c, claim, qn, cn, today_year):
                probs.append(f"number {c['raw'].strip()!r} is not in the quote (and not computed from it)")
            continue
        if _qualified(q, m) and not _qualified(claim, c) and not re.search(r"\bbetween\b", claim.lower()):
            probs.append(f"the source qualifies {m['raw'].strip()!r} ('{_before(q, m['at'], 3)} {m['raw'].strip()}'); "
                         "keep 'about/over/up to' or give the range")
    # span / multiplier words that are computed: they must be right
    probs += multiplier_problems(claim, [x["v"] for x in qn], q)
    # superlatives: the quote must say it, about the same thing
    cl, qlw = claim.lower(), norm(q)
    qbag = set(content(q))
    for w in SUPERLATIVES:
        for m in re.finditer(rf"\b{w}\b", cl):
            if w == "only" and re.match(r"only\s+(about|around|a few|\d)", cl[m.start():]):
                continue   # 'only 3 cm' is a size, not a uniqueness claim
            if w == "last" and re.match(r"last(ed|s|ing)?\s+(for|\d)", cl[m.start():]):
                continue
            if not re.search(rf"\b{w}\b", qlw):
                probs.append(f"'{w}' is not in the quote (superlatives/firsts only when the source says them)")
                break
            after = content(cl[m.end():])[:3]
            miss = [x for x in after if not _has(x, qbag)]
            if miss:
                probs.append(f"'{w} {' '.join(after)}': the quote does not say {w} about {', '.join(miss)}")
                break
    # truth hedges in the quote stay in the claim
    th = [h for h in TRUTH_HEDGES if re.search(rf"(?<![a-z]){re.escape(h)}", qlw)]
    if th and not any(re.search(rf"(?<![a-z]){re.escape(h)}", cl) for h in CLAIM_HEDGES):
        probs.append(f"the source hedges this ('{th[0]}'); the claim states it as settled")
    cw = content(claim)
    miss = [w for w in cw if not _has(w, qbag)]
    cov = coverage(claim, q)
    # the second half of a claim is what it says about its subject ('... gave Santa his red suit'): it must be quoted too
    tail = cw[len(cw) // 2:]
    tail_cov = sum(_has(w, qbag) for w in tail) / len(tail) if tail else 1.0
    if (cov < 0.6 and not (len(cw) <= 3 and len(miss) <= 1)) or (len(tail) >= 3 and tail_cov < 0.5):
        probs.append(f"the quote does not support the claim's words {miss[:5]} (coverage {cov:.0%}, second half {tail_cov:.0%})")
    return probs


def windows(page: str) -> list[str]:
    ss = sentences(page)
    return ss + [ss[i] + " " + ss[i + 1] for i in range(len(ss) - 1)]


def find_quote(claim: str, page: str | None, today_year: int | None = None) -> str | None:
    """The best one- or two-sentence window of the page that passes the gate for this claim (no model needed)."""
    if not page:
        return None
    cn = [x for x in numbers(claim) if not x.get("small_word")]
    cw = set(content(claim))
    best = None
    for w in windows(page):
        if len(w) > 700:
            continue
        if cn:
            wn = numbers(w)
            if not any(num_match(c, wn) for c in cn):
                continue
        else:
            if sum(_has(x, set(content(w))) for x in cw) < max(2, 0.55 * len(cw)):
                continue
        if not gate(claim, w, page, today_year):
            score = coverage(claim, w) - len(w) / 5000
            if best is None or score > best[0]:
                best = (score, w)
    return best[1] if best else None


def snap_quote(quote: str | None, page: str | None, min_cov: float = 0.85) -> str:
    """A model's 'copied' sentence that is not verbatim on the page (a word dropped, a bracket left out): the page's own
    one- or two-sentence window it was copied from, when nearly all its words and every number are there; else ''.
    The gate then judges the claim against the page's real words, never the model's copy."""
    if not quote or not page:
        return ""
    if in_page(quote, page):
        return quote
    qw = content(quote)
    if len(qw) < 4:
        return ""
    qn = numbers(clean_page(quote))
    best, score = "", 0.0
    for w in windows(page):
        if len(w) > 700:
            continue
        bag = set(content(w))
        cov = sum(_has(x, bag) for x in qw) / len(qw)
        if cov < min_cov or cov <= score:
            continue
        wn = numbers(w)
        if all(num_match(n, wn) for n in qn):
            best, score = w, cov
    return best


def context(quote: str, page: str | None, before: int = 3) -> str:
    """'Egypt: <three sentences before the quote>': the section and the lines that say WHAT the quoted sentence is about
    (round 11 qanat: 'The width is approximately 60 cm' stood in the Egypt section and was told about a tunnel in Iran)."""
    want, head, ss = norm(clean_page(quote) or "").strip(" .\"'")[:60], "", []
    for line in (page or "").split("\n") if len(want) >= 20 else []:
        line = line.strip()
        if re.fullmatch(r"=+[^=].*=+", line):
            head, ss = line.strip("= ").strip(), []
            continue
        for t in sentences(line):
            if want[:40] in norm(t):
                return ((head + ": ") if head else "") + " ".join(ss[-before:])[-600:]
            ss.append(t)
    return ""


def passages(claim: str, page: str | None, limit: int = 2400) -> str:
    """Sentences of the page most related to the claim (its numbers and words), with a neighbour each side."""
    if not page:
        return ""
    ss = sentences(page)
    cn = numbers(claim)
    cw = set(content(claim))
    scored = []
    for i, s in enumerate(ss):
        sb = set(content(s))
        sc = sum(_has(w, sb) for w in cw) + 3 * sum(1 for c in cn if num_match(c, numbers(s)))
        if sc:
            scored.append((sc, i))
    keep: list[int] = []
    for _, i in sorted(scored, reverse=True):
        for j in (i - 1, i, i + 1):
            if 0 <= j < len(ss) and j not in keep:
                keep.append(j)
        if sum(len(ss[j]) for j in keep) > limit:
            break
    out, size = [], 0
    for j in sorted(keep):
        if size + len(ss[j]) > limit:
            break
        out.append(ss[j])
        size += len(ss[j]) + 1
    return " ".join(out)


# ------------------------------------------------------------------ distances
DIST = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(?:-\s*)?(km|kilomet(?:er|re)s?|miles?|mi)\b", re.I)


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    (la1, lo1), (la2, lo2) = a, b
    p1, p2 = math.radians(la1), math.radians(la2)
    dp, dl = p2 - p1, math.radians(lo2 - lo1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def distance_places(claim: str, fact: dict | None = None) -> tuple[str, str] | None:
    """The two places a distance claim connects: the model's from_place/to_place, else 'from A to B' / 'between A and B'."""
    f = fact or {}
    if f.get("from_place") and f.get("to_place"):
        return f["from_place"], f["to_place"]
    name = r"([A-Z][\w'.-]*(?:\s+(?:[A-Z][\w'.-]*|de|del|al|el|of))*(?:,\s*[A-Z][\w'-]*(?:\s+[A-Z][\w'-]*)*)?)"
    for pat in (rf"\bfrom {name} to {name}", rf"\bbetween {name} and {name}"):
        m = re.search(pat, claim)
        if m:
            return m.group(1).strip(" ,."), m.group(2).strip(" ,.")
    return None


def distance_problems(claim: str, fact: dict | None, geocode) -> tuple[list[str], dict | None]:
    """A stated distance between two places vs their great-circle distance (a route may be longer, never shorter)."""
    m = DIST.search(claim or "")
    if not m:
        return [], None
    pl = distance_places(claim, fact)
    if not pl:
        return [], None
    a, b = geocode(pl[0]), geocode(pl[1])
    if not a or not b:
        return [], None
    gc = haversine_km(a, b)
    v = float(m.group(1).replace(",", ""))
    km = v * (1.609344 if m.group(2).lower().startswith("mi") else 1.0)
    info = {"from": pl[0], "to": pl[1], "great_circle_km": round(gc), "stated_km": round(km)}
    if gc < 20:
        return [], info
    if km < 0.9 * gc or km > 1.6 * gc + 50:
        return [f"{pl[0]} to {pl[1]} is about {round(gc, -1):,.0f} km in a straight line (computed from coordinates), "
                f"not {m.group(0)}"], info
    return [], info
