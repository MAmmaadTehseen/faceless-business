"""scripts/lab_trends.py: free search-demand topic feed. All HTTP, model and DB access is mocked (SQLite fixture)."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import lab_trends as T  # noqa: E402

from pipeline.db import DB  # noqa: E402

NOW = datetime(2026, 12, 16, 2, 30, tzinfo=timezone.utc)

RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:ht="https://trends.google.com/trending/rss" version="2.0"><channel><title>Daily Search Trends</title>
<item><title>geminid meteor shower</title><ht:approx_traffic>500000+</ht:approx_traffic>
<ht:news_item><ht:news_item_title>Geminids peak tonight</ht:news_item_title></ht:news_item></item>
<item><title>ufc rankings</title></item>
</channel></rss>"""

WIKI = {"items": [{"articles": [{"article": "Main_Page", "views": 9}, {"article": "Special:Search", "views": 8},
                                {"article": "Killing_of_Someone", "views": 7}, {"article": "James_Webb_Space_Telescope",
                                                                                "views": 6}]}]}


class Resp:
    def __init__(self, payload=None, text="", status=200):
        self.payload, self.text, self.status_code = payload, text, status

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


AC = {
    "how many earths": ["how many earths", "how many earths can fit in the sun", "how many earths fit in jupiter",
                        "how many earths song"],
    "why is space": ["why is space black", "why is space black in hindi", "why is space silent"],
    "how to say": ["how to say hello in korean", "how to say thank you in japanese", "how to say water in german"],
    "in different languages": ["hello in different languages", "beautiful in different languages funny"],
    "islamic golden age": ["islamic golden age inventions", "islamic golden age politics"],
    "who was ibn": ["who was ibn sina", "who was ibn al haytham"],
    "oldest mosque": ["oldest mosque in the world", "is it haram to visit the oldest mosque"],
}


@pytest.fixture
def http(monkeypatch):
    calls = []

    def fake(url, params=None, timeout=10.0):
        calls.append((url, dict(params or {})))
        if url == T.AUTOCOMPLETE:
            q = params["q"]
            return Resp([q, AC.get(q, [])])
        if url == T.TRENDS_RSS:
            return Resp(text=RSS)
        if "wikimedia" in url:
            return Resp(WIKI)
        return Resp(status=404)
    monkeypatch.setattr(T, "_get", fake)
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    return calls


# ---------- parsing ----------
def test_parse_autocomplete_handles_both_shapes_and_junk():
    assert T.parse_autocomplete(["q", ["How Many  Earths", "how many earths", ["x y", 0]]]) == ["how many earths", "x y"]
    assert T.parse_autocomplete({"bad": 1}) == [] and T.parse_autocomplete(["q"]) == []


def test_parse_trends_rss_and_wiki():
    items = T.parse_trends_rss(RSS)
    assert items[0] == {"title": "geminid meteor shower", "news": ["Geminids peak tonight"]}
    assert T.parse_trends_rss("<not xml") == []
    assert T.parse_wiki_top(WIKI) == ["James Webb Space Telescope"]
    assert T.parse_wiki_top({}) == []


def test_autocomplete_sends_youtube_and_us_params(http):
    assert T.autocomplete("how many earths")[0] == "how many earths"
    url, params = http[-1]
    assert params["ds"] == "yt" and params["gl"] == "us" and params["client"] == "firefox"
    T.autocomplete("why is space", youtube=False)
    assert "ds" not in http[-1][1]


def test_autocomplete_fails_soft(monkeypatch):
    def boom(*a, **k):
        raise ConnectionError("down")
    monkeypatch.setattr(T, "_get", boom)
    assert T.autocomplete("x") == [] and T.trends_rss() == [] and T.wiki_top(1) == []


# ---------- filters ----------
def test_niche_filter_keeps_on_topic_and_drops_junk(http):
    cands = T.gather("escapevelocity", {"trends": T.parse_trends_rss(RSS), "wiki": ["James Webb Space Telescope",
                                                                                     "Anthony Joshua"]},
                     cfg={"trend_seeds": ["how many earths", "why is space"]})
    phrases = [c["phrase"] for c in cands]
    assert "how many earths can fit in the sun" in phrases and "why is space silent" in phrases
    assert "geminid meteor shower" in phrases and "james webb space telescope" in phrases
    assert "ufc rankings" not in phrases and "anthony joshua" not in phrases
    assert not any("song" in p or "hindi" in p for p in phrases)
    assert all(c["hits"] >= 1 for c in cands)


def test_islam_heritage_exclusions():
    for bad in ("islamic golden age politics", "is it haram to visit", "sunni and shia history", "who was the prophet",
                "hadith about knowledge", "gaza mosque", "history of the companions", "who was umar",
                "dr israr ahmed lecture", "life of muhammad", "who was ibn taymiyyah",
                "islamic golden age myth"):
        assert not T.allowed("islamheritage", bad), bad
    for ok in ("who was ibn sina", "oldest mosque in the world", "house of wisdom baghdad",
               "who was muhammad ibn musa al khwarizmi"):
        assert T.allowed("islamheritage", ok), ok
    # religion stays off the other channels entirely
    assert not T.allowed("whereitallbegan", "where does the word allah come from")


def test_islam_candidates_filtered(http):
    cands = T.gather("islamheritage", {}, cfg={"trend_seeds": ["islamic golden age", "oldest mosque"]})
    phrases = [c["phrase"] for c in cands]
    assert "islamic golden age inventions" in phrases and "oldest mosque in the world" in phrases
    assert not any("politics" in p or "haram" in p for p in phrases)


def test_tentongues_extracts_single_words(http):
    words = T.gather_words(["how to say", "in different languages"])
    topics = [w["topic"] for w in words]
    assert {"hello", "water", "beautiful"} <= set(topics)
    assert "thank" not in topics      # 'thank you' is two words; the chant engine only takes one
    assert all(w["phrase"] for w in words)


# ---------- model filter ----------
class FakeCli:
    def __init__(self, picks):
        self.picks, self.prompts = picks, []

    def run(self, step, prompt, **kw):
        assert step == "lab_trends" and kw["schema"] is T.PICK_SCHEMA
        self.prompts.append(prompt)
        return {"picks": self.picks}, 0.0


def test_llm_picks_validates_honesty_and_rules():
    cands = [{"phrase": "how many earths can fit in the sun", "source": "youtube-search"},
             {"phrase": "why is space silent", "source": "youtube-search"},
             {"phrase": "who was ibn sina", "source": "google-search"}]
    cli = FakeCli([{"index": 0, "topic": "How many Earths can fit in the Sun?"},
                   {"index": 1, "topic": "Top 10 celebrity breakups"},           # not about the searched words
                   {"index": 0, "topic": "duplicate index"},
                   {"index": 9, "topic": "out of range question"}])
    got = T.llm_picks(cli, "escapevelocity", {"name": "Escape Velocity"}, cands)
    assert got == [{"phrase": cands[0]["phrase"], "topic": "How many Earths can fit in the Sun?",
                    "source": "youtube-search"}]
    cli = FakeCli([{"index": 2, "topic": "Who was Ibn Sina, the prophet's doctor?"}])
    assert T.llm_picks(cli, "islamheritage", {"name": "Islam Heritage"}, cands) == []
    assert "Strict rules" in cli.prompts[0]


def test_llm_failure_falls_back_to_keywords(http):
    class Broken:
        def run(self, *a, **k):
            raise RuntimeError("gateway down")
    db = DB()
    added = T.fill_channel(db, "escapevelocity", {}, cli=Broken(), now=NOW)
    assert added and all(a["topic"].endswith("?") for a in added)


# ---------- dedupe, cap, writing ----------
def test_fill_writes_engage_shape_dedupes_and_caps(http, monkeypatch):
    db = DB()
    existing = [{"topic": "How many Earths can fit in the Sun", "comment_id": "c1", "platform": "youtube",
                 "comment": "do earths in sun", "at": "2026-12-10T00:00:00+00:00", "status": "new"}]
    db.set_setting("topic_suggestions_escapevelocity", existing)
    db.set_setting("lab_trends_per_day", 2)
    added = T.fill_channel(db, "escapevelocity", {}, use_llm=False, now=NOW)
    items = db.setting("topic_suggestions_escapevelocity")
    assert len(added) == 2 and items[0] == existing[0] and items[1:] == added
    for a in added:
        assert set(a) == {"topic", "comment_id", "platform", "comment", "at", "status"}
        assert a["platform"] == "trends" and a["status"] == "new" and a["comment_id"].startswith("trend:")
        assert a["at"].startswith("2026-12-16")
        assert "earths can fit in the sun" not in a["topic"].lower()   # viewer already asked for it
    # second run the same day: cap reached, nothing new
    assert T.fill_channel(db, "escapevelocity", {}, use_llm=False, now=NOW) == []
    # next day: the same phrases are duplicates of what is already in the box
    again = T.fill_channel(db, "escapevelocity", {}, use_llm=False, now=NOW + timedelta(days=1))
    assert not ({a["comment"] for a in again} & {a["comment"] for a in added})


def test_posted_and_used_topics_are_skipped(http, monkeypatch):
    db = DB()
    monkeypatch.setattr(T, "posted_topics", lambda db, key: ["Why is space black?"])
    monkeypatch.setattr(T, "used_topics", lambda key: ["How many Earths fit in Jupiter"])
    added = T.fill_channel(db, "escapevelocity", {}, use_llm=False, now=NOW)
    topics = [a["topic"].lower() for a in added]
    assert "why is space black?" not in topics and not any("jupiter" in t for t in topics)


def test_tentongues_skips_used_words(http, monkeypatch):
    db = DB()
    monkeypatch.setattr(T, "used_topics", lambda key: ["hello", "water"])
    added = T.fill_channel(db, "tentongues", {}, now=NOW)
    assert added and {a["topic"] for a in added}.isdisjoint({"hello", "water"})
    assert all(a["topic"].isalpha() for a in added)


def test_dry_run_writes_nothing(http):
    db = DB()
    added = T.fill_channel(db, "escapevelocity", {}, use_llm=False, dry_run=True, now=NOW)
    assert added and db.setting("topic_suggestions_escapevelocity") is None


def test_prune_drops_stale_trends_before_viewer_items():
    old = (NOW - timedelta(days=20)).isoformat()
    items = [{"topic": "stale", "platform": "trends", "status": "new", "at": old},
             {"topic": "used trend", "platform": "trends", "status": "used", "at": old}]
    items += [{"topic": f"viewer {n}", "platform": "youtube", "status": "new", "at": NOW.isoformat()} for n in range(49)]
    items += [{"topic": "fresh trend", "platform": "trends", "status": "new", "at": NOW.isoformat()}]
    out = T.prune(items, NOW)
    topics = [i["topic"] for i in out]
    assert "stale" not in topics and len(out) == 50 and "viewer 0" in topics and "fresh trend" in topics


def test_disabled_gate_does_nothing(http, monkeypatch):
    db = DB()
    called = []
    monkeypatch.setattr(T, "fill", lambda *a, **k: called.append(1) or {})
    monkeypatch.setattr("pipeline.db.DB", lambda: db)
    assert T.main(["fill"]) == 0 and called == []
    db.set_setting("lab_trends_enabled", True)
    db.set_setting("lab_paused", True)
    assert T.main(["fill"]) == 0 and called == []
    db.set_setting("lab_paused", False)
    assert T.main(["fill", "--channel", "hiddenpowers", "--no-llm"]) == 0 and called == [1]


def test_wordless_channels_are_skipped(http):
    assert T.fill(DB(), ["leomia", "pets"], use_llm=False) == {}
