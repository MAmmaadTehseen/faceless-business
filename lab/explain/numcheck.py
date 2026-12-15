"""Every number of a fact must stand on the page the fact cites (2026-12-14; a bee Short said "50 to 100 flowers" and the
cited page never did). Code only, no model: the two fact checkers were TOLD when a number was missing, nothing blocked it.

  missing(claim, page) -> the claim's numbers that the page text does not support ([] = all found)
  page None or empty    -> every number of the claim is missing (an unreadable page verifies nothing)

A number is supported when the page has the same value, written as digits, words or with a scale word ("1.1 million" =
"1,100,000" = "a million" style), or the same quantity in another unit of the same kind (500,000 kg ~ 1.1 million pounds,
rounded as the claim rounds it), AND the page talks about the claim's subject near that number: a "50" in a menu or a
copyright line is not a source for "50 flowers"."""
from __future__ import annotations

import html
import re

ONES = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
                                   "sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
SCALE = {"hundred": 1e2, "thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}
_WORD = "|".join(sorted([*ONES, *TENS, *SCALE, "dozen"], key=len, reverse=True))
# 1,234.5 | 1234 | word numbers ("twenty-five", "two million"); then an optional scale word
NUM = re.compile(rf"(?<![\w.])(?P<d>\d{{1,3}}(?:[,   ]\d{{3}})+(?:\.\d+)?|\d+(?:\.\d+)?)(?P<ord>st|nd|rd|th|s)?(?P<sc>[ -]?(?:hundred|thousand|million|billion|trillion)\b)?"
                 rf"|\b(?P<w>(?:{_WORD})(?:(?:[ -]|\s+and\s+)(?:{_WORD}))*)\b", re.I)
# unit kinds in one base unit; temperature is converted separately
UNITS = {
    "mass": {r"kg|kgs|kilograms?|kilos?": 1, r"g|grams?": 1e-3, r"mg|milligrams?": 1e-6, r"(?:metric )?tonnes?|metric tons?|t": 1000, r"(?:short )?tons?": 907.185,
             r"pounds?|lbs?": 0.453592, r"ounces?|oz": 0.0283495},
    "length": {r"km|kilomet(?:er|re)s?": 1000, r"m|met(?:er|re)s?": 1, r"cm|centimet(?:er|re)s?": 0.01, r"mm|millimet(?:er|re)s?": 1e-3,
               r"miles?|mi": 1609.344, r"feet|foot|ft": 0.3048, r"inch(?:es)?|in": 0.0254, r"yards?|yd": 0.9144},
    "speed": {r"km/h|kph|kmh|kilomet(?:er|re)s? (?:per|an) hour": 1 / 3.6, r"mph|miles? (?:per|an) hour": 0.44704, r"m/s|met(?:er|re)s? (?:per|a) second": 1,
              r"km/s|kilomet(?:er|re)s? (?:per|a) second": 1000},
    "volume": {r"lit(?:er|re)s?|l": 1, r"ml|millilit(?:er|re)s?": 1e-3, r"gallons?": 3.78541, r"cubic met(?:er|re)s?": 1000},
    "time": {r"seconds?|secs?|s": 1, r"minutes?|mins?": 60, r"hours?|hrs?": 3600, r"days?": 86400},
    "temp": {r"°\s?c|degrees? (?:celsius|c)\b|celsius": "C", r"°\s?f|degrees? (?:fahrenheit|f)\b|fahrenheit": "F"},
}
_UNIT = [(kind, re.compile(rf"^[\s -]{{0,2}}(?:{rx})(?![\w/])", re.I), k) for kind, m in
         ((k, dict(sorted(v.items(), key=lambda q: -len(q[0])))) for k, v in UNITS.items()) for rx, k in m.items()]
STOP = set("the a an and or of in on at to for from by with as is are was were be been it its this that these those than then into over under about "
           "around only more most less least can could may up out off per each every all some such when where which who how what why not no "
           "they them their there here have has had between during after before while also very just both one two three four five six seven eight "
           "nine ten hundred thousand million billion percent year years number".split())


def _words(s: str) -> float | None:
    total = cur = 0.0
    seen = False
    for w in re.split(r"[\s-]+", s.lower()):
        if w == "and" or not w:
            continue
        seen = True
        if w in ONES:
            cur += ONES[w]
        elif w in TENS:
            cur += TENS[w]
        elif w == "dozen":
            cur = (cur or 1) * 12
        elif w == "hundred":
            cur = (cur or 1) * 100
        elif w in SCALE:
            total += (cur or 1) * SCALE[w]
            cur = 0.0
        else:
            return None
    return total + cur if seen else None


def _unit(after: str):
    for kind, rx, k in sorted(_UNIT, key=lambda q: 0 if q[0] == "speed" else 1):   # "km/h" before "km"
        if rx.match(after):
            return kind, k
    return None


def clean(text: str) -> str:
    t = html.unescape(text or "")
    return re.sub(r"[‐-―−]", "-", t).replace(" ", " ").replace(" ", " ")


def numbers(text: str) -> list[dict]:
    """[{value, text, start, end, unit: (kind, factor) | None, digits: bool}]"""
    t = clean(text)
    out = []
    for m in NUM.finditer(t):
        if m["d"]:
            v = float(re.sub(r"[, ]", "", m["d"]))
            if m["sc"]:
                v *= SCALE[m["sc"].strip(" -").lower()]
        else:
            v = _words(m["w"])
            if v is None:
                continue
        out.append({"value": v, "text": m.group(0).strip(), "start": m.start(), "end": m.end(), "unit": _unit(t[m.end(): m.end() + 30]),
                    "digits": bool(m["d"]), "raw": m["d"] or ""})
    for a, b in zip(out, out[1:]):      # "50 to 100 km", "12-107 min": the first number takes the second one's unit
        if a["unit"] is None and b["unit"] and re.fullmatch(r"\s*(?:-|to|and|or)\s*", t[a["end"]: b["start"]]):
            a["unit"] = b["unit"]
    return out


def _close(value: float, want: dict) -> bool:
    """`value` rounds to the claim's number as precisely as the claim writes it (2 % at most)."""
    w = want["value"]
    if abs(value - w) < 1e-9 * max(1.0, abs(w)):
        return True
    raw = want["raw"].replace(",", "").replace(" ", "")
    if "." in raw:
        step = 10 ** -len(raw.split(".")[1]) * (w / float(raw) if float(raw or 0) else 1)
    else:
        n = str(int(w)) if w == int(w) else str(w)
        step = 10 ** (len(n) - len(n.rstrip("0")))
    return abs(value - w) <= min(step / 2 + 1e-9, 0.02 * abs(w))


def _stems(s: str) -> set[str]:
    return {w[:5] for w in re.findall(r"[a-z]{4,}", s.lower()) if w not in STOP} | {w.lower() for w in re.findall(r"\b[A-Z]{2,3}\b", s)}


def _temp(v: float, a: str, b: str) -> float:
    return v if a == b else v * 9 / 5 + 32 if b == "F" else (v - 32) * 5 / 9


def _counted(claim: str, n: dict) -> set[str]:
    """What a plain number counts: the next one or two content words ("50 to 100 [flowers]"). Empty for years and for numbers
    with a unit (the unit is compared itself)."""
    if n["unit"] or (n["digits"] and len(n["raw"]) == 4 and 1000 <= n["value"] <= 2100):
        return set()
    after = re.split(r"[.;:]\s", clean(claim)[n["end"]:])[0]
    return {w[:5] for w in [w for w in re.findall(r"[a-z]{4,}", after.lower()) if w not in STOP][:2]}


STAMP = re.compile(r"(?:\bas (?:of|at)|\bin|\bby|\()\s*$", re.I)


def _date_stamp(t: str, n: dict) -> bool:
    """The current year used as a date stamp ("as of 2026", "in 2026", "(2026)"): the fact writer adds it to say the
    figure is current, and pages rarely print today's year (golive run 49347473392: Jupiter failed 3 tries on it)."""
    import datetime as _dt
    return (n["digits"] and n["raw"].isdigit() and int(n["value"]) == _dt.datetime.now(_dt.timezone.utc).year
            and bool(STAMP.search(t[max(0, n["start"] - 12): n["start"]])))


def wanted(claim: str) -> list[dict]:
    """The numbers of a claim that need a source: every digit number, and every spelled-out number except small counts
    ("one of", "two men") that are ordinary English. The current year as a date stamp is not a sourced number."""
    t = clean(claim)
    return [n for n in numbers(claim) if (n["digits"] or n["value"] > 3) and not _date_stamp(t, n)]


def missing(claim: str, page: str | None) -> list[str]:
    want = wanted(claim)
    if not want:
        return []
    if not (page or "").strip():
        return [w["text"] for w in want]
    t = clean(page)
    low = t.lower()
    have = numbers(t)
    subj = _stems(clean(claim))
    need = min(2, len(subj))
    bad = []
    for w in want:
        hit = False
        what = _counted(claim, w)
        for h in have:
            same = abs(h["value"] - w["value"]) < 1e-9 * max(1.0, abs(w["value"]))
            if same and w["unit"] and h["unit"] and w["unit"][0] == h["unit"][0] and w["unit"][1] != h["unit"][1]:
                same = False             # 20 feet is no source for 20 metres
            if not same and w["unit"] and h["unit"] and w["unit"][0] == h["unit"][0]:
                kind = w["unit"][0]
                v = _temp(h["value"], h["unit"][1], w["unit"][1]) if kind == "temp" else h["value"] * h["unit"][1] / w["unit"][1]
                same = _close(v, w)
            if not same:
                continue
            near = low[max(0, h["start"] - 260): h["end"] + 260]
            here = low[max(0, h["start"] - 30): h["end"] + 60]
            if sum(1 for s in subj if s in near) >= (1 if what else need) and (not what or any(s in here for s in what)):   # "50 frames" is no source for "50 flowers"
                hit = True
                break
        if not hit:
            bad.append(w["text"])
    return list(dict.fromkeys(bad))


def unsupported(facts: list[dict], pages: dict[str, str | None] | None = None) -> list[dict]:
    """[{fact, numbers, why}] for facts whose numbers the cited page does not carry. The page text is fact["_page"] or pages[url]."""
    out = []
    for f in facts:
        page = f["_page"] if "_page" in f else (pages or {}).get(f["source_url"])
        m = missing(f["claim"], page)
        if m:
            out.append({"by": "numbers", "fact": f["claim"], "numbers": m,
                        "note": ("the cited page could not be read, so its numbers are not verified: " if not (page or "").strip() else
                                 "not on the cited page: ") + ", ".join(m)})
    return out
