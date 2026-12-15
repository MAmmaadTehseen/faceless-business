"""lab/explain/claims.py: two explain channels never make the same topic within a few days.

Golive run 49347473392 (2026-12-15): How It Works and Where It All Began both picked the ballpoint pen and drew the same
3D scene. YouTube's 2026 inauthentic-content rule wants channels to stay distinct, so every explain run claims its topic
in setting `lab_topic_claims` ([{channel, topic, at}], last CLAIM_DAYS days) and skips a topic another channel claimed.
Stdlib only; without Supabase env (tests, golive samples) every call is a quiet no-op.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import urllib.parse
import urllib.request

KEY = "lab_topic_claims"
CLAIM_DAYS = 3
STOP = {"what", "when", "where", "which", "while", "with", "from", "that", "this", "your", "their", "into", "than", "they",
        "them", "began", "begin", "works", "work", "made", "make", "really", "real", "reason", "behind", "inside", "first",
        "story", "invented", "invention", "history", "explained", "does", "about", "over", "under", "after", "before",
        "billion", "million", "thousand", "hundred", "how", "why", "the", "and", "for", "its", "who", "was", "are", "one",
        "two", "you", "can", "big", "tiny", "small", "huge", "new", "old", "out", "all", "way", "day", "year", "years"}


def _env():
    return os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_SERVICE_KEY", "")


def _req(method: str, path: str, body=None):
    url, key = _env()
    h = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json",
         "Prefer": "resolution=merge-duplicates"}
    r = urllib.request.Request(url + path, data=None if body is None else json.dumps(body).encode(), method=method, headers=h)
    with urllib.request.urlopen(r, timeout=15) as resp:
        return json.loads(resp.read() or b"null")


def _load() -> list[dict]:
    if not all(_env()):
        return []
    try:
        rows = _req("GET", "/rest/v1/settings?select=value&key=eq." + urllib.parse.quote(KEY)) or []
        v = rows[0]["value"] if rows else []
        v = json.loads(v) if isinstance(v, str) else v
        return v if isinstance(v, list) else []
    except Exception as e:   # a settings hiccup never stops a Short
        print(f"topic claims: read skipped ({type(e).__name__})", file=sys.stderr, flush=True)
        return []


def _fresh(items: list[dict], now: dt.datetime) -> list[dict]:
    cut = now - dt.timedelta(days=CLAIM_DAYS)
    out = []
    for i in items:
        try:
            if dt.datetime.fromisoformat(i["at"]) >= cut:
                out.append(i)
        except (KeyError, ValueError, TypeError):
            continue
    return out


def words(topic: str) -> set[str]:
    """Content words (>= 3 letters, simple plural folded)."""
    out = set()
    for w in re.findall(r"[a-z]{3,}", (topic or "").lower()):
        if w in STOP:
            continue
        out.add(w[:-1] if w.endswith("s") and not w.endswith("ss") else w)
    return out


def clash(topic: str, others: list[str]) -> str | None:
    """Another channel's claimed topic about the same subject: 2+ shared content words, or 1 when either is that short."""
    a = words(topic)
    for o in others:
        b = words(o)
        shared = a & b
        if len(shared) >= 2 or (shared and min(len(a), len(b)) <= 2):
            return o
    return None


def others(channel: str, now: dt.datetime | None = None) -> list[str]:
    now = now or dt.datetime.now(dt.timezone.utc)
    return [str(i.get("topic", "")) for i in _fresh(_load(), now) if i.get("channel") != channel]


def claim(channel: str, topic: str, now: dt.datetime | None = None) -> None:
    if not all(_env()):
        return
    now = now or dt.datetime.now(dt.timezone.utc)
    try:
        items = _fresh(_load(), now)
        if any(i.get("channel") == channel and i.get("topic") == topic[:120] for i in items):
            return   # a seed retried in the same run is claimed once
        items.append({"channel": channel, "topic": topic[:120], "at": now.isoformat()})
        _req("POST", "/rest/v1/settings?on_conflict=key", {"key": KEY, "value": items[-200:]})
    except Exception as e:
        print(f"topic claims: write skipped ({type(e).__name__})", file=sys.stderr, flush=True)
