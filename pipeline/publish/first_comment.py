"""A short question as our first comment on each new Short, to get viewers talking (owner 2026-12-04).

- Child Shorts already get the "full video" link comment (short_links.py); `link_question()` adds a question there.
- Standalone Shorts (daily/lab Shorts, no parent) get a question comment from `ask_questions()`, run on the
  comment poll's YouTube turn (every 30 min): only once a Short is public (publish time passed, last 3 days),
  remembered in setting `yt_question_comment_<video id>` before the call so it never posts twice, 50 units each
  under the quota ledger and skipped while fewer than KEEP_UNITS remain. Setting `question_comments_enabled`
  (JSON boolean, default true) turns it off. No model calls: questions are fixed per channel and picked by
  video id, so neighbours vary. channel.json `first_comment_questions` overrides the list.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

from ..common import log
from . import youtube
from .quota import reserve

COST = 50
KEEP_UNITS = 3000
RECENT_DAYS = 3
MAX_PER_RUN = 3
DONE = "yt_question_comment_"

QUESTIONS = {
    "tentongues": ["Which language surprised you most?", "How do you say it in your language?",
                   "Which one sounds closest to yours?", "Which one would you get wrong first?"],
    "escapevelocity": ["Did you know this one already?", "What space question should we answer next?",
                       "Would you go if you could?", "What surprised you most?"],
    "worldinnumbers": ["Did that number surprise you?", "Did you guess higher or lower?",
                       "What number should we check next?"],
    "hiddenpowers": ["Did you know this one?", "Which animal should we do next?", "What's the wildest animal fact you know?"],
    "howitworksdrawn": ["What should we draw next?", "Did you know it worked like this?",
                        "What everyday thing still confuses you?"],
    "whereitallbegan": ["What origin story should we do next?", "Did you know where this came from?",
                        "What surprised you most?"],
    "islamheritage": ["Had you heard of this before?", "Which place or scholar should we cover next?",
                      "Which city should we visit next?"],
}


def question_for(channel, video_id: str) -> str | None:
    qs = channel.cfg.get("first_comment_questions") or QUESTIONS.get(channel.key) or []
    if not qs:
        return None
    return qs[int(hashlib.sha1(video_id.encode()).hexdigest(), 16) % len(qs)]


def link_question(channel, video_id: str, text: str) -> str:
    q = question_for(channel, video_id)
    return f"{q}\n\n{text}" if q else text


def ask_questions(db, channel, now=None) -> int:
    if db.setting("question_comments_enabled", True) is not True or not QUESTIONS.get(channel.key) and not channel.cfg.get("first_comment_questions"):
        return 0
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(days=RECENT_DAYS)
    shorts = [c for c in db.select("content", {"channel": channel.key, "kind": "short"},
                                   gte={"created_at": (since - timedelta(days=2)).isoformat()}) if not c.get("parent_id")]
    if not shorts:
        return 0
    pubs = db.select("publications", {"platform": "youtube", "status": "live"}, in_={"content_id": [c["id"] for c in shorts]})
    done = 0
    for p in pubs:
        vid = p.get("platform_id")
        when = str(p.get("publish_at") or p.get("published_at") or "")
        if not vid or not when or done >= MAX_PER_RUN:
            continue
        try:
            t = datetime.fromisoformat(when.replace("Z", "+00:00"))
        except ValueError:
            continue
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        if not (since <= t <= now) or db.setting(DONE + vid):
            continue
        q = question_for(channel, vid)
        if not reserve(db, COST, keep_reserve=KEEP_UNITS):
            log.info("question comments[%s]: quota tight, stopping", channel.key)
            break
        db.set_setting(DONE + vid, {"attempted_at": now.isoformat(), "question": q})
        try:
            youtube.yt().commentThreads().insert(part="snippet", body={"snippet": {
                "videoId": vid, "topLevelComment": {"snippet": {"textOriginal": q}}}}).execute()
            done += 1
        except Exception as e:
            log.warning("question comment failed for %s (%s); not retried", vid, type(e).__name__)
    if done:
        log.info("question comments[%s]: %d posted", channel.key, done)
    return done
