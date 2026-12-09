"""Produce one long video + its Shorts, QA them, optionally publish.

Usage:
  python -m pipeline.run_all --dry-run            # fixture script, placeholder footage, no Claude, no upload
  python -m pipeline.run_all --no-publish         # real Claude + Pexels, renders to out/, no upload
  python -m pipeline.run_all --publish            # full run, privacy from settings (private until audit passes)
  python -m pipeline.run_all --publish --privacy public
"""
from __future__ import annotations

import argparse
import json
import os
import re
from .retry import production_notes
from . import outro
import traceback
from datetime import datetime, timezone
from pathlib import Path

from .common import OUT_DIR, ROOT, Channel, Claude, CostGuard, log, now_iso, slugify, write_json
from .db import DB
from .footage import Footage
from .ideate import choose_topic
from .qa import probe, run_qa
from .render import apply_shots, font_for, render, segments_from_timings
from .script import write_script
from .shorts import make_short
from .script import budget as short_budget
from .thumbnail import make_thumbnail
from .tts import synthesize

FIXTURE = ROOT / "data" / "fixture_script.json"


def resume_plan(out_dir: Path, content_id: str, *, rerender: bool = False) -> tuple[str, ...]:
    """Validate retained inputs before doing work; describe the resume stages."""
    script = out_dir / "script.json"
    if not script.is_file():
        raise FileNotFoundError(f"Cannot resume {content_id}: missing required artifact file: {script}")
    if not rerender:
        video = out_dir / f"{content_id}.mp4"
        if not video.is_file():
            raise FileNotFoundError(f"Cannot resume {content_id}: missing required artifact file: {video}")
        return ("thumbnail", "qa", "shorts", "publish", "article")
    data = json.loads(script.read_text())
    if not data.get("shot_list"):
        result = out_dir / "result.json"
        saved = json.loads(result.read_text()) if result.is_file() else {}
        data["shot_list"] = saved.get("shot_list")
    for key in ("script", "shot_list", "title", "title_variants", "description", "thumbnail_text"):
        if not data.get(key):
            raise ValueError(f"Cannot rerender {content_id}: missing required {key} in script.json/result.json")
    for shot in data["shot_list"]:
        if not isinstance(shot, dict) or not shot.get("query") or "paragraph_index" not in shot:
            raise ValueError(f"Cannot rerender {content_id}: invalid shot_list query/paragraph_index")
    names = ["voice"]
    for i, short in enumerate(data.get("shorts", [])):
        for key in ("script", "query", "hook_title"):
            if not short.get(key):
                raise ValueError(f"Cannot rerender {content_id}: missing shorts[{i}].{key} in script.json")
        names.append(f"{content_id}-short-{i+1}_voice")
    for name in names:
        if (out_dir / f"{name}.mp3").is_file():
            for suffix in ("_timings.json", ".srt"):
                required = out_dir / f"{name}{suffix}"
                if not required.is_file():
                    raise FileNotFoundError(f"Cannot rerender {content_id}: missing required artifact file: {required}")
            if not json.loads((out_dir / f"{name}_timings.json").read_text()):
                raise ValueError(f"Cannot rerender {content_id}: empty {name}_timings.json")
    return (("tts",) if not (out_dir / "voice.mp3").is_file() else ()) + ("footage", "render", "thumbnail", "qa", "shorts", "publish", "article")


def retained_tts(out_dir: Path, name: str = "voice") -> dict:
    timings = json.loads((out_dir / f"{name}_timings.json").read_text())
    audio = out_dir / f"{name}.mp3"
    return {"audio": audio, "srt": out_dir / f"{name}.srt", "timings": timings,
            "duration": probe(audio)["duration"]}


def rerender_short(short: dict, out_dir: Path, voice, footage: Footage, name: str, style: dict, claude=None,
                   channel: Channel | None = None) -> dict:
    if not (out_dir / f"{name}_voice.mp3").is_file():
        return make_short(short, out_dir, voice, footage, name=name, style=style, claude=claude, channel=channel,
                          max_words=short_budget(short))
    tts = retained_tts(out_dir, f"{name}_voice")
    shots = [{"paragraph_index": t["index"], "query": short["query"], "mood": "bright"}
             for t in tts["timings"]]
    segs = apply_shots(segments_from_timings(tts["timings"], shots, min_shot=2.5, max_shot=4.0), short.get("shots"), short["query"])
    video = out_dir / f"{name}.mp4"
    render(segs, tts["audio"], tts["srt"], video, "portrait", footage, music_db=-20.0, style=style,
           hook_text=short.get("hook_title"), timings=tts["timings"], claude=claude, content_id=name,
           topic=short.get("hook_title"), voice=voice,
           end_card_text=outro.end_card_text(channel.key) if channel is not None else None,
           channel_name=channel.name if channel is not None else "")
    return {"file": video, "duration": tts["duration"], "title": short["hook_title"], "script": short["script"]}


def recovery_data(row):
    """Read the paid production checkpoint, never generate a replacement script."""
    from .retry import _json
    notes = _json(row.get("qa_notes"))
    data = notes.get("rebuild_script") or notes.get("daily_script") or notes.get("paid_script")
    if not data:
        data = _json(row.get("script"))
    if not data or not data.get("script"):
        if not row.get("script"):
            raise ValueError(f"Cannot rebuild {row['id']}: DB lacks saved script")
        raise ValueError(f"Cannot rebuild {row['id']}: DB lacks saved shot queries/production metadata; narration alone is insufficient")
    data = dict(data)
    narration = row.get("script")
    if isinstance(narration, str) and narration.strip() and not _json(narration):
        data["script"] = narration.split("\n\n") if isinstance(data["script"], list) else narration
    return data


def rebuild_daily(db, row, data, claude, footage, channel, publish, privacy):
    from .shorts_daily import daily_production_notes
    from .publish import publish_short
    if not data.get("query") or not data.get("hook_title"):
        raise ValueError(f"Cannot rebuild {row['id']}: DB lacks saved Short query/title")
    from .script import BANNED_TITLE
    if BANNED_TITLE.search(data['hook_title']):
        raise RuntimeError("Daily Short title failed policy guardrail")
    out = OUT_DIR / row['id']
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "script.json", data)
    result = make_short(data, out, channel.voice, footage, name=row['id'], style=channel.style, claude=claude,
                        channel=channel, max_words=short_budget(data))
    qa = run_qa(claude, result['file'], None, result['duration'], row['id'], out / 'qa',
                vision=not footage.placeholder, db=db, caption_text=result['script'])
    changes = {"file_path": str(result['file']), "duration_sec": result['duration'],
               "placeholder": footage.placeholder, "qa_status": "passed" if qa['pass'] else "failed",
               "status": "rendered" if qa['pass'] else "qa_failed",
               "qa_notes": daily_production_notes(qa['issues'], channel, data)}
    db.update('content', {'id': row['id']}, changes)
    if not qa['pass']:
        raise RuntimeError(f"Daily Short QA failed: {qa['issues']}")
    answer = {'content_id': row['id'], 'video': str(result['file'])}
    if publish:
        answer['publications'] = publish_short(db, {**row, **changes}, channel,
                                               privacy or db.setting('publish_privacy', 'private'))
    write_json(out / 'result.json', answer)
    return answer


def rebuild_notes(issues, channel, data, prior_notes=None):
    from .retry import _json
    notes = _json(production_notes(issues, channel, "produce"))
    notes.update({"issues": issues, "rebuild_script": data})
    # Preserve review metadata written before QA (playbook items 13+15 script review).
    prior = _json(prior_notes)
    if prior.get("script_review"):
        notes["script_review"] = prior["script_review"]
    return json.dumps(notes)


def finalize_scripts(claude, channel, data: dict, content_id: str, db=None) -> dict:
    """Sprint 3 items 1 and 3 on a fresh long-video script (in place, returned for convenience):

    - every child Short and the long video end with the deterministic spoken follow/subscribe
      line, added in code, counted in the Short word budgets (the long CTA replaces a
      model-written trailing subscribe sentence rather than adding a second one);
    - the long video's opening and every child Short's opening go through the five-candidate
      hook pass (`hooks.choose_opening`); failures keep the model's own opening.

    Sprint 4 (B): the opening style (question/statement) is recorded in the content row's
    qa_notes so the scoreboard can compare the two.

    Sprint 6 (item 1a): the OPENING is woven in by ONE `hook_weave` model call per video -
    for the long video on the FIRST PARAGRAPH only (its setup and promise stay; nothing in a
    later paragraph is ever deleted), and for every child Short through
    `hooks.finalize_short` (whole-narration rewrite, validated in code, original kept on
    failure). The word-overlap dedupe and the separate answer/closing rewrite for Shorts are
    gone - the sprint 5 samples lost the answer sentence and duplicated another.

    Called only on fresh (non-resume) production: resumed/rebuilt runs re-render the saved,
    already-finalized script."""
    from . import hooks, outro
    from .script import budget as short_budget
    opening_styles: dict[str, str] = {}
    script = data.get("script") or []
    if isinstance(script, list) and script:
        joined = "\n\n".join(str(p) for p in script)
        if not outro.has_cta(joined):
            script[-1] = outro.add_cta(str(script[-1]), channel.key, content_id, long=True)
            data["script"] = script
        if claude is not None:
            opening = hooks.choose_opening(claude, kind="long", topic=data.get("title") or "",
                                           script_text="\n\n".join(str(p) for p in data["script"]),
                                           title=data.get("title") or "", content_id=content_id)
            if opening:
                opening_styles[content_id] = str(opening.get("style") or
                                                  ("question" if hooks.is_question_opening(opening["text"]) else "statement"))
                # Sprint 6 (item 1a): the weave rewrites the FIRST PARAGRAPH only; the
                # opening also promises one specific thing answered later, and every later
                # paragraph is kept verbatim (no deletions anywhere).
                first = str(data["script"][0])
                woven = hooks.weave_opening(claude, kind="long", opening=opening["text"],
                                            script_text=outro.strip_existing_cta(first),
                                            content_id=content_id, word_range=(0, 10 ** 6))
                if woven:
                    data["script"][0] = woven
                else:
                    # keep the original first paragraph: splice the opening in front, drop
                    # nothing; a question opening still gets its closing answered once.
                    data["script"] = hooks.apply_opening(data["script"], opening)
                    if hooks.is_question_opening(str(opening.get("text") or "")):
                        body = "\n\n".join(str(p) for p in data["script"])
                        tail, _sentence = hooks.ensure_answered(claude, kind="long", opening=opening["text"],
                                                               script_text=body, content_id=content_id)
                        if tail:
                            # one rewritten closing sentence group replaces the last paragraph's
                            # final sentence; the spoken CTA is set aside first and re-appended
                            # after, so the answer lands BEFORE the follow/subscribe line
                            original_last = str(data["script"][-1])
                            cta_line = ""
                            if outro.has_cta(original_last):
                                body_sents = re.split(r"(?<=[.!?])\s+", original_last.strip())
                                while body_sents and outro.is_appeal(body_sents[-1]):
                                    cta_line = f"{body_sents.pop()} {cta_line}".strip()
                            sents = re.split(r"(?<=[.!?])\s+", " ".join(body_sents).strip()) if body_sents else []
                            keep = sents[:-1] if len(sents) > 1 else []
                            rebuilt = " ".join([*keep, tail]).strip()
                            data["script"][-1] = f"{rebuilt} {cta_line}".strip() if cta_line else rebuilt
    for i, short in enumerate(data.get("shorts", [])):
        text = str(short.get("script") or "").strip()
        if not text:
            continue
        sid = f"{content_id}-short-{i + 1}"
        accept_hi = short_budget(short)[1][1]  # the tightened-Short acceptance ceiling (int)
        if not outro.has_cta(text):
            text = outro.add_cta(text, channel.key, sid, max_words=accept_hi)
        if claude is not None:
            opening = hooks.choose_opening(claude, kind="short", topic=short.get("hook_title") or "",
                                           script_text=text, title=short.get("hook_title") or "",
                                           content_id=sid)
            if opening:
                opening_styles[sid] = str(opening.get("style") or
                                          ("question" if hooks.is_question_opening(opening["text"]) else "statement"))
                # Sprint 6 (item 1a): the ONE Short finalize call - hook_weave rewrite
                # (validated in code), trailing-question drop, CTA.
                text = hooks.finalize_short(claude, text, opening, channel_key=channel.key,
                                            content_id=sid, max_words=accept_hi)
        short["script"] = text
    _record_opening_styles(db, content_id, opening_styles)
    return data


def _record_opening_styles(db, content_id: str, styles: dict[str, str]) -> None:
    """Sprint 4 (B): the opening style per video lands in the content row's qa_notes so the
    scoreboard can compare question vs statement openings. Best-effort: no DB, no write."""
    if not db or not styles:
        return
    try:
        from .retry import _json
        row = db.one("content", {"id": content_id})
        if not row:
            return
        notes = _json(row.get("qa_notes"))
        if not isinstance(notes, dict):
            notes = {}
        notes.setdefault("opening_style", {})
        for cid, style in styles.items():
            notes["opening_style"][cid] = style
        db.update("content", {"id": content_id}, {"qa_notes": json.dumps(notes)})
    except Exception as exc:  # noqa: BLE001 - recording the style is telemetry, never fatal
        log.warning("could not record opening styles for %s (%s)", content_id, exc)


def produce_one(db: DB, claude: Claude | None, footage: Footage, *, dry_run: bool, publish: bool, privacy: str | None, resume: str | None = None, channel: Channel | None = None, rerender: bool = False, rebuild: bool = False, bank: bool = False) -> dict:
    if bank:
        if dry_run or publish or resume or footage.placeholder:
            raise ValueError("--bank requires fresh real production without publishing")
        if getattr(claude, "provider", None) != "lunaroute":
            raise ValueError("Bank production requires LLM_PROVIDER=lunaroute")
        from .stockpile import preflight
        preflight(db)
    if (rerender or rebuild) and not resume:
        raise ValueError("--rerender/--rebuild requires --resume")
    row = {}
    channel = channel or (claude.channel if claude else Channel())
    voice = channel.voice or db.setting("tts_voice", "en-US-AndrewMultilingualNeural")
    shorts_per_long = channel.shorts_per_long
    style = channel.style
    accent = tuple(style.get("accent", (255, 214, 0)))
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    if resume:
        content_id = resume
        out_dir = OUT_DIR / content_id
        if rebuild:
            row = db.one("content", {"id": content_id})
            if not row:
                raise ValueError(f"Cannot rebuild {content_id}: DB lacks saved script/content")
            if row.get("placeholder") or row.get("status") == "killed":
                raise RuntimeError("Refusing to rebuild placeholder or killed content")
            data = dict(recovery_data(row))
            # Published titles in the DB take precedence over early paid drafts.
            if row.get("title"):
                data["hook_title" if row.get("kind") == "short" else "title"] = row["title"]
            from .script import BANNED_TITLE
            if any(BANNED_TITLE.search(title) for title in
                   [data.get("title") or data.get("hook_title") or "",
                    *(short.get("hook_title", "") for short in data.get("shorts", []))]):
                raise RuntimeError("Saved rebuild title failed policy guardrail")
            # Rebuild always regenerates narration using the production backend.
            import os
            os.environ["TTS_BACKEND"] = "kokoro"
            if row.get("kind") == "short" and not row.get("parent_id"):
                return rebuild_daily(db, row, data, claude, footage, channel, publish, privacy)
            out_dir.mkdir(parents=True, exist_ok=True)
            write_json(out_dir / "script.json", data)
            for audio in (out_dir / "voice.mp3", *out_dir.glob(f"{content_id}-short-*_voice.mp3")):
                audio.unlink(missing_ok=True)
            rerender = True
        resume_plan(out_dir, content_id, rerender=rerender)
        data = json.loads((out_dir / "script.json").read_text())
        if rerender and not data.get("shot_list"):
            data["shot_list"] = json.loads((out_dir / "result.json").read_text())["shot_list"]
        row = db.one("content", {"id": content_id}) or {}
        topic = {"topic": row.get("topic") or data.get("title"), "angle": "", "source_url": None, "source_headline": None, "queue_id": None}
        if publish and row.get("placeholder"):
            raise RuntimeError("Refusing to publish a resumed placeholder video")
        log.info("resuming %s", content_id)
    elif dry_run:
        data = json.loads(FIXTURE.read_text())
        topic = {"topic": data["topic"], "angle": "", "source_url": None, "source_headline": None, "queue_id": None}
    else:
        if bank:
            from .evergreen import choose
            topic = choose(db, channel)
        else:
            topic = choose_topic(db, claude, channel)
        if not topic:
            raise RuntimeError("No topic available")
    if not resume:
        content_id = f"{channel.key}-{today}-{slugify(topic['topic'], 40)}"
        out_dir = OUT_DIR / content_id
        out_dir.mkdir(parents=True, exist_ok=True)
        db.upsert("content", {"id": content_id, "channel": channel.key, "kind": "long", "topic": topic["topic"], "title": topic["topic"], "status": "draft"}, on="id")
        if topic.get("queue_id"):
            db.update("topic_queue", {"id": topic["queue_id"]}, {"status": "used"})
        data = data if dry_run else write_script(claude, topic, content_id, shorts_per_long)
        if not dry_run:
            finalize_scripts(claude, channel, data, content_id, db=db)
        write_json(out_dir / "script.json", data)

    fresh_row = None if resume else db.one("content", {"id": content_id})
    prior_notes = (row.get("qa_notes") if resume else (fresh_row or {}).get("qa_notes"))
    db.update("content", {"id": content_id}, {"qa_notes": rebuild_notes([], channel, data, prior_notes=prior_notes)})
    video = out_dir / f"{content_id}.mp4"
    timings_file = out_dir / "voice_timings.json"
    reused_render = bool(resume and not rerender and video.exists())
    if rerender:
        # Invalidate every retained final render before QA or publishing can see it.
        video.unlink(missing_ok=True)
        for old_short in out_dir.glob(f"{content_id}-short-*.mp4"):
            old_short.unlink()
    if reused_render:
        timings = json.loads(timings_file.read_text()) if timings_file.exists() else []
        tts = {"timings": timings, "duration": timings[-1]["end"] if timings else probe(video)["duration"],
               "audio": out_dir / "voice.mp3", "srt": out_dir / "voice.srt"}
    else:
        tts = retained_tts(out_dir) if rerender and (out_dir / "voice.mp3").is_file() else synthesize(data["script"], out_dir, voice=voice)
        segs = segments_from_timings(tts["timings"], data["shot_list"], min_shot=4.0, max_shot=6.5)
        video = render(segs, tts["audio"], tts["srt"], video, "landscape", footage, style=style, timings=tts["timings"],
                      claude=claude, content_id=content_id, topic=data.get("title"), voice=voice,
                      end_card_text=outro.end_card_text(channel.key) if not (resume and not rerender) else None,
                      channel_name=channel.name)
    thumb = out_dir / f"{content_id}.jpg"
    if not (resume and not rerender and thumb.exists()):
        # Sprint 3 item 5: the full planned/judged thumbnail pipeline when a client and real
        # footage exist; make_thumbnail itself falls back to the frame overlay without them.
        thumb = make_thumbnail(video, data["thumbnail_text"], thumb, accent=accent, font_path=font_for(style, 'headline'),
                               claude=claude, title=data.get("title") or "", script="\n\n".join(data["script"]),
                               footage=footage, content_id=content_id)

    chapters = (row.get("chapters") or []) if reused_render and not tts["timings"] else []
    for ch in data.get("chapters", []):
        t = next((x for x in tts["timings"] if x["index"] == ch["paragraph_index"]), None)
        if t:
            chapters.append({"title": ch["title"], "sec": round(t["start"])})
    if chapters and chapters[0]["sec"] != 0:
        chapters.insert(0, {"title": "Intro", "sec": 0})
    desc = data["description"]
    if chapters and "0:00" not in desc:
        desc += "\n\nChapters:\n" + "\n".join(f"{c['sec']//60:02d}:{c['sec']%60:02d} {c['title']}" for c in chapters)

    db.update("content", {"id": content_id}, {
        "title": data["title"], "title_variants": data["title_variants"], "description": desc,
        "script": "\n\n".join(data["script"]), "chapters": chapters, "tags": data.get("tags", []),
        "duration_sec": tts["duration"], "file_path": str(video), "thumbnail_path": str(thumb), "status": "rendered", "placeholder": bool(row.get("placeholder")) if reused_render else footage.placeholder,
    })

    qa = {"pass": True, "issues": []}
    if claude:
        qa = run_qa(claude, video, thumb, tts["duration"], content_id, out_dir / "qa", vision=not (bool(row.get("placeholder")) if reused_render else footage.placeholder), db=db, caption_text="\n\n".join(data["script"]))
    thumb = qa.get("thumbnail") or thumb
    db.update("content", {"id": content_id}, {"qa_status": "passed" if qa["pass"] else "failed", "qa_notes": rebuild_notes(qa["issues"], channel, data, prior_notes=prior_notes), "thumbnail_path": str(thumb)})
    if not qa["pass"]:
        db.update("content", {"id": content_id}, {"status": "qa_failed"})
        raise RuntimeError(f"QA failed for {content_id}: {qa['issues']}")

    shorts = []
    for i, s in enumerate(data.get("shorts", [])[:shorts_per_long]):
        sid = f"{content_id}-short-{i+1}"
        existing = db.one("content", {"id": sid}) if resume else None
        if not rerender and existing and existing.get("qa_status") == "passed" and Path(existing.get("file_path") or "").is_file():
            if publish and not existing.get("media_url") and not existing.get("placeholder"):
                try:
                    from .publish import _media_ref
                    _media_ref(db, existing)
                except Exception as exc:
                    log.warning("resumed short media persistence deferred for %s (%s)", sid, type(exc).__name__)
            shorts.append({"id": sid, "file": Path(existing["file_path"])})
            continue
        try:
            short_file = out_dir / f"{sid}.mp4"
            if resume and not rerender and short_file.exists():
                res = {"file": short_file, "duration": probe(short_file)["duration"],
                       "title": s["hook_title"], "script": s["script"]}
            else:
                res = (rerender_short if rerender else make_short)(s, out_dir, voice, footage, name=sid, style=style, claude=claude, channel=channel)
        except Exception as e:
            log.error("short %s failed: %s", sid, e)
            continue
        short_qa = run_qa(claude, res["file"], None, res["duration"], sid, out_dir / f"qa-{sid}", vision=not footage.placeholder, db=db, caption_text=res["script"])
        db.upsert("content", {"id": sid, "channel": channel.key, "kind": "short", "parent_id": content_id,
                              "topic": topic["topic"], "title": res["title"], "file_path": str(res["file"]),
                              "description": f"{res['title']}\n\nFull video: {{LONG_URL}}\n#shorts", "script": res["script"],
                              "duration_sec": res["duration"], "placeholder": footage.placeholder,
                              "status": "rendered" if short_qa["pass"] else "qa_failed",
                              "qa_status": "passed" if short_qa["pass"] else "failed",
                              "qa_notes": production_notes(short_qa["issues"], channel, "produce")}, on="id")
        if not short_qa["pass"]:
            log.error("short %s failed QA: %s", sid, short_qa["issues"])
            continue
        if publish and not footage.placeholder:
            try:
                from .publish import meta as publish_meta
                key = f"media/{datetime.now(timezone.utc):%Y%m%d}/{res['file'].name}"
                db.update("content", {"id": sid}, {"media_url": publish_meta.store_media(key, res["file"])})
            except Exception as e:
                log.warning("short %s: could not store durable media copy (%s)", sid, type(e).__name__)
        shorts.append({"id": sid, **res})

    result = {"content_id": content_id, "video": str(video), "thumbnail": str(thumb), "shorts": [str(s["file"]) for s in shorts], "title": data["title"]}
    if bank:
        from .stockpile import bank_bundle
        result["stockpile"] = bank_bundle(db, content_id, channel, claude=claude)
    if publish:
        from .publish import publish_all
        result["publications"] = publish_all(db, content_id, privacy or db.setting("publish_privacy", "private"), channel)
    if not rebuild and (dry_run or (publish and any(
        p.get("platform") == "youtube" and p.get("content_id") == content_id
        for p in result.get("publications", [])
    ))):
        try:
            from .article import write_article
            write_article(db, content_id, claude=claude, dry_run=dry_run)
        except Exception as e:
            log.warning("article skipped for %s (%s)", content_id, type(e).__name__)
    write_json(out_dir / "result.json", result)
    return result


def backlog_full(db, channel: Channel, args) -> bool:
    """Fresh publishing runs skip while the long-video queue reaches past max_long_backlog_days.

    Resume, rebuild, dry-run and bank runs are never braked. Off with setting
    production_backlog_brake_enabled = false; limit from channel.json (default 14 days).
    """
    if args.resume or args.dry_run or args.bank or not args.publish or args.no_publish:
        return False
    if getattr(args, "now", False):
        return False
    if db.setting("production_backlog_brake_enabled", True) is False:
        return False
    from .publish import long_backlog_days
    limit = float(channel.cfg.get("max_long_backlog_days", 14))
    days = long_backlog_days(db, channel)
    if days > limit:
        log.info("produce skipped: %s long videos are scheduled %.1f days ahead (limit %g)", channel.key, days, limit)
        return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="fixture script, placeholder footage, no Claude")
    ap.add_argument("--placeholder", action="store_true", help="placeholder footage even with a Pexels key")
    ap.add_argument("--bank", action="store_true")
    ap.add_argument("--publish", action="store_true")
    ap.add_argument("--no-publish", action="store_true")
    ap.add_argument("--privacy", choices=["private", "public", "unlisted"])
    ap.add_argument("--count", type=int, default=None, help="long videos this run (default from settings)")
    ap.add_argument("--resume", help="content id in out/ to continue from its rendered video (thumbnail, QA, shorts, publish)")
    ap.add_argument("--rerender", action="store_true", help="with --resume, rebuild long and Shorts from saved scripts and shot queries")
    ap.add_argument("--rebuild", action="store_true", help="with --resume, regenerate media from DB without an artifact or script calls")
    ap.add_argument("--channel", default=None, help="channel key (folder in channels/). Default: futurework, or inferred from --resume id")
    ap.add_argument("--now", action="store_true", help="owner one-off: publish public immediately (no publishAt) and skip the backlog brake")
    ap.add_argument("--motion", action="store_true", help="force Remotion motion graphics on for this run (channel.json style.motion)")
    args = ap.parse_args()
    if args.now:
        args.privacy = "public"
        os.environ["PUBLISH_NOW"] = "1"

    if (args.rerender or args.rebuild) and not args.resume:
        ap.error("--rerender/--rebuild requires --resume")

    if args.bank and (args.publish or args.no_publish or args.dry_run or args.placeholder or args.resume):
        ap.error("--bank cannot be combined with publish/no-publish, dry-run, placeholder or resume")
    db = DB()
    ckey = args.channel or (args.resume.split("-20")[0] if args.resume and not args.resume.startswith("20") else None) or "futurework"
    channel = Channel(ckey)
    if args.motion:
        channel.style = {**channel.style, "motion": True}
    log.info("channel: %s (%s)", channel.key, channel.name)
    run = db.insert("runs", {"workflow": "produce", "channel": channel.key, "status": "running"})
    if db.setting("pipeline_paused", False) and not args.dry_run:
        log.warning("pipeline paused from dashboard; exiting")
        db.update("runs", {"id": run["id"]}, {"status": "skipped", "finished_at": now_iso(), "log": "paused"})
        return
    if backlog_full(db, channel, args):
        db.update("runs", {"id": run["id"]}, {"status": "skipped", "finished_at": now_iso(), "log": "long-video backlog full"})
        return
    claude = None if args.dry_run else Claude(db, channel=channel)
    guard = None if args.dry_run else CostGuard(db)
    footage = Footage(placeholder=args.dry_run or args.placeholder, providers=channel.footage.get("providers"))
    if args.publish and footage.placeholder:
        log.error("refusing to publish with placeholder footage (no footage API key)")
        raise SystemExit(2)
    count = 1 if args.resume else (args.count or int(db.setting("long_videos_per_run", 1)))
    if guard and not guard.check("produce", est_usd=1.0):
        db.update("runs", {"id": run["id"]}, {"status": "skipped", "finished_at": now_iso(), "log": "budget guard"})
        return
    results, errors = [], []
    for _ in range(count):
        if guard and not guard.check("produce", est_usd=1.0):
            break
        try:
            results.append(produce_one(db, claude, footage, dry_run=args.dry_run, publish=args.publish and not args.no_publish, privacy=args.privacy, resume=args.resume, channel=channel, rerender=args.rerender, rebuild=args.rebuild, bank=args.bank))
        except Exception as e:
            from .drive import DriveFull
            if isinstance(e, DriveFull):
                log.info("%s", e)
                break
            if args.bank:
                errors.append("Bank production failed: " + type(e).__name__)
                log.error("bank production failed (%s: %s); checkpoints retained", type(e).__name__, str(e)[:300])
            else:
                errors.append(f"{e}\n{traceback.format_exc()}")
                log.error("produce failed: %s", e)
    from .publish import youtube
    if args.now:
        from .publish import mark_published_now
        for r in results:
            if isinstance(r, dict) and r.get("content_id"):
                mark_published_now(db, r["content_id"])
    if youtube.auth_failed(channel):
        errors.append(youtube.auth_error(channel))
    db.update("runs", {"id": run["id"]}, {"status": "failed" if youtube.auth_failed(channel) or (errors and not results) else "ok", "finished_at": now_iso(),
                                          "log": json.dumps({"results": results, "errors": errors})[:20000]})
    print(json.dumps(results, indent=2))
    if errors and not results:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
