"""lab/kit/suggest.py: viewer topic ideas from comments (setting `topic_suggestions_<key>`, written by pipeline/engage.py).

new_topics(key) -> ["topic", ...]  (status "new" only, newest first; [] when SUPABASE_URL/SUPABASE_SERVICE_KEY are
missing or anything fails: suggestions are a preference, never a requirement)
mark_used(key, topic) -> bool      (read-modify-write of the settings row; only after a Short passed)
Suggestions never bypass anything: the caller still applies the channel brief, the used list and the fact checks.
"""
from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request

TIMEOUT = 15


def _cfg():
    url, key = os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_SERVICE_KEY", "")
    return (url, key) if url and key else None


def _req(method: str, path: str, body=None, extra: dict | None = None):
    url, key = _cfg()
    h = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json", **(extra or {})}
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(f"{url}/rest/v1/{path}", data=data, headers=h, method=method)
    with urllib.request.urlopen(r, timeout=TIMEOUT) as resp:
        raw = resp.read()
    return json.loads(raw) if raw else None


def _read(name: str) -> list[dict]:
    rows = _req("GET", "settings?select=value&key=eq." + urllib.parse.quote(name))
    v = rows[0]["value"] if rows else None
    if isinstance(v, str):   # tolerate a JSON string stored in the value column
        v = json.loads(v)
    return v if isinstance(v, list) else []


def setting(name: str, default=None):
    """One settings value (read-only), or `default` without Supabase env or on any error."""
    if not _cfg():
        return default
    try:
        rows = _req("GET", "settings?select=value&key=eq." + urllib.parse.quote(name))
    except Exception as e:
        print(f"setting {name}: skipped ({type(e).__name__})", flush=True)
        return default
    v = rows[0]["value"] if rows else None
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except ValueError:
            pass
    return default if v is None else v


def new_topics(channel: str, limit: int = 10) -> list[str]:
    if not _cfg():
        return []
    try:
        items = _read(f"topic_suggestions_{channel}")
    except Exception as e:   # never block a day on the suggestion box
        print(f"suggestions: skipped ({type(e).__name__})", flush=True)
        return []
    new = [i for i in reversed(items) if i.get("status") == "new" and i.get("topic")]
    # viewers' own ideas first, then search-trend ideas (platform "trends", written by scripts/lab_trends.py on main)
    new.sort(key=lambda i: i.get("platform") == "trends")
    out = [str(i.get("topic", "")).strip() for i in new]
    return out[:limit]


def mark_used(channel: str, topic: str) -> bool:
    """Mark every 'new' item whose topic equals `topic` (case-insensitive) as used. True when something changed."""
    if not _cfg():
        return False
    name = f"topic_suggestions_{channel}"
    try:
        items = _read(name)
        hit = False
        for i in items:
            if i.get("status") == "new" and str(i.get("topic", "")).strip().lower() == topic.strip().lower():
                i["status"] = "used"
                hit = True
        if hit:
            _req("PATCH", "settings?key=eq." + urllib.parse.quote(name), {"value": items}, {"Prefer": "return=minimal"})
        return hit
    except Exception as e:
        print(f"suggestions: could not mark used ({type(e).__name__})", flush=True)
        return False
