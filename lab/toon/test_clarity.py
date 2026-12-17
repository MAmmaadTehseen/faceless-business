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


def test_a_hide_is_framed_with_its_hiding_place():
    """hideseek 2026-12-17: Pepper hid behind the box while the camera stayed on the counting dog; never shown"""
    ep, S, res = compiled("pets", fixture("pets_hideseek"))
    hide = [e for e in clarity.key_events(res["props"], res["timeline"], ep) if e["verb"] == "hide"]
    assert len(hide) == 1 and set(hide[0]["need"]) == {"pepper", "box"}, hide
    assert not [x for x in clarity.event_errors(res["props"], res["props"]["cam_v"], res["timeline"], ep) if "hides" in x]
    bad = copy.deepcopy(ep)          # the old staging: the hide runs under the count; the director still frames it
    acts = bad["beats"][1]["actions"]
    acts[1], acts[2] = acts[2], dict(acts[1], together=True)
    res2 = engine.compile_episode(writer.tidy(bad, S), S)
    pr2, cam2 = res2["props"], copy.deepcopy(res2["props"]["cam_v"])
    assert clarity.event_errors(pr2, cam2, res2["timeline"], bad) == []
    f = next(e["f"] for e in clarity.key_events(pr2, res2["timeline"], bad) if e["verb"] == "hide")
    for k in range(f - 10, f + 20):  # the camera stays on the dog (x of the rug) through the hide: caught
        cam2["x"][k], cam2["z"][k] = 960.0, 2.5
    e = clarity.event_errors(pr2, cam2, res2["timeline"], bad)
    assert any("hides behind the box" in x for x in e), e


def test_close_ups_keep_the_whole_face():
    """birthdaytax/fetchtrick 2026-12-17: 'eyes' close-ups at 1.75x cut the dog's ears and the cat's whiskers"""
    for series, name in (("pets", "pets_hideseek"), ("pets", "pets_fetchtrick"), ("leomia", "leomia_birthdaytax")):
        ep, S, res = compiled(series, fixture(name))
        pr, cam = res["props"], res["props"]["cam_v"]
        for f in range(pr["frames"]):
            for i in pr["A"]:
                if pr["A"][i]["z"][f] < 0:
                    continue
                x, y, R = clarity.head(pr, i, f)
                z = cam["z"][f]
                if clarity._inside(540 + (x - cam["x"][f]) * z, 960 + (y - cam["y"][f]) * z, R * z, 1080, 1920) >= 0.5:   # a face in the picture, not a sliver at the edge
                    assert R * z <= 1080 * 0.31, (name, i, f / 30, R * z)


def test_a_thrown_prop_is_followed_to_where_it_lands():
    """fetchtrick 2026-12-17: a ball thrown across the room was framed with its thrower to the end, a 0.76x wide of two
    specks; then the next line cut in 6 frames after the landing, so 'the ball lands' was off screen"""
    ep, S, res = compiled("pets", fixture("pets_fetchtrick"))
    pr, cam = res["props"], res["props"]["cam_v"]
    flights = [e for e in clarity.key_events(pr, res["timeline"]) if e.get("flight")]
    assert len(flights) == 2, flights
    for e in flights:
        a, b = e["flight"]
        s, why = clarity.share(pr, cam, e["need"][0], a, b + 12)
        assert s >= 0.9, (e["what"], s, why)
        assert min(cam["z"][a + 8:b + 12]) >= 1.4, (e["what"], min(cam["z"][a + 8:b + 12]))   # riding the prop, not a wide
        t = res["timeline"][e["i"]]
        assert t["f1"] >= b + 12, (e["what"], t["f1"], b)   # the throw lasts past the landing: the next shot waits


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
    acts[-3]["word"] = "HA!"   # a word on a react (biscuit's "Works every time!")
    e = clarity.script_errors(ep, S)
    assert any("hides the key action" in x for x in e), e
    assert any("sleep or dreams" in x for x in e), e
    assert any("sits on a react" in x for x in e), e
    ep = fixture("pets_fetchtrick")
    writer.actions(ep)[2]["cut"] = "glory:pepper|The vase is hers now."
    assert any("names the vase" in x for x in clarity.script_errors(ep, S))


def test_the_opening_moves_and_talks_at_once():
    """owner 2026-12-17: something surprising in the first 1.5 s; no calm establishing shot, no early card"""
    S = engine.load_series("pets")
    ep = fixture("pets_fetchtrick")
    assert not [x for x in clarity.script_errors(ep, S) if "open" in x or "first" in x]
    ep["beats"][0]["actions"].insert(0, {"verb": "react", "actor": "pepper", "expr": "neutral"})
    writer.actions(ep)[1]["freeze"] = "BISCUIT|Guards sausages."
    e = clarity.script_errors(ep, S)
    assert any("opens on a react" in x for x in e) and any("stalls the opening" in x for x in e), e


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
