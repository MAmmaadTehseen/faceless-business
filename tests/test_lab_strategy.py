"""scripts/lab_strategy.py: weekly strategist. All HTTP, model, YouTube and DB access is mocked (SQLite fixture)."""
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import lab_strategy as S  # noqa: E402
import lab_trends as T  # noqa: E402

from pipeline.db import DB  # noqa: E402

NOW = datetime(2026, 12, 21, 1, 0, tzinfo=timezone.utc)


class Resp:
    def __init__(self, payload=None, text="", status=200):
        self.payload, self.text, self.status_code = payload, text, status

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


WIKI_PAGES = {"Al-Jazari": {}, "Astrolabe": {}, "Elephant clock": {}, "Mercury (disambiguation)": {"disambiguation": ""},
              "Banu Musa": {}, "Fanous": {}, "Sun": {}, "Jupiter": {}, "hello": {}, "goodbye": {}}
REDIRECTS = {"Ibn al-Razzaz al-Jazari": "Al-Jazari"}


def wiki(params):
    titles = params["titles"].split("|")
    redirects = [{"from": t, "to": REDIRECTS[t]} for t in titles if t in REDIRECTS]
    pages = []
    for t in titles:
        final = REDIRECTS.get(t, t)
        if final in WIKI_PAGES:
            pages.append({"title": final, "pageprops": WIKI_PAGES[final]})
        else:
            pages.append({"title": final, "missing": True})
    return {"query": {"redirects": redirects, "pages": pages}}


@pytest.fixture
def http(monkeypatch):
    calls = []

    def fake(url, params=None, timeout=10.0):
        calls.append((url, dict(params or {})))
        if url in (S.WIKI_API, S.WIKT_API):
            return Resp(wiki(params))
        if url == T.AUTOCOMPLETE:
            q = params["q"]
            return Resp([q, [f"{q} explained", f"{q} history"]])
        return Resp(status=404)
    monkeypatch.setattr(T, "_get", fake)
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    return calls


class FakeCli:
    def __init__(self, topics, labels=None):
        self.topics, self.labels, self.prompts = topics, labels or [], []

    def run(self, step, prompt, **kw):
        assert step == "lab_strategy"
        self.prompts.append(prompt)
        if kw["schema"] is S.FAMILY_SCHEMA:
            return {"labels": self.labels}, 0.0
        assert kw["schema"] is S.PROPOSE_SCHEMA
        return {"topics": self.topics}, 0.0


def add_post(db, key, cid, title, views, days_ago, platform="youtube"):
    t = (NOW - timedelta(days=days_ago)).isoformat()
    db.insert("content", {"id": cid, "channel": key, "kind": "short", "topic": title, "title": title,
                          "created_at": t})
    pub = db.insert("publications", {"content_id": cid, "platform": platform, "status": "live", "published_at": t,
                                     "platform_id": cid})
    db.insert("metrics", {"publication_id": pub["id"], "views": views // 2,
                          "captured_at": (NOW - timedelta(days=1)).isoformat()})
    db.insert("metrics", {"publication_id": pub["id"], "views": views, "captured_at": (NOW - timedelta(hours=2)).isoformat()})


# ---------- rules ----------
@pytest.mark.parametrize("text,reason", [
    ("Is music halal or haram?", "rulings"), ("Why Sunni and Shia differ", "sects"),
    ("The caliphate today and Gaza", "politics"), ("Signs of the Day of Judgement", "end-times"),
    ("The Quran predicted the Big Bang", "science in the Quran"), ("What the Prophet looked like", "depictions"),
    ("Life of Abu Bakr", "depictions")])
def test_islamheritage_banned_families(text, reason):
    assert S.banned_reason("islamheritage", text) == reason


def test_allowed_topics_and_other_channels():
    for ok in ("Al-Jazari's castle water clock: 1206 CE", "The astrolabe: 1,000 years of star maps",
               "Ramadan lanterns of Cairo"):
        assert S.banned_reason("islamheritage", ok) is None, ok
    assert S.banned_reason("whereitallbegan", "Where does the word God come from") is not None
    assert S.banned_reason("leomia", "Mia's hospital visit") == "series tone"
    assert S.banned_reason("tentongues", "thank you") == "not one word"
    assert S.banned_reason("tentongues", "hello") is None


# ---------- season ----------
def test_hijri_and_season():
    assert S.hijri_to_date(1448, 9, 1) == date(2027, 2, 8)
    ih = S.season("islamheritage", date(2027, 1, 1))
    assert any(e["event"].startswith("Ramadan begins") and e["date"] == "2027-02-08" for e in ih)
    assert all("angle" in e for e in ih)
    ev = S.season("escapevelocity", date(2026, 12, 1))
    assert {"Geminid meteor shower peak", "Quadrantid meteor shower peak / Earth at perihelion"} <= {e["event"] for e in ev}
    assert S.season("aishift", date(2026, 3, 1)) == []


# ---------- performance and learning ----------
def test_performance_family_stats_and_weights():
    db = DB()
    for n, v in enumerate([1100, 900, 1300]):
        add_post(db, "islamheritage", f"ih-lab-m{n}", f"How the elephant clock machine {n} works", v, 5 + n)
    for n, v in enumerate([44, 90, 167, 60]):
        add_post(db, "islamheritage", f"ih-lab-s{n}", f"Who was Ibn scholar {n}", v, 4 + n)
    add_post(db, "islamheritage", "ih-lab-new", "Fresh mosque", 5, 0.5)          # too young for the stats
    add_post(db, "islamheritage", "other-channel-lab-x", "x", 9999, 3)           # other channel? same key below
    db.update("content", {"id": "other-channel-lab-x"}, {"channel": "hiddenpowers"})
    posts = S.performance(db, "islamheritage", NOW)
    assert {p["id"] for p in posts} == {f"ih-lab-m{n}" for n in range(3)} | {f"ih-lab-s{n}" for n in range(4)} | {"ih-lab-new"}
    assert next(p for p in posts if p["id"] == "ih-lab-m0")["views"] == 1100   # newest snapshot, not the older one
    labels = S.label_families("islamheritage", posts, {}, None)
    stats, median = S.family_stats(posts, labels, NOW)
    assert median == 167
    m, s = stats["machines & inventions"], stats["scholar biographies"]
    assert m["n"] == 3 and m["ratio"] > 5 and m["weight"] == 2.0
    assert s["n"] == 4 and s["ratio"] < 0.5 and 0.5 <= s["weight"] < 1
    assert S.winners_losers(stats) == (["machines & inventions"], ["scholar biographies"])


def test_label_families_uses_memory_then_regex_then_model():
    posts = [{"id": "a", "title": "Why cats purr", "topic": ""}, {"id": "b", "title": "Zzz unknown", "topic": ""},
             {"id": "c", "title": "Something", "topic": ""}]
    cli = FakeCli([], labels=[{"index": 0, "family": "Odd Facts"}, {"index": 7, "family": "bad"}])
    got = S.label_families("hiddenpowers", posts, {"c": "remembered"}, cli)
    assert got == {"a": "pets", "b": "odd facts", "c": "remembered"}
    assert S.label_families("hiddenpowers", posts[1:2], {}, None) == {"b": "other"}


# ---------- sources ----------
def test_verify_pages_redirects_missing_disambiguation(http):
    got = S.verify_pages(["Ibn al-Razzaz al-Jazari", "Astrolabe", "Nope page", "Mercury (disambiguation)"])
    assert got == {"Ibn al-Razzaz al-Jazari": "https://en.wikipedia.org/wiki/Al-Jazari",
                   "Astrolabe": "https://en.wikipedia.org/wiki/Astrolabe"}


# ---------- end to end ----------
IH_TOPICS = [
    {"topic": "Al-Jazari's castle water clock: 1206 CE", "family": "machines & inventions", "hook_number": "1206",
     "source_title": "Ibn al-Razzaz al-Jazari", "demand_phrase": "islamic inventions", "why": "machines win"},
    {"topic": "Is it haram to draw?", "family": "rulings", "source_title": "Astrolabe"},
    {"topic": "Who was Ibn Sina?", "family": "scholar biographies", "source_title": "Astrolabe"},
    {"topic": "Made-up gadget of Baghdad", "family": "machines & inventions", "source_title": "Nope page"},
    {"topic": "Ramadan lanterns of Cairo (fanous)", "family": "ramadan heritage", "hook_number": "10th century",
     "source_title": "Fanous", "season_event": "Ramadan begins"},
    {"topic": "The astrolabe: 1,000 years of star maps", "family": "machines & inventions", "hook_number": "1,000",
     "source_title": "Astrolabe"},
]


def seed_ih(db):
    for n, v in enumerate([1100, 900, 1300]):
        add_post(db, "islamheritage", f"ih-lab-m{n}", f"How the elephant clock machine {n} works", v, 5 + n)
    for n, v in enumerate([44, 90, 167, 60]):
        add_post(db, "islamheritage", f"ih-lab-s{n}", f"Who was Ibn scholar {n}", v, 4 + n)
    viewer = [{"topic": "Tell us about the Alhambra", "comment_id": "c1", "platform": "youtube", "comment": "pls",
               "at": "2026-12-19T00:00:00+00:00", "status": "new"},
              {"topic": "Is music haram?", "comment_id": "c2", "platform": "youtube", "comment": "q",
               "at": "2026-12-19T00:00:00+00:00", "status": "new"},
              {"topic": "Who was Ibn Rushd?", "comment_id": "trend:1", "platform": "trends", "comment": "who was ibn rushd",
               "at": "2026-12-19T00:00:00+00:00", "status": "new"}]
    db.set_setting("topic_suggestions_islamheritage", viewer)
    return viewer


def test_run_channel_queues_ranks_and_dismisses(http):
    db = DB()
    viewer = seed_ih(db)
    cli = FakeCli(IH_TOPICS)
    state = S.run_channel(db, "islamheritage", now=NOW, dry_run=False, cli=cli, search_left=[0])
    items = db.setting("topic_suggestions_islamheritage")
    assert items[0] == viewer[0]                                       # viewer idea untouched, same place
    by = {i["topic"]: i for i in items}
    assert by["Is music haram?"]["status"] == "dismissed"              # viewer idea that breaks the rules
    assert by["Who was Ibn Rushd?"]["status"] == "dismissed"           # trend item of a loser family
    queued = [i for i in items if i["platform"] == "strategy"]
    assert [q["topic"] for q in queued][-1] == "Al-Jazari's castle water clock: 1206 CE"   # best LAST (offered first)
    assert {q["topic"] for q in queued} == {"Al-Jazari's castle water clock: 1206 CE",
                                            "The astrolabe: 1,000 years of star maps", "Ramadan lanterns of Cairo (fanous)"}
    for q in queued:
        assert q["status"] == "new" and q["comment_id"].startswith("strategy:") and "source: https://" in q["comment"]
    rej = {r["topic"]: r["reason"] for r in state["rejected"]}
    assert rej == {"Is it haram to draw?": "rulings", "Who was Ibn Sina?": "loser family",
                   "Made-up gadget of Baghdad": "no source page"}
    saved = db.setting("strategy_islamheritage")
    assert saved["winners"] == ["machines & inventions"] and saved["losers"] == ["scholar biographies"]
    assert set(saved) >= {"updated_at", "winners", "losers", "family_stats", "season", "queued", "dismissed", "notes"}
    assert "CHANNEL RULES" in cli.prompts[-1] and "no 'science in the Quran'" in cli.prompts[-1]
    # second week: same proposals are duplicates, nothing doubles
    S.run_channel(db, "islamheritage", now=NOW + timedelta(days=7), dry_run=False, cli=cli, search_left=[0])
    again = db.setting("topic_suggestions_islamheritage")
    assert len([i for i in again if i["platform"] == "strategy"]) == 3


def test_dry_run_writes_nothing_and_skips_search(http, monkeypatch):
    db = DB()
    seed_ih(db)
    before = db.setting("topic_suggestions_islamheritage")
    monkeypatch.setattr(S, "competitors", lambda *a, **k: pytest.fail("no search in dry runs"))
    state = S.run_channel(db, "islamheritage", now=NOW, dry_run=True, cli=FakeCli(IH_TOPICS), search_left=[10])
    assert state["queued"] and db.setting("topic_suggestions_islamheritage") == before
    assert db.setting("strategy_islamheritage") is None


def test_search_cap_and_quota(http, monkeypatch):
    db = DB()
    used = []
    monkeypatch.setattr(S, "competitors", lambda db, key, now, query=None: used.append(key) or [])
    left = [1]
    S.run_channel(db, "escapevelocity", now=NOW, dry_run=False, cli=FakeCli([]), search_left=left)
    S.run_channel(db, "hiddenpowers", now=NOW, dry_run=False, cli=FakeCli([]), search_left=left)
    assert used == ["escapevelocity"]
    assert "weekly call cap" in db.setting("strategy_hiddenpowers")["notes"][0]


def test_competitors_quota_short_makes_no_api_call(monkeypatch):
    from pipeline.publish import quota, youtube
    monkeypatch.setattr(quota, "reserve", lambda db, units, keep_reserve=0, **k: False)
    monkeypatch.setattr(youtube, "yt", lambda: pytest.fail("no API call when quota is short"))
    assert S.competitors(DB(), "escapevelocity", NOW) == []


def test_competitors_reads_views(monkeypatch):
    from pipeline.publish import quota, youtube
    booked = []
    monkeypatch.setattr(quota, "reserve", lambda db, units, keep_reserve=0, **k: booked.append((units, keep_reserve)) or True)

    class Call:
        def __init__(self, data):
            self.data = data

        def execute(self):
            return self.data

    class Api:
        def search(self):
            return type("S", (), {"list": lambda s, **k: Call({"items": [
                {"id": {"videoId": "v1"}, "snippet": {"title": "Space A", "channelTitle": "X"}},
                {"id": {"videoId": "v2"}, "snippet": {"title": "Space B", "channelTitle": "Y"}}]})})()

        def videos(self):
            return type("V", (), {"list": lambda s, **k: Call({"items": [
                {"id": "v1", "statistics": {"viewCount": "10"}}, {"id": "v2", "statistics": {"viewCount": "500"}}]})})()
    monkeypatch.setattr(youtube, "yt", lambda: Api())
    got = S.competitors(DB(), "escapevelocity", NOW)
    assert [c["title"] for c in got] == ["Space B", "Space A"] and booked == [(101, 3000)]


def test_tentongues_words_use_wiktionary(http):
    db = DB()
    cli = FakeCli([{"topic": "Hello", "family": "greetings & phrases"}, {"topic": "thank you", "family": "x"},
                   {"topic": "zzzq", "family": "x"}, {"topic": "goodbye", "family": "greetings & phrases"}])
    S.run_channel(db, "tentongues", now=NOW, dry_run=False, cli=cli, search_left=[0])
    q = [i["topic"] for i in db.setting("topic_suggestions_tentongues")]
    assert set(q) == {"hello", "goodbye"}
    assert any(u == S.WIKT_API for u, _ in http)


def test_cartoons_need_no_source_page(http):
    db = DB()
    cli = FakeCli([{"topic": "Leo turns Rex's cake trick around at the picnic", "family": "bullies backfire"},
                   {"topic": "Mia at the hospital", "family": "x"}])
    S.run_channel(db, "leomia", now=NOW, dry_run=False, cli=cli, search_left=[0])
    q = [i["topic"] for i in db.setting("topic_suggestions_leomia")]
    assert q == ["Leo turns Rex's cake trick around at the picnic"]


def test_stale_strategy_items_drop_and_rescore():
    old = {"topic": "old idea", "platform": "strategy", "status": "new", "at": "2026-11-01T00:00:00+00:00",
           "family": "a", "score": 1, "base": 1}
    keep = {"topic": "kept idea", "platform": "strategy", "status": "new", "at": "2026-12-15T00:00:00+00:00",
            "family": "a", "score": 1, "base": 1}
    new = {"topic": "new idea", "platform": "strategy", "status": "new", "at": NOW.isoformat(), "family": "b",
           "score": 1.5, "base": 1.5}
    out, _ = S.apply_queue("escapevelocity", [old, keep], [new], {"a": 2.0}, [], NOW)
    assert [i["topic"] for i in out] == ["new idea", "kept idea"] and out[-1]["score"] == 2.0


def test_report_and_jarvis_text():
    res = {"islamheritage": {"posts": 7, "channel_median": 167, "winners": ["machines & inventions"],
                             "losers": ["scholar biographies"], "family_stats": {}, "season": [], "demand_top": [],
                             "competitors": [], "queued": [{"topic": "Astrolabe", "family": "m", "score": 2,
                                                            "comment": "c"}], "dismissed": [], "rejected": [],
                             "notes": []},
           "pets": {"error": "RuntimeError"}}
    md = S.report_md(res, NOW, True)
    assert "dry run" in md and "1. Astrolabe" in md and "Failed" in md
    assert S.jarvis_text(res) == ("islamheritage: +1; up: machines & inventions; down: scholar biographies. "
                                  "Top: Astrolabe\npets: failed")


def test_main_gate_and_no_jarvis_on_dry_run(http, monkeypatch, tmp_path):
    db = DB()
    monkeypatch.setattr("pipeline.db.DB", lambda: db)
    called = []
    monkeypatch.setattr(S, "run", lambda *a, **k: called.append(k) or {})
    from pipeline.publish import jarvis
    monkeypatch.setattr(jarvis, "report", lambda *a, **k: called.append("jarvis"))
    assert S.main(["run", "--report", str(tmp_path)]) == 0 and called == []        # disabled by default
    assert S.main(["run", "--dry-run", "--report", str(tmp_path)]) == 0
    assert called and "jarvis" not in called and (tmp_path / "report.md").exists()
    db.set_setting("lab_strategy_enabled", True)
    called.clear()
    assert S.main(["run", "--report", str(tmp_path)]) == 0 and called[-1] == "jarvis"


def test_false_positives_and_money_claims():
    assert S.banned_reason("islamheritage", "The astrolabe of al-Sufi: the first drawing of a galaxy") is None
    assert S.banned_reason("islamheritage", "What is Sufism?") == "sects"
    assert S.banned_reason("aishift", "How to use ChatGPT to make money") is not None


def test_season_bonus_only_for_calendar_events(http):
    db = DB()
    cli = FakeCli([{"topic": "Why shivering warms you", "family": "body & nature", "source_title": "Sun",
                    "season_event": "winter cold snap"},
                   {"topic": "Why Jupiter has no solid surface", "family": "planets", "source_title": "Jupiter",
                    "season_event": "December solstice"}])
    state = S.run_channel(db, "escapevelocity", now=NOW - timedelta(days=5), dry_run=True, cli=cli, search_left=[0])
    by = {q["topic"]: q["comment"] for q in state["queued"]}
    assert "season:" not in by["Why shivering warms you"] and "season: December solstice" in by["Why Jupiter has no solid surface"]


def test_regex_family_overrides_model_label(http):
    db = DB()
    cli = FakeCli([{"topic": "How does GPS know where you are?", "family": "body & nature", "source_title": "Sun"}])
    state = S.run_channel(db, "howitworksdrawn", now=NOW, dry_run=True, cli=cli, search_left=[0])
    assert state["queued"][0]["family"] == "electronics & signals"


def test_family_regex_edge_cases():
    assert S.regex_family("islamheritage", "Ibn Khaldun: the historian who invented social science") == "scholar biographies"
    assert S.regex_family("hiddenpowers", "Bats fly at 160 km/h, the fastest level flight") == "speed & strength"
