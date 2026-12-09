"""Owner decision 2026-12-02: take scheduled YouTube videos off the schedule.

They stay private on YouTube; nothing is deleted. Without --apply this only lists them.
With --apply: earliest first, 51 quota units each inside the reserve, so run it again each day until
0 are left. Original times are saved first in setting `paused_publish_at` and out/pause/publish_at.json.
The DB publish_at becomes 2099 so Reels and media cleanup keep waiting.

    PYTHONPATH=. .venv/bin/python scripts/pause_schedule.py [--apply]
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from pipeline.common import Channel
from pipeline.db import DB
from pipeline.publish import youtube
from pipeline.publish.quota import reserve

PARKED = "2099-01-01T00:00:00+00:00"
BACKUP = Path("out/pause/publish_at.json")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    db = DB()
    now = datetime.now(timezone.utc).isoformat()
    channel = {}
    client = getattr(db, "client", None) or db.sb
    while True:  # ids only: full rows hit the database's statement timeout
        page = client.table("content").select("id,channel").order("id").range(len(channel), len(channel) + 999).execute().data
        channel.update({c["id"]: c["channel"] for c in page})
        if len(page) < 1000:
            break
    rows = sorted((p for p in db.select("publications", {"platform": "youtube", "status": "live"})
                   if p.get("platform_id") and p["privacy"] == "private"
                   and now < (p.get("publish_at") or "") < PARKED and p["content_id"] in channel),
                  key=lambda p: p["publish_at"])
    print(len(rows), "scheduled; next", rows[0]["publish_at"] if rows else None)
    if not a.apply or not rows:
        return
    saved = db.setting("paused_publish_at", {}) or {}
    for p in rows:
        saved.setdefault(p["platform_id"], p["publish_at"])
    db.set_setting("paused_publish_at", saved)
    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    BACKUP.write_text(json.dumps(saved, indent=1))
    done = 0
    for p in rows:
        youtube.use_channel(Channel(channel[p["content_id"]]))
        if not reserve(db, 51):
            print("daily quota used up")
            break
        try:
            items = youtube.yt().videos().list(part="status", id=p["platform_id"]).execute()["items"]
            if not items or items[0]["status"]["privacyStatus"] != "private":
                print("skipped", p["platform_id"])
                continue
            status = items[0]["status"]
            status.pop("publishAt", None)
            youtube.yt().videos().update(part="status", body={"id": p["platform_id"], "status": status}).execute()
        except Exception as e:
            reason = str(youtube.error_details(e).get("reason"))
            print("failed", p["platform_id"], reason)
            if any(r in reason for r in youtube.QUOTA_REASONS):
                break
            continue
        db.update("publications", {"id": p["id"]}, {"publish_at": PARKED})
        done += 1
    print("paused", done, "left", len(rows) - done)


if __name__ == "__main__":
    main()
