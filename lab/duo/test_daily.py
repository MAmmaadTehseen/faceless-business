"""Offline checks for lab/duo/daily.py (no model, no TTS, no render): python lab/duo/test_daily.py

The 10 hand-made samples (reviewed and approved) must pass the code rules; known-bad drafts must not.
"""
from __future__ import annotations

import copy
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import daily as D  # noqa: E402

ALL_N = [n for n, p in D.PICS.items() if not p["quick"]]
ALL_Q = [n for n, p in D.PICS.items() if p["quick"]]
fails = 0


def expect(cond, msg):
    global fails
    if not cond:
        fails += 1
        print("FAIL:", msg)


def sample(code):
    s = json.loads((HERE / f"{code}.json").read_text())
    if code == "es":   # the hand-made es sample shows 'big' with the elephant; the library has no 'big'
        s["quick"][1] = {"en": "happy", "native": "feliz", "roman": "feliz", "pic": "happy"}
        s["song"][2]["b"] = "shoe"       # hand-made: a recoloured red shoe
    if code == "de":
        s["song"][2]["a"] = "apple"      # hand-made: the green apple picture
    return s


# 1. every approved sample passes the code rules (pictures from the library)
for code in D.LANGS:
    s = sample(code)
    probs = D.check(code, s, ALL_N, ALL_Q)
    expect(not probs, f"{code} sample rejected: {probs}")

# 2. typical model mistakes are caught
bad = copy.deepcopy(sample("zh"))
bad["words"][0]["roman"] = "xióngmāo"
expect(any("ASCII" in p for p in D.check("zh", bad, ALL_N, ALL_Q)), "pinyin tone marks not caught")
bad = copy.deepcopy(sample("ja"))
bad["words"][0].pop("tts")
expect(any("kana reading" in p for p in D.check("ja", bad, ALL_N, ALL_Q)), "missing ja tts not caught")
bad["words"][0]["tts"] = "猫"
expect(any("hiragana" in p for p in D.check("ja", bad, ALL_N, ALL_Q)), "kanji in ja tts not caught")
bad = copy.deepcopy(sample("ar"))
bad["words"][0]["tts"] = "جمل"
expect(any("harakat" in p for p in D.check("ar", bad, ALL_N, ALL_Q)), "ar tts without harakat not caught")
bad["words"][0]["tts"] = "جَبَل"
expect(any("same as native" in p for p in D.check("ar", bad, ALL_N, ALL_Q)), "ar tts with other letters not caught")
bad = copy.deepcopy(sample("fr"))
bad["words"][1]["pic"] = "bread_xx"
expect(any("not in the offered" in p for p in D.check("fr", bad, ALL_N, ALL_Q)), "unknown picture not caught")
bad = copy.deepcopy(sample("fr"))
bad["song"][0]["a"], bad["song"][0]["b"] = "bread", "cat"
expect(any("eat" in p for p in D.check("fr", bad, ALL_N, ALL_Q)), "bread eating a cat not caught")
bad = copy.deepcopy(sample("ru"))
bad["words"][0]["native"] = "medved"
expect(any("script" in p for p in D.check("ru", bad, ALL_N, ALL_Q)), "latin letters in Russian not caught")
bad = copy.deepcopy(sample("de"))
bad["song"][3]["chunks"][0]["native"] = bad["song"][3]["chunks"][0]["roman"] = "Alle Kinder tanzen heute gern"
expect(any("too long" in p or "3 words" in p for p in D.check("de", bad, ALL_N, ALL_Q)), "long chunk not caught")

# 3. melodies: the samples' tunes come back for their own syllable counts, never empty, never > 6 notes
expect(D.tune(0, 1, 4) == [7, 5, 3, 0], f"tune(0,1,4) = {D.tune(0, 1, 4)}")
expect(D.tune(3, 1, 3) == [10, 12, 12], f"tune(3,1,3) = {D.tune(3, 1, 3)}")
expect(all(1 <= len(D.tune(i, j, n)) <= 6 for i in range(4) for j in range(2) for n in range(0, 12)), "tune length")
f = D.finish("zh", copy.deepcopy(sample("zh")))
expect(all(c["notes"] is None for ln in f["song"] for c in ln["chunks"]), "zh song must be chanted (notes None)")
f = D.finish("fr", copy.deepcopy(sample("fr")))
expect(all(isinstance(c["notes"], list) for ln in f["song"] for c in ln["chunks"]), "fr song needs notes")

# 4. the offer: no used noun is offered again; metadata carries the Arabic credit line
rng = random.Random(1)
nouns, quick = D.offer("fr", rng)
used = set(D.used("fr"))
expect(not (set(nouns) & used), "used noun offered again")
expect(len(nouns) == D.NOUN_OFFER and len(quick) == D.QUICK_OFFER, "offer sizes")
m = D.meta("ar", sample("ar"), __import__("datetime").datetime(2026, 12, 16))
expect(D.AR_CREDIT in m["description"], "Arabic credit line missing")
expect(m["word"].startswith("duo-arabic-"), m["word"])
expect(all(p["cp"] and p["kind"] for p in D.PICS.values()), "library entries need cp and kind")

print(f"{fails} failure(s)")
sys.exit(1 if fails else 0)
