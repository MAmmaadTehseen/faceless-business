"""Full end-to-end restore check for one hello Short against the real artifact,
using the FIXED retry.restore. Read-only for the DB; downloads the artifact zip to
OUT_DIR (local disk only). Proves the recovery path now works before telling the
owner to run it."""
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402
from pipeline.retry import restore  # noqa: E402

d = DB()
row = d.one("content", {"id": "tentongues-2026-12-01-hello-short-02"})
pub = d.one("publications", {"content_id": "tentongues-2026-12-01-hello-short-02", "platform": "youtube"})
print("row found:", bool(row), "| pub found:", bool(pub))
try:
    restored = restore(d, row, pub, deep=True)
    print("RESTORED:", restored.get("file_path"))
    import pathlib
    p = pathlib.Path(restored["file_path"])
    print("exists:", p.is_file(), "size:", p.stat().st_size if p.is_file() else 0)
except FileNotFoundError as e:
    print("NOT RECOVERABLE:", str(e)[:400])
