"""Zero-reject regression tests (2026-12-17): every failure a human or the judge caught after a render, replayed through
the deterministic checks that now run before the render. No network, no model calls, no render."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import importlib.util  # noqa: E402

import factgate as FG  # noqa: E402

spec = importlib.util.spec_from_file_location("explain_build", HERE / "build.py")
EB = importlib.util.module_from_spec(spec)
spec.loader.exec_module(EB)
dspec = importlib.util.spec_from_file_location("explain_daily", HERE / "daily.py")
DY = importlib.util.module_from_spec(dspec)
dspec.loader.exec_module(DY)

# ------------------------------------------------------------------ fixture source texts (short copies of the real pages)
NICK = ("Saint Nicholas of Myra (traditionally 15 March 270 - 6 December 343) was an early Christian bishop of Greek descent "
        "from the maritime city of Patara in Anatolia during the time of the Roman Empire.[1] He died in Myra, in Lycia, "
        "in 343. In 1087, part of the relics were furtively translated to Bari, in Apulia, Italy; for this reason, he is "
        "also known as Nicholas of Bari.[5] His remains are kept in the Basilica di San Nicola.")
POEM = ("\"A Visit from St. Nicholas\", more commonly known as \"The Night Before Christmas\", is a poem first published "
        "anonymously under the title \"Account of a Visit from St. Nicholas\" in 1823 and later attributed to Clement Clarke "
        "Moore. The poem is largely responsible for some of the conceptions of Santa Claus, including his physical appearance, "
        "the night of his visit, his mode of transportation, the number and names of his reindeer. In the poem St. Nicholas "
        "is described as a jolly old elf with a round belly, dressed all in fur, from his head to his foot.")
NAST = ("Thomas Nast (1840 - 1902) was a German-born American caricaturist. Nast drew Santa Claus for Harper's Weekly from "
        "1863 until 1886. His first Santa appeared in the January 3, 1863 issue.")
STAR = ("Starlink is a satellite internet constellation operated by Starlink Services, LLC. As of 2024 it consists of over "
        "6,000 mass-produced small satellites in low Earth orbit. In January 2024, SpaceX demonstrated the first text "
        "messages sent between ordinary mobile phones through its Direct to Cell satellites using T-Mobile's network.")
AST = ("In April 2023, AST SpaceMobile made the first space-based voice call using an unmodified smartphone, through its "
       "BlueWalker 3 test satellite. BlueWalker 3 has a phased array antenna of about 693 square feet (64 m2).")
SUN = "The Sun's diameter is about 1.39 million kilometres (864,000 miles), or 109 times that of Earth."
CHROM = ("Chromatophores are cells that produce colour. In cephalopods such as octopus, each chromatophore is an elastic "
         "sac of pigment, and these sacs can be expanded or contracted within about a second.")


def kept(claim, page):
    page = FG.clean_page(page)
    q = FG.find_quote(claim, page, 2026)
    return bool(q) and not FG.gate(claim, q, page, 2026)


# 1. human-caught fact errors: each wrong claim finds no quote that carries it; the right version passes
assert not kept("The 1823 poem 'A Visit from St. Nicholas' gave Santa his red suit.", POEM)          # the poem has no red suit
assert kept("The poem 'A Visit from St. Nicholas' was first published anonymously in 1823.", POEM)
assert not kept("From 1863, cartoonist Thomas Nast drew Santa for Harper's Weekly, shaping the modern image over about "
                "30 years.", NAST)                                                                       # 1863-1886 is 23
assert kept("Thomas Nast drew Santa Claus for Harper's Weekly from 1863 until 1886, for 23 years.", NAST)
assert not kept("The first satellite phone call from a standard cell phone via a Starlink satellite was made in January "
                "2024 using T-Mobile's network.", STAR)                                                  # that was AST, 2023
assert kept("In April 2023, AST SpaceMobile made the first space-based voice call using an unmodified smartphone.", AST)
assert kept("In January 2024, SpaceX sent the first text messages between ordinary phones through Starlink Direct to Cell "
            "satellites.", STAR)
assert not kept("Starlink has 6,000 satellites in low Earth orbit.", STAR)                              # the page says 'over'
assert kept("Starlink has over 6,000 satellites in low Earth orbit.", STAR)
assert kept("The Sun is about 1.4 million km wide.", SUN)
assert not kept("Each chromatophore is a small sac, typically less than 1 millimeter wide.", CHROM)
assert kept("In 1087, part of his relics were moved to Bari, Italy.", NICK)
print("quote gate ok")

# Myra -> Bari: the distance is computed from coordinates (great circle ~1,250 km), never trusted from the model
GEO = {"myra": (36.2597, 29.985), "bari": (41.1171, 16.8719)}
geo = lambda n: GEO.get(n.split(",")[0].strip().lower())  # noqa: E731
why, info = FG.distance_problems("In 1087, sailors carried his remains about 1,000 kilometers from Myra to Bari.", {}, geo)
assert why and 1150 < info["great_circle_km"] < 1350, (why, info)
why, info = FG.distance_problems("The relics travelled about 1,300 km from Myra to Bari.", {}, geo)
assert not why, why
why, _ = FG.distance_problems("They sailed 1,000 km.", {"from_place": "Myra", "to_place": "Bari"}, geo)
assert why
assert FG.multiplier_problems("Its sales more than doubled.", [100, 300])            # 3x is 'tripled', not 'doubled'
assert not FG.multiplier_problems("Its sales tripled.", [100, 300])
print("distance + multiplier ok")

# the fact gate as the engine runs it: a fake 'ground' model that quotes a sentence the claim goes beyond is still dropped
class GroundCli:
    def json_step(self, step, prompt, schema, **k):
        assert step == "ground"
        return {"items": [{"n": 1, "drop": False, "quote": "In the poem St. Nicholas is described as a jolly old elf with a "
                           "round belly, dressed all in fur, from his head to his foot.",
                           "claim": "The 1823 poem dressed Santa in a red suit.", "subject": "Santa"}]}


res = {}
facts = [{"claim": "The 1823 poem gave Santa his red suit.", "source_name": "Wikipedia", "source_url": "u1",
          "_page": FG.clean_page(POEM)},
         {"claim": "Thomas Nast drew Santa Claus for Harper's Weekly from 1863 until 1886.", "source_name": "Wikipedia",
          "source_url": "u2", "_page": FG.clean_page(NAST)},
         {"claim": "In 1087, part of his relics were carried about 1,000 km from Myra to Bari.", "source_name": "Wikipedia",
          "source_url": "u3", "_page": FG.clean_page(NICK), "from_place": "Myra", "to_place": "Bari"}]
k, dr = DY.ground_facts(GroundCli(), {"topic": "Santa"}, facts, res, geo=geo)
# the claim that goes beyond its sentence never survives: the source's own sentence replaces it (12-17 softening)
assert sorted(f["source_url"] for f in k) == ["u1", "u2"], (k, dr)
u1 = next(f for f in k if f["source_url"] == "u1")
assert u1["claim"] == u1["quote"] and "red suit" not in u1["claim"], u1
assert {d["fact"][:10] for d in dr} == {"In 1087, p"}, dr
# a 'copied' sentence with a word or bracket left out snaps to the page's own sentence; an invented one does not
TREE = ("The custom of the Christmas tree developed in early modern Germany (where it is today called Weihnachtsbaum or "
        "Christbaum) with predecessors that can be traced to the 16th and possibly the 15th century, in which devout "
        "Christians brought decorated trees into their homes. The Rockefeller Center tree is traditionally a Norway spruce "
        "69 to 100 feet tall.")
tp = FG.clean_page(TREE)
sq = FG.snap_quote("The Christmas tree developed in early modern Germany with predecessors that can be traced to the 16th "
                   "and possibly the 15th century.", tp)
assert sq.startswith("The custom of the Christmas tree") and FG.in_page(sq, tp), sq
assert not FG.snap_quote("The Christmas tree developed in 1605 in Strasbourg, where it was decorated with roses.", tp)
assert not FG.snap_quote("The Rockefeller Center tree is traditionally a Norway spruce 75 to 100 feet tall.", tp)
assert not FG.gate("The Rockefeller Center tree is typically a Norway spruce 69 to 100 feet tall.",
                   "The Rockefeller Center tree is traditionally a Norway spruce 69 to 100 feet tall.", tp, 2026)
assert FG.gate("The Christmas tree began in Germany in the 16th century.", sq, tp, 2026)        # 'possibly' must stay
# an invented Wikipedia title is looked up with Wikipedia's own search, and '/Christmas_lights' (no /wiki/) still loads
import io  # noqa: E402
import urllib.parse as _up  # noqa: E402
_calls = []


def _fake_open(req, timeout=0):
    q = dict(_up.parse_qsl(req.full_url.split("?", 1)[1]))
    _calls.append(q)
    if q["action"] == "opensearch":
        body = [q["search"], ["Animal echolocation"], [""], [""]]
    elif q["titles"] in ("Animal echolocation", "Christmas lights"):
        body = {"query": {"pages": {"1": {"extract": "Bats use echolocation to hunt. " * 20}}}}
    else:
        body = {"query": {"pages": {"-1": {"missing": ""}}}}
    return io.BytesIO(json.dumps(body).encode())


_real_open = DY.urllib.request.urlopen
DY.urllib.request.urlopen = _fake_open
try:
    assert DY.wiki_text("https://en.wikipedia.org/wiki/Echolocation_in_bats").startswith("Bats use echolocation")
    assert "Animal echolocation" in DY._FETCH_ERR["https://en.wikipedia.org/wiki/Echolocation_in_bats"]
    assert DY.wiki_text("https://en.wikipedia.org/Christmas_lights")
    assert DY.wiki_text("https://en.wikipedia.org/w/index.php?title=X") is None
finally:
    DY.urllib.request.urlopen = _real_open
print("ground_facts ok")

# 2. numbers on screen: a small count is never a measure (octopus '5 mm rice grain', '0.3 s blink')
of = [{"claim": "An octopus can change colour in under 1 second.", "subject": "octopus"},
      {"claim": "An octopus has 3 hearts and 9 brains.", "subject": "octopus"}]
o = {"beats": [{"say": "Octopus skin is fast.", "visual": {"type": "scale", "unit": "mm",
                                                            "a": {"label": "Rice grain", "value": 5, "display": "5 mm"},
                                                            "b": {"label": "Cell", "value": 1, "display": "1 mm"}}}],
     "hook_title": "", "title": ""}
assert any("number 5" in e for e in DY.number_errors(o, of, None)), DY.number_errors(o, of, None)
o = {"beats": [{"say": "You blink in 0.3 s.", "visual": {"type": "icon"}}], "hook_title": "", "title": ""}
assert any("0.3" in e for e in DY.number_errors(o, of, None))
o = {"beats": [{"say": "It has 3 hearts, and two people saw it.", "visual": {"type": "icon"}}], "hook_title": "", "title": ""}
assert DY.number_errors(o, of, None) == []
o = {"beats": [{"say": "Sales more than doubled.", "visual": {"type": "icon"}}], "hook_title": "", "title": ""}
assert DY.number_errors(o, [{"claim": "Sales rose from 100 to 300 units."}], None)
# the octopus blink chart: a bound is not a bar, and each bar needs a fact about that object
blink = {"beats": [{"say": "x", "visual": {"type": "compare", "unit": "seconds",
                                          "a": {"label": "You blink", "value": 0.3, "display": "0.3 s"},
                                          "b": {"label": "Octopus", "value": 1, "display": "<1 s"}}}]}
errs = DY.compare_errors(blink, of)
assert any("bound" in e for e in errs) and any("no checked fact" in e for e in errs), errs
mixed = {"beats": [{"say": "x", "visual": {"type": "compare", "unit": "", "a": {"label": "Octopus", "value": 1, "display": "1 s"},
                                          "b": {"label": "Octopus", "value": 4, "display": "4 days"}}}]}
assert any("units" in e for e in DY.compare_errors(mixed, [{"claim": "Octopus 1 s and 4 days."}]))
good = {"beats": [{"say": "x", "visual": {"type": "compare", "unit": "km2", "year": "2023",
                                         "a": {"label": "Australia", "value": 7.7, "display": "7.7m km2"},
                                         "b": {"label": "Greenland", "value": 2.2, "display": "2.2m km2"}}}]}
gf = [{"claim": "Australia covers 7.7 million km2."}, {"claim": "Greenland covers 2.2 million km2."}]
assert DY.compare_errors(good, gf) == [], DY.compare_errors(good, gf)
print("number + chart checks ok")

# 6. a number tag sits only on the icon of the fact's subject
egg = {"icons": {"egg": {"what": "a whole hen's egg in its shell"}},
       "beats": [{"say": "x", "visual": {"type": "icon", "icon": "egg", "label": "90% water"}}]}
assert DY.tag_errors(egg, [{"claim": "Egg white is about 90% water.", "subject": "egg white"}])
assert not DY.tag_errors(egg, [{"claim": "A hen's egg weighs about 50 g... and is 90% liquid.", "subject": "hen's egg"}])
fish = {"icons": {"sailfish": {"what": "a sailfish leaping"}},
        "beats": [{"say": "x", "visual": {"type": "hook", "icon": "sailfish", "badge": "44.72 km/h"}}]}
assert DY.tag_errors(fish, [{"claim": "Usain Bolt reached 44.72 km/h in 2009.", "subject": "Usain Bolt"}])
cas = {"icons": {"cassini": {"what": "the Cassini spacecraft"}},
       "beats": [{"say": "x", "visual": {"type": "icon", "icon": "cassini", "label": "504 km wide"}}]}
assert DY.tag_errors(cas, [{"claim": "Enceladus is about 504 km across.", "subject": "Enceladus"}])
o = {"icons": {"egg": {"what": "a whole egg"}}, "beats": [{"say": "Q?", "visual": {"type": "hook", "icon": "egg", "badge": "90%"}},
                                                        {"say": "x", "visual": {"type": "takeaway", "text": "t"}}]}
DY.normalise_beats(o, "howitworksdrawn", [{"claim": "Egg white is about 90% water.", "subject": "egg white"},
                                          {"claim": "A whole egg is about 75% water.", "subject": "whole egg"}])
assert o["beats"][0]["visual"]["badge"] == "~75%", o   # the hook sticker is swapped for a number about the pictured thing
print("tag on the right object ok")

# 3. name cards are whole words that fit, never a 24-character cut
for label in ("Let go: raw egg creeps out of its shell", "Thousands to millions of years of slow change"):
    t = EB.namecard_text([label])
    assert t and label.startswith(t) and (len(t) == len(label) or label[len(t)] == " "), t
    assert not EB.NC_TAIL.search(t), t
    assert EB.fit(t.upper(), EB.NC_WIDTH, EB.NC_LINES, EB.NC_SIZES), t
assert EB.namecard_text(["", "raw egg"]) == "raw egg"
d = json.loads((HERE / "t1.json").read_text())
ic = next(iter(d["icons"]))
for b in d["beats"][1:-1]:
    b["visual"] = {"type": "icon", "icon": ic, "label": "Thousands to millions of years of slow change"}
EB.cap_icon_reuse(d)
cards = [b["visual"]["namecard"] for b in d["beats"] if b["visual"].get("namecard")]
assert cards and all(not c.endswith(("of", "O")) for c in cards), cards
print("name cards ok")

# 2b. Istanbul sits in Natural Earth's Bosphorus gap: inside Turkey with the coastal tolerance; Athens is not
assert not EB.in_country(28.96, 41.01, "Turkey") and EB.place_in_country(28.96, 41.01, "Turkey")
assert not EB.place_in_country(23.73, 37.98, "Turkey")
# a city in a big country: the map frames the city's region, not the whole country (New York, judge 58)
_box = {"x": 50, "y": 300, "w": 900, "h": 600}
g_ny = EB.map_geometry(["United States"], _box, {"name": "New York City", "lat": 40.71, "lon": -74.01, "country": "United States"})
g_us = EB.map_geometry(["United States"], _box)
assert abs(g_ny["anchors"][0][0] - 500) < 5 and abs(g_ny["anchors"][0][1] - 600) < 5, g_ny["anchors"]
assert g_ny["high"] == [] and len(g_ny["land"]) >= 2 and g_us["high"]   # r16: no country fill for a city (judge 62)
g_pr = EB.map_geometry(["Czechia"], _box, {"name": "Prague", "lat": 50.08, "lon": 14.44, "country": "Czechia"})
assert 50 < g_pr["anchors"][0][0] < 950
# an inland place widens until coasts or borders show (Utah pin in an empty grey box, 2026-12-18); New York stays close
_w = lambda la, lo: (lambda q: q[1][1] - q[0][1])(EB._region(lo, la))   # noqa: E731
assert _w(39.3, -112.1) > 20 and _w(39.7, -105.0) > 20 and abs(_w(40.71, -74.01) - 14) < 0.01
print("coastal places ok")

# 2b2. accents under a comma's tail: the lines of one quote never touch (World in Numbers Reykjavík, 2026-12-18)
for _q in ("“From 20 May to 24 July, daylight in Reykjavík is essentially permanent”", "“Égypte, jusqu'à Évry, où l'Île Ångström, gÿ, Ísafjörður, Ólafsvík”"):
    _L = EB.Layout()
    _L.block("q", _q, 500, 500, 800, 5, range(54, 31, -2))
    assert not _L.errors and not [e for e in EB.fit_errors(_L.texts) if "overlap" in e], EB.fit_errors(_L.texts)
print("quote lines ok")

# 2b3. an encyclopedia sentence is never a quote card; a person's words and the Quran stay (Bennu, 2026-12-18)
_q = {"type": "quote", "text": "the successful collection of material (121.6 grams)", "ref": "Wikipedia: OSIRIS-REx"}
assert DY.plain_quote(_q, "The mission brought back 121.6 grams.", "probe") == {"type": "bignum", "value": "121.6", "label": "grams"}
assert DY.plain_quote(_q, "In 2023 it came home.", "probe")["type"] == "icon"
for _k in ({"type": "quote", "text": "That's one small step", "ref": "Neil Armstrong, 1969"}, {"type": "quote", "quran": True}):
    assert DY.plain_quote(dict(_k), "He said 12 words.", "probe") == _k
print("encyclopedia quotes ok")

# 2b4. 'any/every/always' needs a source that says so (bombardier beetle, 2026-12-18)
assert DY.over_claims("Any predator that gets hit backs away fast.", "In some cases this is enough to kill a predator.") == "Any"
for _s, _o in (("Every snowflake has six sides.", "All snow crystals have six sides."), ("Would you never eat it?", ""),
               ("You might guess it never stops.", ""), ("They aim it almost any direction.", ""), ("It weighs 340 kg.", "")):
    assert DY.over_claims(_s, _o) is None, _s
print("absolute claims ok")

# 2b5. Darb Zubaydah (2026-12-18): no '?? main' sticker, and a route fills both its countries
assert DY._badge_from({"claim": "It is connected to 27 main stations."}) == "27"
_bt = [{"say": "How much of this route lies in Saudi Arabia?"}, {"say": "It passes 27 main stations and 4/5th is there."}]
assert EB.teased_badge("27 main", _bt) is None and EB.teased_badge("4/5th", _bt)
_kufa = {"name": "Kufa, Iraq", "lat": 32.03, "lon": 44.4, "country": "Iraq"}
assert len(EB.map_geometry(["Iraq", "Saudi Arabia"], _box, _kufa, True)["high"]) == 2
assert len(EB.map_geometry(["Iraq", "Saudi Arabia"], _box, _kufa)["high"]) == 1
print("route map ok")

# 2b6. Reykjavik (2026-12-18): numbers written as words count as the fact's numbers; no opinion questions; '2 Dec' stays whole
assert DY.fact_numbers("Day length drops to less than five hours; sixteen in summer.") >= {"5", "16"}
assert DY.number_errors({"beats": [{"say": "x", "visual": {"type": "bignum", "value": "5 hours", "label": "of daylight"}}]},
                        [{"claim": "Day length drops to less than five hours."}], None) == []
assert DY.number_errors({"beats": [{"say": "x", "visual": {"type": "bignum", "value": "4 hours", "label": "of daylight"}}]},
                        [{"claim": "Day length drops to less than five hours."}], None)
assert any("opinion" in e for e in DY.hook_errors({"hook_title": "Extreme day length here?", "beats": [{"say": "How extreme is day length in this capital?"}]}))
assert DY.VAGUE_ASK.match("How many nilometer types did Egypt use?") and not DY.VAGUE_ASK.match("How many Earths fit inside Jupiter?")
for _w in range(300, 900, 40):
    assert not any(x.endswith(" 2") for x in EB.wrap("Under five hours of daylight, 2 Dec-10 Jan", 40, _w))
print("word numbers ok")

# 2b7. Teflon (2026-12-18): the reviewer sees what a drawing shows, and up to four drawings are allowed
class _RevCli:
    def json_step(self, step, prompt, *a, **k):
        self.p = prompt
        return {"question": "q", "true_answer": "a", "script_answer": "a", "answers_it": True, "problems": []}
_rc = _RevCli()
assert DY.review(_rc, {"hook_title": "h", "title": "t", "icons": {"bottle": {"what": "a steel gas bottle"}},
                       "beats": [{"say": "x", "visual": {"type": "icon", "icon": "bottle", "label": "Gas bottle"}}]}, [{"claim": "c"}]) is None
assert "simple drawing of a steel gas bottle" in _rc.p and DY.MAX_ICONS == 4
print("four drawings ok")

# 2b8. Thermos (2026-12-18): a long icon line becomes the icon and its close-up
_sb = [{"say": "How does it stay hot?", "visual": {"type": "hook", "icon": "flask"}},
       {"say": "The flask has two thin walls of glass, and the air between those walls has been pumped out completely.", "visual": {"type": "icon", "icon": "flask", "label": "Two walls"}}]
DY.split_static(_sb)
assert len(_sb) == 3 and _sb[2]["visual"]["closeup"] and not _sb[1]["visual"].get("closeup"), _sb
DY.split_static(_sb)
assert len(_sb) == 3
assert not [e for e in EB.hold_errors(_sb, [DY.spoken_seconds(b["say"]) for b in _sb], 0.4)]
print("split static ok")

# 2c. normalisation: hook first, badge, compare.year from the fact, narration trimmed into range
o = {"icons": {"moon": {"what": "the Moon"}},
     "beats": [{"say": "Why is the Moon drifting away?", "visual": {"type": "icon", "icon": "moon"}},
               {"say": "Most people think it is fixed. It is not.", "visual": {"type": "bignum", "value": "3.8 cm", "label": "a year"}},
               {"say": "x", "visual": {"type": "compare", "unit": "cm", "a": {"label": "Moon drift", "value": 3.8, "display": "3.8 cm"},
                                       "b": {"label": "Nails", "value": 3.5, "display": "3.5 cm"}}},
               {"say": "It adds up.", "visual": {"type": "takeaway", "text": "x"}}]}
DY.normalise_beats(o, "worldinnumbers", [{"claim": "In 2021 lasers showed the Moon recedes 3.8 cm a year."}])
assert o["beats"][0]["visual"]["type"] == "hook" and o["beats"][0]["visual"]["badge"] == "3.8 cm"
assert o["beats"][2]["visual"]["year"] == "2021"
long = [{"say": "Hook question here?", "visual": {}}] + [
    {"say": "This is actually a really very long sentence with words. Another plain sentence without any digits at all here.",
     "visual": {}} for _ in range(4)] + [{"say": "The end is here, right?", "visual": {}}]
assert DY._words(long) > 75
DY.trim_words(long)
assert 55 <= DY._words(long) <= 75, DY._words(long)
print("normalise ok")

# 4-5. pre-render timing rules on schedule() timings
beats = [{"say": "a", "visual": {"type": "hook", "icon": "x"}}, {"say": "b", "visual": {"type": "icon", "icon": "x"}},
         {"say": "c", "visual": {"type": "icon", "icon": "x", "variant": 1}}, {"say": "d", "visual": {"type": "bignum"}},
         {"say": "e", "visual": {"type": "verdict", "stamp": "FACT"}}, {"say": "f", "visual": {"type": "takeaway"}}]
errs = EB.hold_errors(beats, [2.4, 3.0, 2.5, 2.8, 2.0, 4.0])
assert any("beat 2" in e and "5.5 s" in e for e in errs), errs              # icon + its held half = 5.5 s, over the 5.2 s with a close-up cut
assert any("beats 4-5" in e for e in errs), errs                             # two text-only cards in a row
assert not any("beat 6" in e for e in errs)
assert EB.hold_errors(beats[:2] + beats[3:4] + beats[5:], [2.4, 2.9, 2.5, 4.5]) == []
pe = EB.prerender_errors({"beats": beats[:2] + beats[5:]}, [1.5, 2.0, 4.0],
                         [{"type": "hook", "icon": "x"}, {"type": "icon"}, {"type": "takeaway"}])
assert any("1.50 s" in e for e in pe) and any("draws nothing" in e for e in pe), pe
cuts = EB.even_cuts([0, 46, 140, 230], 330)   # the 1.53 s hook beat gets 1.6 s from the next beat's lead-in
assert cuts[1] - cuts[0] >= 49 and cuts[2] - cuts[1] >= 49 and cuts[1] - 46 <= 12, cuts
assert EB.even_cuts([0, 90, 180], 300) == [0, 90, 180]
db = {"beats": [{"say": "Hook?", "visual": {"type": "hook"}}, {"say": "one two three", "visual": {"type": "icon"}},
                {"say": "four five six seven eight", "visual": {"type": "map"}}, {"say": "x y z w v", "visual": {"type": "bignum"}},
                {"say": "end?", "visual": {"type": "takeaway"}}]}
assert EB.merge_short_beats(db, [2.0, 1.2, 3.0, 3.0, 3.0]) and len(db["beats"]) == 4
assert db["beats"][1]["say"].startswith("one two three four")   # the hook keeps its own sentence
print("pre-render timing ok")

# estimated hold check during writing; title promise; howitworksdrawn draws the mechanism
o = {"title": "How does a fridge stay cold? 🧊 #howitworks", "icons": {"fridge": {"what": "a fridge"}},
     "beats": [{"say": "How does a fridge stay cold?", "visual": {"type": "hook", "icon": "fridge"}},
               {"say": "A gas called refrigerant carries heat out of the box and dumps it into your kitchen air every day.",
                "visual": {"type": "icon", "icon": "fridge"}},
               {"say": "Cold.", "visual": {"type": "takeaway", "text": "x"}}]}
ve = DY.visual_errors("howitworksdrawn", o, [])
assert any("static icon" in e for e in ve) and any("cutaway" in e for e in ve), ve
o["icons"]["fridge_cut"] = {"what": "cutaway diagram of a fridge: compressor, condenser coils, expansion valve, evaporator"}
o["beats"][1] = {"say": "A compressor pumps refrigerant.", "visual": {"type": "icon", "icon": "fridge_cut"}}
assert DY.visual_errors("howitworksdrawn", o, []) == [], DY.visual_errors("howitworksdrawn", o, [])
o2 = {"title": "How many Earths fit inside Jupiter? 🪐 #worldfacts", "icons": {"saturn": {"what": "Saturn"}},
      "beats": [{"say": "How many?", "visual": {"type": "hook", "icon": "saturn"}}]}
assert any("title promises" in e for e in DY.visual_errors("worldinnumbers", o2, []))
# maps: only countries the facts name, never a latitude idea (escapevelocity solstice: Canada for 'northern half')
SOL = [{"claim": "True polar night is limited to latitudes above roughly 84° 34' North or South.", "quote": ""},
       {"claim": "In 1087, part of the relics were moved to Bari, in Apulia, Italy.", "quote": ""}]
mb = lambda c, label, say="x", place=None: {"beats": [{"say": say, "visual": {"type": "map", "countries": c, "label": label,  # noqa: E731
                                                                              "place": place}}]}
assert DY.map_errors(mb(["Canada", "Russia"], "The northern half leans away from the Sun"), SOL)
assert DY.map_errors(mb(["Greenland", "Russia"], "True polar night: above 84° 34' N"), SOL)
assert DY.map_errors(mb(["Canada"], "Where it is dark"), SOL)                       # Canada is in no fact
assert not DY.map_errors(mb(["Italy"], "Bari, Italy"), SOL)
assert not DY.map_errors(mb(["Turkey", "Italy"], "From Myra to Bari", place="Myra"), SOL)
assert not DY.map_errors(mb(["United States", "Canada", "Mexico"], "120 V mains region"),
                         [{"claim": "In North America, the most common combination is 120 V.", "quote": ""}])
assert not DY.map_errors(mb(["United Kingdom"], "Where it began"), [{"claim": "The British Army adopted it in 1902.", "quote": ""}])
assert DY.map_errors(mb(["Ukraine"], "Where it began"), [{"claim": "The UK adopted it in 1902.", "quote": ""}])
dates = {"beats": [{"say": "x", "visual": {"type": "compare", "unit": "December date", "a": {"label": "Solstice", "value": 21,
          "display": "Dec 21"}, "b": {"label": "Some years", "value": 22, "display": "Dec 22"}}}]}
assert any("timeline" in e for e in DY.compare_errors(dates, [{"claim": "It falls on December 21 or 22.", "quote": ""}]))
# sources: narration and quote cards name only the facts' sources; icons never carry letters (whereitallbegan 'robot')
RF = [{"claim": "The word robot was introduced to the public by the Czech writer Karel Capek in his play R.U.R., published "
       "in 1920.", "quote": "", "source_name": "Wikipedia - Robot", "source_url": "https://en.wikipedia.org/wiki/Robot"}]
rob = {"beats": [{"say": "Etymonline traces it to one Czech play.", "visual": {"type": "quote", "text": "The word 'robot' was "
       "introduced by Karel Capek in his 1920 play R.U.R.", "ref": "Etymonline, entry 'robot'"}}],
       "icons": {"robot": {"what": "the word ROBOT over a boxy robot", "looks": "grey riveted robot", "label": "robot"}}}
er = DY.source_errors(rob, RF)
assert any("Etymonline" in e for e in er) and any("letters or words" in e for e in er) and any("ref" in e for e in er), er
ok = {"beats": [{"say": "Wikipedia dates it to one Czech play.", "visual": {"type": "quote", "text": "The word robot was "
      "introduced to the public by Karel Capek in his play R.U.R.", "ref": "Wikipedia"}}],
      "icons": {"robot": {"what": "a boxy riveted robot", "looks": "NASA-grey metal body, Saturn's rings badge", "label": "robot"}}}
assert not DY.source_errors(ok, RF), DY.source_errors(ok, RF)
print("visual rules ok")


# 2d. a repair that breaks the rules keeps the first version: no crash, no second render
class StopRepair(Exception):
    pass


calls = {"build": 0}
t1 = json.loads((HERE / "t1.json").read_text())
facts_t1 = t1.get("facts") or [{"claim": "x", "source_name": "s", "source_url": "https://en.wikipedia.org/wiki/X"}]


def fake_build(cli, out, d, facts, rules, res):
    calls["build"] += 1
    res.update({"checks_pass": True, "checks_failed": {}, "judge": {"score": 70, "blocking": [], "notes": "flat"},
                "pass": False, "pass_score": 75})


def bad_repair(*a, **k):
    raise DY.StepFailed("repair: invalid after two repairs")


import argparse  # noqa: E402
import tempfile  # noqa: E402
saved = {n: getattr(DY, n) for n in ("Client", "brief", "pick_topics", "facts_for", "write_beats", "checked_icon",
                                     "build_and_judge", "repair", "HERE", "LAB")}
with tempfile.TemporaryDirectory() as td:
    tdp = Path(td)
    (tdp / "channels" / t1["channel"]).mkdir(parents=True)
    (tdp / "channels" / t1["channel"] / "beliefs.md").write_text("rules")
    cfg_t1 = saved["brief"](t1["channel"])[0]
    DY.HERE, DY.LAB = tdp, tdp
    DY.Client = lambda out, max_usd=0: None
    DY.brief = lambda key: (cfg_t1, "brief")
    DY.pick_topics = lambda *a: [{"topic": "t", "format": "any"}]
    DY.facts_for = lambda *a: (facts_t1, None)
    beats = {k: t1[k] for k in ("hook_title", "title", "description", "hashtags", "beats")}
    beats["icons"] = {n: {"what": n} for n in t1["icons"]}
    DY.write_beats = lambda *a: json.loads(json.dumps(beats))
    DY.checked_icon = lambda cli, name, *a, **k: t1["icons"][name]
    DY.build_and_judge = fake_build
    DY.repair = bad_repair
    sys.modules["suggest"] = type(sys)("suggest")
    sys.modules["suggest"].new_topics = lambda key: []
    try:
        r = DY.run(argparse.Namespace(channel=t1["channel"], id="zr-test", max_usd=0.1, topic=""))
    finally:
        for n, v in saved.items():
            setattr(DY, n, v)
    assert calls["build"] == 1 and r["pass"] is False and "repair_failed" in r, r
    assert json.loads((tdp / "zr-test.json").read_text())["beats"]   # the first version stays on disk
print("repair fallback ok")

# hold batch 3 (run 50022694663) regressions -------------------------------------------------------------------------
# 1. a timing claim worked out from sparse dates (London 'passed its 1939 record only in 2021, 82 years later': GLA
#    estimates had it above 8.6M in 2015) is refused unless a checked fact states it
LON = [{"claim": "In 1939, London's population peaked at about 8.6 million.", "quote": ""},
       {"claim": "In 1988, London's population had fallen to about 6.7 million.", "quote": ""},
       {"claim": "The 2021 census counted about 8.8 million people in London, back above its 1939 level.", "quote": ""}]
bad = {"title": "When did London beat its 1939 record?", "beats": [
    {"say": "London passed its own 1939 record only in 2021. Eighty-two years later.", "visual": {"type": "bignum"}},
    {"say": "It took 82 years to recover.", "visual": {"type": "bignum"}},
    {"say": "Not until 2021 did it pass 8.6 million.", "visual": {"type": "bignum"}},
    {"say": "For the first time since 1939, London grew past it.", "visual": {"type": "bignum"}}]}
te = DY.timing_errors(bad, LON)
assert len(te) == 5 and all(e.startswith("beat") for e in te), te
good = {"beats": [{"say": "The 2021 census put London back above its 1939 level.", "visual": {"type": "bignum"}},
                  {"say": "From 8.6 million in 1939 to 6.7 million in 1988.", "visual": {"type": "timeline"}}]}
assert not DY.timing_errors(good, LON)
assert DY.spoken_int("eighty-two") == 82 and DY.spoken_int("a hundred") == 100 and DY.spoken_int("many") is None
assert not DY.timing_errors({"beats": [{"say": "Nast drew Santa 23 years later.", "visual": {}}]},
                            [{"claim": "Nast drew Santa from 1863 until 1886, for 23 years.", "quote": ""}])

# 2. one or two doubted side facts are dropped, not the whole topic; the paid checker still reads the rest
HUB = [{"claim": "Hubble was launched in 1990 aboard Space Shuttle Discovery.", "subject": "Hubble"},
       {"claim": "Hubble carries 6 reaction wheels.", "subject": "reaction wheels"},
       {"claim": "Hubble's primary mirror is 2.4 metres across.", "subject": "Hubble mirror"},
       {"claim": "Hubble orbits about 540 km above Earth.", "subject": "Hubble orbit"},
       {"claim": "Hubble weighs about 11,000 kg.", "subject": "Hubble"}]
tp = {"topic": "How the Hubble Space Telescope points so precisely", "format": "How Stuff Works"}
rest = DY.drop_doubted("howitworksdrawn", tp, HUB, [{"by": "verify2", "fact": HUB[1]["claim"], "note": "4 wheels"}])
assert rest is not None and len(rest) == 4 and HUB[1] not in rest
core = DY.core_facts(tp, HUB)
assert DY.drop_doubted("howitworksdrawn", tp, HUB, [{"by": "verify", "fact": core[0]["claim"], "note": "x"}]) is None
assert DY.drop_doubted("howitworksdrawn", tp, HUB, [{"by": "verify", "fact": f["claim"], "note": "x"} for f in HUB[1:4]]) is None
dart = [{"claim": "DART hit Dimorphos and shortened its orbit by about 33 minutes.", "subject": "Dimorphos orbit"},
        {"claim": "DART launched in November 2021.", "subject": "DART"},
        {"claim": "Dimorphos is about 160 m across.", "subject": "Dimorphos"},
        {"claim": "DART hit at about 6.1 km/s.", "subject": "DART"}]
assert DY.drop_doubted("escapevelocity", {"topic": "DART: the crash that shortened Dimorphos's orbit by 32 minutes"},
                       dart, [{"by": "verify", "fact": dart[0]["claim"], "note": "33"}]) is None   # the core fact


class PanelCli:
    def __init__(self):
        self.calls = []

    def json_step(self, step, prompt, schema, **k):
        n = prompt.count("(source: ")
        self.calls.append((step, n))
        if step == "facts":
            return {"facts": [dict(f, source_name="Wikipedia", source_url="https://en.wikipedia.org/wiki/Hubble", quote="") for f in HUB], "quran_ref": ""}
        doubt = step == "verify2" and n == 5
        return {"items": [{"n": i + 1, "agree": not (doubt and i == 1), "note": "4 reaction wheels" if doubt and i == 1 else ""}
                          for i in range(n)]}


_ft, _gf = DY.fetch_text, DY.ground_facts
DY.fetch_text = lambda url: "page"
DY.ground_facts = lambda cli, topic, facts, result, geo=None: ([{**f, "quote": f["claim"]} for f in facts], [])
try:
    pc, r = PanelCli(), {}
    got, _ = DY.facts_for(pc, "howitworksdrawn", "brief", tp, False, r)
finally:
    DY.fetch_text, DY.ground_facts = _ft, _gf
assert [f["claim"] for f in got] == [f["claim"] for f in HUB if f is not HUB[1]], got
assert pc.calls == [("facts", 0), ("verify2", 5), ("verify", 4)], pc.calls
assert r["doubted_dropped"][0]["dropped"][0]["fact"] == HUB[1]["claim"]

# 3. islamheritage: a non-Quran quote beat becomes plain narration in code (no model call), Quran quotes stay
ih = {"icons": {"mosque": {"what": "a mosque"}}, "beats": [
    {"say": "Why does this mosque face Mecca?", "visual": {"type": "hook", "icon": "mosque", "badge": "1,400"}},
    {"say": 'A traveller wrote: "The city is vast."', "visual": {"type": "quote", "text": "The city is vast.",
                                                                    "ref": "Ibn Battuta, Rihla"}},
    {"say": "The Quran says to face the Sacred Mosque.", "visual": {"type": "quote", "quran": True, "text": "", "ref": ""}},
    {"say": "That is why. Which way does yours face?", "visual": {"type": "takeaway", "text": "It faces Mecca"}}]}
DY.normalise_beats(ih, "islamheritage", [])
assert [b["visual"]["type"] for b in ih["beats"]] == ["hook", "icon", "quote", "takeaway"], ih["beats"]
assert ih["beats"][1]["visual"] == {"type": "icon", "icon": "mosque", "label": "Ibn Battuta, Rihla"}
assert '"' not in ih["beats"][1]["say"] and "The city is vast." in ih["beats"][1]["say"]
assert not [e for e in EB.layout_errors({**ih, "id": "t", "channel": "islamheritage", "quran": {"ref": "Quran 2:144",
            "english": "Turn your face toward the Sacred Mosque.", "arabic": "x"}, "icons": {"mosque": {"shapes": []}}},
            json.loads((HERE / "channels" / "islamheritage" / "channel.json").read_text())) if "Quran verse" in e]
other = {"beats": [{"say": "x", "visual": {"type": "quote", "text": "t", "ref": "Wikipedia"}}]}
DY.normalise_beats(other, "worldinnumbers", [])
assert other["beats"][0]["visual"]["type"] == "quote"
print("hold batch 3 regressions ok")

# owner 2026-12-18: hadith allowed on islamheritage, Sahih al-Bukhari only, word for word from the fetched text
_uo, BUK = DY.urllib.request.urlopen, {"hadiths": [{"hadithnumber": 3039, "text": "He instructed them, \"Stick to your place, and "
                                                   "don't leave it even if you see birds snatching us, till I send for you.\""}]}
import io as _io
DY.urllib.request.urlopen = lambda *a, **k: _io.BytesIO(json.dumps(BUK).encode())
try:
    ok = DY.bukhari("bukhari:3039", "don’t leave it even if you see birds snatching us")
    assert ok["ref"] == "Sahih al-Bukhari 3039" and ok["url"] == "https://sunnah.com/bukhari:3039" and ok["arabic"] == ""
    assert DY.bukhari("bukhari:3039", "never leave it even if you see birds") is None   # not the published words
    assert DY.bukhari("bukhari:3040", "don't leave it even if you see birds") is None   # number and text disagree
    assert DY.bukhari("muslim:3039", "don't leave it even if you see birds") is None    # other numbering
    HG = {"hadith_ref": "bukhari:3039", "hadith_quote": "don't leave it even if you see birds snatching us"}

    class HCli:
        def __init__(self, agree):
            self.agree = agree

        def json_step(self, step, prompt, schema, **k):
            assert "snatching us" in prompt
            return {"items": [{"n": 1, "agree": self.agree, "note": "" if self.agree else "out of context"}]}
    r = {}
    assert DY.hadith_for(HCli(True), {"topic": "Uhud"}, HG, "rules", r)["ref"] == ok["ref"] and not r
    assert DY.hadith_for(HCli(False), {"topic": "Uhud"}, HG, "rules", r) is None and r["hadith_skipped"]["doubts"]
finally:
    DY.urllib.request.urlopen = _uo
print("hadith rule ok")

# r13 (WIN everest): an icon whose drawing failed became a name card; the pre-render rewrite then failed with
# "icon 'everest' does not exist; use only []". Name cards are usable icons in rewrites and repairs.
nd = {"icons": {}, "beats": [
    {"say": "Why did Everest get taller?", "visual": {"type": "hook", "icon": "everest", "namecard": "MOUNT EVEREST"}},
    {"say": "x", "visual": {"type": "compare"}}]}
assert DY.namecards_of(nd) == {"everest": "MOUNT EVEREST"}
names, txt = DY.icon_choice(nd)
assert names == {"everest"} and "NAME CARD" in txt, (names, txt)
assert DY.icon_choice({"icons": {"rope": {}}, "beats": []}) == ({"rope"}, "rope")
assert DY.icon_choice({"icons": {}, "beats": []})[1] == "none"
chk = DY.beats_check("worldinnumbers", {}, [], None, names)
import inspect
assert "icon_choice(d)[0]" in inspect.getsource(DY.rewrite_beats) and "icon_choice(d)[0]" in inspect.getsource(DY.repair)
assert "namecards_of(base)" in inspect.getsource(DY.run)
print("name cards in rewrites ok")

# r14 (EV Bennu): "takeaway card holds ~5.8 s (max 5 s)" cost the topic; leading sentences move onto a moving beat before it
bs = [{"say": "Why is Bennu rich?", "visual": {"type": "hook", "icon": "rock"}},
      {"say": "It is 490 metres wide.", "visual": {"type": "scale"}},
      {"say": "So a sample from it shows the early Solar System. It came back in 2023. What would you look for?",
       "visual": {"type": "takeaway", "text": "A time capsule"}}]
DY.ease_takeaway(bs)
assert bs[2]["say"] == "What would you look for?" or DY.spoken_seconds(bs[2]["say"]) <= 4.6, bs
assert bs[1]["say"].startswith("It is 490 metres wide. So a sample"), bs
assert not EB.hold_errors(bs, [DY.spoken_seconds(b["say"]) for b in bs], margin=0.4), EB.hold_errors(bs, [DY.spoken_seconds(b["say"]) for b in bs], 0.4)
stat = [{"say": "x", "visual": {"type": "icon", "icon": "rock"}}, dict(bs[2], say="One two three four five. Six seven eight nine ten. Eleven twelve?")]
before = stat[1]["say"]; DY.ease_takeaway(stat)
assert stat[1]["say"] == before and stat[0]["say"] == "x"   # an icon before it: nothing moves (it would hold too long)
print("takeaway eased ok")


class BeatsCli:   # beats fails three times (step_fb), the first fresh draft passes
    cfg = {"steps": {"beats_fb": "x"}}

    def __init__(self):
        self.calls = []

    def json_step(self, step, prompt, schema, **kw):
        self.calls.append((step, "rejected by the code checks" in prompt))
        if len(self.calls) < 3:
            raise DY.StepFailed(f"step {step}: invalid after one repair: ['beat 2: one static icon holds ~3.8 s']")
        return {"ok": 1}


bc = BeatsCli()
assert DY.beats_retry(bc, "p", None) == {"ok": 1}
assert bc.calls == [("beats", False), ("beats_fb", False), ("beats", True)], bc.calls
print("fresh beat drafts ok")


class SrcCli(PanelCli):   # r17: a timeanddate.com fact never reaches the gate; the facts step is asked again
    def json_step(self, step, prompt, schema, **kw):
        if step == "facts":
            self.calls.append((step, "not a named reliable publisher" in prompt))
            fs = [dict(f, source_name="Wikipedia", source_url="https://en.wikipedia.org/wiki/X", quote="") for f in HUB[:3]]
            return {"facts": fs + [dict(HUB[3], source_name="timeanddate", source_url="https://www.timeanddate.com/x",
                                        quote="")], "quran_ref": ""}
        self.calls.append((step, 0))
        return {"items": [{"n": i + 1, "agree": True, "note": ""} for i in range(prompt.count("(source: "))]}


_ft, _gf = DY.fetch_text, DY.ground_facts
DY.fetch_text = lambda url: "page"
DY.ground_facts = lambda cli, topic, facts, result, geo=None: ([{**f, "quote": f["claim"]} for f in facts], [])
try:
    sc, r = SrcCli(), {}
    got, _ = DY.facts_for(sc, "howitworksdrawn", "brief", tp, False, r)
finally:
    DY.fetch_text, DY.ground_facts = _ft, _gf
assert all("wikipedia" in f["source_url"] for f in got) and len(got) == 3, got
assert r["unnamed_sources"] and "timeanddate" in r["unnamed_sources"][0]["why"]
print("unnamed sources dropped ok")

# a/wiab quarantine: the core fact said more than its sentence; the claim becomes the sentence and only it is re-checked
QF = [{"claim": "The word quarantine comes from quaranta giorni, Italian for forty days.", "source_name": "Wikipedia",
       "quote": "The word quarantine comes from quarantena, meaning 'forty days', used in the 14th-15th-century Venetian language."},
      {"claim": "Ships waited 40 days.", "source_name": "Wikipedia", "quote": ""}]


class SoftCli:
    def __init__(self):
        self.calls = []

    def json_step(self, step, prompt, schema, **kw):
        self.calls.append((step, prompt.count("(source: ")))
        return {"items": [{"n": 1, "agree": True, "note": ""}]}


so, rr = SoftCli(), {}
nf, left = DY.soften_doubted(so, {"topic": "Where the word quarantine comes from"}, QF,
                             [{"by": "verify", "fact": QF[0]["claim"], "note": "Venetian, not Italian"}], "rules", rr)
assert nf[0]["claim"] == QF[0]["quote"] and nf[0]["softened_from"] == QF[0]["claim"] and left == [], (nf, left)
assert so.calls == [("verify2", 1), ("verify", 1)], so.calls   # only the changed fact is checked again
nf2, left2 = DY.soften_doubted(so, {"topic": "t"}, QF, [{"by": "verify2", "fact": QF[1]["claim"], "note": "x"}], "r", {})
assert nf2 == QF and left2[0]["fact"] == QF[1]["claim"]   # no quote: the doubt stays for drop_doubted
assert DY.as_claim("Frequency is around a nominal 2.45 GHz.[3]") == "Frequency is around a nominal 2.45 GHz."
print("softened doubts ok")
kb = {"id": "t", "channel": "islamheritage", "icons": {"mosque": {"shapes": []}}, "beats": [
    {"say": "How big is the Great Mosque of Kairouan?", "visual": {"type": "hook", "icon": "mosque", "badge": "9,000 m²"}},
    {"say": "Most picture a modest prayer hall. But this mosque covers a vast area.", "visual": {"type": "map",
     "countries": ["Tunisia"], "label": "Kairouan", "place": {"name": "Kairouan, Tunisia", "lat": 35.6781, "lon": 10.0963,
                                                             "country": "Tunisia"}}}]}
assert not [e for e in EB.layout_errors(kb) if "decimals" in e], EB.layout_errors(kb)
print("map pin decimals ok")
_uo, _sl, seen_q = DY.urllib.request.urlopen, DY.time.sleep, []


class _R:
    def __init__(self, b):
        self.b = b

    def read(self):
        return self.b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _geo_open(req, timeout=0):
    seen_q.append(req.full_url)
    return _R(b'[{"lat": "35.678", "lon": "10.096"}]' if "featureType=settlement" in req.full_url else b"[]")


DY.urllib.request.urlopen, DY.time.sleep = _geo_open, lambda s: None
try:
    assert DY.geocode("Kairouan, Tunisia", "Tunisia") == (35.678, 10.096)
finally:
    DY.urllib.request.urlopen, DY.time.sleep = _uo, _sl
assert "Tunisia%2C+Tunisia" not in seen_q[0] and "featureType=settlement" in seen_q[0], seen_q
print("geocode towns first ok")
OWL = [{"claim": "Owls can rotate their heads as much as 270 degrees."}, {"claim": "A barn owl weighs about 500 g."},
       {"claim": "Its range covers over 1,000 km."}, {"claim": "It has 14 neck vertebrae."}]
assert DY.hedged_badge("270°", OWL) == "up to 270°"
assert DY.hedged_badge("500 g", OWL) == "~500 g" and DY.hedged_badge("1,000 km", OWL) == ">1,000 km"
assert DY.hedged_badge("14", OWL) == "14" and DY.hedged_badge("up to 270°", OWL) == "up to 270°"
ow = {"icons": {"owl": {"what": "an owl"}}, "beats": [{"say": "How does an owl hear prey in darkness?",
      "visual": {"type": "hook", "icon": "owl", "badge": "270°"}}, {"say": "x", "visual": {"type": "compare"}}]}
DY.normalise_beats(ow, "hiddenpowers", OWL)
assert ow["beats"][0]["visual"]["badge"] in ("up to 270°", "~500 g", ">1,000 km"), ow["beats"][0]["visual"]
print("hedged badge ok")
WINF = [{"claim": "The Burj Khalifa is 828 m tall.", "source_name": "Wikipedia", "source_url": "https://en.wikipedia.org/wiki/B",
         "quote": "Completed in 2010, the Burj Khalifa is 828 m tall."},
        {"claim": "The Shanghai Tower is 632 m tall.", "source_name": "Wikipedia", "source_url": "https://en.wikipedia.org/wiki/S",
         "quote": "The Shanghai Tower, finished in 2015, is 632 m tall."},
        {"claim": "Dubai lies on the Persian Gulf.", "source_name": "Wikipedia", "source_url": "https://en.wikipedia.org/wiki/D",
         "quote": "Dubai lies on the Persian Gulf."}]


class WinCli(SrcCli):
    def json_step(self, step, prompt, schema, **kw):
        self.calls.append((step, 0))
        if step == "facts":
            return {"facts": [dict(f) for f in WINF], "quran_ref": ""}
        return {"items": [{"n": i + 1, "agree": True, "note": ""} for i in range(prompt.count("(source: "))]}


_ft, _gf = DY.fetch_text, DY.ground_facts
DY.fetch_text = lambda url: "page"
DY.ground_facts = lambda cli, topic, facts, result, geo=None: (facts, [])
try:
    got, _ = DY.facts_for(WinCli(), "worldinnumbers", "brief", {**tp, "topic": "How tall the Burj Khalifa and Shanghai Tower are"}, False, {})
finally:
    DY.fetch_text, DY.ground_facts = _ft, _gf
assert [f["claim"] for f in got][:2] == [WINF[0]["quote"], WINF[1]["quote"]], got
print("win dated sentences ok")
sw = {"title": "How fast did the world hit 8 billion?", "beats": [
    {"say": "From four billion in 1974 to eight billion in 2022, the fastest doubling yet.", "visual": {"type": "timeline"}},
    {"say": "Mount Everest is the highest mountain.", "visual": {"type": "icon", "icon": "x", "label": "Highest peak"}}]}
se = DY.superlative_errors(sw, [{"claim": "Mount Everest is Earth's highest mountain above sea level."}])
assert se == ["beat 1: 'fastest' is a superlative no checked fact states; say only what the facts say"], se
print("superlatives ok")
rag = {"name": "Dubrovnik, Croatia", "lat": 42.65, "lon": 18.09, "country": "Croatia"}
g2 = EB.map_geometry(["Croatia", "Italy"], _box, rag)
assert len(g2["high"]) == 1 and g2["anchors"], g2["high"]   # only Croatia is filled, Italy is plain land
g3 = EB.map_geometry(["Italy"], _box, rag)
assert len(g3["high"]) == 1 and g3["high"] == g2["high"]   # Italy never filled; the pin's own country is
print("map fills only the pin's country ok")
sat = {"beats": [{"say": "x", "visual": {"type": "compare", "a": {"label": "Saturn ring inner edge", "value": 7000, "display": "7,000 km"},
                                          "b": {"label": "Saturn ring outer edge", "value": 80000, "display": "80,000 km"}}}]}
DY.normalise_beats(sat, "escapevelocity", [{"claim": "Saturn's rings were first seen by Galileo in 1610."},
                                           {"claim": "The rings extend from 7,000 to 80,000 km above Saturn's equator."}])
assert "year" not in sat["beats"][0]["visual"], sat
print("compare year only from its own fact ok")
assert DY.near_holds(["beat 3: one static bignum holds ~3.1 s (max 3 s): cut its narration to <= 8 spoken words, or show it"])
assert not DY.near_holds(["beat 4: one static name card holds ~7.4 s (max 3 s): cut"])
assert not DY.near_holds(["beats 4-5: two text-only cards in a row (bignum, verdict); make one of them a picture"])
assert not DY.near_holds([])
hb = [{"say": "x", "visual": {"type": "bignum", "value": "8", "label": "y"}}, {"say": "y", "visual": {"type": "map"}}]
assert EB.prerender_errors({"beats": hb}, [4.6, 2.0], [{"type": "bignum", "value": "8"}, {"type": "map", "high": [1]}])
assert not [e for e in EB.prerender_errors({"beats": hb, "hold_margin": 0.6}, [4.6, 2.0], []) if "holds" in e]
print("near holds ok")
assert DY.times_digits("Eight million times wider than thick.") == "8000000 times wider than thick."
assert DY.times_digits("It is three times bigger, at times.") == "It is 3 times bigger, at times."
SAT = [{"claim": "The main rings extend from 7,000 to 80,000 km above Saturn's equator."},
       {"claim": "Saturn's rings range in thickness from about 10 meters to a kilometer."}]
sd = {"title": "How thin are Saturn's rings?", "hook_title": "", "beats": [
    {"say": "Eight million times wider than they are thick.", "visual": {"type": "takeaway", "text": "Thin"}}]}
assert any("ratio" in e for e in DY.number_errors(sd, SAT, None)), DY.number_errors(sd, SAT, None)
print("spoken multipliers ok")
from daily import stand_ins
bb = [{"visual": {"type": "hook", "icon": "ptfe_lump", "namecard": "PTFE"}}, {"visual": {"type": "icon", "icon": "gas_cylinder"}},
      {"visual": {"type": "icon", "icon": "cut_cylinder", "namecard": "Cut"}}, {"visual": {"type": "icon", "icon": "pan", "namecard": "Pan"}}]
assert stand_ins(bb, {"gas_cylinder": {}}) and [b["visual"]["icon"] for b in bb[:3]] == ["gas_cylinder"] * 3 and bb[2]["visual"]["closeup"]
assert "namecard" not in bb[0]["visual"] and bb[3]["visual"]["namecard"] == "Pan"
assert not stand_ins([{"visual": {"type": "hook", "icon": "x", "namecard": "X"}}], {})
print("opening always has a picture ok")
assert DY.over_claims("Myth: any key that fits will open it.", "") is None and DY.over_claims("A cut key lifts all the pins.", "") is None
assert DY.over_claims("Any predator that gets hit backs away.", "") == "Any"
from daily import keep_sure
a, b, c = ({"claim": x, "quote": x + " q"} for x in "abc")
assert keep_sure([a], [a, b]) == [a, b] and keep_sure([{"claim": "z", "quote": "b q"}], [b]) == [{"claim": "z", "quote": "b q"}]
assert len(keep_sure([a] * 5, [b, c])) == 6
print("undoubted facts kept ok")
print("zero-reject tests ok")
