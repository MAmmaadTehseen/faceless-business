"""Check community_post_* settings and public longs needing posts/related-video links."""
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
# longs public in the last 10 days on the three explainer channels
rows = d.select("publications", match={"platform": "youtube", "status": "live"})
now = datetime.now(timezone.utc)
overdue = []
print("== public explainer longs, last 12 days:")
for r in rows:
    cid = r.get("content_id") or ""
    if "-short-" in cid or not any(cid.startswith(k) for k in ("futurework", "tradewinds", "escapevelocity")):
        continue
    pa = r.get("publish_at") or ""
    try:
        dt = datetime.fromisoformat(pa.replace("Z", "+00:00"))
    except ValueError:
        continue
    if (now - dt).days > 12:
        continue
    vid = r.get("platform_id")
    posted = d.one("settings", {"key": f"community_post_{vid}"})
    if not posted:
        overdue.append((vid, pa[:16], cid[:60]))
print("longs already public WITHOUT a community post:", len(overdue))
for vid, pa, cid in sorted(overdue, key=lambda x: x[1]):
    print(f"  {vid} | {pa} | {cid}")

print()
print("== child Shorts public in last 7 days (related-video candidates):")
n = 0
LIMIT_DAYS = 7
for r in rows:
    cid = r.get("content_id") or ""
    if "-short-" not in cid or not any(cid.startswith(k) for k in ("futurework", "tradewinds", "escapevelocity", "tentongues")):
        continue
    pa = r.get("publish_at") or ""
    try:
        dt = datetime.fromisoformat(pa.replace("Z", "+00:00"))
    except ValueError:
        continue
    if (now - dt).days > LIMIT_DAYS:
        continue
    vid = r.get("platform_id")
    if not vid:
        continue
    if d.one("settings", {"key": f"yt_related_set_{vid}"}):
        continue
    n += 1
    if n <= 25:
        print(f"  {vid} | {pa[:16]} | {cid[:60]}")
print("total missing yt_related_set (last %dd):" % LIMIT_DAYS, n)
