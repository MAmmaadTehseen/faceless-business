"""Read-only scoreboard for the new-style (lab) Shorts: views at 3/10/24 h per platform plus
Instagram average watch time (the best early retention signal; YouTube Analytics lags 1-2 days).

  PYTHONPATH=. .venv/bin/python scripts/shorts_scoreboard.py [--since 2026-12-04] [--no-ig]

Views at N hours = the last 6-hourly sync snapshot taken at or before N hours after publishing
(sync runs every 6 h, so "3 h" is often empty and "10 h" means 6-10 h). Never writes.
Growth sprint 1 finding (2026-12-06): Ten Tongues Reels with >= 45% average watch broke out to ~1.5K.
"""
from __future__ import annotations

import argparse
import statistics as st
from collections import defaultdict
from datetime import datetime

from pipeline.common import Channel
from pipeline.db import DB


def _t(s):
    return datetime.fromisoformat(str(s).replace("Z", "+00:00")) if s else None


def _page(q):
    out, off = [], 0
    while True:
        rows = q().range(off, off + 999).execute().data or []
        out += rows
        if len(rows) < 1000:
            return out
        off += 1000


def _chunks(xs, n=100):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def ig_watch(channel: str, media_id: str) -> dict:
    from pipeline.publish import meta
    meta.use_channel(Channel(channel))
    # Through the guard: refused while the account is paused or locked (setting instagram_paused / ig_locked_<key>).
    r = meta._ig_call("get", f"{meta.IG}/{media_id}/insights", params={
        "metric": "views,reach,ig_reels_avg_watch_time,shares,likes,saved", "access_token": meta._ig_tok()}).json()
    if r.get("error"):
        raise RuntimeError("instagram insights: " + str(r["error"].get("message", ""))[:120])
    return {x["name"]: x["values"][0]["value"] for x in r.get("data", [])}


def safe_error(e: Exception) -> str:
    """Our own guard/Graph messages in full; anything else by type only (requests errors carry the token in the URL)."""
    return f"{type(e).__name__}: {e}"[:160] if isinstance(e, RuntimeError) else type(e).__name__


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--since", default="2026-12-04")
    ap.add_argument("--no-ig", action="store_true", help="skip Instagram insights calls")
    a = ap.parse_args()
    db = DB()
    content = _page(lambda: db.sb.table("content").select("id,channel,title,duration_sec,created_at")
                    .like("id", "%-lab-%").gte("created_at", a.since).order("id"))
    ids = {c["id"]: c for c in content}
    pubs = []
    for ch in _chunks(list(ids)):
        pubs += db.sb.table("publications").select("id,content_id,platform,platform_id,published_at,publish_at") \
            .in_("content_id", ch).execute().data
    mets = defaultdict(list)
    for ch in _chunks([p["id"] for p in pubs]):
        for m in _page(lambda: db.sb.table("metrics").select("publication_id,captured_at,views")
                       .in_("publication_id", ch).order("id")):
            mets[m["publication_id"]].append(m)
    per = defaultdict(dict)
    for p in pubs:
        t0 = _t(p["published_at"] or p["publish_at"])
        ms = sorted(mets[p["id"]], key=lambda m: m["captured_at"])
        at = {}
        for h in (3, 10, 24):
            v = [m["views"] for m in ms if t0 and (_t(m["captured_at"]) - t0).total_seconds() <= h * 3600]
            at[h] = v[-1] if v else None
        at["now"] = ms[-1]["views"] if ms else None
        at["t0"] = t0
        if p["platform"] == "instagram" and p["platform_id"] and not a.no_ig:
            try:
                at["ig"] = ig_watch(ids[p["content_id"]]["channel"], p["platform_id"])
            except Exception as e:  # insights can be unavailable for a fresh or locked account
                at["ig"] = {"error": safe_error(e)}
        per[p["content_id"]][p["platform"]] = at
    errs = defaultdict(int)
    for cid, plats in per.items():
        e = (plats.get("instagram", {}).get("ig") or {}).get("error")
        if e:
            errs[(ids[cid]["channel"], e)] += 1
    rows = []
    for cid, plats in per.items():
        c = ids[cid]
        yt, ig = plats.get("youtube", {}), plats.get("instagram", {})
        dur = c.get("duration_sec")
        w = (ig.get("ig") or {}).get("ig_reels_avg_watch_time")
        rows.append((c["channel"], cid.split("-lab-")[-1][:26], (yt.get("t0") or ig.get("t0")),
                     yt.get(10), yt.get(24), yt.get("now"), ig.get(10), ig.get(24), ig.get("now"),
                     round(w / 1000, 1) if w else None, dur))
    rows.sort(key=lambda r: (r[0], str(r[2])))
    print("channel | short | posted UTC | YT 10h | YT 24h | YT now | IG 10h | IG 24h | IG now | IG avg watch s | dur s")
    for r in rows:
        print(" | ".join("-" if x is None else (x.strftime("%m-%d %H:%M") if isinstance(x, datetime) else str(x)) for x in r))
    print("\nper channel: median combined views now, median IG avg watch s, Shorts")
    by = defaultdict(list)
    for r in rows:
        by[r[0]].append(r)
    for ch, rs in sorted(by.items()):
        tot = [(r[5] or 0) + (r[8] or 0) for r in rs]
        ws = [r[9] for r in rs if r[9]]
        print(f"{ch}: {st.median(tot):.0f} views, watch {st.median(ws) if ws else '-'} s, n={len(rs)}")
    for (ch, e), n in sorted(errs.items()):
        print(f"instagram not read: {ch} x{n}: {e}")


if __name__ == "__main__":
    main()
