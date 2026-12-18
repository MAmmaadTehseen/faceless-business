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

# growth sprint A (2026-12-11): guess3 A/B variant; classic stays the default
import os  # noqa: E402
for k in ("CHANT_VARIANT", "SUPABASE_URL", "SUPABASE_SERVICE_KEY"):
    os.environ.pop(k, None)
assert daily.choose_variant("", setting="classic") == "classic"
assert daily.choose_variant("", setting="nonsense") == "classic"
assert daily.choose_variant("guess3", setting="classic") == "guess3"
assert daily.choose_variant("", setting="ab", day=10) == "classic" and daily.choose_variant("", setting="ab", day=11) == "guess3"
import time as _t  # noqa: E402
assert daily.choose_variant("") == "guess3"   # no flag/env/Supabase: guess3 is the default (growth round 2026-12-17)
os.environ["CHANT_VARIANT"] = "guess3"
assert daily.choose_variant("") == "guess3"
os.environ.pop("CHANT_VARIANT")
assert B.structure({})["n"] == 5 and B.structure({})["beats"] == 32 and B.structure({"variant": "guess3"})["n"] == 3
assert len(daily.pick_langs("x", {}, n=3)) == 3
g = dict(fx, variant="guess3", languages=fx["languages"][:3])
assert llm.validate(g, daily.SCHEMA) == [], llm.validate(g, daily.SCHEMA)
ev = B.plan(g)
assert ev[0]["beat"] == 0 and ev[0]["kind"] == "native"                     # the first sound is a native word
assert [e["beat"] for e in ev] == sorted(e["beat"] for e in ev) and ev[-1]["beat"] == 15 and ev[-1]["kind"] == "en"
nat = [e["who"] for e in ev if e["kind"] == "native"]
echo = [e["who"] for e in ev if e["kind"] == "echo"]
assert len(nat) == 3 and all(a != b for a, b in zip(nat, echo)) and all(nat[i] != nat[i + 1] for i in range(2))
assert [e["kind"] for e in B.plan(fx)][:3] == ["en", "en", "en"] and len(B.plan(fx)) == 23   # classic unchanged
# a quiz word must differ from English and between the languages (run 48739996889: 'piano' in es/pt)
assert daily.guess3_weak("piano", [{"native": "piano"}, {"native": "piano"}, {"native": "بيانو"}])
assert daily.guess3_weak("cafe", [{"native": "café"}, {"native": "кофе"}, {"native": "咖啡"}])
assert daily.guess3_weak("goat", [{"native": "chèvre"}, {"native": "chevre"}, {"native": "коза"}])
assert daily.guess3_weak("goat", [{"native": "बकरी"}, {"native": "коза"}, {"native": "ماعز"}]) is None
print("guess3 variant tests ok")

# zero-reject sprint 2026-12-17
# 1) intro word vs the 'Guess the language?' pill (run 49710660148: Hindi 'कद्दू' ू matra clipped by the pill at 160 px)
assert B.intro_ink_errors("कद्दू", 160, B.INTRO_BASE, "deva"), "the old fixed baseline must fail for 'कद्दू'"
for w, sc in (("कद्दू", "deva"), ("खरबूज़ा", "deva"), ("लोमड़ी", "deva"), ("خوخ", "arabic"), ("بسكويت", "arabic"),
              ("jirafa", "latin"), ("クッキー", "cjk"), ("饼干", "cjksc"), ("кролик", "cyrillic")):
    size, base = B.fit_intro(w, B.L["card"]["w"] - 120, 160, 80, sc)
    assert B.intro_ink_errors(w, size, base, sc) == [], (w, size, base, B.intro_ink_errors(w, size, base, sc))
    assert B.text_w(w, size, sc) <= B.L["card"]["w"] - 120 and size >= 80
assert B.fit_intro("galleta", B.L["card"]["w"] - 120, 160, 80, "latin") == (160, 210)   # Latin words are unchanged
assert B.fit_intro("कद्दू", B.L["card"]["w"] - 120, 160, 80, "deva")[0] == 160         # lifted, not shrunk
lg = {"code": "hi", "name": "Hindi", "native": "कद्दू", "guide": "kad-DOO", "nativeSize": 120, "nativeBase": 0,
      "guideSize": 50, "rowNativeSize": 50, "rowNameSize": 30, "chipW": 300}
lg["nativeSize"], lg["nativeBase"] = B.fit_native("कद्दू", B.L["card"]["w"] - 140, 190, "deva")
props = {"langs": [lg], "wordUpper": "PUMPKIN", "wordSize": 30, "guess": True, "hookA": "PUMPKIN", "hookB": "Guess the language?",
         "hookSizeA": B.fit("PUMPKIN", B.L["card"]["w"] - 120, 200, 80), "hookSizeB": 68,
         "cards": [{"f": 0, "kind": "intro", "li": 0, "text": "कद्दू", "size": 160}, {"f": 300, "kind": "intro", "li": 0}]}
assert any("into the pill" in e for e in B.layout_checks(props)["text_overflow"]), "a card without a measured base must fail"
props["cards"][0]["size"], props["cards"][0]["base"] = B.fit_intro("कद्दू", B.L["card"]["w"] - 120, 160, 80, "deva")
assert not [e for e in B.layout_checks(props)["text_overflow"] if "pill" in e or "border" in e], B.layout_checks(props)

# 2) loop seam: guess3's card words change at the loop on purpose; scene/characters must still match (run 50003762273)
import numpy as np  # noqa: E402
a = np.full((480, 270, 3), 100, np.float32)
words = a.copy(); words[80:160, 30:240] = 255           # only the card's inside differs (a different word)
assert B.loop_seam(a, words, True)["pass"] and not B.loop_seam(a, words, False)["pass"]
scene = a.copy(); scene[300:480] = 0                     # the scene below the card jumps: fails in both variants
assert not B.loop_seam(a, scene, True)["pass"] and not B.loop_seam(a, scene, False)["pass"]
assert B.loop_seam(a, a, True)["mean_abs_diff_0_255"] == 0 and "with_card_words" in B.loop_seam(a, words, True)
print("zero-reject chant tests ok")

# 3) llm backoff: Retry-After honoured (capped), jitter bounded, a busy gateway is waited out
os.environ.pop("LAB_BACKOFF_S", None)   # hold mode may set it in CI
assert llm.backoff_wait(20, None, rnd=lambda: 0) == 20 and llm.backoff_wait(20, None, rnd=lambda: 1) == 25
assert llm.backoff_wait(20, 45, rnd=lambda: 0) == 45 and llm.backoff_wait(20, 9999, rnd=lambda: 0) == llm.MAX_WAIT_S
assert llm._retry_after({"Retry-After": "30"}) == 30 and llm._retry_after({"Retry-After": "Wed, 21 Oct"}) is None
assert llm._retry_after(None) is None and llm.Transient("x").retry_after is None
with tempfile.TemporaryDirectory() as d:
    c = llm.Client(Path(d))
    seq = [llm.Transient("lunaroute HTTP 429", 30), llm.Transient("lunaroute HTTP 503"), "ok"]
    def once(*a, **k):
        x = seq.pop(0)
        if isinstance(x, Exception):
            raise x
        return x
    slept = []
    c._call_once = once
    real_sleep, llm.time.sleep = llm.time.sleep, slept.append
    try:
        assert c.call("pick", "p") == "ok"
    finally:
        llm.time.sleep = real_sleep
    assert len(slept) == 2 and 30 <= slept[0] <= 37.5 and 60 <= slept[1] <= 75, slept
print("llm backoff tests ok")

# 4) hold-mode panels: free checkers must all agree, the judge keeps the lowest score and every blocking item
m = llm.merge_votes([{"items": [{"n": 1, "agree": True, "note": "ok"}, {"n": 2, "agree": True, "note": "ok"}]},
                     {"items": [{"n": 1, "agree": True, "note": "ok"}, {"n": 2, "agree": False, "note": "really 23 years"}]}],
                    ["glm-5.3", "deepseek-4.1-flash"])
assert [i["agree"] for i in m["items"]] == [True, False] and "deepseek-4.1-flash: really 23 years" in m["items"][1]["note"]
m = llm.merge_votes([{"items": [{"code": "es", "agree": True, "note": ""}, {"code": "hi", "agree": True, "note": ""}]},
                     {"items": [{"code": "es", "agree": True, "note": ""}]}], ["a", "b"])
assert [(i["code"], i["agree"]) for i in m["items"]] == [("es", True), ("hi", False)] and "b: did not check it" in m["items"][1]["note"]
m = llm.merge_votes([{"score": 86, "blocking": [], "notes": "clean", "cover_score": 80, "cover_defects": []},
                     {"score": 42, "blocking": ["header cropped"], "notes": "bad", "cover_score": 90, "cover_defects": ["x"]}],
                    ["muse-spark-open", "muse-spark-open#2"])
assert (m["score"], m["blocking"], m["cover_score"], m["cover_defects"]) == (42, ["header cropped"], 80, ["x"])
assert m["notes"] == "clean | bad" and [v["score"] for v in m["_votes"]] == [86, 42]
assert llm.merge_votes([{"score": 80, "blocking": []}]) == {"score": 80, "blocking": []}   # one vote: unchanged
with tempfile.TemporaryDirectory() as d:
    os.environ["LAB_STEP_PANEL_VERIFY"] = "lunaroute:glm-5.3,lunaroute:deepseek-4.1-flash,lunaroute:gone-model"
    c = llm.Client(Path(d))
    seen = []
    def post(prov, model, content, max_tokens, step):
        seen.append(model)
        if model == "gone-model":
            raise llm.StepFailed("lunaroute HTTP 404 on step 'verify': unknown model")
        agree = model != "deepseek-4.1-flash"
        return {"content": [{"type": "text", "text": json.dumps({"items": [{"code": "es", "agree": True, "note": ""},
                                                                          {"code": "hi", "agree": agree, "note": "male goat only"}]})}],
                "usage": {"input_tokens": 10, "output_tokens": 10}, "stop_reason": "end_turn"}
    c._post = post
    out = c.json_step("verify", "p", daily.VSCHEMA)
    assert [i["agree"] for i in out["items"]] == [True, False] and seen == ["glm-5.3", "deepseek-4.1-flash", "gone-model"]
    seen.clear()
    c.json_step("verify", "p", daily.VSCHEMA)
    assert seen == ["glm-5.3", "deepseek-4.1-flash"], seen   # a failed panel model is not asked again in this run
    assert {r["model"] for r in json.loads((Path(d) / "costs.json").read_text())} == {"glm-5.3", "deepseek-4.1-flash", "gone-model"}
    os.environ.pop("LAB_STEP_PANEL_VERIFY")
    seen.clear()
    c.json_step("verify", "p", daily.VSCHEMA)   # no panel: the configured route only
    assert len(seen) == 1
os.environ["LAB_BACKOFF_S"] = "30,90"
assert llm.env_backoff() == [30.0, 90.0]
os.environ.pop("LAB_BACKOFF_S")
print("panel tests ok")

# song mode: one song session per job; a later try builds the chant at once instead of spending another ~30 minutes
import types  # noqa: E402
import song  # noqa: E402
_runs, _keep = [], (song.ensure_env, song.lyrics, song.sung, song.subprocess)
song.ensure_env = lambda c: ("py", "repo")
song.lyrics = lambda data, *a, **k: (data["word"], [])
song.sung = lambda lg, c, s: lg["native"]
song.subprocess = types.SimpleNamespace(run=lambda *a, **k: _runs.append(a))
_B = types.SimpleNamespace(structure=lambda d: {"variant": "guess3"}, plan=lambda d: [], script_of=None, OFFSET=0.0)
_lg = [{"code": "es", "native": "agua", "tts_text": "agua", "guide": "AH-gwah"}]
with tempfile.TemporaryDirectory() as d:
    assert song.build({"word": "water", "languages": _lg}, Path(d), _B) is None and len(_runs) == 1
    assert song.build({"word": "bread", "languages": _lg}, Path(d), _B) is None and len(_runs) == 1, "a second song was computed in one job"
song._SUNG.clear()
song.ensure_env, song.lyrics, song.sung, song.subprocess = _keep
print("song limit test ok")
