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
assert g["high"] and len(g["anchors"]) == 2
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
