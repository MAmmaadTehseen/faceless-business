"""Read QA findings for the hello episode rows currently failing."""
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
ids = ["tentongues-2026-12-01-hello-short-%02d" % i for i in range(1, 11)] + ["tentongues-2026-12-01-hello"]
rows = d.select("content", in_={"id": ids})
for r in sorted(rows, key=lambda x: x.get("id") or ""):
    notes = r.get("qa_notes")
    findings = ""
    if isinstance(notes, dict):
        findings = str(notes.get("findings"))[:250]
    print("== %s | %s" % (r.get("id"), r.get("status")))
    print("   ", findings.replace("\n", " "))
