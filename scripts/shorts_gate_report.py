"""Read-only "first gate" report for the daily (lab) Shorts on YouTube (growth round 2026-12-17).

    PYTHONPATH=. .venv/bin/python scripts/shorts_gate_report.py [--since 2026-12-04] [--min-age-h 24] [--no-analytics]

Every winner so far stops at 900-2,000 views within ~16 h: YouTube's first test batch. A Short either gets that batch
(passes the first gate, >= GATE views) or stays at 2-300. This prints, per channel, how often the gate is passed, plus
the signal that predicts it best: "stayed" = engagedViews / views from YouTube Analytics (the share of feed plays
that were not swiped away straight off). Stayed >= 0.40 passed the gate 36 of 49 times; below 0.40, 8 of 60.
It also splits the pass rate by the gap since the channel's previous Short (see setting yt_min_gap_minutes).

Database: publications/metrics/content (read only). YouTube Analytics: one reports.query per channel (Analytics
quota only, no Data API units). Never writes.
"""
from __future__ import annotations

import argparse
import statistics as st
from collections import defaultdict
from datetime import datetime, timedelta, timezone

GATE = 800                 # views: the first test batch lands at 900-2,000; a missed gate stays under ~350
GAP_BANDS = ((0, 45, "<45 min"), (45, 120, "45-120 min"), (120, 10 ** 9, ">2 h"))


def _t(s):
    return datetime.fromisoformat(str(s).replace("Z", "+00:00")) if s else None


def gap_band(minutes: float | None) -> str:
    if minutes is None:
        return GAP_BANDS[-1][2]
    return next(label for lo, hi, label in GAP_BANDS if lo <= minutes < hi)


def summarise(shorts: list[dict], min_age_h: float = 24, now: datetime | None = None) -> dict:
    """shorts: [{channel, published_at (datetime), views, stayed (float|None)}]. Shorts younger than min_age_h are
    left out of the rates (their batch may still be running). Returns {channel: {...}, "_gap": {channel: {band: [n, passed]}}}
    (per channel: across channels the gap mostly tells one-a-day explain channels from Ten Tongues)."""
    now = now or datetime.now(timezone.utc)
    out: dict = {}
    gaps: dict = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    by_ch: dict = defaultdict(list)
    for s in shorts:
        by_ch[s["channel"]].append(s)
    for ch, rows in by_ch.items():
        rows.sort(key=lambda r: r["published_at"])
        prev = None
        done = []
        for r in rows:
            gap = (r["published_at"] - prev).total_seconds() / 60 if prev else None
            prev = r["published_at"]
            if (now - r["published_at"]).total_seconds() < min_age_h * 3600:
                continue
            done.append(r)
            g = gaps[ch][gap_band(gap)]
            g[0] += 1
            g[1] += r["views"] >= GATE
        if not done:
            continue
        stayed = [r["stayed"] for r in done if r.get("stayed") is not None]
        out[ch] = {"n": len(done), "passed": sum(r["views"] >= GATE for r in done),
                   "median_views": st.median(r["views"] for r in done), "max_views": max(r["views"] for r in done),
                   "median_stayed": round(st.median(stayed), 2) if stayed else None,
                   "pass_if_stayed_40": _rate([r for r in done if (r.get("stayed") or 0) >= 0.40]),
                   "pass_if_stayed_under_40": _rate([r for r in done if r.get("stayed") is not None and r["stayed"] < 0.40])}
    out["_gap"] = {ch: dict(v) for ch, v in gaps.items()}
    return out


def _rate(rows: list[dict]) -> str:
    return f"{sum(r['views'] >= GATE for r in rows)}/{len(rows)}" if rows else "-"


def stayed_by_video(channel_key: str, since: str) -> dict[str, float]:
    """{video id: engagedViews / views} from YouTube Analytics (lags 1-2 days; missing = not in the report yet)."""
    from pipeline.common import Channel
    from pipeline.publish import youtube
    youtube.use_channel(Channel(channel_key))
    rows = youtube.yt_analytics().reports().query(
        ids="channel==MINE", startDate=since, endDate=datetime.now(timezone.utc).date().isoformat(),
        metrics="views,engagedViews", dimensions="video", sort="-views", maxResults=200).execute().get("rows", [])
    return {r[0]: r[2] / r[1] for r in rows if r[1]}


def load(db, since: str, analytics: bool) -> list[dict]:
    pubs = db.select("publications", {"platform": "youtube", "status": "live"}, like={"content_id": "%-lab-%"},
                     gte={"published_at": since}, cols="id,content_id,platform_id,published_at,publish_at")
    content = {c["id"]: c for c in db.select("content", like={"id": "%-lab-%"}, gte={"created_at": since},
                                             cols="id,channel,title")}
    latest: dict = {}
    ids = [p["id"] for p in pubs]
    for i in range(0, len(ids), 50):
        for m in db.select("metrics", in_={"publication_id": ids[i:i + 50]}, gte={"captured_at": since},
                           cols="publication_id,captured_at,views"):
            k = m["publication_id"]
            if k not in latest or m["captured_at"] > latest[k]["captured_at"]:
                latest[k] = m
    stayed: dict = {}
    if analytics:
        for ch in sorted({c["channel"] for c in content.values()}):
            try:
                stayed.update(stayed_by_video(ch, since[:10]))
            except Exception as e:   # one channel's auth problem must not hide the others
                print(f"analytics skipped for {ch}: {type(e).__name__}")
    out = []
    for p in pubs:
        c = content.get(p["content_id"])
        live_at = _t(p.get("publish_at")) or _t(p.get("published_at"))
        if not c or not live_at or p["id"] not in latest:
            continue
        out.append({"channel": c["channel"], "title": c.get("title") or "", "published_at": live_at,
                    "views": latest[p["id"]].get("views") or 0, "stayed": stayed.get(p.get("platform_id"))})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since", default=(datetime.now(timezone.utc) - timedelta(days=21)).date().isoformat())
    ap.add_argument("--min-age-h", type=float, default=24)
    ap.add_argument("--no-analytics", action="store_true", help="skip the YouTube Analytics stayed ratio")
    a = ap.parse_args()
    from pipeline.db import DB
    rows = load(DB(), a.since, not a.no_analytics)
    s = summarise(rows, a.min_age_h)
    gap = s.pop("_gap")
    print(f"| channel | Shorts (>= {a.min_age_h:g} h old) | passed gate (>= {GATE}) | median views | max | median stayed "
          f"| pass if stayed >= 0.40 | pass if stayed < 0.40 |")
    print("|---|---|---|---|---|---|---|---|")
    for ch, v in sorted(s.items(), key=lambda kv: -kv[1]["passed"] / kv[1]["n"]):
        print(f"| {ch} | {v['n']} | {v['passed']} ({100 * v['passed'] / v['n']:.0f}%) | {v['median_views']:.0f} | "
              f"{v['max_views']} | {v['median_stayed']} | {v['pass_if_stayed_40']} | {v['pass_if_stayed_under_40']} |")
    print("\nGap since the channel's previous Short -> gate pass rate (channels with Shorts under 2 h apart):")
    for ch, bands in sorted(gap.items()):
        if sum(n for lbl, (n, _) in bands.items() if lbl != GAP_BANDS[-1][2]) == 0:
            continue
        cells = [f"{label} {bands.get(label, [0, 0])[1]}/{bands.get(label, [0, 0])[0]}" for _, _, label in GAP_BANDS]
        print(f"  {ch}: " + ", ".join(cells))


if __name__ == "__main__":
    main()
