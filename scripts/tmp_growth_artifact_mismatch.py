"""Check the artifact_name provenance mismatch: words.py writes videos-* but the
words workflow uploads words-* artifacts. Does retry.restore find the file?"""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
r = d.one("content", {"id": "tentongues-2026-12-01-hello-short-02"})
notes = r.get("qa_notes")
if isinstance(notes, str):
    notes = json.loads(notes)
print("stored artifact_name:", notes.get("artifact_name"))
print("stored artifact_run_id:", notes.get("artifact_run_id"))
print("actual words.yml artifact name: words-tentongues-46569095894")
print("=> _artifact_file(row, run_id, artifact_name) will match nothing when filtered by name")
