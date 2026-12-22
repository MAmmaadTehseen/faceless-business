"""Tell the dashboard and the hub that their data changed, without rendering anything.

    python -m pipeline.site_cache dashboard     # after a full sync
    python -m pipeline.site_cache hub           # articles published/edited since the last call

Both sites run on Vercel's free plan (4 h of CPU per 30 days for everything). The only calls this
repo may make to them on a schedule are these POST /api/revalidate calls: they mark cached data as
stale and return; the next real visitor loads the new data. Never add a call that renders a page
(the old /api/warm did, and Vercel paused the account on 2026-12-12). See "Vercel CPU rules" in AGENTS.md.

- Dashboard: after every full sync; from the 5-minute stats job only when a number changed and at
  least 60 minutes after the previous call (`dashboard_changed`). That call clears only the cached
  numbers unless a post was added or changed state since the previous call.
- Hub: one call per batch of articles that were saved, edited, or whose future `published_at` has
  just passed (`flush_hub`). The 5-minute stats job runs it too, so a scheduled article appears on
  time and a failed call is retried. Nothing to send = no call.

Needs CACHE_TOKEN (same value as each site's CACHE_TOKEN). Without it every function is a no-op.
Failures are logged and never raised: a site being down must not fail a sync.
"""
from __future__ import annotations

import argparse
import os
from datetime import datetime, timedelta, timezone

import requests

from .common import log

DASHBOARD_STATE = "dashboard_revalidate_state"   # {"at": iso, "dirty": bool}
HUB_STATE = "hub_revalidate_state"               # {"until": iso, "sent": [keys sent inside the overlap]}
DASHBOARD_MIN_GAP = timedelta(minutes=60)   # each call makes the next visit reload its data (~2 s of CPU)
HUB_LOOKBACK = timedelta(days=3)                 # after a long outage older changes wait for the daily expiry
HUB_OVERLAP = timedelta(minutes=2)               # clock differences between the runner and the database
HUB_MAX = 100                                    # the endpoint refuses more per call


def _base(env: str, default: str) -> str:
    return (os.environ.get(env) or default).rstrip("/")


def _post(base: str, body: dict | None = None) -> bool:
    token = os.environ.get("CACHE_TOKEN")
    if not token:
        return False
    try:
        resp = requests.post(f"{base}/api/revalidate", json=body or {}, timeout=15,
                             headers={"Authorization": f"Bearer {token}"}, allow_redirects=False)
        if resp.status_code == 200:
            return True
        log.warning("revalidate %s: HTTP %s", base, resp.status_code)
    except Exception as e:  # never the response body or headers: they could echo the token
        log.warning("revalidate %s failed: %s", base, type(e).__name__)
    return False


def _when(value) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def dashboard(db=None, now: datetime | None = None) -> bool:
    """After a full sync: one call, always."""
    ok = _post(_base("DASHBOARD_URL", "https://faceless.ammaad.online"))
    if ok and db is not None:
        db.set_setting(DASHBOARD_STATE, {"at": (now or datetime.now(timezone.utc)).isoformat(), "dirty": False})
    return ok


def dashboard_changed(db, changed: bool, now: datetime | None = None) -> bool:
    """From the 5-minute stats job. Calls the dashboard only when numbers changed (now or since the
    last call) and the last call is at least 60 minutes old. Returns True when a call was made."""
    if not os.environ.get("CACHE_TOKEN"):
        return False
    now = now or datetime.now(timezone.utc)
    state = db.setting(DASHBOARD_STATE, None)
    state = dict(state) if isinstance(state, dict) else {}
    dirty = bool(changed or state.get("dirty"))
    if not dirty:
        return False
    last = _when(state.get("at"))
    if last and now - last < DASHBOARD_MIN_GAP:
        if not state.get("dirty"):   # remember it for the first run after the hour
            db.set_setting(DASHBOARD_STATE, {**state, "dirty": True})
        return False
    # Saved before the call: a site that is down is tried again in an hour, not every 5.
    db.set_setting(DASHBOARD_STATE, {"at": now.isoformat(), "dirty": False})
    return _post(_base("DASHBOARD_URL", "https://faceless.ammaad.online"), {"scope": _scope(db, last)})


def _scope(db, last: datetime | None) -> str:
    """"metrics" when only numbers changed since the last call: the dashboard then keeps its big cached
    content reads (about a third of the CPU of a full reload). "all" when a post was added or changed
    state, or when that cannot be told."""
    if last is None:
        return "all"
    try:
        moved = db.select("publications", gte={"status_changed_at": last.isoformat()}, limit=1, cols="id")
        return "all" if moved else "metrics"
    except Exception:
        return "all"


def due_articles(rows: list[dict], since: datetime, now: datetime) -> list[dict]:
    """Articles the hub must refresh: edited since `since`, or whose publish time passed since then."""
    out = []
    for r in rows:
        published, updated = _when(r.get("published_at")), _when(r.get("updated_at"))
        if not r.get("slug") or not published or published > now:
            continue   # unpublished or still in the future: the hub does not show it yet
        if published > since or (updated and updated > since):
            out.append({"slug": r["slug"], "channel": r.get("channel")})
    return out


def flush_hub(db, now: datetime | None = None) -> int:
    """One call for every article saved, edited or come due since the last successful call.
    Returns how many articles were sent (0 = no call made)."""
    if not os.environ.get("CACHE_TOKEN"):
        return 0
    now = now or datetime.now(timezone.utc)
    state = db.setting(HUB_STATE, None)
    state = dict(state) if isinstance(state, dict) else {}
    marker = _when(state.get("until"))
    if marker is None:   # first run: start from here, everything older expires by itself within a day
        db.set_setting(HUB_STATE, {"until": now.isoformat(), "sent": []})
        return 0
    since = max(marker, now - HUB_LOOKBACK) - HUB_OVERLAP
    cols = "slug,channel,published_at,updated_at"
    seen: dict[str, dict] = {}
    for field in ("updated_at", "published_at"):
        for r in db.select("articles", gte={field: since.isoformat()}, lte={field: now.isoformat()}, cols=cols):
            seen[r.get("slug") or ""] = r
    # The window overlaps the previous one by two minutes; `sent` keeps what already went out in it.
    key = lambda r: f"{r.get('slug')}|{r.get('updated_at')}|{r.get('published_at')}"   # noqa: E731
    already = set(state.get("sent") or [])
    rows = [r for r in seen.values() if key(r) not in already]
    due_slugs = {a["slug"] for a in due_articles(rows, since, now)}
    due_rows = [r for r in rows if r.get("slug") in due_slugs][:HUB_MAX]
    if not due_rows:
        return 0
    body = {"articles": [{"slug": r["slug"], "channel": r.get("channel")} for r in due_rows]}
    if not _post(_base("HUB_URL", "https://hub.ammaad.online"), body):
        return 0   # state stays: the next run sends them again
    keep = [k for k in already if k.split("|")[0] in seen] + [key(r) for r in due_rows]
    db.set_setting(HUB_STATE, {"until": now.isoformat(), "sent": keep[-300:]})
    log.info("hub revalidated: %d articles", len(due_rows))
    return len(due_rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("site", choices=["dashboard", "hub"])
    args = ap.parse_args()
    from .db import DB
    db = DB()
    if args.site == "dashboard":
        log.info("dashboard revalidated: %s", dashboard(db))
    else:
        log.info("hub articles sent: %d", flush_hub(db))


if __name__ == "__main__":
    main()
