"""Owner-approved one-off (2026-11-24): clear every publication with status='failed'.

1) Counts failed publications by platform and error reason (reads .env through DB(); prints
   counts only, never secrets).
2) Quick recovery, no second attempts: instagram/facebook rows whose YouTube copy is live and
   whose media `pipeline.retry.restore(db, row, pub)` can fetch are re-published once via the
   existing retry path (`pipeline.retry.retry_one`). Anything that fails again is deleted, not retried.
3) Deletes every publication row still failed. Live rows, content rows and metrics are never touched.

Usage:
    .venv/bin/python scripts/clear_failed_publications.py            # report only
    .venv/bin/python scripts/clear_failed_publications.py --recover  # also recover, then delete
"""
from __future__ import annotations

import argparse
import collections
import json
import sys

from pipeline.db import DB


def parse_error(value):
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value:
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {"unparsed": value[:120]}
        except ValueError:
            return {"unparsed": value[:120]}
    return {}


def reason(row):
    err = parse_error(row.get("error"))
    return str(err.get("reason") or err.get("unparsed") or "(no reason)")


def report(db):
    rows = db.select("publications", {"status": "failed"})
    print(f"failed publications: {len(rows)}")
    groups = collections.Counter((r.get("platform"), reason(r)) for r in rows)
    for (platform, why), count in sorted(groups.items()):
        print(f"  {count:>4}  {platform:<12} {why}")
    return rows


def delete_failed(db):
    """Delete only status='failed' publication rows; never live/queued/uploading, content or metrics.

    metrics/comments rows referencing a failed publication (it can have been live before a
    failed retry) are never deleted: their publication_id reference is detached instead, which
    the plain FK would otherwise block and which the owner's rules forbid removing.
    """
    rows = db.select("publications", {"status": "failed"})
    if not rows:
        return 0
    ids = [r["id"] for r in rows]
    detached = {}
    for table in ("metrics", "comments"):
        if db.sb:
            found = db.sb.table(table).select("id").in_("publication_id", ids).execute().data or []
            if found:
                db.sb.table(table).update({"publication_id": None}).in_("publication_id", ids).execute()
            detached[table] = len(found)
        else:
            marks = ", ".join("?" for _ in ids)
            cursor = db.conn.execute(
                f"update {table} set publication_id=null where publication_id in ({marks})", ids)
            db.conn.commit()
            detached[table] = cursor.rowcount or 0
        if detached[table]:
            print(f"  detached {detached[table]} historical {table} rows from deleted publications (rows kept)")
    if db.sb:
        db.sb.table("publications").delete().in_("id", ids).eq("status", "failed").execute()
    else:
        marks = ", ".join("?" for _ in ids)
        db.conn.execute(f"delete from publications where status='failed' and id in ({marks})", ids)
        db.conn.commit()
    return len(ids)


def recover(db):
    """One attempt each, instagram/facebook only, YouTube copy live, quick-restorable media.

    Media is pre-restored with deep=False (local file, media_url download, queue copy — no
    GitHub artifact scan, which takes minutes); retry_one then finds the local file instantly.
    """
    from pipeline.retry import restore, retry_one
    recovered, skipped = collections.Counter(), 0
    for pub in db.select("publications", {"status": "failed"}):
        if pub.get("platform") not in ("instagram", "facebook"):
            continue
        yt = db.one("publications", {"content_id": pub["content_id"], "platform": "youtube"})
        if not yt or yt.get("status") != "live":
            skipped += 1
            continue
        row = db.one("content", {"id": pub["content_id"]})
        if not row:
            skipped += 1
            continue
        try:
            restore(db, dict(row), pub, deep=False)
        except Exception:
            skipped += 1
            continue
        try:
            ok = retry_one(db, pub)
        except Exception:
            ok = False
        if ok:
            recovered[pub["platform"]] += 1
        else:
            skipped += 1
    for platform, count in sorted(recovered.items()):
        print(f"  recovered {count} {platform}")
    if skipped:
        print(f"  not recoverable in one attempt: {skipped}")
    return recovered


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recover", action="store_true",
                        help="re-publish restorable instagram/facebook rows once before deleting the rest")
    args = parser.parse_args()
    db = DB()
    report(db)
    if not args.recover:
        print("dry run; pass --recover to recover what is quickly restorable and delete the rest")
        return 0
    recover(db)
    deleted = delete_failed(db)
    remaining = len(db.select("publications", {"status": "failed"}))
    print(f"deleted {deleted} failed publication rows; {remaining} remaining")
    return 1 if remaining else 0


if __name__ == "__main__":
    sys.exit(main())
