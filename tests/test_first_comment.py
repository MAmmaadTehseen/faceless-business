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
