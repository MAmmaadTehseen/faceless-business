"""Read-only DB queries for the 2026-12-01 growth run (Supabase via pipeline.db)."""
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
pubs = d.select("publications", order="id")
print("total publications:", len(pubs))
plat = {}
for p in pubs:
    plat[(p.get("platform"), p.get("status"))] = plat.get((p.get("platform"), p.get("status")), 0) + 1
for k in sorted(plat, key=str):
    print("  ", k, plat[k])

failed = [p for p in pubs if p.get("platform") == "youtube" and p.get("status") == "failed"]
print("\nfailed youtube publications:", len(failed))
for p in sorted(failed, key=lambda r: r.get("created_at") or ""):
    err = str(p.get("error"))[:95].replace("\n", " ")
    print("  %s | attempts=%s | %s" % (p.get("content_id"), p.get("drain_attempts"), err))

queued = [p for p in pubs if p.get("platform") == "youtube" and p.get("status") == "queued"]
print("\nqueued youtube publications:", len(queued))
for p in queued[:15]:
    print("  %s | attempts=%s | publish_at=%s | %s" % (
        p.get("content_id"), p.get("drain_attempts"), p.get("publish_at"),
        str(p.get("error"))[:60].replace("\n", " ")))
