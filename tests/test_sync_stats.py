"""The 30-minute stats job: recent posts of one channel only, narrow reads, a snapshot only on change."""
from datetime import datetime, timedelta, timezone

from pipeline.common import Channel
from pipeline.db import DB
from pipeline.publish import meta, youtube
from pipeline import sync


def _pub(db, cid, platform, vid, days_ago):
    at = (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat()
    db.insert("content", {"id": cid, "channel": cid.split("-")[0], "kind": "short", "topic": "t", "title": "t", "status": "published"})
    return db.insert("publications", {"content_id": cid, "platform": platform, "platform_id": vid,
                                      "status": "live", "privacy": "public", "published_at": at})


def test_stats_only_refreshes_recent_posts_and_skips_unchanged(monkeypatch):
    db = DB()
    _pub(db, "tentongues-2026-12-08-lab-a", "youtube", "new", 1)
    _pub(db, "tentongues-2026-11-01-lab-b", "youtube", "old", 30)       # too old for the light job
    _pub(db, "escapevelocity-2026-12-08-lab-c", "youtube", "other", 1)  # another channel
    asked = []
    counts = {"new": 10}
    monkeypatch.setattr(youtube, "configured", lambda: True)
    monkeypatch.setattr(youtube, "use_channel", lambda c: None)
    monkeypatch.setattr(meta, "use_channel", lambda c: None)
    monkeypatch.setattr(meta, "configured", lambda: False)
    monkeypatch.setattr(youtube, "analytics", lambda ids: {})
    def stats(ids):
        asked.append(list(ids))
        return {v: {"views": counts[v], "likes": 1, "comments": 0, "privacy": "public"} for v in ids if v in counts}
    monkeypatch.setattr(youtube, "stats", stats)

    ch = Channel("tentongues")
    assert sync.sync_recent_stats(db, ch) == 1
    assert asked == [["new"]]
    assert sync.sync_recent_stats(db, ch) == 0          # nothing changed: no new row
    counts["new"] = 25
    assert sync.sync_recent_stats(db, ch) == 1
    assert [m["views"] for m in db.select("metrics", order="id")] == [10, 25]


def test_select_reads_only_named_columns():
    db = DB()
    db.insert("content", {"id": "tentongues-x", "channel": "tentongues", "kind": "short", "topic": "t", "title": "t", "script": "long text"})
    assert db.select("content", {"channel": "tentongues"}, cols="id") == [{"id": "tentongues-x"}]
    assert db.select("content", cols="id", like={"id": "tentongues-%"}) == [{"id": "tentongues-x"}]
    assert db.select("content", cols="id", like={"id": "escape%"}) == []
