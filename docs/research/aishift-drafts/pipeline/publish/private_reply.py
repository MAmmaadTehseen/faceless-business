"""DRAFT for main (not wired): "comment KEYWORD for the link" -> one private reply (DM) with the hub link.

Called from pipeline/comment_poll.py right after new Instagram / Facebook comments are stored (see the wiring
plan in docs/research/aishift-wiring.md). Official APIs only:
- Instagram API with Instagram Login: POST graph.instagram.com/<ver>/me/messages, recipient {comment_id}
  (needs instagram_business_manage_messages, which our IG auth URL already requests).
- Facebook Page: POST graph.facebook.com/<ver>/<page id>/messages, recipient {comment_id}
  (needs pages_messaging on the Page token; owner regenerates the token once).
Rules (Meta + owner): exactly one private reply per comment, only within 7 days of the comment, only to a viewer
who typed the keyword on that post, only the link they asked for, no follow-gating, nothing else. Hard cap per run.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import requests

from ..common import log
from . import meta

WINDOW = timedelta(days=7)
MAX_PER_RUN = 100           # Meta allows 750 private-reply calls/hour/account; we stay far below
HUB = "https://hub.ammaad.online/go/"
TEXT = "Here's the link: {url}"   # owner: short, plain


def keyword_match(text: str, keyword: str) -> bool:
    """The keyword as its own word anywhere in a short comment ('wrist', 'WRIST please', 'Wrist 🙏'); not inside
    another word and not in a long paragraph (that is a real comment for the normal reply flow)."""
    t = (text or "").strip()
    if not t or len(t) > 80:
        return False
    return bool(re.search(rf"(?<![A-Za-z]){re.escape(keyword)}(?![A-Za-z])", t, re.I))


def _age_ok(posted_at: str | None, now: datetime) -> bool:
    try:
        ts = datetime.fromisoformat(str(posted_at).replace("Z", "+00:00").replace("+0000", "+00:00"))
    except ValueError:
        return False
    return timedelta(0) <= now - ts <= WINDOW - timedelta(minutes=10)


def send_instagram(comment_id: str, text: str) -> str:
    r = requests.post(f"{meta.IG}/me/messages", json={"recipient": {"comment_id": comment_id}, "message": {"text": text}},
                      params={"access_token": meta._ig_tok()}, timeout=30).json()
    if not r.get("message_id"):
        raise RuntimeError(f"instagram private reply failed: {r.get('error', r)}")
    return r["message_id"]


def send_facebook(page_id: str, comment_id: str, text: str) -> str:
    r = requests.post(f"{meta.G}/{page_id}/messages", json={"recipient": {"comment_id": comment_id}, "message": {"text": text},
                                                             "messaging_type": "RESPONSE"},
                      params={"access_token": meta._tok()}, timeout=30).json()
    if not r.get("message_id"):
        raise RuntimeError(f"facebook private reply failed: {r.get('error', r)}")
    return r["message_id"]


def handle(db, channel, platform: str, media_id: str, rows: list[dict], now: datetime | None = None, sent: list | None = None) -> int:
    """rows: comments as returned by meta.ig_comments / meta.fb_comments for one media. Returns DMs sent."""
    if db.setting("private_replies_enabled", False) is not True:
        return 0
    now = now or datetime.now(timezone.utc)
    col = "ig_media_id" if platform == "instagram" else "fb_video_id"
    page = (db.select("go_pages", {col: media_id, "published": True}) or [None])[0]
    if not page:
        return 0
    sent = sent if sent is not None else []
    n = 0
    for c in rows:
        if c.get("is_own") or "." in c["platform_comment_id"]:   # only top-level viewer comments (Meta: reply-to-comment)
            continue
        if not keyword_match(c.get("text", ""), page["keyword"]) or not _age_ok(c.get("posted_at"), now):
            continue
        if len(sent) >= MAX_PER_RUN:
            log.warning("private replies: per-run cap reached")
            break
        key = {"platform": platform, "comment_id": c["platform_comment_id"]}
        if db.select("private_replies", key):
            continue
        # claim first (primary key), so a crash after the API call can never send a second DM
        db.insert("private_replies", {**key, "slug": page["slug"], "status": "sending"})
        text = TEXT.format(url=f"{HUB}{page['slug']}?utm_source={'ig_dm' if platform == 'instagram' else 'fb_dm'}")
        try:
            if platform == "instagram":
                send_instagram(c["platform_comment_id"], text)
            else:
                send_facebook(channel.env("META_PAGE_ID"), c["platform_comment_id"], text)
            db.update("private_replies", key, {"status": "sent", "sent_at": now.isoformat()})
            # the normal reply flow must not also draft a model reply to a bare keyword comment
            db.update("comments", {"platform_comment_id": c["platform_comment_id"]}, {"reply_status": "skipped"})
            sent.append(key)
            n += 1
        except Exception as e:   # never retried: Meta allows one private reply per comment, a retry could double-send
            db.update("private_replies", key, {"status": "failed", "error": str(e)[:500]})
            log.warning("private reply %s %s failed: %s", platform, c["platform_comment_id"], e)
    return n
