"""Dump raw qa_notes for a few failed rows to see where findings live."""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
ids = ["tentongues-2026-12-01-hello-short-01", "tentongues-2026-12-01-learn", "tentongues-2026-12-01-speak"]
rows = d.select("content", in_={"id": ids})
for r in rows:
    notes = r.get("qa_notes")
    print("==", r.get("id"), r.get("status"))
    if isinstance(notes, dict):
        print("keys:", sorted(notes.keys()))
        s = json.dumps(notes, default=str)
        print(s[:900])
    else:
        print(str(notes)[:900])
    print()
