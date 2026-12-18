"""lab/explain/manners.py: the "manners scene" Short of Islam Heritage Daily (owner 2026-12-17).

Two white-line people act one everyday manner: B (Sami) does it wrong, A (Rayan) does it well, A kindly tells B
"our Prophet, peace be upon him, taught us this", the exact reference is shown on a card and read (hadith English
text, or for the Quran "Its meaning:" + the Sahih International translation; Arabic is never recited), then B does it
right and the Short ends on a question.

What the model may NOT do, enforced here in code:
- choose or write the reference: topics and references come only from channels/islamheritage/manners.json, and the
  text is fetched now from sunnah.com / api.alquran.cloud and matched word for word (manners_src.py); a failed fetch or a
  mismatch drops the topic before anything is written or rendered;
- name the Prophet, Allah, the Quran, hadith, rewards, sins or rulings in its own lines (the teach line and the
  reference beat are written by code);
- mock the person who gets it wrong.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

import manners_src as MS

HERE = Path(__file__).resolve().parent
A_NAME, B_NAME = "Rayan", "Sami"   # ordinary names that are not the names of prophets or companions
TITLE_TAG = "#islamicheritage"

# words the model's own lines may never contain: every religious statement comes from the fetched reference only
RELIGIOUS = re.compile(r"\b(prophet|messenger|muhammad|allah|god|lord|quran|qur'?an|hadith|hadeeth|sunnah?|bukhari|"
                       r"sahih|verse|surah|ayah|scripture|islam(ic)?|muslims?|haram|halal|sins?|sinful|forbidden|obligatory|"
                       r"fard|wajib|sunnah|makruh|fatwa|ruling|paradise|jannah|hell|reward(s|ed)?|punish\w*|angels?|satan|devil|"
                       r"shaytan|blessed|sacred|holy|sect|shia|sunni|salafi|sufi|deobandi|barelvi|imam|scholar|companions?|sahab\w*|"
                       r"caliph|umar|abu bakr|ali|aisha|fatima|jesus|christian\w*|jew\w*|hindu\w*)\b", re.I)
MOCK = re.compile(r"\b(stupid|idiot|dumb|fool(ish)?|loser|lazy|ugly|clown|shame on|rude boy|silly|pathetic|annoying|"
                  r"embarrass\w*|laugh(s|ed)? at|mock\w*)\b", re.I)

SCHEMA = {"type": "object", "required": ["hook_question", "good", "bad", "fixed", "payoff", "end_question", "takeaway",
                                         "hook_title", "emoji", "description", "hashtags"], "properties": {
    "hook_question": {"type": "string"}, "good": {"type": "string"}, "bad": {"type": "string"},
    "fixed": {"type": "string"}, "payoff": {"type": "string"}, "end_question": {"type": "string"},
    "takeaway": {"type": "string"}, "hook_title": {"type": "string"}, "emoji": {"type": "string"},
    "description": {"type": "string"}, "hashtags": {"type": "array", "items": {"type": "string"}}}}


def topics() -> list[dict]:
    return json.loads((HERE / "channels" / "islamheritage" / "manners.json").read_text())["topics"]


def is_manners_day(cfg: dict, day: dt.date | None = None) -> bool:
    """channel.json manners_share (0..1): the share of days that get a manners scene, spread evenly over the days
    (0.5 = every other day). The day decides, so every slot of one day uses the same format."""
    share = float(cfg.get("manners_share") or 0)
    if share <= 0:
        return False
    if share >= 1:
        return True
    n = (day or dt.datetime.utcnow().date()).toordinal()
    return int((n + 1) * share) > int(n * share)


def wanted(topic_arg: str, cfg: dict) -> tuple[bool, str | None]:
    """(manners format?, forced topic key). --topic 'manners' = any manners topic; 'manners:<key>' = that one."""
    t = (topic_arg or "").strip()
    if t.lower().startswith("manners"):
        key = t.split(":", 1)[1].strip() if ":" in t else None
        return True, key or None
    if t:
        return False, None
    return is_manners_day(cfg), None


def candidates(used: list[str], forced: str | None = None) -> list[dict]:
    """Forced key first; else unused topics in list order; when all were used, the least recently used first."""
    ts = topics()
    if forced:
        hit = [t for t in ts if t["key"] == forced]
        if not hit:
            raise ValueError(f"unknown manners topic {forced!r}")
        return hit
    seen = [u.split(":", 1)[1] for u in used if u.lower().startswith("manners:")]
    fresh = [t for t in ts if t["key"] not in seen]
    if fresh:
        return fresh
    order = {k: i for i, k in enumerate(seen)}   # earliest use first
    return sorted(ts, key=lambda t: order.get(t["key"], -1))


def spoken_reference(ref: dict, entry: dict) -> str:
    """What the narrator says over the reference card. Hadith: the curated intro + the fetched English text, with
    '(ﷺ)' read as 'peace be upon him'. Quran: the surah and verse, then 'Its meaning:' + the translation; the Arabic is
    shown on the card and never recited."""
    if ref["kind"] == "quran":
        s, a = ref["reference"].split()[1].split(":")
        text = re.sub(r"[\[\]]", "", ref["text"])
        intro = f"The Quran says, in Surah {ref['surah']}, verse {a}. Its meaning:"
    else:
        text = ref["text"]
        intro = entry["source"].get("intro") or "The Prophet, peace be upon him, said:"
    text = text.replace("(ﷺ)", ", peace be upon him,").replace("ﷺ", ", peace be upon him,")
    text = re.sub(r"\(i\.\s*e\.\)\s*", "", text)
    text = re.sub("[\u2018\u2019\u02bc]", "'", text)
    # quote marks go, apostrophes inside words (Don't, Allah's) stay
    text = "".join(c for j, c in enumerate(text) if c not in MS.QUOTES
                   or (c == "'" and 0 < j < len(text) - 1 and text[j - 1].isalpha() and text[j + 1].isalpha()))
    text = re.sub(r"\s+([,.!?;:])", r"\1", text)
    text = re.sub(r",\s*([!?.])", r"\1", text)
    text = re.sub(r"([,;:])\1+", r"\1", text)
    text = re.sub(r"\s+", " ", text).strip().rstrip(",;: ")
    if not text.endswith((".", "!", "?")):
        text += "."
    if text[0].islower():
        text = text[0].upper() + text[1:]
    return f"{intro} {text}"


def card_header(ref: dict, entry: dict) -> str:
    if ref["kind"] == "quran":
        return f"Quran · Surah {ref['surah']}"
    intro = (entry["source"].get("intro") or "").lower()
    return "The Prophet ﷺ said:" if intro.startswith("the prophet") else ref["reference"].rsplit(" ", 1)[0]


def teach_line(i: int = 0, kind: str = "hadith") -> str:
    """Hadith: the owner's line. Quran: the verse is Allah's word, so the line names the Quran, not the Prophet."""
    if kind == "quran":
        return [f"{A_NAME} smiles: the Quran teaches us this.",
                f"{A_NAME} says kindly: the Quran teaches us this."][i % 2]
    return [f"{A_NAME} smiles: our Prophet, peace be upon him, taught us this.",
            f"{A_NAME} says kindly: our Prophet, peace be upon him, taught us this."][i % 2]


def line_errors(o: dict) -> list[str]:
    """Code rules for the model's lines (the beat checks run again on the built Short)."""
    e = []
    q = (o.get("hook_question") or "").strip()
    if not (q.endswith("?") and len(q.split()) <= 9 and len(re.findall(r"[.?!]", q)) == 1):
        e.append(f"hook_question: ONE question of at most 9 words, ending with '?': {q!r}")
    for k, lo, hi in (("good", 6, 18), ("bad", 4, 14), ("fixed", 5, 16), ("payoff", 3, 12)):
        n = len((o.get(k) or "").split())
        if not lo <= n <= hi:
            e.append(f"{k}: {lo}-{hi} words, got {n}")
    eq = (o.get("end_question") or "").strip()
    if not (eq.endswith("?") and len(eq.split()) <= 9):
        e.append(f"end_question: one short question to the viewer (<= 9 words, ending with '?'): {eq!r}")
    if A_NAME not in (o.get("good") or ""):
        e.append(f"good: name {A_NAME} (he does it well)")
    if B_NAME not in (o.get("bad") or ""):
        e.append(f"bad: name {B_NAME} (he does it wrong)")
    if B_NAME not in (o.get("fixed") or ""):
        e.append(f"fixed: name {B_NAME} (now he does it right)")
    for k in ("hook_question", "good", "bad", "fixed", "payoff", "end_question", "takeaway", "hook_title", "description"):
        v = o.get(k) or ""
        m = RELIGIOUS.search(v)
        if m:
            e.append(f"{k}: never write {m.group(0)!r} (the reference beat and the teach line are added by code; your lines "
                     "describe only what the people do)")
        m = MOCK.search(v)
        if m:
            e.append(f"{k}: never mock or insult {B_NAME} ({m.group(0)!r}); he simply learns")
        if re.search(r"\d", v) and k != "hashtags":
            e.append(f"{k}: no numbers or digits (write 'three' as a word if the scene needs it)")
    if len(o.get("takeaway") or "") > 44:
        e.append("takeaway: at most 44 characters")
    if len(o.get("hook_title") or "") > 34:
        e.append("hook_title: at most 34 characters")
    em = (o.get("emoji") or "").strip()
    if not (1 <= len(em) <= 3 and not re.search(r"[\w#?]", em)):
        e.append("emoji: exactly one emoji")
    if any(c in BAD_EMOJI for c in em):   # round 8: a breastfeeding emoji on 'mother first'
        e.append("emoji: use a plain everyday one for the scene (e.g. \U0001F91D \U0001F60A \U0001F6AA \U0001F6CD), not this one")
    first = re.split(r"(?<=[.?!])\s", (o.get("description") or "").strip())[0]
    if not first or len(first) > 125:
        e.append("description: the first sentence under 125 characters")
    return e


BAD_EMOJI = set("\U0001F931\U0001F930\U0001FAC3\U0001FAC4\U0001F37C\U0001F48B\U0001F498\U0001F51E\U0001F377\U0001F37A\U0001F37B"
                "\U0001F942\U0001F437\U0001F416\U0001F953\U0001F52B\U0001F480\U0001F595\U0001F351\U0001F346")


def named(line: str) -> str:
    """The curated scene lines say A and B; the model gets the two names, so it cannot mix the people up."""
    return re.sub(r"\bB\b", B_NAME, re.sub(r"\bA\b", A_NAME, line))


def prompt(text: str, entry: dict, ref: dict) -> str:
    return (f"{text}\n\nToday's Short is a MANNERS SCENE (acted by two plain white-line people) about: {entry['topic']}.\n"
            f"The scene the animation shows (fixed, do not change it):\n- {B_NAME} does it wrong: {named(entry['bad'])}\n"
            f"- {A_NAME} does it well: {named(entry['good'])}\n- after {A_NAME} kindly tells him why, {B_NAME} does it right: {named(entry['fixed'])}\n"
            f"The reference shown and read after the teach line (code adds it, word for word): {ref['reference']}: "
            f"\"{ref['text']}\"\n\nWrite the narrator's lines, plain spoken English, warm and calm, present tense:\n"
            f"- hook_question: ONE curiosity question (<= 9 words) about the everyday situation that a viewer can picture "
            f"(e.g. 'What if nobody answers your knock?'). Said over {B_NAME} doing it wrong, so it should make viewers "
            f"want to know the right way. If it names {B_NAME}, it must match that picture (never swap who walks, sits, "
            "speaks or waits).\n"
            f"- good: {A_NAME} does it well (6-18 words), say exactly what he does, step by step.\n"
            f"- bad: {B_NAME} does the opposite (4-14 words), plainly, without mocking him.\n"
            f"- fixed: {B_NAME} now does it right (5-16 words), e.g. 'Next time, {B_NAME} ...'.\n"
            "- payoff: one short warm line (3-12 words) on why it matters between people (no religion words).\n"
            "- end_question: ONE short question to the viewer (<= 9 words) they answer in the comments.\n"
            "- takeaway: the lesson on a card, <= 44 characters (e.g. 'Knock three times, then let it go').\n"
            "- hook_title: the question on screen, <= 34 characters.\n- emoji: ONE emoji that shows the scene.\n"
            "- description: 1-2 plain sentences (first under 125 characters).\n- hashtags: #shorts plus 3-5 relevant ones.\n"
            "Hard rules (code rejects a draft that breaks one): never write the words Prophet, Allah, God, Quran, hadith, "
            "sunnah, Islam, Muslim, reward, sin, haram, halal, paradise or any ruling: the teach line and the reference are "
            f"added by code. No numbers or digits. Never mock or insult {B_NAME}: he is a friend who learns. No names other "
            f"than {A_NAME} and {B_NAME}.")


def build(entry: dict, ref: dict, o: dict, day_salt: int = 0) -> dict:
    """The data file of the Short: the beat skeleton is fixed by code; the model's lines fill it."""
    kind, var = entry["scene"], entry.get("variant")
    sc = lambda phase, **kw: {"type": "scene", "scene": kind, "phase": phase, **({"variant": var} if var else {}), **kw}  # noqa: E731
    say_ref = spoken_reference(ref, entry)
    beats = [
        {"say": o["hook_question"].strip(), "visual": sc("bad")},
        {"say": o["good"].strip(), "visual": sc("good")},
        {"say": o["bad"].strip(), "visual": sc("bad", watch=True)},
        {"say": teach_line(day_salt, ref["kind"]), "visual": sc("teach")},
        {"say": say_ref, "visual": {"type": "ref"}},
        {"say": o["fixed"].strip(), "visual": sc("fixed")},
        {"say": (o["payoff"].strip().rstrip(".!") + ". " + o["end_question"].strip()),
         "visual": {"type": "takeaway", "text": o["takeaway"].strip(), "scene": kind}},
    ]
    q = o["hook_question"].strip()
    title = f"{q} {o['emoji'].strip()} {TITLE_TAG}"
    tags = [h if h.startswith("#") else "#" + h for h in o.get("hashtags") or []]
    tags = ["#shorts"] + [h for h in tags if h.lower() != "#shorts"][:5]
    ref_card = {"kind": ref["kind"], "reference": ref["reference"], "url": ref["url"], "text": ref["text"],
                "header": card_header(ref, entry), **({"arabic": ref["arabic"]} if ref.get("arabic") else {})}
    return {"beats": beats, "title": title[:90], "hook_title": o["hook_title"].strip(), "hashtags": tags,
            "description": prophet_marks(o["description"].strip()), "end_question": o["end_question"].strip(), "ref": ref_card}


def prophet_marks(text: str) -> str:
    """Written text: 'Prophet' is always followed by ﷺ."""
    return re.sub(r"\b(Prophet|Messenger)\b(?!\s*(\(?ﷺ|,? peace be upon him))", r"\1 ﷺ", text)


def built_errors(d: dict) -> list[str]:
    """Final code checks on the assembled Short: reference text identical to the fetched text, every 'Prophet' in
    speech followed by 'peace be upon him', no Arabic in the narration, model lines free of religious claims."""
    e = []
    ref = d.get("ref") or {}
    rb = [b for b in d["beats"] if (b.get("visual") or {}).get("type") == "ref"]
    if len(rb) != 1:
        return ["exactly one reference beat"]
    if MS.norm(ref.get("text", "")) != MS.norm(d.get("_fetched_text", "")):
        e.append("reference card text differs from the fetched source text")
    for i, b in enumerate(d["beats"]):
        say = b.get("say", "")
        if re.search(r"[؀-ۿﭐ-﷿ﹰ-﻿]", say):
            e.append(f"beat {i + 1}: Arabic in the narration (the Quran is never recited; only its meaning is read)")
        for m in re.finditer(r"\b(Prophet|Messenger)\b", say):
            if not re.match(r"\s*,?\s*peace be upon him", say[m.end():m.end() + 30]):
                e.append(f"beat {i + 1}: say 'peace be upon him' after '{m.group(0)}'")
        v = b.get("visual") or {}
        if v.get("type") == "scene" and i not in (3,):
            m = RELIGIOUS.search(say)
            if m:
                e.append(f"beat {i + 1}: religious word {m.group(0)!r} in a scene line")
    if ref.get("kind") == "quran" and "Its meaning:" not in rb[0]["say"]:
        e.append("the Quran beat must say 'Its meaning:' before the translation")
    return e
