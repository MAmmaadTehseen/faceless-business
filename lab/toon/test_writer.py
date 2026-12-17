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


V = ("pets", "pets_fetchtrick")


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
    def lots(key, val):
        def go(ep):
            for a in writer.actions(ep):
                if a.get("line"):
                    a[key] = val
        return go
    assert any("spoken lines" in e for e in change(V, strip("line")))
    assert any("cutaways" in e for e in change(V, lots("cut", "mind:pepper:sausage|Mine.")))
    assert any("name cards" in e for e in change(V, lots("freeze", "PEPPER|Smug.")))
    assert any("punchline" in e for e in change(V, lambda ep: [a.pop("line", None) for a in ep["beats"][-1]["actions"]]))


def test_banned_words_and_repeats():
    def line(text):
        return lambda ep: writer.actions(ep)[0].update(line=text)
    assert any("never use" in e for e in change(V, line("You look sick.")))
    assert any("spoken twice" in e for e in change(V, line("Every. Time.")))


def test_slow_stretch_is_found():
    def slow(ep):
        ep["beats"][3]["actions"] += [{"verb": "pause", "dur": 2.5}, {"verb": "pause", "dur": 2.5}]
    keep, writer.LENGTH = writer.LENGTH, (0.0, 999.0)   # over the length cap trim() would take the pauses out first
    try:
        e = change(V, slow)
    finally:
        writer.LENGTH = keep
    assert any("slow stretch" in x and "beat 4" in x for x in e), e


def test_cutaway_scenes():
    pets, leo = engine.load_series("pets"), engine.load_series("leomia")
    for spec, S, ok in (("glory:fish", pets, True), ("mind:biscuit:sausage", pets, True), ("wanted:rex", leo, True), ("monster", pets, True),
                        ("monster", leo, False), ("hats", pets, False), ("glory", pets, False), ("hero:batman", pets, False), ("dragon", pets, False)):
        assert (director.scene_error(spec, S) is None) == ok, spec


def test_tidy_repairs_small_slips():
    ep = copy.deepcopy(EPS[V])
    acts = writer.actions(ep)
    acts[0]["sfx_lt"] = "boing"
    for a in acts[:12]:
        a["word"] = "HM!"
    ep = writer.tidy(ep, engine.load_series("pets"))
    assert errs("pets", ep) == [], errs("pets", ep)
    S = engine.load_series("leomia")
    raw = {"start": {}, "beats": [{"what": "x", "actions": [{"verb": "throw", "actor": "leo", "prop": "bucket", "at": "rex"}]}]}
    assert [a["verb"] for a in writer.tidy(raw, S)["beats"][0]["actions"]] == ["grab", "throw"]


def test_talking_heads_and_wrong_name_cards_fail():
    def talk(ep):
        for b in ep["beats"]:
            b["actions"] = [a for a in b["actions"] if a["verb"] not in writer.GAG_VERBS]
    S = engine.load_series("pets")
    ep = copy.deepcopy(EPS[V])
    talk(ep)
    assert any("physically" in e for e in writer.style_errors(ep, S))
    assert any("name card" in e for e in change(V, lambda ep: writer.actions(ep)[0].update(freeze="PUDDLE|Wet.")))


def test_bucket_soaks():
    ep = {"title": "Bucket test one", "set": "playground", "weather": "sun", "hook": "", "gags": [], "start": {"leo": "left", "rex": "center", "bucket": "sandbox"},
          "beats": [{"what": "x", "actions": [{"verb": "grab", "actor": "leo", "prop": "bucket"}, {"verb": "throw", "actor": "leo", "prop": "bucket", "at": "rex"},
                                              {"verb": "react", "actor": "rex", "expr": "shocked", "dur": 1.0}]}]}
    S = engine.load_series("leomia")
    engine.use_stage(S)
    sim = engine.Sim(ep, S)
    sim.run()
    assert any(x["k"] == "wet" and x["a"] == "rex" for x in sim.fx), sim.fx
    assert not any(x["k"] == "stars" for x in sim.fx)


def test_no_stray_disguise_or_double_meaning():
    assert writer.seed_errors({"start": {"bald_cap": "left"}}, {"seed": "Rex takes the ball"})
    assert not writer.seed_errors({"start": {"bald_cap": "left"}}, {"seed": "free cones for bald people"})
    assert any("never use" in e for e in change(V, lambda ep: writer.actions(ep)[0].update(line="Everyone touches balls!")))


def test_no_line_twice_across_episodes_and_beanie_stays_on():
    S = engine.load_series("leomia")
    ep = {"title": "new", "start": {"mia": "left"}, "beats": [{"actions": [{"actor": "leo", "verb": "react", "line": "I am a vault!"}]}]}
    assert any("already used" in e for e in writer.seed_errors(ep, {"seed": "x"}, S))
    assert writer.tidy(ep, S)["start"]["beanie"] == "on:mia"
    ep["start"]["bald_cap"] = "left"
    assert "beanie" not in writer.tidy(ep, S)["start"]


def test_plot_bank():
    for s in writer.APPROVED:
        S = engine.load_series(s)
        bank = [e for e in S["episodes"] if "WANT:" in e["seed"]]
        assert len(bank) >= 10 and len({e["id"] for e in bank}) == len(bank)
        for e in bank:
            assert e["set"] in S["sets"] and e["weather"] in S["weathers"] and "BUTTON" in e["seed"], e["id"]
        todo = [e for e in bank if not (HERE / "fixtures" / f"{s}_{e['id']}.json").exists()]   # finished episodes are never picked again
        used = [{"episode": e["id"], "title": "t", "gags": []} for e in todo[1:]]
        assert not todo or writer.next_plot(S, used, "x")["id"] == todo[0]["id"]
        assert writer.next_plot(S, used + [{"episode": e["id"]} for e in todo[:1]], "x") is None
        assert "finished plot" in writer.script_prompt(S, bank[0], [], writer.ANGLES[0])


def test_viewer_transcript():
    t = writer.seen(json.loads((HERE / "fixtures" / "pets_vacuum.json").read_text()), engine.load_series("pets"))
    assert "My sofa" in t and "zoe switches" in t and "{" not in t, t


def test_prompts_name_everything():
    for s in writer.APPROVED:
        S = engine.load_series(s)
        g, sc = writer.grammar(S), writer.script_prompt(S, S["episodes"][0], [], writer.ANGLES[0])
        assert all(t in g for t in ("freeze", "cut", "word", "card", "close", "burst")) and all(c in sc for c in S["cast"])
        other = writer.model_script(S)
        assert len(other) > 350   # the 12-17 episodes are short on purpose (6-12 lines)
    cues = [{"kind": "say", "t": 0.1, "actor": "pepper", "line": "Mine."}]
    assert "Mine." in writer.judge_prompt(engine.load_series("pets"), EPS[V], cues, 75)



def test_autofix_puts_reach_and_double_grabs_right():
    """report 2026-12-17 #6: 'X cannot get to Y' and 'already holds' are mended in code, not sent back to the model"""
    S = engine.load_series("leomia")
    ep = json.loads(json.dumps(EPS[("leomia", "leomia_birthdaytax")]))
    ep["start"].update(cupcake="bench", mia="door")
    assert any("cannot get to cupcake" in e for e in engine.validate(ep, S))
    assert writer.autofix(ep, S) and not engine.validate(ep, S)
    assert ep["beats"][0]["actions"][0]["verb"] == "walk_to"
    ep2 = json.loads(json.dumps(EPS[("leomia", "leomia_birthdaytax")]))
    ep2["beats"][0]["actions"].insert(1, {"verb": "grab", "actor": "mia", "prop": "cupcake"})
    assert any("already holds" in e for e in engine.validate(ep2, S))
    assert writer.autofix(ep2, S) and not engine.validate(ep2, S)
    ep3 = writer.tidy({k: v for k, v in EPS[("leomia", "leomia_birthdaytax")].items() if k != "hashtags"}, S)
    assert ep3["hashtags"]


def test_too_many_lines_are_cut_in_code():
    """samples 2026-12-17 (rocket): staging rounds failed on 13-14 spoken lines; the longest middle talk goes, the
    opening two and closing two lines stay"""
    S = engine.load_series("pets")
    ep = json.loads((HERE / "fixtures" / "pets_fetchtrick.json").read_text())
    said = lambda: [a["line"] for b in ep["beats"] for a in b["actions"] if a.get("line")]   # noqa: E731
    first, last, n = said()[:2], said()[-2:], len(said())
    for i in range(14 - n):
        ep["beats"][1 + i]["actions"].insert(1, {"verb": "react", "actor": "pepper", "expr": "smug", "line": f"As you can see, I planned all this {i}."})
    assert len(said()) == 14, engine.validate(ep, S)
    assert writer.trim_lines(ep, S)
    assert len(said()) <= writer.LINES[1] and said()[:2] == first and said()[-2:] == last
    assert not engine.validate(ep, S)


def test_repeated_middle_talk_is_cut_and_long_films_lose_talk():
    """samples 2026-12-17 run 3: staging rounds lost to lines from earlier episodes and to films past the 32 s cap"""
    S = engine.load_series("pets")
    ep = json.loads((HERE / "fixtures" / "pets_fetchtrick.json").read_text())
    other = json.loads((HERE / "fixtures" / "pets_hideseek.json").read_text())
    old = next(a["line"] for a in writer.actions(other) if a.get("line") and len(a["line"].split()) > 3)
    ep["beats"][2]["actions"].insert(1, {"verb": "react", "actor": "pepper", "expr": "smug", "line": old})
    assert old in [a.get("line") for a in writer.actions(ep)]
    assert not any("already used" in e for e in writer.seed_errors(ep, {"seed": "x"}, S))
    assert old not in [a.get("line") for a in writer.actions(ep)]
    for i in range(3):   # pad it past the cap with talk
        ep["beats"][1 + i]["actions"].insert(1, {"verb": "react", "actor": "pepper", "expr": "smug", "line": f"Let me explain the whole plan again {i}."})
    res = engine.compile_episode(ep, S)
    keep, writer.LENGTH = writer.LENGTH, (0.0, writer.pace(res)["seconds"] - 3)
    try:
        res2 = writer.trim(ep, S, None, res)
    finally:
        writer.LENGTH = keep
    assert writer.pace(res2)["seconds"] < writer.pace(res)["seconds"] - 3
    assert not engine.validate(ep, S)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
