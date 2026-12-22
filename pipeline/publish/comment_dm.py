"""Comment -> DM (owner 2026-12-23): a viewer who comments on a channel's Instagram Reel gets one private
message with that Short's hub article ("Comment anything and I'll DM you the full story").

Only channels whose channel.json has `comment_dm` take part:
    "comment_dm": {"keyword": null, "cta": "...", "message": "... {url}"}
`keyword` null = any comment counts; a word (e.g. "LINK") = only comments containing it.

Instagram Private Replies (Instagram API with Instagram Login, permission instagram_business_manage_messages):
POST /{ig-user-id}/messages {"recipient": {"comment_id": ...}, "message": {"text": ...}}. One message per
comment, within 7 days of the comment. Every call goes through `meta._ig_call`, so a paused or locked account
sends nothing and a lock-type error trips the existing breaker.

State lives in setting `comment_dm_<key>` = {"waiting": {comment_id: {...}}, "sent": {comment_id: at},
"authors": {"<content id>|<username>": at}}. A comment waits until its Short's article is saved (lab_articles,
6-hourly), then goes out. Caps: `comment_dm_max_per_day` (default 50 per account, number or
{"<key>": n, "default": n}); kill switch `comment_dm_paused` (true or list of keys). Each author gets one DM per Short.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ..common import log
from . import meta
from .first_comment import article_url

WINDOW = timedelta(days=7)     # Meta allows a private reply within 7 days of the comment
MAX_TRIES = 3
KEEP_SENT = 2000
DEFAULT_MAX_PER_DAY = 50
SEND_PER_RUN = 10
PERMISSION_CODES = {3, 10, 200, 230, 551}   # app/permission/user-cannot-receive style errors: not the account's fault


class DmRefused(RuntimeError):
    pass


def config(channel) -> dict | None:
    cfg = channel.cfg.get("comment_dm")
    return cfg if isinstance(cfg, dict) and cfg.get("message") else None


def cta(channel) -> str | None:
    cfg = config(channel)
    return (cfg or {}).get("cta") or None


def paused(db, key: str) -> bool:
    v = db.setting("comment_dm_paused", False)
    return v is True or (isinstance(v, list) and key in v)


def _per_day(db, key: str) -> int:
    v = db.setting("comment_dm_max_per_day", DEFAULT_MAX_PER_DAY)
    if isinstance(v, dict):
        v = v.get(key, v.get("default", DEFAULT_MAX_PER_DAY))
    try:
        return max(0, int(v))
    except (TypeError, ValueError):
        return DEFAULT_MAX_PER_DAY


def wants(cfg: dict, text: str) -> bool:
    word = (cfg.get("keyword") or "").strip().lower()
    text = (text or "").strip()
    return bool(text) and (not word or word in text.lower())


def _state(db, key: str) -> dict:
    s = db.setting(f"comment_dm_{key}", {}) or {}
    return {"waiting": dict(s.get("waiting") or {}), "sent": dict(s.get("sent") or {}),
            "authors": dict(s.get("authors") or {})}


def _save(db, key: str, s: dict) -> None:
    for name in ("sent", "authors"):
        if len(s[name]) > KEEP_SENT:
            s[name] = dict(sorted(s[name].items(), key=lambda kv: str(kv[1]))[-KEEP_SENT:])
    db.set_setting(f"comment_dm_{key}", s)


def _ts(v) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(v).replace("Z", "+00:00").replace("+0000", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def queue(db, channel, groups, pubs: dict, now=None) -> int:
    """groups: [(instagram media id, comment rows from meta.ig_comments)]; pubs: media id -> publication row.
    Adds every new viewer comment that asks for the DM to the waiting list. Returns how many were added."""
    cfg = config(channel)
    if not cfg:
        return 0
    now = now or datetime.now(timezone.utc)
    s, added = _state(db, channel.key), 0
    for media_id, rows in groups:
        pub = pubs.get(media_id)
        if not pub:
            continue
        for r in rows:
            cid = str(r["platform_comment_id"]).split(".")[-1]
            if r.get("is_own") or cid in s["sent"] or cid in s["waiting"] or not wants(cfg, r.get("text")):
                continue
            at = _ts(r.get("posted_at")) or now
            if now - at > WINDOW:
                continue
            s["waiting"][cid] = {"content_id": pub["content_id"], "author": (r.get("author") or "").lower(),
                                 "at": at.isoformat(), "tries": 0}
            added += 1
    if added:
        _save(db, channel.key, s)
        log.info("comment dm[%s]: %d waiting for a DM", channel.key, added)
    return added


def send_private_reply(comment_id: str, text: str) -> str:
    ig = meta._current.env("META_IG_USER_ID")
    r = meta._ig_call("post", f"{meta.IG}/{ig}/messages",
                      json={"recipient": {"comment_id": comment_id}, "message": {"text": text[:1000]}},
                      params={"access_token": meta._ig_tok()})
    body = r.json() if r.content else {}
    if body.get("error"):
        err = body["error"]
        raise DmRefused(f"{err.get('code')}/{err.get('error_subcode')}: {str(err.get('message'))[:160]}")
    return str(body.get("message_id") or body.get("recipient_id") or "ok")


def _sent_today(s: dict, now) -> int:
    day = now.date().isoformat()
    return sum(1 for v in s["sent"].values() if str(v).startswith(day))


def send(db, channel, now=None) -> int:
    """Send waiting DMs whose article now exists. Returns how many were sent."""
    cfg = config(channel)
    if not cfg:
        return 0
    s = _state(db, channel.key)
    if not s["waiting"] or paused(db, channel.key) or meta.ig_blocked(channel.key) or not meta.ig_configured():
        return 0
    now = now or datetime.now(timezone.utc)
    left = min(SEND_PER_RUN, _per_day(db, channel.key) - _sent_today(s, now))
    urls, sent, changed = {}, 0, False
    for cid, w in sorted(s["waiting"].items(), key=lambda kv: kv[1].get("at", "")):
        at = _ts(w.get("at")) or now
        if now - at > WINDOW or w.get("tries", 0) >= MAX_TRIES:
            s["waiting"].pop(cid); changed = True
            continue
        who = f"{w['content_id']}|{w.get('author', '')}"
        if w.get("author") and who in s["authors"]:
            s["waiting"].pop(cid); changed = True     # one DM per person per Short
            continue
        if left <= 0:
            break
        if w["content_id"] not in urls:
            urls[w["content_id"]] = article_url(db, w["content_id"])
        url = urls[w["content_id"]]
        if not url:
            continue                                   # article not written yet: next run
        try:
            send_private_reply(cid, cfg["message"].format(url=url))
        except meta.IgLocked:
            raise
        except DmRefused as e:
            w["tries"] = w.get("tries", 0) + 1; changed = True
            log.warning("comment dm[%s] %s refused: %s", channel.key, cid, e)
            code = str(e).split("/")[0]
            if code.isdigit() and int(code) in PERMISSION_CODES:
                db.set_setting(f"comment_dm_error_{channel.key}", {"at": now.isoformat(), "error": str(e)})
                break                                  # same answer for the rest: stop this run
            continue
        except Exception as e:
            w["tries"] = w.get("tries", 0) + 1; changed = True
            log.warning("comment dm[%s] %s failed: %s", channel.key, cid, e)
            continue
        s["waiting"].pop(cid)
        s["sent"][cid] = now.isoformat()
        if w.get("author"):
            s["authors"][who] = now.isoformat()
        sent += 1; left -= 1; changed = True
    if changed:
        _save(db, channel.key, s)
    if sent:
        log.info("comment dm[%s]: %d DMs sent", channel.key, sent)
    return sent
