"""When was the star episode created vs hello?"""
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
for cid in ("tentongues-2026-11-29-star", "tentongues-2026-12-01-hello", "tentongues-2026-11-30-wind", "tentongues-2026-11-30-fire"):
    r = d.one("content", {"id": cid}) or {}
    print(cid, "|", r.get("status"), "| created:", (r.get("created_at") or "")[:16])
