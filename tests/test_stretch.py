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
        assert step == "lab_stretch"
        self.prompts.append(prompt)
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
