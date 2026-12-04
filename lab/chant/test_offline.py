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

# language pool: rotation + per-script word rules
import build as B  # noqa: E402
cnt = {c: 0 for c, _ in daily.POOL}
seen = {c: 0 for c, _ in daily.POOL}
for k in range(18):   # 18 passes x 5 languages over a 9-language pool: every language exactly 10 times
    pick = daily.pick_langs(f"run{k}", cnt)
    assert len(pick) == 5 and [c for c, _ in pick] == [c for c, _ in daily.POOL if c in dict(pick)]
    for c, _ in pick:
        cnt[c] += 1
assert max(cnt.values()) - min(cnt.values()) <= 1, cnt
assert daily.pick_langs("x", cnt) == daily.pick_langs("x", cnt)   # deterministic
daily.LANGS = [("zh", "Mandarin"), ("de", "German"), ("pt", "Portuguese"), ("ru", "Russian"), ("hi", "Hindi")]
ok = {"languages": [{"code": "zh", "name": "Mandarin", "native": "水", "guide": "SHWAY", "tts_text": "水"},
                    {"code": "de", "name": "German", "native": "Wasser", "guide": "VAH-ser", "tts_text": "Wasser"},
                    {"code": "pt", "name": "Portuguese", "native": "água", "guide": "AH-gwah", "tts_text": "água"},
                    {"code": "ru", "name": "Russian", "native": "вода", "guide": "vah-DAH", "tts_text": "вода"},
                    {"code": "hi", "name": "Hindi", "native": "पानी", "guide": "PAA-nee", "tts_text": "पानी"}]}
assert daily.words_check(ok) == [], daily.words_check(ok)
bad = json.loads(json.dumps(ok)); bad["languages"][0]["native"] = "みず"
assert daily.words_check(bad)
bad = json.loads(json.dumps(ok)); bad["languages"][3]["native"] = "voda"
assert daily.words_check(bad)
assert len(set(B.assign_scenes(["hi", "ru", "zh", "ja", "it"]).values())) == 5
print("pool tests ok")
