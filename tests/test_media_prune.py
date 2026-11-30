"""The homelab media store must shrink: Short copies are deleted once their Reels window has closed."""
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pipeline.common import Channel
from pipeline.db import DB
from pipeline.homelab_store import HomelabStore
from pipeline.publish import media_prune

NOW = datetime(2026, 11, 30, 6, tzinfo=timezone.utc)


def _db(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_BACKEND", "sqlite")
    monkeypatch.setattr("pipeline.db.DATA_DIR", tmp_path)
    db = DB()
    db.kind = "supabase"  # prune only runs against the production database backend
    store = HomelabStore(root=str(tmp_path / "server"), local=True)
    monkeypatch.setattr("pipeline.homelab_store.store", lambda: store)
    return db, store


def _short(db, store, cid, days_ago, status="live", privacy="public", ref=None, meta_status=None):
    key = ref or f"media/20261101/{cid}.mp4"
    db.insert("content", {"id": cid, "channel": "futurework", "kind": "short", "topic": "t", "title": "t",
                          "qa_status": "passed", "media_url": f"homelab:{key}"})
    if ref is None:  # legacy http URLs are not store objects; only homelab refs have files
        (Path(store.root) / "media/20261101").mkdir(parents=True, exist_ok=True)
        (Path(store.root) / "media/20261101" / f"{cid}.mp4").write_bytes(cid.encode())
    db.insert("publications", {"content_id": cid, "platform": "youtube", "status": status, "privacy": privacy,
                               "publish_at": (NOW - timedelta(days=days_ago)).isoformat(), "platform_id": cid})
    if meta_status:
        db.insert("publications", {"content_id": cid, "platform": "instagram", "status": meta_status})


def test_only_old_public_shorts_are_pruned(tmp_path, monkeypatch):
    db, store = _db(tmp_path, monkeypatch)
    _short(db, store, "old", 20)
    _short(db, store, "fresh", 3)                              # still inside the Reels follow-up window
    _short(db, store, "scheduled", -10, privacy="private")     # goes public in ten days: Reels need it
    _short(db, store, "queued-ig", 20, meta_status="queued")
    _short(db, store, "legacy", 20, ref="media/20261101/legacy.mp4")  # non-media/ prefix never pruned here
    db.update("content", {"id": "legacy"}, {"media_url": "https://proj.supabase.co/storage/v1/object/public/media/legacy.mp4"})
    assert media_prune.prune_media(db, Channel("futurework"), now=NOW) == 1
    assert not (Path(store.root) / "media/20261101/old.mp4").exists()
    assert (Path(store.root) / "media/20261101/fresh.mp4").exists()
    assert db.one("content", {"id": "old"})["media_url"] is None
    assert db.one("content", {"id": "fresh"})["media_url"]
    assert db.one("content", {"id": "legacy"})["media_url"]  # old Supabase URLs are not ours to delete


def test_disabled_and_store_errors_never_raise(tmp_path, monkeypatch):
    db, store = _db(tmp_path, monkeypatch)
    _short(db, store, "old", 20)
    db.set_setting("media_prune_enabled", False)
    assert media_prune.prune_media(db, Channel("futurework"), now=NOW) == 0
    db.set_setting("media_prune_enabled", True)
    import unittest.mock as mock
    with mock.patch("pipeline.homelab_store.store", side_effect=OSError("ssh down")):
        assert media_prune.prune_media(db, Channel("futurework"), now=NOW) == 0
    assert db.one("content", {"id": "old"})["media_url"]  # not cleared when the delete failed


def test_object_key_accepts_only_homelab_media_refs():
    assert media_prune.object_key("homelab:media/20261101/a b/c.mp4") == "media/20261101/a b/c.mp4"
    assert media_prune.object_key("homelab:youtube-queue/x/a.mp4") is None  # queue keys are never pruned here
    assert media_prune.object_key("https://github.com/x/releases/download/t/c.mp4") is None
    assert media_prune.object_key("https://proj.supabase.co/storage/v1/object/public/media/a.mp4") is None
    assert media_prune.object_key(None) is None
