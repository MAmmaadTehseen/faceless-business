"""Inspect qa_notes structure for a failed hello Short."""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
r = d.one("content", {"id": "tentongues-2026-12-01-hello-short-01"})
notes = r.get("qa_notes")
print(type(notes))
print(json.dumps(notes, indent=1)[:2000] if notes else "EMPTY")
print("title:", r.get("title"))
print("status:", r.get("status"))
err = r.get("error")
print("error:", str(err)[:500])
