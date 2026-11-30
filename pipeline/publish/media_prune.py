"""Delete Short mp4s from the public Supabase `media` bucket once nothing can still need them.

Every produced Short is copied to `media/media-YYYYMMDD/<file>.mp4` so Instagram can fetch it
and fresh runners can restore it. Nothing removed those copies, so the bucket grew by every
Short ever made; on 2026-11-29 the project was restricted for exceeding the storage-size and
egress quotas, which stops every workflow that touches the database.

A copy is safe to delete when the Short's YouTube upload is live and public and went public
more than `media_keep_days` days ago (default: the Reels follow-up window plus two days), and
no Instagram/Facebook publication for it is still queued or pending. The content row's
`media_url` is cleared so later code treats the media as gone (restore() then falls back to
artifacts and the queue, and follow-up already skips Shorts older than its window).

Settings: `media_prune_enabled` (JSON boolean, default true), `media_keep_days` (default 9),
`media_prune_max_per_run` (default 200 objects per channel per sync).
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from urllib.parse import unquote, urlparse

log = logging.getLogger(__name__)

BUCKET = "media"
_PUBLIC_PREFIX = f"/storage/v1/object/public/{BUCKET}/"
_OPEN = {"queued", "pending", "uploading"}


def object_key(url: str | None) -> str | None:
    """Bucket-relative key for a public `media` URL on the current project, else None."""
    import os
    if not url:
        return None
    parsed = urlparse(url)
    here = urlparse(os.getenv("SUPABASE_URL") or "").hostname
    if here and parsed.hostname != here:
        return None  # another project's storage (or a GitHub release asset): not ours to delete
    if not parsed.path.startswith(_PUBLIC_PREFIX):
        return None
    key = unquote(parsed.path[len(_PUBLIC_PREFIX):])
    return key or None


def _storage(db):
    """Supabase Storage client, or None on the sqlite backend."""
    sb = getattr(db, "sb", None)
    return sb.storage if sb else None


def prunable(db, channel_key: str, now: datetime | None = None, keep_days: float | None = None) -> list[tuple[dict, str]]:
    """(content row, object key) pairs whose media copy can be deleted."""
    from . import REELS_FOLLOW_DAYS
    now = now or datetime.now(timezone.utc)
    if keep_days is None:
        keep_days = float(db.setting("media_keep_days", REELS_FOLLOW_DAYS + 2) or REELS_FOLLOW_DAYS + 2)
    cutoff = (now - timedelta(days=keep_days)).isoformat()
    out = []
    for c in db.select("content", {"channel": channel_key, "kind": "short"}):
        key = object_key(c.get("media_url"))
        if not key:
            continue
        pubs = db.select("publications", {"content_id": c["id"]})
        yt = next((p for p in pubs if p.get("platform") == "youtube"), None)
        if not yt or yt.get("status") != "live" or yt.get("privacy") != "public":
            continue
        went_public = yt.get("publish_at") or yt.get("published_at") or ""
        if not went_public or went_public > cutoff:
            continue
        if any(p.get("platform") in ("instagram", "facebook") and p.get("status") in _OPEN for p in pubs):
            continue
        out.append((c, key))
    return out


def prune_media(db, channel, now: datetime | None = None) -> int:
    """Delete eligible media copies for one channel; returns objects removed. Never raises."""
    try:
        storage = _storage(db)
        if db.setting("media_prune_enabled", True) is not True or storage is None:
            return 0
        cap = int(db.setting("media_prune_max_per_run", 200) or 200)
        pairs = prunable(db, channel.key, now)[:cap]
        if not pairs:
            return 0
        removed = 0
        for i in range(0, len(pairs), 50):
            chunk = pairs[i:i + 50]
            storage.from_(BUCKET).remove([k for _, k in chunk])
            for c, _ in chunk:
                db.update("content", {"id": c["id"]}, {"media_url": None})
            removed += len(chunk)
        log.info("media prune[%s]: removed %d Short copies from the media bucket", channel.key, removed)
        return removed
    except Exception as e:
        log.warning("media prune skipped for %s: %s", getattr(channel, "key", channel), type(e).__name__)
        return 0
