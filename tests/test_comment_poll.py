"""3-minute comment poll: cheap change detection, quota ledger, only new ids stored. All mocked."""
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
    assert cp.poll_instagram(db, ch) == 0 and reads == []
    counts["n"] = 1
    assert cp.poll_instagram(db, ch) == 1 and reads == ["in1"]
    assert cp.poll_instagram(db, ch) == 0 and reads == ["in1"]  # unchanged count: no read
    assert db.one("comments", {"platform_comment_id": "c1"})["reply_status"] == "new"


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


def test_youtube_full_read_books_quota_and_waits_two_hours(db, monkeypatch):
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
    assert cp.poll_youtube(db, ch, now + timedelta(minutes=120)) == 0 and len(calls) == 2  # already stored
    assert db.select("quota_log")[0]["units"] == 4


def test_youtube_poll_skips_when_quota_tight(db, monkeypatch):
    ch = Channel("escapevelocity")
    monkeypatch.setattr(youtube, "configured", lambda: True)
    monkeypatch.setattr(youtube, "auth_failed", lambda c: False)
    monkeypatch.setattr(youtube, "channel_threads", lambda: pytest.fail("must not read"))
    db.set_setting("youtube_quota_units_per_day", 2500)  # below the 3000 kept for uploads
    assert cp.poll_youtube(db, ch, datetime.now(timezone.utc)) == 0


def test_main_engages_only_channels_with_news_or_approvals(db, monkeypatch):
    monkeypatch.setattr(cp, "poll_channel", lambda d, ch, now=None, growth=None: 1 if ch.key == "tentongues" else 0)
    pub = db.select("publications", {"platform": "youtube"})[0]
    db.insert("comments", {"publication_id": pub["id"], "platform": "youtube", "platform_comment_id": "a1", "text": "x",
                           "reply_status": "approved", "draft_reply": "ok"})
    seen = []
    monkeypatch.setattr(cp.engage, "engage_channel", lambda d, ch, draft=True: seen.append(ch.key))
    monkeypatch.setattr("sys.argv", ["comment_poll"])
    cp.main()
    assert seen == ["escapevelocity", "tentongues"]


def _yt(monkeypatch, counts, rows):
    monkeypatch.setattr(youtube, "configured", lambda: True)
    monkeypatch.setattr(youtube, "auth_failed", lambda c: False)
    asked, read = [], []
    monkeypatch.setattr(youtube, "stats", lambda ids: asked.append(sorted(ids)) or {i: {"comments": counts[i]} for i in ids if i in counts})
    monkeypatch.setattr(youtube, "comments", lambda v: read.append(v) or rows.get(v, []))
    monkeypatch.setattr(youtube, "channel_threads", lambda: [])
    monkeypatch.setattr(youtube, "_my_channel_id", lambda: "me")
    monkeypatch.setattr(cp, "ask_questions", lambda *a: None)
    return asked, read


def _video(db, published_at):
    cid = "escapevelocity-2026-12-18-x"
    db.insert("content", {"id": cid, "channel": "escapevelocity", "kind": "short", "topic": "t", "title": "T", "status": "published"})
    db.insert("publications", {"content_id": cid, "platform": "youtube", "platform_id": "yo9", "status": "live",
                               "published_at": published_at.isoformat()})


def _run(db, now):
    growth = cp.YouTubeGrowth(db, ["escapevelocity"], now)
    found = cp.poll_youtube(db, Channel("escapevelocity"), now, growth)
    growth.save()
    return found


def test_youtube_count_growth_reads_only_that_video(db, monkeypatch):
    now = datetime.now(timezone.utc)
    _video(db, now)
    counts, rows = {"yo9": 2}, {}
    asked, read = _yt(monkeypatch, counts, rows)
    assert _run(db, now) == 0 and asked == [["yo9"]] and read == []  # first run only remembers the counts
    assert _run(db, now + timedelta(minutes=3)) == 0 and read == []
    counts["yo9"] = 3  # count is up before the comment is readable: tried again next run
    assert _run(db, now + timedelta(minutes=6)) == 0 and read == ["yo9"]
    rows["yo9"] = [{"platform_comment_id": "n1", "text": "why?", "is_own": False}]
    assert _run(db, now + timedelta(minutes=9)) == 1 and len(read) == 2
    assert _run(db, now + timedelta(minutes=12)) == 0 and len(read) == 2
    counts["yo9"] = 4  # our own reply raised it: given up after COUNT_TRIES reads
    for m in range(15, 40, 3):
        _run(db, now + timedelta(minutes=m))
    assert len(read) == 2 + cp.COUNT_TRIES


def test_youtube_count_read_skipped_when_quota_tight(db, monkeypatch):
    now = datetime.now(timezone.utc)
    _video(db, now)
    asked, _ = _yt(monkeypatch, {"yo9": 2}, {})
    db.set_setting("youtube_quota_units_per_day", 2500)
    _run(db, now)
    assert asked == [] and not db.setting("yt_comment_counts")


def test_old_videos_are_counted_every_half_hour(db, monkeypatch):
    now = datetime.now(timezone.utc)
    _video(db, now - timedelta(days=30))
    asked, _ = _yt(monkeypatch, {"yo9": 2}, {})
    for m in (0, 3, 6, 30):
        _run(db, now + timedelta(minutes=m))
    assert len(asked) == 2


def test_instagram_empty_list_is_not_marked_as_seen(db, monkeypatch):
    ch = Channel("escapevelocity")
    monkeypatch.setattr(meta, "ig_configured", lambda: True)
    monkeypatch.setattr(meta, "_ig_tok", lambda: "t")
    monkeypatch.setenv("META_IG_USER_ID_ESCAPEVELOCITY", "u")
    monkeypatch.setattr(cp.requests, "get", lambda *a, **k: R({"data": [{"id": "in1", "comments_count": 1}]}))
    answers = [[], [{"platform_comment_id": "c1", "text": "wow", "is_own": False}]]
    monkeypatch.setattr(meta, "ig_comments", lambda m: answers.pop(0))
    assert cp.poll_instagram(db, ch) == 0
    assert cp.poll_instagram(db, ch) == 1
    assert cp.poll_instagram(db, ch) == 0 and answers == []


def test_facebook_error_is_raised_and_nothing_saved(db, monkeypatch):
    ch = Channel("escapevelocity")
    monkeypatch.setattr(meta, "fb_configured", lambda: True)
    monkeypatch.setattr(meta, "_tok", lambda: "t")
    monkeypatch.setenv("META_PAGE_ID_ESCAPEVELOCITY", "p")
    monkeypatch.setattr(cp.requests, "get", lambda *a, **k: R({"error": {"message": "expired"}}))
    with pytest.raises(RuntimeError, match="expired"):
        cp.poll_facebook(db, ch)
    assert not db.setting("fb_comment_counts_escapevelocity")


def test_instagram_gives_up_on_a_list_that_stays_empty(db, monkeypatch):
    ch = Channel("escapevelocity")
    monkeypatch.setattr(meta, "ig_configured", lambda: True)
    monkeypatch.setattr(meta, "_ig_tok", lambda: "t")
    monkeypatch.setenv("META_IG_USER_ID_ESCAPEVELOCITY", "u")
    monkeypatch.setattr(cp.requests, "get", lambda *a, **k: R({"data": [{"id": "in1", "comments_count": 1}]}))
    reads = []
    monkeypatch.setattr(meta, "ig_comments", lambda m: reads.append(m) or [])
    for _ in range(6):
        cp.poll_instagram(db, ch)
    assert len(reads) == cp.COUNT_TRIES


def test_facebook_waits_after_a_refused_login(db, monkeypatch):
    ch, now = Channel("escapevelocity"), datetime(2026, 12, 19, 8, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(meta, "fb_configured", lambda: True)
    monkeypatch.setattr(meta, "_tok", lambda: "t")
    monkeypatch.setenv("META_PAGE_ID_ESCAPEVELOCITY", "p")
    calls = []
    monkeypatch.setattr(cp.requests, "get", lambda *a, **k: calls.append(1) or R({"error": {"message": "logged out", "code": 190}}))
    with pytest.raises(RuntimeError):
        cp.poll_facebook(db, ch, now)
    assert cp.poll_facebook(db, ch, now + timedelta(minutes=3)) == 0 and len(calls) == 1
    with pytest.raises(RuntimeError):
        cp.poll_facebook(db, ch, now + timedelta(minutes=120))
