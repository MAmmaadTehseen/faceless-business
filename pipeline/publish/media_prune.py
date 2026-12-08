"""Delete a Short's homelab media copy once nothing can still need it.

Every produced Short is copied to the home-server media store (`media/<YYYYMMDD>/<file>`,
recorded in `content.media_url` as `homelab:<key>`) so Instagram can publish it and fresh
runners can restore it. Copies used to live in the public Supabase `media` bucket, which grew
by every Short ever made; on 2026-11-29 the project was restricted for exceeding the free
plan's storage-size and egress quotas, which stops every workflow that touches the database.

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

log = logging.getLogger(__name__)

_OPEN = {"queued", "pending", "uploading"}


def object_key(ref: str | None) -> str | None:
    """Store-relative key for a `homelab:<key>` media reference, else None (legacy URLs are
    not ours to delete; Supabase copies are pruned by hand while the bucket still exists)."""
    from .. import homelab_store
    if homelab_store.is_key(ref):
        key = homelab_store.key_of(ref)
        return key if key.startswith("media/") else None
    return None


def prunable(db, channel_key: str, now: datetime | None = None, keep_days: float | None = None) -> list[tuple[dict, str]]:
    """(content row, object key) pairs whose media copy can be deleted."""
    from . import REELS_FOLLOW_DAYS
    now = now or datetime.now(timezone.utc)
    if keep_days is None:
        keep_days = float(db.setting("media_keep_days", REELS_FOLLOW_DAYS + 2) or REELS_FOLLOW_DAYS + 2)
    cutoff = (now - timedelta(days=keep_days)).isoformat()
    out = []
    for c in db.select("content", {"channel": channel_key, "kind": "short"}, cols="id,media_url"):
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
    """Delete eligible media copies for one channel; returns objects removed. Never raises.

    Production only (the Supabase DB backend): a local sqlite database must never delete
    real store copies from development data."""
    from .. import homelab_store
    try:
        if db.setting("media_prune_enabled", True) is not True or getattr(db, "kind", None) != "supabase":
            return 0
        cap = int(db.setting("media_prune_max_per_run", 200) or 200)
        pairs = prunable(db, channel.key, now)[:cap]
        if not pairs:
            return 0
        store = homelab_store.store()
        removed = store.delete_media([k for _, k in pairs])
        for c, _ in pairs:
            db.update("content", {"id": c["id"]}, {"media_url": None})
        log.info("media prune[%s]: removed %d Short copies from the homelab media store", channel.key, removed)
        return removed
    except Exception as e:
        log.warning("media prune skipped for %s: %s", getattr(channel, "key", channel), type(e).__name__)
        return 0
