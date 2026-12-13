"""Monetization progress snapshot: subscribers/followers, YouTube watch hours and Shorts views per channel.

Runs at the end of every sync (6 h). Stores ONE settings row, `monetization_stats`, read by the dashboard's
/monetization page (thresholds live in dashboard/src/lib/monetization-rules.ts). No migration.

Cost per channel: YouTube channels.list (1 unit) + two Analytics API queries (separate quota), one Instagram
call, one Facebook call. Any failure keeps that platform's previous numbers and records the error; it never
fails sync.

    python -m pipeline.monetization [--channel KEY] [--print]
"""
from __future__ import annotations

import argparse
import json
import logging
from datetime import date, datetime, timedelta, timezone

import requests

from .common import Channel

log = logging.getLogger("monetization")

SETTING = "monetization_stats"
HISTORY_DAYS = 120
GRAPH = "https://graph.facebook.com/v21.0"
IG = "https://graph.instagram.com/v21.0"


def _now() -> datetime:
    return datetime.now(timezone.utc)


# --- YouTube -----------------------------------------------------------------------------------------------

def _analytics_rows(res: dict) -> list[dict]:
    cols = [c["name"] for c in res.get("columnHeaders", [])]
    return [dict(zip(cols, r)) for r in res.get("rows", []) or []]


def youtube_numbers(yt, yta, today: date) -> dict:
    """subscribers (channels.list), long-form watch hours in 365 days and Shorts views in 90 days (Analytics,
    split by creatorContentType), plus 28-day rates for the ETA. Analytics lags 2-3 days."""
    out: dict = {}
    res = yt.channels().list(part="statistics", mine=True).execute()
    items = res.get("items") or []
    if not items:
        raise RuntimeError("token has no channel")
    st = items[0].get("statistics", {})
    out["channel_id"] = items[0].get("id", "")
    out["subscribers"] = None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0))
    out["total_views"] = int(st.get("viewCount", 0))
    out["videos"] = int(st.get("videoCount", 0))

    def by_type(days: int) -> dict[str, dict]:
        r = yta.reports().query(ids="channel==MINE", startDate=(today - timedelta(days=days)).isoformat(),
                                endDate=today.isoformat(), metrics="views,estimatedMinutesWatched",
                                dimensions="creatorContentType").execute()
        return {str(row["creatorContentType"]).upper(): row for row in _analytics_rows(r)}  # API returns "shorts", "videoOnDemand"

    try:
        year, d90, d28 = by_type(365), by_type(90), by_type(28)

        def long_hours(t):  # YPP counts public watch hours on long videos (not Shorts)
            return round(sum(float(v.get("estimatedMinutesWatched") or 0) for k, v in t.items() if k != "SHORTS") / 60, 1)

        def shorts_views(t):
            return int((t.get("SHORTS") or {}).get("views") or 0)

        out.update(watch_hours_365d=long_hours(year), watch_hours_28d=long_hours(d28),
                   shorts_views_90d=shorts_views(d90), shorts_views_28d=shorts_views(d28))
    except Exception as e:
        out["analytics_error"] = str(e)[:200]
    try:
        r = yta.reports().query(ids="channel==MINE", startDate=(today - timedelta(days=28)).isoformat(),
                                endDate=today.isoformat(), metrics="subscribersGained,subscribersLost").execute()
        rows = _analytics_rows(r)
        if rows:
            out["subscribers_net_28d"] = int(rows[0].get("subscribersGained") or 0) - int(rows[0].get("subscribersLost") or 0)
    except Exception as e:
        out.setdefault("analytics_error", str(e)[:200])
    return out


def public_uploads_90d(db, key: str, now: datetime) -> int | None:
    """Live YouTube publications of this channel published in the last 90 days (YPP lower tier asks for 3)."""
    try:
        ids = {c["id"] for c in db.select("content", {"channel": key}, cols="id")}
        since = (now - timedelta(days=90)).isoformat()
        return sum(1 for p in db.select("publications", {"platform": "youtube", "status": "live"},
                                        cols="content_id,published_at,privacy")
                   if p.get("content_id") in ids and (p.get("published_at") or "") >= since
                   and (p.get("privacy") or "public") == "public")
    except Exception as e:
        log.warning("public upload count failed for %s: %s", key, e)
        return None


# --- Meta --------------------------------------------------------------------------------------------------

def _get(http, url, **params) -> dict:
    r = http.get(url, params=params, timeout=20)
    body = r.json() if r.content else {}
    if r.status_code != 200 or "error" in body:
        msg = (body.get("error") or {}).get("message") if isinstance(body, dict) else ""
        raise RuntimeError((msg or f"HTTP {r.status_code}")[:160])
    return body


def instagram_numbers(token: str, http=requests) -> dict:
    me = _get(http, f"{IG}/me", fields="followers_count,media_count,username", access_token=token)
    return {"followers": int(me.get("followers_count") or 0), "posts": int(me.get("media_count") or 0),
            "username": me.get("username", "")}


def facebook_numbers(token: str, page_id: str, http=requests) -> dict:
    p = _get(http, f"{GRAPH}/{page_id}", fields="followers_count,fan_count,name", access_token=token)
    return {"followers": int(p.get("followers_count") or p.get("fan_count") or 0), "name": p.get("name", "")}


# --- snapshot ----------------------------------------------------------------------------------------------

def _ig_token(db, channel) -> str | None:
    try:
        tok = db.setting(f"ig_token_{channel.key}")
    except Exception:
        tok = None
    return tok or channel.env("IG_ACCESS_TOKEN")


def channel_snapshot(db, channel, prev: dict, *, now: datetime, http=requests, yt_clients=None) -> dict:
    """Fresh numbers per platform. A platform that fails keeps its previous numbers plus `error`."""
    at = now.isoformat(timespec="seconds")
    snap: dict = {}

    def keep(platform, err):
        old = dict(prev.get(platform) or {})
        old["error"] = str(err)[:200]
        old["error_at"] = at
        snap[platform] = old

    # YouTube
    try:
        if yt_clients is None:
            from .publish import youtube
            youtube.use_channel(channel)
            if not youtube.configured():
                raise RuntimeError("no YouTube login")
            if youtube.auth_failed(channel):
                raise RuntimeError("YouTube login expired")
            yt_clients = (youtube.yt(), youtube.yt_analytics())
        nums = youtube_numbers(*yt_clients, now.date())
        nums["public_uploads_90d"] = public_uploads_90d(db, channel.key, now)
        snap["youtube"] = {**nums, "at": at}
    except Exception as e:
        keep("youtube", e)
    # Instagram
    tok = _ig_token(db, channel)
    try:
        from .publish import meta
        if meta.ig_paused(channel.key):  # setting instagram_paused: no Instagram request, keep the last numbers
            raise RuntimeError("Instagram is paused")
        if not tok:
            raise RuntimeError("no Instagram token")
        snap["instagram"] = {**instagram_numbers(tok, http), "at": at}
    except Exception as e:
        keep("instagram", e)
    # Facebook
    fb_tok, page = channel.env("META_ACCESS_TOKEN"), channel.env("META_PAGE_ID")
    try:
        if not (fb_tok and page):
            raise RuntimeError("no Facebook Page token")
        snap["facebook"] = {**facebook_numbers(fb_tok, page, http), "at": at}
    except Exception as e:
        keep("facebook", e)
    return snap


def history_point(snap: dict, day: str) -> dict:
    yt, ig, fb = snap.get("youtube") or {}, snap.get("instagram") or {}, snap.get("facebook") or {}
    point = {"d": day, "yt_subs": yt.get("subscribers"), "yt_hours": yt.get("watch_hours_365d"),
             "yt_shorts90": yt.get("shorts_views_90d"), "ig": ig.get("followers"), "fb": fb.get("followers")}
    # A failed platform's carried-over number is not a new measurement (successful snapshots carry no `error`).
    for platform, k in (("youtube", "yt_subs"), ("youtube", "yt_hours"), ("youtube", "yt_shorts90"),
                        ("instagram", "ig"), ("facebook", "fb")):
        if "error" in (snap.get(platform) or {}):
            point[k] = None
    return {k: v for k, v in point.items() if v is not None}


def merge_history(history: list[dict], point: dict, today: date) -> list[dict]:
    """One point per UTC day (the latest run of the day wins), kept for HISTORY_DAYS."""
    cutoff = (today - timedelta(days=HISTORY_DAYS)).isoformat()
    rest = [h for h in history if h.get("d") != point["d"] and h.get("d", "") >= cutoff]
    if len(point) > 1:
        rest.append(point)
    return sorted(rest, key=lambda h: h["d"])


def update(db, keys: list[str], *, now: datetime | None = None, http=requests, channel_factory=Channel) -> dict:
    now = now or _now()
    state = db.setting(SETTING) or {}
    channels = dict(state.get("channels") or {})
    history = dict(state.get("history") or {})
    for key in keys:
        try:
            channel = channel_factory(key)
            snap = channel_snapshot(db, channel, channels.get(key) or {}, now=now, http=http)
        except Exception as e:  # a broken channel.json must not stop the others
            log.warning("monetization snapshot failed for %s: %s", key, e)
            continue
        channels[key] = snap
        history[key] = merge_history(history.get(key) or [], history_point(snap, now.date().isoformat()), now.date())
        errs = {p: v["error"] for p, v in snap.items() if v.get("error")}
        log.info("monetization[%s]: yt=%s ig=%s fb=%s%s", key, (snap.get("youtube") or {}).get("subscribers"),
                 (snap.get("instagram") or {}).get("followers"), (snap.get("facebook") or {}).get("followers"),
                 f" errors={errs}" if errs else "")
    state = {"updated_at": now.isoformat(timespec="seconds"), "channels": channels, "history": history}
    db.set_setting(SETTING, state)
    return state


def main(argv=None) -> int:
    from .db import DB
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--channel", choices=Channel.keys())
    ap.add_argument("--print", action="store_true", help="print the stored snapshot")
    args = ap.parse_args(argv)
    state = update(DB(), [args.channel] if args.channel else Channel.keys())
    if args.print:
        print(json.dumps(state["channels"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
