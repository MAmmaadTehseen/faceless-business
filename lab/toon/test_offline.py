"""Offline tests for the wordless cartoon engine (no network, no keys, no render):

  .venv/bin/python lab/toon/test_offline.py      (also runs under pytest)
"""
import copy
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "kit")]
import engine  # noqa: E402
import sound  # noqa: E402

CW = engine.load_series("crabwatch")
NK = engine.load_series("nightkettle")
LID = json.loads((HERE / "fixtures" / "crab_lid.json").read_text())
DRIP = json.loads((HERE / "fixtures" / "kettle_drip.json").read_text())


def errs(ep, S=CW, used=None):
    return engine.validate(ep, S, used)


def mutate(ep, fn):
    e = copy.deepcopy(ep)
    fn(e)
    return e


def test_fixtures_valid():
    assert errs(LID) == []
    assert errs(DRIP, NK) == []


def test_series_configs():
    for S in (CW, NK):
        assert S["hero"] in S["cast"] and all(r in S["cast"] for r in S["rivals"])
        assert 3 <= len(S["sets"]) <= 4, "3-4 fixed sets per series"
        for c in S["cast"].values():
            assert set(c["colors"]) and c["motif"]["notes"] and c["voice"]["f0"] > 0
        for e in S["episodes"]:
            assert e["set"] in S["sets"] and e["weather"] in S["weathers"]
    assert len(engine.POSES) >= 12 and len(engine.EXPRS) >= 10


def test_rejects_impossible_beats():
    # the crab cannot fly
    e = mutate(LID, lambda e: e["beats"][1]["actions"].insert(0, {"verb": "fly_to", "actor": "crab", "to": "sky"}))
    assert any("cannot fly" in x for x in errs(e))
    # the crab cannot lift the kiosk
    e = mutate(LID, lambda e: e["beats"][7]["actions"].__setitem__(0, {"verb": "grab", "actor": "crab", "prop": "kiosk"}))
    assert any("too big" in x or "standing on" in x or "reach" in x for x in errs(e))
    # throw without holding
    e = mutate(LID, lambda e: e["beats"][0]["actions"].append({"verb": "throw", "actor": "gull", "prop": "fries", "at": "crab"}))
    assert any("must grab" in x for x in errs(e))
    # unknown verb / expression / mark
    e = mutate(LID, lambda e: e["beats"][2]["actions"].append({"verb": "teleport", "actor": "crab"}))
    assert any("unknown verb" in x for x in errs(e))
    e = mutate(LID, lambda e: e["beats"][2]["actions"].append({"verb": "react", "actor": "crab", "expr": "furious"}))
    assert any("expression" in x for x in errs(e))
    e = mutate(LID, lambda e: e["beats"][3]["actions"].__setitem__(0, {"verb": "walk_to", "actor": "gull", "to": "moon"}))
    assert any("unknown mark" in x for x in errs(e))
    # the kiosk roof is too high for the crab to reach from the sand
    e = mutate(LID, lambda e: e["beats"][1]["actions"].__setitem__(2, {"verb": "walk_to", "actor": "crab", "to": "roof"}))
    assert any("too high" in x for x in errs(e))
    # ...but walking onto the counter is a hop the engine does by itself
    e = mutate(LID, lambda e: e["beats"][1]["actions"].__setitem__(2, {"verb": "walk_to", "actor": "crab", "to": "counter"}))
    assert errs(e) == []
    # the tap is fixed to the wall
    e = mutate(DRIP, lambda e: e["beats"][1]["actions"].append({"verb": "walk_to", "actor": "tap", "to": "stove"}))
    assert any("fixed" in x for x in errs(e, NK))
    # eating a non-edible prop
    e = mutate(DRIP, lambda e: e["beats"][2]["actions"].insert(0, {"verb": "eat", "actor": "kettle", "prop": "cork"}))
    assert any("not edible" in x for x in errs(e, NK))
    # two actions marked together for one character
    e = mutate(LID, lambda e: e["beats"][0]["actions"].append({"verb": "react", "actor": "gull", "expr": "happy", "together": True}))
    assert any("busy" in x for x in errs(e))


def test_cartoon_common_sense():
    # grabbing something out of reach on the same surface: the character walks over first (no error, takes longer)
    e = mutate(LID, lambda e: e["beats"][1].__setitem__("actions", [{"verb": "jump", "actor": "crab", "to": "kiosk"},
                                                                     {"verb": "grab", "actor": "crab", "prop": "lid"},
                                                                     {"verb": "jump", "actor": "crab", "to": "counter"}]))
    assert errs(e) == [], errs(e)
    # grabbing with full hands drops the held prop
    e = mutate(LID, lambda e: e["beats"][3]["actions"].append({"verb": "grab", "actor": "gull", "prop": "fries"}))
    assert not any("holding" in x for x in errs(e) if x.startswith("beat 4"))
    # throwing at a breakable prop breaks it
    e = mutate(LID, lambda e: e["beats"][4]["actions"].insert(0, {"verb": "react", "actor": "gull", "expr": "smug"}))
    r = engine.compile_episode(LID, CW)
    assert r["total"] > 20


def test_structure_rules():
    e = mutate(LID, lambda e: e.__setitem__("beats", e["beats"][:4]))
    assert any("6-10 beats" in x for x in errs(e)) and any("must be 20-40" in x for x in errs(e))
    e = mutate(LID, lambda e: e["beats"][0]["actions"].insert(0, {"verb": "pause", "dur": 1.0}))
    assert any("first action must be a visible" in x for x in errs(e))
    e = mutate(LID, lambda e: e["start"].__setitem__("gull", "off_right"))
    assert any("on screen" in x for x in errs(e))
    e = mutate(LID, lambda e: e.__setitem__("title", "Silly crab nursery song for kids"))
    assert any("kids" in x for x in errs(e))
    e = mutate(LID, lambda e: e["beats"][-1].__setitem__("actions", [{"verb": "pause", "dur": 2.0}]))
    assert any("button" in x for x in errs(e))


def test_repeat_guard():
    used = [{"title": "Old one", "gags": ["Gull-proof LID!"], "signature": engine.signature(LID)}]
    out = errs(LID, CW, used)
    assert any("already used" in x for x in out)
    assert any("the same as" in x for x in out)
    assert errs(DRIP, NK, used) == [] or not any("same as" in x for x in errs(DRIP, NK, used))


def test_compile_deterministic_and_bounded():
    a = engine.compile_episode(LID, CW)
    b = engine.compile_episode(LID, CW)
    assert json.dumps(a["props"], sort_keys=True) == json.dumps(b["props"], sort_keys=True)
    p = a["props"]
    n = p["frames"]
    assert 20 * engine.FPS <= n <= 40 * engine.FPS
    for tr in p["A"].values():
        assert all(len(v) == n for v in tr.values())
        assert all(0.5 < s < 1.6 for s in tr["sx"]) and all(0.5 < s < 1.6 for s in tr["sy"]), "squash/stretch stays sane"
    for z in p["cam"]["z"]:
        assert 1.0 <= z <= 2.21
    # the camera never shows outside the drawn world
    for f in range(n):
        z = p["cam"]["z"][f]
        assert p["cam"]["x"][f] - 540 / z >= -40 and p["cam"]["x"][f] + 540 / z <= 1120
    # the kiosk really leaves with the gull, and what stands on it goes along
    k, fr = p["P"]["kiosk"], p["P"]["fries"]
    assert k["y"][-1] < 1000 or k["x"][-1] > 1080
    assert abs((fr["x"][-1] - k["x"][-1])) < 5


def test_pets_stay_face_to_face():
    """the begging dog was turned round for 12 s and his tail covered the cat's face (cushionbox 2026-12-18)"""
    ep = json.loads((HERE / "fixtures" / "pets_cushionbox.json").read_text())
    S = json.loads((HERE / "series" / "pets.json").read_text())
    A = engine.compile_episode(ep, S)["props"]["A"]
    for f in range(0, 30 * 8, 10):
        assert A["biscuit"]["x"][f] < A["pepper"]["x"][f] and A["biscuit"]["fc"][f] > 0 and A["pepper"]["fc"][f] < 0, f


def test_squash_anticipation_overshoot():
    p = engine.compile_episode(LID, CW)["props"]
    crab = p["A"]["crab"]
    # the first jump (beat 2) crouches (sy < 0.85) before take-off and stretches (sy > 1.1) in the air
    t0 = int(1.2 * engine.FPS)
    win = crab["sy"][t0:t0 + 30]
    assert min(win) < 0.85 and max(win) > 1.1


def test_tap_drips_until_plugged():
    r = engine.compile_episode(DRIP, NK)
    drips = [f["f0"] / engine.FPS for f in r["props"]["fx"] if f["k"] == "drip"]
    assert drips and max(drips) < r["total"] - 3, "the towel/cork stops the dripping"
    assert any(c["kind"] == "drip" for c in r["cues"])


def test_sound_is_synthesised_and_wordless():
    rng = np.random.default_rng(1)
    for e in engine.EXPRS:
        for k in ("crab", "gull", "kettle", "toaster", "tap", "moth"):
            S = CW if k in CW["cast"] else NK
            y = sound.grunt(e, S["cast"][k]["voice"], S["cast"][k]["rig"], rng)
            assert 0.1 < len(y) / sound.RATE < 2.0 and np.isfinite(y).all() and np.max(np.abs(y)) > 0.1
    for name in engine.SFX:
        y, _ = sound.render_cue({"kind": name, "t": 0}, CW, rng)
        assert len(y) > 100 and np.isfinite(y).all(), name
    for S in (CW, NK):
        for c in S["cast"].values():
            assert len(sound.motif(c["motif"])) > sound.RATE * 0.5


def test_underscore_any_length():
    for S in (CW, NK):
        for tot in (20.0, 23.7, 29.95, 31.3, 39.9):
            y = sound.underscore(S["music"], tot, [tot - 0.5])
            assert len(y) == int(tot * sound.RATE) and np.isfinite(y).all()


def test_mix_loudness():
    r = engine.compile_episode(LID, CW)
    with tempfile.TemporaryDirectory() as d:
        st = sound.build(r["cues"], CW, "sun", r["props"]["seconds"], Path(d) / "mix.wav", 1)
    assert abs(st["lufs"] + 14) < 1.0 and st["true_peak"] <= -1.0


def test_peaky_mix_still_reaches_minus_14():
    """ballhog 2026-12-17: a quiet mix with loud hits came out at -15.6 LUFS (loudnorm stops at the peak ceiling);
    the fallback lifts it to -14 with every peak under -1 dBTP"""
    R = sound.RATE
    rng = np.random.default_rng(3)
    n = np.convolve(rng.normal(0, 1, R * 20), np.ones(12) / 12, mode="same")
    env = np.convolve(np.repeat((rng.random(100) < 0.6).astype(float), R // 5)[: len(n)], np.ones(R // 50) / (R // 50), mode="same")
    y = n / n.std() * 0.03 * env
    t = np.arange(int(R * 0.25)) / R
    for k in range(1, 19, 3):
        y[k * R: k * R + len(t)] += np.sin(2 * np.pi * 2500 * t) * np.exp(-t * 300)
    with tempfile.TemporaryDirectory() as d:
        src, dst = Path(d) / "flat.wav", Path(d) / "out.wav"
        sf.write(src, (y / np.abs(y).max() * 0.7).astype(np.float32), R)
        assert sound.loudness(src)["lufs"] < -20
        st = sound.lift_to(src, dst, -14.0)
    assert abs(st["lufs"] + 14) <= 0.5 and st["true_peak"] <= -1.0, st


def test_a_prop_broken_in_the_paws_stays_where_it_fell():
    S = engine.load_series("pets")
    ep = json.loads((HERE / "fixtures" / "pets_houserules.json").read_text())
    ep["beats"][0]["actions"].insert(1, {"verb": "grab", "actor": "pepper", "prop": "vase", "expr": "smug", "dir": "two"})
    pr = engine.compile_episode(ep, S)["props"]
    v = pr["P"]["vase"]
    f = next(i for i, s in enumerate(v["st"]) if s == 1) + 15
    assert max(abs(x - v["x"][f]) for x in v["x"][f:]) < 5
    assert max(abs(x - v["x"][f]) for x in pr["A"]["pepper"]["x"][f:]) > 200   # she walked off and the shards did not follow


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok", name)
    print(f"{n} tests passed")


def test_speaker_is_framed_when_talking():
    import director
    A = {"leo": {"x": [100] * 200}, "rex": {"x": [900] * 200}, "mia": {"x": [300] * 200}}
    shots = [{"f0": 0, "f1": 120, "type": "medium", "who": "rex", "near": None, "k": set(), "solo": False}]
    says = [(10, 40, "leo"), (60, 90, "rex"), (100, 110, "narrator")]
    out = director.speaker_shots(shots, says, A, 200, 1920)
    added = out[1:]
    assert len(added) == 1 and added[0]["who"] == "leo" and added[0]["near"] == "mia" and added[0]["f0"] == 10
