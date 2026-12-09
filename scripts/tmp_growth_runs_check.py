"""Runs table recent rows (find the words artifact run ids)."""
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
runs = d.select("runs", gte={"started_at": "2026-11-30"})
for r in sorted(runs, key=lambda x: x.get("started_at") or ""):
    print(r.get("id"), "|", r.get("workflow"), "|", r.get("status"), "|", (r.get("started_at") or "")[:16], "|", str(r.get("content_id") or "")[:50])
