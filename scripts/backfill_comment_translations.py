"""One-off: English translations for existing comments and our replies (owner 2026-12-06).

Runs on LunaRoute (free model): LLM_PROVIDER=lunaroute is forced for this process. Writes setting
`comment_translations` through engage.save_translations; English texts get nothing. Comments whose id already has
an entry are skipped. `--dry-run` prints without writing.

    PYTHONPATH=. .venv/bin/python scripts/backfill_comment_translations.py [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os

os.environ["LLM_PROVIDER"] = "lunaroute"

from dotenv import load_dotenv  # noqa: E402

load_dotenv(".env", override=False)
os.environ["LLM_PROVIDER"] = "lunaroute"

from pipeline import engage  # noqa: E402
from pipeline.common import Claude, log  # noqa: E402
from pipeline.db import DB  # noqa: E402

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["items"], "properties": {"items": {
    "type": "array", "items": {"type": "object", "additionalProperties": False,
                               "required": ["id", "comment_en", "reply_en"],
                               "properties": {"id": {"type": "integer"}, "comment_en": {"type": "string"},
                                              "reply_en": {"type": "string"}}}}}}
BATCH = 40


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    db = DB()
    done = db.setting(engage.TRANSLATIONS_KEY, {}) or {}
    rows = [r for r in db.select("comments") if str(r["id"]) not in done and (r.get("text") or "").strip()]
    claude = Claude(db)
    total = 0
    for i in range(0, len(rows), BATCH):
        part = rows[i:i + BATCH]
        items = [{"id": r["id"], "comment": r["text"][:800],
                  "reply": (r.get("reply_text") or r.get("draft_reply") or "")[:500]} for r in part]
        prompt = ("Translate each comment and reply to English for an inbox. Return comment_en / reply_en; use an "
                  "EMPTY string when that text is already English or empty. Keep the meaning and tone, no notes.\n"
                  + json.dumps(items, ensure_ascii=False))
        res, _ = claude.run("engage", prompt, schema=SCHEMA, max_tokens=6000, thinking={"type": "disabled"})
        out = {it["id"]: {"comment_en": it["comment_en"], "reply_en": it["reply_en"]} for it in res["items"]
               if it["id"] in {r["id"] for r in part}}
        orig = {r["id"]: {"comment_en": r["text"], "reply_en": r.get("reply_text") or r.get("draft_reply")} for r in part}
        found = {k: {f: (None if engage._norm(v[f]) in ("", engage._norm(orig[k][f])) else v[f]) for f in v}
                 for k, v in out.items()}
        found = {k: v for k, v in found.items() if any(v.values())}
        total += len(found)
        for k, v in found.items():
            log.info("%s: %s | %s", k, v["comment_en"], v["reply_en"])
        if not args.dry_run:
            engage.save_translations(db, found)
    log.info("backfill: %d of %d comments needed a translation%s", total, len(rows), " (dry run)" if args.dry_run else "")


if __name__ == "__main__":
    main()
