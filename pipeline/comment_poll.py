"""Fast comment check (comments.yml, every 10 min): find new comments cheaply, then answer them.

Per channel:
- Instagram (at most every INSTAGRAM_EVERY_MIN = 2 h, setting `comment_poll_ig_at_<key>`; skipped while paused
  or locked): one `/{ig user}/media?fields=comments_count` call; comments are read only for media whose
  count grew since the last check (counts cached in setting `ig_comment_counts_<key>`). Free.
- Facebook: one `/{page}/video_reels?fields=comments.summary` call, same idea (`fb_comment_counts_<key>`). Free.
- YouTube (at most every YOUTUBE_EVERY_MIN, setting `comment_poll_youtube_at_<key>`): one 1-unit
  `commentThreads.list(allThreadsRelatedToChannelId)` for the newest threads on all videos, plus 1 unit per
  thread we replied to in the last FOLLOW_DAYS (max FOLLOW_MAX) to catch follow-ups. Units are booked in
  the quota ledger and the poll is skipped while fewer than YT_KEEP_UNITS remain, so uploads always win.
Then `engage.engage_channel` drafts/sends, which only calls the model when there is something new.
Database reads stay small (Supabase egress): only ids returned by the APIs are looked up.
The 6-hourly sync keeps its full per-video pass as the safety net.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone

import requests

from . import engage
from .common import Channel, CostGuard, log, now_iso
from .db import DB
from .publish import meta, youtube
from .publish.quota import reserve
from .sync import store_comments

YOUTUBE_EVERY_MIN = 30
INSTAGRAM_EVERY_MIN = 120
YT_KEEP_UNITS = 3000
FOLLOW_DAYS = 7
FOLLOW_MAX = 5
FROZEN = {"futurework", "tradewinds", "filmreview"}


def _pubs_by_platform_id(db, platform, ids):
    ids = [i for i in ids if i]
    if not ids:
        return {}
    return {p["platform_id"]: p for p in db.select("publications", {"platform": platform}, in_={"platform_id": ids})}


def _new_only(db, rows):
    ids = [r["platform_comment_id"] for r in rows]
    if not ids:
        return rows
    known = {c["platform_comment_id"] for c in db.select("comments", in_={"platform_comment_id": ids})}
    return [r for r in rows if r["platform_comment_id"] not in known]


def _store(db, platform, groups):
    """groups: [(platform media/video id, rows)]. Returns count of new rows stored."""
    groups = [(vid, rows) for vid, rows in groups if rows]
    pubs = _pubs_by_platform_id(db, platform, list({vid for vid, _ in groups}))
    before = 0
    for vid, rows in groups:
        pub = pubs.get(vid)
        if not pub:
            continue
        fresh = _new_only(db, rows)
        if not any(not r.get("is_own") for r in fresh):
            continue
        n = len(db.select("comments", {"publication_id": pub["id"]}))
        store_comments(db, pub, platform, rows)
        before += len(db.select("comments", {"publication_id": pub["id"]})) - n
    return before


def _grown(db, key, counts):
    """Ids whose comment count rose since the cached counts; refreshes the cache when it changed."""
    old = db.setting(key, {}) or {}
    grown = [i for i, n in counts.items() if n and n > int(old.get(i, 0) or 0)]
    if counts != {k: old.get(k) for k in counts}:
        db.set_setting(key, {**old, **counts})
    return grown


def _instagram_due(db, channel, now):
    last = db.setting(f"comment_poll_ig_at_{channel.key}")
    try:
        return not last or now - datetime.fromisoformat(str(last)) >= timedelta(minutes=INSTAGRAM_EVERY_MIN - 2)
    except ValueError:
        return True


def poll_instagram(db, channel, now=None):
    """At most every INSTAGRAM_EVERY_MIN per account (2026-12-11: steady automated reads from brand-new
    accounts were part of the lock pattern); never while the account is paused or locked."""
    now = now or datetime.now(timezone.utc)
    if not meta.ig_configured() or not _instagram_due(db, channel, now):
        return 0
    db.set_setting(f"comment_poll_ig_at_{channel.key}", now.isoformat())
    uid = channel.env("META_IG_USER_ID")
    r = meta._ig_call("get", f"{meta.IG}/{uid}/media", params={"fields": "id,comments_count", "limit": 100,
                                                               "access_token": meta._ig_tok()}).json()
    counts = {m["id"]: int(m.get("comments_count") or 0) for m in r.get("data", [])}
    grown = _grown(db, f"ig_comment_counts_{channel.key}", counts)
    return _store(db, "instagram", [(m, meta.ig_comments(m)) for m in grown])


def poll_facebook(db, channel):
    if not meta.fb_configured():
        return 0
    page = channel.env("META_PAGE_ID")
    r = requests.get(f"{meta.G}/{page}/video_reels", params={"fields": "id,comments.summary(true).limit(0)", "limit": 100,
                                                             "access_token": meta._tok()}, timeout=30).json()
    counts = {v["id"]: int(((v.get("comments") or {}).get("summary") or {}).get("total_count") or 0) for v in r.get("data", [])}
    grown = _grown(db, f"fb_comment_counts_{channel.key}", counts)
    return _store(db, "facebook", [(v, meta.fb_comments(v)) for v in grown])


def _youtube_due(db, channel, now):
    last = db.setting(f"comment_poll_youtube_at_{channel.key}")
    try:
        return not last or now - datetime.fromisoformat(str(last)) >= timedelta(minutes=YOUTUBE_EVERY_MIN - 2)
    except ValueError:
        return True


def _followup_roots(db, channel):
    """Top-level YouTube comments we replied to recently (where a viewer may answer back)."""
    since = (datetime.now(timezone.utc) - timedelta(days=FOLLOW_DAYS)).isoformat()
    rows = db.select("comments", {"platform": "youtube", "reply_status": "sent"}, gte={"reply_sent_at": since},
                     order="reply_sent_at", desc=True, limit=50)
    if not rows:
        return []
    pubs = {p["id"]: p for p in db.select("publications", in_={"id": list({r["publication_id"] for r in rows})})}
    content_ids = list({p["content_id"] for p in pubs.values()})
    mine = {c["id"] for c in db.select("content", {"channel": channel.key}, in_={"id": content_ids})} if content_ids else set()
    roots, out = set(), []
    for r in rows:
        pub = pubs.get(r["publication_id"])
        root = r["platform_comment_id"].split(".", 1)[0]
        if pub and pub["content_id"] in mine and root not in roots:
            roots.add(root); out.append((pub["platform_id"], root))
    return out[:FOLLOW_MAX]


def poll_youtube(db, channel, now):
    if not youtube.configured() or youtube.auth_failed(channel) or not _youtube_due(db, channel, now):
        return 0
    follow = _followup_roots(db, channel)
    # +1 for channels.list(mine) behind _my_channel_id, once per process per channel
    if not reserve(db, 2 + len(follow), keep_reserve=YT_KEEP_UNITS):
        log.info("comment poll[%s]: YouTube quota tight, skipped", channel.key)
        return 0
    db.set_setting(f"comment_poll_youtube_at_{channel.key}", now.isoformat())
    groups = youtube.channel_threads()
    for vid, root in follow:
        try:
            groups.append((vid, youtube.thread_replies(root)))
        except Exception as e:
            log.warning("comment poll[%s]: follow-up read failed for %s: %s", channel.key, root, e)
    found = _store(db, "youtube", groups)
    try:
        from .publish.first_comment import ask_questions
        ask_questions(db, channel, now)
    except Exception as e:
        log.warning("comment poll[%s]: question comments skipped: %s", channel.key, e)
    return found


def poll_channel(db, channel, now=None):
    """Fetch new comments for one channel; returns how many new viewer comments were stored."""
    now = now or datetime.now(timezone.utc)
    youtube.use_channel(channel); meta.use_channel(channel)
    found = 0
    for name, fn in (("youtube", lambda: poll_youtube(db, channel, now)),
                     ("instagram", lambda: poll_instagram(db, channel, now)),
                     ("facebook", lambda: poll_facebook(db, channel))):
        try:
            found += fn()
        except Exception as e:
            log.warning("comment poll[%s] %s failed: %s", channel.key, name, e)
    log.info("comment poll[%s]: %d new", channel.key, found)
    return found


def approved_channels(db) -> set[str]:
    """Channels with owner-approved replies waiting to be sent (dashboard Inbox > Held)."""
    rows = db.select("comments", {"reply_status": "approved"}, limit=50)
    if not rows:
        return set()
    pubs = db.select("publications", in_={"id": list({r["publication_id"] for r in rows})})
    content = db.select("content", in_={"id": list({p["content_id"] for p in pubs})}) if pubs else []
    return {c["channel"] for c in content}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--channel", choices=Channel.keys())
    args = ap.parse_args()
    db = DB()
    draft = CostGuard(db).check("engage", 0.05)
    keys = [args.channel] if args.channel else [k for k in Channel.keys() if k not in FROZEN]
    todo = set()
    for key in keys:
        try:
            if poll_channel(db, Channel(key)):
                todo.add(key)
        except Exception as e:
            log.error("comment poll %s failed: %s", key, e)
    todo |= approved_channels(db) & set(Channel.keys())
    for key in sorted(todo):
        try:
            engage.engage_channel(db, Channel(key), draft=draft)
        except Exception as e:
            log.error("engage %s failed: %s", key, e)


if __name__ == "__main__":
    main()
