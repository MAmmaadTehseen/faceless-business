"""How many child Shorts public in the last 7 days already have their link comment
(yt_link_comment_<id>) vs not — is the API-side fallback covering the Related-video gap?"""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
now = datetime.now(timezone.utc)
recent = (now - timedelta(days=7)).isoformat()
rows = d.select("publications", match={"platform": "youtube", "status": "live", "privacy": "public"})
with_comment = 0
without = 0
for r in rows:
    cid = r.get("content_id") or ""
    if "-short-" not in cid:
        continue
    pa = (r.get("publish_at") or r.get("published_at") or "")
    if pa < recent:
        continue
    vid = r.get("platform_id")
    if not vid:
        continue
    if d.one("settings", {"key": f"yt_link_comment_{vid}"}):
        with_comment += 1
    else:
        without += 1
print("child Shorts public last 7d: with link comment:", with_comment, "| without:", without)
