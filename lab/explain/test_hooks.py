"""Hook sprint tests (2026-12-17): the first 1.5 s rules, the 3-candidate hook picker and the hook layout.
No network, no model calls, no render."""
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


def stub(say, title, badge):
    return {"hook_title": title, "beats": [{"say": say, "visual": {"type": "hook", "icon": "x", "badge": badge}}]}


def test_closing_card_a_little_long_is_near():
    errs = EB.hold_errors([{"say": "x", "visual": {"type": "takeaway", "text": "y"}}], [5.2])
    assert errs and DY.near_holds(errs, 0.3) and DY.near_holds(["; ".join(errs * 2)], 0.3) and not DY.near_holds(errs, 0.1)


def test_wrong_pin_and_range_bars():
    sw = {"type": "map", "countries": ["Switzerland"], "place": {"name": "Switzerland", "lat": 38.8, "lon": -85.0, "country": "Switzerland"}}
    far = {"type": "map", "countries": ["Switzerland"], "place": {"name": "Nyon", "lat": 38.8, "lon": -85.0, "country": "Switzerland"}}
    ok = {"type": "map", "countries": ["Switzerland"], "place": {"name": "Geneva", "lat": 46.2, "lon": 6.15, "country": "Switzerland"}}
    rng = {"type": "compare", "a": {"label": "High end", "value": 138, "display": "138 m"}, "b": {"label": "Low end", "value": 120, "display": "120 m"}}
    two = {"type": "compare", "a": {"label": "Low tide", "value": 1, "display": "1 m"}, "b": {"label": "High tide", "value": 16, "display": "16 m"}}
    o = {"beats": [{"say": "x", "visual": v} for v in (sw, far, ok, rng, two)]}
    DY.honest_lines(o, "whereitallbegan")
    got = [b["visual"] for b in o["beats"]]
    assert "place" not in got[0] and "place" not in got[1] and got[2]["place"]["name"] == "Geneva"
    assert got[3]["type"] == "bignum" and got[3]["value"] == "120 to 138 m" and got[4]["type"] == "compare", got


def test_whole_title_and_one_map():
    m = {"type": "map", "countries": ["Spain"], "place": {"name": "Granada"}, "label": "Darro"}
    o = {"hook_title": "How did palace get water uphill?", "icons": {"water_wheel": {}, "jug": {}}, "beats": [
        {"say": "How did this palace get water uphill?", "visual": {"type": "hook", "icon": "jug"}}, {"say": "x", "visual": dict(m)},
        {"say": "An animal-powered water-wheel lifted it.", "visual": {**m, "label": "The Generalife"}}]}
    DY.whole_title(o), DY.one_map(o)
    assert o["hook_title"] == "How did this palace get water uphill?"
    assert o["beats"][1]["visual"]["type"] == "map" and o["beats"][2]["visual"] == {"type": "icon", "icon": "water_wheel", "label": "The Generalife"}
    o["hook_title"] = "Uphill water?"
    DY.whole_title(o)
    assert o["hook_title"] == "Uphill water?"


def test_one_bad_picture_is_rescued():
    def check(o):
        return [f"beat {i + 1}: timeline needs 3-5 points" for i, b in enumerate(o["beats"]) if b["visual"]["type"] == "timeline"] + o.get("more", [])
    def draft(**k):  # noqa: E306
        return {"icons": {"tree": {}, "axe": {}}, "beats": [{"say": "How many trees?", "visual": {"type": "hook", "icon": "tree"}},
                {"say": "An axe took 46%.", "visual": {"type": "timeline"}}, {"say": "Wow?", "visual": {"type": "takeaway", "text": "t"}}], **k}
    got = DY.salvage_pictures(draft(), check)
    assert got["beats"][1]["visual"] == {"type": "icon", "label": "", "icon": "axe"}
    assert DY.salvage_pictures(draft(more=["say the year of the figures in the narration"]), check) is None


def test_history_leaves_and_wrong_badge_goes():
    b = [{"say": x, "visual": {"type": "icon", "icon": "lock"}} for x in (
        "Why do these pins stop wrong keys?", "Pins sit in a row.", "Springs push them down.", "The right key lifts them.",
        "England patented this in 1805.", "The plug turns.", "Which key would you try?")]
    o = {"beats": list(b)}
    DY.no_history(o)
    assert len(o["beats"]) == 6 and not any("1805" in x["say"] for x in o["beats"])
    o = {"beats": [{"say": "Who invented this lock?"}, *b[1:]]}
    DY.no_history(o)
    assert len(o["beats"]) == 7 and not DY.HISTORY.search("It heats the bread from 20 to 1200 degrees.") and not DY.HISTORY.search("Heats up from 1200 degrees.")
    assert DY.HISTORY.search("This pin design arrived in 1861 and still guards doors today.")
    def check(o):
        return ["beat 1: the badge number 0.2 is about 'spatulae', but it sits on the 'gecko' picture; use"] if "badge" in o["beats"][0]["visual"] else []
    got = DY.salvage_pictures({"icons": {"gecko": {}}, "beats": [{"say": "How?", "visual": {"type": "hook", "icon": "gecko", "badge": "0.2 um"}}, b[1], b[2]]}, check)
    assert got["beats"][0]["visual"] == {"type": "hook", "icon": "gecko"}


def test_long_closing_card_keeps_only_the_question():
    errs = EB.hold_errors([{"say": "x", "visual": {"type": "takeaway", "text": "y"}}], [5.6])
    d = {"beats": [{"say": "A.", "visual": {}}, {"say": "A near-vacuum traps heat. What would you insulate?",
                                                 "visual": {"type": "takeaway", "text": "No air, no conduction"}}]}
    got = DY.ask_only(d, errs)
    assert got["beats"][-1]["say"] == "What would you insulate?" and d["beats"][-1]["say"].startswith("A near")
    assert DY.ask_only(got, errs) is None and DY.ask_only(d, ["beat 2: one static icon holds ~3.4 s (max 3 s)"]) is None


def test_no_exam_questions():
    bad = lambda q: any("exam question" in e for e in DY.hook_errors({"hook_title": q, "beats": [{"say": q, "visual": {"type": "hook"}}]}))  # noqa: E731
    assert bad("Which caliph reigned when this library flourished?") and bad("Who ruled this city?") and bad("What year did it open?")
    assert not bad("How did this library lose its books?") and not bad("Which animal sleeps longest?") and not bad("What was inside this library?")


def test_undrawn_thing_next_to_a_number():
    mk = lambda t: [{"say": "Who named it?", "visual": {"type": "hook", "icon": "zipper"}},  # noqa: E731
                    {"say": "Nobody did for years.", "visual": {"type": "icon", "icon": "clasp_locker", "label": "Clasp-locker", "namecard": "Clasp-locker"}},
                    {"say": "It came in 1893.", "visual": {"type": t, "value": "1893", "label": "Patent", "icon": "zipper_teeth"}}]
    b = mk("bignum")
    assert DY.stand_ins(b, {"zipper": {}, "zipper_teeth": {}})
    assert b[1]["visual"] == {"type": "icon", "icon": "zipper", "closeup": True} and not EB.hold_errors(b, [2, 2.5, 2.5])
    b = mk("icon")
    DY.stand_ins(b, {"zipper": {}, "zipper_teeth": {}})
    assert b[1]["visual"]["namecard"] == "Clasp-locker"      # alone between pictures the name card is fine


def test_spans_say_their_own_when():
    assert not DY.needs_year("In the 12,000 years since the start of human agriculture, the number of trees worldwide has decreased by 46%.")
    assert not DY.needs_year("The earliest trees evolved around 400 million years ago.")
    assert not DY.needs_year("The estimate is about eight times higher than previous estimates.")
    assert DY.needs_year("The world produces 900 million tonnes of rice each year.")


def test_label_names_the_picture():
    o = {"icons": {"probe": {"what": "probe"}, "heat_shield": {"what": "shield"}, "sun": {"what": "the Sun"}},
         "beats": [{"say": "How close?", "visual": {"type": "hook", "icon": "probe"}},
                   {"say": "The shield kept it safe.", "visual": {"type": "icon", "icon": "sun", "label": "Heat shield facing the Sun"}},
                   {"say": "The Sun is hot.", "visual": {"type": "icon", "icon": "sun", "label": "Our nearest star"}}]}
    DY.honest_lines(o, "escapevelocity")
    assert [b["visual"]["icon"] for b in o["beats"]] == ["probe", "heat_shield", "sun"]


def test_badges():
    # the three badges seen on 2026-12-17 production frames say nothing at a glance
    for bad in ("3", "670", "1 bn, 1804", "1361", "670 AD"):
        assert DY.badge_errors(bad), bad
    for good in ("1,250 km", "3 hearts", "90%", "28,000 km/h", "1 bn", "-26 °C", "Apollo 13"):
        assert not DY.badge_errors(good), good
    print("badges ok")


def test_hook_rules():
    ok = [stub("How did this noria lift water with no engine?", "How did this noria lift water?", "20 m"),
          stub("What happens when a toad swallows this beetle?", "A toad swallows this beetle?", "100 °C"),
          stub("Why did Apollo 13 never land? It lost oxygen.", "Why did Apollo 13 never land?", "4 days")]
    for o in ok:
        assert not DY.hook_errors(o), (o, DY.hook_errors(o))
    long = stub("Baghdad's House of Wisdom flourished under al-Ma'mun's rule for many years?", "House of Wisdom?", "20 years")
    assert any("words" in e for e in DY.hook_errors(long))
    num = stub("How many billion people shared Earth in 2022?", "How many billion humans?", "8 bn")
    assert any("number or year" in e for e in DY.hook_errors(num))
    mism = stub("How does a fridge keep food cold?", "Why is the sky blue?", "3 °C")
    assert any("same question" in e for e in DY.hook_errors(mism))
    assert any("bare number" in e for e in DY.hook_errors(stub("How does a fridge keep food cold?", "How does a fridge keep cold?", "3")))
    print("hook rules ok")


def test_badge_normalised():
    facts = [{"claim": "The Great Mosque of Kairouan was founded in 670.", "source_name": "W", "source_url": "u"},
             {"claim": "The mosque's prayer hall rests on 414 columns of marble and granite.", "source_name": "W", "source_url": "u"}]
    o = {"title": "How old is this mosque? 🕌 #islamicheritage", "hook_title": "How old is this mosque?",
         "icons": {"mosque": {"what": "the Great Mosque of Kairouan"}},
         "beats": [{"say": "How old is this mosque?", "visual": {"type": "hook", "icon": "mosque", "badge": "670"}},
                   {"say": "Most people guess a few centuries.", "visual": {"type": "icon", "icon": "mosque", "label": "x"}}]}
    DY.normalise_beats(o, "worldinnumbers", facts)
    b = o["beats"][0]["visual"]["badge"]
    assert not DY.badge_errors(b) and b == "414 columns", b
    # a quantity about another subject is never moved onto the picture (tag_errors would reject the topic)
    facts[1] = {"claim": "Tunisia's coastline is 1,148 km long.", "subject": "Tunisia coastline", "source_name": "W", "source_url": "u"}
    o["beats"][0]["visual"]["badge"] = "670"
    DY.normalise_beats(o, "worldinnumbers", facts)
    assert "badge" not in o["beats"][0]["visual"], o["beats"][0]["visual"]   # no badge beats a weak one ('1 September')
    # and a Short without a badge still builds; a name card (no zoom cut) keeps its badge
    assert not any("hook.badge" in e for e in DY.EB.data_errors(o)), DY.EB.data_errors(o)
    o["beats"][0]["visual"] = {"type": "hook", "namecard": "Kairouan", "badge": "670"}
    DY.normalise_beats(o, "worldinnumbers", facts)
    assert o["beats"][0]["visual"].get("badge"), o["beats"][0]["visual"]
    print("badge normalised ok:", b)


class FakeCli:
    def __init__(self, replies):
        self.replies, self.steps = list(replies), []

    def json_step(self, step, prompt, schema, **kw):
        self.steps.append(step)
        return self.replies.pop(0)


def test_best_hook():
    facts = [{"claim": "A noria at Hama lifts water about 20 m using only the river current.", "source_name": "W", "source_url": "u"},
             {"claim": "The largest noria at Hama has a diameter of 20 m.", "source_name": "W", "source_url": "u"}]
    cands = {"hooks": [
        {"question": "How did this noria lift water with no engine?", "hook_title": "How did this noria lift water?", "fact": 1, "badge": "20 m"},
        {"question": "Can a river lift its own water?", "hook_title": "Can a river lift its own water?", "fact": 1, "badge": "20 m"},
        {"question": "How high did the 1361 noria lift water in Hama?", "hook_title": "Noria in 1361?", "fact": 1, "badge": "1361"}]}
    scores = {"scores": [{"n": 1, "surprise": 4, "clarity": 5, "truth": 5, "why": "a"},
                         {"n": 2, "surprise": 5, "clarity": 4, "truth": 3, "why": "implies a river does it alone"}]}
    res = {}
    fit = {"items": [{"n": n, "answer": "The current turns the wheel.", "complete": True, "central": True, "missing": ""} for n in (1, 2)]}
    cli = FakeCli([cands, fit, scores])
    h = DY.best_hook(cli, "islamheritage", {"topic": "noria"}, facts, res)
    assert h["answer"] == "The current turns the wheel."
    assert h["question"].startswith("How did this noria"), h
    assert cli.steps == ["hooks", "hookfit", "hookpick"]
    assert res["hook_candidates"][2]["errors"], "the year hook is filtered by code before scoring"
    # a failing model leaves the beats step to write its own hook
    class Boom(FakeCli):
        def json_step(self, *a, **k):
            raise DY.StepFailed("down")
    assert DY.best_hook(Boom([]), "islamheritage", {"topic": "noria"}, facts, {}) is None
    # run 50059370953: the model put the badge value (1300) in "fact"; it is matched by digits, and one survivor is
    # recorded as the pick; a retried topic never keeps the previous topic's hooks
    rail = [{"claim": "The Hejaz Railway ran about 1,300 km from Damascus to Medina.", "source_name": "W", "source_url": "u"}]
    res = {"hook_pick": {"question": "How did this hilltop palace get its water?"}}
    one = {"hooks": [{"question": "How far did this desert railway run?", "hook_title": "How far did this railway run?",
                      "fact": 1300, "badge": "1,300 km"}]}
    h = DY.best_hook(FakeCli([one, {"items": [{**fit["items"][0], "answer": "About 1,300 km."}]}]), "islamheritage", {"topic": "Hejaz Railway"}, rail, res)
    assert h and h["fact"] == 1 and res["hook_pick"]["question"] == "How far did this desert railway run?", (h, res)
    res = {"hook_pick": {"question": "old"}}
    DY.best_hook(Boom([]), "islamheritage", {"topic": "x"}, rail, res)
    assert "hook_pick" not in res and "hook_pick_failed" in res, res
    print("best hook ok")


def test_round3_geometry():
    """Round 3: the hook picture fills the frame, the badge is big and low, the motion fits the channel."""
    beats = [{"say": "How far did this desert railway run?", "visual": {"type": "hook", "icon": "t", "badge": "~1,300 km", "motion": "spin"}},
             {"say": "It ran from Damascus to Medina, across the open desert.", "visual": {"type": "icon", "icon": "t", "label": "1,300 km to Medina"}}]
    icons = {"t": {"shapes": [{"t": "circle", "cx": 100, "cy": 100, "r": 80, "fill": "#FFFFFF"}]}}
    for ch, motion in (("islamheritage", "pulse"), ("escapevelocity", "spin")):
        d = {"id": "t", "channel": ch, "hook_title": "How far did this railway run?", "beats": json.loads(json.dumps(beats)), "icons": icons}
        L, parts, _ = EB.build_layout(d, EB.channel_cfg(ch), [(0, 50), (50, 140)], 140)
        h = parts[0]
        assert h["motion"] == motion and h["box"]["w"] >= 1000 and h["badge"]["h"] >= 110, h
        assert not [e for e in L.errors if "badge" in e or "fit" in e], L.errors
    print("round 3 geometry ok")


def test_layout_and_timing():
    d = json.loads((HERE / "t1.json").read_text()) if (HERE / "t1.json").exists() else None
    if d and d.get("beats"):
        cfg = EB.channel_cfg(d["channel"])
        errs = EB.layout_errors(d, cfg)
        assert not any("hook" in e.lower() and "beat 1" in e.lower() for e in errs), errs
    st = {"speech_start_s": 0.06, "beat_seconds": [1.8, 2.5]}
    dd = {"beats": [{"say": "How does a lock know your key?", "visual": {"type": "hook"}}]}
    assert not EB.hook_timing_errors(st, dd)
    assert EB.hook_timing_errors({**st, "speech_start_s": 0.45}, dd)
    print("layout + timing ok")


def test_metres_and_km():
    assert DY.with_km("Everest is 8,848.86 m high.") == "Everest is 8,848.86 m (8.85 km) high."
    assert DY.with_km("It is 8,849 metres (29,032 ft) tall.") == "It is 8,849 metres (29,032 ft) tall."   # already converted
    assert DY.with_km("Olympus Mons is 21,900 m tall") == "Olympus Mons is 21,900 m (21.9 km) tall"
    assert DY.with_km("a 3,000 m deep sea") == "a 3,000 m (3 km) deep sea"
    for same in ("2,500 men and 1,200 mm", "1,235 m/s", "in 1969 men landed", "about 300 m wide"):
        assert DY.with_km(same) == same, DY.with_km(same)
    assert DY._round_km({"display": "8.849 km", "n": 3}, {"8.85"}) == {"display": "8.85 km", "n": 3}
    assert DY._round_km("8.849 km", {"9"}) == "8.849 km"
    print("metres and km ok")


def test_small_slips_never_lose_a_topic():
    """EV run 50251059807: 54 words, a wordy badge and the '1' of a checked ratio lost the whole topic"""
    facts = [{"claim": "Olympus Mons is about 2.5 times the height of Mount Everest.", "subject": "Olympus Mons", "source_name": "W",
              "source_url": "u"}]
    v = {"type": "compare", "a": {"label": "Everest", "display": "1", "value": 1}, "b": {"label": "Olympus Mons", "display": "2.5", "value": 2.5}}
    o = {"title": "t", "hook_title": "How tall is it?", "icons": {"volcano": {"what": "Olympus Mons"}},
         "beats": [{"say": "How tall is this volcano?", "visual": {"type": "hook", "icon": "volcano", "badge": "taller than everything"}},
                   {"say": "Much taller than Everest.", "visual": v}]}
    assert DY.ratio_base(v, facts) == "a"
    assert not [e for e in DY.compare_errors(o, facts) if "no checked fact" in e], DY.compare_errors(o, facts)
    assert DY.ratio_base(v, [{"claim": "The volcano erupted 2.5 million years ago."}]) is None
    assert any("no checked fact" in e for e in DY.compare_errors(o, [{"claim": "It is 2.5 km wide."}]))
    DY.normalise_beats(o, "escapevelocity", facts)
    assert "badge" not in o["beats"][0]["visual"] or len(o["beats"][0]["visual"]["badge"]) <= 12, o["beats"][0]["visual"]
    print("small slips ok")


def test_badge_clear_of_the_animal_and_teasing():
    """HP run 50251074577: '18 min' covered the mole-rat's face and answered the question; a loose outline floated round it"""
    assert EB.teased_badge("18 min", [{"say": "How long can this mole-rat survive?"}, {"say": "x", "visual": {"value": "18 min"}}]) == "?? min"
    assert EB.teased_badge("~90%", [{"say": "How much of it is water?"}, {"say": "About 90% is."}]) == "??%"
    assert EB.teased_badge("3 hearts", [{"say": "Why does it have blue blood?"}, {"say": "It has 3 hearts."}]) is None
    assert EB.teased_badge("30 years", [{"say": "How long can it survive?"}, {"say": "It lasts 18 min."}]) is None
    body = {"t": "ellipse", "fill": "#F490A8", "cx": 100, "cy": 130, "rx": 70, "ry": 40}
    loose = {"t": "path", "fill": "none", "stroke": "#B5466F", "sw": 5, "d": "M28 128 C28 80 180 80 178 126 C182 180 30 180 28 128 Z"}
    ring = {"t": "ellipse", "fill": "none", "stroke": "#FFFFFF", "sw": 4, "cx": 100, "cy": 130, "rx": 95, "ry": 30}   # a planet's ring stays
    assert EB.drop_loose_outline([body, loose, ring]) == [body, ring]
    d = {"id": "t", "channel": "hiddenpowers", "hook_title": "How long without oxygen?", "icons": {"m": {"shapes": [body, loose]}},
         "beats": [{"say": "How long can this mole-rat survive?", "visual": {"type": "hook", "icon": "m", "badge": "18 min"}},
                   {"say": "It survived 18 minutes in the lab test.", "visual": {"type": "icon", "icon": "m", "label": "18 min"}}]}
    L, parts, _ = EB.build_layout(d, EB.channel_cfg("hiddenpowers"), [(0, 50), (50, 140)], 140)
    h = parts[0]
    assert h["box"]["y"] + 170 * h["box"]["w"] / 200 <= h["badge"]["y"], h
    assert d["beats"][0]["visual"]["badge"] == "18 min"      # the fact check still reads the real number
    print("badge clear and teasing ok")


def test_round6_honest_lines():
    o = {"beats": [{"say": "How does this beetle fire?", "visual": {"type": "hook", "icon": "beetle"}},
                   {"say": "Most people guess a stadium's worth.", "visual": {"type": "people", "left": "talk", "right": "listen", "label": "x"}},
                   {"say": "Two stored chemicals meet and react.", "visual": {"type": "people", "left": "handshake", "right": "handshake", "label": "Two chemicals meet"}},
                   {"say": "It is 2.5 times Everest.", "visual": {"type": "compare", "label": "height above sea level",
                    "a": {"label": "Everest"}, "b": {"label": "Olympus Mons"}}},
                   {"say": "It is tall.", "visual": {"type": "compare", "label": "height above sea level",
                    "a": {"label": "Everest"}, "b": {"label": "K2"}}}]}
    DY.honest_lines(o, "hiddenpowers")
    b = o["beats"]
    assert b[1]["say"] == "You might guess a stadium's worth." and b[1]["visual"]["type"] == "icon", b[1]
    assert b[2]["visual"] == {"type": "icon", "icon": "beetle", "label": "Two chemicals meet"}, b[2]
    assert b[3]["visual"]["label"] == "height" and b[4]["visual"]["label"] == "height above sea level", b[3:]
    B = sys.modules[DY.EB.__name__] if DY.EB.__name__ in sys.modules else DY.EB
    later = [{"say": "x", "visual": {"type": "bignum", "value": "2.5 times"}}]
    assert B.teased_badge("2.5 times", [{"say": "How far does it rise?"}] + later) is None
    assert B.teased_badge("18 min", [{"say": "How long can it survive?"}, {"say": "18 min."}]) == "?? min"


def test_round6_undrawable_subject_gives_way():
    """the first topic's subject cannot be drawn -> the next topic is used; with no other topic it gets a second round of tries, then stops: no Short opens on text alone"""
    import tempfile
    from types import SimpleNamespace as NS
    names = ("Client", "brief", "pick_topics", "facts_for", "write_beats", "checked_icon", "LAB", "publisher")
    saved = {n: getattr(DY, n) for n in names}

    class Stop(Exception):
        pass
    for picks, want in ((["beetle", "owl"], "owl"), (["beetle"], "beetle")):
        try:
            seen = []
            DY.LAB = Path(tempfile.mkdtemp())
            DY.Client = lambda *a, **k: None
            DY.brief = lambda key: ({}, "")
            DY.pick_topics = lambda *a: [{"topic": x, "format": "any"} for x in picks]
            DY.facts_for = lambda cli, key, text, topic, *a: ([{"claim": topic["topic"], "source_url": "u", "source_name": "s"}], None)
            DY.write_beats = lambda cli, key, cfg, text, topic, *a: {"icons": {topic["topic"]: {"what": "w"}}, "beats": [
                {"say": "q?", "visual": {"type": "hook", "icon": topic["topic"]}}]}
            DY.checked_icon = lambda cli, name, *a, **k: seen.append(name) or (None if name == "beetle" else {"shapes": []})

            def stop(u):
                raise Stop
            DY.publisher = stop
            try:
                DY.run(NS(channel="hiddenpowers", id="t", topic=None, max_usd=1))
            except Stop:
                assert want == "owl"
            except DY.StepFailed as e:
                assert want == "beetle" and "open on text" in str(e) and len(seen) == 2, (e, seen)
            assert seen[-1] == want, (picks, seen)
        finally:
            for n, v in saved.items():
                setattr(DY, n, v)


def test_round8_holds_and_scenes():
    ic = lambda **k: {"type": "icon", "icon": "x", **k}  # noqa: E731
    beats = [{"say": "a", "visual": {"type": "hook", "icon": "x"}}, {"say": "b", "visual": ic()},
             {"say": "c", "visual": {"type": "bignum"}}, {"say": "d", "visual": {"type": "takeaway"}}]
    assert EB.hold_errors(beats, [2.4, 5.1, 3.8, 4.0]) == []          # r7 hiddenpowers, whereitallbegan
    assert EB.hold_errors(beats, [2.4, 5.6, 3.8, 4.0]) and EB.hold_errors(beats, [2.4, 5.0, 4.6, 4.0])
    beats[1]["visual"] = ic(namecard="X")
    assert EB.hold_errors(beats, [2.4, 3.4, 2.8, 4.0])                # a name card has no close-up
    beats[1]["visual"] = ic()
    fr = [(0, 72), (72, 220), (220, 300), (300, 420)]
    assert EB.punch_frames(beats, fr) == {1: 146}
    two = [beats[0], beats[1], {"say": "c", "visual": ic(variant=1)}, beats[3]]
    assert EB.punch_frames(two, fr) == {1: 186, 2: 186}                # both halves share one cut
    sc = {"beats": [{"say": "Her hands are full?", "visual": {"type": "scene", "scene": "parent", "phase": "bad"}}]}
    assert not EB.hook_timing_errors({"speech_start_s": 0.05, "beat_seconds": [2.2]}, sc)
    o = {"icons": {"orb": {}, "ice": {}}, "beats": [
        {"say": "How long can it go?", "visual": {"type": "hook", "icon": "orb"}},
        {"say": "You might guess a year. It relays signals for us.", "visual": {"type": "people", "left": "talk", "right": "talk", "label": "signals relayed"}},
        {"say": "An engineer patented it.", "visual": {"type": "people", "left": "walk", "right": "stand", "label": ""}},
        {"say": "Patent.", "visual": {"type": "bignum", "value": "0,768,495", "label": "x"}}]}
    DY.honest_lines(o, "escapevelocity")
    assert o["beats"][1]["visual"] == {"type": "icon", "icon": "ice", "label": "signals relayed"}, o["beats"][1]
    assert o["beats"][2]["visual"]["type"] == "people" and o["beats"][3]["visual"]["value"] == "768,495"


class ScriptCli:
    """json_step answers from queues; records the prompts."""
    def __init__(self, **q):
        self.q, self.prompts = q, []

    def json_step(self, step, prompt, schema, **k):
        self.prompts.append((step, prompt))
        if step not in self.q:
            raise DY.StepFailed(step)
        return self.q[step].pop(0)


def test_round9_answers_dates_and_manners():
    import manners as MN
    good = {"asks_for": "energy", "answer_said": "304 calories", "same_thing": True, "why": "ok"}
    bad = {"asks_for": "energy in honey", "answer_said": "a glycemic index of 31 to 78", "same_thing": False, "why": "index is not energy"}
    b = {"hook_title": "Energy in this honey?", "title": "How much energy is in honey? x", "beats": [{"say": "It ranges from 31 to 78."}]}
    assert DY.broken_promise(ScriptCli(promise=[good]), b) is None
    assert "energy in honey" in DY.broken_promise(ScriptCli(promise=[bad]), b)
    assert DY.broken_promise(ScriptCli(promise=[{**good, "answer_said": " "}]), b)
    assert DY.broken_promise(ScriptCli(), b) is None   # the checker being down never costs a topic
    saved = {n: getattr(DY, n) for n in ("best_hook", "beats_retry", "step_fb", "normalise_beats", "beats_check", "lessons_for")}
    try:
        DY.best_hook = lambda *a: {"question": "PICKED?", "badge": "78 GI", "hook_title": "PICKED", "fact": 1}
        seen = []
        DY.beats_retry = lambda cli, p, check, **k: seen.append(p) or b
        DY.normalise_beats = lambda o, *a: o
        DY.beats_check = lambda *a: None
        DY.lessons_for = lambda key: ""
        cfg = {"style": {"accent": [1, 2, 3]}}
        args = ("hiddenpowers", cfg, "t", {"topic": "honey", "format": "x"}, [{"claim": "c", "source_name": "s"}], None, False)
        res = {}
        assert DY.write_beats(ScriptCli(promise=[bad, good]), *args, res) is b
        assert len(seen) == 2 and "PICKED" in seen[0] and "PICKED" not in seen[1] and "index is not energy" in seen[1] and len(res["promise"]) == 1
        try:
            DY.write_beats(ScriptCli(promise=[bad] * 6), *args, {})
            raise AssertionError("a script that never answers its question must give way to the next topic")
        except DY.StepFailed as e:
            assert "never answers" in str(e)
    finally:
        for n, v in saved.items():
            setattr(DY, n, v)
    for t in ("used since 1886", "in the 3rd century BC", "by the nineteenth century", "about 250 BCE", "AD 79", "the 1920s", "5,000 years ago"):
        assert DY.DATE_RE.search(t), t
    for t in ("a Hebrew word", "the first second counts", "it weighs 1,250 kg", "3 times"):
        assert not DY.DATE_RE.search(t), t
    f = [{"claim": f"Amen is a Hebrew word {i}."} for i in range(3)]
    assert not DY._dated(f) and DY._dated(f + [{"claim": "It entered English before the 12th century."}])
    for em in ("\U0001F931", "\U0001F37A"):
        assert any(e.startswith("emoji") for e in MN.line_errors({"emoji": em})), em
    assert {t["variant"] for t in MN.topics() if t["scene"] == "parent"} == {"mother", "father"}


def test_round9_overclaims():
    f = [{"claim": "The fragments hit at a speed of approximately 60 km/s.", "quote": ""}, {"claim": "It was found on March 24, 1993.", "quote": ""}]
    o = lambda say, text="60 km/s": {"beats": [{"say": say, "visual": {"type": "bignum", "value": "60 km/s", "label": "Impact speed"}}]}   # noqa: E731
    assert len(DY.overclaim_errors(o("Every fragment hit at 60 kilometres per second."), f)) == 2
    assert DY.overclaim_errors(o("They hit at about 60 kilometres per second."), f) == []
    assert DY.overclaim_errors(o("About 60. Would you watch every one?"), f) == []
    assert DY.overclaim_errors(o("They hit at 60."), [{"claim": "Each piece hit at 60 km/s."}]) == []
    assert DY.overclaim_errors(o("It always hits at 60."), [{"claim": "Each piece hit at 60 km/s."}]) == []


def test_round11_word_numbers_and_the_asked_count():
    facts = [{"claim": "As of 2010 the ISS cost US$150 billion.", "quote": "", "subject": "ISS"}]
    beats = [{"say": "How many sunrises does the ISS see each day?", "visual": {"type": "hook", "icon": "x"}},
             {"say": "Sixteen sunrises every day.", "visual": {"type": "bignum", "value": "Sixteen", "label": "sunrises"}},
             {"say": "Cost: 150 billion dollars.", "visual": {"type": "bignum", "value": "$150 bn"}}]
    assert any("Sixteen" in e for e in DY.word_number_errors({"beats": beats}, facts))
    ok = facts + [{"claim": "The crew sees 16 sunrises a day.", "quote": "", "subject": "ISS"}]
    assert not DY.word_number_errors({"beats": beats}, ok)
    assert DY._word_numbers("twenty-five and one or two") == {"25": "twenty-five"}
    assert DY._word_numbers("six hundred trees, seventy million people, ten times bigger") == {"600": "six", "70": "seventy"}
    assert DY.EB.teased_badge("$150 bn", beats) is None
    digits = beats[:1] + [{"say": "It sees 16 sunrises.", "visual": {"value": "16"}}]
    assert DY.EB.teased_badge("16 sunrises", digits) == "?? sunrises"
    print("word numbers and asked count ok")


def test_round12_every_line_against_its_source():
    page = ("Intro line about tunnels in general.\n==== Iran ====\nThe tunnel of Gonabad is 2,700 years old.\n==== Egypt ====\n"
            "The Kharga Oasis has been extensively studied. The width is approximately 60 cm, but the height ranges from 5 to 9 m.")
    c = DY.FG.context("The width is approximately 60 cm, but the height ranges from 5 to 9 m.", page)
    assert c.startswith("Egypt:") and "Kharga" in c and "Gonabad" not in c, c
    assert DY.FG.context("short", page) == ""
    b = {"beats": [{"say": "It is 60 cm wide.", "visual": {"type": "icon", "icon": "t", "label": "in Iran"}}, {"say": "Why?", "visual": {}}]}
    f = [{"claim": "The width is 60 cm.", "quote": "The width is approximately 60 cm.", "context": c, "source_url": "u", "source_name": "s"}]
    wrong = [{"n": 1, "supported": False, "source": "", "why": "The source says Egypt, not Iran."},
             {"n": 2, "supported": True, "source": "", "why": ""}, {"n": 9, "supported": False, "source": "", "why": "x"}]
    cli = ScriptCli(support=[{"items": wrong}, {"items": wrong[1:2]}])
    got = DY.unsupported(cli, b, f)
    assert "Egypt" in got and "beat 9" not in got and "Kharga" in cli.prompts[0][1] and "in Iran" in cli.prompts[0][1], got
    sun = {"topic": "The Sun loses 4 million tonnes of mass every second (NASA)"}
    left = [{"claim": "In 2018, NASA launched the Parker Solar Probe to study the Sun up close."},
            {"claim": "In 2012, the IAU redefined the astronomical unit, exactly 149597870700 m."}]
    assert DY.lost_point(sun, left)
    assert not DY.lost_point(sun, left + [{"claim": "The Sun converts 4.26 million tonnes of matter into energy each second."}])
    assert DY.lost_point({"topic": "ISS crew sees 16 sunrises every day (NASA, as of 2024)"}, [{"claim": "As of 2010, the cost of the ISS was US$150 billion."}])
    assert not DY.lost_point({"topic": "Mars Odyssey: 24 years of mapping Mars"}, [{"claim": "2001 Mars Odyssey has been mapping Mars."}])
    assert not DY.lost_point({"topic": "The telephone, 1876"}, left)
    day = {"topic": "Hours of daylight in London on the winter solstice"}
    assert DY.lost_point(day, [{"claim": "At the equator, day length is about 12 hours all year round."}, {"claim": "London is in England."}])
    assert not DY.lost_point(day, [{"claim": "On the winter solstice London gets 7 hours and 50 minutes of daylight."}])
    assert not DY.lost_point(day, [{"claim": "London sees just under eight hours of daylight in December."}])
    clue = {"topic": "The word 'clue' — from a ball of thread in Greek myth"}
    assert DY.lost_point(clue, [{"claim": "Ariadne gave Theseus a ball of thread."}])
    assert not DY.lost_point(clue, [{"claim": "The word clue comes from clew, a ball of thread."}])
    assert DY.topic_word({"topic": "The word ‘amen’ in three faiths"}) == "amen" and not DY.topic_word({"topic": "Newton's word and deed"})
    assert DY.says_word("clue", "So 'clue' meant thread.") and not DY.says_word("clue", "clueless")
    dust = {"topic": "Sahara dust fertilizes the Amazon every year"}
    air = {"claim": "Considering only the conservation of angular momentum, a parcel of air at rest along the equator would accelerate to 134 m/s (480 km/h) by the time it reached 30° latitude."}
    assert DY.lost_point(dust, [{"claim": "The Sahara covers an area of 9,200,000 square kilometres."}, air])
    assert not DY.lost_point(dust, [{"claim": "About 27.7 million tons of Saharan dust land on the Amazon each year."}, air])
    assert not DY.lost_point({"topic": "How a snowblower throws snow so far"}, [{"claim": "A snowblower's impeller throws snow out of a chute."}])
    assert DY.theory_errors([{"say": "By 30 degrees latitude it reaches 134 m/s."}], [air])
    assert DY.theory_errors([{"say": "That is 480 km/h."}], [air])
    assert not DY.theory_errors([{"say": "In theory it would hit 134 m/s."}, {"say": "It rises 15 kilometres."}], [air])
    assert not DY.theory_errors([{"say": "The jet blows at 134 m/s."}], [air, {"claim": "The jet stream was measured at 134 m/s."}])
    bennu = [{"claim": "Third-grade student Michael Puzio proposed the name Bennu in reference to the Egyptian mythological bird Bennu."}]
    assert not DY.legend_errors({"beats": [{"say": "A third-grade student named it Bennu."}]}, bennu)
    assert DY.legend_errors({"beats": [{"say": "Ariadne gave Theseus a ball of thread."}]}, [{"claim": "In Greek mythology, Ariadne gave Theseus a ball of thread."}])
    _s, _f = DY.wiki_search, DY.fetch_text
    DY.wiki_search = lambda q, n=3, timeout=12: ["https://en.wikipedia.org/wiki/Trade_winds", "https://en.wikipedia.org/wiki/Fish"]
    DY.fetch_text = lambda u: {"https://en.wikipedia.org/wiki/Trade_winds": "African dust from the Sahara reaches the Amazon basin. It is dry.",
                               "https://en.wikipedia.org/wiki/Fish": "Fish swim.", "https://en.wiktionary.org/wiki/clue": "Variant of clew, a ball of thread."}.get(u)
    try:
        assert list(DY.more_pages(dust_topic := {"topic": "Sahara dust fertilizes the Amazon every year"}, [], {})) == ["https://en.wikipedia.org/wiki/Trade_winds"]
        assert not DY.more_pages(dust_topic, [], {"https://en.wikipedia.org/wiki/Trade_winds": "x"})
        assert list(DY.more_pages(clue, [], {}))[0] == "https://en.wiktionary.org/wiki/clue"
    finally:
        DY.wiki_search, DY.fetch_text = _s, _f
    assert DY.publisher("https://en.wiktionary.org/wiki/clue") == "Wiktionary"
    import io, urllib.error
    calls, slept, _u, _sl = [], [], DY.urllib.request.urlopen, DY.time.sleep
    def busy(req, timeout=0):
        calls.append(req.full_url)
        if len(calls) == 1:
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {"retry-after": "9"}, None)
        return io.BytesIO(b'{"query": {"search": [{"title": "Laika"}]}}')
    DY.urllib.request.urlopen, DY.time.sleep = busy, slept.append
    try:
        assert DY.wiki_search("laika dog") == ["https://en.wikipedia.org/wiki/Laika"] and slept == [10], slept
    finally:
        DY.urllib.request.urlopen, DY.time.sleep = _u, _sl
    assert not DY.lost_point({"topic": "Days of the week named after gods"}, [{"claim": "Thursday is named after Thor."}])

    fs = [{"claim": "Philae bounced.", "quote": "It bounced when its anchoring harpoons failed to deploy.", "subject": "Philae"}]
    card = lambda t: {"beats": [{"say": "Philae.", "visual": {"type": "quote", "text": t, "ref": "Wikipedia"}}]}   # noqa: E731
    assert any("copied exactly" in e for e in DY.overclaim_errors(card("Harpoons failed to deploy; the lander bounced twice."), fs))
    assert not DY.overclaim_errors(card("its anchoring harpoons failed to deploy"), fs)
    lf = [{"claim": "According to legend, Spencer stood at a radar set when the candy bar in his pocket melted.", "quote": ""},
          {"claim": "The 1947 Radarange weighed 340 kilograms.", "quote": ""}]
    mw = lambda t: {"beats": [{"say": t, "visual": {"type": "icon", "icon": "c", "label": "x"}}]}   # noqa: E731
    assert DY.legend_errors(mw("It begins with a candy bar melted beside a radar set."), lf)
    assert not DY.legend_errors(mw("Legend says a candy bar melted beside a radar set."), lf)
    assert not DY.legend_errors(mw("It weighed 340 kilograms."), lf)
    q = [{"say": "x", "visual": {"type": "quote", "text": "a b", "ref": "r"}}]
    assert not DY.EB.hold_errors(q, [4.1]) and DY.EB.hold_errors(q, [4.9])
    assert DY.unsupported(cli, b, f) is None and DY.unsupported(ScriptCli(), b, f) is None
    print("every line against its source ok")


def test_one_bad_line_is_cut():
    o = {"beats": [{"say": str(n)} for n in range(1, 8)]}
    ok = lambda d: []
    says = lambda d: "".join(b["say"] for b in d["beats"])
    assert says(DY.cut_lines(o, "line 6 (unrelated): Replace it; use velours", ok)) == "123457" and len(o["beats"]) == 7
    assert says(DY.cut_lines(o, "beat 4 ('a'): no; beat 5 ('b'): no", ok)) == "12367"
    for c in ("line 7 (repeat): x", "line 2 (unclear): x", "the question 'a' has the answer 'b'; line 4 (repeat): x", "", None,
              "line 3 (repeat): x; line 4 (repeat): x; line 5 (repeat): x"):
        assert DY.cut_lines(o, c, ok) is None, c
    assert DY.cut_lines(o, "line 6 (unrelated): x", lambda d: ["too short"]) is None
    print("one bad middle line is cut ok")


def test_no_made_up_start():
    o = {"beats": [{"say": "x", "visual": {"type": "timeline", "points": [{"year": "1941", "label": "De Mestral's idea"}, {"year": "1969", "label": "Apollo missions begin"}]}}]}
    f = [{"claim": "In 1969-1972, the fasteners were used on the suits during all Apollo missions.", "quote": ""}]
    DY.no_made_up_start(o, [{"claim": "Work began in 1969."}])
    assert o["beats"][0]["visual"]["points"][1]["label"] == "Apollo missions begin"
    DY.no_made_up_start(o, f)
    assert [p["label"] for p in o["beats"][0]["visual"]["points"]] == ["De Mestral's idea", "Apollo missions"]


def test_not_perfect():
    mk = lambda: {"beats": [{"say": "It was perfectly round.", "visual": {"type": "icon", "label": "A city built as a perfect circle"}}]}  # noqa: E731
    o = mk()
    DY.not_perfect(o, [{"claim": "The Round City was built as a circle."}])
    assert o["beats"][0] == {"say": "It was round.", "visual": {"type": "icon", "label": "A city built as a circle"}}
    o = mk()
    DY.not_perfect(o, [{"claim": "The city was a perfect circle."}])
    assert o == mk()


def test_lock_card_and_badge():
    f = [{"claim": "If the wrong key is used, the pins remain misaligned, preventing the plug from turning."}]
    mk = lambda c, s="MYTH": {"beats": [{"say": "q?", "visual": {"type": "hook", "badge": "~22 million"}}, {"say": "x", "visual": {"type": "verdict", "stamp": s, "claim": c}},  # noqa: E731
                              {"say": "Which is yours?", "visual": {"type": "takeaway", "text": "Wrong key, plug stuck. That is the whole secret."}}]}
    o = mk("Wrong key: pins misaligned so plug cannot turn")
    DY.true_is_no_myth(o, f)
    assert o["beats"][1]["visual"]["stamp"] == "FACT"
    o = mk("The Great Wall is visible from space")
    DY.true_is_no_myth(o, [{"claim": "The Great Wall is not visible from space with the naked eye."}])
    assert o["beats"][1]["visual"]["stamp"] == "MYTH"
    DY.badge_is_told(o)
    assert "badge" not in o["beats"][0]["visual"]
    o["beats"][0]["visual"]["badge"] = "243 days"
    o["beats"][1]["say"] = "One rotation takes 243."
    DY.badge_is_told(o)
    assert o["beats"][0]["visual"]["badge"] == "243 days"
    o["beats"][0]["visual"]["badge"] = "243 its"
    DY.badge_is_told(o)
    assert "badge" not in o["beats"][0]["visual"]
    DY.clean_takeaway(o)
    assert o["beats"][-1]["visual"]["text"] == "Wrong key, plug stuck."
    o["beats"][-1]["visual"]["text"] = "Gut walls may shape bricks. Could you?"
    DY.clean_takeaway(o)
    assert o["beats"][-1]["visual"]["text"] == "Gut walls may shape bricks."


def test_no_figure_twice():
    two = "Salt water is 97.5 percent, fresh water just 2.5. Of 1.39 billion cubic kilometres, fresh water holds just 2.5 percent."
    one = "Salt water is 97.5 percent, fresh water just 2.5."
    c = {"type": "compare"}
    o = {"beats": [{"say": "q?", "visual": {"type": "hook"}}, {"say": two, "visual": dict(c)}, {"say": "It was 40 percent. Now it is 60 percent.", "visual": dict(c)}, {"say": "end", "visual": {}}]}
    DY.no_figure_twice(o)
    assert [b["say"] for b in o["beats"]] == ["q?", one, "It was 40 percent. Now it is 60 percent.", "end"]


def test_round13_first_time_viewer():
    b = {"hook_title": "Chasing an asteroid", "title": "How long did this probe chase its asteroid?", "beats": [
        {"say": "How long did this probe chase its asteroid?", "visual": {"type": "hook", "icon": "probe"}},
        {"say": "Cold air sinks.", "visual": {"type": "people", "left": "stand", "right": "stand", "label": "Cold air"}}]}
    f = [{"claim": "It launched in December 2014 and arrived in June 2018."}]
    ok = {"question": "how long", "true_answer": "3.5 years", "script_answer": "3.5 years", "answers_it": True, "problems": []}
    bad = {**ok, "script_answer": "six years", "answers_it": False, "problems": [
        {"n": 2, "kind": "picture", "blocking": True, "fix": "Show the ice house."}, {"n": 1, "kind": "style", "blocking": False, "fix": "x"}]}
    cli = ScriptCli(review=[bad, ok])
    got = DY.review(cli, b, f)
    assert "3.5 years" in got and "Show the ice house" in got and "style" not in got and "two stick people" in cli.prompts[0][1], got
    assert DY.review(cli, b, f) is None and DY.review(ScriptCli(), b, f) is None
    fs = [{"claim": "Most mammals withstand 12-14% dehydration; camels 25%.", "quote": ""}]
    o = {"hook_title": "Camel?", "beats": [{"say": "Why?", "visual": {"type": "hook", "icon": "c"}}, {"say": "x", "visual": {
        "type": "compare", "unit": "%", "a": {"label": "m", "value": 12, "display": "12%"}, "b": {"label": "c", "value": 25, "display": "25%"}}}]}
    v = DY.normalise_beats(o, "hiddenpowers", fs, None)["beats"][1]["visual"]
    assert v["a"]["display"] == "12–14%" and v["b"]["display"] == "25%", v
    lab = {"beats": [{"say": "The water sits in the blood.", "visual": {"type": "icon", "icon": "c", "label": "2.15 m tall"}}]}
    assert any("does not say" in e for e in DY.overclaim_errors(lab, [{"claim": "x", "quote": ""}]))
    print("first-time viewer ok")


def test_round14_questions_the_facts_answer():
    h = DY.tidy_hook({"question": "How does this gecko stick without any glue?", "hook_title": "How does this gecko stick without any glue?", "badge": "60%"})
    assert h["hook_title"] == "How does gecko stick without glue?" and h["badge"] == "60%", h
    h = DY.tidy_hook({"question": "How does light stay inside this glass cable?", "hook_title": "How does light stay inside?", "badge": "lower index"})
    assert h["badge"] == "" and h["hook_title"] == "How does light stay inside?", h
    f = [{"claim": "The gauge was ordered in AD 861.", "source_name": "W", "source_url": "u"}]
    hooks = {"hooks": [{"question": "How did Cairo measure the Nile flood?", "hook_title": "How did Cairo measure the Nile?", "fact": 1, "badge": ""}]}
    no = {"items": [{"n": 1, "answer": "Ordered in 861.", "complete": False, "central": True, "missing": "how the gauge works"}]}
    res, cli = {}, FakeCli([hooks, no, hooks, no])
    try:
        DY.best_hook(cli, "islamheritage", {"topic": "Nilometer"}, f, res)
        raise AssertionError("a question without an answer must drop the topic")
    except DY.StepFailed as e:
        assert "how the gauge works" in str(e)
        assert "how the gauge works" in e.need, e.need
    assert cli.steps == ["hooks", "hookfit"] * 2 and len(res["hook_unanswered"]) == 2
    d = {"channel": "islamheritage", "id": "t", "icons": {}, "hook_title": "x?", "beats": [{"say": "x?", "visual": {"type": "hook", "icon": "c"}}, {"say": "A first one.", "visual": {
        "type": "compare", "unit": "nilometer on Roda Island", "a": {"label": "First", "value": 715, "display": "715"},
        "b": {"label": "This", "value": 861, "display": "861"}}}]}
    assert any("look like years" in e for e in EB.layout_errors(d))
    d["beats"][1]["visual"]["unit"] = "steps"
    assert not any("look like years" in e for e in EB.layout_errors(d))
    print("questions the facts answer ok")


def test_round13_only_changing_figures_need_a_year():
    for t in ("Venus takes 243 Earth days to turn once.", "The temple grounds cover 162.6 hectares.",
              "It holds about 2.3 million stone blocks.", "In the north the winter solstice falls on December 21 or 22.",
              "Day length there drops to less than five hours between 2 December and 10 January.", "The trench is 10,935 m deep.", "The Arctic Circle lies at 66°33′ N.",
              "The oceans cover roughly 70.8% of the area of Earth.", "The ratio of salt water to fresh water on Earth is around 50:1.",
              "The total volume of water in rivers is estimated at 2,120 km3.", "About 68.7 percent of Earth's fresh water is held in glaciers and ice caps.",
              "The vast bulk of the water on Earth is salt water, with an average salinity of 35‰."):
        assert not DY.needs_year(t), t
    for t in ("Delhi has 33 million people.", "A loaf costs $2.", "Norway gets 88% of its power from water.", "It is the tallest, at 828 m.",
              "France produces 6 tonnes a year.", "There are 25 thousand of them.",
              "On December 21 the city had 30,000 visitors.",
              "Japan 1,611 and UK 1,524 hours.", "China made 900 million tonnes of steel.",
              "Farming uses 70% of the fresh water on Earth.", "Earth's glaciers lose 267 billion tonnes of ice a year.", "About 26% of people on Earth lack safe drinking water."):
        assert DY.needs_year(t), t
    f = [{"claim": "Venus turns once in 243 Earth days."}, {"claim": "Earth turns once in 24 hours."}, {"claim": "Delhi has 33 million people."}]
    assert DY.undated(f) == [f[2]["claim"]]
    v = {"a": {"display": "243", "value": 243}, "b": {"display": "24", "value": 24}}
    assert not DY.side_needs_year(v, f) and DY.side_needs_year({**v, "b": {"display": "33 m", "value": 33}}, f)
    assert DY.side_needs_year({**v, "b": {"display": "77"}}, f)
    print("only changing figures need a year ok")


def test_round10_names_quotes_and_page_facts():
    f = [{"claim": "The Milky Way contains between 100 and 400 billion stars.", "quote": "", "subject": "Milky Way"}]
    b = {"beats": [{"say": "How many planets does this galaxy hold?", "visual": {"type": "hook"}}]}
    assert any("out loud" in e for e in DY.overclaim_errors(b, f))
    b["beats"].append({"say": "The Milky Way has billions.", "visual": {"type": "quote", "text": " ".join(["word"] * 20)}})
    errs = DY.overclaim_errors(b, f)
    assert not any("out loud" in e for e in errs) and any("14 words" in e for e in errs)
    page = ("Honey is a sweet food made by bees from nectar of flowers. In 2020, global production of honey was 1.8 million tonnes. "
            "The weather was mild. Nectar holds up to 80% water and bees dry it to about 18% water in honey.")
    got = DY.page_facts({"topic": "How bees turn nectar into honey"}, {"https://x": page})
    assert "18% water" in got and "1.8 million" in got and "weather" not in got and "https://x" in got


def test_no_tiny_beats():
    mk = lambda *l: [{"say": x, "visual": {"type": "icon"}} for x in l]
    b = mk("How does this machine throw snow so far?", "One fast fan is not the answer.", "The spinning auger pulls snow in.",
           "It feeds the impeller.", "The impeller directs it out the chute.", "Which one works harder?")
    DY.no_tiny_beats(b)
    assert b[-1]["say"] == "Now you tell me: which one works harder?" and len(b) == 5
    assert all(len(x["say"].split()) >= 5 for x in b[1:]) and "It feeds the impeller." in " ".join(x["say"] for x in b)
    c = mk("How does it work so well?", "You might guess it is the fan.", "It is not the fan.", "Would you try it yourself today?")
    before = [x["say"] for x in c]
    DY.no_tiny_beats(c)
    assert [x["say"] for x in c] == before


def test_human_voice_pause_is_real_silence():
    import numpy as np
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kit"))
    import voice_human as vh
    tone = lambda x: (np.sin(np.arange(int(x * vh.TTS_RATE)) * .05) * .3).astype("float32")
    hush = lambda x: np.zeros(int(x * vh.TTS_RATE), "float32")
    gap = lambda a, e, s, n: (lambda w: w[1]["start"] - w[0]["end"])(
        vh._real_gaps(a, [{"text": "a", "start": 0, "end": e}, {"text": "b", "start": s, "end": n}]))
    assert abs(gap(np.concatenate([tone(1), hush(.3), tone(1)]), .75, 1.4, 2.3) - .3) < .03   # edges 0.65 s apart, 0.3 s silent
    assert gap(np.concatenate([tone(1), hush(.9), tone(1)]), .9, 1.9, 2.9) > .85              # a long pause still fails
    assert gap(tone(2), .8, 1.3, 2) == 0


def test_broken_sentence_and_named_subject():
    say = lambda s: [{"say": s}]
    assert DY.broken_errors(say("Near 100 °C, vaporizing about a fifth of it. Could you dodge it?"))
    assert DY.broken_errors(say("It is hot. 1,200 kilometres, crossing three countries."))
    for ok in ("121.6 grams of Bennu, home. Would you touch it?", "In 1969, landing on the Moon took four days.", "Near 100 °C, a fifth of it vaporizes.",
               "At the equator, days stay about 12 hours.", "It reaches 100 degrees, turning a fifth into steam.", "On 20 October 2020, it touched down."):
        assert not DY.broken_errors(say(ok)), ok
    assert DY.broken_errors(say("It sees far. How many will it see?"))
    for ok in ("How many galaxies will it see?", "How much does it weigh?", "How many can you name?", "How much would you pay?"):
        assert not DY.broken_errors(say(ok)), ok
    d = {"channel": "hiddenpowers", "title": "What illusion hides here? #animalfacts", "beats": []}
    DY.fit_tag(d)
    assert d["title"].endswith("#illusion")
    d = {"channel": "hiddenpowers", "title": "How hot is this beetle's spray? #animalfacts", "beats": [{"say": "It boils."}]}
    DY.fit_tag(d)
    assert d["title"].endswith("#animalfacts")
    def short(icon, later):
        return {"icons": {"steam": {"what": "hot spray mixture"}, "beetle": {"what": "a bombardier beetle"}},
                "beats": [{"say": "How hot does this beetle's spray get?", "visual": {"type": "hook", "icon": icon}}] +
                         [{"say": "x", "visual": {"type": "icon", "icon": n}} for n in later]}
    for icon, later, want in (("steam", ["beetle", "steam"], "beetle"), ("steam", ["beetle"], "steam"), ("beetle", ["steam"], "beetle")):
        d = short(icon, later)
        DY.show_named_subject(d)
        assert d["beats"][0]["visual"]["icon"] == want, (icon, later)


if __name__ == "__main__":
    for _n, _t in list(globals().items()):
        if _n.startswith("test_"):
            _t()
    print("hook sprint tests ok")
