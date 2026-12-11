"""Owner-requested retries. No generation, QA bypass, or local quota blocking."""
from __future__ import annotations

import argparse
import json
import io
import os
import zipfile
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .common import Channel, OUT_DIR, now_iso
from .db import DB
from .publish.jarvis import update as publication_update
from .publish import (_restore_queue, _local_file, _youtube_publish,
                      _next_slot, follow_youtube_to_reels, youtube, meta)


def plan(db, ids=None, content_id=None, platform=None):
    wanted = {str(i) for i in (ids or [])}
    return [p for p in db.select("publications")
            if p.get("status") in {"failed", "queued"}
            and p.get("platform") in {"youtube", "instagram", "facebook"}
            and (not wanted or str(p["id"]) in wanted)
            and (not content_id or p["content_id"] == content_id)
            and (not platform or p["platform"] == platform)]


def _json(value):
    try:
        parsed = json.loads(value or "{}") if isinstance(value, str) else value
        return parsed if isinstance(parsed, dict) else {}
    except (ValueError, TypeError):
        return {}


def production_notes(issues, channel, workflow):
    """Keep provenance in existing content metadata, without a schema migration."""
    run_id = os.getenv("GITHUB_RUN_ID")
    if not run_id:
        return json.dumps(issues)
    # The artifact name must match the workflow's upload-artifact `name:` exactly:
    # produce.yml uploads videos-*, shorts.yml shorts-*, words.yml words-*
    # (2026-12-01: three Ten Tongues hello Shorts lost their YouTube upload to a tailnet
    # outage, and the stored `videos-tentongues-*` name matched nothing, so the still-live
    # words artifact could not restore them; _artifact_file now also falls back to the
    # run's other unexpired artifacts when the recorded name does not exist).
    prefix = {"produce": "videos", "shorts": "shorts", "words": "words"}.get(workflow, "shorts")
    return json.dumps({"issues": issues, "artifact_run_id": run_id,
                       "artifact_name": f"{prefix}-{channel.key}-{run_id}"})


def _api(endpoint, binary=False):
    result = subprocess.run(["gh", "api", endpoint], check=True,
                            capture_output=True, timeout=900)
    return result.stdout if binary else json.loads(result.stdout)


def _artifact_file(row, run_id, artifact_name=None):
    expected = Path(row.get("file_path") or f"{row['id']}.mp4").name
    artifacts = _api(f"repos/{{owner}}/{{repo}}/actions/runs/{run_id}/artifacts?per_page=100")
    live = [a for a in artifacts.get("artifacts", []) if not a.get("expired")]
    # Prefer the recorded artifact; rows written before a workflow-name fix (words episodes
    # stored `videos-*` while words.yml uploads `words-*`) fall back to the run's other
    # unexpired artifacts - same run, same content, so nothing unrelated can match: the
    # extracted member name must equal this row's expected file exactly.
    ordered = [a for a in live if a["name"] == artifact_name] if artifact_name else []
    ordered += [a for a in live if a not in ordered]
    for artifact in ordered:
        # GitHub exposes no archive member listing. Inspect in memory and extract
        # only the requested final file; never restore unrelated run outputs.
        data = _api(f"repos/{{owner}}/{{repo}}/actions/artifacts/{artifact['id']}/zip", binary=True)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            matches = [n for n in archive.namelist() if Path(n).name == expected]
            if len(matches) == 1:
                target = OUT_DIR / row["id"] / expected
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(matches[0]))
                return str(target)
    return None


def restore(db, row, pub, deep=True):
    """deep=False skips scanning ~60 recent workflow runs' artifacts (slow; for best-effort callers)."""
    row = dict(row)
    if row.get("file_path") and Path(row["file_path"]).is_file():
        return row
    tried = [f"local file: {row.get('file_path') or 'not recorded'} (not found)"]
    if row.get("media_url"):
        tried.append("content.media_url fetch")
        try:
            row["file_path"] = str(_local_file(db, row))
            return row
        except Exception as exc:
            tried.append(f"failed: {type(exc).__name__}: {str(exc)[:300]}")
    else:
        tried.append("content.media_url: not recorded")
    tried.append("youtube-queue/release media_key")
    queue_pub = dict(db.one("publications", {"content_id": row["id"], "platform": "youtube"}) or {})
    queue_pub.update({k: v for k, v in pub.items() if v is not None})
    try:
        row = _restore_queue(db, row, queue_pub)
        if row.get("file_path") and Path(row["file_path"]).is_file():
            return row
    except Exception as exc:
        tried.append(f"failed: {type(exc).__name__}: {str(exc)[:300]}")
    tried.append("youtube-queue: no local file restored")
    info = {**_json(row.get("qa_notes")), **_json(pub.get("error"))}
    run_id = pub.get("artifact_run_id") or row.get("artifact_run_id") or info.get("artifact_run_id")
    artifact = pub.get("artifact_name") or row.get("artifact_name") or info.get("artifact_name")
    tried.append("producing GitHub artifact" if deep else "producing GitHub artifact: skipped (quick restore)")
    if deep and run_id and str(run_id).isdigit():
        try:
            path = _artifact_file(row, run_id, artifact)
            if path:
                return {**row, "file_path": path}
        except Exception as exc:
            tried.append(f"failed: {type(exc).__name__}: {str(exc)[:300]}")
    tried.append("producing GitHub artifact: missing provenance or no matching uploadable file")
    tried.append("recent produce.yml/shorts.yml/words.yml artifacts" if deep else "recent artifacts: skipped (quick restore)")
    for workflow in (("produce.yml", "shorts.yml", "words.yml") if deep else ()):
        try:
            runs = _api(f"repos/{{owner}}/{{repo}}/actions/workflows/{workflow}/runs?per_page=30")
            for run in runs.get("workflow_runs", []):
                try:
                    path = _artifact_file(row, run["id"])
                    if path:
                        return {**row, "file_path": path}
                    tried.append(f"{workflow} run {run['id']}: no matching file")
                except Exception as exc:
                    tried.append(f"{workflow} run {run['id']}: {type(exc).__name__}: {str(exc)[:300]}")
                    continue
        except Exception as exc:
            tried.append(f"failed: {type(exc).__name__}: {str(exc)[:300]}")
    tried.append("no uploadable file returned by the locations above")
    raise FileNotFoundError("No uploadable file found. Checked: " + "; ".join(tried))


def retry_error_details(exc):
    details = youtube.error_details(exc)
    details["error"] = type(exc).__name__
    details["message"] = str(exc)[:300]
    if isinstance(exc, FileNotFoundError):
        details["reason"] = "media_not_recoverable"
        details["message"] = str(exc)
    return details


def lock_error(pub) -> bool:
    """True when the publication's saved error is an Instagram account lock (never retried)."""
    err = pub.get("error") if pub else None
    if not err:
        return False
    parsed = _json(err)
    return bool(meta.lock_reason(parsed.get("message") or parsed.get("error") or err if parsed else err))


def _reel_first_line(row, channel):
    try:
        from .publish import reel_caption
        return reel_caption(row, channel, row.get("description") or "")
    except Exception:
        return None


def retry_one(db, pub, force=False):
    try:
        row = db.one("content", {"id": pub["content_id"]})
        if not row or row.get("placeholder") or row.get("qa_status") != "passed" or row.get("status") == "killed":
            raise RuntimeError("Refusing placeholder, killed or unapproved content")
        key = row.get("channel") or "futurework"
        if key == "filmreview":  # film channel has no channels/<key>/channel.json
            from .recap.channel import FilmReviewChannel
            channel = FilmReviewChannel()
        else:
            channel = Channel(key)
        youtube.use_channel(channel)
        meta.use_channel(channel)
        current = db.one("publications", {"id": pub["id"]}) or pub
        if current.get("platform_id"):
            # Stale retry requests must not upload a second copy after success.
            return True
        if pub["platform"] == "instagram":
            # Checked before any media restore: a locked/paused account gets no further call, and a
            # lock error is never retried (every failed call on a checkpointed account is another strike).
            if meta.ig_blocked():
                raise meta.IgSkip(f"instagram paused or locked for {channel.key}")
            if lock_error(current):
                raise meta.IgSkip("last Instagram error was an account lock; not retried")
        if pub["platform"] == "youtube" and (current.get("status") == "uploading" or _json(current.get("error")).get("upload_uncertain")):
            # Leave the claim intact. Replacing its error with a retry failure
            # would remove the uncertainty guard and permit a later duplicate.
            return False
        row = restore(db, row, pub)
        if pub["platform"] == "youtube":
            if not youtube.configured():
                raise RuntimeError("YouTube not configured")
            slot = datetime.fromisoformat(pub["publish_at"].replace("Z", "+00:00")) if pub.get("publish_at") else _next_slot(db, row["kind"], channel, content_id=row["id"])
            # Retain the audit privacy requirement for every manual upload.
            result = _youtube_publish(db, row, channel, "private", slot, force=force)
            if result:
                follow_youtube_to_reels(db, channel)
            return bool(result)
        if db.setting("publish_privacy", "private") != "public":
            raise RuntimeError("Reels require public publish_privacy")
        if row["kind"] != "short":
            raise RuntimeError("Reels require Short content")
        caption = f"{row['title']}\n\n{row.get('description') or ''}".strip()
        mention_metadata = None
        if pub["platform"] == "instagram":
            from .publish.cross_promotion import instagram_caption
            caption, mention_metadata = instagram_caption(db, row, channel, caption)
            # A Reel Meta reported as failed may have gone up anyway: never post it twice.
            try:
                result = meta.find_recent_reel(caption, row.get("title"), row.get("hook_title"), _reel_first_line(row, channel))
            except meta.IgLocked:
                raise
            except Exception as e:
                raise meta.IgSkip(f"could not check the account's recent media ({type(e).__name__}); not posting blind")
            if result:
                print(f"Publication {pub['id']}: Reel already on Instagram ({result['id']}); recorded, not reposted")
            else:
                result = meta.publish_instagram_reel(_local_file(db, row), caption)
        else:
            result = meta.publish_facebook_reel(Path(row["file_path"]), caption)
        publication_update(db, {"id": pub["id"]}, {"status": "live", "platform_id": result["id"],
                  "url": result.get("url"), "privacy": "public", "published_at": now_iso(), "error": mention_metadata})
        db.update("content", {"id": row["id"]}, {"status": "published"})
        return True
    except (meta.IgSkip, meta.IgLocked) as exc:
        # Paused, over the post limit, or locked: not a new failure, no attempt burned, error left as it was.
        print(f"Publication {pub['id']} not retried: {str(exc)[:200]}")
        return False
    except Exception as exc:
        current = db.one("publications", {"id": pub["id"]}) or {}
        if current.get("platform_id"):
            return True
        if pub["platform"] == "youtube" and (current.get("status") == "uploading" or _json(current.get("error")).get("upload_uncertain")):
            return False
        details = retry_error_details(exc)
        publication_update(db, {"id": pub["id"]}, {"status": "failed", "error": json.dumps(details)})
        print(f"Publication {pub['id']} failed: {json.dumps(details)}")
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ids", help="Comma-separated publication IDs")
    parser.add_argument("--content-id")
    parser.add_argument("--platform", choices=["youtube", "instagram", "facebook"])
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if not args.ids and not args.content_id:
        parser.error("--ids or --content-id required")
    db = DB()
    pubs = plan(db, args.ids.split(",") if args.ids else None, args.content_id, args.platform)
    failed = 0
    for pub in pubs:
        ok = retry_one(db, pub, args.force)
        print(f"Publication {pub['id']} ({pub['platform']}): {'done' if ok else 'failed'}")
        failed += not ok
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
