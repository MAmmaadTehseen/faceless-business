"""What is the one 'uploading' youtube publication?"""
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
rows = d.select("publications", {"platform": "youtube", "status": "uploading"})
for r in rows:
    print(r.get("content_id"), "|", r.get("publish_at"), "|", str(r.get("error"))[:120])
