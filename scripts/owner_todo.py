"""Owner to-dos in Jarvis: things only Ammaad can do (verify a phone, approve samples, check the server).

They show in the Jarvis app (Inbox, with a Done button) and under every 30-minute update and 2-hour
summary until he taps Done or replies "done <n>" on WhatsApp. Any session or workflow may add one.

    python scripts/owner_todo.py add --key verify-worldinnumbers --text "Phone-verify World in Numbers" \
        [--channel worldinnumbers] [--url https://www.youtube.com/verify] [--repeat daily|weekly]
    python scripts/owner_todo.py done --key verify-worldinnumbers     # the Faceless side saw it fixed
    python scripts/owner_todo.py reopen --key verify-worldinnumbers   # it broke again
    python scripts/owner_todo.py list                                 # what was sent from here (local record)
    python scripts/owner_todo.py seed                                 # the items known on 2026-12-07

--repeat daily|weekly makes a chore: after he ticks it off it comes back at his midnight (Karachi) or
on Monday. Stop a chore for good with `done` from here is NOT enough (it comes back): re-add it without
--repeat and then send `done`.

Use the same --key for the same job: sending it again only updates the text, so nothing is duplicated,
and a done item stays done. Keys: letters, digits and . _ : - (max 120). Text: one short plain sentence.
Always pass --url when there is a page to act on (the samples, the settings page): the owner taps it
straight from WhatsApp or the Jarvis app.
Jarvis holds the done/open truth; `list` shows this side's record (setting owner_todos), which only
knows about done marks sent from here. Needs JARVIS_WEBHOOK_URL/SECRET; the record needs the Supabase env
and is skipped without it.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.publish import jarvis  # noqa: E402

RECORD_KEY = "owner_todos"
KEY = re.compile(r"^[A-Za-z0-9._:-]{1,120}$")

SEED = [
    {"key": "daily-pin-comments", "repeat": "daily", "url": "https://studio.youtube.com/",
     "text": "Pin and heart one good comment on each channel's newest Short (YouTube app)."},
    {"key": "daily-reel-story", "repeat": "daily", "url": "https://www.instagram.com/",
     "text": "Share today's best Reel to your Instagram and Facebook Story."},
    {"key": "weekly-studio-reach", "repeat": "weekly", "url": "https://studio.youtube.com/",
     "text": "Read YouTube Studio Reach (impressions, click rate) for each channel and send the numbers to Claude."},
    {"key": "verify-worldinnumbers", "channel": "worldinnumbers", "url": "https://www.youtube.com/verify",
     "text": "Phone-verify World in Numbers on YouTube (switch to the channel first)."},
    {"key": "verify-whereitallbegan", "channel": "whereitallbegan", "url": "https://www.youtube.com/verify",
     "text": "Phone-verify Where It All Began on YouTube (switch to the channel first)."},
]


def _db():
    try:
        from pipeline.db import DB
        return DB()
    except Exception:
        return None


def record(db, key: str, status: str, text: str | None = None, now: datetime | None = None,
           repeat: str | None = None) -> None:
    """Best effort: what this side sent, so other sessions can see it. Never blocks the send."""
    if db is None:
        return
    try:
        items = db.setting(RECORD_KEY, None) or {}
        item = items.get(key) or {}
        if text:
            item["text"] = text
        item["status"] = status
        if repeat:
            item["repeat"] = repeat
        item.setdefault("added_at", (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"))
        item["updated_at"] = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
        items[key] = item
        db.set_setting(RECORD_KEY, items)
    except Exception:
        pass


def send(action: str, key: str, text: str | None = None, channel: str | None = None, url: str | None = None,
         db=None, post=jarvis.todo, repeat: str | None = None) -> int | None:
    if not KEY.match(key):
        raise SystemExit(f"bad key {key!r}: use letters, digits and . _ : - (max 120)")
    if action == "add" and not text:
        raise SystemExit("add needs --text")
    if url and not url.startswith("https://"):
        raise SystemExit("--url must be https")
    if repeat not in (None, "daily", "weekly"):
        raise SystemExit("--repeat must be daily or weekly")
    status = post(key, text, action, channel, url, repeat)
    if status == 202:
        record(db, key, {"add": "open", "done": "done", "reopen": "open"}[action], text, repeat=repeat)
    return status


def main(argv=None, post=jarvis.todo, db_factory=_db) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("add", "done", "reopen"):
        p = sub.add_parser(name)
        p.add_argument("--key", required=True)
        if name == "add":
            p.add_argument("--text", required=True)
            p.add_argument("--channel")
            p.add_argument("--url")
            p.add_argument("--repeat", choices=["daily", "weekly"])
    sub.add_parser("list")
    sub.add_parser("seed")
    a = ap.parse_args(argv)
    db = db_factory()
    if a.cmd == "list":
        items = (db.setting(RECORD_KEY, None) if db else None) or {}
        if not items:
            print("nothing recorded (or no Supabase env)")
        for key, item in sorted(items.items(), key=lambda kv: kv[1].get("added_at", "")):
            every = f" ({item['repeat']})" if item.get("repeat") else ""
            print(f"{item.get('status', '?'):5} {key}: {item.get('text', '')}{every}")
        return 0
    if a.cmd == "seed":
        bad = 0
        for item in SEED:
            status = send("add", item["key"], item["text"], item.get("channel"), item.get("url"), db=db, post=post,
                          repeat=item.get("repeat"))
            print(f"{item['key']}: {status}")
            bad += status != 202
        return 1 if bad else 0
    status = send(a.cmd, a.key, getattr(a, "text", None), getattr(a, "channel", None), getattr(a, "url", None), db=db, post=post,
                  repeat=getattr(a, "repeat", None))
    print(f"{a.cmd} {a.key}: {status}")
    return 0 if status == 202 else 1


if __name__ == "__main__":
    raise SystemExit(main())
