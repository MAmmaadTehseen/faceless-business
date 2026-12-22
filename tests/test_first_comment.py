"""Question first-comments on new Shorts. All mocked."""
from datetime import datetime, timedelta, timezone

from pipeline.common import Channel
from pipeline.db import DB
from pipeline.publish import first_comment as fc, youtube


class FakeYT:
    def __init__(self, sent): self.sent = sent
    def commentThreads(self): return self
    def insert(self, part, body): self.sent.append(body["snippet"]); return self
    def execute(self): return {"id": "x"}


def _short(db, key, n, when, parent=None):
    db.insert("content", {"id": f"{key}-{n}", "channel": key, "kind": "short", "topic": "t", "title": "T", "status": "published",
                          "parent_id": parent})
    db.insert("publications", {"content_id": f"{key}-{n}", "platform": "youtube", "platform_id": f"v{n}", "status": "live",
                               "publish_at": when.isoformat()})


def test_question_posted_once_on_public_standalone_shorts_only(monkeypatch):
    db = DB()
    now = datetime.now(timezone.utc)
    _short(db, "worldinnumbers", 1, now - timedelta(hours=2))
    _short(db, "worldinnumbers", 2, now + timedelta(hours=5))          # scheduled, not public yet
    _short(db, "worldinnumbers", 3, now - timedelta(hours=1), parent="long")  # child: gets the link comment instead
    sent = []
    monkeypatch.setattr(youtube, "yt", lambda: FakeYT(sent))
    ch = Channel("worldinnumbers")
    assert fc.ask_questions(db, ch, now) == 1
    assert fc.ask_questions(db, ch, now) == 0
    assert sent[0]["videoId"] == "v1" and sent[0]["topLevelComment"]["snippet"]["textOriginal"] in fc.QUESTIONS["worldinnumbers"]


def test_question_skipped_when_quota_tight_or_disabled(monkeypatch):
    db = DB()
    now = datetime.now(timezone.utc)
    _short(db, "hiddenpowers", 1, now - timedelta(hours=1))
    monkeypatch.setattr(youtube, "yt", lambda: (_ for _ in ()).throw(AssertionError("no call")))
    db.set_setting("question_comments_enabled", False)
    assert fc.ask_questions(db, Channel("hiddenpowers"), now) == 0
    db.set_setting("question_comments_enabled", True)
    db.set_setting("youtube_quota_units_per_day", 3000)
    assert fc.ask_questions(db, Channel("hiddenpowers"), now) == 0


def test_link_comment_starts_with_a_question():
    t = fc.link_question(Channel("tentongues"), "abc", "Hear the word in all ten languages: WATER\nhttps://youtu.be/x")
    q, rest = t.split("\n\n", 1)
    assert q in fc.QUESTIONS["tentongues"] and rest.startswith("Hear the word")
    assert fc.link_question(Channel("futurework"), "abc", "link") == "link"


class FakeYT2:
    """commentThreads.insert/list + comments.update, recording every call."""
    def __init__(self, calls, existing=None): self.calls, self.existing, self._op = calls, existing or [], None
    def commentThreads(self): self._kind = "threads"; return self
    def comments(self): self._kind = "comments"; return self
    def insert(self, part, body): self._op = ("insert", body["snippet"]); return self
    def update(self, part, body): self._op = ("update", body); return self
    def list(self, **kw): self._op = ("list", kw); return self
    def execute(self):
        self.calls.append(self._op)
        if self._op[0] == "insert":
            return {"id": "t1", "snippet": {"topLevelComment": {"id": "c1"}}}
        if self._op[0] == "list":
            return {"items": [{"snippet": {"topLevelComment": {"id": "old1", "snippet": {"textOriginal": t}}}} for t in self.existing]}
        return {}


def _article(db, cid, slug):
    db.insert("articles", {"id": cid, "content_id": cid, "channel": "worldinnumbers", "slug": slug, "title": "A"})


def test_question_carries_read_more_when_article_exists_and_saves_comment_id(monkeypatch):
    db = DB()
    now = datetime.now(timezone.utc)
    _short(db, "worldinnumbers", 1, now - timedelta(hours=2))
    _article(db, "worldinnumbers-1", "big-number")
    calls = []
    monkeypatch.setattr(youtube, "yt", lambda: FakeYT2(calls))
    assert fc.ask_questions(db, Channel("worldinnumbers"), now) == 1
    text = calls[0][1]["topLevelComment"]["snippet"]["textOriginal"]
    q, more = text.split("\n\n")
    assert q in fc.QUESTIONS["worldinnumbers"] and more == "Read more: https://hub.ammaad.online/a/big-number"
    assert db.setting(fc.DONE + "v1")["comment_id"] == "c1"
    assert fc.add_read_more(db, Channel("worldinnumbers"), "v1", "https://hub.ammaad.online/a/big-number") == "done"
    assert len(calls) == 1


def test_add_read_more_edits_the_existing_question_once(monkeypatch):
    db = DB()
    now = datetime.now(timezone.utc)
    _short(db, "worldinnumbers", 1, now - timedelta(hours=2))
    calls = []
    monkeypatch.setattr(youtube, "yt", lambda: FakeYT2(calls))
    fc.ask_questions(db, Channel("worldinnumbers"), now)
    q = db.setting(fc.DONE + "v1")["question"]
    url = "https://hub.ammaad.online/a/x"
    assert fc.add_read_more(db, Channel("worldinnumbers"), "v1", url, now) == "updated"
    assert fc.add_read_more(db, Channel("worldinnumbers"), "v1", url, now) == "done"
    ups = [c for c in calls if c[0] == "update"]
    assert len(ups) == 1 and ups[0][1] == {"id": "c1", "snippet": {"textOriginal": f"{q}\n\nRead more: {url}"}}


def test_add_read_more_finds_a_legacy_question_without_saved_id(monkeypatch):
    db = DB()
    now = datetime.now(timezone.utc)
    _short(db, "worldinnumbers", 1, now - timedelta(hours=2))
    db.set_setting(fc.DONE + "v1", {"attempted_at": now.isoformat(), "question": "Did that number surprise you?"})
    calls = []
    monkeypatch.setattr(youtube, "yt", lambda: FakeYT2(calls, existing=["nice", "Did that number surprise you?"]))
    assert fc.add_read_more(db, Channel("worldinnumbers"), "v1", "https://hub.ammaad.online/a/x", now) == "updated"
    assert [c[0] for c in calls] == ["list", "update"] and calls[1][1]["id"] == "old1"


def test_add_read_more_posts_combined_when_no_question_yet_and_waits_if_not_public(monkeypatch):
    db = DB()
    now = datetime.now(timezone.utc)
    _short(db, "worldinnumbers", 1, now - timedelta(hours=1))
    _short(db, "worldinnumbers", 2, now + timedelta(hours=3))
    calls = []
    monkeypatch.setattr(youtube, "yt", lambda: FakeYT2(calls))
    ch = Channel("worldinnumbers")
    assert fc.add_read_more(db, ch, "v2", "https://hub.ammaad.online/a/y", now) == "pending"
    assert fc.add_read_more(db, ch, "v1", "https://hub.ammaad.online/a/x", now) == "posted"
    assert len(calls) == 1 and calls[0][1]["topLevelComment"]["snippet"]["textOriginal"].endswith("Read more: https://hub.ammaad.online/a/x")
    assert db.setting(fc.DONE + "v1")["comment_id"] == "c1"
    assert fc.ask_questions(db, ch, now) == 0      # never a second comment


def test_add_read_more_waits_when_quota_is_tight(monkeypatch):
    db = DB()
    now = datetime.now(timezone.utc)
    _short(db, "worldinnumbers", 1, now - timedelta(hours=1))
    db.set_setting(fc.DONE + "v1", {"question": "Q?", "comment_id": "c9"})
    db.set_setting("youtube_quota_units_per_day", 3000)
    monkeypatch.setattr(youtube, "yt", lambda: (_ for _ in ()).throw(AssertionError("no call")))
    assert fc.add_read_more(db, Channel("worldinnumbers"), "v1", "https://hub.ammaad.online/a/x", now) == "quota"
    assert not db.setting(fc.READ_MORE + "v1")


def test_puzzle_answer_replies_under_our_question_once_after_a_day(monkeypatch):
    db = DB()
    now = datetime.now(timezone.utc)
    for n, hours, script in ((1, 22, "ANSWER: level 1: shadow B."), (2, 5, "ANSWER: too early."), (3, 30, "Not a puzzle.")):
        _short(db, "pets", n, now - timedelta(hours=hours))
        db.update("content", {"id": f"pets-{n}"}, {"script": script})
    db.set_setting(fc.DONE + "v1", {"question": "Did you get it?", "comment_id": "q1"})
    calls = []
    monkeypatch.setattr(youtube, "yt", lambda: FakeYT2(calls))
    assert fc.post_answers(db, Channel("pets"), now) == 1
    assert calls == [("insert", {"parentId": "q1", "textOriginal": "\u2705 ANSWER: level 1: shadow B."})]
    assert db.setting(fc.ANSWERED + "v1")["parent"] == "q1"
    assert fc.post_answers(db, Channel("pets"), now) == 0 and len(calls) == 1
    db.set_setting("puzzle_answers_enabled", False)
    assert fc.post_answers(db, Channel("pets"), now + timedelta(hours=20)) == 0


def test_race_shorts_ask_for_names():
    import pytest as _p
    db = DB()
    now = datetime.now(timezone.utc)
    db.insert("content", {"id": "pets-r1", "channel": "pets", "kind": "short", "topic": "t", "title": "T", "status": "published",
                          "script": "RACE: life ..."})
    db.insert("publications", {"content_id": "pets-r1", "platform": "youtube", "platform_id": "vr1", "status": "live",
                               "publish_at": (now - timedelta(hours=1)).isoformat()})
    sent = []
    mp = _p.MonkeyPatch(); mp.setattr(youtube, "yt", lambda: FakeYT(sent))
    try:
        assert fc.ask_questions(db, Channel("pets"), now) == 1
    finally:
        mp.undo()
    assert sent[0]["topLevelComment"]["snippet"]["textOriginal"] in fc.RACE_QUESTIONS
