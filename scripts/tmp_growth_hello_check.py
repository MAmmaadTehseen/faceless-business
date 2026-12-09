"""Check hello episode content rows: which language Shorts shipped / failed."""
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
rows = d.select("content", gte={"created_at": "2026-11-30"})
hello = [r for r in rows if "hello" in (r.get("id") or "")]
for r in sorted(hello, key=lambda x: x.get("id") or ""):
    print(r.get("id"), "|", r.get("kind"), "|", r.get("status"))
print("---")
recent = [r for r in rows if (r.get("id") or "").startswith("tentongues-2026-12-01")]
for r in sorted(recent, key=lambda x: x.get("id") or ""):
    print(r.get("id"), "|", r.get("kind"), "|", r.get("status"))
