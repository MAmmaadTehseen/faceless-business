"""A short question as our first comment on each new Short, to get viewers talking (owner 2026-12-04).

- Child Shorts already get the "full video" link comment (short_links.py); `link_question()` adds a question there.
- Standalone Shorts (daily/lab Shorts, no parent) get a question comment from `ask_questions()`, run on the
  comment poll (every 30 min per channel): only once a Short is public (publish time passed, last 3 days),
  remembered in setting `yt_question_comment_<video id>` before the call so it never posts twice, 50 units each
  under the quota ledger and skipped while fewer than KEEP_UNITS remain. Setting `question_comments_enabled`
  (JSON boolean, default true) turns it off. No model calls: questions are fixed per channel and picked by
  video id, so neighbours vary. channel.json `first_comment_questions` overrides the list.
- Read more (owner 2026-12-06): when the Short's hub article exists the question comment carries
  "Read more: <url>" too (one comment, never two). The posted comment id is kept in the question setting.
  Articles usually arrive later (lab_articles, 6-hourly sync), so `add_read_more()` edits our question
  comment with comments.update (50 units) or posts the combined comment when none exists yet; setting
  `yt_read_more_comment_<video id>` makes it idempotent. `ask_questions()` also catches up missed ones.
- Puzzle answers (2026-12-22): a Short whose saved script starts with "ANSWER:" (the cartoon puzzles) gets that
  answer as a reply under our question comment about a day after it went public (`post_answers()`, same comment
  poll), once per video (setting `yt_puzzle_answer_<video id>`), 50 units under the quota ledger. Setting
  `puzzle_answers_enabled` (JSON boolean, default true) turns it off.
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
ANSWERED = "yt_puzzle_answer_"
ANSWER_AFTER_HOURS = 20
ANSWER_WITHIN_DAYS = 4
READ_MORE = "yt_read_more_comment_"
SITE = "https://hub.ammaad.online"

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


RACE_QUESTIONS = ["Comment your name to join the next race! 🏁", "Who did you cheer for? Comment your name to race next time!",
                  "Want your name on a fan sign? Comment it for the next race!"]


def race_question(channel, video_id: str) -> str:
    """Race Shorts (cartoon channels, saved script starts with "RACE:"): commenters' names go on the next race's fan signs."""
    qs = channel.cfg.get("race_comment_questions") or RACE_QUESTIONS
    return qs[int(hashlib.sha1(video_id.encode()).hexdigest(), 16) % len(qs)]


def link_question(channel, video_id: str, text: str) -> str:
    q = question_for(channel, video_id)
    return f"{q}\n\n{text}" if q else text


def with_read_more(question: str | None, url: str | None) -> str:
    parts = [t for t in (question, f"Read more: {url}" if url else None) if t]
    return "\n\n".join(parts)


def article_url(db, content_id: str) -> str | None:
    art = db.one("articles", {"id": content_id}) or db.one("articles", {"content_id": content_id}) or {}
    return f"{SITE}/a/{art['slug']}" if art.get("slug") else None


def _comment_id(resp) -> str | None:
    resp = resp or {}
    return ((resp.get("snippet") or {}).get("topLevelComment") or {}).get("id") or resp.get("id")


def _insert(vid: str, text: str) -> str | None:
    return _comment_id(youtube.yt().commentThreads().insert(part="snippet", body={"snippet": {
        "videoId": vid, "topLevelComment": {"snippet": {"textOriginal": text}}}}).execute())


def _find_ours(vid: str, text: str) -> str | None:
    """Comment id of an earlier question posted before ids were saved (1 unit, caller reserved it)."""
    items = youtube.yt().commentThreads().list(part="snippet", videoId=vid, maxResults=100,
                                               textFormat="plainText").execute().get("items") or []
    for it in items:
        top = (it.get("snippet") or {}).get("topLevelComment") or {}
        if ((top.get("snippet") or {}).get("textOriginal") or "").strip() == (text or "").strip():
            return top.get("id")
    return None


def _is_public(db, vid: str, now) -> bool:
    pub = db.one("publications", {"platform": "youtube", "platform_id": vid}) or {}
    when = str(pub.get("publish_at") or pub.get("published_at") or "")
    if pub.get("status") != "live" or not when:
        return False
    try:
        t = datetime.fromisoformat(when.replace("Z", "+00:00"))
    except ValueError:
        return False
    return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)) <= now


def add_read_more(db, channel, video_id: str, url: str, now=None) -> str:
    """Put "Read more: <url>" on our question comment. Returns what happened:
    done (already there), updated, posted, pending (Short not public yet; ask_questions will include it),
    disabled, quota (try again later), failed."""
    now = now or datetime.now(timezone.utc)
    if not video_id or not url:
        return "failed"
    if db.setting(READ_MORE + video_id):
        return "done"
    if db.setting("question_comments_enabled", True) is not True:
        return "disabled"
    youtube.use_channel(channel)
    q = db.setting(DONE + video_id)
    question = (q or {}).get("question") if isinstance(q, dict) else None
    text = with_read_more(question if q else question_for(channel, video_id), url)
    try:
        if q:
            cid = q.get("comment_id") if isinstance(q, dict) else None
            if not cid:
                if not reserve(db, 1, keep_reserve=KEEP_UNITS):
                    return "quota"
                cid = _find_ours(video_id, question)
            if not reserve(db, COST, keep_reserve=KEEP_UNITS):
                return "quota"
            if cid:
                youtube.yt().comments().update(part="snippet", body={
                    "id": cid, "snippet": {"textOriginal": text}}).execute()
                result = "updated"
            else:   # the earlier question never landed: post the combined comment
                cid = _insert(video_id, text)
                result = "posted"
            db.set_setting(DONE + video_id, {**(q if isinstance(q, dict) else {}), "comment_id": cid, "read_more": url})
        else:
            if not _is_public(db, video_id, now):
                return "pending"
            if not reserve(db, COST, keep_reserve=KEEP_UNITS):
                return "quota"
            question = question_for(channel, video_id)
            text = with_read_more(question, url)
            db.set_setting(DONE + video_id, {"attempted_at": now.isoformat(), "question": question, "read_more": url})
            cid = _insert(video_id, text)
            db.set_setting(DONE + video_id, {"attempted_at": now.isoformat(), "question": question,
                                             "comment_id": cid, "read_more": url})
            result = "posted"
    except Exception as e:
        log.warning("read-more comment failed for %s (%s)", video_id, type(e).__name__)
        return "failed"
    db.set_setting(READ_MORE + video_id, {"at": now.isoformat(), "url": url, "how": result})
    log.info("read-more comment %s on %s", result, video_id)
    return result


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
    by_id = {c["id"]: c for c in shorts}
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
        if not (since <= t <= now):
            continue
        url = article_url(db, p["content_id"])
        if db.setting(DONE + vid):
            # catch up a read-more line the article step could not add (quota, error)
            if url and not db.setting(READ_MORE + vid) and add_read_more(db, channel, vid, url, now) in ("updated", "posted"):
                done += 1
            continue
        race = str(by_id.get(p["content_id"], {}).get("script") or "").startswith("RACE:")
        q = race_question(channel, vid) if race else question_for(channel, vid)
        if not reserve(db, COST, keep_reserve=KEEP_UNITS):
            log.info("question comments[%s]: quota tight, stopping", channel.key)
            break
        mark = {"attempted_at": now.isoformat(), "question": q, **({"read_more": url} if url else {})}
        db.set_setting(DONE + vid, mark)
        try:
            cid = _insert(vid, with_read_more(q, url))
            db.set_setting(DONE + vid, {**mark, "comment_id": cid})
            if url:
                db.set_setting(READ_MORE + vid, {"at": now.isoformat(), "url": url, "how": "posted"})
            done += 1
        except Exception as e:
            log.warning("question comment failed for %s (%s); not retried", vid, type(e).__name__)
    if done:
        log.info("question comments[%s]: %d posted", channel.key, done)
    return done


def post_answers(db, channel, now=None) -> int:
    """The puzzle's answer as a reply under our question comment, about a day after the Short went public."""
    if db.setting("puzzle_answers_enabled", True) is not True:
        return 0
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(days=ANSWER_WITHIN_DAYS)
    shorts = {c["id"]: c for c in db.select("content", {"channel": channel.key, "kind": "short"}, cols="id,parent_id,script",
                                             like={"script": "ANSWER:*"}, gte={"created_at": (since - timedelta(days=2)).isoformat()})
              if not c.get("parent_id") and str(c.get("script") or "").startswith("ANSWER:")}
    if not shorts:
        return 0
    done = 0
    for p in db.select("publications", {"platform": "youtube", "status": "live"}, in_={"content_id": list(shorts)}):
        vid = p.get("platform_id")
        when = str(p.get("publish_at") or p.get("published_at") or "")
        if not vid or not when or db.setting(ANSWERED + vid):
            continue
        try:
            t = datetime.fromisoformat(when.replace("Z", "+00:00"))
        except ValueError:
            continue
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        if not (since <= t <= now - timedelta(hours=ANSWER_AFTER_HOURS)):
            continue
        if done >= MAX_PER_RUN:
            break
        if not reserve(db, COST, keep_reserve=KEEP_UNITS):
            log.info("puzzle answers[%s]: quota tight, stopping", channel.key)
            break
        text = "\u2705 " + str(shorts[p["content_id"]]["script"]).strip()[:9000]
        parent = (db.setting(DONE + vid) or {}).get("comment_id")
        mark = {"attempted_at": now.isoformat(), "parent": parent}
        db.set_setting(ANSWERED + vid, mark)   # before the call: never twice, even if the reply is uncertain
        try:
            if parent:
                cid = youtube.yt().comments().insert(part="snippet", body={"snippet": {
                    "parentId": parent, "textOriginal": text}}).execute().get("id")
            else:
                cid = _insert(vid, text)
            db.set_setting(ANSWERED + vid, {**mark, "comment_id": cid})
            done += 1
        except Exception as e:
            log.warning("puzzle answer failed for %s (%s); not retried", vid, type(e).__name__)
    return done
