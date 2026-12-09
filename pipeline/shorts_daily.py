"""Produce one fresh, standalone vertical Short per channel per UTC day."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher

from .common import Channel, Claude, CostGuard, OUT_DIR, log, now_iso, slugify, write_json
from .db import DB
from .footage import Footage
from .ideate import fetch_news
from .publish import publish_short, meta
from .retry import production_notes
from .qa import run_qa
from .script import search_block, nasa_hint, motion_hint, retention_hint, BANNED_TITLE, SCRIPT_SCHEMA, strip_script_dashes
from .shorts import make_short
from . import hooks, outro

DAILY_WORDS = (70, 160)

DAILY_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["hook_title", "script", "query", "shots", "description", "tags", "facts_check"],
    "properties": {
        "hook_title": {"type": "string", "description": "Under 45 chars, no hashtags; names the specific subject (proper noun or number) in its first three words; states the same claim as the first spoken sentence; never begins with a gerund or an adjective; shown on screen for the first two seconds"},
        "script": {"type": "string", "description": "80-115 spoken words; self-contained; the first sentence is under 12 words: either a spoken question (Why/Where/How/Who/What/Which/When) naming the real person, number, place or object that cannot be answered yes/no, or a statement naming an actor or a number; the second sentence gives one true surprising fact, not the answer; the hook gap stays open until at least 60 percent of the video while each sentence gives something new, answer only in the last third, before the ending; last line a question or a loop back to the first line"},
        "query": {"type": "string", "description": "Fallback physical stock video search for the whole Short"},
        "shots": SCRIPT_SCHEMA["properties"]["shorts"]["items"]["properties"]["shots"],
        "description": {"type": "string"},
        "tags": {"type": "array", "items": {"type": "string"}},
        "facts_check": SCRIPT_SCHEMA["properties"]["facts_check"],
    },
}


def daily_script(claude, prompt, content_id, db=None, supplied_sources=None):
    for attempt in range(2):
        if attempt and db is not None and not CostGuard(db).check("short_daily", est_usd=0.3):
            raise RuntimeError("Budget guard stopped daily Short retry")
        try:
            return claude.run("short_daily", prompt, schema=DAILY_SCHEMA, effort="medium",
                              web_search=True, max_searches=3, max_tokens=6000,
                              retries=0, content_id=content_id,
                              **({"supplied_sources": supplied_sources} if getattr(claude, "provider", "anthropic") == "lunaroute" else {}))
        except RuntimeError as exc:
            if attempt or str(exc) != "max_tokens hit in step short_daily":
                raise
            prompt += ("\nPrevious response exceeded the output limit. Return compact JSON only. "
                       "Keep the script 80-115 words, use at most 3 concise fact checks, "
                       "a two-sentence description, and one short footage query. No extra commentary.")


def fresh_topic(db, channel):
    cutoff = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat()
    recent = db.select("content", {"channel": channel.key}, gte={"created_at": cutoff})
    used = db.select("topic_queue", {"channel": channel.key, "status": "used"}, gte={"created_at": cutoff})
    titles = [r.get(k) or "" for r in recent + used for k in ("topic", "title", "source_headline")]
    # Older failed jobs sometimes logged spend without persisting a content row.
    # Their paid topics still count toward avoidance on the next day's runner.
    paid = db.select("costs", {"channel": channel.key, "step": "short_daily"}, gte={"at": cutoff})
    for cost in paid:
        cid = cost.get("content_id") or ""
        prefix = channel.key + "-"
        if cid.startswith(prefix):
            tail = cid[len(prefix):]
            if len(tail) > 17 and tail[10:17] == "-short-":
                titles.append(tail[17:].replace("-", " "))
    def fresh(title):
        normalized = slugify(title, 500)
        return all(SequenceMatcher(None, normalized, slugify(t, 500)).ratio() < 0.65 for t in titles if t)
    queued = db.select("topic_queue", {"channel": channel.key, "status": "queued"}, order="priority", desc=True)
    for q in queued:
        if fresh(q["topic"]) and fresh(q.get("source_headline") or q["topic"]):
            return {"topic": q["topic"], "source_url": q.get("source_url"), "source_headline": q.get("source_headline"),
                    "queue_id": q["id"]}, titles
    news = fetch_news(db.setting(f"niche_keywords_{channel.key}") or channel.keywords)
    for n in news:
        if fresh(n["headline"]):
            return {"topic": n["headline"], "source_url": n["url"], "queue_id": None, "news": news[:8]}, titles
    raise RuntimeError("No fresh topic outside this channel's last 14 days")


def saved_daily_script(row):
    if not row:
        return None
    path = OUT_DIR / row["id"] / "script.json"
    if path.is_file():
        return json.loads(path.read_text())
    try:
        notes = json.loads(row.get("qa_notes") or "{}")
    except (ValueError, TypeError):
        return None
    return notes.get("daily_script") if isinstance(notes, dict) else None


def daily_production_notes(issues, channel, data):
    notes = json.loads(production_notes(issues, channel, "shorts"))
    if not isinstance(notes, dict):
        notes = {"issues": notes}
    notes["daily_script"] = data
    return json.dumps(notes)


def produce_daily(db, channel, *, dry_run=False, placeholder=False, no_publish=False, privacy=None, bank=False):
    if db.setting("pipeline_paused", False) and not dry_run:
        log.info("daily short: pipeline paused")
        return None
    if not dry_run and not CostGuard(db).check("short_daily", est_usd=0.3):
        return None
    if bank:
        if dry_run or placeholder:
            raise ValueError("Banking requires real production")
        from .stockpile import preflight
        preflight(db)
        no_publish = True
    today = datetime.now(timezone.utc).date().isoformat()
    # Daily jobs may be retried: do not create another topic/upload for this date.
    prefix = f"{channel.key}-{today}-{'bank-short' if bank else 'short'}-"
    existing = None if bank else next((r for r in db.select("content", {"channel": channel.key, "kind": "short", "parent_id": None}) if r["id"].startswith(prefix)), None)
    if existing and existing.get("qa_status") == "passed" and not dry_run and not existing.get("placeholder"):
        if not no_publish:
            publish_short(db, existing, channel, privacy or db.setting("publish_privacy", "private"))
        return {"content_id": existing["id"], "video": existing["file_path"]}
    claude = None if dry_run else Claude(db, channel=channel)
    if bank and getattr(claude, "provider", None) != "lunaroute":
        raise ValueError("Bank production requires LLM_PROVIDER=lunaroute")
    if dry_run:
        from .run_all import FIXTURE
        fixture = json.loads(FIXTURE.read_text())
        data = {**fixture["shorts"][0], "description": "Standalone fixture Short. #shorts", "tags": fixture.get("tags", []), "facts_check": []}
        topic = {"topic": data["hook_title"], "queue_id": None}
    elif existing and saved_daily_script(existing):
        # Failed validation/render retries reuse the paid response, including a
        # response needing owner correction. Never silently buy it again.
        content_id = existing["id"]
        topic = {"topic": existing["topic"], "queue_id": None}
        data = saved_daily_script(existing)
    else:
        if existing and db.select("costs", {"content_id": existing["id"], "step": "short_daily"}):
            raise RuntimeError("Paid daily script missing; restore its artifact before retrying")
        if bank:
            from .evergreen import choose
            topic, recent = choose(db, channel), []
        else:
            topic, recent = fresh_topic(db, channel)
        content_id = f"{prefix}{slugify(topic['topic'], 40)}"
        if db.select("costs", {"content_id": content_id, "step": "short_daily"}):
            raise RuntimeError("Paid daily script missing; restore its artifact before retrying")
        prompt = (
            f"Write a standalone daily Short about {topic['topic']}. Source seed: {topic.get('source_url') or ''}.\n"
            f"{search_block(topic)}\n"
            "Use web search to verify recent facts; at most 3 searches. Follow the channel persona. "
            "80-115 spoken words (about 35-45 seconds), one clear idea with a payoff and human stakes. "
            "The first sentence is under twelve words: either one spoken question starting with Why, Where, How, Who, What, Which or When that names the real person, number, place or object and cannot be answered with yes or no (never 'Did you know'), or a statement naming a specific actor, object or number. "
            "The second sentence gives one true surprising fact, not the answer. "
            "No setup, and the title never begins with a gerund or an adjective. "
            "The title states the same claim as the first spoken sentence, and the searchable subject sits in its first three words. "
            "The hook's gap stays open until at least 60 percent of the video: each sentence still gives the viewer something new, and the answer arrives only in the last third, before the ending. The last line is a question the viewer can answer in one comment, or loops back to the first line. "
            "The Short must stand alone without a long video. Title under 50 characters. "
            "No income promises, medical/legal/financial advice, fabricated claims or unsupported statistics. "
            "Use simple natural spoken English without filler or generic transitions. Hedge uncertain causes, "
            "attribute every statistic in-line and use no em dashes. "
            "Include attributable source URLs in facts_check and description. "
            "Visuals: give `shots` in narration order, one per 3-4 seconds, each showing exactly what is being said at that moment, "
            "with the first big number on a 'CARD: ...' (one generic query for a whole Short put wildflowers under a Voyager story; never again). "
            "Entertainment: a concrete image in every sentence, a twist or surprising contrast at the midpoint, nothing a viewer could skip. "
            f"{nasa_hint(claude)}"
            f"{motion_hint(claude)}"
            f"{retention_hint(claude, 'short')}"
            f"Do not repeat any of these recent topics or titles: {json.dumps(recent)}"
        )
        if bank:
            prompt = prompt.replace('verify recent facts', 'verify durable facts')
            prompt += "\nEvergreen stockpile: explain durable mechanisms. No news, current prices, deadlines, or references to today."
        db.upsert("content", {"id": content_id, "channel": channel.key, "kind": "short", "parent_id": None,
                              "topic": topic["topic"], "title": topic["topic"], "status": "draft"}, on="id")
        supplied_sources = [topic["source_url"]] if topic.get("source_url") else []
        supplied_sources += [n["url"] for n in topic.get("news", []) if n.get("url")]
        if getattr(claude, "provider", "anthropic") == "lunaroute":
            prompt += "\nSupplied ideation news: " + json.dumps(topic.get("news", []))
        data, _ = daily_script(claude, prompt, content_id, db=db, supplied_sources=supplied_sources)
        unverified = [f["claim"] for f in data["facts_check"] if f["confidence"] == "unverified"]
        if unverified:
            # Without web search the model often flags its own claims; one rewrite that drops them is cheaper
            # than losing the day's Short.
            log.info("daily short: %d unverified claims; rewriting once without them", len(unverified))
            data, _ = daily_script(claude, prompt + "\nYour previous draft relied on these unverified claims: "
                                   + json.dumps(unverified) + ". Rewrite the Short without them. Keep only claims you can "
                                   "mark verified or likely from the supplied sources or durable common knowledge.",
                                   content_id, db=db, supplied_sources=supplied_sources)
        saved = OUT_DIR / content_id
        saved.mkdir(parents=True, exist_ok=True)
        # Sprint 3 items 1 and 3, before the paid checkpoint so a resume re-renders the same
        # narration: the deterministic spoken follow/subscribe line ends the Short (counted in
        # DAILY_WORDS), then the five-candidate hook pass may rewrite the opening. The word
        # range is checked between the two so an unusable script never pays for hooks.
        if not outro.has_cta(data["script"]):
            data["script"] = outro.add_cta(data["script"], channel.key, content_id, max_words=DAILY_WORDS[1])
        if not DAILY_WORDS[0] <= len(data["script"].split()) <= DAILY_WORDS[1]:
            raise RuntimeError(f"Daily Short script outside {DAILY_WORDS[0]}-{DAILY_WORDS[1]} word range ({len(data['script'].split())}); paid response saved for correction")
        if claude is not None:
            opening = hooks.choose_opening(claude, kind="short", topic=data["hook_title"],
                                           script_text=data["script"], title=data["hook_title"],
                                           content_id=content_id)
            if opening:
                # Sprint 6 (item 1a): hooks.finalize_short is the ONE call that finishes the
                # narration - hook_weave rewrite (validated in code, original kept on
                # failure), trailing-question drop, CTA. The old apply_opening +
                # ensure_answered + drop_trailing_question chain destroyed meaning.
                data["script"] = hooks.finalize_short(
                    claude, data["script"], opening, channel_key=channel.key,
                    content_id=content_id, max_words=DAILY_WORDS[1])
            if not DAILY_WORDS[0] <= len(data["script"].split()) <= DAILY_WORDS[1]:
                raise RuntimeError(f"Daily Short script outside {DAILY_WORDS[0]}-{DAILY_WORDS[1]} word range after hook pass ({len(data['script'].split())}); paid response saved for correction")
        write_json(saved / "script.json", data)
        db.update("content", {"id": content_id}, {"script": data["script"], "qa_notes": json.dumps({"daily_script": data})})
    if not dry_run:
        words = len(data["script"].split())
        # 70-160 accepts both the new 80-115 target and earlier 120-160-word saved responses on resume.
        if not DAILY_WORDS[0] <= words <= DAILY_WORDS[1]:
            raise RuntimeError(f"Daily Short script outside {DAILY_WORDS[0]}-{DAILY_WORDS[1]} word range ({words}); paid response saved for correction")
        if any(f["confidence"] == "unverified" for f in data["facts_check"]):
            raise RuntimeError("Daily Short contains unverified claims; paid response saved for correction")
    data = strip_script_dashes(data)
    if BANNED_TITLE.search(data["hook_title"]):
        raise RuntimeError("Daily Short title failed policy guardrail")
    # Playbook items 13+15: same per-script review as long videos (minor findings only).
    from .review_script import review_findings, log_review
    review = review_findings(data, is_short=True, title_key="hook_title", script_key="script")
    log_review(review, content_id)
    content_id = f"{prefix}{slugify(topic['topic'], 40)}"
    out = OUT_DIR / content_id
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "script.json", data)
    footage = Footage(placeholder=dry_run or placeholder, providers=channel.footage.get("providers"))
    if footage.placeholder and not (dry_run or no_publish):
        raise RuntimeError("Refusing to publish placeholder footage")
    res = make_short(data, out, channel.voice, footage, name=content_id, style=channel.style, claude=claude,
                     channel=channel, max_words=DAILY_WORDS)
    qa = run_qa(claude, res["file"], None, res["duration"], content_id, out / "qa", vision=not footage.placeholder, db=db, caption_text=data["script"])
    row = {"id": content_id, "channel": channel.key, "kind": "short", "parent_id": None,
           "topic": topic["topic"], "title": data["hook_title"], "description": data["description"],
           "tags": data["tags"], "script": data["script"], "duration_sec": res["duration"],
           "file_path": str(res["file"]), "status": "rendered" if qa["pass"] else "qa_failed", "placeholder": footage.placeholder, "qa_status": "passed" if qa["pass"] else "failed",
           "qa_notes": daily_production_notes(qa["issues"], channel, data)}
    db.upsert("content", row, on="id")
    if not qa["pass"]:
        raise RuntimeError(f"Daily Short QA failed: {qa['issues']}")
    if not bank and not dry_run and not footage.placeholder:
        try:
            key = f"media/{datetime.now(timezone.utc):%Y%m%d}/{res['file'].name}"
            row["media_url"] = meta.store_media(key, res["file"])
            db.update("content", {"id": content_id}, {"media_url": row["media_url"]})
        except Exception as exc:
            log.warning("daily short durable media copy failed (%s)", type(exc).__name__)
    if topic.get("queue_id"):
        db.update("topic_queue", {"id": topic["queue_id"]}, {"status": "used"})
    result = {"content_id": content_id, "video": str(res["file"])}
    if bank:
        from .stockpile import bank_bundle
        result["stockpile"] = bank_bundle(db, content_id, channel, claude=claude)
    if not dry_run and not no_publish:
        result["publications"] = publish_short(db, row, channel, privacy or db.setting("publish_privacy", "private"))
    write_json(out / "result.json", result)
    return result


def main():
    ap = argparse.ArgumentParser(__doc__)
    ap.add_argument("--channel", required=True, choices=Channel.keys())
    ap.add_argument("--bank", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--placeholder", action="store_true")
    ap.add_argument("--no-publish", action="store_true")
    ap.add_argument("--privacy", choices=["private", "public", "unlisted"])
    args = ap.parse_args()
    db = DB()
    run = db.insert("runs", {"workflow": "shorts", "channel": args.channel, "status": "running"})
    try:
        result = produce_daily(db, Channel(args.channel), dry_run=args.dry_run, placeholder=args.placeholder,
                               no_publish=args.no_publish, privacy=args.privacy, bank=args.bank)
        from .publish import youtube
        expired = youtube.auth_failed(Channel(args.channel))
        db.update("runs", {"id": run["id"]}, {"status": "failed" if expired else "ok" if result else "skipped",
                  "finished_at": now_iso(), "log": json.dumps({"result": result, "error": youtube.auth_error(Channel(args.channel))} if expired else result)})
        print(json.dumps(result, indent=2))
    except Exception as e:
        from .drive import DriveFull
        if isinstance(e, DriveFull):
            db.update("runs", {"id": run["id"]}, {"status": "skipped", "finished_at": now_iso(), "log": "Drive reserve reached; checkpoints retained"})
            return
        detail = {"error": type(e).__name__}
        # Keep useful validation diagnostics without persisting request/credential errors.
        if str(e).startswith(("Daily Short script outside", "Daily Short contains unverified", "Daily Short title failed")):
            detail["reason"] = str(e)[:250]
        db.update("runs", {"id": run["id"]}, {"status": "failed", "finished_at": now_iso(), "log": json.dumps(detail)})
        if args.bank:
            log.error("bank Short failed (%s); checkpoints retained", type(e).__name__)
            raise SystemExit(1) from None
        raise


if __name__ == "__main__":
    main()
