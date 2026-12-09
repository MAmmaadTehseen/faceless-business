"""Does the hello long row keep its words_episode checkpoint (needed for free resume)?"""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
r = d.one("content", {"id": "tentongues-2026-12-01-hello"})
notes = r.get("qa_notes")
if isinstance(notes, str):
    notes = json.loads(notes)
print("status:", r.get("status"), "| qa:", r.get("qa_status"))
print("notes keys:", sorted(notes.keys()) if isinstance(notes, dict) else notes)
we = notes.get("words_episode") if isinstance(notes, dict) else None
print("checkpoint word:", (we or {}).get("word"))
print("checkpoint languages:", len((we or {}).get("languages") or []))
