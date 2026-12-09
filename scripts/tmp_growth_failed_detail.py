"""Are the failed hello/upload rows recoverable via retry (media_key + content media_url)?"""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
failed = [p for p in d.select("publications", {"platform": "youtube", "status": "failed"})
          if p.get("content_id", "").startswith(("tentongues-2026-12-01", "futurework-2026-11-30", "escapevelocity-2026-11-30", "tradewinds-2026-11-30", "tradewinds-2026-12-01", "escapevelocity-2026-12-01"))]
ids = [p["content_id"] for p in failed]
rows = {r["id"]: r for r in d.select("content", in_={"id": ids})} if ids else {}
for p in sorted(failed, key=lambda x: x["content_id"]):
    r = rows.get(p["content_id"], {})
    print(p["content_id"])
    print("   pub status:", p.get("status"), "| media_key:", p.get("media_key"), "| thumb_key:", p.get("thumbnail_key"))
    print("   content:", r.get("status"), "| qa:", r.get("qa_status"), "| media_url:", r.get("media_url"))
    err = p.get("error")
    try:
        e = json.loads(err) if isinstance(err, str) else err
        print("   err:", str(e)[:160].replace("\n", " "))
    except Exception:
        print("   err:", str(err)[:160])
