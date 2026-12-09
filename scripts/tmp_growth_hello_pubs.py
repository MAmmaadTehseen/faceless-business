"""Publication rows for all 10 hello language Shorts."""
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
ids = [f"tentongues-2026-12-01-hello-short-{n:02d}" for n in range(1, 11)]
ids.append("tentongues-2026-12-01-hello")
for platform in ("youtube", "instagram", "facebook"):
    rows = d.select("publications", in_={"content_id": ids}, match={"platform": platform})
    print("==", platform)
    for r in sorted(rows, key=lambda x: x["content_id"]):
        print("  ", r.get("content_id"), "|", r.get("status"), "|", r.get("platform_id"), "|", (r.get("publish_at") or "")[:16])
