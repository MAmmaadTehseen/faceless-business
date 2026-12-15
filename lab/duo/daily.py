"""lab/duo/daily.py: one automatic Ten Tongues "Two Places" Short for one language.

  python lab/duo/daily.py --lang fr [--id tentongues-123] [--max-usd 0.30]

Steps (provider:model from lab/kit/llm_config.json; env LAB_STEP_<NAME> overrides one step, hold mode does that):
  words   (lunaroute:glm-5.3, thinking off)  5 picture words + 4 quick words + 4 song lines, from the picture library
  verify  (anthropic:claude-sonnet-5-5)       every translation, reading and sentence; problems go back to `words` once
  judge   (anthropic:claude-opus-5-5 vision)  both contact sheets; pass = score >= pass mark and nothing blocking
Everything else is code: picture library (pictures.json, Noto Emoji), never a word twice per language (used_<code>.json),
script/glyph/reading checks, fixed melodies (the hand-made samples' tunes), render (build.py), automatic checks
(30 s, voice gap >= 4 semitones, stretch <= 1.45, -14 LUFS). Look, voices, place and beat come from lab/duo/<code>.json.
Writes lab/out/duo-<id>/{<id>.mp4, data.json, result.json, costs.json, sheet0.jpg, sheet1.jpg}. No publishing.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
import traceback
import unicodedata
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(HERE), str(REPO / "lab" / "kit")]

from llm import BudgetExceeded, Client, StepFailed  # noqa: E402
from passmark import pass_score  # noqa: E402

PASS_SCORE = pass_score()
LANGS = {"fr": "French", "it": "Italian", "ja": "Japanese", "zh": "Mandarin", "de": "German", "pt": "Portuguese",
         "ru": "Russian", "ar": "Arabic", "hi": "Hindi", "es": "Spanish"}
LATIN = ("fr", "it", "de", "pt", "es")           # roman == native
EMOJI = REPO / "motion" / "public" / "emoji"
NOTO = "https://raw.githubusercontent.com/googlefonts/noto-emoji/v2.047/png/512/emoji_u{}.png"
AR_CREDIT = ("Arabic voice: Piper ar_JO-clartts-medium, trained on the ClArTTS dataset (MBZUAI), "
             "licensed CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).")
PICS = {p["name"]: p for p in json.loads((HERE / "pictures.json").read_text())}
NOUN_OFFER, QUICK_OFFER = 45, 18
# Melodies of the hand-made samples (semitones over the singer's base): line -> (first half, second half).
TUNES = [([0, 0, 3], [7, 5, 3, 3, 0]), ([3, 3, 8, 8], [8, 7, 5, 3, 0]), ([7, 7, 10, 7, 5], [5, 3, 3, 0]),
         ([5, 5, 5, 5, 10], [10, 12, 12])]
MIN_GAP, MAX_STRETCH, LUFS = 4.0, 1.45, -14.0

SCRIPT = {  # what a native word may be written in (plus spaces and light punctuation)
    "fr": r"A-Za-zÀ-ÖØ-öø-ÿŒœ'’\-", "it": r"A-Za-zÀ-ÖØ-öø-ÿ'’\-", "de": r"A-Za-zÄÖÜäöüß\-", "pt": r"A-Za-zÀ-ÖØ-öø-ÿ\-",
    "es": r"A-Za-zÁÉÍÓÚÜÑáéíóúüñ¡¿\-", "ru": r"А-Яа-яЁё\-", "ar": r"ء-غف-يٰٱ",
    "hi": r"ऀ-ॿ", "ja": r"぀-ヿ一-鿿々ー", "zh": r"一-鿿"}
HARAKAT = re.compile("[ً-ْٰ]")
KANA = re.compile(r"^[぀-ヿー\s、。!?！？,.]+$")
PUNCT = " ,.!?！？、。'’-"


# ---------------------------------------------------------------- small helpers
def base(code: str) -> dict:
    """The language's fixed look, voices, place and beat (from the hand-made sample), without its words."""
    d = json.loads((HERE / f"{code}.json").read_text())
    return {k: v for k, v in d.items() if k not in ("words", "quick", "song", "description", "post_title", "word", "id")}


def used_path(code: str) -> Path:
    return HERE / f"used_{code}.json"


def used(code: str) -> list[str]:
    """Picture names this language has posted, oldest first. The hand-made sample's words count as used."""
    p = used_path(code)
    got = json.loads(p.read_text()) if p.exists() else []
    s = json.loads((HERE / f"{code}.json").read_text())
    return [w["pic"] for w in s["words"] + s["quick"] if w["pic"] not in got] + got


def offer(code: str, rng: random.Random) -> tuple[list[str], list[str]]:
    """Nouns never used by this language (all, once the library runs out: oldest first); quick words least-recent first."""
    u = used(code)
    nouns = [n for n, p in PICS.items() if not p["quick"] and n not in u]
    rng.shuffle(nouns)
    if len(nouns) < 12:   # library used up: the oldest come back, in order
        nouns += [n for n in u if n in PICS and not PICS[n]["quick"]][:NOUN_OFFER]
    fresh = [n for n, p in PICS.items() if p["quick"] and n not in u]
    rng.shuffle(fresh)
    old = [n for n in u if n in PICS and PICS[n]["quick"]]
    quick = (fresh + old)[:QUICK_OFFER]
    if "dance" not in quick and "dance" not in u[-40:]:
        quick[-1:] = ["dance"]
    return nouns[:NOUN_OFFER], quick


def syllables(code: str, text: str, tts: str | None = None) -> int:
    t = (tts or text).lower()
    if code == "zh":
        return len(re.findall(r"[一-鿿]", t))
    if code == "ja":
        return len(re.findall(r"[぀-ヿー]", re.sub(r"[ゃゅょャュョぁぃぅぇぉァィゥェォ]", "", t)))
    if code == "ar":
        return max(1, len(re.findall("[ً-ِ]", t)) + len(re.findall("[اوي](?![ً-ْ])", t)) // 2)
    if code == "hi":
        cons = re.findall(r"[अ-औ]|[क-हक़-य़](?!्)", t)
        return max(1, len(cons) - (1 if len(cons) > 2 and not re.search(r"[ा-ौ]$", t.strip(PUNCT)) else 0))
    vowels = "aeiouyàâäéèêëîïôöùûüáíóúãõœæ" if code != "ru" else "аеёиоуыэюя"
    return max(1, len(re.findall(f"[{vowels}]+", t)))


def tune(line: int, half: int, n: int) -> list[int]:
    """The sample melody for this line half, spread over n syllables (repeated first note when there are more)."""
    t = TUNES[line % 4][half]
    n = max(1, min(n, 6))
    if n >= len(t):
        return [t[0]] * (n - len(t)) + t
    return [t[round(i * (len(t) - 1) / max(1, n - 1))] for i in range(n)] if n > 1 else [t[-1]]


def strip_ar(s: str) -> str:
    return HARAKAT.sub("", s).replace("ٱ", "ا")


def norm_ar(s: str) -> str:
    s = strip_ar(s)
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ة", "ه"), ("ى", "ي")):
        s = s.replace(a, b)
    return s


def uses(code: str, native: str, line: str) -> bool:
    """The song line contains this word (or an inflected form of it)."""
    if code == "ar":
        w, ln = norm_ar(native).strip(PUNCT), norm_ar(line)
        w = w[2:] if w.startswith("ال") else w
        return len(w) >= 2 and w[: max(2, len(w) - 1)] in ln
    if code in ("ja", "zh", "hi"):
        return native.strip(PUNCT) in line
    w, ln = native.lower().strip(PUNCT), line.lower()
    return w[: max(3, len(w) - 2)] in ln if len(w) > 3 else re.search(rf"(^|\W){re.escape(w)}", ln) is not None


# ---------------------------------------------------------------- glyphs (code, before any money is spent)
_CMAPS: dict = {}


def cmap(path: Path, idx: int = 0) -> set | None:
    if not path.exists():
        return None
    if (path, idx) not in _CMAPS:
        from fontTools.ttLib import TTCollection, TTFont
        f = TTCollection(str(path)).fonts[idx] if str(path).endswith(".ttc") else TTFont(str(path))
        _CMAPS[(path, idx)] = set(f.getBestCmap())
    return _CMAPS[(path, idx)]


FONT_FILES = {  # the same files lab/chant/build.py FONTS draws with
    "latin": (REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf", 0),
    "deva": (Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"), 0),
    "cjk": (Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"), 0),
    "cjksc": (Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"), 2),
    "cyrillic": (Path("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"), 0),
    "arabic": (Path("/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"), 0)}
NATIVE_FONT = {"hi": "deva", "ja": "cjk", "zh": "cjksc", "ru": "cyrillic", "ar": "arabic"}


def missing_glyphs(text: str, font: str) -> list[str]:
    cm = cmap(*FONT_FILES[font])
    if cm is None:
        return []
    return sorted({c for c in text if not c.isspace() and ord(c) not in cm and unicodedata.category(c)[0] != "M"})


def too_wide(text: str, maxw: int = 900, size: int = 60) -> bool:
    try:
        from PIL import ImageFont
        return ImageFont.truetype(str(FONT_FILES["latin"][0]), size).getlength(text) > maxw
    except Exception:  # noqa: BLE001 - no Pillow/font offline: the length rule below still applies
        return len(text) > 22


# ---------------------------------------------------------------- the model's part
SCHEMA_WORD = {"type": "object", "required": ["en", "native", "roman", "pic"],
               "properties": {"en": {"type": "string"}, "native": {"type": "string", "minLength": 1},
                              "roman": {"type": "string", "minLength": 1}, "tts": {"type": "string"}, "pic": {"type": "string"}}}
SCHEMA_CHUNK = {"type": "object", "required": ["native", "roman"],
                "properties": {"native": {"type": "string", "minLength": 1}, "roman": {"type": "string", "minLength": 1},
                               "tts": {"type": "string"}}}
SCHEMA = {"type": "object", "required": ["words", "quick", "song"], "properties": {
    "words": {"type": "array", "minItems": 5, "maxItems": 5, "items": SCHEMA_WORD},
    "quick": {"type": "array", "minItems": 4, "maxItems": 4, "items": SCHEMA_WORD},
    "song": {"type": "array", "minItems": 4, "maxItems": 4, "items": {
        "type": "object", "required": ["en", "act", "a", "b", "chunks"],
        "properties": {"en": {"type": "string", "maxLength": 32}, "act": {"type": "string", "enum": ["eat", "on", "pop"]},
                       "a": {"type": "string"}, "b": {"type": "string"},
                       "chunks": {"type": "array", "minItems": 2, "maxItems": 2, "items": SCHEMA_CHUNK}}}}}}

RULES = {
    "fr": "No article on a single word (chat, not le chat).", "it": "No article on a single word.",
    "de": "Nouns capitalised, no article on a single word (Bär, not der Bär).", "pt": "No article on a single word.",
    "es": "No article on a single word.", "ru": "Single words in the nominative (adjectives masculine).",
    "ar": ("Modern Standard Arabic. native: plain letters, no harakat, no ال on single words. tts: the SAME letters fully "
           "vowelled with harakat (every letter that takes one), e.g. native قطة, tts قِطَّة. Song lines too: tts on every chunk."),
    "hi": "Everyday Hindi in Devanagari (the word people say, not Sanskritised). roman: simple (haathi, chai).",
    "ja": ("Write words as a Japanese person normally would (kanji where usual). tts: the reading in hiragana/katakana "
           "ONLY (no kanji), required on every word and chunk that contains kanji. roman: Hepburn without macrons (o, not ō)."),
    "zh": ("Simplified characters. roman: pinyin WITHOUT tone marks or tone numbers (xiongmao, not xióngmāo). Song chunks are "
           "chanted on the beat, not sung: keep each chunk 2-4 characters.")}


def prompt(code: str, nouns: list[str], quick: list[str]) -> str:
    L = LANGS[code]
    s = json.loads((HERE / f"{code}.json").read_text())
    example = {k: s[k] for k in ("words", "quick", "song")}
    for ln in example["song"]:
        for c in ln["chunks"]:
            c.pop("notes", None)
    lib = lambda names: ", ".join(f"{n} ({PICS[n]['en']}, {PICS[n]['kind']})" for n in names)  # noqa: E731
    return (
        f"You write a 30-second {L} vocabulary Short for English speakers. A traveller asks 'How do you say X?', a "
        f"{L} speaker answers. 5 picture words, then 4 quick words, then both sing 4 short silly lines made of those words.\n\n"
        f"Pick 5 picture words from NOUNS and 4 quick words from QUICK (at least 2 of the 4 from QUICK; the others may "
        f"be NOUNS). Every word is shown with its picture, so `pic` is the library name and `en` is EXACTLY the library's "
        f"English word. Choose words a {L} speaker says every day and that make a fun song together.\n"
        f"NOUNS: {lib(nouns)}\nQUICK: {lib(quick)}\n\n"
        f"Rules:\n- native: the default everyday {L} word for that picture, correctly spelled. {RULES[code]}\n"
        + ("- roman: identical to native.\n" if code in LATIN else
           "- roman: a simple pronunciation guide for English readers, plain ASCII letters only.\n")
        + "- Words short enough to say in under a second: at most 4 syllables.\n"
        "- song: 4 lines about this video's pictures. Each line has 2 chunks (first half, second half), each chunk at "
        "most 3 words and at most 6 syllables, grammatical and natural, simple enough for a children's song. Every line "
        "uses at least one of the 9 words (inflected forms are fine) and together the lines use at least 5 of them. "
        "a and b are pic names of this video's words shown while the line is sung. act: 'eat' (a eats or drinks b: a "
        "must be an animal, b a food or drink), 'on' (a sits on / wears / is under b), 'pop' (a and b dance together). "
        "en: the line's English meaning, at most 28 characters. The last line ends with an exclamation (dance, sing, run...).\n"
        "- Family friendly: no pork, alcohol, violence, insults or words with a rude second meaning.\n\n"
        f"Example of the target quality (a different video in this language; use DIFFERENT words):\n"
        f"{json.dumps(example, ensure_ascii=False)}")


def check(code: str, d: dict, nouns: list[str], quick: list[str]) -> list[str]:
    """Code rules (glyphs, scripts, readings, lengths, pictures). Returns problems; empty = fine."""
    e: list[str] = []
    allw = d["words"] + d["quick"]
    pics = [w["pic"] for w in allw]
    for i, w in enumerate(allw):
        where = f"{'words' if i < 5 else 'quick'}[{i if i < 5 else i - 5}]"
        p = PICS.get(w["pic"])
        if not p or (i < 5 and w["pic"] not in nouns) or (i >= 5 and w["pic"] not in nouns + quick):
            e.append(f"{where}: pic {w['pic']!r} is not in the offered list")
            continue
        if w["en"].strip().lower() != p["en"].lower():
            e.append(f"{where}: en must be exactly {p['en']!r} for pic {w['pic']}")
        e += word_rules(code, where, w, 4)
    if len(set(pics)) != 9 or len({PICS[p]["cp"] for p in pics if p in PICS}) != len(set(pics)):
        e.append("all 9 pictures must be different")
    if sum(1 for w in d["quick"] if PICS.get(w["pic"], {}).get("quick")) < 2:
        e.append("at least 2 quick words must come from QUICK")
    natives = [w["native"] for w in allw]
    if len({n.lower() for n in natives}) != 9:
        e.append("all 9 native words must be different")
    text_all = []
    for i, ln in enumerate(d["song"]):
        where = f"song[{i}]"
        if ln["a"] not in pics or ln["b"] not in pics:
            e.append(f"{where}: a and b must be pic names of this video's 9 words")
        elif ln["act"] == "eat" and (PICS[ln["a"]]["kind"] != "animal" or (PICS[ln["b"]]["kind"] not in ("food", "drink") and ln["b"] != "fish")):
            e.append(f"{where}: act 'eat' needs an animal as a and a food or drink as b (else use 'pop')")
        for j, c in enumerate(ln["chunks"]):
            e += word_rules(code, f"{where}.chunks[{j}]", c, {"ja": 8, "zh": 4, "ar": 7}.get(code, 6), song=True)
        line = " ".join(c["native"] for c in ln["chunks"])
        text_all.append(line)
        if not any(uses(code, n, line) for n in natives):
            e.append(f"{where}: uses none of the 9 words")
        if too_wide(ln["en"], 900, 36):
            e.append(f"{where}: en too long")
    n_used = sum(1 for n in natives if any(uses(code, n, t) for t in text_all))
    if n_used < 5:
        e.append(f"the song uses only {n_used} of the 9 words; use at least 5")
    return e


def word_rules(code: str, where: str, w: dict, max_syl: int, song: bool = False) -> list[str]:
    e = []
    nat, rom, tts = w["native"].strip(), w["roman"].strip(), (w.get("tts") or "").strip()
    body = re.sub(f"[{re.escape(PUNCT)}]", "", nat)
    if not body or re.sub(f"[{SCRIPT[code]}]", "", body):
        bad = "".join(sorted(set(re.sub(f"[{SCRIPT[code]}]", "", body))))
        e.append(f"{where}: native {nat!r} has characters outside {LANGS[code]} script: {bad!r}")
    if code == "ar" and HARAKAT.search(nat):
        e.append(f"{where}: native must be plain letters without harakat (put the vowelled form in tts)")
    if code in LATIN:
        if rom.lower() != nat.lower():
            e.append(f"{where}: roman must be identical to native")
    elif not re.fullmatch(r"[A-Za-z' ,.!?\-]+", rom):
        e.append(f"{where}: roman {rom!r} must be plain ASCII letters (no tone marks, macrons or digits)")
    if code == "ja":
        if re.search(r"[一-鿿々]", nat) and not tts:
            e.append(f"{where}: tts (kana reading) is required when native has kanji")
        if tts and not KANA.match(tts):
            e.append(f"{where}: tts {tts!r} must be hiragana/katakana only")
    if code == "ar":
        if not tts:
            e.append(f"{where}: tts with harakat is required")
        else:
            words = [x for x in re.split(r"[\s،,.!?]+", tts) if x]
            if any(not HARAKAT.search(x) for x in words):
                e.append(f"{where}: every word of tts {tts!r} needs harakat")
            if norm_ar(tts).replace(" ", "").strip(PUNCT + "،") != norm_ar(nat).replace(" ", "").strip(PUNCT + "،"):
                e.append(f"{where}: tts letters must be the same as native ({nat!r}) plus harakat only")
    if code not in ("ja", "ar") and tts and tts != nat:
        e.append(f"{where}: leave tts out for {LANGS[code]}")
    big = rom.upper() + ("" if song else "!")
    miss = missing_glyphs(big + " " + w.get("en", ""), "latin")
    if miss:
        e.append(f"{where}: letters {''.join(miss)!r} cannot be drawn; use plain letters")
    if code in NATIVE_FONT and missing_glyphs(nat, NATIVE_FONT[code]):
        e.append(f"{where}: native has characters the font lacks: {''.join(missing_glyphs(nat, NATIVE_FONT[code]))!r}")
    if too_wide(big):
        e.append(f"{where}: {big!r} is too long for the screen; shorter please")
    if syllables(code, nat, tts or None) > max_syl:
        e.append(f"{where}: {nat!r} is too long (at most {max_syl} {'characters' if code == 'zh' else 'syllables'})")
    if song and len(nat.split()) > 3 and code not in ("ja", "zh"):
        e.append(f"{where}: at most 3 words per chunk")
    return e


def finish(code: str, d: dict) -> dict:
    """Melodies and the fields build.py / the publisher need."""
    for w in d["words"] + d["quick"]:
        w["en"] = PICS[w["pic"]]["en"]
        if code not in ("ja", "ar"):
            w.pop("tts", None)
    for i, ln in enumerate(d["song"]):
        for j, c in enumerate(ln["chunks"]):
            if code not in ("ja", "ar"):
                c.pop("tts", None)
            c["notes"] = None if code == "zh" else tune(i, j, syllables(code, c["native"], c.get("tts")))
    return d


TRANSIENT = re.compile(r"HTTP (429|5\d\d)|overloaded|Timeout|URLError|ConnectionError|OSError|RemoteDisconnected", re.I)


def patient(fn, what: str, tries: int = 8):
    """A busy or flaky gateway (HTTP 429/5xx, timeouts) is waited out, never counted as a content failure."""
    for k in range(tries):
        try:
            return fn()
        except StepFailed as ex:
            if not TRANSIENT.search(str(ex)) or k == tries - 1:
                raise
            wait = min(30 * 2 ** k, 180)
            print(f"{what}: gateway busy ({str(ex)[:120]}); waiting {wait} s", flush=True)
            time.sleep(wait)


def write(cli: Client, code: str, rng: random.Random, result: dict, fix: dict | None = None) -> dict:
    """GLM writes (free); code checks; up to 3 fresh attempts. With fix={'draft','problems'} it repairs a draft."""
    last = []
    for attempt in range(3):
        nouns, quick = fix["offer"] if fix else offer(code, rng)
        p = prompt(code, nouns, quick)
        if fix:
            p += ("\n\nYour draft was:\n" + json.dumps(fix["draft"], ensure_ascii=False) + "\nA native-speaker check "
                  "found these problems:\n" + json.dumps(fix["problems"], ensure_ascii=False) +
                  "\nFix exactly these (you may swap a word for another offered one); keep everything else.")
        try:
            d = patient(lambda: cli.json_step("words", p, SCHEMA, max_tokens=3000, check=lambda o: check(code, o, nouns, quick)),
                        "words")
            d["_offer"] = [nouns, quick]
            return d
        except StepFailed as ex:
            last = str(ex)
            result.setdefault("write_failures", []).append(last[:400])
            print(f"words: attempt {attempt + 1} failed: {last[:300]}", flush=True)
    raise StepFailed(f"words: no valid draft after 3 attempts ({last[:200]})")


VSCHEMA = {"type": "object", "required": ["problems"], "properties": {"problems": {"type": "array", "items": {
    "type": "object", "required": ["where", "problem"],
    "properties": {"where": {"type": "string"}, "problem": {"type": "string"}, "fix": {"type": "string"}}}}}}


def verify(cli: Client, code: str, d: dict) -> list[dict]:
    L = LANGS[code]
    show = {"words": [{k: w.get(k) for k in ("en", "native", "roman", "tts") if w.get(k)} for w in d["words"]],
            "quick": [{k: w.get(k) for k in ("en", "native", "roman", "tts") if w.get(k)} for w in d["quick"]],
            "song": [{"en": ln["en"], "chunks": [{k: c.get(k) for k in ("native", "roman", "tts") if c.get(k)} for c in ln["chunks"]]}
                     for ln in d["song"]]}
    extra = {"ja": " tts is the kana the voice reads: it must be the correct reading of native.",
             "ar": " tts is what the voice reads: native fully vowelled; check every haraka is correct.",
             "zh": " roman is pinyin without tones on purpose (the font has no tone marks); that is correct."}.get(code, "")
    return cli.json_step("verify", (
        f"You are a native {L} speaker and teacher checking a children's vocabulary Short before it is published.\n"
        f"Each word is shown with a picture of its English meaning (en). Check:\n"
        f"1. native is the default everyday {L} word for en (correct spelling, standard form), not a rare, regional or "
        f"narrower word.\n2. roman is a fair pronunciation guide for English readers.{extra}\n"
        f"3. Each song line (its two chunks together) is grammatical, sounds natural in a simple children's song, and "
        f"means its en.\n4. Nothing is rude, embarrassing or has an unfortunate double meaning.\n"
        "List only real errors a native speaker would object to, not taste or style. For each: where (e.g. words[2], "
        "quick[0], song[3]), problem, and the corrected text in fix. Empty list if everything is right.\n"
        + json.dumps(show, ensure_ascii=False)), VSCHEMA, max_tokens=2500)["problems"]


JSCHEMA = {"type": "object", "required": ["score", "blocking", "notes"], "properties": {
    "score": {"type": "number", "minimum": 0, "maximum": 100}, "blocking": {"type": "array", "items": {"type": "string"}},
    "notes": {"type": "string"}}}


def judge(cli: Client, code: str, d: dict, out: Path) -> dict:
    words = [(w["en"], w["roman"], w["native"], w["pic"]) for w in d["words"] + d["quick"]]
    return cli.json_step("judge", (
        f"You judge a 9:16 YouTube Short (30 s, {LANGS[code]} words for English speakers) from two contact sheets: the "
        "first shows seconds 0-15, the second seconds 15-30, 1.6 frames a second, left to right, top to bottom.\n"
        "Format: a traveller in a living room asks 'How do you say X?' (blue question text, the picture on the wall); the "
        f"camera swings to a {LANGS[code]} speaker in another place who answers (yellow word, native script below, the "
        "picture in a frame). 5 picture words, then 'Okay, faster!' and 4 quick words, then both meet and sing (or chant) "
        "4 lines made of those words while the pictures dance at their feet.\n"
        f"Expected (English, guide, native, picture): {json.dumps(words, ensure_ascii=False)}\n"
        f"Song lines: {json.dumps([ln['en'] for ln in d['song']], ensure_ascii=False)}\n"
        "Score 0-100 for professional quality and clarity for a scrolling viewer (the hand-made reference Shorts of this "
        "format scored 82-88). blocking = defects that must stop release: a picture that does not show its word, wrong or "
        "garbled word, missing-glyph boxes, cropped or overlapping text, text touching the frame edge, a hand or arm "
        "covering a face or the picture, broken, empty or black frames, characters drawn broken. Empty list if none. "
        "Do not list taste."), JSCHEMA, images=[out / "sheet0.jpg", out / "sheet1.jpg"], max_tokens=1500)


# ---------------------------------------------------------------- pictures (Noto Emoji, Apache-2.0)
def ensure_pics(names) -> None:
    from PIL import Image
    for n in sorted(set(names)):
        dst = EMOJI / f"{n}.png"
        if dst.exists() or not n:
            continue
        cp, data = PICS[n]["cp"], None
        for cand in (cp, cp + "_fe0f"):
            for _ in range(3):
                try:
                    with urllib.request.urlopen(NOTO.format(cand), timeout=30) as r:
                        data = r.read()
                    break
                except Exception:  # noqa: BLE001 - try again, then the next spelling
                    time.sleep(2)
            if data:
                break
        if not data:
            raise StepFailed(f"picture {n} ({cp}) could not be downloaded")
        tmp = dst.with_suffix(".src.png")
        tmp.write_bytes(data)
        im = Image.open(tmp).convert("RGBA")
        im = im.crop(im.getchannel("A").getbbox())          # cropped to its edges and centred, like the hand-picked set
        side = max(im.size)
        sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        sq.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
        sq.resize((512, 512), Image.LANCZOS).save(dst)
        tmp.unlink()


# ---------------------------------------------------------------- metadata
def meta(code: str, d: dict, day: datetime) -> dict:
    s = json.loads((HERE / f"{code}.json").read_text())
    L, flag = LANGS[code], s["post_title"].split()[-1]
    w = d["words"]
    titles = [f"Can you learn 9 {L} words in 30 seconds? {flag}",
              f"How do you say {w[0]['en']} in {L}? {flag}",
              f"{w[0]['en'].capitalize()}, {w[1]['en']}, {w[2]['en']}... in {L}! Can you keep up? {flag}"]
    pair = lambda x: x["en"] + " = " + (x["native"] if x["native"].lower() == x["roman"].lower() else f"{x['roman']} ({x['native']})")  # noqa: E731
    verb = "chant" if code == "zh" else "sing"
    desc = (f"Learn 9 everyday {L} words in 30 seconds, then {verb} them in one silly song: "
            + ", ".join(pair(x) for x in d["words"] + d["quick"]) + ".")
    if code == "ar":
        desc += "\n" + AR_CREDIT
    slug = "-".join(re.sub(r"[^a-z0-9]+", "", x["en"].lower()) for x in w[:2])
    return {"title": titles[day.toordinal() % len(titles)], "screen_title": s["title"], "description": desc,
            "hashtags": s["hashtags"], "word": f"duo-{L.lower()}-{slug}"}


# ---------------------------------------------------------------- run
def auto_checks(st: dict) -> dict:
    ev = st["events"]
    c = {"seconds": st["seconds"], "lufs": st["lufs"], "voice_hz": st["voice_hz"], "voice_gap_semitones": st["voice_gap_semitones"],
         "max_stretch_english": max(e["stretch"] for e in ev if e["kind"] in ("ask", "say")),
         "max_stretch_native": max(e["stretch"] for e in ev if e["kind"] not in ("ask", "say"))}
    c["fails"] = [x for x, bad in (
        (f"length {c['seconds']} s (want 30)", abs(c["seconds"] - 30) > 0.1),
        (f"loudness {c['lufs']} LUFS (want -14 +-1)", c["lufs"] is None or abs(c["lufs"] - LUFS) > 1.0),
        (f"voice gap {c['voice_gap_semitones']} semitones (want >= {MIN_GAP})", c["voice_gap_semitones"] < MIN_GAP),
        (f"stretch {max(c['max_stretch_english'], c['max_stretch_native'])} (want <= {MAX_STRETCH})",
         max(c["max_stretch_english"], c["max_stretch_native"]) > MAX_STRETCH)) if bad]
    c["pass"] = not c["fails"]
    return c


def run(args, out: Path, result: dict) -> dict:
    code = args.lang
    day = datetime.now(timezone.utc)
    rng = random.Random(f"{code}-{day:%Y%m%d}-{args.id}-{args.attempt}")
    cli = Client(out, max_usd=args.max_usd)
    d = write(cli, code, rng, result)
    for rnd in range(1, args.verify_rounds + 1):
        problems = patient(lambda: verify(cli, code, d), "verify", 4)
        result.setdefault("verify", []).append({"round": rnd, "problems": problems})
        if not problems:
            break
        if rnd == args.verify_rounds:
            raise StepFailed(f"verify: problems remain after {rnd} rounds: {json.dumps(problems, ensure_ascii=False)[:400]}")
        d = write(cli, code, rng, result, fix={"draft": {k: d[k] for k in ("words", "quick", "song")}, "problems": problems,
                                                "offer": d["_offer"]})
    d.pop("_offer", None)
    data = {**base(code), **finish(code, d), "id": args.id, "style": "duo"}
    m = meta(code, data, day)
    data.update(m, title=m["screen_title"])          # build.py draws `title` on screen
    result.update(word=m["word"], words=[w["en"] for w in data["words"] + data["quick"]])
    ensure_pics([w["pic"] for w in data["words"] + data["quick"]] + ["fast"] + [x[k] for x in data["song"] for k in "ab"])
    (out / "duo.json").write_text(json.dumps(data, indent=1, ensure_ascii=False))
    import build as B                                  # heavy imports (TTS, numpy) only once the words are checked
    st = B.build_audio(data, out)
    B.render(data, out)
    checks = auto_checks(st)
    result["checks"] = checks
    result["checks_pass"] = checks["pass"]
    # the publisher's data: on-screen title stays in duo.json; the post title goes to data.json
    (out / "data.json").write_text(json.dumps({**data, "title": m["title"]}, indent=1, ensure_ascii=False))
    if not checks["pass"]:
        result["pass"] = False
        result["error"] = "automatic checks: " + "; ".join(checks["fails"])
        return result
    j = patient(lambda: judge(cli, code, data, out), "judge", 4)
    result["judge"] = j
    result["pass_score"] = PASS_SCORE
    result["pass"] = bool(j["score"] >= PASS_SCORE and not j["blocking"])
    return result


def remember(code: str, data: dict) -> None:
    """Passed: these pictures are used for this language (re-used quick words move to the end)."""
    p = used_path(code)
    u = json.loads(p.read_text()) if p.exists() else []
    for w in data["words"] + data["quick"]:
        if w["pic"] in u:
            u.remove(w["pic"])
        u.append(w["pic"])
    p.write_text(json.dumps(u, ensure_ascii=False) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", required=True, choices=sorted(LANGS))
    ap.add_argument("--id")
    ap.add_argument("--max-usd", type=float, default=0.30)
    ap.add_argument("--verify-rounds", type=int, default=2)
    ap.add_argument("--attempts", type=int, default=2, help="a Short that fails its checks or the judge is made again "
                    "with fresh words, up to this many times (within --max-usd)")
    args = ap.parse_args()
    args.id = args.id or f"tentongues-{args.lang}-{int(time.time())}"
    args.id = f"{args.id}-{args.lang}" if not args.id.endswith(f"-{args.lang}") else args.id
    out = REPO / "lab" / "out" / f"duo-{args.id}"
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    earlier = []
    for args.attempt in range(1, args.attempts + 1):
        result = {"id": args.id, "lang": args.lang, "style": "duo", "attempt": args.attempt}
        try:
            result = run(args, out, result)
        except (BudgetExceeded, StepFailed, SystemExit, Exception) as e:  # fail loudly, but always write result.json
            result.update({"pass": False, "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-2000:]})
        if result.get("pass") or "BudgetExceeded" in str(result.get("error", "")) or args.attempt == args.attempts:
            break
        if not ("judge" in result or "checks_pass" in result or str(result.get("error", "")).startswith("StepFailed")):
            break                                     # a crash is not retried: it would crash again
        earlier.append({k: result.get(k) for k in ("word", "error", "judge", "checks", "verify") if result.get(k)})
        print(f"attempt {args.attempt} did not pass ({str(result.get('error') or result.get('judge'))[:200]}); fresh words", flush=True)
        for f in out.glob(f"{args.id}.mp4"):
            f.unlink()
    if earlier:
        result["earlier_attempts"] = earlier
    costs = json.loads((out / "costs.json").read_text()) if (out / "costs.json").exists() else []
    result["usd"] = round(sum(c.get("usd", 0) for c in costs), 4)
    result["video"] = str(out / f"{args.id}.mp4")
    if result.get("pass"):
        remember(args.lang, json.loads((out / "data.json").read_text()))
    result["seconds"] = round(time.time() - t0, 1)
    (out / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in result.items() if k != "trace"}, indent=1, ensure_ascii=False))
    sys.exit(0 if result.get("pass") else 1)


if __name__ == "__main__":
    main()
