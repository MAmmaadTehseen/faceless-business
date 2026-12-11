"""10-minute comment poll: cheap change detection, quota ledger, only new ids stored. All mocked."""
from datetime import datetime, timedelta, timezone

import pytest

from pipeline import comment_poll as cp
from pipeline.common import Channel
from pipeline.db import DB
from pipeline.publish import meta, youtube


class R:
    def __init__(self, d): self.d = d
    def json(self): return self.d


@pytest.fixture
def db(monkeypatch):
    db = DB()
    for i, plat in enumerate(("youtube", "instagram", "facebook")):
        db.insert("content", {"id": f"ev-{plat}", "channel": "escapevelocity", "kind": "short", "topic": "t", "title": "T", "status": "published"})
        db.insert("publications", {"content_id": f"ev-{plat}", "platform": plat, "platform_id": f"{plat[:2]}1", "status": "live"})
    monkeypatch.setattr(youtube, "use_channel", lambda ch: None)
    monkeypatch.setattr(meta, "use_channel", lambda ch: None)
    return db


def test_instagram_reads_comments_only_when_count_grows(db, monkeypatch):
    ch = Channel("escapevelocity")
    monkeypatch.setattr(meta, "ig_configured", lambda: True)
    monkeypatch.setattr(meta, "_ig_tok", lambda: "t")
    monkeypatch.setenv("META_IG_USER_ID_ESCAPEVELOCITY", "u")
    counts = {"n": 0}
    monkeypatch.setattr(cp.requests, "get", lambda *a, **k: R({"data": [{"id": "in1", "comments_count": counts["n"]}]}))
    reads = []
    monkeypatch.setattr(meta, "ig_comments", lambda m: reads.append(m) or [{"platform_comment_id": "c1", "text": "wow", "is_own": False}])
    t0 = datetime(2026, 12, 11, 8, 0, tzinfo=timezone.utc)
    hours = lambda n: t0 + timedelta(hours=n)
    assert cp.poll_instagram(db, ch, hours(0)) == 0 and reads == []
    counts["n"] = 1
    assert cp.poll_instagram(db, ch, hours(2)) == 1 and reads == ["in1"]
    assert cp.poll_instagram(db, ch, hours(4)) == 0 and reads == ["in1"]  # unchanged count: no read
    assert db.one("comments", {"platform_comment_id": "c1"})["reply_status"] == "new"


def test_instagram_poll_at_most_every_two_hours(db, monkeypatch):
    ch = Channel("escapevelocity")
    monkeypatch.setattr(meta, "ig_configured", lambda: True)
    monkeypatch.setattr(meta, "_ig_tok", lambda: "t")
    monkeypatch.setenv("META_IG_USER_ID_ESCAPEVELOCITY", "u")
    calls = []
    monkeypatch.setattr(cp.requests, "get", lambda *a, **k: calls.append(1) or R({"data": []}))
    t0 = datetime(2026, 12, 11, 8, 0, tzinfo=timezone.utc)
    cp.poll_instagram(db, ch, t0)
    cp.poll_instagram(db, ch, t0 + timedelta(minutes=10))
    cp.poll_instagram(db, ch, t0 + timedelta(minutes=90))
    assert len(calls) == 1
    cp.poll_instagram(db, ch, t0 + timedelta(minutes=120))
    assert len(calls) == 2


def test_facebook_uses_one_reels_call(db, monkeypatch):
    ch = Channel("escapevelocity")
    monkeypatch.setattr(meta, "fb_configured", lambda: True)
    monkeypatch.setattr(meta, "_tok", lambda: "t")
    monkeypatch.setenv("META_PAGE_ID_ESCAPEVELOCITY", "p")
    urls = []
    monkeypatch.setattr(cp.requests, "get", lambda url, **k: urls.append(url) or R({"data": [{"id": "fa1", "comments": {"summary": {"total_count": 2}}}]}))
    monkeypatch.setattr(meta, "fb_comments", lambda v: [{"platform_comment_id": "f1", "text": "a", "is_own": False},
                                                        {"platform_comment_id": "f2", "text": "ours", "is_own": True}])
    assert cp.poll_facebook(db, ch) == 1 and urls[0].endswith("/p/video_reels")
    assert {c["platform_comment_id"] for c in db.select("comments")} == {"f1"}


def test_youtube_poll_books_quota_and_waits_30_minutes(db, monkeypatch):
    ch = Channel("escapevelocity")
    monkeypatch.setattr(youtube, "configured", lambda: True)
    monkeypatch.setattr(youtube, "auth_failed", lambda c: False)
    calls = []
    monkeypatch.setattr(youtube, "channel_threads", lambda: calls.append(1) or [
        ("yo1", [{"platform_comment_id": "own", "text": "Full video", "is_own": True},
                 {"platform_comment_id": "own.v", "text": "thanks!", "is_own": False}]),
        ("unknown-video", [{"platform_comment_id": "x", "text": "?", "is_own": False}])])
    now = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
    assert cp.poll_youtube(db, ch, now) == 1
    assert cp.poll_youtube(db, ch, now + timedelta(minutes=10)) == 0 and len(calls) == 1
    assert cp.poll_youtube(db, ch, now + timedelta(minutes=31)) == 0 and len(calls) == 2  # already stored
    assert db.select("quota_log")[0]["units"] == 4


def test_youtube_poll_skips_when_quota_tight(db, monkeypatch):
    ch = Channel("escapevelocity")
    monkeypatch.setattr(youtube, "configured", lambda: True)
    monkeypatch.setattr(youtube, "auth_failed", lambda c: False)
    monkeypatch.setattr(youtube, "channel_threads", lambda: pytest.fail("must not read"))
    db.set_setting("youtube_quota_units_per_day", 2500)  # below the 3000 kept for uploads
    assert cp.poll_youtube(db, ch, datetime.now(timezone.utc)) == 0


def test_main_engages_only_channels_with_news_or_approvals(db, monkeypatch):
    monkeypatch.setattr(cp, "poll_channel", lambda d, ch, now=None: 1 if ch.key == "tentongues" else 0)
    pub = db.select("publications", {"platform": "youtube"})[0]
    db.insert("comments", {"publication_id": pub["id"], "platform": "youtube", "platform_comment_id": "a1", "text": "x",
                           "reply_status": "approved", "draft_reply": "ok"})
    seen = []
    monkeypatch.setattr(cp.engage, "engage_channel", lambda d, ch, draft=True: seen.append(ch.key))
    monkeypatch.setattr("sys.argv", ["comment_poll"])
    cp.main()
    assert seen == ["escapevelocity", "tentongues"]
