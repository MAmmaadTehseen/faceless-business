"""Send the 30-minute and 2-hour numbers straight to Jarvis, without the dashboard.

    python -m pipeline.jarvis_stats [--print]     # --print: show the reports, send and save nothing

Jarvis used to read these from the dashboard's /api/jarvis/query and went silent when Vercel blocked
the account (2026-12-12). stats.yml now runs this after every refresh. It posts the same JSON shape
(dashboard/src/lib/jarvis-query.ts `aggregate`, by channel) to the signed webhook; Jarvis keeps the
timing, quiet hours and message layout.

- 0.5 h report: everything since the previous one, so a late run loses and repeats nothing.
- 2 h report (8 h for the 08:00 overnight summary), overall and per platform, only around the even
  Karachi hours when Jarvis sends it.
Reads stay small (Supabase egress): only posts with a snapshot inside the window can have gained
anything, so only those are loaded.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .common import log
from .db import DB
from .publish import jarvis

STATE_KEY = "jarvis_stats_state"
OWNER_TZ = ZoneInfo("Asia/Karachi")
PLATFORMS = ("youtube", "facebook", "instagram")
MIN_GAP = timedelta(minutes=20)   # two runs close together would overwrite numbers Jarvis has not sent yet
LATE = timedelta(minutes=40)
MAX_SHORT = timedelta(hours=2)    # older growth is in the 2-hour summary
SUMMARY_EVERY = timedelta(minutes=75)
MAX_BODY = 3900                   # Jarvis refuses webhook bodies over 4096 bytes
KEYS = ("views", "likes", "comments")
PUB_COLS = "id,content_id,platform,status,published_at,publish_at,status_changed_at"


def _time(value) -> datetime | None:
    if not value:
        return None
    at = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return at if at.tzinfo else at.replace(tzinfo=timezone.utc)


def _channel(content_id: str) -> str:
    return str(content_id).split("-")[0]


def _chunks(items: list, size: int = 200):
    return (items[i:i + size] for i in range(0, len(items), size))


def _count(db, table: str, column: str, values: list[str]) -> int:
    if db.sb:
        return db.sb.table(table).select("id", count="exact", head=True).in_(column, values).execute().count or 0
    return len(db.select(table, in_={column: values}, cols="id"))


def _baselines(db, ids: list[int], at: datetime) -> dict[int, dict]:
    """The last snapshot at or before `at`, per publication."""
    rows: list[dict] = []
    for chunk in _chunks(ids):
        if db.sb:
            rows += db.sb.rpc("metric_snapshots_at", {"p_ids": chunk, "p_times": [at.isoformat()]}).execute().data or []
        else:
            rows += db.select("metrics", in_={"publication_id": chunk}, lte={"captured_at": at.isoformat()})
    return _newest(rows)


def _newest(rows: list[dict]) -> dict[int, dict]:
    out: dict[int, dict] = {}
    for m in sorted(rows, key=lambda m: (_time(m["captured_at"]), m["id"])):
        out[m["publication_id"]] = m
    return out


def load(db, start: datetime, end: datetime) -> dict:
    """Every row the reports for this window need, all platforms."""
    a, b = start.isoformat(), end.isoformat()
    like = None if db.setting("dashboard_show_old", False) is True else {"content_id": "%-lab-%"}

    def pubs(**kw) -> list[dict]:
        return db.select("publications", cols=PUB_COLS, like=like, order="id", **kw)

    latest = _newest(db.select("metrics", cols="id,publication_id,captured_at,views,likes,comments", order="id",
                               gte={"captured_at": a}, lte={"captured_at": b}))
    comments = db.select("comments", cols="id,publication_id", order="id", gte={"fetched_at": a}, lte={"fetched_at": b})
    ids = sorted(set(latest) | {c["publication_id"] for c in comments if c.get("publication_id")})
    by_id = {p["id"]: p for chunk in _chunks(ids) for p in pubs(in_={"id": chunk})}
    live = [i for i in latest if i in by_id and by_id[i]["status"] == "live"]
    return {
        "pubs": by_id, "latest": {i: latest[i] for i in live}, "before": _baselines(db, live, start) if live else {},
        "comments": [by_id[c["publication_id"]] for c in comments if c.get("publication_id") in by_id],
        "uploaded": pubs(match={"status": "live"}, gte={"published_at": a}, lte={"published_at": b}),
        "failed": pubs(match={"status": "failed"}, gte={"status_changed_at": a}, lte={"status_changed_at": b}),
        "scheduled": [p for p in pubs(gte={"publish_at": a}, lte={"publish_at": b})
                      if p["status"] not in ("failed", "killed", "live")],
    }


def build(rows: dict, start: datetime, end: datetime, platform: str | None = None, top: int = 3) -> dict:
    """The dashboard query's answer for this window, grouped by channel."""
    def keep(p: dict) -> bool:
        return platform is None or p["platform"] == platform

    uploads: dict[str, dict] = {}
    for field in ("uploaded", "failed"):
        for p in filter(keep, rows[field]):
            g = uploads.setdefault(_channel(p["content_id"]), {"live": 0, "failed": 0})
            g["live" if field == "uploaded" else "failed"] += 1
    audience: dict[str, dict] = {}
    gained: list[tuple[int, dict]] = []
    for pid, now in rows["latest"].items():
        p = rows["pubs"][pid]
        if not keep(p):
            continue
        before = rows["before"].get(pid) or {}
        views, likes = (max(0, int(now.get(k) or 0) - int(before.get(k) or 0)) for k in ("views", "likes"))
        if not views and not likes:
            continue
        g = audience.setdefault(_channel(p["content_id"]), dict.fromkeys(KEYS, 0))
        g["views"] += views
        g["likes"] += likes
        if views:
            gained.append((views, p))
    # Platform counts include our own comments; the comments table only holds viewers'.
    for p in filter(keep, rows["comments"]):
        audience.setdefault(_channel(p["content_id"]), dict.fromkeys(KEYS, 0))["comments"] += 1
    gained.sort(key=lambda x: (-x[0], x[1]["id"]))
    return {
        "from": start.isoformat(), "to": end.isoformat(), "by": "channel",
        "uploads": {"live": sum(g["live"] for g in uploads.values()), "failed": sum(g["failed"] for g in uploads.values()),
                    "scheduled": sum(1 for p in rows["scheduled"] if keep(p)),
                    "groups": [{"key": k, **g} for k, g in sorted(uploads.items(), key=lambda x: (-x[1]["live"], x[0]))]},
        "audience": {**{k: sum(g[k] for g in audience.values()) for k in KEYS},
                     "groups": [{"key": k, **g} for k, g in sorted(audience.items(), key=lambda x: (-x[1]["views"], x[0]))]},
        "top": [{"contentId": p["content_id"], "channel": _channel(p["content_id"]), "title": None,
                 "platform": p["platform"], "views": v} for v, p in gained[:top]],
        "spend": {"usd": 0}, "snapshot": {"queued": 0, "pendingComments": 0, "runningJobs": 0, "monthSpendUsd": 0, "budgetUsd": 0},
    }


def add_details(db, report: dict, start: datetime, end: datetime) -> None:
    """Titles, spend and current counts: only the 2-hour summary prints them."""
    ids = [t["contentId"] for t in report["top"]]
    titles = {c["id"]: c.get("title") for c in db.select("content", in_={"id": ids}, cols="id,title")} if ids else {}
    for t in report["top"]:
        t["title"] = (titles.get(t["contentId"]) or "")[:80] or None

    def spent(since: datetime) -> float:
        rows = db.select("costs", cols="usd", order="id", gte={"at": since.isoformat()}, lte={"at": end.isoformat()})
        return round(sum(float(r.get("usd") or 0) for r in rows), 4)

    report["spend"] = {"usd": spent(start)}
    report["snapshot"] = {
        "queued": _count(db, "publications", "status", ["queued"]),
        "pendingComments": _count(db, "comments", "reply_status", ["new", "drafted"]),
        "runningJobs": _count(db, "runs", "status", ["running"]),
        "monthSpendUsd": spent(end.replace(day=1, hour=0, minute=0, second=0, microsecond=0)),
        "budgetUsd": float(db.setting("monthly_budget_usd", 100)),
    }


def short_window(now: datetime, state: dict) -> tuple[datetime, datetime] | None:
    last = _time(state.get("short_to"))
    if last is None or last > now:
        return now - timedelta(minutes=30), now
    if now - last < MIN_GAP:
        return None
    return max(last, now - MAX_SHORT), now


def summary_hours(now: datetime, state: dict) -> int | None:
    """8 before the 08:00 overnight summary, 2 before the other even hours, None when none is near."""
    local = now.astimezone(OWNER_TZ)
    if 1 <= local.hour <= 6 or (local.hour % 2 and local.minute < 15):
        return None
    last = _time(state.get("summary_to"))
    if last and timedelta(0) <= now - last < SUMMARY_EVERY:
        return None
    return 8 if local.hour in (7, 8) else 2


def send(hours: float, report: dict, platform: str | None = None) -> bool:
    payload = {"type": "stats", "hours": hours, "report": report, **({"platform": platform} if platform else {})}
    while len(json.dumps(payload, separators=(",", ":"))) > MAX_BODY and report["top"]:
        report["top"].pop()
    status = jarvis.post(payload, timeout=(3, 10))
    log.info("jarvis stats %sh %s: %s", hours, platform or "all", status)
    return status == 202


def run(db, now: datetime, dry: bool = False) -> int:
    """Returns how many reports Jarvis did not accept."""
    state = dict(db.setting(STATE_KEY, None) or {})
    failed = 0

    def deliver(hours, report, platform=None) -> bool:
        if dry:
            print(hours, platform or "all", json.dumps(report))
            return True
        return send(hours, report, platform)

    window = short_window(now, state)
    if window:
        asleep = 1 <= now.astimezone(OWNER_TZ).hour <= 7  # Jarvis is quiet; the overnight summary covers it
        if asleep or deliver(0.5, build(load(db, *window), *window, top=1)):
            state["short_to"] = now.isoformat()
        else:
            failed += 1
    hours = summary_hours(now, state)
    if hours:
        start = now - timedelta(hours=hours)
        rows = load(db, start, now)
        # Platforms first: Jarvis may build the summary as soon as the overall report is there.
        ok = [deliver(hours, build(rows, start, now, p, top=1), p) for p in PLATFORMS]
        overall = build(rows, start, now)
        add_details(db, overall, start, now)
        ok.append(deliver(hours, overall))
        if all(ok):
            state["summary_to"] = now.isoformat()
        failed += ok.count(False)
    if not dry:
        db.set_setting(STATE_KEY, state)
    return failed


def on_beat(now: datetime, state: dict) -> bool:
    """stats.yml runs every 5 minutes, but Jarvis sends at :00 and :30 and keeps only the newest report, so
    this reports once per half hour, at :05/:35 (:10/:40 if that run was missed), or late after an outage."""
    last = _time(state.get("short_to"))
    return 4 <= now.minute % 30 < 14 or last is None or last > now or now - last >= LATE


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--print", action="store_true", dest="dry", help="show the reports; send and save nothing")
    args = ap.parse_args(argv)
    db, now = DB(), datetime.now(timezone.utc)
    if not args.dry and not on_beat(now, dict(db.setting(STATE_KEY, None) or {})):
        return 0
    return 1 if run(db, now, dry=args.dry) else 0


if __name__ == "__main__":
    raise SystemExit(main())
