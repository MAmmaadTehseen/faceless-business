#!/usr/bin/env python3
"""Nightly copy of every Supabase table to local disk (runs on the AWS server).

Reads SUPABASE_URL and SUPABASE_SERVICE_KEY from the environment (never .env), lists the
tables from the REST schema, and writes one gzip JSON-lines file per table under
<root>/<YYYY-MM-DD>/, plus manifest.json with row counts. Keeps the newest --keep days.
Standard library only. Exit 1 if any table failed, so the timer shows the failure.

    python3 db_backup.py --root /mnt/data/backups/db --keep 14
Restore one table: see docs/db-backup.md.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import shutil
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PAGE = 1000


def _get(url: str, key: str, extra: dict | None = None, tries: int = 4):
    headers = {"apikey": key, "Authorization": f"Bearer {key}", "Accept": "application/json"}
    headers.update(extra or {})
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120) as r:
                return json.loads(r.read() or b"null"), dict(r.headers)
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(5 * (i + 1))


def tables(base: str, key: str) -> dict[str, list[str]]:
    """Table name -> column names, from PostgREST's OpenAPI document (tables and views)."""
    spec, _ = _get(f"{base}/rest/v1/", key, {"Accept": "application/openapi+json"})
    out = {}
    for name, d in (spec.get("definitions") or {}).items():
        cols = list((d.get("properties") or {}).keys())
        if cols:
            out[name] = cols
    return out


def order_columns(cols: list[str]) -> str:
    """A stable order so paging never skips or repeats rows."""
    for pk in ("id", "key", "content_id", "day"):
        if pk in cols:
            rest = [c for c in cols if c != pk][:3]
            return ",".join([pk] + rest)
    return ",".join(cols[:4])


def dump(base: str, key: str, name: str, cols: list[str], path: Path) -> int:
    n, offset = 0, 0
    order = order_columns(cols)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        while True:
            q = urllib.parse.urlencode({"select": "*", "order": order, "limit": PAGE, "offset": offset})
            rows, _ = _get(f"{base}/rest/v1/{urllib.parse.quote(name)}?{q}", key)
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
            n += len(rows)
            if len(rows) < PAGE:
                return n
            offset += PAGE


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/mnt/data/backups/db")
    ap.add_argument("--keep", type=int, default=14)
    a = ap.parse_args()
    base, key = os.getenv("SUPABASE_URL", "").rstrip("/"), os.getenv("SUPABASE_SERVICE_KEY", "")
    if not base or not key:
        print("SUPABASE_URL / SUPABASE_SERVICE_KEY not set", file=sys.stderr)
        return 2
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    root = Path(a.root)
    work = root / f".{day}.part"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    manifest = {"started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "tables": {}, "failed": {}}
    for name, cols in sorted(tables(base, key).items()):
        try:
            manifest["tables"][name] = dump(base, key, name, cols, work / f"{name}.jsonl.gz")
        except Exception as e:  # noqa: BLE001 - one bad view must not lose the rest
            manifest["failed"][name] = str(e)[:200]
    manifest["finished_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (work / "manifest.json").write_text(json.dumps(manifest, indent=1))
    final = root / day
    shutil.rmtree(final, ignore_errors=True)
    work.rename(final)
    days = sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))
    for old in days[: max(0, len(days) - a.keep)]:
        shutil.rmtree(old, ignore_errors=True)
    rows = sum(manifest["tables"].values())
    print(f"backup {day}: {len(manifest['tables'])} tables, {rows} rows, {len(manifest['failed'])} failed")
    for name, err in manifest["failed"].items():
        print(f"  failed {name}: {err}")
    return 1 if manifest["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
