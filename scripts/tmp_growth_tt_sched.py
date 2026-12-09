"""Which tentongues longs/shorts are scheduled but not yet public (next 4 days)?"""
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
rows = d.select("publications", match={"platform": "youtube", "status": "live"}, gte={"publish_at": "2026-12-01"})
tt = [r for r in rows if (r.get("content_id") or "").startswith("tentongues")]
for r in sorted(tt, key=lambda x: (x.get("publish_at") or "", x["content_id"])):
    print(r.get("publish_at", "")[:16], "|", r.get("content_id"))
