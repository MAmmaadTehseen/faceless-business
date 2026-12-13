"""lab/kit/lessons.py: what made this channel's recent Shorts fail, fed back into its prompts (owner 2026-12-13:
"if a short fails we self-improve").

Lessons are written by scripts/lab_retry.py (main repo) after every failed slot into setting `lab_lessons_<key>`:
[{"text": "...", "count": n, "last": iso}, ...]. This module only reads them.

prompt(key) -> "" or a short block for the topic / facts / beats prompts. Never blocks a run: any error -> "".
Lessons only TELL the model what went wrong before; every check and the judge stay exactly as strict.
"""
from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request

MAX_LINES = 8


def _read(name: str):
    url, key = os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_SERVICE_KEY", "")
    if not (url and key):
        return None
    r = urllib.request.Request(f"{url}/rest/v1/settings?select=value&key=eq." + urllib.parse.quote(name),
                               headers={"apikey": key, "Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(r, timeout=15) as resp:
        rows = json.loads(resp.read() or b"[]")
    v = rows[0]["value"] if rows else None
    return json.loads(v) if isinstance(v, str) else v


def lines(key: str) -> list[str]:
    try:
        items = _read(f"lab_lessons_{key}") or []
    except Exception as e:   # lessons are a hint, never a requirement
        print(f"lessons: skipped ({type(e).__name__})", flush=True)
        return []
    items = [i for i in items if isinstance(i, dict) and i.get("text")]
    items.sort(key=lambda i: (int(i.get("count") or 1), str(i.get("last") or "")), reverse=True)
    return [str(i["text"])[:220] for i in items[:MAX_LINES]]


def prompt(key: str) -> str:
    got = lines(key)
    if not got:
        return ""
    return ("\n\nRecent Shorts on this channel FAILED the checks for these reasons (most frequent first). Avoid every one "
            "of them this time:\n" + "\n".join(f"- {x}" for x in got))
