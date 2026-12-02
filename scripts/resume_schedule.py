"""Put paused YouTube videos back on the schedule (counterpart to pause_schedule.py).

Owner decision 2026-12-02 paused every scheduled upload; this restores them when the owner is
ready. Videos keep their original slots unless --compress re-slots them under the current
calendar (videos parked for weeks may have stale slots; --compress uses reschedule.plan, which
re-slots every future non-public row of the channel together so parked and never-parked rows
never collide).

Restores earliest-first, capped per run like pause_schedule (51 quota units each inside the
reserve); run it daily until 0 are left. Only videos whose DB row is parked (publish_at 2099)
and whose saved original slot exists are touched; public videos are never modified.

    PYTHONPATH=. .venv/bin/python scripts/resume_schedule.py [--compress] [--apply]
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone

from pipeline.common import Channel
from pipeline.db import DB
from pipeline.publish import reschedule, youtube
from pipeline.publish.quota import reserve

PARKED = "2099-01-01T00:00:00+00:00"


def content_channels(db: DB) -> dict[str, str]:
    """content id -> channel key, paged to dodge the database's statement timeout."""
    channel: dict[str, str] = {}
    client = getattr(db, "client", None) or db.sb
    while True:
        page = client.table("content").select("id,channel").order("id").range(len(channel), len(channel) + 999).execute().data
        channel.update({c["id"]: c["channel"] for c in page})
        if len(page) < 1000:
            break
    return channel


def parked(db: DB, channels: dict[str, str]):
    """[(publication, original slot)] for parked rows, earliest original slot first."""
    saved = db.setting("paused_publish_at", {}) or {}
    rows = [(p, saved[vid]) for p in db.select("publications", {"platform": "youtube", "status": "live"})
            if (vid := p.get("platform_id")) and (p.get("publish_at") or "") == PARKED and vid in saved]
    rows.sort(key=lambda po: (po[1], po[0]["content_id"]))
    return rows


def _update_youtube(db: DB, channel: Channel, video_id: str, slot: datetime) -> str:
    """Push one publishAt; returns 'ok' | 'skipped' | 'quota' | 'failed:<reason>'."""
    youtube.use_channel(channel)
    if not reserve(db, 51):
        return "quota"
    try:
        items = youtube.yt().videos().list(part="status", id=video_id).execute()["items"]
        if not items or items[0]["status"]["privacyStatus"] != "private":
            return "skipped"  # already public (or gone): only the DB row needs the slot
        status = items[0]["status"]
        status["privacyStatus"] = "private"
        status["publishAt"] = slot.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        # Same call, no extra units: keep the upload defaults that unblocked embeds and view counts.
        status.update(embeddable=True, publicStatsViewable=True)
        youtube.yt().videos().update(part="status", body={"id": video_id, "status": status}).execute()
        return "ok"
    except Exception as e:
        return "failed:" + str(youtube.error_details(e).get("reason"))


def _apply_slots(db: DB, channel: Channel, updates: list[tuple[dict, datetime]]) -> int:
    """[(publication, new slot)] earliest-first: push to YouTube, then the DB row."""
    done = 0
    for p, slot in updates:
        outcome = _update_youtube(db, channel, p["platform_id"], slot)
        if outcome == "quota":
            print("daily quota used up")
            break
        if outcome.startswith("failed"):
            if any(r in outcome for r in youtube.QUOTA_REASONS):
                print("daily quota used up")
                break
            print("failed", p["platform_id"], outcome[8:])
            continue
        db.update("publications", {"id": p["id"]}, {"publish_at": slot.isoformat()})
        done += 1
    return done


def restore_slots(db, channel, group, now=None):
    """[(publication, new slot)] for one channel's parked rows, in original-slot order.

    Original slots that went stale while parked (<= now + 1 h) take the next free calendar
    slot instead of a past publishAt, which would publish immediately. Slots are assigned
    through the same overlay as reschedule.plan, so a stale row never lands on a slot another
    restored row just took, and children follow their parent's restored slot.
    """
    from pipeline.publish import _next_slot
    now = now or datetime.now(timezone.utc)
    view = reschedule._Overlay(db, {})
    last_child: dict[str, datetime] = {}
    assigned: dict[str, datetime] = {}
    updates = []
    for p, original in group:
        content = db.one("content", {"id": p["content_id"]}) or {}
        slot = datetime.fromisoformat(original)
        if slot <= now + timedelta(hours=1):
            kind = "short" if content.get("kind") == "short" else "long"
            parent = content.get("parent_id")
            if kind == "short" and parent:
                slot = _next_slot(view, kind, channel, now=now, parent_slot=assigned.get(parent), after=last_child.get(parent), content_id=p["content_id"])
                last_child[parent] = slot
            else:
                slot = _next_slot(view, kind, channel, now=now, content_id=p["content_id"])
        view.overrides[p["id"]] = slot.isoformat()
        assigned[p["content_id"]] = slot
        updates.append((p, slot))
    return updates


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--compress", action="store_true",
                    help="re-slot under the current calendar instead of restoring the original slots")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    db = DB()
    channels = content_channels(db)
    rows = parked(db, channels)
    print(len(rows), "parked; earliest original slot", rows[0][1] if rows else None)
    if not a.apply or not rows:
        return
    groups: dict[str, list] = {}
    for p, original in rows:
        groups.setdefault(channels.get(p["content_id"]) or p["content_id"].split("-")[0], []).append((p, original))
    done = 0
    for key, group in groups.items():
        channel = Channel(key)
        if a.compress:
            # Compress mode moves the channel's whole future queue (parked + never-parked)
            # together; reschedule.apply reserves its own units per update, so nothing else is
            # needed here - the never-parked rows keep their slots only where the plan says so.
            for i in reschedule.plan(db, channel, include_parked=True):
                if i["new"] != i["old"]:
                    reschedule.apply(db, channel, [i], max_updates=None)
        else:
            updates = restore_slots(db, channel, group)
            done += _apply_slots(db, channel, updates)
    print("resumed", done, "left", len(rows) - done)


if __name__ == "__main__":
    main()
