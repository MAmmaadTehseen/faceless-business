"""lab/explain/manners_src.py: fetch and match the exact reference text of a manners Short (no model involved).

Hadith: only Sahih al-Bukhari or Sahih Muslim, read from the sunnah.com page of the collection/number. The curated
excerpt (lab/explain/channels/islamheritage/manners.json) must appear word for word in the fetched English text;
the card then shows the text as fetched. Quran: api.alquran.cloud (Uthmani Arabic + Sahih International English).
Any fetch failure or mismatch returns None, and the topic is dropped before anything is written or rendered.
"""
from __future__ import annotations

import html
import json
import re
import urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
COLLECTIONS = {"bukhari": "Sahih al-Bukhari", "muslim": "Sahih Muslim"}   # nothing else is ever accepted
QUOTES = "\"'`‘’“”´"


def _get(url: str, timeout: float = 20, tries: int = 3) -> str | None:
    """Page text, or None. sunnah.com answers 403/429 to quick bursts, so a refused read waits and tries again."""
    import time
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:   # noqa: BLE001 - any failure drops the topic
            if k + 1 < tries:
                time.sleep(8 * (k + 1))
    return None


def _plain(fragment: str) -> str:
    t = re.sub(r"<br\s*/?>|</p>|</div>", " ", fragment, flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    return re.sub(r"\s+", " ", t).strip()


def norm(t: str) -> str:
    """Comparison form: quote marks and the ﷺ sign dropped, '(ﷺ)' too, whitespace collapsed. Words, their order,
    spelling, case and other punctuation must still match exactly."""
    t = (t or "").replace("(ﷺ)", "").replace("ﷺ", "")
    t = "".join(c for c in t if c not in QUOTES)
    return re.sub(r"\s+", " ", t).strip()


def _ref_numbers(ref_text: str) -> set[str]:
    """'Sahih al-Bukhari 652, 653, 654' -> {'652','653','654'}; 'Sahih Muslim 54 a' -> {'54a'}."""
    tail = re.sub(r"^\D*", "", ref_text or "")
    return {re.sub(r"\s+", "", x).lower() for x in re.split(r"\s*,\s*", tail) if x.strip()}


def parse_sunnah(page: str, collection: str, number: str) -> dict | None:
    """{'reference': 'Sahih al-Bukhari 6245', 'english': full English text} from a sunnah.com hadith page: the hadith
    block whose own reference line names this collection and number."""
    name = COLLECTIONS.get(collection)
    if not name or not page:
        return None
    number = str(number).lower()
    for chunk in page.split('hadith_reference_sticky">')[1:]:
        ref_text = html.unescape(chunk.split("<", 1)[0]).strip()
        if not ref_text.startswith(name + " ") or number not in _ref_numbers(ref_text):
            continue
        m = re.search(r'<div class="?english_hadith_full"?>(.*?)<div class="?clear"?>', chunk, re.S)
        if not m:
            return None
        eng = _plain(m.group(1))
        return {"reference": f"{name} {number}", "english": eng} if len(eng) > 20 else None
    return None


def hadith(collection: str, number: str, timeout: float = 20) -> dict | None:
    if collection not in COLLECTIONS or not re.fullmatch(r"\d{1,5}[a-z]?", str(number)):
        return None
    url = f"https://sunnah.com/{collection}:{number}"
    got = parse_sunnah(_get(url, timeout) or "", collection, str(number))
    return {**got, "url": url} if got else None


def excerpt_in(excerpt: str, full: str) -> str | None:
    """The excerpt as it is written in `full` (same words in the same order, quote marks aside), else None."""
    ne, nf = norm(excerpt), norm(full)
    if len(ne) < 15 or ne not in nf:
        return None
    # map the match back onto the fetched text so the card shows the source's own characters
    idx, keep = [], []
    i = 0
    raw = full.replace("(ﷺ)", "\x00" * 3)
    for j, c in enumerate(raw):
        if c in QUOTES or c == "\x00" or c == "ﷺ":
            continue
        if c.isspace():
            if keep and keep[-1] == " ":
                continue
            c = " "
        keep.append(c)
        idx.append(j)
    flat = "".join(keep)
    lead = len(flat) - len(flat.lstrip())
    k = flat.find(ne, lead)
    if k < 0:
        return None
    a, b = idx[k], idx[k + len(ne) - 1] + 1
    # take the closing (or opening) quote mark of a speech the excerpt ends (or starts) inside, so the card is balanced
    if full[a:b].count('"') % 2 and b < len(full) and full[b] == '"':
        b += 1
    elif full[a:b].count('"') % 2 and a > 0 and full[a - 1] == '"':
        a -= 1
    return re.sub(r"\s+", " ", full[a:b]).strip()


def quran(ref: str, timeout: float = 20) -> dict | None:
    """Uthmani Arabic + Sahih International English for 'surah:ayah' (api.alquran.cloud)."""
    m = re.fullmatch(r"\s*(\d{1,3}):(\d{1,3})\s*", ref or "")
    if not m:
        return None
    s, a = m.group(1), m.group(2)
    raw = _get(f"https://api.alquran.cloud/v1/ayah/{s}:{a}/editions/quran-uthmani,en.sahih", timeout)
    try:
        js = json.loads(raw or "")
        ar, en = js["data"][0], js["data"][1]
        # U+06DE (hizb sign) and U+06E9 (sajda sign) are mushaf margin marks, not verse words
        arabic = re.sub(r"\s+", " ", re.sub("[\u06de\u06e9]", "", ar["text"])).strip()
        english = re.sub(r"\s+", " ", en["text"]).strip()
        if english.count('"') % 2:   # a speech that opens or closes in another verse (31:19 ends '...donkeys."')
            english = english.strip('"').strip() if english[0] == '"' or english[-1] == '"' else english
        return {"arabic": arabic, "english": english,
                "reference": f"Quran {s}:{a}", "translation": "Sahih International",
                "surah": ar["surah"]["englishName"], "url": f"https://quran.com/{s}/{a}"}
    except Exception:   # noqa: BLE001
        return None


def verified(entry: dict, fetch_hadith=hadith, fetch_quran=quran) -> dict | None:
    """The reference card data of a curated manners entry, fetched now and matched; None drops the topic."""
    src = entry.get("source") or {}
    if src.get("kind") == "hadith":
        h = fetch_hadith(src.get("collection", ""), str(src.get("number", "")))
        if not h:
            return None
        text = excerpt_in(src.get("excerpt", ""), h["english"])
        if not text:
            return None
        return {"kind": "hadith", "reference": h["reference"], "url": h["url"], "text": text, "full": h["english"],
                "speaker": src.get("speaker", "prophet")}
    if src.get("kind") == "quran":
        q = fetch_quran(src.get("ayah", ""))
        if not q:
            return None
        if src.get("excerpt") and norm(src["excerpt"]) != norm(q["english"]):
            return None   # the list's copy no longer matches the translation: never show a different text
        return {"kind": "quran", "reference": f"{q['reference']} ({q['translation']})", "url": q["url"],
                "text": q["english"], "arabic": q["arabic"], "surah": q["surah"], "full": q["english"]}
    return None
