"""Owner one-off: make an already uploaded long video and its child Shorts public now.

Used 2026-11-29 for the Trade Winds motion video that went up private-scheduled because the
legacy compliance gate ignored `--now`. One videos.list + videos.update per video (51 units,
reserved). Sets publish_at to now in the DB (mark_published_now).

    .venv/bin/python scripts/publish_now.py <long-content-id> [--dry-run]
"""
from __future__ import annotations

import argparse

from pipeline.common import Channel
from pipeline.db import DB
from pipeline.publish import mark_published_now, youtube
from pipeline.publish.quota import reserve


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("content_id")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    db = DB()
    row = db.select("content", {"id": a.content_id})[0]
    youtube.use_channel(Channel(row["channel"]))
    ids = [a.content_id] + [r["id"] for r in db.select("content", {"parent_id": a.content_id})]
    for cid in ids:
        for p in db.select("publications", {"content_id": cid, "platform": "youtube", "status": "live"}):
            vid = p.get("platform_id")
            if not vid:
                continue
            if a.dry_run:
                print("would publish", cid, vid)
                continue
            if not reserve(db, 51):
                raise SystemExit("quota exhausted")
            v = youtube.yt().videos().list(part="status", id=vid).execute()["items"][0]
            st = v["status"]
            st.pop("publishAt", None)
            st.update(privacyStatus="public", embeddable=True, publicStatsViewable=True)
            youtube.yt().videos().update(part="status", body={"id": vid, "status": st}).execute()
            db.update("publications", {"id": p["id"]}, {"privacy": "public"})
            print("public", cid, p.get("url"))
    if not a.dry_run:
        mark_published_now(db, a.content_id)


if __name__ == "__main__":
    main()
