"""Offline tests for tier B (no network, no keys): python lab/chant/test_offline.py"""
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "kit")]
import daily  # noqa: E402
import llm  # noqa: E402

fx = json.loads((HERE / "water.json").read_text())
assert llm.validate(fx, daily.SCHEMA) == [], llm.validate(fx, daily.SCHEMA)
assert daily.words_check({"languages": fx["languages"]}) == []
bad = json.loads(json.dumps(fx))
bad["languages"][4]["tts_text"] = "水"
assert daily.words_check({"languages": bad["languages"]}), "kana rule must fire"
bad["bpm"] = 120
assert any("bpm" in e for e in llm.validate(bad, daily.SCHEMA))
bad["bpm"] = 70  # round 2: slower pace allowed down to 76, not below
assert any("bpm" in e for e in llm.validate(bad, daily.SCHEMA))
assert fx["bpm"] == 80
assert "default=80" in (HERE / "daily.py").read_text(), "daily default bpm must be 80"
for ok in (76, 80, 110):
    good = json.loads(json.dumps(fx)); good["bpm"] = ok
    assert llm.validate(good, daily.SCHEMA) == [], ok

with tempfile.TemporaryDirectory() as d:
    c = llm.Client(Path(d), max_usd=0.60)
    replies = iter(['{"hook": "x"}', '```json\n{"hook": "WATER in 5 languages?"}\n```'])
    c._post = lambda *a, **k: {"content": [{"type": "text", "text": next(replies)}], "usage": {"input_tokens": 100, "output_tokens": 20}, "stop_reason": "end_turn"}
    schema = {"type": "object", "required": ["hook"], "properties": {"hook": daily.SCHEMA["properties"]["hook"]}}
    assert c.json_step("hook", "p", schema)["hook"] == "WATER in 5 languages?"
    log = json.loads((Path(d) / "costs.json").read_text())
    assert [r["attempt"] for r in log] == ["main", "repair"] and log[0]["model"] == "claude-opus-5-5"
    assert abs(log[0]["usd"] - (100 * 4 + 20 * 20) / 1e6) < 1e-9
    # budget stop before any call
    c2 = llm.Client(Path(d) / "b", max_usd=0.001)
    try:
        c2.call("judge", "p", max_tokens=2000)
        raise AssertionError("budget not enforced")
    except llm.BudgetExceeded:
        pass
    # env override + unknown provider fails without network
    import os
    os.environ["LAB_STEP_WORDS"] = "offline:none"
    try:
        c2.route("words")
        raise AssertionError("unknown provider accepted")
    except llm.StepFailed:
        pass
    os.environ["LAB_STEP_WORDS"] = "anthropic:claude-haiku-5-5"
    assert c2.route("words") == ("anthropic", "claude-haiku-5-5")
print("offline tests ok")
