"""The 5-minute stats job: recent posts only, narrow reads, a snapshot only on change."""
from datetime import datetime, timedelta, timezone

import pytest

from pipeline.common import Channel
from pipeline.db import DB
from pipeline.publish import meta, youtube
from pipeline import sync


def _pub(db, cid, platform, vid, days_ago):
    at = (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat()
    db.insert("content", {"id": cid, "channel": cid.split("-")[0], "kind": "short", "topic": "t", "title": "t", "status": "published"})
    return db.insert("publications", {"content_id": cid, "platform": platform, "platform_id": vid,
                                      "status": "live", "privacy": "public", "published_at": at})


@pytest.fixture
def yt(monkeypatch):
    state = {"asked": [], "counts": {}, "expired": set(), "now": None}
    monkeypatch.setattr(youtube, "configured", lambda: True)
    monkeypatch.setattr(youtube, "auth_failed", lambda c=None: False)
    monkeypatch.setattr(youtube, "use_channel", lambda c: state.update(now=c.key))
    monkeypatch.setattr(youtube, "analytics", lambda ids: pytest.fail("the light job must not read analytics"))

    def stats(ids):
        if state["now"] in state["expired"]:
            raise youtube.YouTubeAuthExpired("expired")
        state["asked"].append(sorted(ids))
        return {v: {"views": state["counts"][v], "likes": 1, "comments": 0, "privacy": "public"}
                for v in ids if v in state["counts"]}
    monkeypatch.setattr(youtube, "stats", stats)
    return state


KEYS = ["escapevelocity", "tentongues"]


def test_youtube_reads_all_channels_in_one_call_and_skips_unchanged(yt):
    db = DB()
    _pub(db, "tentongues-2026-12-08-lab-a", "youtube", "new", 1)
    _pub(db, "tentongues-2026-11-01-lab-b", "youtube", "old", 30)       # too old for the light job
    _pub(db, "escapevelocity-2026-12-08-lab-c", "youtube", "other", 1)
    _pub(db, "filmreview-2026-12-08-x", "youtube", "film", 1)           # not a channel of this job
    _pub(db, "tentongues-2026-12-08-lab-d", "youtube", "private", 1)    # the shared login cannot see it
    yt["counts"] = {"new": 10, "other": 7}
    assert sync.sync_recent_youtube(db, KEYS) == 2
    assert yt["asked"] == [["new", "other", "private"]]
    assert sync.sync_recent_youtube(db, KEYS) == 0                      # nothing changed: no new row
    yt["counts"]["new"] = 25
    assert sync.sync_recent_youtube(db, KEYS) == 1
    assert sorted(m["views"] for m in db.select("metrics")) == [7, 10, 25]


def test_youtube_uses_the_next_login_when_one_expired(yt):
    db = DB()
    _pub(db, "tentongues-2026-12-08-lab-a", "youtube", "new", 1)
    yt.update(counts={"new": 10}, expired={"escapevelocity"})
    assert sync.sync_recent_youtube(db, KEYS) == 1
    yt["expired"] = set(KEYS)
    with pytest.raises(RuntimeError, match="no working YouTube login"):
        sync.sync_recent_youtube(db, KEYS)


def test_light_snapshot_keeps_the_last_watch_time(yt):
    db = DB()
    _pub(db, "tentongues-2026-12-08-lab-a", "youtube", "new", 1)
    pid = db.select("publications")[0]["id"]
    db.insert("metrics", {"publication_id": pid, "views": 5, "likes": 1, "comments": 0, "ctr": 0.6, "avg_view_duration_sec": 12.5,
                          "captured_at": "2026-12-01T00:00:00+00:00"})
    yt["counts"] = {"new": 10}
    assert sync.sync_recent_youtube(db, KEYS) == 1
    newest = db.latest_metrics(pid)
    assert (newest["views"], newest["ctr"], newest["avg_view_duration_sec"]) == (10, 0.6, 12.5)


def test_facebook_every_15_and_instagram_every_30_minutes(yt, monkeypatch):
    db = DB()
    _pub(db, "tentongues-2026-12-08-lab-a", "facebook", "f1", 1)
    _pub(db, "tentongues-2026-12-08-lab-b", "instagram", "i1", 1)
    _pub(db, "tentongues-2026-12-08-lab-c", "youtube", "y1", 1)
    calls = []
    count = iter(range(1, 999))
    monkeypatch.setattr(meta, "configured", lambda: True)
    monkeypatch.setattr(meta, "use_channel", lambda c: None)
    monkeypatch.setattr(meta, "ig_blocked", lambda key=None: False)
    for name in ("fb_insights", "ig_insights"):
        monkeypatch.setattr(meta, name, lambda vid: calls.append(vid) or {"views": next(count), "likes": 0, "comments": 0})
    start = datetime(2026, 12, 15, 10, 0, 30, tzinfo=timezone.utc)
    seen = {}
    for i, jitter in enumerate([0, 40, -20, -60, 30, 0, -70, 0, 10, 0, 0, 0, 0]):  # runs never start exactly on time
        calls.clear()
        sync.sync_recent(db, KEYS, now=start + timedelta(minutes=5 * i, seconds=jitter))
        for vid in calls:
            seen.setdefault(vid, []).append(5 * i)
    assert seen == {"f1": [0, 15, 30, 45, 60], "i1": [0, 30, 60]}
    assert len(yt["asked"]) == 13


def test_one_failing_platform_does_not_stop_the_others(yt, monkeypatch):
    db = DB()
    _pub(db, "tentongues-2026-12-08-lab-a", "facebook", "f1", 1)
    _pub(db, "tentongues-2026-12-08-lab-b", "instagram", "i1", 1)
    monkeypatch.setattr(meta, "ig_insights", lambda vid: pytest.fail("paused account must not be read"))
    _pub(db, "tentongues-2026-12-08-lab-c", "youtube", "y1", 1)
    yt["expired"] = set(KEYS)
    monkeypatch.setattr(meta, "configured", lambda: True)
    monkeypatch.setattr(meta, "use_channel", lambda c: None)
    monkeypatch.setattr(meta, "ig_blocked", lambda key=None: True)
    monkeypatch.setattr(meta, "fb_insights", lambda vid: {"views": 3, "likes": 0, "comments": 0})
    db.set_setting(sync.SOCIAL_STATE_KEY, {"facebook": "not a time"})
    sync.sync_recent(db, KEYS)
    assert [m["views"] for m in db.select("metrics")] == [3]


def test_views_daily_refresh_never_breaks_the_sync():
    class Rpc:
        def __init__(self, error=None): self.calls, self.error = [], error
        def rpc(self, name, args):
            self.calls.append(name)
            if self.error:
                raise self.error
            return self
        def execute(self): return type("R", (), {"data": 1})()
    for error in (None, RuntimeError("function not found")):
        db = type("D", (), {"sb": Rpc(error)})()
        sync.close_finished_days(db)
        assert db.sb.calls == ["refresh_views_daily"]
    sync.close_finished_days(DB())  # SQLite: nothing to do


def test_select_reads_only_named_columns():
    db = DB()
    db.insert("content", {"id": "tentongues-x", "channel": "tentongues", "kind": "short", "topic": "t", "title": "t", "script": "long text"})
    assert db.select("content", {"channel": "tentongues"}, cols="id") == [{"id": "tentongues-x"}]
    assert db.select("content", cols="id", like={"id": "tentongues-%"}) == [{"id": "tentongues-x"}]
    assert db.select("content", cols="id", like={"id": "escape%"}) == []
