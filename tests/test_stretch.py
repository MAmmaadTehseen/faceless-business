"""pipeline/publish/stretch.py: stretch keywords. Autocomplete and the model are mocked; no network."""
import json

from pipeline.publish import captions, stretch as S

FRIDGE = {"title": "How does a fridge keep food cold? #science",
          "script": "Your fridge pumps heat out. A gas called refrigerant boils at minus 26 degrees and carries heat away."}

AUTO = {"how does a": ["how does a fridge work", "how does a heat pump work"],
        "how does a fridge": ["how does a fridge work", "how does a fridge keep food cold"],
        "how does an": ["how does an air conditioner work"],
        "how does": ["how does an air conditioner work", "how does a heat pump work"],
        "does an air": [], "how is": [], "how": []}


class Cli:
    def __init__(self, out):
        self.out, self.prompts = out, []

    def run(self, step, prompt, **kw):
        self.prompts.append(prompt)
        if step == "lab_stretch_check":   # answers only the air conditioner (same refrigerant cycle)
            lines = [ln for ln in prompt.splitlines() if ln[:1].isdigit()]
            return [{"answers": [{"index": i, "answer": "it pumps heat out with refrigerant" if "air conditioner" in ln
                                  else "none"} for i, ln in enumerate(lines)]}]
        assert step == "lab_stretch"
        return [self.out]


def fake_auto(q, youtube=True):
    return AUTO.get(q, [])


def good():
    return {"main": "how does a fridge work",
            "stretch": [{"phrase": "how does an air conditioner work", "link": "Same refrigerant cycle moves heat."},
                        {"phrase": "how is a fridge like a spaceship", "link": "Made up."},
                        {"phrase": "taylor swift fridge", "link": "Celebrity."}],
            "tags": ["fridge", "refrigerant", "#viral<>"],
            "yt_line": "How does a fridge work? The same way an air conditioner works.",
            "ig_line": "How does a fridge work? It pumps heat out.",
            "fb_question": "Did you know your air conditioner works the same way?"}


def test_build_keeps_only_searched_connected_phrases(monkeypatch):
    monkeypatch.setattr(S.lt, "autocomplete", fake_auto)
    r = S.build("howitworksdrawn", FRIDGE, Cli(good()), {"name": "How It Works Drawn"})
    assert r["main"] == "how does a fridge work"
    assert [s["phrase"] for s in r["stretch"]] == ["how does an air conditioner work"]
    assert r["yt_tags"][:2] == ["how does a fridge work", "how does an air conditioner work"]
    assert all("#" not in t and "<" not in t for t in r["yt_tags"])
    assert len(r["yt_tags"]) <= S.MAX_TAGS and sum(len(t) + 1 for t in r["yt_tags"]) <= S.MAX_TAG_CHARS
    assert r["ig_line"].startswith("How does a fridge work")


def test_invented_numbers_are_dropped(monkeypatch):
    monkeypatch.setattr(S.lt, "autocomplete", fake_auto)
    out = good()
    out["yt_line"] = "Fridges use 40% of your power, like an air conditioner."
    out["fb_question"] = "Did you know it boils at minus 26 degrees?"
    r = S.build("howitworksdrawn", FRIDGE, Cli(out), {})
    assert r["yt_line"] == ""                 # 40 is not in the Short
    assert "26" in r["fb_question"]           # 26 is


def test_model_failure_means_normal_metadata(monkeypatch):
    monkeypatch.setattr(S.lt, "autocomplete", fake_auto)

    class Boom:
        def run(self, *a, **k):
            raise RuntimeError("down")
    assert S.build("howitworksdrawn", FRIDGE, Boom(), {}) is None


def test_islam_rules_apply(monkeypatch):
    monkeypatch.setattr(S.lt, "autocomplete", lambda q, youtube=True: ["oldest mosque in the world", "is music haram"])
    out = {"main": "oldest mosque in the world", "stretch": [{"phrase": "is music haram", "link": "x"}],
           "tags": ["mosque", "halal or haram"], "yt_line": "", "ig_line": "", "fb_question": ""}
    r = S.build("islamheritage", {"title": "The oldest mosque", "script": "Built long ago."}, Cli(out), {})
    assert r["stretch"] == [] and all("haram" not in t for t in r["yt_tags"])


def test_disabled_by_default():
    class DB:
        def setting(self, k, default=None):
            return default
    assert S.enabled(DB()) is False


def test_reels_caption_opens_with_ig_line():
    class Ch:
        cfg, name = {"name": "How It Works Drawn", "hashtags": ["science"]}, "How It Works Drawn"
    row = {"id": "howitworksdrawn-2026-12-16-lab-fridge", "title": FRIDGE["title"], "script": FRIDGE["script"],
           "tags": ["science"], "qa_notes": json.dumps({"lab": {"stretch": {"ig_line": "How does a fridge work?"}}})}
    assert captions.reels_caption(row, Ch()).startswith("How does a fridge work?")
    row["qa_notes"] = "{}"
    assert not captions.reels_caption(row, Ch()).startswith("How does a fridge work?")


def test_one_shared_generic_word_is_not_a_connection(monkeypatch):
    monkeypatch.setattr(S.lt, "autocomplete", lambda q, youtube=True: ["how high does a helium balloon fly",
                                                                      "suleymaniye mosque dome height"])
    out = {"main": "suleymaniye mosque dome height",
           "stretch": [{"phrase": "how high does a helium balloon fly", "link": "both rise high"}],
           "tags": ["helium balloon", "suleymaniye mosque"],
           "yt_line": "Higher than a helium balloon? The Suleymaniye dome.", "ig_line": "", "fb_question": ""}
    r = S.build("islamheritage", {"title": "How high does the Suleymaniye dome rise?",
                                  "script": "Sinan raised the Suleymaniye mosque dome over Istanbul."}, Cli(out), {})
    assert r["stretch"] == [] and "helium balloon" not in r["yt_tags"] and r["yt_line"] == ""
    assert r["main"] == "suleymaniye mosque dome height"


def test_ten_tongues_phrases_carry_the_word(monkeypatch):
    monkeypatch.setattr(S.lt, "autocomplete", lambda q, youtube=True: ["how to say honey in spanish", "can you guess",
                                                                      "honey badger"])
    out = {"main": "honey badger", "stretch": [{"phrase": "how to say honey in spanish", "link": "shown"},
                                                {"phrase": "guess the language", "link": "game"}],
           "tags": [], "yt_line": "", "ig_line": "", "fb_question": ""}
    r = S.build("tentongues", {"title": "Can you guess all 3 languages for 'honey'?", "word": "honey"}, Cli(out), {})
    assert r["main"] not in ("can you guess", "honey badger")
    assert [s["phrase"] for s in r["stretch"]] == ["how to say honey in spanish"]


def test_long_lines_end_on_a_sentence():
    assert S._line("How does a fridge work? " + "x " * 80, 60) == "How does a fridge work?"
    assert S._line("one very long sentence " * 10, 60) == ""


def test_one_word_overlap_is_not_enough_for_main_or_long_tags(monkeypatch):
    monkeypatch.setattr(S.lt, "autocomplete", lambda q, youtube=True: ["how many flights per day in the world",
                                                                      "how many flights did ingenuity make"])
    out = {"main": "how many flights", "stretch": [{"phrase": "how many flights per day in the world", "link": "x"}],
           "yt_line": "", "ig_line": "", "fb_question": "",
           "tags": ["how many flights per day in the world", "mars helicopter", "all 30 flights"]}
    r = S.build("escapevelocity", {"title": "How many flights can a 5-flight helicopter make?",
                                   "script": "Ingenuity, the Mars helicopter, was built for 5 flights and made 72."},
                Cli(out), {})
    assert r["main"] == "how many flights did ingenuity make" and r["stretch"] == []
    assert "how many flights per day in the world" not in r["yt_tags"] and "all 30 flights" not in r["yt_tags"]
    assert "mars helicopter" in r["yt_tags"]


def test_answer_from_outside_the_short_does_not_vouch():
    class C:
        def run(self, step, prompt, **kw):
            return [{"answers": [{"index": 0, "answer": "about 45,000 flights a day"},
                                 {"index": 1, "answer": "none"}]}]
    d = {"title": "How many flights can a 5-flight helicopter make?", "script": "Ingenuity made 72 flights on Mars."}
    assert S.verify(C(), d, ["how many flights per day in the world", "x"]) == set()
