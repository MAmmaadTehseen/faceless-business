"""Offline tests for the explain engine (no network, no model calls). Run before any paid step."""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("explain_build", HERE / "build.py")
EB = importlib.util.module_from_spec(spec)
spec.loader.exec_module(EB)
dspec = importlib.util.spec_from_file_location("explain_daily", HERE / "daily.py")
DY = importlib.util.module_from_spec(dspec)
dspec.loader.exec_module(DY)

d = json.loads((HERE / "t1.json").read_text())
assert EB.layout_errors(d) == [], EB.layout_errors(d)
bad = json.loads(json.dumps(d))
bad["hook_title"] = "An extremely long hook title that can never fit in two lines on the plate"
assert any("hook_title" in e for e in EB.layout_errors(bad))
bad = json.loads(json.dumps(d))
bad["beats"][-1]["say"] = "The gap is small."
assert any("Follow for" in e for e in EB.data_errors(bad))
assert EB.country("UK") and EB.country("Japan") and EB.country("Saudi Arabia") and EB.country("Spain")
g = EB.map_geometry(["Spain", "Morocco"], {"x": 66, "y": 496, "w": 948, "h": 600})
assert g["high"] and g["anchors"] == []   # no place given: highlight only, no pins
facts = [{"claim": "In 2023 Japan worked 1,611 hours a year, the UK 1,524."}]
assert DY.number_errors({"beats": [{"say": "Japan: 1,611 hours.", "visual": {"type": "bignum", "value": "1,611", "label": "x"}}],
                         "hook_title": "", "title": ""}, facts, None) == []
assert DY.number_errors({"beats": [{"say": "Japan: 1,700 hours.", "visual": {"type": "icon"}}], "hook_title": "", "title": ""}, facts, None)
for k in DY.FORMATS:
    assert (HERE / "channels" / k / "channel.json").exists(), k
assert any(p.exists() for p in EB.AR_FONTS), "Arabic font missing"
assert EB.tw("بِسْمِ ٱللَّهِ", 60) > 100
assert DY.reliable("https://www.britannica.com/animal/blue-whale") and not DY.reliable("https://example.com/x")
print("explain offline tests: ok")

# viewer suggestions (mocked settings row; no network)
import os  # noqa: E402
sys.path.insert(0, str(HERE.parent / "kit"))
import suggest  # noqa: E402
for k in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY"):
    os.environ.pop(k, None)
assert suggest.new_topics("worldinnumbers") == [] and suggest.mark_used("worldinnumbers", "x") is False
os.environ.update(SUPABASE_URL="https://example.invalid", SUPABASE_SERVICE_KEY="test")
store = {"topic_suggestions_worldinnumbers": [
    {"topic": "Nile vs Amazon length", "comment_id": "c1", "platform": "youtube", "comment": "do the Nile", "at": "t1", "status": "new"},
    {"topic": "Old idea", "comment_id": "c0", "platform": "youtube", "comment": "", "at": "t0", "status": "used"},
    {"topic": "Tallest volcano", "comment_id": "c2", "platform": "instagram", "comment": "", "at": "t2", "status": "new"}]}
calls = []


def fake(method, path, body=None, extra=None):
    name = path.split("key=eq.")[1]
    calls.append(method)
    if method == "GET":
        return [{"value": json.loads(json.dumps(store[name]))}] if name in store else []
    store[name] = body["value"]


suggest._req = fake
assert suggest.new_topics("worldinnumbers") == ["Tallest volcano", "Nile vs Amazon length"]   # newest first, 'new' only
assert suggest.new_topics("hiddenpowers") == []
assert suggest.mark_used("worldinnumbers", "nile vs amazon length") is True and calls[-1] == "PATCH"
assert [i["status"] for i in store["topic_suggestions_worldinnumbers"]] == ["used", "used", "new"]
assert suggest.mark_used("worldinnumbers", "not there") is False
suggest._req = lambda *a, **k: (_ for _ in ()).throw(OSError("down"))
assert suggest.new_topics("worldinnumbers") == []   # a broken suggestion box never blocks the day
for k in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY"):
    os.environ.pop(k, None)
print("suggestion tests ok")

# metric words must match the checked facts (production run 47326134747: 'Land Area' over total-area figures)
fx = [{"claim": "India's total area is about 3.29 million square kilometres."}]
assert DY.metric_errors({"title": "India vs China Land Area", "beats": []}, fx)
assert DY.metric_errors({"title": "India vs China: Total Area", "beats": []}, fx) == []
assert DY.metric_errors({"title": "x", "beats": [{"say": "", "visual": {"type": "compare", "unit": "km² of land"}}]}, fx)
print("metric tests ok")

# map places: marker inside its country, no centroid pins (production: 'Whitman, Massachusetts' drawn mid-US)
assert EB.in_country(-70.94, 42.08, "United States of America") and not EB.in_country(-70.94, 42.08, "Canada")
m = json.loads(json.dumps(d))
m["beats"][1]["visual"] = {"type": "map", "countries": ["United States"], "label": "Whitman, Massachusetts",
                           "place": {"name": "Whitman, Massachusetts", "lat": 42.08, "lon": -70.94, "country": "United States"}}
assert EB.layout_errors(m) == [], EB.layout_errors(m)
g = EB.map_geometry(["United States"], {"x": 66, "y": 496, "w": 948, "h": 600}, m["beats"][1]["visual"]["place"])
assert g["anchors"][0][0] > 66 + 948 * 0.75, g["anchors"]          # far north-east of the frame, not the centre
m["beats"][1]["visual"]["place"]["lat"], m["beats"][1]["visual"]["place"]["lon"] = 52.0, 5.0   # in the Netherlands
assert any("not inside" in e for e in EB.layout_errors(m))
assert EB.map_geometry(["Japan"], {"x": 66, "y": 496, "w": 948, "h": 600})["anchors"] == []
print("map place tests ok")

# a place on an island far from the mainland frames that island and keeps it highlighted (judge: Hawaii shown as mainland US)
hon = {"name": "Honolulu, Hawaii", "lat": 21.31, "lon": -157.86, "country": "United States"}
box = {"x": 66, "y": 496, "w": 948, "h": 600}
g = EB.map_geometry(["United States"], box, hon)
ax, ay = g["anchors"][0]
assert box["x"] < ax < box["x"] + box["w"] and box["y"] < ay < box["y"] + box["h"], g["anchors"]
assert EB.in_country(-157.86, 21.31, "United States")
print("island place tests ok")

# a rounded fact number is allowed (marathon 42.195 km said as 42.2 km), an invented one is not
mf = [{"claim": "The marathon distance is 42.195 km."}]
beat = lambda x: {"beats": [{"say": f"It is {x} km.", "visual": {"type": "icon"}}], "hook_title": "", "title": ""}  # noqa: E731
assert DY.number_errors(beat("42.2"), mf, None) == [] and DY.number_errors(beat("42.195"), mf, None) == []
assert DY.number_errors(beat("42.3"), mf, None)
print("rounding tests ok")

# source line regression (run 47365905078): names joined by the model and repeated names
bad_src = {"sources": [{"name": "Britannica, Britannica / Wikipedia, Wikipedia", "url": "a"},
                       {"name": "Encyclopaedia Britannica – Croissant", "url": "b"}, {"name": "Wikipedia: Kipferl", "url": "c"}]}
assert EB.source_names(bad_src["sources"]) == ["Britannica", "Wikipedia"], EB.source_names(bad_src["sources"])
t, size = EB.source_line(bad_src)
assert t == "Sources: Britannica, Wikipedia", t
long_src = {"sources": [{"name": n, "url": "x"} for n in (
    "National Aeronautics and Space Administration (NASA) – Voyager mission overview",
    "European Space Agency: Mission archive", "Smithsonian National Air and Space Museum",
    "Jet Propulsion Laboratory, California Institute of Technology", "International Astronomical Union")]}
t, size = EB.source_line(long_src)
bb = EB.text_box(t, EB.SRC["x"] + EB.SRC["w"] / 2, EB.SRC["y"] + 32, size, "middle")
assert EB._inside(bb, EB.SRC, 6) and t.startswith("Source"), (t, size)
for case in (bad_src, long_src, d):
    L = EB.Layout()
    EB.head_layout(L, {**d, **{"sources": case.get("sources", [])}}, EB.channel_cfg("worldinnumbers"), 100)
    assert EB.fit_errors(L.texts) == [], EB.fit_errors(L.texts)
print("source line tests ok")

# tonight's production skips (run 47365574296): fixed in code before any repair call
x = json.loads(json.dumps(d))
x["beats"][2]["say"] = ("In 2023 the average Japanese worker put in 1,611 hours, and that number has been falling slowly "
                        "for three decades now.")   # 21 words (growth sprint A: 45-65 words in total)
x["beats"][3]["say"] = "The UK figure is 1,524 hours."
x["beats"][4]["say"] = "Is Japan still the overtime capital? No."
n0 = len(x["beats"])
assert EB.layout_errors(x) == [], EB.layout_errors(x)
assert len(x["beats"]) == n0 + 1 and all(len(b["say"].split()) <= 20 for b in x["beats"])
assert x["beats"][3]["visual"]["type"] == x["beats"][2]["visual"]["type"] and x["beats"][3]["visual"].get("variant") == 1
y = json.loads(json.dumps(d))
y["beats"][4]["visual"] = {"type": "timeline", "points": [{"year": "490 BC", "label": "Persian force, 490 BC"},
    {"year": "1896", "label": "First modern Olympic marathon"}, {"year": "1908", "label": "London sets 26.2 miles"},
    {"year": "1921", "label": "Distance made official"}, {"year": "2023", "label": "Record under two hours ten"}]}
errs = EB.layout_errors(y)
assert errs == [], errs
assert all(EB.fit(p["label"], EB.TEXT_X1 - 250 - 10, 1, range(40, 27, -2)) for p in y["beats"][4]["visual"]["points"])
assert EB.shorten("Persian force, 490 BC", 120, 1, range(40, 27, -2)) in ("Persian force", "Persian")
h = json.loads(json.dumps(d))
h["beats"][0]["say"] = "Who works longer hours, Japan or the UK? Most people guess wrong."
assert EB.layout_errors(h) == [] and h["beats"][0]["say"] == "Who works longer hours, Japan or the UK?"
print("auto-fix tests ok")

# cheap-model-first with fallback, icon library (no network)
import tempfile  # noqa: E402


class FakeCli:
    cfg = {"steps": {"beats": "lunaroute:glm-5.3", "beats_fb": "anthropic:claude-sonnet-5-5"}}

    def __init__(self):
        self.calls = []

    def json_step(self, step, *a, **k):
        self.calls.append(step)
        if step == "beats":
            raise DY.StepFailed("invalid after one repair")
        return {"ok": step}


fc = FakeCli()
assert DY.step_fb(fc, "beats", "p", {}) == {"ok": "beats_fb"} and fc.calls == ["beats", "beats_fb"]
with tempfile.TemporaryDirectory() as td:
    DY.ICON_DIR = Path(td)
    DY.save_icons("worldinnumbers", {"Clock": {"shapes": [{"t": "circle"}]}, "bad": {"shapes": []}},
                  [{"icon": "Clock", "matches": True}, {"icon": "bad", "matches": False}])
    assert list(DY.icon_library("worldinnumbers")) == ["clock"]
    res = {}
    assert DY.checked_icon(None, "clock", "a clock", Path(td), res, "worldinnumbers") == {"shapes": [{"t": "circle"}]}
    assert res["icons_reused"] == ["clock"]
print("cost-path tests ok")

# caption hygiene + hook formulas (instagram-agent-skill data, MIT)
import humanize  # noqa: E402
t = humanize.fix("Let’s delve into why the Nile — Africa’s longest river​ — floods.")
assert "—" not in t and "​" not in t and "delve" not in t.lower() and "’" not in t, t
assert humanize.structure_errors("It's not just a river, it's a highway.")
assert len(humanize.hook_formulas()) == 26 - len(humanize.PERSONAL)
print("humanize tests ok")
# regression (run 47375156738): the 'shouted words' rule fired on every normal title when case was ignored
for ok_text in ("Australia vs Pluto: Which Is Bigger by Surface Area?", "The Qarawiyyin Mosque and University, founded 859 CE",
                "A honeybee dances the angle to food. Here is how precise it is."):
    assert humanize.structure_errors(ok_text) == [], (ok_text, humanize.structure_errors(ok_text))
assert humanize.structure_errors("THIS WAS HUGE NEWS")
print("structure regression ok")
# derived numbers and CTA on cards (run 47382362039)
rf = [{"claim": "Australia covers 7.7 million km2."}, {"claim": "Greenland covers 2.2 million km2."}]
assert DY.number_errors({"beats": [{"say": "Australia is 3.5 times bigger.", "visual": {"type": "icon"}}], "hook_title": "", "title": ""}, rf, None) == []
z = json.loads(json.dumps(d))
z["beats"][-1]["visual"]["text"] = "Australia is about three and a half times bigger. Follow for one world comparison every day."
assert EB.layout_errors(z) == [] and "Follow" not in z["beats"][-1]["visual"]["text"]
print("derived/cta tests ok")
yb = json.loads(json.dumps(d))
yb["beats"][3]["visual"] = {"type": "compare", "unit": "inscribed", "year": "", "a": {"label": "Mosque", "value": 1984, "display": "1984"},
                            "b": {"label": "Centre", "value": 1994, "display": "1994"}}
assert any("years as heights" in e for e in EB.layout_errors(yb))
print("year-bar test ok")

# judge blocks from lab_skips (2026-12-05/06): fake source names, wrong named-object icons, icon reuse, missing years
assert DY.publisher("https://en.wikipedia.org/wiki/Pluto") == "Wikipedia" and DY.publisher("https://solarsystem.nasa.gov/x") == "NASA"
assert DY.publisher("https://example.com/balancing") is None
assert EB.source_names([{"name": "Balancing", "url": "https://example.com", "publisher": None},
                        {"name": "Britannica: Kaaba", "url": "https://www.britannica.com/x", "publisher": "Britannica"}]) == ["Britannica"]
nc = json.loads(json.dumps(d))
nc["beats"][0]["visual"] = {"type": "hook", "icon": "pluto", "badge": "1,611 h", "namecard": "Pluto"}
assert EB.layout_errors(nc) == [], EB.layout_errors(nc)
L, parts, _ = EB.build_layout(nc, EB.channel_cfg("worldinnumbers"), [(i * 90, (i + 1) * 90) for i in range(len(nc["beats"]))], 900)
assert parts[0].get("namecard") and any(t["t"] == "PLUTO" for t in L.texts)
ru = json.loads(json.dumps(d))
for k in (1, 2, 4):
    ru["beats"][k]["visual"] = {"type": "icon", "icon": "clock", "label": "Clock"}
EB.cap_icon_reuse(ru)
assert [b["visual"].get("namecard") for b in ru["beats"] if b["visual"].get("icon") == "clock"].count(None) == 2
yrs = {"title": "Japan vs UK hours", "hook_title": "x", "description": "x.", "hashtags": ["#shorts"], "icons": {},
       "beats": [{"say": "Japan works more hours than the UK.", "visual": {"type": "compare", "unit": "hours", "year": "",
                  "a": {"label": "Japan", "value": 1611, "display": "1,611"}, "b": {"label": "UK", "value": 1524, "display": "1,524"}}}]}
errs = DY.beats_check("worldinnumbers", EB.channel_cfg("worldinnumbers"), [{"claim": "Japan 1,611 and UK 1,524 hours."}], None)(yrs)
assert any("year on screen" in e for e in errs) and any("say the year" in e for e in errs)
print("judge-block fixes ok")

# growth sprint A (2026-12-11): length modes, 4-word follow line, compact end card, chip after the hook, titles
assert EB.length_mode(EB.channel_cfg("worldinnumbers"))["words"] == (45, 65)
assert EB.length_mode(EB.channel_cfg("islamheritage"))["story"] and EB.length_mode(EB.channel_cfg("whereitallbegan"))["seconds"] == (60, 90)
assert all(len(c.split()) <= 4 and c.startswith("Follow for") for c in DY.CTA.values())
lf = json.loads(json.dumps(d))
lf["beats"][-1]["say"] = "The gap is now only about one week of work a year. Follow for one world comparison every day."
assert any("at most 4 words" in e for e in EB.data_errors(lf))
long = json.loads(json.dumps(d))
long["beats"][2]["say"] += " It has been falling for decades in a row."
long["beats"][3]["say"] += " Only a little less than Japan."
assert any("45-65 words" in e for e in EB.layout_errors(long))
L, parts, chip = EB.build_layout(d, EB.channel_cfg("worldinnumbers"), [(i * 90, (i + 1) * 90) for i in range(len(d["beats"]))], 600)
assert chip["from"] == 90 and next(t for t in L.texts if t["id"] == "chip")["from"] == 90   # no channel chip on the hook
sys.path.insert(0, str(HERE.parent / "kit"))
import endcard  # noqa: E402
ec = endcard.layout("worldinnumbers", "Which number surprised you most?", 570, 585, compact=True)
assert ec["compact"] and ec["logo"] is None and not ec["marks"] and len(ec["texts"]) == 1 and ec["box"]["y"] + ec["box"]["h"] <= EB.HEAD["y"]
ec = endcard.layout("tentongues", "Which one sounds closest to yours?", 0, 15, endcard.CHANT_COMPACT_BOX, compact=True)
assert endcard.COMPACT_SECONDS <= 0.5
import titles  # noqa: E402
assert titles.title_errors("How many Earths fit inside Uranus? 🪐 #space", "escapevelocity") == []
assert titles.title_errors("Uranus is huge", "escapevelocity")                            # no emoji, no hashtag
assert titles.title_errors("Uranus 🪐🌍 #space", "escapevelocity")                         # two emoji
assert titles.title_errors("Uranus 🪐 #space #astronomy", "escapevelocity")               # two hashtags
assert titles.title_errors("Uranus 🪐 #cats", "escapevelocity")                           # not a niche tag
assert titles.title_errors("Get rich from Uranus 🪐 #space", "escapevelocity")             # BANNED_TITLE
assert titles.title_errors("Cure for jet lag? ✈️ #science", "howitworksdrawn")            # BANNED_TITLE (medical)
assert titles.title_errors("Why do jets leave trails? ✈️ #science", "howitworksdrawn") == []
for k in DY.FORMATS:
    assert k in titles.NICHE_TAGS, k
pc = {"beats": [{"say": "Who works longer hours?"}, {"say": "Follow for more comparisons. So who really works longer?"}]}
DY.place_cta(pc, "worldinnumbers")
assert pc["beats"][-1]["say"] == "So who really works longer? Follow for more comparisons.", pc
print("growth sprint A tests ok")

# style mix (lab/explain/styles/pick.py): exact shares, never the same non-classic style twice in a row, gates
import datetime as _dt  # noqa: E402
from styles import pick as SP  # noqa: E402
W = {"3d": 0.5, "cartoon": 0.3, "pictures": 0.2}
cyc = SP.cycle(W)
assert sorted(cyc) == sorted(["3d"] * 5 + ["cartoon"] * 3 + ["pictures"] * 2), cyc
assert all(cyc[i] != cyc[i - 1] for i in range(len(cyc))), cyc   # also across the wrap-around
ALL = ["classic", "3d", "cartoon", "pictures"]
days = [_dt.date(2026, 12, 1) + _dt.timedelta(days=k) for k in range(20)]
seq = [SP.pick("worldinnumbers", dd, sl, weights=W, live=ALL, use_settings=False, force="auto")["style"]
       for dd in days for sl in SP.SLOTS]
assert all(x != y for x, y in zip(seq, seq[1:])), seq
assert abs(seq.count("3d") / len(seq) - 0.5) < 0.05 and abs(seq.count("pictures") / len(seq) - 0.2) < 0.05
assert SP.pick("worldinnumbers", days[0], "am", weights=W, live=ALL, use_settings=False, force="auto") == \
       SP.pick("worldinnumbers", days[0], "am", weights=W, live=ALL, use_settings=False, force="auto")
# nothing is live by default: production stays classic until the owner sets explain_styles_live
assert {SP.pick("worldinnumbers", dd, "pm", weights=W, use_settings=False, force="auto")["style"] for dd in days} == {"classic"}
# only cartoon live: cartoon keeps its 30 %, the rest goes to classic
eff = SP.effective_weights("worldinnumbers", W, ["cartoon"])
assert eff == {"cartoon": 0.3, "classic": 0.7}, eff
# Islam Heritage never gets a style that draws people, even when forced
assert {SP.pick("islamheritage", dd, sl, weights=W, live=ALL, use_settings=False, force="auto")["style"]
        for dd in days for sl in SP.SLOTS} <= {"classic", "3d"}
assert SP.pick("islamheritage", days[0], "am", live=ALL, use_settings=False, force="cartoon")["style"] == "classic"
assert SP.pick("worldinnumbers", days[0], "am", live=ALL, use_settings=False, force="pictures")["style"] == "pictures"
print("style mix ok")

# go-live (2026-12-13): 3D topic seeds, suitability on the checked 3D scripts, distinct Kokoro fallback voices
from styles import threed as T3  # noqa: E402
_s3 = json.loads((HERE.parent / "explain3d" / "scripts.json").read_text())
for _ch in T3.SUBJECTS:
    assert T3.topics(_ch, []), _ch
    assert T3.beat_rules(_ch, T3.topics(_ch, [])[0]["topic"]), _ch
    if _ch in ("escapevelocity", "hiddenpowers", "howitworksdrawn", "worldinnumbers", "islamheritage"):   # the checked 3D sample scripts
        assert T3.suits([{"say": x} for x in _s3[_ch]["narration"]], _s3[_ch]["title"], _ch)[0], _ch
assert not T3.suits([{"say": "Who built the first university?"}, {"say": "Follow for more heritage."}], "x", "islamheritage")[0]
assert T3.topics("escapevelocity", ["apollo 8: the first crew to circle the moon"])[0]["topic"].startswith("Apollo 10")
assert "noria" in T3.topics("islamheritage", [])[0]["topic"]
assert not T3.suits([{"say": "A saint flew to Apollo 8."}, {"say": "The noria turned."}, {"say": "Follow."}], "x", "islamheritage")[0]   # only its own scenes
_kv = {k: json.loads((HERE / "channels" / k / "channel.json").read_text())["voice"]["kokoro"] for k in DY.FORMATS}
assert len(set(_kv.values())) == len(_kv), _kv   # every channel has its own Kokoro fallback voice
# 2026-12-14: one hand-written sample per new 3D subject; each must be actable from start to end and match its own seed
_smp = {k: v for k, v in json.loads((HERE.parent / "explain3d" / "samples.json").read_text()).items() if isinstance(v, dict)}
for _k, _v in _smp.items():
    assert T3.suits([{"say": x} for x in _v["narration"]], _v["title"], _v["channel"]) == (True, "every beat has a scene"), _k
for _ch in T3.SUBJECTS:
    _new = [t for t in T3.topics(_ch, []) if "A checked 3D script" in T3.beat_rules(_ch, t["topic"])]
    assert len(T3.topics(_ch, [])) >= (2 if _ch == "islamheritage" else 3), _ch
    assert _new, _ch
    for _t in T3.topics(_ch, []):
        for _f in _t["facts"] or []:
            assert _f["source_url"].startswith("https://") and _f["claim"] and _f["source_name"], _t
            assert _ch != "worldinnumbers" or re.search(r"\b(1[5-9]|20)\d\d\b", _f["claim"]), _f
assert not T3.suits([{"say": "Who first mined gold?"}, {"say": "Kings wore heavy crowns."}, {"say": "Follow for more."}], "x", "escapevelocity")[0]
print("go-live style tests ok")
import re  # noqa: E402
_ids = re.findall(r'id="([A-Za-z0-9]+)"', (HERE.parents[1] / "motion/src/Root.tsx").read_text())
assert len(_ids) == len(set(_ids)), sorted(x for x in _ids if _ids.count(x) > 1)   # a duplicate id breaks every render
print("composition ids ok")

# natural sound only (owner 2026-12-11): Islam Heritage uses real recordings with a source page and licence, or silence
import importlib.util  # noqa: E402
import tempfile  # noqa: E402
import numpy as np  # noqa: E402
for _p in (HERE.parent / "explain3d" / "soundkit.py", HERE / "soundkit.py"):
    _s = importlib.util.spec_from_file_location("sk_" + _p.parent.name, _p)
    _m = importlib.util.module_from_spec(_s)
    _s.loader.exec_module(_m)
    assert "islamheritage" in _m.STRICT_NATURAL
    _bad = {"source": {"source": "earshot", "recording": True, "recording_note": "x", "landing_url": "https://x", "licence": "cc0"}}
    _ok = {"source": {"source": "freesound", "recording": True, "recording_note": "river", "landing_url": "https://x", "licence": "cc0"}}
    assert _m.is_recording(_ok) and not _m.is_recording(_bad) and not _m.is_recording({"source": {**_ok["source"], "recording": False}})
    assert not _m.is_recording({"source": {**_ok["source"], "landing_url": ""}}) and not _m.is_recording({})
    _cues = [{"kind": k, "t": 0.2, "dur": 1.0, "actions": [], "sets": ["river"]} for k in ("tick", "whoosh", "hit", "chime", "scene")]

    def _synth(*_a):
        raise AssertionError("synthesised sound on a natural-sound-only channel")
    with tempfile.TemporaryDirectory() as _d:      # no kit, or a kit with only tool-made sounds: silence
        os.environ["EXPLAIN_SOUNDKIT"] = _d
        assert not np.any(_m.track(_cues, 1.0, "islamheritage", _synth))
        _k = Path(_d) / "islamheritage"
        _k.mkdir()
        (_k / "bed_fake.wav").write_bytes(b"x")
        (_k / "kit.json").write_text(json.dumps([{"name": "bed_fake", "role": "bed", "status": "ok", "file": "bed_fake.wav", **_bad}]))
        assert not np.any(_m.track(_cues, 1.0, "islamheritage", _synth))
    os.environ.pop("EXPLAIN_SOUNDKIT", None)
    for _kit in (HERE.parent / "explain3d" / "sound", HERE.parent / "assets" / "sound"):   # what is committed
        _e = json.loads((_kit / "islamheritage" / "kit.json").read_text())
        assert _e and all(_m.is_recording(x) for x in _e), [x["name"] for x in _e if not _m.is_recording(x)]
        assert {x.stem for x in (_kit / "islamheritage").glob("*.ogg")} == {x["name"] for x in _e}
print("natural sound only ok")


# 2026-12-14: a fact's numbers must be on the page it cites (code gate; the bee Short said "50 to 100 flowers" from a page without it)
import numcheck  # noqa: E402
BEE = "A bee visits 50 to 100 flowers on one foraging trip from the hive."
page_without = ("Honey bees. A foraging bee leaves the hive and visits many flowers for nectar on each trip. The colony keeps 50 frames. "
                + "Beekeepers check their equipment in spring. " * 12 + "Copyright 100 Media, 1250 Main Street.")
assert numcheck.missing(BEE, page_without) == ["50", "100"], numcheck.missing(BEE, page_without)
assert numcheck.missing(BEE, "On each foraging trip a bee visits fifty to one hundred flowers.") == []
assert numcheck.missing(BEE, "On each foraging trip a bee visits 50\u2013100 flowers.") == []
assert numcheck.missing(BEE, None) == numcheck.missing(BEE, "  ") == ["50", "100"]          # unreadable page: not verified
CL = "A typical cumulus cloud holds about 500,000 kg of water."
assert numcheck.missing(CL, "The water in a typical cumulus cloud weighs about 1.1 million pounds.") == []      # other unit
assert numcheck.missing(CL, "The water in a typical cumulus cloud weighs about 500 tonnes.") == []
assert numcheck.missing(CL, "The water in a typical cumulus cloud weighs about 300 tonnes.") == ["500,000"]
assert numcheck.missing("The rope is 20 metres long.", "The rope is 20 feet long, says the rope maker.") == ["20"]   # same digits, other unit
assert numcheck.missing("The spray reaches 100 \u00b0C.", "The beetle's spray reaches 212 \u00b0F, the boiling point.") == []
assert numcheck.missing("Two men built the wheel.", None) == []                                # small counts are ordinary English
assert numcheck.missing("The wheel was built in 1361.", "The wheel was built in 1631.") == ["1361"]


class _NoModel:   # the gate needs no model: these fail the test when a checker or writer is reached with a bad number
    def json_step(self, step, *a, **k):
        raise AssertionError(f"model step {step} reached with an unverified number")


_saved = DY.fetch_text
DY.fetch_text = lambda url, timeout=12: page_without if "bee" in url else None
seed = {"topic": "bees", "format": "any", "facts": [{"claim": BEE, "source_name": "Wikipedia", "source_url": "https://en.wikipedia.org/wiki/bee"},
        {"claim": "Bees fly up to 10 km from the hive.", "source_name": "Wikipedia", "source_url": "https://en.wikipedia.org/wiki/unreadable"},
        {"claim": "Bees live in a hive.", "source_name": "Wikipedia", "source_url": "https://en.wikipedia.org/wiki/bee"}]}
_res: dict = {}
try:
    DY.facts_for(_NoModel(), "hiddenpowers", "", seed, False, _res)
    raise SystemExit("a fact with numbers that are not on its page must be blocked")
except DY.StepFailed as e:
    assert "cited page" in str(e), e
assert [x["numbers"] for x in _res["number_blocks"][0]["facts"]] == [["50", "100"], ["10"]], _res
DY.fetch_text = _saved
# spoken and on-screen numbers must come from those verified facts, also when they are spelled out or drawn by a storyboard
nf = [{"claim": "The beetle came back up after 12 to 107 minutes."}]
say = lambda t, **k: {"beats": [{"say": t, "visual": {"type": "icon"}}], "hook_title": "", "title": "", **k}  # noqa: E731
assert DY.number_errors(say("It took up to 107 minutes."), nf, None) == []
assert DY.number_errors(say("It visits fifty flowers."), nf, None) and DY.number_errors(say("It visits 10 flowers."), nf, None)
assert DY.number_errors(say("It took a while.", storyboard=[{"beat": 0, "label": "99 minutes"}]), nf, None)
print("numbers-on-cited-page gate: ok")

# storyboard cartoons: a line the voice says quickly borrows time from its neighbours (run 49233496831 lost its style to this)
from styles import storyboard as SB  # noqa: E402
_sh = [{"from": 0, "to": 80}, {"from": 80, "to": 98}, {"from": 98, "to": 130}]
SB.balance(_sh)
assert _sh[1]["to"] - _sh[1]["from"] >= SB.MIN_SHOT and all(x["to"] == y["from"] for x, y in zip(_sh, _sh[1:])) and _sh[2]["to"] - _sh[2]["from"] >= SB.MIN_SHOT, _sh
print("storyboard timing ok")

# judge pass mark: 75, 70 only when the retry script asks for it, never lower (owner 2026-12-14)
import os as _os  # noqa: E402
import passmark as _pm  # noqa: E402
_old = _os.environ.pop("LAB_PASS_SCORE", None)
for _v, _want in ((None, 75), ("70", 70), ("10", 70), ("99", 75), ("x", 75), ("", 75)):
    _os.environ.pop("LAB_PASS_SCORE", None)
    if _v is not None:
        _os.environ["LAB_PASS_SCORE"] = _v
    assert _pm.pass_score() == _want, (_v, _pm.pass_score())
_os.environ.pop("LAB_PASS_SCORE", None)
if _old is not None:
    _os.environ["LAB_PASS_SCORE"] = _old
print("pass mark ok")

# question packaging (2026-12-15): title = spoken first question + one emoji + channel tag
_b = lambda say: [{"say": say, "visual": {"type": "hook"}}]  # noqa: E731
assert DY.packaging_errors("worldinnumbers", {"title": "How many Earths fit inside Jupiter? 🪐 #worldfacts",
                                              "beats": _b("How many Earths fit inside Jupiter? About 1,300.")}) == []
assert DY.packaging_errors("hiddenpowers", {"title": "What happens when a toad swallows this beetle? 🐸 #animalfacts",
                                            "beats": _b("What happens when a toad swallows this beetle? It throws up.")}) == []
assert DY.packaging_errors("hiddenpowers", {"title": "Octopus anatomy: 3 hearts and blue blood explained",
                                            "beats": _b("Nobody tells you that an octopus has 3 hearts.")})
assert any("same question" in e for e in DY.packaging_errors("escapevelocity", {
    "title": "Why did NASA lower a Mars rover on ropes? 🪂 #space", "beats": _b("How hot is the Sun's surface today?")}))
assert any("#space" in e for e in DY.packaging_errors("escapevelocity", {
    "title": "Why did NASA lower a Mars rover on ropes? 🪂 #nasa", "beats": _b("Why did NASA lower a Mars rover on ropes?")}))
assert any("OPEN with the hook question" in e for e in DY.packaging_errors("escapevelocity", {
    "title": "Why did NASA lower a Mars rover on ropes? 🪂 #space", "beats": _b("NASA lowered a rover on ropes. Why?")}))
print("question packaging ok")

# absolute words (golive run 49475646412: "Why do ballpoint pens never leak?" from "does not leak while it lies unused")
import superlatives as _sup  # noqa: E402
assert _sup.absolutes(["Why do ballpoint pens never leak?", "Follow for more."], "the pen does not leak while it lies unused") == \
    [("Why do ballpoint pens never leak?", "never")]
assert _sup.absolutes(["Light never escapes a black hole."], "Once inside, light never escapes.") == []
print("absolute words ok")

# a fact told as a story keeps its hedge (growth chat, held run 49507428764: the sandwich earl, 1762, stamped FACT)
_hf = [{"claim": "The story goes that the Earl of Sandwich asked for meat between bread at a card table in 1762."}]
_hb = lambda *say: {"beats": [{"say": x, "visual": {"type": "icon"}} for x in say]}  # noqa: E731
assert DY.hedge_errors(_hb("Who named the sandwich in 1762?", "A card-playing earl named it in 1762."), _hf)
assert DY.hedge_errors(_hb("Who named the sandwich in 1762?", "The story goes that an earl asked for it in 1762."), _hf) == []
assert DY.hedge_errors(_hb("The earl named it in 1762."), [{"claim": "The Earl of Sandwich was born in 1718."}]) == []
assert DY.HEDGE.search("It is said to date from 1762") and DY.HEDGE.search("Reportedly, he never left the table")
print("story hedge ok")

# a claim about today needs a checked fact that makes it (golive run 49498702505: "Hama's norias still turn")
assert _sup.present_claims(["Hama's norias still turn by the river.", "It was built in 1361."],
                           "The noria was built in 1361.") == [("Hama's norias still turn by the river.", "still")]
assert _sup.present_claims(["The S-IVB is still circling the Sun."], "The spent S-IVB still circles the Sun.") == []
print("present-day claims ok")

# a busy gateway (429) waits and sends the same request again instead of failing the step (run 49498702505)
import io as _io  # noqa: E402
import urllib.error as _ue  # noqa: E402
import urllib.request as _ur  # noqa: E402
import llm as _llm  # noqa: E402


class _Resp:
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self): return b'{"ok": 1}'


_n = {"calls": 0}


def _busy_twice(req, timeout=None):
    _n["calls"] += 1
    if _n["calls"] <= 2:
        raise _ue.HTTPError(req.full_url, 429, "Too Many Requests", {}, _io.BytesIO(b"Rate exceeded."))
    return _Resp()


_saved = (_ur.urlopen, os.environ.get("LAB_BUSY_WAITS"), os.environ.get("LUNAROUTE_API_KEY"))
_ur.urlopen, os.environ["LAB_BUSY_WAITS"] = _busy_twice, "0,0,0"
os.environ.setdefault("LUNAROUTE_API_KEY", "test")
_c = _llm.Client.__new__(_llm.Client)
_c.timeout, _c.cfg = 5, {}
assert _c._post("lunaroute", "glm-5.3", [{"type": "text", "text": "hi"}], 10, "judge") == {"ok": 1} and _n["calls"] == 3
_ur.urlopen = _saved[0]
for _k, _v in (("LAB_BUSY_WAITS", _saved[1]), ("LUNAROUTE_API_KEY", _saved[2])):
    if _v is None:
        os.environ.pop(_k, None)
    else:
        os.environ[_k] = _v
print("busy gateway retry ok")
