"""Owner decision 2026-12-05 ("A"): permanently delete the old-style backlog.

  youtube  - delete PRIVATE videos parked at publishAt 2099 by scripts/pause_schedule.py.
             Each video is re-checked on YouTube first: it must be private and either unscheduled or
             scheduled in 2099; anything public/unlisted/really scheduled is skipped. 51 quota units each
             (list + delete), inside the general reserve, so daily Shorts never lose quota. Run daily
             until 0 remain. Publication rows become status 'removed' (history kept).
  banked   - delete never-released stockpile bundles (Google Drive or home server) and mark their
             content rows 'killed'. Released bundles and anything with a live publication are skipped.

  PYTHONPATH=. .venv/bin/python scripts/delete_old_backlog.py youtube [--max 140] [--dry-run]
  PYTHONPATH=. .venv/bin/python scripts/delete_old_backlog.py banked [--dry-run]
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict

from pipeline.common import Channel, now_iso
from pipeline.db import DB

PARKED = "2099"


def youtube(db, maximum: int, dry: bool) -> None:
    from pipeline.publish import youtube as yt
    from pipeline.publish.quota import reserve
    rows = [p for p in db.select("publications", {"platform": "youtube", "status": "live"})
            if (p.get("publish_at") or "").startswith(PARKED) and p.get("platform_id")]
    print(f"{len(rows)} parked private videos; this run handles up to {maximum}")
    done = skipped = 0
    for p in rows[:maximum]:
        content = db.one("content", {"id": p["content_id"]}) or {}
        key = content.get("channel") or p["content_id"].split("-")[0]
        yt.use_channel(Channel(key))
        if dry:
            print("would delete", key, p["platform_id"]); continue
        if not reserve(db, 51):
            print("daily quota reserve reached; run again tomorrow"); break
        items = yt.yt().videos().list(part="status", id=p["platform_id"]).execute().get("items", [])
        if not items:
            db.update("publications", {"id": p["id"]}, {"status": "removed", "error": json.dumps({"removed": "already gone on YouTube", "at": now_iso()})})
            continue
        st = items[0]["status"]
        if st.get("privacyStatus") != "private" or not (st.get("publishAt") or PARKED).startswith(PARKED):
            skipped += 1
            print("SKIP (not private+parked)", key, p["platform_id"], st.get("privacyStatus"), st.get("publishAt"))
            continue
        yt.yt().videos().delete(id=p["platform_id"]).execute()
        db.update("publications", {"id": p["id"]}, {"status": "removed", "error": json.dumps({"removed": "owner 2026-12-05: old-style backlog deleted", "at": now_iso()})})
        done += 1
    left = len(rows) - done - skipped
    print(f"deleted {done}, skipped {skipped}, about {max(left, 0)} left")


def banked(db, dry: bool) -> None:
    from pipeline.drive import Drive
    from pipeline.homelab_store import HomelabStore
    cl = db.sb
    rows, off = [], 0
    while True:  # ids + notes only: full rows time out
        page = cl.table("content").select("id,status,qa_notes").eq("status", "banked").range(off, off + 499).execute().data
        rows += page; off += 500
        if len(page) < 500:
            break
    folders, loose = defaultdict(list), []
    for r in rows:
        q = r.get("qa_notes"); q = json.loads(q) if isinstance(q, str) else (q or {})
        sp = q.get("stockpile") or {}
        if sp.get("released"):
            continue
        if sp.get("folder_id"):
            folders[(sp.get("backend", "drive"), sp["folder_id"])].append((r["id"], q))
        else:
            loose.append((r["id"], q))
    live = {p["content_id"] for p in db.select("publications", {"status": "live"})}
    print(f"{len(rows)} banked rows: {len(folders)} bundles to delete, {len(loose)} rows without a bundle")
    stores = {}
    deleted = 0
    for (backend, folder), items in folders.items():
        if any(cid in live for cid, _ in items):
            print("SKIP bundle with a live publication", folder); continue
        if dry:
            continue
        store = stores.setdefault(backend, HomelabStore() if backend == "homelab" else Drive())
        try:
            store.delete_folder(folder)
        except Exception as e:
            print("delete failed", backend, folder, type(e).__name__, str(e)[:120]); continue
        for cid, q in items:
            q.setdefault("stockpile", {})["deleted_at"] = now_iso()
            db.update("content", {"id": cid}, {"status": "killed", "qa_notes": json.dumps(q)})
        deleted += 1
    if not dry:
        for cid, q in loose:
            if cid not in live:
                db.update("content", {"id": cid}, {"status": "killed"})
    print(f"deleted {deleted} bundles" + (" (dry run)" if dry else ""))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["youtube", "banked"])
    ap.add_argument("--max", type=int, default=140)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    db = DB()
    youtube(db, a.max, a.dry_run) if a.what == "youtube" else banked(db, a.dry_run)


if __name__ == "__main__":
    main()
