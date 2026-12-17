"""Offline tests of clarity.py (who did what to whom is on screen), no network, no render:
    .venv/bin/python lab/toon/test_clarity.py
Regression cases are the episodes the Claude final judge turned down on 2026-12-15..17 (fixtures in lab/toon/fixtures)."""
import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "kit"), str(HERE)]
import clarity  # noqa: E402
import engine  # noqa: E402
import writer  # noqa: E402


def fixture(name):
    return json.loads((HERE / "fixtures" / f"{name}.json").read_text())


def compiled(series, ep):
    S = engine.load_series(series)
    ep = writer.tidy(ep, S)
    return ep, S, engine.compile_episode(ep, S)


def scripted(series, ep):
    """script rules only: a rejected episode need not stage any more (the engine got stricter about reach)"""
    S = engine.load_series(series)
    return writer.tidy(ep, S), S


def test_new_episodes_read_clearly():
    for s, names in writer.APPROVED.items():
        for n in names:
            ep, S, res = compiled(s, fixture(n))
            assert clarity.script_errors(ep, S) == [], (n, clarity.script_errors(ep, S))
            assert clarity.frame_errors(res, ep, writer.PROP_WORDS) == [], (n, clarity.frame_errors(res, ep, writer.PROP_WORDS))


def test_rejected_scripts_are_caught():
    # magicword (Claude 12-17): opens on talk, not on the prop in action; Rex falls with nothing in view that makes him fall
    ep, S, res = compiled("leomia", fixture("leomia_magicword"))
    e = clarity.frame_errors(res, ep, writer.PROP_WORDS)
    assert any("first 1.5 s" in x for x in e), e
    assert any("SPLAT" in x and "nothing makes the fall" in x for x in e), e
    # distract: a sleep/dream line the picture cannot show; sausage: three props, no single gag chain
    assert any("sleep or dreams" in x for x in clarity.script_errors(*scripted("pets", fixture("pets_distract"))))
    assert any("different props" in x for x in clarity.script_errors(*scripted("pets", fixture("pets_sausage"))))
    # goodhuman, onlylicked: the ending is only talk
    for s, n in (("pets", "pets_goodhuman"), ("leomia", "leomia_onlylicked")):
        assert any("ending is only talk" in x for x in clarity.script_errors(*scripted(s, fixture(n)))), n


def test_key_events_need_doer_prop_and_target():
    ep, S, res = compiled("leomia", fixture("leomia_prohands"))
    ev = clarity.key_events(res["props"], res["timeline"], ep)
    land = next(e for e in ev if e.get("flight") and "dad" in e["need"])
    assert set(land["need"]) == {"frisbee", "dad", "mia"}, land        # a hit: thrower, thing and victim in one frame
    slip = next(e for e in ev if e["verb"] == "slip")
    assert slip["cause"] == "frisbee", slip                            # he dives for the frisbee lying there
    assert any(e["what"] == "waffles takes the frisbee" for e in ev), [e["what"] for e in ev]
    ep, S, res = compiled("pets", fixture("pets_splashback"))
    soak = [e for e in clarity.key_events(res["props"], res["timeline"], ep) if e["verb"] == "toggle"]
    assert [e["need"][-1] for e in soak] == ["biscuit", "biscuit", "pepper"], soak   # whoever the hose soaks is in the frame


def test_a_hidden_doer_is_an_error():
    ep, S, res = compiled("pets", fixture("pets_fetchtrick"))
    assert clarity.frame_errors(res, ep, writer.PROP_WORDS) == []
    bad = copy.deepcopy(res)
    cam = bad["props"]["cam_v"]
    cam["x"] = [3000.0] * len(cam["x"])     # the camera looks at nothing
    e = clarity.frame_errors(bad, ep, writer.PROP_WORDS)
    assert any("YOINK" in x and "not in the picture" in x for x in e), e
    assert any("first 1.5 s" in x for x in e), e


def test_tidy_puts_words_on_actions_and_cards_off_them():
    S = engine.load_series("leomia")
    ep = {"title": "t", "start": {"leo": "left", "rex": "center", "bucket": "left"}, "beats": [{"what": "x", "actions": [
        {"verb": "grab", "actor": "leo", "prop": "bucket", "cut": "mind:leo|Plan."},
        {"verb": "throw", "actor": "leo", "prop": "bucket", "at": "rex"},
        {"verb": "react", "actor": "rex", "expr": "shocked", "word": "SPLASH!"},
        {"verb": "react", "actor": "leo", "expr": "smug", "line": "Oops."}]}]}
    acts = writer.actions(writer.tidy(ep, S))
    assert acts[1]["word"] == "SPLASH!" and "word" not in acts[2], acts
    assert "cut" not in acts[0] and acts[3].get("cut") == "mind:leo|Plan.", acts


def test_script_rules():
    S = engine.load_series("pets")
    ep = fixture("pets_fetchtrick")
    acts = writer.actions(ep)
    acts[0]["card"] = "LATER"
    acts[2]["line"] = "Sweet dreams, Biscuit."
    acts[-2]["word"] = "HA!"
    e = clarity.script_errors(ep, S)
    assert any("hides the key action" in x for x in e), e
    assert any("sleep or dreams" in x for x in e), e
    assert any("sits on a react" in x for x in e), e
    ep = fixture("pets_fetchtrick")
    writer.actions(ep)[2]["cut"] = "glory:pepper|The vase is hers now."
    assert any("names the vase" in x for x in clarity.script_errors(ep, S))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
