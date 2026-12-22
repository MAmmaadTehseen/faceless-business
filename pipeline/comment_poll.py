"""Fast comment check (comments.yml, every 3 min): find new comments cheaply, then answer them.

- YouTube, every run: one shared `videos.list` read (1 unit per 50 videos, any channel's login) gives the comment
  counts of all channels' videos from the last COUNT_DAYS; every COUNT_OLD_EVERY_MIN it covers COUNT_OLD_DAYS.
  Only videos whose count grew (setting `yt_comment_counts`) have their threads read, replies included (1 unit each).
  Safety net per channel every YOUTUBE_EVERY_MIN (setting `comment_poll_youtube_at_<key>`): the newest threads on
  all videos (1 unit) plus the threads we replied to in the last FOLLOW_DAYS (max FOLLOW_MAX, 1 unit each).
  Everything is booked in the quota ledger and skipped while fewer than YT_KEEP_UNITS remain: uploads always win.
- Facebook, every run: one `/{page}/video_reels?fields=comments.summary` call per Page; comments are read only for
  Reels whose count grew (counts cached in `fb_comment_counts_<key>`). Free.
- Instagram, every run (skipped while paused or locked): same idea with one `/media?fields=comments_count` call
  (`ig_comment_counts_<key>`), at most INSTAGRAM_READS media read per run.
Then `engage.engage_channel` drafts/sends, which only calls the model when there is something new.
Database reads stay small (Supabase egress): only ids returned by the APIs are looked up.
The 6-hourly sync keeps its full per-video pass as the last safety net.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone

import requests

from . import engage
from .common import Channel, CostGuard, log
from .db import DB
from .publish import comment_dm, meta, youtube
from .publish.quota import reserve
from .sync import store_comments

YOUTUBE_EVERY_MIN = 120     # full thread read per channel; the counts below catch new comments within minutes
QUESTIONS_EVERY_MIN = 30    # our own question comments on new Shorts (publish/first_comment.py)
INSTAGRAM_READS = 3         # media read per poll
COUNT_DAYS = 7
COUNT_OLD_DAYS = 90
COUNT_OLD_EVERY_MIN = 30
FB_RETRY_MIN = 120         # after Facebook refused a Page's login: wait this long before asking again
COUNT_TRIES = 3             # a count can rise before the comment is readable, and our own replies raise it too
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


def _due(db, key, minutes, now):
    """True when the time saved in setting `key` is at least `minutes` ago (2 min tolerance) or missing."""
    last = db.setting(key)
    try:
        return not last or now - datetime.fromisoformat(str(last)) >= timedelta(minutes=minutes - 2)
    except ValueError:
        return True


def _grown(old, counts):
    """Ids whose comment count rose since the cached counts `old`."""
    return [i for i, n in counts.items() if n > int(old.get(i, 0) or 0)]


def _save_counts(db, key, old, counts):
    if any(old.get(k) != n for k, n in counts.items()):
        db.set_setting(key, {**old, **counts})


def _graph_data(r):
    if r.get("error"):
        raise RuntimeError(f"Graph error: {r['error'].get('message', r['error'])}")
    return r.get("data", [])


def poll_instagram(db, channel):
    """Every run since 2026-12-18 (owner decision; it was every 2 h after the account locks). Never while the
    account is paused or locked: `meta._ig_call` refuses."""
    if not meta.ig_configured():
        return 0
    uid, key = channel.env("META_IG_USER_ID"), f"ig_comment_counts_{channel.key}"
    data = _graph_data(meta._ig_call("get", f"{meta.IG}/{uid}/media", params={"fields": "id,comments_count", "limit": 100,
                                                                              "access_token": meta._ig_tok()}).json())
    counts = {m["id"]: int(m.get("comments_count") or 0) for m in data}
    old = db.setting(key, {}) or {}
    tries, groups, waiting = dict(old.get("_tries") or {}), [], _grown(old, counts)
    unread = set(waiting)
    for m in waiting[:INSTAGRAM_READS]:
        rows = meta.ig_comments(m)
        tries[m] = int(tries.get(m, 0)) + 1
        if rows:
            groups.append((m, rows))
        else:
            log.warning("comment poll[%s]: Instagram counts %d comments on %s but returned none", channel.key, counts[m], m)
        if rows or tries[m] >= COUNT_TRIES:
            unread.discard(m); tries.pop(m)
    if groups and comment_dm.config(channel):
        try:
            comment_dm.queue(db, channel, groups, _pubs_by_platform_id(db, "instagram", [m for m, _ in groups]))
        except Exception as e:
            log.warning("comment dm[%s] queue failed: %s", channel.key, e)
    found = _store(db, "instagram", groups)
    _save_counts(db, key, old, {"_tries": tries, **{m: n for m, n in counts.items() if m not in unread}})
    return found


def poll_facebook(db, channel, now=None):
    if not meta.fb_configured():
        return 0
    page, key, dead = channel.env("META_PAGE_ID"), f"fb_comment_counts_{channel.key}", f"fb_login_refused_at_{channel.key}"
    if not _due(db, dead, FB_RETRY_MIN, now or datetime.now(timezone.utc)):
        return 0
    body = requests.get(f"{meta.G}/{page}/video_reels", params={
        "fields": "id,comments.summary(true).limit(0)", "limit": 100, "access_token": meta._tok()}, timeout=30).json()
    if (body.get("error") or {}).get("code") == 190:  # logged out (2026-12-19): do not hammer Meta with a dead token
        db.set_setting(dead, (now or datetime.now(timezone.utc)).isoformat())
    data = _graph_data(body)
    counts = {v["id"]: int(((v.get("comments") or {}).get("summary") or {}).get("total_count") or 0) for v in data}
    old = db.setting(key, {}) or {}
    found = _store(db, "facebook", [(v, meta.fb_comments(v)) for v in _grown(old, counts)])
    _save_counts(db, key, old, counts)  # only after a successful read, so a failed one is tried again
    return found


def youtube_counts(db, keys, now):
    """{video id: comment count} of the channels' recent videos, in one shared read."""
    old = _due(db, "comment_poll_counts_old_at", COUNT_OLD_EVERY_MIN, now)
    since = now - timedelta(days=COUNT_OLD_DAYS if old else COUNT_DAYS)
    rows = db.select("publications", {"status": "live", "platform": "youtube"}, cols="content_id,platform_id",
                     gte={"published_at": since.isoformat()})
    pubs = [p for p in rows if p["platform_id"] and p["content_id"].startswith(tuple(f"{k}-" for k in keys))]
    ids = [p["platform_id"] for p in pubs]
    for key in keys if ids else ():
        channel = Channel(key)
        youtube.use_channel(channel)
        if not youtube.configured() or youtube.auth_failed(channel):
            continue
        if not reserve(db, -(-len(ids) // 50), keep_reserve=YT_KEEP_UNITS):
            log.info("comment poll: YouTube quota tight, counts skipped")
            return {}, {}
        try:
            counts = {v: s["comments"] for v, s in youtube.stats(ids).items()}
        except youtube.YouTubeAuthExpired:
            log.warning("comment poll: login of %s expired, trying the next channel", key)
            continue
        if old:
            db.set_setting("comment_poll_counts_old_at", now.isoformat())
        return counts, {p["platform_id"]: next(k for k in keys if p["content_id"].startswith(f"{k}-")) for p in pubs}
    return {}, {}


class YouTubeGrowth:
    """Which videos have more comments than last time. A video is settled once its new comment was stored or
    after COUNT_TRIES reads without one. Setting `yt_comment_counts` = {"seen": {id: n}, "tries": {id: n}}."""
    KEY = "yt_comment_counts"

    def __init__(self, db, keys, now):
        self.db = db
        self.counts, owner = youtube_counts(db, keys, now)
        self.before = db.setting(self.KEY) if self.counts else None
        saved = self.before or {}
        self.seen, self.tries = dict(saved.get("seen") or {}), dict(saved.get("tries") or {})
        self.grown: dict[str, list[str]] = {}
        for vid, n in self.counts.items():
            if self.before and n > int(self.seen.get(vid, 0)):
                self.grown.setdefault(owner[vid], []).append(vid)
            else:  # first run ever: only remember the counts
                self.seen[vid] = n; self.tries.pop(vid, None)

    def read(self, vid, found):
        self.tries[vid] = int(self.tries.get(vid, 0)) + 1
        if found or self.tries[vid] >= COUNT_TRIES:
            self.seen[vid] = self.counts[vid]; self.tries.pop(vid)

    def save(self):
        state = {"seen": self.seen, "tries": self.tries}
        if self.counts and state != self.before:
            self.db.set_setting(self.KEY, state)


def read_grown(db, channel, growth):
    """Read the threads of this channel's videos whose comment count grew."""
    found = 0
    for vid in growth.grown.get(channel.key, []):
        # +1 for channels.list(mine) behind _my_channel_id, once per process per channel
        if not reserve(db, 2, keep_reserve=YT_KEEP_UNITS):
            log.info("comment poll[%s]: YouTube quota tight, skipped", channel.key)
            break
        n = 0
        try:
            n = _store(db, "youtube", [(vid, youtube.comments(vid))])
        finally:
            growth.read(vid, n)
        found += n
    return found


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


def ask_questions(db, channel, now):
    due = f"comment_poll_questions_at_{channel.key}"
    if not _due(db, due, QUESTIONS_EVERY_MIN, now):
        return
    db.set_setting(due, now.isoformat())
    try:
        from .publish import first_comment
        first_comment.ask_questions(db, channel, now)
        first_comment.post_answers(db, channel, now)
    except Exception as e:
        log.warning("comment poll[%s]: question comments skipped: %s", channel.key, e)


def poll_youtube(db, channel, now, growth=None):
    if not youtube.configured() or youtube.auth_failed(channel):
        return 0
    found = read_grown(db, channel, growth) if growth else 0
    ask_questions(db, channel, now)
    if not _due(db, f"comment_poll_youtube_at_{channel.key}", YOUTUBE_EVERY_MIN, now):
        return found
    follow = _followup_roots(db, channel)
    # +1 for channels.list(mine) behind _my_channel_id, once per process per channel
    if not reserve(db, 2 + len(follow), keep_reserve=YT_KEEP_UNITS):
        log.info("comment poll[%s]: YouTube quota tight, skipped", channel.key)
        return found
    db.set_setting(f"comment_poll_youtube_at_{channel.key}", now.isoformat())
    groups = youtube.channel_threads()
    for vid, root in follow:
        try:
            groups.append((vid, youtube.thread_replies(root)))
        except Exception as e:
            log.warning("comment poll[%s]: follow-up read failed for %s: %s", channel.key, root, e)
    return found + _store(db, "youtube", groups)


def poll_channel(db, channel, now=None, growth=None):
    """Fetch new comments for one channel; returns how many new viewer comments were stored."""
    now = now or datetime.now(timezone.utc)
    youtube.use_channel(channel); meta.use_channel(channel)
    found = 0
    for name, fn in (("youtube", lambda: poll_youtube(db, channel, now, growth)),
                     ("instagram", lambda: poll_instagram(db, channel)),
                     ("facebook", lambda: poll_facebook(db, channel, now))):
        try:
            found += fn()
        except Exception as e:
            log.warning("comment poll[%s] %s failed: %s", channel.key, name, e)
    if comment_dm.config(channel):
        try:
            comment_dm.send(db, channel, now)
        except Exception as e:
            log.warning("comment dm[%s] send failed: %s", channel.key, e)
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
    now, growth = datetime.now(timezone.utc), None
    try:
        growth = YouTubeGrowth(db, keys, now)
    except Exception as e:
        log.warning("comment poll: YouTube counts failed: %s", e)
    todo = set()
    for key in keys:
        try:
            if poll_channel(db, Channel(key), now, growth):
                todo.add(key)
        except Exception as e:
            log.error("comment poll %s failed: %s", key, e)
    if growth:
        growth.save()
    todo |= approved_channels(db) & set(Channel.keys())
    for key in sorted(todo):
        try:
            engage.engage_channel(db, Channel(key), draft=draft)
        except Exception as e:
            log.error("engage %s failed: %s", key, e)


if __name__ == "__main__":
    main()
