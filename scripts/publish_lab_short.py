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
from datetime import datetime, timezone
from pathlib import Path

os.environ["PUBLISH_NOW"] = "1"

from pipeline.common import Channel  # noqa: E402
from pipeline.db import DB  # noqa: E402
from pipeline.publish import mark_published_now, publish_short  # noqa: E402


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
    desc = "\n\n".join(x for x in (d.get("description", ""), " ".join(d.get("hashtags", [])),
                                   ch.cfg.get("description_footer", "")) if x)
    row = {"id": cid, "channel": ch.key, "kind": "short", "parent_id": None, "topic": d.get("word") or d.get("title"),
           "title": d["title"][:100], "description": desc, "tags": tags, "script": d.get("script") or d.get("word") or "",
           "file_path": str(video), "status": "rendered", "placeholder": False, "qa_status": "passed",
           "qa_notes": json.dumps({"lab": {"judge": res.get("judge"), "usd": res.get("usd")}})}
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
    results = publish_short(db, row, ch, privacy)
    mark_published_now(db, cid)
    print(json.dumps(results, indent=1))
    from pipeline.publish import meta
    wanted = {"youtube"} | ({p for p, ok in (("instagram", meta.ig_configured()), ("facebook", meta.fb_configured())) if ok}
                            if privacy == "public" else set())
    missing = wanted - {r["platform"] for r in results}
    if "youtube" in missing:
        raise SystemExit(f"YouTube upload failed for {cid}; see the log above")
    for platform in sorted(missing):  # Instagram sometimes rejects one container; a later retry usually works
        for attempt in (1, 2):
            time.sleep(90 * attempt)
            subprocess.run([sys.executable, "-m", "pipeline.retry", "--content-id", cid, "--platform", platform])
            pub = db.one("publications", {"content_id": cid, "platform": platform})
            if pub and pub.get("status") == "live":
                break
        else:
            print(f"::warning::{cid} not posted on {platform} after retries")


if __name__ == "__main__":
    main()
