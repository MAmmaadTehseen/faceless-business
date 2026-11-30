"""Media off Supabase (2026-11-30): IG resumable upload from a local file, and the
homelab media-key round trip (store -> ref -> restore -> prune). Mocked HTTP/SSH only."""
from pathlib import Path
from unittest.mock import Mock

from pipeline import homelab_store
from pipeline.homelab_store import HomelabStore
from pipeline.publish import meta
from pipeline.publish.media_prune import prune_media


def _store(tmp_path, monkeypatch):
    store = HomelabStore(root=str(tmp_path / "server"), local=True)
    monkeypatch.setattr(homelab_store, "store", lambda: store)
    return store


class _Resp:
    def __init__(self, body, ok=True):
        self._body, self.ok = body, ok

    def json(self):
        return self._body


def test_instagram_resumable_upload_uses_local_file(monkeypatch, tmp_path):
    """POST media (resumable) -> container id -> rupload bytes -> wait -> publish; the old
    video_url form is never sent."""
    video = tmp_path / "short.mp4"
    video.write_bytes(b"reel-bytes")
    monkeypatch.setattr(meta, "_current", Mock(env=lambda base: f"env-{base}"))
    monkeypatch.setattr(meta, "_ig_tok", lambda: "ig-token")
    seen = {}

    def post(url, data=None, headers=None, **kwargs):
        seen.setdefault("calls", []).append((url, data, headers))
        if url.endswith("/media"):
            return _Resp({"id": "container-1"})
        if url.startswith("https://rupload.facebook.com/ig-api-upload/"):
            return _Resp({"success": True})
        if url.endswith("/media_publish"):
            return _Resp({"id": "reel-9"})
        raise AssertionError(f"unexpected POST {url}")

    monkeypatch.setattr(meta.requests, "post", post)
    monkeypatch.setattr(meta.requests, "get", lambda *a, **k: _Resp({"permalink": "https://instagram.com/reel/reel-9"}))
    monkeypatch.setattr(meta, "_wait_container", lambda cid: None)
    result = meta.publish_instagram_reel(video, "caption text")
    assert result == {"id": "reel-9", "url": "https://instagram.com/reel/reel-9"}
    create_url, create_data, _ = seen["calls"][0]
    assert create_url.endswith("/env-META_IG_USER_ID/media")
    assert create_data["media_type"] == "REELS" and create_data["upload_type"] == "resumable"
    assert create_data["caption"] == "caption text" and create_data["share_to_feed"] == "true"
    assert create_data["thumb_offset"] == 2000
    assert "video_url" not in create_data
    rupload_url, _, rupload_headers = seen["calls"][1]
    assert rupload_url == "https://rupload.facebook.com/ig-api-upload/v21.0/container-1"
    assert rupload_headers == {"Authorization": "OAuth ig-token", "offset": "0", "file_size": "10"}
    assert seen["calls"][2][1] == {"creation_id": "container-1", "access_token": "ig-token"}


def test_instagram_upload_failure_surfaces(monkeypatch, tmp_path):
    """A failed rupload byte transfer raises (with the Graph response attached), never publishing."""
    import requests as requests_lib
    video = tmp_path / "short.mp4"
    video.write_bytes(b"reel")
    monkeypatch.setattr(meta, "_current", Mock(env=lambda base: "ig-user"))
    monkeypatch.setattr(meta, "_ig_tok", lambda: "ig-token")
    responses = [_Resp({"id": "container-1"}), _Resp({"success": False}, ok=False)]
    monkeypatch.setattr(meta.requests, "post", lambda *a, **k: responses.pop(0))
    try:
        meta.publish_instagram_reel(video, "caption")
    except requests_lib.HTTPError as exc:
        assert exc.response.json() == {"success": False}
    else:
        raise AssertionError("upload failure must raise")


def test_homelab_media_key_round_trip(tmp_path, monkeypatch):
    from pipeline.common import Channel
    from pipeline.db import DB
    monkeypatch.setenv("DB_BACKEND", "sqlite")
    monkeypatch.setattr("pipeline.db.DATA_DIR", tmp_path)
    db = DB()
    store = _store(tmp_path, monkeypatch)

    # produce: store a Short copy under media/<YYYYMMDD>/<file> and record homelab:<key>
    local = tmp_path / "a.mp4"
    local.write_bytes(b"short-video")
    ref = meta.store_media("media/20261130/a.mp4", local)
    assert ref == "homelab:media/20261130/a.mp4"
    assert homelab_store.is_key(ref) and homelab_store.key_of(ref) == "media/20261130/a.mp4"

    # fresh runner: fetch_media re-materialises the file from the store reference
    restored = meta.fetch_media(ref, tmp_path / "out/a.mp4")
    assert restored.read_bytes() == b"short-video"
    assert not list(tmp_path.glob("out/*.part")), "partial downloads must never survive"

    # queue: _persist_queue stores under youtube-queue/<id>/<file>, _restore_queue brings it back
    from pipeline.publish import _persist_queue, _restore_queue
    monkeypatch.setattr("pipeline.common.OUT_DIR", tmp_path / "work")
    row = {"id": "futurework-2026-11-30-x", "file_path": str(local), "thumbnail_path": None}
    fields = _persist_queue(Mock(sb=object()), row)
    assert fields == {"media_key": "homelab:youtube-queue/futurework-2026-11-30-x/a.mp4"}
    Path(local).unlink()
    back = _restore_queue(Mock(sb=None), {"id": row["id"], "file_path": None}, fields)
    assert Path(back["file_path"]).read_bytes() == b"short-video"

    # prune: once public and old enough, the media copy is deleted and the ref cleared
    db.kind = "supabase"  # prune only runs against the production database backend
    db.insert("content", {"id": "s1", "channel": "futurework", "kind": "short", "topic": "t", "title": "t",
                          "qa_status": "passed", "media_url": ref})
    from datetime import datetime, timedelta, timezone
    old = (datetime.now(timezone.utc) - timedelta(days=20)).isoformat()
    db.insert("publications", {"content_id": "s1", "platform": "youtube", "status": "live",
                               "privacy": "public", "publish_at": old, "platform_id": "yt1"})
    assert prune_media(db, Channel("futurework")) == 1
    assert not (Path(store.root) / "media/20261130/a.mp4").exists()
    assert db.one("content", {"id": "s1"})["media_url"] is None
    db.conn.close()


def test_store_media_unreachable_has_no_silent_fallback(tmp_path, monkeypatch):
    """SSH failure fails the upload path loudly; nothing falls back to Supabase Storage."""
    video = tmp_path / "a.mp4"
    video.write_bytes(b"video")
    monkeypatch.setattr(homelab_store, "store", Mock(side_effect=RuntimeError("homelab ssh failed (255)")))
    try:
        meta.store_media("media/20261130/a.mp4", video)
    except RuntimeError as exc:
        assert "homelab ssh failed" in str(exc)
    else:
        raise AssertionError("store failure must propagate")


def test_legacy_supabase_bucket_keys_are_treated_as_missing(tmp_path, monkeypatch):
    """Legacy plain `youtube-queue/...` keys from the retired bucket no longer fetch; restore
    falls through so callers use artifacts/rebuild. No Storage call is attempted."""
    from pipeline.publish import _restore_queue
    monkeypatch.setattr("pipeline.common.OUT_DIR", tmp_path / "work")
    db = Mock(sb=Mock())
    row = _restore_queue(db, {"id": "v", "file_path": None}, {"media_key": "v/a.mp4"})
    assert row["file_path"] is None
    db.sb.storage.from_.assert_not_called()


def test_remote_put_media_creates_parent_directory(tmp_path, monkeypatch):
    """2026-11-30 incident: scp (SFTP mode) creates no intermediate directories, so every
    first upload into a fresh `youtube-queue/<id>/` or `media/<YYYYMMDD>/` path failed with
    "dest open ...: No such file or directory" (17 failed YouTube publications). The remote
    branch of _copy must mkdir -p the destination parent before invoking scp."""
    store = HomelabStore(root="/mnt/data/stockpile", local=False)
    mkdirs, scps = [], []

    def fake_run(command, check=True, timeout=None):
        mkdirs.append(command)
        return Mock(stdout="", stderr="", returncode=0)

    def fake_scp(pair, **kwargs):
        scps.append(pair)
        return Mock(returncode=0)

    monkeypatch.setattr(store, "_run", lambda command: mkdirs.append(command) or "")
    monkeypatch.setattr("subprocess.run", lambda args, **kwargs: fake_scp(args, **kwargs)
                        if args[0] == "scp" else fake_run(args, **kwargs))

    local = tmp_path / "a.mp4"
    local.write_bytes(b"video")
    key = store.put_media("youtube-queue/futurework-2026-11-30-x/a.mp4", local)

    assert key == "youtube-queue/futurework-2026-11-30-x/a.mp4"
    assert any("mkdir -p /mnt/data/stockpile/youtube-queue/futurework-2026-11-30-x" in c for c in mkdirs), \
        "the remote parent directory must be created before scp"
    upload = next(p for p in scps if p[-1].endswith("a.mp4.part"))
    assert upload[-1] == "ammaad@100.117.61.18:/mnt/data/stockpile/youtube-queue/futurework-2026-11-30-x/a.mp4.part"


def test_remote_copy_download_never_mkdirs_remote(tmp_path, monkeypatch):
    """Downloads (_copy to_remote=False) must not try to mkdir anything on the server."""
    store = HomelabStore(root="/mnt/data/stockpile", local=False)
    mkdirs = []
    monkeypatch.setattr(store, "_run", lambda command: mkdirs.append(command) or "")
    monkeypatch.setattr("subprocess.run", lambda args, **kwargs: Mock(returncode=0))

    store._copy("/mnt/data/stockpile/media/20261130/a.mp4", str(tmp_path / "local.mp4"), False)
    assert not mkdirs, "downloads must not issue remote mkdir commands"
