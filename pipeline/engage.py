"""Draft replies for new comments in persona; auto-send where the dashboard toggle allows; like on Facebook.

- Threads: sync stores viewer replies inside threads we are part of with ids `<root>.<reply>`;
  we continue a thread for at most MAX_TURNS of our own replies, always answering under the root.
- Hold: personal hardship (layoff, illness, money trouble, grief) and sensitive comments stay drafts
  (flagged) for the owner; channel.json `auto_reply: false` (Islam Heritage) never auto-sends.
- Topic ideas from comments: lab/words channels -> setting `topic_suggestions_<key>`; long-video
  channels -> topic_queue (added_by "comment", priority 5).
- Failed sends are retried from the saved draft (no model call), at most MAX_SEND_ATTEMPTS in total.
- Spend: the engage step is capped by setting `engage_budget_usd` (default 10) per calendar month.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone

from .common import Channel, Claude, CostGuard, log, now_iso
from .db import DB
from .publish import meta, youtube
from .publish.quota import reserve

ENGAGE_MODEL = "claude-opus-5-5"  # owner 2026-12-05: funnier comebacks; comments are few, cents a month 
MAX_TURNS = 3
MAX_SEND_ATTEMPTS = 3
ATTEMPTS_KEY = "reply_attempts"
SUGGESTION_CAP = 50
SETTINGS_TOPIC_FORMATS = {"lab_shorts", "words"}

# Deterministic backstop for the model's hold flag: never auto-send to someone in a hard moment.
HARDSHIP = re.compile(
    r"\b(laid off|layed off|lay ?off|got fired|lost my (job|house|home|mom|mother|dad|father|wife|husband|son|daughter|child)|"
    r"unemployed|jobless|evict\w*|bankrupt\w*|can'?t (afford|pay)|in debt|my debt|broke and|"
    r"cancer|chemo|terminal|diagnosed|hospital|depress\w*|anxiety|grief|grieving|passed away|funeral|"
    r"suicid\w*|self[- ]harm|homeless)\b", re.I)

# Hostile-but-harmless comebacks (owner 2026-12-05): dismissive / AI-hate / "this is garbage" comments get a
# savage comeback, and every time they come back at us in that thread we answer again: we keep the last word.
# Code backstops on top of the model's judgement: never when the comment carries a threat, sexual content, a hate
# marker or hardship; never a reply that name-calls the person or swears; never on Islam Heritage. Roast threads
# ignore MAX_TURNS and the daily reply cap; ROAST_THREAD_DAILY is only a loop guard (e.g. against a bot), the rest
# waits for the next day. YouTube replies are booked in the quota ledger; when it is full they wait as 'queued'.
ROAST = "roast"
ROAST_THREAD_DAILY = 10
QUEUED = "queued"
# Inbox translations (owner 2026-12-06): {comments.id (str): {"comment_en": str|None, "reply_en": str|None}} in one
# setting, newest TRANSLATIONS_KEEP rows kept. No migration: the dashboard shows them as "Translation:" lines.
TRANSLATIONS_KEY = "comment_translations"
TRANSLATIONS_KEEP = 1000
YT_REPLY_UNITS = 50
YT_REPLY_KEEP = 3000
NO_ROAST = re.compile(
    r"\b(kill|die|dead|shoot|stab|bomb|rape|hang yourself|kys|find you|address|dox\w*|"
    r"sex\w*|nude\w*|porn\w*|dick|pussy|boobs?|"
    r"go back to|your country|your people|your kind|terrorist\w*|nazi\w*|"
    r"subscribe to me|check my channel|my channel|whatsapp|telegram|crypto|giveaway|http\S*|www\.)\b", re.I)
PROFANITY = re.compile(r"\b(fuck\w*|shit\w*|bitch\w*|ass(hole)?|damn|crap|bastard\w*|wtf|stfu)\b", re.I)
PERSONAL_JAB = re.compile(
    r"\b(you('re| are)|ur|u r) (an? )?(stupid|dumb|idiot\w*|moron\w*|loser\w*|ugly|fat|clown|pathetic|braindead|"
    r"illiterate|ignorant|clueless|sad|lonely|jealous)\b|\b(your (mom|mum|mother|face|english|accent|grammar|iq|brain))\b|"
    r"\b(idiot|moron|loser|clown|braindead)\b", re.I)


def roast_ok(channel, comment: dict, reply: str, rows: list[dict]) -> bool:
    """True when a comeback may be drafted for this comment (see ROAST rules above)."""
    text = comment.get("text") or ""
    if channel.key == "islamheritage" or comment.get("platform") == "instagram":
        return False  # Instagram (2026-12-11): polite replies only, never a comeback
    if NO_ROAST.search(text) or HARDSHIP.search(text):
        return False
    return not (PROFANITY.search(reply or "") or PERSONAL_JAB.search(reply or ""))


def _roast_thread(rows) -> bool:
    return any(r.get("flag_reason") == ROAST for r in rows)


def _roasts_today(rows) -> int:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return sum(1 for r in rows if r.get("flag_reason") == ROAST and r.get("reply_status") == "sent"
               and str(r.get("reply_sent_at") or "") >= today)


class QuotaWait(Exception):
    """YouTube quota for today is used up; the reply waits as 'queued' until the next quota day."""


REPLY_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["replies"],
    "properties": {"replies": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["id", "reply", "skip", "hold", "hostile", "suggested_topic", "comment_en", "reply_en"],
        "properties": {
            "id": {"type": "integer"},
            "reply": {"type": "string"},
            "skip": {"type": "boolean", "description": "true for spam, pure insults, or a thread that has naturally ended"},
            "hold": {"type": "boolean", "description": "true when the commenter shares personal hardship or asks something the owner must answer"},
            "hostile": {"type": "boolean", "description": "true when the reply is a comeback to a dismissive, hostile-but-harmless comment"},
            "comment_en": {"type": "string", "description": "English translation of the comment; empty string if it is already English"},
            "reply_en": {"type": "string", "description": "English translation of the reply; empty string if the reply is English or empty"},
            "suggested_topic": {"type": "string", "description": "a video topic the comment asks for, as a short title; empty string if none"},
        }}}},
}

ISLAM_RULES = (
    "This is an Islamic HISTORY and heritage channel. Never give religious rulings (halal/haram, fiqh, fatwas, how to "
    "pray or fast), never compare or judge sects or schools, never discuss politics, governments or current conflicts, "
    "never quote Quran or hadith text from memory. If a comment asks for any of these, reply politely that this channel "
    "shares history and heritage and that for religious guidance they should ask a qualified local scholar or imam. "
    "Returning a greeting such as salam is fine. Stay respectful, humble and factual."
)


def main():
    db = DB()
    # Owner-approved replies and retries cost nothing, so they go out even when the budget guard stops drafting.
    draft = CostGuard(db).check("engage", 0.3)
    for key in Channel.keys():
        try:
            engage_channel(db, Channel(key), draft=draft)
        except Exception as e:
            log.error("engage %s failed: %s", key, e)


def month_spend(db) -> float:
    start = datetime.now(timezone.utc).strftime("%Y-%m-01")
    return sum(float(r.get("usd") or 0) for r in db.select("costs", {"step": "engage"}, gte={"at": start}))


def thread_root(pcid: str) -> str:
    return pcid.split(".", 1)[0]


def _thread_rows(db, c: dict) -> list[dict]:
    """Stored rows of one thread (root + replies), oldest first."""
    root = thread_root(c["platform_comment_id"])
    rows = [r for r in db.select("comments", {"publication_id": c["publication_id"]})
            if thread_root(r["platform_comment_id"]) == root]
    return sorted(rows, key=lambda r: str(r.get("posted_at") or r.get("fetched_at") or ""))


def _turns(rows) -> int:
    return sum(1 for r in rows if r.get("reply_status") == "sent")


def _history(rows, upto_id) -> list[dict]:
    out = []
    for r in rows:
        if r["id"] == upto_id:
            break
        out.append({"viewer": r.get("text", "")[:400]})
        mine = r.get("reply_text") or (r.get("draft_reply") if r.get("reply_status") == "sent" else None)
        if mine:
            out.append({"us": mine[:400]})
    return out


def _attempts(db) -> dict:
    v = db.setting(ATTEMPTS_KEY, {})
    return v if isinstance(v, dict) else {}


def _set_setting(db, key, value):
    db.set_setting(key, value)


def _send(db, channel, c, text, auto_like):
    """Post `text` as a reply under the thread root. Raises on any API failure."""
    root = thread_root(c["platform_comment_id"])
    if c["platform"] == "youtube":
        if not reserve(db, YT_REPLY_UNITS, keep_reserve=YT_REPLY_KEEP):
            raise QuotaWait()
        youtube.reply(root, text)
    elif c["platform"] == "instagram":
        if meta.ig_blocked(channel.key):
            raise QuotaWait()  # Instagram paused or locked: the reply waits as 'queued', no attempt used
        try:
            meta.ig_reply(root, text)
        except (meta.IgLocked, meta.IgSkip):
            raise QuotaWait()  # locked during the call (recorded by meta): waits, no attempt used
    elif c["platform"] == "facebook":
        meta.fb_reply(root, text)
        if auto_like.get("facebook"):
            try:
                meta.fb_like(c["platform_comment_id"].split(".")[-1])
                return True
            except Exception:
                pass
    else:
        raise RuntimeError(f"unknown platform {c['platform']}")
    return False


def _capped(c, sent_today, max_per_day) -> bool:
    """Daily reply cap; Facebook and comebacks are exempt (owner 2026-12-05)."""
    return c["platform"] != "facebook" and c.get("flag_reason") != ROAST and sent_today >= max_per_day


def _may_send(channel, c, auto, ig_left=None) -> bool:
    """Auto-send allowed. Instagram also needs room in the per-account allowance (`ig_left`, a one-item list
    from ig_reply_allowance) and is never a comeback."""
    if c["platform"] == "instagram" and (ig_left is None or ig_left[0] <= 0 or c.get("flag_reason") == ROAST):
        return False
    return bool(auto.get(c["platform"])) and channel.cfg.get("auto_reply") is not False and not c.get("flagged")


def ig_reply_allowance(db, channel, pub_ids, now=None) -> int:
    """Instagram auto-replies this account may still send today (2026-12-11 lock incident): none while the
    account is younger than `ig_reply_min_age_days` (default 30) counted from setting
    `ig_account_started_<key>` (set to now the first time it is seen), then at most `ig_max_replies_per_day`
    (default 10) per UTC day. Owner-approved replies do not use it."""
    now = now or datetime.now(timezone.utc)
    key = f"ig_account_started_{channel.key}"
    started = db.setting(key)
    if not started:
        db.set_setting(key, now.isoformat())
        started = now.isoformat()
    try:
        t = datetime.fromisoformat(str(started).replace("Z", "+00:00"))
        t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except ValueError:
        t = now
    min_age = float(db.setting("ig_reply_min_age_days", 30) or 0)
    if now - t < timedelta(days=min_age):
        return 0
    cap = int(db.setting("ig_max_replies_per_day", 10) or 0)
    today = now.strftime("%Y-%m-%d")
    sent = sum(1 for r in db.select("comments", {"platform": "instagram", "reply_status": "sent"}, gte={"reply_sent_at": today})
               if r.get("publication_id") in pub_ids)
    return max(0, cap - sent)


def _try_send(db, channel, c, text, auto_like, attempts, keep_status=None) -> bool:
    """Post a reply. On failure the row becomes 'failed', or keeps `keep_status` (an owner-approved row stays
    'approved' so the next run retries it) until MAX_SEND_ATTEMPTS failures."""
    key = str(c["id"])
    try:
        liked = _send(db, channel, c, text, auto_like)
    except QuotaWait:
        log.info("reply %s waits for YouTube quota", c["id"])
        db.update("comments", {"id": c["id"]}, {"reply_status": QUEUED, "draft_reply": text})
        return False
    except Exception as e:
        n = int(attempts.get(key, 0)) + 1
        attempts[key] = n
        log.warning("reply failed %s (attempt %d/%d): %s", c["id"], n, MAX_SEND_ATTEMPTS, e)
        status = keep_status if keep_status and n < MAX_SEND_ATTEMPTS else "failed"
        db.update("comments", {"id": c["id"]}, {"reply_status": status})
        return False
    attempts.pop(key, None)
    fields = {"reply_status": "sent", "reply_text": text, "reply_sent_at": now_iso()}
    if liked:
        fields["liked"] = True
    db.update("comments", {"id": c["id"]}, fields)
    return True


def save_suggestion(db, channel, topic: str, comment: dict) -> None:
    topic = re.sub(r"\s+", " ", topic or "").strip()[:140]
    if len(topic) < 3:
        return
    if channel.cfg.get("format") in SETTINGS_TOPIC_FORMATS:
        key = f"topic_suggestions_{channel.key}"
        items = db.setting(key, []) or []
        if any(str(i.get("topic", "")).lower() == topic.lower() for i in items):
            return
        items.append({"topic": topic, "comment_id": comment["id"], "platform": comment["platform"],
                      "comment": comment.get("text", "")[:300], "at": now_iso(), "status": "new"})
        _set_setting(db, key, items[-SUGGESTION_CAP:])
    else:
        queued = db.select("topic_queue", {"channel": channel.key, "status": "queued"})
        if any(str(q.get("topic", "")).lower() == topic.lower() for q in queued):
            return
        db.insert("topic_queue", {"channel": channel.key, "topic": topic, "priority": 5, "added_by": "comment",
                                  "source_headline": comment.get("text", "")[:300]})
    log.info("engage[%s]: topic suggestion saved: %s", channel.key, topic)


COMEBACK_RULES = (
    "Hostile but harmless comments (dismissive, 'AI garbage', 'nobody cares', 'this is trash', 'boring') get a "
    "comeback with hostile=true, as savage as the platform rules allow (owner 2026-12-05: the commenter may be "
    "offended, YouTube and Meta must not be). A real roast: dry, cocky, condescending, the kind of line people "
    "screenshot and like. Destroy their WORDS and their ACTIONS: the irony of watching and commenting on what they "
    "'don't care' about, the engagement they just gave us, how lazy or wrong their take is. Do NOT bring up the "
    "video's topic or facts unless their comment mentions something from it; the roast is about what THEY said. "
    "Write a JOKE, not a statement or an observation: use a twist, an absurd comparison, exaggeration, a fake "
    "award, a mock title, or turn their exact words into the punchline. If it would not get laughs and likes from "
    "other viewers, rewrite it. The LAST words must be the punchline. Under 20 words. Deadpan, no 'nice try', no "
    "cheerful exclamation marks, no explaining the joke, no softening at the end. Hard limits (Meta bans these "
    "against private people): no name-calling or character labels (idiot, stupid, loser, clown...), nothing about "
    "their intelligence, looks, body, identity, religion, nationality, language, gender, job, family or life, no "
    "swearing, no threats or wishing harm. Examples of the right bite: "
    "'nobody cares' -> 'President of the Nobody Cares Club, and still first to the meeting.' / "
    "'AI garbage' -> 'Garbage got your attention, your time and a comment. Garbage is winning.' / "
    "'who watches this' -> 'You. You watch this. Mystery solved.' / "
    "'boring' -> 'Boring, says the man writing fan mail to it.' / "
    "(in a thread) 'you're the trash' -> 'Arguing with trash for the third time. Who's really losing here?' "
    "If the comment has a threat, hate speech, slurs, sexual content, spam or mentions hardship, or you are unsure, "
    "skip=true instead. Items with roast_thread=true are someone coming back at our earlier comeback: we always "
    "get the last word, so roast again (hostile=true) with a NEW angle that answers what they just said, never "
    "repeat an earlier line from the thread. If they back down or are friendly, a short cocky closer is fine. "
    "Items with roast_only=true: reply only if they turned hostile, otherwise skip=true.\n"
)
POLITE_RULES = ("Rude or dismissive comments: skip=true, or at most one calm, polite line. Never sarcasm here, "
                "hostile=false.\n")


def build_prompt(channel, tone, ctx) -> str:
    return (
        "Write a reply to each comment below as the person who runs this channel, typing quickly on a phone.\n"
        "Sound like a real human creator, not an assistant:\n"
        "- Short. Usually one sentence, never more than two, ideally under 15 words. A tiny comment gets a tiny reply.\n"
        "- Casual, everyday words. Contractions are good. No formal or polished phrasing.\n"
        "- Never open with praise or filler like 'Great question', 'Thanks for watching', 'Absolutely', 'Love this', "
        "'Fair point', 'You're right that'. Never restate the comment. No 'I hope this helps', no sign-offs.\n"
        "- No em dashes, no semicolons, no lists, no hashtags. No emojis on YouTube; at most one on Instagram/Facebook.\n"
        "- If you can add one small real fact that answers them, do it in a few words. Ask a question only now and then, "
        "not by habit.\n"
        "- Never argue, never promise outcomes, no medical, legal or financial advice.\n"
        "- Reply in the commenter's language when it is clear, otherwise English.\n"
        "Examples of the right feel: 'Haha yes, Russian cases are wild.' / 'Shio! And en in compounds like 食塩.' / "
        "'Nice, good luck with the Finnish!' / 'On the list, thanks!'\n"
        + (POLITE_RULES if channel.key == "islamheritage" else COMEBACK_RULES) +
        "skip=true for spam, threats, slurs, pure insults about the channel owner, or a thread that has naturally "
        "ended (e.g. a plain 'thanks'). "
        "On facebook, reply to EVERY comment, even 'first!', 'nice' or an emoji (a few warm words is enough): "
        "skip there only clear spam, scams or abuse.\n"
        "hold=true (still write a kind short draft) when the commenter shares personal hardship (layoff, illness, money "
        "trouble, grief) or asks something only the channel owner should answer.\n"
        "suggested_topic: when the comment asks for a video on a subject, give it as a short title and say in the reply "
        "it's on the list (never promise a date); otherwise an empty string.\n"
        "comment_en / reply_en: English translations of the comment and of your reply for the owner's inbox; empty "
        "string when that text is already English.\n"
        "Items with a 'thread' are follow-ups to our earlier replies: read the thread and continue it naturally.\n"
        f"Channel: {channel.name}.\nOwner notes: {tone}\n\n"
        f"Comments:\n{json.dumps(ctx, ensure_ascii=False, indent=1)}"
    )


FILLER = re.compile(r"^(great|good|fair|interesting|excellent) (question|point|pushback|observation)[,.!]*\s*|"
                    r"^(thanks|thank you) (so much )?for (watching|the comment|sharing|asking)[,.!]*\s*|"
                    r"^(absolutely|totally|exactly|love this|you're right)[,.!]+\s*", re.I)
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")


def humanize(text: str, platform: str) -> str:
    """Code-side guard for the style rules: no filler opener, no em dashes, at most two sentences."""
    t = re.sub(r"\s+", " ", text or "").strip()
    t = FILLER.sub("", t).strip()
    t = re.sub(r"\s*[\u2014\u2013]\s*", ", ", t).replace(";", ",")
    if platform == "youtube":
        t = EMOJI.sub("", t).strip()
    parts = re.split(r"(?<=[.!?])\s+", t)
    t = " ".join(parts[:2]).strip()
    return (t[:1].upper() + t[1:]) if t else t


def engage_channel(db, channel, draft=True):
    ids = {c["id"] for c in db.select("content", {"channel": channel.key}, cols="id")}
    pub_ids = {p["id"] for p in db.select("publications", cols="id,content_id") if p["content_id"] in ids}
    if not pub_ids:
        return
    youtube.use_channel(channel); meta.use_channel(channel)
    auto = db.setting("auto_reply", {}) or {}
    auto_like = db.setting("auto_like", {}) or {}
    max_per_day = int(db.setting("max_replies_per_day", 40))
    tone = db.setting("reply_tone_notes", "")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    sent_today = len(db.select("comments", {"reply_status": "sent"}, gte={"reply_sent_at": today}))
    attempts = _attempts(db)
    start_attempts = dict(attempts)
    has_ig = bool(channel.env("META_IG_USER_ID"))
    ig_left = [ig_reply_allowance(db, channel, pub_ids) if has_ig else 0]

    def counted(c):
        if c["platform"] == "instagram":
            ig_left[0] -= 1

    # 0) Owner-approved replies (dashboard Inbox > Held): send the edited draft as-is, whatever the auto
    #    settings or channel auto_reply say; no model call, no daily cap. Failures keep 'approved' for retry.
    for c in db.select("comments", {"reply_status": "approved"}):
        if c["publication_id"] not in pub_ids or not (c.get("draft_reply") or "").strip():
            continue
        if _try_send(db, channel, c, c["draft_reply"].strip(), auto_like, attempts, keep_status="approved"):
            sent_today += 1

    # 1) Retry failed sends from the saved draft: no model call.
    for c in db.select("comments", {"reply_status": "failed"}):
        if c["publication_id"] not in pub_ids or not c.get("draft_reply"):
            continue
        if int(attempts.get(str(c["id"]), 1)) >= MAX_SEND_ATTEMPTS or _capped(c, sent_today, max_per_day) or not _may_send(channel, c, auto, ig_left):
            continue
        if _try_send(db, channel, c, c["draft_reply"], auto_like, attempts):
            sent_today += 1
            counted(c)

    # 1b) Replies that waited for YouTube quota (no model call, no attempt used).
    for c in db.select("comments", {"reply_status": QUEUED}):
        if c["publication_id"] not in pub_ids or not c.get("draft_reply"):
            continue
        if _capped(c, sent_today, max_per_day) or not _may_send(channel, c, auto, ig_left):
            continue
        if _try_send(db, channel, c, c["draft_reply"], auto_like, attempts):
            sent_today += 1
            counted(c)
        elif _row_status(db, c["id"]) == QUEUED and c["platform"] == "youtube":
            break  # quota still full: the rest wait too

    # 2) Draft new comments (only rows still 'new': approved/sent rows are never redrafted or re-flagged).
    if not draft:
        _save_attempts(db, attempts, start_attempts)
        return
    new = [c for c in db.select("comments", {"reply_status": "new"}, order="posted_at", desc=True, limit=500)
           if c["publication_id"] in pub_ids
           and not (c["platform"] == "instagram" and meta.ig_blocked(channel.key))][:60]
    ctx, todo = [], []
    for c in new:
        item = {"id": c["id"], "platform": c["platform"], "author": c.get("author"), "comment": c["text"][:1500]}
        if "." in c["platform_comment_id"]:
            rows = _thread_rows(db, c)
            if _roast_thread(rows):
                if _roasts_today(rows) >= ROAST_THREAD_DAILY:
                    continue  # loop guard: stays 'new', answered tomorrow
                item["roast_thread"] = True
            elif _turns(rows) >= MAX_TURNS:
                item["roast_only"] = True  # a long friendly thread: answer only if they turn hostile
            item["thread"] = _history(rows, c["id"])
        pub = db.one("publications", {"id": c["publication_id"]}) or {}
        content = db.one("content", {"id": pub.get("content_id")}) or {}
        item["video"] = content.get("title")
        ctx.append(item); todo.append(c)
    if not todo:
        log.info("engage[%s]: nothing new", channel.key)
        _save_attempts(db, attempts, start_attempts)
        return
    # All comment drafting stays within engage_budget_usd (default 10, month-to-date engage spend; the owner's
    # $100 = $90 Shorts + $10 comments). Facebook has priority (owner 2026-12-05): other platforms stop at
    # engage_other_budget_usd (default 7), Facebook may use the whole budget.
    budget = float(db.setting("engage_budget_usd", 10) or 0)
    other = min(float(db.setting("engage_other_budget_usd", 7) or 0), budget)
    spent = month_spend(db)
    if spent >= other:
        keep = [i for i, c in enumerate(todo) if c["platform"] == "facebook"] if spent < budget else []
        if not keep:
            log.warning("engage[%s]: monthly comment budget reached (%.2f USD; other %.2f / facebook %.2f); drafts wait",
                        channel.key, spent, other, budget)
            _save_attempts(db, attempts, start_attempts)
            return
        todo, ctx = [todo[i] for i in keep], [ctx[i] for i in keep]
    claude = Claude(db, channel=channel)
    if claude.provider == "anthropic" and not os.getenv("LLM_MODEL_REPLY") and not getattr(claude, "explicit_model", None):
        claude.explicit_model = ENGAGE_MODEL  # this client only; LunaRoute keeps its own reply model
    extra = ISLAM_RULES if channel.key == "islamheritage" else ""
    res, _ = claude.run("engage", build_prompt(channel, tone, ctx), schema=REPLY_SCHEMA, effort="medium",
                        max_tokens=6000, system_extra=extra)
    drafts = {r["id"]: r for r in res["replies"]}
    try:
        save_translations(db, {c["id"]: {"comment_en": (drafts.get(c["id"]) or {}).get("comment_en"),
                                         "reply_en": (drafts.get(c["id"]) or {}).get("reply_en")
                                         if not (drafts.get(c["id"]) or {}).get("skip") else None} for c in todo},
                          {c["id"]: {"comment_en": c.get("text"),
                                     "reply_en": humanize((drafts.get(c["id"]) or {}).get("reply") or "", c["platform"])}
                           for c in todo})
    except Exception as e:
        log.warning("engage[%s]: translations not saved: %s", channel.key, e)
    drafted = 0
    for c in todo:
        d = drafts.get(c["id"])
        if not d or d["skip"] or not d["reply"].strip():
            db.update("comments", {"id": c["id"]}, {"reply_status": "skipped"})
            continue
        roast = bool(d.get("hostile"))
        item = ctx[todo.index(c)]
        if (item.get("roast_only") and not roast) or (
                roast and not roast_ok(channel, c, d["reply"], db.select("comments", {"publication_id": c["publication_id"]}))):
            log.info("engage[%s]: comeback skipped for %s (guard)", channel.key, c["id"])
            db.update("comments", {"id": c["id"]}, {"reply_status": "skipped"})
            continue
        if d.get("suggested_topic") and not roast:
            try:
                save_suggestion(db, channel, d["suggested_topic"], c)
            except Exception as e:
                log.warning("topic suggestion not saved for %s: %s", c["id"], e)
        fields = {"draft_reply": humanize(d["reply"], c["platform"]) or d["reply"].strip(), "reply_status": "drafted"}
        if roast:
            fields["flag_reason"] = ROAST  # marks the one comeback per person per video; not flagged for review
        hard = HARDSHIP.search(c["text"] or "")
        if d.get("hold") or hard:
            fields.update(flagged=True, flag_reason="hold: " + (hard.group(0) if hard else "owner review"))
        db.update("comments", {"id": c["id"]}, fields)
        drafted += 1
        c = {**c, **fields}
        if not _may_send(channel, c, auto, ig_left) or _capped(c, sent_today, max_per_day):
            continue
        if _try_send(db, channel, c, fields["draft_reply"], auto_like, attempts):
            sent_today += 1
            counted(c)
    _save_attempts(db, attempts, start_attempts)
    log.info("engage[%s]: drafted %d, sent today %d", channel.key, drafted, sent_today)


def _norm(t) -> str:
    return re.sub(r"[\W_]+", " ", (t or "").lower()).strip()


def save_translations(db, entries: dict, originals: dict | None = None) -> None:
    """entries: {comment row id: {"comment_en": .., "reply_en": ..}}; empty strings become None, all-None skipped.
    originals: {id: {"comment_en": original comment, "reply_en": original reply}}; a "translation" equal to its
    original (the text was English already) is dropped."""
    clean = {}
    for cid, t in entries.items():
        o = (originals or {}).get(cid) or {}
        t = {k: (None if _norm(t.get(k)) in ("", _norm(o.get(k))) else (t.get(k) or "").strip())
             for k in ("comment_en", "reply_en")}
        if any(t.values()):
            clean[str(cid)] = t
    if not clean:
        return
    cur = db.setting(TRANSLATIONS_KEY, {}) or {}
    cur = {**(cur if isinstance(cur, dict) else {}), **clean}
    if len(cur) > TRANSLATIONS_KEEP:
        cur = dict(sorted(cur.items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 0)[-TRANSLATIONS_KEEP:])
    db.set_setting(TRANSLATIONS_KEY, cur)


def _row_status(db, cid):
    return (db.one("comments", {"id": cid}) or {}).get("reply_status")


def _save_attempts(db, attempts, before):
    if attempts != before:
        _set_setting(db, ATTEMPTS_KEY, attempts)


if __name__ == "__main__":
    main()
