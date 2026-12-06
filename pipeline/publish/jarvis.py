"""Best-effort, bounded upload alerts. Never send scripts, errors or credentials."""
import hashlib
import hmac
import json
import os
import time
import requests


def post(payload: dict, timeout=(1, 2)) -> int | None:
    """Sign and send one event; returns the HTTP status, or None when unset/unreachable. Never raises."""
    url = os.getenv("JARVIS_WEBHOOK_URL")
    secret = os.getenv("JARVIS_WEBHOOK_SECRET")
    if not url or not secret:
        return None
    try:
        body = json.dumps(payload, separators=(",", ":")).encode()
        timestamp = str(int(time.time()))
        signature = hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
        resp = requests.post(url, data=body, headers={"Content-Type": "application/json",
            "X-Faceless-Timestamp": timestamp, "X-Faceless-Signature": signature}, timeout=timeout)
        return resp.status_code
    except Exception:
        # No response/error logging: third-party errors can include credentials.
        return None


def notify(publication, channel):
    if publication.get("status") not in ("live", "failed"):
        return
    try:
        payload = {k: publication[k] for k in ("id", "content_id", "platform", "status")}
    except Exception:
        return
    payload["channel"] = channel
    post(payload)


def alert(key: str, text: str, channel: str | None = None, url: str | None = None) -> int | None:
    """A 'the owner needs to act' alert. Jarvis keeps one per key for 30 days, so put the
    period in the key (e.g. the date) to allow a later reminder. Text is plain, no secrets."""
    payload = {"type": "alert", "key": key[:120], "text": text[:300]}
    if channel:
        payload["channel"] = channel
    if url:
        payload["url"] = url
    return post(payload, timeout=(3, 10))


def record(db, row, on="content_id,platform"):
    try:
        previous = db.one("publications", {"content_id": row["content_id"], "platform": row["platform"]})
    except Exception:
        previous = None  # Alert bookkeeping must never prevent the core write.
    row = {k: v for k, v in row.items() if k != "status_changed_at"}
    result = db.upsert("publications", row, on=on)
    if not previous or previous.get("status") != row.get("status"):
        try:
            publication = db.one("publications", {"content_id": row["content_id"], "platform": row["platform"]})
            content = db.one("content", {"id": row["content_id"]})
            if publication and content:
                notify(publication, content["channel"])
        except Exception:
            pass
    return result


def update(db, match, fields):
    """Preserve conditional update guards for queue drains and owner retries."""
    try:
        previous = db.one("publications", match)
    except Exception:
        # Preserve the original conditional write even if optional alert lookup fails.
        return db.update("publications", match, {k: v for k, v in fields.items() if k != "status_changed_at"})
    if not previous:
        return
    changed = "status" in fields and previous.get("status") != fields["status"]
    fields = {k: v for k, v in fields.items() if k != "status_changed_at"}
    result = db.update("publications", match, fields)
    if changed:
        try:
            publication = db.one("publications", {"id": previous["id"]})
            if publication and publication.get("status") == fields["status"]:
                content = db.one("content", {"id": publication["content_id"]})
                if content:
                    notify(publication, content["channel"])
        except Exception:
            pass
    return result


def report(key: str, title: str, text: str) -> int | None:
    """A finished report Jarvis delivers as is (normal priority, waking hours). Deduped by key."""
    return post({"type": "report", "key": key[:120], "title": title[:80], "text": text[:1500]}, timeout=(3, 10))


def todo(key: str, text: str | None = None, action: str = "add", channel: str | None = None,
         url: str | None = None, repeat: str | None = None) -> int | None:
    """An owner to-do in the Jarvis app: listed under every 30-minute update until he marks it done.
    One item per stable key (re-adding updates the text, never reopens a done one). Key: letters,
    digits and . _ : - only. action: add | done | reopen. repeat: daily | weekly (comes back after the
    owner's midnight / Monday once ticked off). Plain text, no secrets."""
    payload: dict = {"type": "todo", "action": action, "key": key[:120]}
    if text:
        payload["text"] = text[:200]
    if channel:
        payload["channel"] = channel
    if url:
        payload["url"] = url
    if repeat:
        payload["repeat"] = repeat
    return post(payload, timeout=(3, 10))
