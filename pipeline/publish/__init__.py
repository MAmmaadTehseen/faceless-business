"""Publish a rendered content item (long + shorts) to every configured platform."""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ..common import Channel, log, now_iso
from . import meta, youtube
from .jarvis import record, update as publication_update
from .cross_promotion import instagram_caption
from .captions import reels_caption, short_tags, uses_legacy_description, youtube_short_description
from .quota import THUMB_COST, UPDATE_COST, reserve


FIXED_CALENDAR = {"futurework": ({0, 2, 4}, 6), "tradewinds": ({1, 3, 5}, 11), "escapevelocity": ({0, 3, 6}, 16)}
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def channel_calendar(channel: Channel) -> tuple[set[int], int]:
    """Long-video weekdays and UTC hour: fixed for the original three, channel.json schedule otherwise."""
    if channel.key in FIXED_CALENDAR:
        return FIXED_CALENDAR[channel.key]
    schedule = channel.cfg.get("schedule") or {}
    days = {DAY_NAMES.index(d) for d in schedule.get("days", DAY_NAMES)}
    return days, int(schedule.get("utc_hour", 6))


def long_backlog_days(db, channel: Channel, now=None) -> float:
    """Days until the channel's last scheduled, not-yet-public long video goes public (0 if none).

    Growth log 2026-11-25: Future Work had 16 long videos queued to 2027-01-02, so each new
    production published five weeks later and every content change took that long to measure.
    """
    now = now or datetime.now(timezone.utc)
    longs = {c["id"] for c in db.select("content", {"channel": channel.key}, cols="id,kind") if c.get("kind") == "long"}
    last = None
    for p in db.select("publications", {"platform": "youtube"}):
        if (p["content_id"] in longs and p.get("status") in ("live", "queued") and p.get("publish_at")
                and p.get("privacy") != "public"):
            at = datetime.fromisoformat(str(p["publish_at"]).replace("Z", "+00:00"))
            last = at if last is None or at > last else last
    return max(0.0, (last - now).total_seconds() / 86400) if last else 0.0


def _next_slot(db, kind: str, channel: Channel | None = None, *, now=None,
               parent_slot=None, after=None, content_id=None) -> datetime:
    """Assign a channel calendar slot; failed publications do not occupy slots."""
    channel = channel or Channel()
    now = now or datetime.now(timezone.utc)
    earliest = now + timedelta(hours=1)
    content = {c["id"]: c for c in db.select("content", {"channel": channel.key}, cols="id,kind")}
    occupied = []
    for r in db.select("publications", {"platform": "youtube"}):
        if (r["content_id"] in content and r["content_id"] != content_id
                and r.get("status") in ("live", "queued") and r.get("publish_at")):
            occupied.append((datetime.fromisoformat(r["publish_at"].replace("Z", "+00:00")),
                             content[r["content_id"]]["kind"]))
    weekdays, hour = channel_calendar(channel)
    same_day = bool(channel.cfg.get("shorts_same_day")) and parent_slot is not None
    spacing = timedelta(hours=float(channel.cfg.get("shorts_spacing_hours", 1))) if same_day else timedelta(days=1)
    per_day = int(channel.cfg.get("max_youtube_per_day", 3))
    if kind == "long":
        candidate = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    else:
        hour = channel.cfg.get("shorts_hour_utc", {"futurework": 13, "tradewinds": 15,
                                                   "escapevelocity": 18}.get(channel.key, 13)) if parent_slot else channel.cfg.get("daily_short_hour_utc", 20)
        day = parent_slot if same_day else parent_slot + timedelta(days=1) if parent_slot else now
        if after:
            day = max(day, after + spacing)
        candidate = day.replace(hour=int(hour), minute=0, second=0, microsecond=0)
        if after and same_day:
            candidate = max(candidate, after + spacing)
    while True:
        slot = candidate
        day_count = sum(t.date() == slot.date() for t, _ in occupied)
        taken = any(t == slot or (kind == "long" and k == "long" and t.date() == slot.date()) for t, k in occupied)
        if slot >= earliest and (kind != "long" or candidate.weekday() in weekdays) and not taken and day_count < per_day:
            return slot
        if kind == "short" and same_day and day_count >= per_day:
            candidate = (candidate + timedelta(days=1)).replace(hour=int(hour), minute=0, second=0, microsecond=0)
        else:
            candidate += spacing if (kind == "short" and same_day) else timedelta(days=1)
            if kind == "short" and same_day and candidate.date() != slot.date():
                candidate = candidate.replace(hour=int(hour), minute=0, second=0, microsecond=0)  # never spill into the night


def _persist_queue(db, row):
    """Store queued media on the home server so another Actions runner can drain the queue.

    Keys are `youtube-queue/<content id>/<file name>`; the publication row records them as
    `homelab:<key>` references (Supabase Storage is retired: free plan ran out 2026-11-29).
    SQLite is the local dev backend: its existing file is the durable copy, so no upload."""
    from .. import homelab_store
    fields = {}
    if db.sb:
        for column, key_column in (("file_path", "media_key"), ("thumbnail_path", "thumbnail_key")):
            if row.get(column):
                path = Path(row[column])
                key = f"youtube-queue/{row['id']}/{path.name}"
                fields[key_column] = homelab_store.ref(homelab_store.store().put_media(key, path))
    return fields


def _queue_media(db, row, existing=None):
    """Require durable media before committing a queue transition.

    SQLite is a local development backend; its existing file is the durable copy.
    Production must have a homelab/release key, never just a runner path.
    """
    if not Path(row.get("file_path") or "").is_file():
        from ..retry import restore
        row = restore(db, row, existing or {})
        if existing and existing.get("media_key"):
            return {k: existing[k] for k in ("media_key", "thumbnail_key") if existing.get(k)}
    fields = _persist_queue(db, row)
    if db.sb and not fields.get("media_key"):
        raise FileNotFoundError("Cannot queue without persisted media")
    if not db.sb and not Path(row.get("file_path") or "").is_file():
        raise FileNotFoundError("Cannot queue without local media")
    return fields


def _restore_queue(db, row, pub):
    """Re-materialise queued media on this runner.

    `homelab:<key>` references come from the home-server store. Legacy `https://` keys
    (GitHub release assets) download over HTTP. Legacy plain keys (pre-2026-11-30 Supabase
    `youtube-queue` bucket copies) are recognized but no longer fetched: the bucket is retired,
    so they count as missing media and the caller falls back to artifacts/rebuild like any
    failed download."""
    from .. import homelab_store
    from ..common import OUT_DIR
    work = OUT_DIR / row["id"]
    work.mkdir(parents=True, exist_ok=True)
    for column, key_column in (("file_path", "media_key"), ("thumbnail_path", "thumbnail_key")):
        if row.get(column) and Path(row[column]).is_file():
            continue
        key = pub.get(key_column)
        if not key:
            continue
        name = homelab_store.key_of(key) if homelab_store.is_key(key) else key
        target = work / Path(name).name
        temporary = target.with_suffix(target.suffix + ".part")
        try:
            if homelab_store.is_key(key):
                homelab_store.store().get_media(homelab_store.key_of(key), temporary)
                temporary.replace(target)
            elif str(key).startswith("https://"):
                meta.fetch_media(key, temporary)
                temporary.replace(target)
            else:
                log.warning("queue media for %s is a retired Supabase bucket key (%s); treating as missing",
                            row["id"], key_column)
                continue
        finally:
            temporary.unlink(missing_ok=True)
        row[column] = str(target)
    return row


def _queue_auth(db, row, channel, privacy, slot, existing=None):
    fields = _queue_media(db, row, existing)
    record(db, {"content_id": row["id"], "platform": "youtube", "status": "queued",
                "privacy": privacy, "publish_at": slot.isoformat(),
                "error": json.dumps({"reason": "youtube_auth_expired", "message": youtube.auth_error(channel)}),
                **fields})


def parent_long_url(db, row) -> str | None:
    """The parent long video's YouTube URL from its publication row, so a queued or drained
    child Short can still link to it (a placeholder that survived a queued parent upload
    would otherwise go up literally, or with the link stripped entirely)."""
    if not row.get("parent_id"):
        return None
    pub = db.one("publications", {"content_id": row["parent_id"], "platform": "youtube"})
    if pub and pub.get("platform_id"):
        return pub.get("url") or f"https://youtu.be/{pub['platform_id']}"
    return None


def _youtube_publish(db, row, channel, privacy, slot, draining=False, force_queue=False, force=False):
    youtube.use_channel(channel)
    existing = db.one("publications", {"content_id": row["id"], "platform": "youtube"})
    if existing and existing.get("platform_id"):
        # A known remote ID remains authoritative even if a later DB write failed.
        if row.get("status") != "killed" and row.get("qa_status") == "passed" and not row.get("placeholder"):
            db.update("content", {"id": row["id"]}, {"status": "published"})
        return {"platform": "youtube", "content_id": row["id"], "id": existing["platform_id"],
                "url": existing.get("url") or f"https://youtu.be/{existing['platform_id']}"}
    if existing and existing.get("status") in ("live", "uploading"):
        raise RuntimeError("Publication needs reconciliation before another upload")
    if existing:
        try:
            uncertain = json.loads(existing.get("error") or "{}").get("upload_uncertain")
        except (ValueError, AttributeError):
            uncertain = False
        if uncertain:
            raise RuntimeError("Previous upload outcome uncertain; reconcile in Studio before retry")
    if row.get("placeholder"):
        raise RuntimeError("Refusing to publish placeholder footage")
    if row.get("qa_status") != "passed":
        raise RuntimeError("Refusing publication without passed QA")
    if youtube.auth_failed(channel):
        _queue_auth(db, row, channel, privacy, slot, existing)
        return None
    if draining:
        row = _restore_queue(db, dict(row), existing)
        if not Path(row.get("file_path") or "").is_file():
            from ..retry import restore
            row = restore(db, row, existing)
    if existing and not force:
        try:
            retry_at = json.loads(existing.get("error") or "{}").get("retry_after")
        except (ValueError, AttributeError):
            retry_at = None
        if retry_at and datetime.fromisoformat(retry_at) > datetime.now(timezone.utc):
            return None
    # The compliance audit must be explicitly recorded as passed before new
    # unscheduled/public uploads are allowed. Existing remote videos are untouched.
    # Owner `--now` runs (PUBLISH_NOW=1) publish public at once; Google closed the compliance case
    # on 2026-11-13, so this legacy gate only keeps scheduled uploads private-with-publishAt.
    if (privacy != "private" and os.environ.get("PUBLISH_NOW") != "1"
            and db.setting("youtube_compliance_audit_passed", False) is not True):
        privacy = "private"
        log.info("youtube: retaining private scheduled upload until compliance audit passes")
    video = Path(row["file_path"])
    if not video.exists():
        raise FileNotFoundError(f"Queued media missing for {row['id']}")
    thumbnail = Path(row["thumbnail_path"]) if row.get("thumbnail_path") else None
    units = THUMB_COST if thumbnail and thumbnail.exists() else 0
    if not (reserve(db, units, uploads=1, force=True) if force else reserve(db, units, uploads=1)):
        fields = _queue_media(db, row, existing)
        queued = {"content_id": row["id"], "platform": "youtube", "status": "queued",
                  "privacy": privacy, "publish_at": slot.isoformat(), **fields}
        if existing:
            db.update("publications", {"content_id": row["id"], "platform": "youtube",
                      "status": existing["status"]}, queued)
        else:
            try:
                db.insert("publications", queued)
            except Exception:
                if db.one("publications", {"content_id": row["id"], "platform": "youtube"}):
                    return None
                raise
        day = datetime.now(timezone.utc).date().isoformat()
        usage = db.one("quota_log", {"day": day}) or {}
        used_units, used_uploads = usage.get("units", 0), usage.get("uploads", 0)
        unit_limit = int(db.setting("youtube_quota_units_per_day", 10000)) - 1000
        upload_limit = int(db.setting("youtube_uploads_per_day", 100)) - 2
        buckets = []
        if used_units + units > unit_limit:
            buckets.append("general")
        if used_uploads + 1 > upload_limit:
            buckets.append("uploads")
        log.info("youtube: queued %s bucket=%s units=%s+%s/%s uploads=%s+1/%s",
                 row["id"], ",".join(buckets) or "reservation rejected (concurrent usage)",
                 used_units, units, unit_limit, used_uploads, upload_limit)
        return None
    claim = None
    acquired = False
    remote = None
    try:
        # Preserve order but move an expired scheduling slot into the future.
        if slot < datetime.now(timezone.utc) + timedelta(hours=1):
            parent = db.one("publications", {"content_id": row.get("parent_id"), "platform": "youtube"}) if row.get("parent_id") else None
            slot = _next_slot(db, row["kind"], channel, content_id=row["id"],
                              parent_slot=datetime.fromisoformat(parent["publish_at"].replace("Z", "+00:00")) if parent and parent.get("publish_at") else None)
        # Claim the unique publication before videos.insert. Concurrent runners must
        # not both upload; a crashed claim requires explicit owner reconciliation.
        # The home-server copy is only a crash-recovery checkpoint: if the store is unreachable,
        # upload from the runner's file anyway instead of losing the slot (2026-12-06 outage).
        try:
            media_fields = _queue_media(db, row, existing) if db.sb else {}
        except Exception as exc:
            log.warning("media checkpoint skipped for %s (%s); uploading without it", row["id"], type(exc).__name__)
            media_fields = {}
        import uuid
        claim = json.dumps({"upload_attempt": uuid.uuid4().hex, "upload_uncertain": True, "attempted_at": now_iso()})
        if existing:
            db.update("publications", {"content_id": row["id"], "platform": "youtube",
                      "status": existing["status"]}, {"status": "uploading", "error": claim, **media_fields})
        else:
            db.insert("publications", {"content_id": row["id"], "platform": "youtube",
                      "status": "uploading", "privacy": privacy, "publish_at": slot.isoformat(), "error": claim, **media_fields})
        claimed = db.one("publications", {"content_id": row["id"], "platform": "youtube"})
        if not claimed or claimed.get("error") != claim:
            return None
        acquired = True
        from .youtube_promotion import description_links, new_upload
        raw_description = row.get("description") or ""
        if "{LONG_URL}" in raw_description:
            # publish_short keeps the placeholder when the long URL was unknown at call time
            # (queued parent); resolve it from the parent's publication row, else drop the line.
            parent_url = parent_long_url(db, row)
            if parent_url:
                raw_description = raw_description.replace("{LONG_URL}", parent_url)
            else:
                raw_description = "\n".join(l for l in raw_description.splitlines() if "{LONG_URL}" not in l)
        description = description_links(db, row, channel, raw_description)
        r = youtube.upload(video, row["title"], description, row.get("tags") or [],
            privacy=privacy, publish_at=slot if privacy == "private" else None, thumbnail=thumbnail,
            is_short=row["kind"] == "short", category_id=channel.cfg.get("category_id", "28"))
        remote = r
        if r.get("thumbnail_failed") and thumbnail and thumbnail.exists():
            remember_pending_thumbnail(db, channel, r["id"], thumbnail)
        record(db, {"content_id": row["id"], "platform": "youtube", "platform_id": r["id"],
            "url": r["url"], "privacy": privacy, "publish_at": slot.isoformat(), "status": "live",
            "published_at": now_iso(), "error": None}, on="content_id,platform")
        db.update("content", {"id": row["id"]}, {"status": "published"})
        new_upload(db, row, channel, r["id"])
        if db.sb:
            saved_media = {**(existing or {}), **media_fields}
            keys = [saved_media[k] for k in ("media_key", "thumbnail_key") if saved_media.get(k)]
            try:
                from .. import homelab_store
                store_keys = [homelab_store.key_of(k) for k in keys if homelab_store.is_key(k)]
                if store_keys:
                    homelab_store.store().delete_media(store_keys)
                for key in (k for k in keys if not homelab_store.is_key(k)):
                    # Legacy queue copies: release-asset URLs. Retired Supabase bucket keys are
                    # left for the owner to clear with the bucket itself.
                    if str(key).startswith("https://"):
                        tag, name = key.rsplit("/", 2)[-2:]
                        import subprocess
                        subprocess.run(["gh", "release", "delete-asset", tag, name, "-y"], capture_output=True)
                if keys:
                    db.update("publications", {"content_id": row["id"], "platform": "youtube"},
                              {"media_key": None, "thumbnail_key": None})
            except Exception:
                log.warning("queue media cleanup deferred for %s", row["id"])
        return {"platform": "youtube", "content_id": row["id"], **r}
    except Exception as e:
        if claim and not acquired:
            # Unique-key conflict or lost claim: another runner owns this upload.
            raise RuntimeError("Upload already claimed; refusing duplicate") from e
        if remote:
            # Never erase the ID when content/status persistence fails afterward.
            record(db, {"content_id": row["id"], "platform": "youtube",
                      "platform_id": remote["id"], "url": remote["url"], "status": "live",
                      "privacy": privacy, "publish_at": slot.isoformat()}, on="content_id,platform")
            raise
        if youtube.is_auth_failure(e):
            youtube.mark_auth_failed()
            _queue_auth(db, row, channel, privacy, slot, existing)
            return None
        details = youtube.error_details(e)
        # Transport errors may occur after YouTube accepted the upload. Fail closed.
        http_status = details.get("http_status")
        if acquired and (not http_status or http_status == 408 or http_status >= 500):
            details["upload_uncertain"] = True
            # Publication creation may predate this attempt by days in the queue.
            details.update({k: v for k, v in json.loads(claim).items()
                            if k in ("upload_attempt", "attempted_at")})
        daily_cap = "uploadLimitExceeded" in details["reason"].split(",")
        quota = daily_cap or (bool(set(details["reason"].split(",")) & youtube.QUOTA_REASONS) and not force)
        if daily_cap:
            details["message"] = "YouTube daily upload cap reached for this channel; try after the cap resets"
        fields = {}
        if quota:
            details["retry_after"] = (datetime.now(timezone.utc) + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
            try:
                fields = _queue_media(db, row, existing)
            except Exception as storage_error:
                quota = False
                details["storage_error"] = type(storage_error).__name__
        log.error("youtube upload failed for %s: %s", row["id"], json.dumps(details))
        record(db, {"content_id": row["id"], "platform": "youtube", "status": "queued" if quota else "failed",
            "privacy": privacy, "publish_at": slot.isoformat(), "error": json.dumps(details), **fields}, on="content_id,platform")
        return None


def _media_ref(db, s) -> str:
    """Durable Short copy reference: stored at production time, else copied to the homelab
    store now. Values are `homelab:<key>` (legacy rows keep their old http URL until pruned)."""
    if s.get("media_url"):
        return s["media_url"]
    path = Path(s["file_path"])
    key = f"media/{datetime.now(timezone.utc):%Y%m%d}/{path.name}"
    ref = meta.store_media(key, path)
    db.update("content", {"id": s["id"]}, {"media_url": ref})
    s["media_url"] = ref
    return ref


def _local_file(db, s) -> Path:
    """Local mp4 for a Short; on a fresh runner, fetch it from its durable media reference."""
    f = Path(s.get("file_path") or "")
    if f.is_file():
        return f
    from ..common import OUT_DIR
    target = OUT_DIR / s["id"] / f"{s['id']}.mp4"
    meta.fetch_media(_media_ref(db, s), target)
    return target


REELS_FOLLOW_DAYS = 7       # Facebook
REELS_FOLLOW_IG_HOURS = 48  # Instagram: only fresh Shorts, never a backlog dump (2026-12-11)


def _stale_media_url(url: str) -> bool:
    """Any Supabase Storage URL is dead media now: the public `media` bucket was retired with
    the Storage move (2026-11-30), and URLs from another project were already dead."""
    from urllib.parse import urlparse
    there = urlparse(url).hostname or ""
    return there.endswith(".supabase.co")


def follow_youtube_to_reels(db, channel) -> int:
    """Shorts whose YouTube copy has gone public (scheduled publish) get their Instagram/Facebook Reels now."""
    meta.use_channel(channel)
    if not (meta.ig_configured() or meta.fb_configured()):
        return 0
    shorts = {c["id"]: c for c in db.select("content", {"channel": channel.key, "kind": "short"})
              if c.get("qa_status") == "passed" and not c.get("placeholder")}
    done = 0
    now = datetime.now(timezone.utc)
    recent = (now - timedelta(days=REELS_FOLLOW_DAYS)).isoformat()
    ig_recent = (now - timedelta(hours=REELS_FOLLOW_IG_HOURS)).isoformat()
    ig_on = meta.ig_configured()
    ig_tried = False  # at most one Instagram Reel attempt per channel per run (2026-12-11 lock incident)
    # Restoring missing media costs about a minute per Short; remember misses so each is tried once.
    missing_key = f"reels_follow_missing_{channel.key}"
    missing = set(db.setting(missing_key, []) or [])
    yt_rows = sorted(db.select("publications", {"platform": "youtube", "status": "live"}),
                     key=lambda p: str(p.get("publish_at") or p.get("published_at") or ""), reverse=True)
    for p in yt_rows:  # newest first, so the one Instagram Reel per run is the freshest Short
        s = shorts.get(p["content_id"])
        if not s or p.get("privacy") != "public" or s["id"] in missing:
            continue
        went_public = p.get("publish_at") or p.get("published_at") or ""
        if went_public < recent:
            continue  # old backlog: Reels days or weeks late add nothing and would flood the accounts
        have = {q["platform"] for q in db.select("publications", {"content_id": s["id"]}) if q.get("status") == "live"}
        want_ig = ig_on and not ig_tried and went_public >= ig_recent and "instagram" not in have
        want = ({"instagram"} if want_ig else set()) | ({"facebook"} if meta.fb_configured() else set())
        if want <= have:
            continue
        if s.get("media_url") and _stale_media_url(s["media_url"]):
            s = {**s, "media_url": None}  # points at the retired Supabase media bucket (or an old project's)
        if not Path(s.get("file_path") or "").is_file():
            # Verify media even when media_url is set: publish_short records failed
            # instagram/facebook rows for its own errors, and media nobody can fetch
            # (a dead public URL, a gone queue copy) must skip quietly here instead,
            # remembered once in reels_follow_missing_<channel>. restore() downloads
            # the media_url, proving it, before falling back to queue and artifacts.
            try:
                from ..retry import restore
                s = restore(db, s, p, deep=False)
            except Exception as e:
                log.warning("reels follow-up: no media for %s on this runner (%s); skipped", s["id"], type(e).__name__)
                missing.add(s["id"])
                db.set_setting(missing_key, sorted(missing))
                continue
        parent = db.one("publications", {"content_id": s.get("parent_id") or "", "platform": "youtube"}) if s.get("parent_id") else None
        try:
            ig_tried = ig_tried or want_ig
            res = publish_short(db, s, channel, "public", long_url=(parent or {}).get("url"), instagram=want_ig)
            done += sum(1 for r in res if r["platform"] in ("instagram", "facebook"))
        except Exception as e:
            log.error("reels follow-up failed for %s (%s)", s["id"], type(e).__name__)
            missing.add(s["id"])
            db.set_setting(missing_key, sorted(missing))
    if done:
        log.info("reels[%s]: published %d following YouTube going public", channel.key, done)
    return done


PENDING_THUMB = "yt_thumbnail_pending_"


def remember_pending_thumbnail(db, channel, video_id: str, thumbnail: Path) -> None:
    """Keep a rejected custom thumbnail (unverified channel, quota) so sync can retry thumbnails.set."""
    from .. import homelab_store
    try:
        key = f"thumbs/{video_id}.jpg"
        if db.sb:
            ref = homelab_store.ref(homelab_store.store().put_media(key, thumbnail))
        else:
            ref = str(thumbnail)
        db.set_setting(PENDING_THUMB + video_id, {"channel": channel.key, "key": ref, "at": now_iso()})
    except Exception as e:
        log.warning("could not retain thumbnail for retry on %s (%s)", video_id, type(e).__name__)


def retry_pending_thumbnails(db, channel, limit: int = 10) -> int:
    """Sync step: re-send custom thumbnails that failed at upload (50 units each, reserved)."""
    from .. import homelab_store
    rows = db.sb.table("settings").select("key,value").like("key", PENDING_THUMB + "%").execute().data if db.sb else \
        [r for r in db.select("settings") if str(r["key"]).startswith(PENDING_THUMB)]
    done = 0
    for r in rows or []:
        v = r["value"]
        if isinstance(v, str):
            try:
                v = json.loads(v)
            except ValueError:
                v = {}
        if not isinstance(v, dict) or v.get("channel") != channel.key:
            continue
        if done >= limit or not reserve(db, THUMB_COST):
            break
        video_id = r["key"][len(PENDING_THUMB):]
        try:
            from ..common import OUT_DIR
            key = v.get("key") or ""
            if homelab_store.is_key(key):
                local = OUT_DIR / "thumbs" / f"{video_id}.jpg"
                local.parent.mkdir(parents=True, exist_ok=True)
                homelab_store.store().get_media(homelab_store.key_of(key), local)
            elif str(key).startswith("/"):
                local = Path(key)  # legacy sqlite path
            else:
                # Legacy Supabase bucket key: the bucket is retired, so this thumbnail is
                # unrestorable. Drop the pending marker instead of retrying forever.
                log.warning("pending thumbnail for %s points at the retired Storage bucket; dropping", video_id)
                if db.sb:
                    db.sb.table("settings").delete().eq("key", r["key"]).execute()
                else:
                    db.conn.execute("delete from settings where key=?", (r["key"],))
                    db.conn.commit()
                continue
            youtube.use_channel(channel)
            youtube.set_thumbnail(video_id, local)
            if homelab_store.is_key(key):
                homelab_store.store().delete_media([homelab_store.key_of(key)])
            if db.sb:
                db.sb.table("settings").delete().eq("key", r["key"]).execute()
            else:
                db.conn.execute("delete from settings where key=?", (r["key"],))
                db.conn.commit()
            done += 1
            log.info("thumbnail retry succeeded for %s", video_id)
        except Exception as e:
            log.warning("thumbnail retry still failing for %s (%s); channel phone verification needed?", video_id, type(e).__name__)
            break  # same cause for the whole channel; do not burn quota
    return done


def short_description(s, channel, long_url=None) -> str:
    """YouTube description for a Short: rebuild keyword-free legacy stubs, otherwise fill the long-video URL.

    An unknown long URL keeps the {LONG_URL} placeholder: the DB row must stay resolvable
    when a queued parent upload delays the Short past its production run.
    """
    if channel.cfg.get("format") != "words" and uses_legacy_description(s.get("description")):
        return youtube_short_description(s, channel, long_url)
    text = (s.get("description") or "")
    return text.replace("{LONG_URL}", long_url) if long_url else text


def reel_caption(s, channel, desc: str) -> str:
    """Reels caption: hook + question + niche hashtags for explainer channels; words-format channels keep their own text.

    The {LONG_URL} placeholder convention never reaches Instagram/Facebook: an unresolvable
    link line is dropped instead of leaking the placeholder into a public caption.
    """
    if channel.cfg.get("format") == "words":
        desc = "\n".join(l for l in (desc or "").splitlines() if "{LONG_URL}" not in l)
        return f"{s['title']}\n\n{desc}".strip()
    return reels_caption(s, channel)


def reels_wait_for_youtube(db, s) -> bool:
    """Child Shorts post their Reels when the YouTube copy goes public, one per day, instead of four in two minutes.

    Setting `reels_follow_youtube` (default true) gates it. Standalone Shorts, Shorts without a
    scheduled YouTube row and words-format channels publish Reels immediately as before.
    """
    if not s.get("parent_id") or db.setting("reels_follow_youtube", True) is not True:
        return False
    yt_pub = db.one("publications", {"content_id": s["id"], "platform": "youtube"})
    if not yt_pub or yt_pub.get("status") not in ("live", "queued") or yt_pub.get("privacy") == "public":
        return False
    publish_at = yt_pub.get("publish_at")
    if not publish_at:
        return False
    try:
        return datetime.fromisoformat(str(publish_at).replace("Z", "+00:00")) > datetime.now(timezone.utc)
    except ValueError:
        return False


class _NotConnected(Exception):
    """The channel has no account on this platform yet."""


class _SkipFacebook(Exception):
    """Facebook handled by the caller."""


class _SkipInstagram(Exception):
    """Instagram not wanted on this call (follow-up already used its one Reel this run)."""


def publish_short(db, short_row, channel, privacy, long_url=None, *, slot=None, queue_youtube=False, facebook=True,
                  instagram=True):
    youtube.use_channel(channel); meta.use_channel(channel)
    s = dict(short_row)
    if s.get("placeholder") or s.get("qa_status") != "passed":
        raise RuntimeError("Refusing to publish placeholder or unapproved Short")
    if db.sb and not s.get("media_url") and s.get("file_path") and Path(s["file_path"]).is_file():
        try:
            _media_ref(db, s)
        except Exception as exc:
            log.warning("short media persistence deferred for %s (%s)", s["id"], type(exc).__name__)
    desc = short_description(s, channel, long_url)
    # short_description keeps the {LONG_URL} placeholder when the long URL is unknown, so this
    # write leaves the DB row resolvable for a later queue drain (see _youtube_publish).
    s["description"] = desc
    db.update("content", {"id": s["id"]}, {"description": desc})
    results = []
    if youtube.configured():
        try:
            r = _youtube_publish(db, s, channel, privacy, slot or _next_slot(db, "short", channel, content_id=s["id"]), force_queue=queue_youtube)
            if r:
                results.append(r)
        except Exception as e:
            # YouTube/storage problems must not prevent independent Meta Reels.
            log.error("youtube short deferred for %s (%s)", s["id"], type(e).__name__)
    if meta.configured() and privacy == "public" and reels_wait_for_youtube(db, s):
        log.info("meta: reels for %s wait for its scheduled YouTube slot (sync publishes them when it goes public)", s["id"])
    elif meta.configured() and privacy == "public":
        caption = reel_caption(s, channel, desc)
        ig = db.one("publications", {"content_id": s["id"], "platform": "instagram"})
        fb = db.one("publications", {"content_id": s["id"], "platform": "facebook"})
        try:
            if not instagram:
                raise _SkipInstagram()
            if not meta.ig_configured():
                # A platform the channel was never connected to is setup work, not a failed upload.
                raise _NotConnected("instagram")
            if ig and ig.get("platform_id"):
                r = {"id": ig["platform_id"], "url": ig.get("url")}
                mention_metadata = ig.get("error")
            else:
                ig_caption, mention_metadata = instagram_caption(db, s, channel, caption)
                r = meta.publish_instagram_reel(_local_file(db, s), ig_caption)
            record(db, {"content_id": s["id"], "platform": "instagram", "platform_id": r["id"], "url": r.get("url"), "privacy": "public",
                                       "status": "live", "published_at": (ig or {}).get("published_at") or now_iso(),
                                       "error": mention_metadata}, on="content_id,platform")
            results.append({"platform": "instagram", "content_id": s["id"], **r})
        except _SkipInstagram:
            pass
        except _NotConnected:
            if meta.ig_blocked():
                log.info("instagram: %s is paused or locked; skipped", channel.key)
            else:
                log.info("instagram: %s has no Instagram connected; skipped", channel.key)
        except meta.IgSkip as e:
            # Post limit / publishing quota / pause: quiet, no failed row; a later sync posts it while fresh.
            log.info("instagram: %s", e)
        except meta.IgLocked as e:
            # Lock already recorded (ig_locked_<key>) and sent to the owner; no failed row, so nothing retries it.
            log.error("instagram: %s", e)
        except Exception as e:
            log.error("instagram failed: %s", e)
            record(db, {"content_id": s["id"], "platform": "instagram", "status": "failed", "error": str(e)[:500]}, on="content_id,platform")
        try:
            if not facebook:
                raise _SkipFacebook()
            if not meta.fb_configured():
                raise _NotConnected("facebook")
            if fb and fb.get("platform_id"):
                r = {"id": fb["platform_id"], "url": fb.get("url")}
            else:
                r = meta.publish_facebook_reel(_local_file(db, s), caption)
            record(db, {"content_id": s["id"], "platform": "facebook", "platform_id": r["id"], "url": r.get("url"), "privacy": "public",
                                       "status": "live", "published_at": now_iso()}, on="content_id,platform")
            results.append({"platform": "facebook", "content_id": s["id"], **r})
        except _SkipFacebook:
            pass  # the caller posts the Facebook Reel itself (scripts/publish_lab_short.py)
        except _NotConnected:
            log.info("facebook: %s has no Facebook Page connected; skipped", channel.key)
        except Exception as e:
            log.error("facebook failed: %s", e)
            record(db, {"content_id": s["id"], "platform": "facebook", "status": "failed", "error": str(e)[:500]}, on="content_id,platform")
    elif meta.configured():
        log.info("meta: skipping reels while publish_privacy is private (Reels cannot be scheduled private)")

    if results:
        db.update("content", {"id": s["id"]}, {"status": "published"})
    return results


def mark_published_now(db, content_id: str) -> int:
    """Owner `--now` runs: public uploads went live at once, so record publish_at as now.

    The calendar slot chosen for the row would otherwise stay in the future, holding that slot
    and making Reels wait for it (reels_wait_for_youtube). Only public live YouTube rows of the
    content and its child Shorts change. Returns the number of rows updated.
    """
    ids = [content_id] + [r["id"] for r in db.select("content", {"parent_id": content_id})]
    now = datetime.now(timezone.utc).isoformat()
    n = 0
    for cid in ids:
        for p in db.select("publications", {"content_id": cid, "platform": "youtube"}):
            if p.get("status") == "live" and p.get("privacy") == "public":
                db.update("publications", {"id": p["id"]}, {"publish_at": now})
                n += 1
    return n


def publish_all(db, content_id, privacy="private", channel=None):
    long = db.one("content", {"id": content_id})
    channel = channel or Channel(long.get("channel") or "futurework")
    youtube.use_channel(channel); meta.use_channel(channel)
    slot = _next_slot(db, "long", channel, content_id=content_id)
    results = []
    long_url = None
    if youtube.configured():
        try:
            r = _youtube_publish(db, long, channel, privacy, slot)
            if r:
                results.append(r)
                long_url = r["url"]
        except Exception as e:
            log.error("youtube long deferred for %s (%s)", content_id, type(e).__name__)
    parent_pub = db.one("publications", {"content_id": content_id, "platform": "youtube"})
    if parent_pub and parent_pub.get("publish_at"):
        slot = datetime.fromisoformat(parent_pub["publish_at"].replace("Z", "+00:00"))
    previous_short = None
    shorts = db.select("content", {"parent_id": content_id, "kind": "short"}, order="id")
    if channel.cfg.get("rotate_shorts_order") and shorts and slot:
        # Shift the Shorts' slot order by one each day so every child takes every hour in turn
        # (Ten Tongues: separates the posting-hour effect from the language effect).
        k = slot.date().toordinal() % len(shorts)
        shorts = shorts[k:] + shorts[:k]
    for i, short in enumerate(shorts):
        if short.get("qa_status") != "passed":
            continue
        tags = short_tags(short, channel, long.get("tags") or [])
        if tags != (short.get("tags") or []):
            short["tags"] = tags
            db.update("content", {"id": short["id"]}, {"tags": tags})
        short_slot = _next_slot(db, "short", channel, parent_slot=slot, after=previous_short, content_id=short["id"])
        results.extend(publish_short(db, short, channel, privacy, long_url, slot=short_slot))
        previous_short = short_slot
    return results


def drain_youtube_queue(db, channel):
    youtube.use_channel(channel)
    from .reconcile import reconcile_uploads
    reconcile_uploads(db, channel)
    ids = {r["id"] for r in db.select("content", {"channel": channel.key}, cols="id")}
    queued = [p for p in db.select("publications", {"platform": "youtube", "status": "queued"}, order="publish_at")
              if p["content_id"] in ids]
    # Full rows (script, qa_notes) only for what is actually queued: whole-channel reads cost Supabase egress.
    rows = {r["id"]: r for r in db.select("content", in_={"id": sorted({p["content_id"] for p in queued})})} if queued else {}
    drained = 0
    if youtube.configured():
        for p in queued:
            slot = datetime.fromisoformat(p["publish_at"].replace("Z", "+00:00"))
            try:
                r = _youtube_publish(db, rows[p["content_id"]], channel, p.get("privacy") or "private", slot, draining=True)
            except Exception as e:
                current = db.one("publications", {"id": p["id"]}) or {}
                if current.get("platform_id") or current.get("status") != "queued":
                    # Another worker may have claimed or completed this item.
                    continue
                try:
                    previous = json.loads(current.get("error") or "{}")
                    if previous.get("upload_uncertain"):
                        continue
                    attempts = previous.get("drain_attempts", 0)
                except (ValueError, AttributeError):
                    attempts = 0
                attempts += 1
                publication_update(db, {"id": p["id"], "status": "queued", "error": current.get("error")}, {
                    "status": "failed" if attempts >= 3 else "queued",
                    "error": json.dumps({"drain_attempts": attempts, "error": "Queue drain failed: " + type(e).__name__})})
                log.error("youtube queue drain failed for %s (%s)", p["content_id"], type(e).__name__)
                continue
            if not r:
                current = db.one("publications", {"id": p["id"]})
                if current and current.get("status") == "queued":
                    break
                continue
            drained += 1
    remaining = sum(1 for p in db.select("publications", {"platform": "youtube", "status": "queued"}) if p["content_id"] in rows)
    log.info("youtube queue[%s]: drained %d, remaining %d", channel.key, drained, remaining)
    return drained
