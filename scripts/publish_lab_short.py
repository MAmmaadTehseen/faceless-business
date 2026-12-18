"""Publish one finished lab Short (chant/duel output that passed its checks and AI judge) right now.

    PYTHONPATH=. .venv/bin/python scripts/publish_lab_short.py --channel tentongues \
        --video DIR/final.mp4 --data DATA.json --result DIR/result.json [--dry-run]

YouTube goes public at once (PUBLISH_NOW), then Instagram and Facebook Reels through the normal
publisher. Refuses anything whose result.json does not say pass. Owner approved public posting 2026-12-04.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ["PUBLISH_NOW"] = "1"

from pipeline.common import Channel  # noqa: E402
from pipeline.db import DB  # noqa: E402
from pipeline.publish import mark_published_now, publish_short  # noqa: E402
from pipeline.publish.captions import plain_title  # noqa: E402

GENERIC_TAGS = {"shorts", "short", "reels", "reel", "viral", "fyp", "foryou", "foryoupage", "trending", "explore"}


FB_PER_DAY = 2            # owner 2026-12-05: fewer, better Facebook Reels per Page
FB_MIN_SCORE = 78         # judge score below this: YouTube/Instagram only
FB_PEAK_UTC = (15, 1)     # 20:00 Pakistan evening, then 20:00 US Eastern (01:00 UTC next day)
FB_QUESTION = {"chant": "Which language sounds best to you?",
               "explain": "Did you know this? Tell us in the comments."}


def topic_hashtags(d: dict, limit: int = 3) -> list[str]:
    """The Short's own topic hashtags, at most `limit`, without platform-generic ones (#shorts, #reels, #viral...).

    Reach sprint 2026-12-15: YouTube shows only the first three hashtags and its spam policy forbids unrelated
    ones; Meta limits accounts whose captions carry unrelated tags. So: few, and all about the subject."""
    out: list[str] = []
    for h in d.get("hashtags", []) or []:
        tag = "#" + re.sub(r"[^0-9A-Za-z_]", "", str(h))
        if len(tag) > 1 and tag[1:].lower() not in GENERIC_TAGS and tag.lower() not in {t.lower() for t in out}:
            out.append(tag)
        if len(out) >= limit:
            break
    return out


def facebook_caption(d: dict, style: str) -> str:
    """Native Facebook caption: the title as a plain search phrase, one question, up to 3 topic hashtags, no links."""
    hook = plain_title(d.get("hook") or d.get("title") or "")
    tags = topic_hashtags(d)
    follow = "Follow this Page for a new one every day. We're on YouTube and Instagram too."
    question = (d.get("stretch") or {}).get("fb_question") or FB_QUESTION.get(style, FB_QUESTION["explain"])
    return "\n\n".join(x for x in (hook, question, follow, " ".join(tags)) if x)


def stretch_keywords(ch, d: dict) -> dict | None:
    """Stretch keywords (pipeline/publish/stretch.py) when setting stretch_keywords_enabled is true; None otherwise
    or on any failure, so posting never waits on them."""
    try:
        from pipeline.publish import stretch
        db = DB()
        if not stretch.enabled(db):
            return None
        r = stretch.build(ch.key, d, stretch.lt.lunaroute_client(ch.key, db), ch.cfg)
        print("stretch:", json.dumps(r, ensure_ascii=False))
        return r
    except Exception as e:
        print(f"stretch: skipped ({type(e).__name__}: {e})")
        return None


def facebook_slot(db, channel_key: str, now: datetime) -> datetime | None:
    """Next free peak time for this Page (at most FB_PER_DAY per UTC day), at least 15 min ahead."""
    from datetime import timedelta
    taken = []
    for p in db.select("publications", {"platform": "facebook"}):
        if p["content_id"].startswith(channel_key + "-") and p.get("status") == "live" and p.get("publish_at"):
            taken.append(datetime.fromisoformat(p["publish_at"].replace("Z", "+00:00")))
    for day in range(0, 4):
        base = (now + timedelta(days=day)).replace(minute=0, second=0, microsecond=0)
        for hour in FB_PEAK_UTC:
            slot = base.replace(hour=hour) + (timedelta(days=1) if hour < 12 else timedelta(0))
            if slot < now + timedelta(minutes=15) or slot in taken:
                continue
            if sum(1 for t in taken if t.date() == slot.date()) >= FB_PER_DAY:
                continue
            return slot
    return None


def post_facebook(db, ch, row, d, res, style, video) -> None:
    from pipeline.publish import meta, record
    from pipeline.common import now_iso
    meta.use_channel(ch)
    if not meta.fb_configured():
        return
    score = (res.get("judge") or {}).get("score") or 0
    if score < FB_MIN_SCORE:
        print(f"facebook: skipped {row['id']} (judge {score} < {FB_MIN_SCORE}; only the stronger Shorts go to Facebook)")
        return
    slot = facebook_slot(db, ch.key, datetime.now(timezone.utc))
    if not slot:
        print(f"facebook: skipped {row['id']} (Page already has {FB_PER_DAY} Reels planned per day)")
        return
    try:
        r = meta.publish_facebook_reel(video, facebook_caption(d, style), publish_at=slot)
        record(db, {"content_id": row["id"], "platform": "facebook", "platform_id": r["id"], "url": r.get("url"),
                    "privacy": "public", "status": "live", "publish_at": slot.isoformat(), "published_at": now_iso()},
               on="content_id,platform")
        print(f"facebook: reel {r['id']} scheduled for {slot.isoformat()}")
    except Exception as e:
        print(f"::warning::facebook failed for {row['id']}: {type(e).__name__}: {str(e)[:200]}")


def article_input(d: dict, data_path: Path) -> dict | None:
    """Checked facts, sources and narration for the blog article (pipeline.lab_articles); never blocks posting."""
    try:
        from pipeline.lab_articles import input_from_data
        style = "chant" if "/chant/" in str(data_path) or d.get("languages") else "explain"
        inp = input_from_data(d, style)
        if len(json.dumps(inp, ensure_ascii=False)) > 20000:
            inp["narration"] = []
            inp["facts"] = [{**f, "claim": f["claim"][:600]} for f in inp["facts"][:12]]
        return inp if inp.get("facts") else None
    except Exception as e:  # noqa: BLE001 - the article is optional, the post is not
        print(f"::warning::article input not saved: {type(e).__name__}: {str(e)[:200]}")
        return None


def instagram_retry_wanted(db, ch, cid: str) -> bool:
    """Retry an Instagram Reel only after a real failure: never while the account is paused or locked,
    never after a lock error, and never when the first try was skipped on purpose (post limit: no row;
    a later sync posts it). pipeline.retry also checks the account's recent media before posting."""
    from pipeline.publish import meta
    from pipeline.retry import lock_error
    meta.use_channel(ch)
    if meta.ig_blocked(ch.key):
        print(f"instagram: {ch.key} paused or locked; no retry for {cid}")
        return False
    pub = db.one("publications", {"content_id": cid, "platform": "instagram"})
    if not pub or pub.get("status") != "failed":
        return False
    if lock_error(pub):
        print(f"instagram: lock error on {cid}; not retried")
        return False
    return True


def _per_channel(value, key: str, default: float) -> float:
    """A setting that is a number or {"<key>": n, "default": n}."""
    if isinstance(value, dict):
        value = value.get(key, value.get("default", default))
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _ts(s) -> datetime | None:
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")) if s else None
    except ValueError:
        return None


def youtube_slots(db, channel_key: str, now: datetime) -> list[datetime]:
    """When the channel's daily Shorts went, or are scheduled to go, public on YouTube (publish_at of live/uploading/
    queued YouTube rows from the last day on; mark_published_now sets publish_at for public posts), oldest first."""
    rows = db.select("publications", {"platform": "youtube"}, like={"content_id": f"{channel_key}-%-lab-%"},
                     gte={"publish_at": (now - timedelta(days=1)).isoformat()}, cols="content_id,status,publish_at")
    return sorted(t for r in rows if r.get("status") in ("live", "uploading", "queued") and (t := _ts(r.get("publish_at"))))


def spacing_slot(db, channel_key: str, now: datetime | None = None) -> datetime | None:
    """Growth round 2026-12-17: Ten Tongues Shorts posted < 45 min after the previous one passed YouTube's first test
    batch (>= 800 views) 41% of the time, vs 70% with >= 45 min between them (71 Shorts, same pattern inside each
    hour band). Setting `yt_min_gap_minutes` (number or {"<key>": n, "default": n}; 0/absent = off) keeps that gap:
    a Short that is ready too soon goes up private with publishAt at the first free time that keeps the gap on both sides.
    Returns that publishAt, or None to post now. The slot is never under 61 minutes ahead, because
    _youtube_publish re-slots anything closer than one hour onto the channel calendar."""
    gap = _per_channel(db.setting("yt_min_gap_minutes", 0), channel_key, 0.0)
    if gap <= 0:
        return None
    now = now or datetime.now(timezone.utc)
    gap_td = timedelta(minutes=gap)
    slots = youtube_slots(db, channel_key, now)
    # Only neighbours inside the gap matter: a Short scheduled for tomorrow must not push today's behind it
    # (2026-12-18: World in Numbers waited 34 h behind one).
    if not any(abs(s - now) < gap_td for s in slots):
        return None
    slot = now + timedelta(minutes=61)
    for s in slots:
        if abs(s - slot) < gap_td:
            slot = s + gap_td
    return slot


def pin_slot(db, channel_key: str, content_id: str) -> None:
    """Keep sync's schedule compression (pipeline/publish/reschedule.py) from moving a spaced Short onto the calendar."""
    key = f"schedule_pinned_{channel_key}"
    pinned = [x for x in (db.setting(key, None) or []) if x != content_id]
    db.set_setting(key, (pinned + [content_id])[-50:])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True)
    ap.add_argument("--video", required=True, type=Path)
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("--result", required=True, type=Path)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--schedule", help="ISO time: upload to YouTube now as private with publishAt (YouTube only, no Reels)")
    ap.add_argument("--review-first", type=int, default=0, help="first N Shorts of the channel go up unlisted for owner review")
    a = ap.parse_args()
    res = json.loads(a.result.read_text())
    if res.get("pass") is not True:
        raise SystemExit(f"refusing: {a.result} did not pass")
    d = json.loads(a.data.read_text())
    ch = Channel(a.channel)
    slug = re.sub(r"[^a-z0-9]+", "-", (d.get("word") or d.get("topic") or d.get("id") or "short").lower()).strip("-")[:40]
    cid = f"{ch.key}-{datetime.now(timezone.utc):%Y-%m-%d}-lab-{slug}"
    out = Path("out") / cid
    out.mkdir(parents=True, exist_ok=True)
    video = out / f"{cid}.mp4"
    shutil.copyfile(a.video, video)
    tags = [h.lstrip("#") for h in d.get("hashtags", [])]
    stretch = stretch_keywords(ch, d) if not a.dry_run else None
    if stretch:
        # Stretch keywords (setting stretch_keywords_enabled): searched phrases first, then the Short's own tags.
        tags = list(dict.fromkeys(stretch["yt_tags"] + tags))[:15]
        d["stretch"] = stretch
    # Description hashtags: #shorts plus at most 2 topic tags (YouTube shows only the first three hashtags overall).
    yt_tags = ["#shorts"] + topic_hashtags(d, 2)
    follow = (f"Subscribe for a new one every day. Follow us on Instagram (@{ch.cfg['instagram_handle']}) "
              f"and Facebook ({ch.name}).") if ch.cfg.get("instagram_handle") else "Subscribe for a new one every day."
    desc = "\n\n".join(x for x in ((stretch or {}).get("yt_line", ""), d.get("description", ""), follow, " ".join(yt_tags),
                                   ch.cfg.get("description_footer", "")) if x)
    row = {"id": cid, "channel": ch.key, "kind": "short", "parent_id": None, "topic": d.get("word") or d.get("title"),
           "title": d["title"][:100], "description": desc, "tags": tags, "script": d.get("script") or d.get("word") or "",
           "file_path": str(video), "status": "rendered", "placeholder": False, "qa_status": "passed",
           "qa_notes": json.dumps({"lab": {"judge": res.get("judge"), "usd": res.get("usd"),
                                            **({"stretch": stretch} if stretch else {}),
                                            **({"article_input": inp} if (inp := article_input(d, a.data)) else {})}},
                                  ensure_ascii=False)}
    print(json.dumps({k: row[k] for k in ("id", "title", "tags")}, ensure_ascii=False))
    if a.dry_run:
        return
    db = DB()
    if db.setting("lab_paused", False) is True:
        raise SystemExit("lab_paused is true: not posting")
    if db.one("content", {"id": cid}) and db.one("publications", {"content_id": cid, "platform": "youtube"}):
        raise SystemExit(f"{cid} already has a YouTube publication")
    db.upsert("content", row, on="id")
    if a.schedule:
        from pipeline.publish import _youtube_publish
        slot = datetime.fromisoformat(a.schedule.replace("Z", "+00:00"))
        r = _youtube_publish(db, row, ch, "private", slot)
        print(json.dumps(r, indent=1))
        if not r or not r.get("id"):
            raise SystemExit(f"YouTube scheduled upload failed for {cid}")
        return
    privacy = "public"
    if a.review_first and db.setting(f"review_ok_{ch.key}", False) is not True:
        # Stays unlisted until the owner has watched the first ones and setting review_ok_<key> is true.
        privacy = "unlisted"
        print(f"::notice::{cid}: owner review period, uploaded unlisted (set review_ok_{ch.key}=true to go public)")
    slot = spacing_slot(db, ch.key) if privacy == "public" else None
    if slot:
        # Too soon after the channel's previous Short: YouTube goes up now as private with publishAt (the
        # first call), then the second call finds that upload and posts the Reels as usual.
        print(f"::notice::{cid}: previous YouTube Short under yt_min_gap_minutes ago; YouTube publishAt {slot.isoformat()}")
        pin_slot(db, ch.key, cid)
        publish_short(db, row, ch, "private", slot=slot, facebook=False, instagram=False)
    results = publish_short(db, row, ch, privacy, facebook=False)
    if privacy == "public":
        style = "chant" if "/chant/" in str(a.data) else "explain"
        post_facebook(db, ch, row, d, res, style, video)
    if not slot:
        mark_published_now(db, cid)
    print(json.dumps(results, indent=1))
    from pipeline.publish import meta
    wanted = {"youtube"} | ({p for p, ok in (("instagram", meta.ig_configured()),) if ok}
                            if privacy == "public" else set())
    missing = wanted - {r["platform"] for r in results}
    if "youtube" in missing:
        raise SystemExit(f"YouTube upload failed for {cid}; see the log above")
    for platform in sorted(missing):  # Instagram sometimes rejects one container; a later retry usually works
        if platform == "instagram" and not instagram_retry_wanted(db, ch, cid):
            continue
        for attempt in (1, 2):
            time.sleep(90 * attempt)
            if platform == "instagram" and not instagram_retry_wanted(db, ch, cid):
                break
            subprocess.run([sys.executable, "-m", "pipeline.retry", "--content-id", cid, "--platform", platform])
            pub = db.one("publications", {"content_id": cid, "platform": platform})
            if pub and pub.get("status") == "live":
                break
        else:
            print(f"::warning::{cid} not posted on {platform} after retries")


if __name__ == "__main__":
    main()
