"""Count pending banked words bundles (inventory check)."""
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.common import Channel  # noqa: E402
from pipeline.db import DB  # noqa: E402

d = DB()
ch = Channel("tentongues")
rows = d.select("content", match={"channel": "tentongues"}, limit=1000)
banked = [r for r in rows if r.get("status") == "banked" and r.get("kind") == "long"]
print("banked tentongues long rows:", len(banked))
pending_ids = set()
for r in banked:
    notes = r.get("qa_notes")
    if isinstance(notes, str):
        import json
        try:
            notes = json.loads(notes)
        except Exception:
            notes = {}
    meta = (notes or {}).get("stockpile") if isinstance(notes, dict) else None
    if meta and not meta.get("released"):
        pending_ids.add(r["id"])
print("unreleased banked episodes:", len(pending_ids))
