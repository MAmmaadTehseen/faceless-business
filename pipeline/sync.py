"""Pull metrics and comments for every live publication into the DB. Full sync runs every 6h;
`--stats-only` (every 30 min) refreshes only the view/like/comment counts of recent posts."""
from __future__ import annotations

import time
import re

from .common import Channel, log, now_iso
from .db import DB
from .publish import meta, youtube, drain_youtube_queue, follow_youtube_to_reels

FLAG = re.compile(r"\b(lawsuit|lawyer|sue|legal action|defam|copyright|dmca|refund|chargeback|scam|fraud|suicide|kill (my|your)self|diagnos|prescri|medical advice|overdose|invest(ment)? advice|guaranteed returns)\b", re.I)
ABUSE = re.compile(r"\b(idiot|stupid|moron|trash|garbage channel|fake|bot channel|ai slop)\b", re.I)

# A run row is only trustworthy as "in flight" while a workflow could still own it. produce jobs
# time out at 180 min and words at 150 min; anything still 'running' past twice that is a corpse
# from a cancelled/killed job (the 2026-11-30 words row left by the Supabase 402, rows from
# 11-25 bank crashes). The reaper closes them as failed so fill-gap/day-covered logic is not
# blocked forever by a run that cannot finish.
STALE_RUN_HOURS = 6


def reap_stale_runs(db, *, hours=STALE_RUN_HOURS):
    """Mark run rows still 'running' after `hours` as failed so they stop counting as in flight."""
    from datetime import datetime, timedelta, timezone
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    closed = 0
    for r in db.select("runs", {"status": "running"}, cols="id,status,started_at"):
        stamp = str(r.get("started_at") or r.get("created_at") or "") or None
        try:
            started = datetime.fromisoformat(stamp) if stamp else None
        except ValueError:
            started = None
        if started and started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        if started is None or started >= cutoff:
            continue  # unknown age is left alone: only provably old rows are closed
        db.update("runs", {"id": r["id"]}, {"status": "failed", "finished_at": now_iso(),
                                            "log": "stale run reaped by sync (workflow died without closing the row)"})
        closed += 1
    if closed:
        log.info("sync: reaped %d stale running run rows (> %dh)", closed, hours)
    return closed


def flag_reason(text: str) -> str | None:
    if FLAG.search(text):
        return "sensitive: " + FLAG.search(text).group(0)
    if ABUSE.search(text):
        return "hostile"
    return None


def comments_grew(db, publication_id, count) -> bool:
    """Re-read YouTube comment threads only when the public count rose since the last sync.

    Each commentThreads.list is a quota unit outside the reservation ledger, and sync runs
    several times a day over every commented video, so unchanged threads were re-read for
    nothing (2026-11-25: Google refused reads while the ledger still showed the read reserve).
    """
    if not count:
        return False
    last = db.latest_metrics(publication_id)
    return last is None or (last.get("comments") or 0) < count


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--drain-only", action="store_true")
    ap.add_argument("--channel", choices=Channel.keys() + ["filmreview"])
    ap.add_argument("--stats-only", action="store_true",
                    help="only refresh counts of posts from the last --recent-days (light 30-minute job)")
    ap.add_argument("--recent-days", type=float, default=STATS_RECENT_DAYS)
    args = ap.parse_args()
    db = DB()
    if args.stats_only:
        for key in [args.channel] if args.channel else Channel.keys():
            try:
                started = time.monotonic()
                n = sync_recent_stats(db, Channel(key), days=args.recent_days)
                log.info("stats %s: %d new snapshots in %.0fs", key, n, time.monotonic() - started)
            except Exception as e:
                log.error("stats %s failed: %s", key, e)
        return
    reap_stale_runs(db)
    for key in ([args.channel] if args.channel else Channel.keys() + ["filmreview"]):
        try:
            # The film recap channel keeps local.json (no crons), but its YouTube metrics and comments
            # still belong in the dashboard.
            channel = _film_channel() if key == "filmreview" else Channel(key)
            started = time.monotonic()
            (drain_youtube_queue if args.drain_only else sync_channel)(db, channel)
            log.info("sync %s took %.0fs", key, time.monotonic() - started)
        except Exception as e:
            log.error("sync %s failed: %s", key, e)
    if not args.drain_only:
        try:  # dashboard /monetization: followers, watch hours, Shorts views (one settings row)
            from .monetization import update as monetization_update
            monetization_update(db, [args.channel] if args.channel else Channel.keys())
        except Exception as e:
            log.warning("monetization snapshot skipped: %s", e)


def _film_channel():
    from .recap.channel import FilmReviewChannel
    return FilmReviewChannel()


def sync_channel(db, channel):
    drain_youtube_queue(db, channel)
    youtube.use_channel(channel); meta.use_channel(channel)
    try:
        meta.refresh_ig_token(db, channel)
    except Exception as e:
        log.warning("ig token refresh skipped for %s: %s", channel.key, e)
    try:
        from .publish import retry_pending_thumbnails
        if youtube.configured() and not youtube.auth_failed(channel):
            retry_pending_thumbnails(db, channel)
    except Exception as e:
        log.warning("thumbnail retry skipped for %s: %s", channel.key, e)
    try:
        from .publish.hub_share import backfill_articles
        backfill_articles(db, channel)
    except Exception as e:
        log.warning("hub article share skipped for %s: %s", channel.key, e)
    ids = {c["id"] for c in db.select("content", {"channel": channel.key}, cols="id")}
    pubs = [p for p in db.select("publications", {"status": "live"}, cols=PUB_COLS) if p["content_id"] in ids]
    if not pubs:
        return
    pending_metrics = []
    yt_pubs = [p for p in pubs if p["platform"] == "youtube" and p.get("platform_id")]
    if yt_pubs and youtube.configured() and not youtube.auth_failed(channel):
        ids = [p["platform_id"] for p in yt_pubs]
        st = youtube.stats(ids)
        an = youtube.analytics(ids)
        for p in yt_pubs:
            s = st.get(p["platform_id"])
            if not s:
                continue
            a = an.get(p["platform_id"], {})
            pending_metrics.append({"publication_id": p["id"], "views": s["views"], "likes": s["likes"], "comments": s["comments"],
                                  "ctr": a.get("ctr"), "avg_view_duration_sec": a.get("avg_view_duration_sec"), "impressions": a.get("impressions")})
            if s["privacy"] != p.get("privacy"):
                db.update("publications", {"id": p["id"]}, {"privacy": s["privacy"]})
            if comments_grew(db, p["id"], s["comments"]):
                store_comments(db, p, "youtube", youtube.comments(p["platform_id"]))
    if meta.configured():
        # Insights and comments are one slow Graph call each per Reel; fetch them in parallel,
        # then write to the database from this thread.
        from concurrent.futures import ThreadPoolExecutor

        def fetch(p):
            try:
                if p["platform"] == "instagram":
                    return p, meta.ig_insights(p["platform_id"]), list(meta.ig_comments(p["platform_id"])), None
                return p, meta.fb_insights(p["platform_id"]), list(meta.fb_comments(p["platform_id"])), None
            except Exception as e:
                return p, None, [], e

        ig_off = meta.ig_blocked(channel.key)  # paused or locked: no Instagram reads at all
        social = [p for p in pubs if p["platform"] in ("instagram", "facebook") and p.get("platform_id")
                  and not (ig_off and p["platform"] == "instagram")]
        with ThreadPoolExecutor(max_workers=8) as pool:
            for p, m, comments, err in pool.map(fetch, social):
                if err:
                    log.warning("%s sync failed %s: %s", "ig" if p["platform"] == "instagram" else "fb", p["platform_id"], err)
                    continue
                pending_metrics.append({"publication_id": p["id"], **m})
                store_comments(db, p, p["platform"], comments)
    db.insert_many("metrics", pending_metrics)
    try:
        follow_youtube_to_reels(db, channel)
    except Exception as e:
        log.error("reels follow-up failed for %s: %s", channel.key, e)
    from .publish.media_prune import prune_media
    prune_media(db, channel)  # after follow-up, so a Short in its Reels window keeps its copy
    try:
        from .retention_review import review
        review(db, channel)
    except Exception as e:
        log.warning("retention review skipped for %s: %s", channel.key, e)
    try:
        from .publish.short_links import comment_long_links
        comment_long_links(db, channel)
    except Exception as e:
        log.warning("short link comments skipped for %s: %s", channel.key, e)
    try:
        from .publish.reschedule import compress
        moved = compress(db, channel)
        if moved:
            log.info("sync[%s]: compressed schedule, %d uploads moved earlier", channel.key, moved)
    except Exception as e:
        log.warning("schedule compression skipped for %s: %s", channel.key, e)
    log.info("sync[%s]: %d publications", channel.key, len(pubs))


PUB_COLS = "id,content_id,platform,platform_id,privacy,published_at"
STATS_RECENT_DAYS = 3


def _latest_by_pub(db, pub_ids):
    """Newest snapshot per publication: migration 017's latest_metrics RPC (one row each) on Supabase."""
    if not pub_ids:
        return {}
    if getattr(db, "sb", None):
        out = {}
        for i in range(0, len(pub_ids), 200):
            rows = db.sb.rpc("latest_metrics", {"p_ids": pub_ids[i:i + 200]}).execute().data or []
            out.update({r["publication_id"]: r for r in rows})
        return out
    return {pid: m for pid in pub_ids if (m := db.latest_metrics(pid))}


def sync_recent_stats(db, channel, *, days=STATS_RECENT_DAYS):
    """Light counts refresh for posts published in the last `days`: no comments, queue, articles or
    schedule work, narrow columns only, and a snapshot is written only when a count changed.
    Comments have their own 10-minute poll; everything else stays in the 6-hourly full sync."""
    from datetime import datetime, timedelta, timezone
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    pubs = [p for p in db.select("publications", {"status": "live"}, cols=PUB_COLS, gte={"published_at": since},
                                 like={"content_id": f"{channel.key}-%"}) if p.get("platform_id")]
    if not pubs:
        return 0
    youtube.use_channel(channel); meta.use_channel(channel)
    fresh = []
    yt_pubs = [p for p in pubs if p["platform"] == "youtube"]
    if yt_pubs and youtube.configured() and not youtube.auth_failed(channel):
        vids = [p["platform_id"] for p in yt_pubs]
        st, an = youtube.stats(vids), youtube.analytics(vids)
        for p in yt_pubs:
            if s := st.get(p["platform_id"]):
                a = an.get(p["platform_id"], {})
                fresh.append({"publication_id": p["id"], "views": s["views"], "likes": s["likes"], "comments": s["comments"],
                              "ctr": a.get("ctr"), "avg_view_duration_sec": a.get("avg_view_duration_sec"), "impressions": None})
    social = [p for p in pubs if p["platform"] in ("instagram", "facebook")]
    if social and meta.configured():
        from concurrent.futures import ThreadPoolExecutor

        def fetch(p):
            try:
                return p, (meta.ig_insights if p["platform"] == "instagram" else meta.fb_insights)(p["platform_id"])
            except Exception as e:
                log.warning("stats %s %s: %s", p["platform"], p["platform_id"], e)
                return p, None
        with ThreadPoolExecutor(max_workers=8) as pool:
            fresh += [{"publication_id": p["id"], **m} for p, m in pool.map(fetch, social) if m]
    last = _latest_by_pub(db, [m["publication_id"] for m in fresh])
    changed = [m for m in fresh if not (old := last.get(m["publication_id"])) or
               any((old.get(k) or 0) != (m.get(k) or 0) for k in ("views", "likes", "comments"))]
    db.insert_many("metrics", changed)
    return len(changed)


def store_comments(db, pub, platform, comments):
    """Store viewer comments. Replies (`<root>.<reply>` ids) are kept only inside threads the channel
    is part of: the root is our own comment (e.g. the Short link comment) or we already replied there.
    Our own comments are never stored."""
    own_roots = {c["platform_comment_id"].split(".", 1)[0] for c in comments if c.get("is_own")}
    for c in comments:
        if c.pop("is_own", False):
            continue
        pcid = c["platform_comment_id"]
        if "." in pcid:
            root = pcid.split(".", 1)[0]
            if root not in own_roots and not _we_replied(db, root):
                continue
        _store_comment(db, pub, platform, c)


def _we_replied(db, root):
    row = db.one("comments", {"platform_comment_id": root})
    return bool(row and row.get("reply_status") == "sent")


def _store_comment(db, pub, platform, c):
    if db.one("comments", {"platform_comment_id": c["platform_comment_id"]}):
        return
    reason = flag_reason(c["text"])
    db.insert("comments", {"publication_id": pub["id"], "platform": platform, "platform_comment_id": c["platform_comment_id"],
                           "author": c.get("author"), "text": c["text"], "posted_at": c.get("posted_at"),
                           "flagged": bool(reason), "flag_reason": reason, "reply_status": "new"})


if __name__ == "__main__":
    main()
