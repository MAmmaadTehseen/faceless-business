"""Offline tests for the manners scene format (no network, no model calls): reference parsing and matching, the
code rules for the model's lines, the built Short's structure and layout, the format ratio."""
import datetime as dt
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "kit")]
import importlib.util  # noqa: E402

import manners as M  # noqa: E402
import manners_src as MS  # noqa: E402

spec = importlib.util.spec_from_file_location("explain_build", HERE / "build.py")
EB = importlib.util.module_from_spec(spec)
spec.loader.exec_module(EB)

PAGE = ('<div class="hadith_reference_sticky">Sahih al-Bukhari 6245</div><div class="englishcontainer"><div class="english_hadith_full">'
        '<div class=hadith_narrated><p>Narrated Abu Sa`id:</div><div class=text_details><p>Abu Musa said, "I asked permission three '
        'times, so I returned, for Allah\'s Messenger (ﷺ) \nsaid, "If anyone of you asks the permission to enter thrice, and the '
        'permission is not given, then he \nshould return.\' " `Umar said</b></div>\n<div class=clear>')
h = MS.parse_sunnah(PAGE, "bukhari", "6245")
assert h and h["reference"] == "Sahih al-Bukhari 6245" and "asks the permission" in h["english"], h
assert MS.parse_sunnah(PAGE, "bukhari", "6246") is None          # the page must be the asked reference
assert MS.parse_sunnah(PAGE, "tirmidhi", "6245") is None         # only Bukhari and Muslim
assert MS.parse_sunnah(PAGE.replace("Sahih al-Bukhari 6245", "Sahih Muslim 54 a"), "muslim", "54a")["reference"] == "Sahih Muslim 54a"
assert MS._ref_numbers("Sahih al-Bukhari 652, 653, 654") == {"652", "653", "654"}
ex = "If anyone of you asks the permission to enter thrice, and the permission is not given, then he should return."
got = MS.excerpt_in(ex, h["english"])
assert got and got.startswith("If anyone") and got.endswith("return."), got
assert MS.excerpt_in(ex.replace("thrice", "three times"), h["english"]) is None   # one changed word = no match
assert MS.excerpt_in("If anyone of you asks", h["english"]) is not None

entry = next(t for t in M.topics() if t["key"] == "permission-three-times")
fake_h = lambda c, n: {**h, "url": f"https://sunnah.com/{c}:{n}"}  # noqa: E731
ref = MS.verified(entry, fetch_hadith=fake_h)
assert ref and ref["reference"] == "Sahih al-Bukhari 6245" and ref["url"] == "https://sunnah.com/bukhari:6245"
assert MS.verified(entry, fetch_hadith=lambda c, n: None) is None                  # fetch failed: topic dropped
assert MS.verified({**entry, "source": {**entry["source"], "collection": "tirmidhi"}},
                   fetch_hadith=MS.hadith) is None                                  # never another collection (no fetch)
q = {"arabic": "قُل", "english": "Kind speech and forgiveness are better than charity followed by injury. And Allah is Free of need and Forbearing.",
     "reference": "Quran 2:263", "translation": "Sahih International", "surah": "Al-Baqara", "url": "https://quran.com/2/263"}
qe = next(t for t in M.topics() if t["key"] == "kind-speech")
qr = MS.verified(qe, fetch_quran=lambda r: q)
assert qr and qr["reference"] == "Quran 2:263 (Sahih International)" and qr["arabic"]
assert MS.verified(qe, fetch_quran=lambda r: {**q, "english": q["english"] + " x"}) is None   # list copy must match

# every curated topic: an allowed source, a known scene, and nothing that names a weak collection
keys = set()
for t in M.topics():
    s = t["source"]
    assert t["scene"] in EB.SCENES, t
    assert t["key"] not in keys
    keys.add(t["key"])
    assert s["kind"] in ("hadith", "quran")
    if s["kind"] == "hadith":
        assert s["collection"] in ("bukhari", "muslim") and s["excerpt"] and s.get("intro")
    else:
        assert ":" in s["ayah"] and s["excerpt"]
assert 20 <= len(keys) <= 30

say = M.spoken_reference(ref, entry)
assert say.startswith("The Prophet, peace be upon him, said: If anyone") and "ﷺ" not in say and '"' not in say, say
qs = M.spoken_reference(qr, qe)
assert "Its meaning: Kind speech" in qs and "قُل" not in qs, qs
sp = M.spoken_reference({**ref, "text": "The people asked, \"O Allah's Messenger (ﷺ)! Is there a reward?\""}, entry)
assert "Messenger, peace be upon him! Is there" in sp, sp

lines = {"hook_question": "What if nobody answers your knock?", "good": "Rayan knocks gently, says salam, and waits. Three times. Then he calmly walks away.",
         "bad": "Sami keeps banging on the door, again and again.", "fixed": "Next time, Sami knocks gently three times, then calmly walks away.",
         "payoff": "Small manners keep hearts close", "end_question": "Do you knock three times?",
         "takeaway": "Knock three times, then let it go", "hook_title": "Nobody answers the door?", "emoji": "🚪",
         "description": "What to do when nobody answers the door. A small manner from the Sunnah of good adab.",
         "hashtags": ["#shorts", "#adab", "#manners"]}
assert any("sunnah" in e.lower() for e in M.line_errors(lines))           # the model never writes religious claims
lines["description"] = "What to do when nobody answers the door, acted out in twenty seconds."
assert M.line_errors(lines) == [], M.line_errors(lines)
assert any("mock" in e for e in M.line_errors({**lines, "bad": "Silly Sami keeps banging on the door."}))
assert any("Prophet" in e for e in M.line_errors({**lines, "payoff": "The Prophet did this too"}))
assert any("digits" in e for e in M.line_errors({**lines, "good": "Rayan knocks 3 times and then calmly walks away."}))

d = M.build(entry, ref, lines)
d.update({"id": "t", "channel": "islamheritage", "channel_name": "Islam Heritage Daily", "format": "manners",
          "sources": [{"name": ref["reference"], "url": ref["url"], "publisher": ref["reference"]}], "icons": {},
          "_fetched_text": ref["text"]})
assert [b["visual"]["type"] for b in d["beats"]] == ["scene", "scene", "scene", "scene", "ref", "scene", "takeaway"]
assert d["title"] == "What if nobody answers your knock? 🚪 #islamicheritage"
assert M.built_errors(d) == [], M.built_errors(d)
errs = EB.layout_errors(d)
assert errs == [], errs
cfg = json.loads((HERE / "channels/islamheritage/channel.json").read_text())
_, parts, _ = EB.build_layout(d, cfg, [(i * 90, (i + 1) * 90) for i in range(len(d["beats"]))], len(d["beats"]) * 90 + 24)
refp = next(p for p in parts if p["type"] == "ref")
assert refp["plate"]["h"] > 100 and refp.get("mini"), refp
assert EB.hold_errors(d["beats"], [2.5, 4, 3, 3, 11, 4, 6.5]) == []      # the read card and the moving takeaway may hold
bad = json.loads(json.dumps(d))
bad["ref"]["text"] = bad["ref"]["text"].replace("thrice", "three times")
assert any("differs" in e for e in M.built_errors(bad))
bad = json.loads(json.dumps(d))
bad["beats"][4]["say"] = "The Quran says: قُل"
assert any("Arabic" in e for e in M.built_errors(bad))
bad = json.loads(json.dumps(d))
bad["beats"][3]["say"] = "Rayan says: our Prophet taught us this."
assert any("peace be upon him" in e for e in M.built_errors(bad))
bad = json.loads(json.dumps(d))
bad["beats"][1]["visual"]["scene"] = "prophet"
assert EB.data_errors(bad)
assert M.prophet_marks("Learn what the Prophet taught.") == "Learn what the Prophet ﷺ taught."
assert M.prophet_marks("The Prophet ﷺ taught.") == "The Prophet ﷺ taught."

# format ratio: 0.5 = every other day; 0 never; --topic forces it
days = [dt.date(2026, 12, 1) + dt.timedelta(days=i) for i in range(20)]
assert sum(M.is_manners_day({"manners_share": 0.5}, x) for x in days) == 10
assert all(M.is_manners_day({"manners_share": 0.5}, a) != M.is_manners_day({"manners_share": 0.5}, b) for a, b in zip(days, days[1:]))
assert not any(M.is_manners_day({}, x) for x in days)
assert M.wanted("manners:cheerful-face", {}) == (True, "cheerful-face")
assert M.wanted("manners", {}) == (True, None)
assert M.wanted("Ibn al-Haytham", {"manners_share": 1}) == (False, None)
c = M.candidates(["manners:permission-three-times"])
assert c[0]["key"] != "permission-three-times"
allused = [f"manners:{t['key']}" for t in M.topics()]
assert M.candidates(allused)[0]["key"] == M.topics()[0]["key"]          # all used: least recently used first
assert "Prophet" in M.teach_line(0) and "Quran" in M.teach_line(1, "quran") and "Prophet" not in M.teach_line(0, "quran")
_sr = M.spoken_reference({"kind": "hadith", "text": "Don\u2019t consider \u201cgood\u201d deeds 'small'."}, {"source": {}})
assert "Don't consider good deeds small." in _sr, _sr
VARIANTS = {"parent": {"mother", "father"}, "door": {"barge"}, "greet": {"sit"}, "smile": {"sit"}, "road": {"stone"}, "food": {"reach"}}   # Manners.tsx
for e in M.topics():
    assert e.get("variant") is None or e["variant"] in VARIANTS.get(e["scene"], set()), (e["key"], e.get("variant"))
# every curated topic's card fits the stage (excerpt as the card text; Quran with a long three-line Arabic verse)
LONG_AR = 'يَٰٓأَيُّهَا ٱلَّذِينَ ءَامَنُوا۟ لَا تَدْخُلُوا۟ بُيُوتًا غَيْرَ بُيُوتِكُمْ حَتَّىٰ تَسْتَأْنِسُوا۟ وَتُسَلِّمُوا۟ عَلَىٰٓ أَهْلِهَا ۚ ذَٰلِكُمْ خَيْرٌۭ لَّكُمْ لَعَلَّكُمْ تَذَكَّرُونَ'
for e in M.topics():
    src = e["source"]
    r = {"kind": src["kind"], "text": src["excerpt"], "full": src["excerpt"], "url": "https://example.org",
         "reference": ("Quran " + src["ayah"] + " (Sahih International)") if src["kind"] == "quran" else "Sahih al-Bukhari 0000"}
    if src["kind"] == "quran":
        r.update({"arabic": LONG_AR, "surah": "An-Nur"})
    dd = M.build(e, r, lines)
    dd.update({"id": "t", "channel": "islamheritage", "format": "manners", "icons": {}, "_fetched_text": r["text"],
               "sources": [{"name": r["reference"], "url": r["url"], "publisher": r["reference"]}]})
    le = EB.layout_errors(dd)
    assert le == [], (e["key"], le)
    _, pp, _ = EB.build_layout(dd, cfg, [(k * 90, (k + 1) * 90) for k in range(len(dd["beats"]))], len(dd["beats"]) * 90 + 24)
    # hadith cards always leave room for the two people; a long verse with its Arabic may take the whole stage instead
    assert src["kind"] == "quran" or next(q for q in pp if q["type"] == "ref").get("mini"), (e["key"], "no room under the card")
assert MS.excerpt_in('said, "Your mother."', 'He said, "Your mother." Then') == 'said, "Your mother."'
print("manners offline tests passed")
