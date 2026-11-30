"""The public media bucket must shrink: Short copies are deleted once their Reels window has closed."""
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

from pipeline.common import Channel
from pipeline.db import DB
from pipeline.publish import media_prune

HOST = "https://proj.supabase.co"
NOW = datetime(2026, 11, 30, 6, tzinfo=timezone.utc)


def _db(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_BACKEND", "sqlite")
    monkeypatch.setenv("SUPABASE_URL", HOST)
    monkeypatch.setattr("pipeline.db.DATA_DIR", tmp_path)
    db = DB()
    db.storage = Mock()
    monkeypatch.setattr(media_prune, "_storage", lambda _db: _db.storage)
    return db


def _short(db, cid, days_ago, status="live", privacy="public", url=None, meta_status=None):
    db.insert("content", {"id": cid, "channel": "futurework", "kind": "short", "topic": "t", "title": "t",
                          "qa_status": "passed",
                          "media_url": url or f"{HOST}/storage/v1/object/public/media/media-20261101/{cid}.mp4"})
    db.insert("publications", {"content_id": cid, "platform": "youtube", "status": status, "privacy": privacy,
                               "publish_at": (NOW - timedelta(days=days_ago)).isoformat(), "platform_id": cid})
    if meta_status:
        db.insert("publications", {"content_id": cid, "platform": "instagram", "status": meta_status})


def test_only_old_public_shorts_are_pruned(tmp_path, monkeypatch):
    db = _db(tmp_path, monkeypatch)
    _short(db, "old", 20)
    _short(db, "fresh", 3)                              # still inside the Reels follow-up window
    _short(db, "scheduled", -10, privacy="private")      # goes public in ten days: Reels need it
    _short(db, "queued-ig", 20, meta_status="queued")
    _short(db, "elsewhere", 20, url="https://old.supabase.co/storage/v1/object/public/media/x.mp4")
    assert media_prune.prune_media(db, Channel("futurework"), now=NOW) == 1
    db.storage.from_.assert_called_with("media")
    db.storage.from_.return_value.remove.assert_called_once_with(["media-20261101/old.mp4"])
    assert db.one("content", {"id": "old"})["media_url"] is None
    assert db.one("content", {"id": "fresh"})["media_url"]


def test_disabled_and_storage_errors_never_raise(tmp_path, monkeypatch):
    db = _db(tmp_path, monkeypatch)
    _short(db, "old", 20)
    db.set_setting("media_prune_enabled", False)
    assert media_prune.prune_media(db, Channel("futurework"), now=NOW) == 0
    db.set_setting("media_prune_enabled", True)
    db.storage.from_.return_value.remove.side_effect = RuntimeError("402 restricted")
    assert media_prune.prune_media(db, Channel("futurework"), now=NOW) == 0
    assert db.one("content", {"id": "old"})["media_url"]  # not cleared when the delete failed


def test_object_key_decodes_and_rejects_foreign_urls(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", HOST)
    assert media_prune.object_key(f"{HOST}/storage/v1/object/public/media/a%20b/c.mp4") == "a b/c.mp4"
    assert media_prune.object_key("https://github.com/x/releases/download/t/c.mp4") is None
    assert media_prune.object_key(None) is None
