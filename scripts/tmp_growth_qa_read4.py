"""Read QA findings for hello Shorts + today's failed words longs."""
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
ids = ["tentongues-2026-12-01-hello-short-%02d" % i for i in range(1, 11)]
ids += ["tentongues-2026-12-01-learn", "tentongues-2026-12-01-speak"]
rows = d.select("content", in_={"id": ids})
for r in sorted(rows, key=lambda x: x.get("id") or ""):
    notes = r.get("qa_notes") or {}
    if isinstance(notes, str):
        try:
            import json
            notes = json.loads(notes)
        except Exception:
            notes = {"raw": notes}
    findings = str(notes.get("findings")) if isinstance(notes, dict) else str(notes)
    print("== %s | %s" % (r.get("id"), r.get("status")))
    print("   ", (findings or "")[:400].replace("\n", " "))
