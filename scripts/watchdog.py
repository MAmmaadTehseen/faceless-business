"""Daily outside check (GitHub-only, see .github/workflows/watchdog.yml).

Problems -> printed, sent to Jarvis if reachable, and exit 1 so GitHub emails the owner.
  - home server down (HOME_STATE=down; 'unknown' is only a warning)
  - no live YouTube publication in the last 24 h across the daily-Shorts channels
  - a channel that posted in the last 14 days but nothing in the last 48 h
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

ACTIVE = ["tentongues", "escapevelocity", "worldinnumbers", "howitworksdrawn",
          "hiddenpowers", "whereitallbegan", "islamheritage", "aishift", "leomia", "pets"]


def live_since(sb, since: str) -> dict[str, int]:
    pubs = (sb.table("publications").select("content_id,published_at")
            .eq("platform", "youtube").eq("status", "live").gte("published_at", since).execute().data)
    counts = {k: 0 for k in ACTIVE}
    for p in pubs:
        key = next((k for k in ACTIVE if p["content_id"].startswith(k + "-")), None)
        if key:
            counts[key] += 1
    return counts


def jarvis(text: str, now: datetime) -> None:
    """Same signed 'alert' event as pipeline/publish/jarvis.py (copied: that package import is heavy)."""
    url, secret = os.getenv("JARVIS_WEBHOOK_URL"), os.getenv("JARVIS_WEBHOOK_SECRET")
    if not url or not secret:
        return
    try:
        import requests
        body = json.dumps({"type": "alert", "key": f"watchdog-{now:%Y%m%d}", "text": text[:300],
                           "url": "https://faceless.ammaad.online"}, separators=(",", ":")).encode()
        ts = str(int(time.time()))
        sig = hmac.new(secret.encode(), ts.encode() + b"." + body, hashlib.sha256).hexdigest()
        requests.post(url, data=body, timeout=(3, 10), headers={"Content-Type": "application/json",
                      "X-Faceless-Timestamp": ts, "X-Faceless-Signature": sig})
    except Exception as e:  # the failed GitHub run (email) is the real alert
        print(f"jarvis not reached: {type(e).__name__}")


def main() -> int:
    from supabase import create_client
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    now = datetime.now(timezone.utc)
    day = live_since(sb, (now - timedelta(hours=24)).isoformat())
    two = live_since(sb, (now - timedelta(hours=48)).isoformat())
    fortnight = live_since(sb, (now - timedelta(days=14)).isoformat())
    problems, notes = [], []
    home = os.getenv("HOME_STATE", "unknown")
    if home == "down":
        problems.append("Home server is not reachable (WhatsApp alerts and the backup scheduler are off).")
    elif home != "up":
        notes.append(f"Home server state: {home}.")
    if sum(day.values()) == 0:
        problems.append("No Short posted on YouTube in the last 24 hours on any channel.")
    # Only channels that were posting and stopped; a channel that never posted yet is setup, not an outage.
    quiet = [k for k, n in two.items() if n == 0 and fortnight[k] > 0]
    if quiet:
        problems.append("No Short for 48 hours on: " + ", ".join(quiet) + ".")
    print("posted last 24 h:", json.dumps(day))
    for n in notes:
        print("note:", n)
    if not problems:
        print("all good")
        return 0
    text = "Faceless watchdog:\n- " + "\n- ".join(problems)
    print(text)
    jarvis(text, now)
    return 1


if __name__ == "__main__":
    sys.exit(main())
