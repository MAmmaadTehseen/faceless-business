"""Read QA findings for all failed hello shorts."""
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
for i in ["01", "03", "06", "10"]:
    r = d.one("content", {"id": "tentongues-2026-12-01-hello-short-%s" % i})
    print("==", r.get("title"), "|", r.get("status"))
    print(str(r.get("qa_notes"))[:500])
    print()
