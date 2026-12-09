"""Check remaining tailnet-recovery state: settings locks, and words artifact provenance for
the hello shorts that failed uploads (learn/speak use qa_notes.words_episode artifact refs)."""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
keys = ["stockpile_lock_drive_upload", "stockpile_lock_release_tentongues",
        "stockpile_lock_release_futurework", "stockpile_lock_release_tradewinds",
        "stockpile_lock_release_escapevelocity", "words_pick_tentongues"]
for k in keys:
    v = d.one("settings", {"key": k})
    print(k, "->", (v or {}).get("value"))

rows = d.select("content", in_={"id": ["tentongues-2026-12-01-hello-short-02",
                                       "tentongues-2026-12-01-hello-short-04",
                                       "tentongues-2026-12-01-hello-short-09"]})
for r in rows:
    notes = r.get("qa_notes") or {}
    if isinstance(notes, str):
        notes = json.loads(notes)
    print(r.get("id"), "notes keys:", sorted(notes.keys()) if isinstance(notes, dict) else "-")
    print("   artifact:", notes.get("artifact_run_id"), notes.get("artifact_name"))
    print("   file_path:", r.get("file_path"))
