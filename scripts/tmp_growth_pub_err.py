"""Read the failed hello-short publication error payloads."""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
ids = ["tentongues-2026-12-01-hello-short-04", "tentongues-2026-12-01-hello-short-02",
       "tentongues-2026-12-01-hello-short-09"]
rows = d.select("publications", in_={"content_id": ids})
for r in rows:
    err = r.get("error")
    try:
        parsed = json.loads(err) if isinstance(err, str) else err
    except Exception:
        parsed = err
    print("==", r.get("content_id"), r.get("status"), "platform:", r.get("platform"))
    print("   ", str(parsed)[:300])
