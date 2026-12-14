"""Offline tests of the directed cartoon writer (no network, no render):  .venv/bin/python lab/toon/test_writer.py"""
import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "kit"), str(HERE)]
import director  # noqa: E402
import engine  # noqa: E402
import writer  # noqa: E402

EPS = {(s, f): json.loads((HERE / "fixtures" / f"{f}.json").read_text()) for s, fs in writer.APPROVED.items() for f in fs}


def errs(s, ep):
    return writer.check(ep, engine.load_series(s))


def change(key, fn):
    ep = copy.deepcopy(EPS[key])
    fn(ep)
    return errs(key[0], ep)


V = ("pets", "pets_vacuum")


def test_approved_episodes_pass():
    for (s, f), ep in EPS.items():
        assert errs(s, ep) == [], (f, errs(s, ep))


def test_style_is_enforced():
    def strip(*keys):
        def go(ep):
            for a in writer.actions(ep):
                for k in keys:
                    a.pop(k, None)
        return go
    assert any("spoken lines" in e for e in change(V, strip("line")))
    assert any("cutaways" in e for e in change(V, strip("cut")))
    assert any("name cards" in e for e in change(V, strip("freeze")))
    assert any("backgrounds" in e for e in change(V, strip("dir")))
    assert any("punchline" in e for e in change(V, lambda ep: [a.pop("line", None) for a in ep["beats"][-1]["actions"]]))


def test_banned_words_and_repeats():
    def line(text):
        return lambda ep: writer.actions(ep)[0].update(line=text)
    assert any("never use" in e for e in change(V, line("You look sick.")))
    assert any("spoken twice" in e for e in change(V, line("Our box!")))


def test_slow_stretch_is_found():
    def slow(ep):
        ep["beats"][3]["actions"] += [{"verb": "pause", "dur": 2.5}, {"verb": "pause", "dur": 2.5}]
    e = change(V, slow)
    assert any("slow stretch" in x and "beat 4" in x for x in e), e


def test_cutaway_scenes():
    pets, leo = engine.load_series("pets"), engine.load_series("leomia")
    for spec, S, ok in (("glory:fish", pets, True), ("mind:biscuit:sausage", pets, True), ("wanted:rex", leo, True), ("monster", pets, True),
                        ("monster", leo, False), ("hats", pets, False), ("glory", pets, False), ("hero:batman", pets, False), ("dragon", pets, False)):
        assert (director.scene_error(spec, S) is None) == ok, spec


def test_prompts_name_everything():
    for s in writer.APPROVED:
        S = engine.load_series(s)
        g, sc = writer.grammar(S), writer.script_prompt(S, S["episodes"][0], [], writer.ANGLES[0])
        assert all(t in g for t in ("freeze", "cut", "word", "card", "close", "burst")) and all(c in sc for c in S["cast"])
        other = writer.model_script(S)
        assert len(other) > 500
    cues = [{"kind": "say", "t": 0.1, "actor": "pepper", "line": "Mine."}]
    assert "Mine." in writer.judge_prompt(engine.load_series("pets"), EPS[V], cues, 75)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
