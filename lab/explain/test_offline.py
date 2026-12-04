"""Offline tests for the explain engine (no network, no model calls). Run before any paid step."""
import json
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
