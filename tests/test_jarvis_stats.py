"""Numbers for Jarvis's timed updates: same maths as the dashboard, nothing lost or counted twice."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from pipeline import jarvis_stats as js
from pipeline.db import DB

NOW = datetime(2026, 12, 14, 10, 7, tzinfo=timezone.utc)  # 15:07 in Karachi


def ago(minutes):
    return (NOW - timedelta(minutes=minutes)).isoformat()


def pub(db, cid, platform="youtube", status="live", published=600, changed=600):
    if not db.one("content", {"id": cid}):
        db.insert("content", {"id": cid, "channel": cid.split("-")[0], "kind": "short", "topic": "t", "title": f"Title {cid}", "status": "published"})
    return db.insert("publications", {"content_id": cid, "platform": platform, "platform_id": f"{cid}-{platform}", "status": status,
                                      "published_at": ago(published), "status_changed_at": ago(changed)})["id"]


def snap(db, pid, minutes, views, likes=0):
    db.insert("metrics", {"publication_id": pid, "captured_at": ago(minutes), "views": views, "likes": likes, "comments": 9})


@pytest.fixture
def db():
    db = DB()
    a = pub(db, "tentongues-2026-12-13-lab-cat")
    snap(db, a, 300, 100, 1); snap(db, a, 60, 150, 2); snap(db, a, 5, 180, 5)
    b = pub(db, "tentongues-2026-12-14-lab-dog", "instagram", published=10)      # new: all its views count
    snap(db, b, 5, 40)
    c = pub(db, "escapevelocity-2026-12-13-lab-moon", "facebook")                # unchanged in the window
    snap(db, c, 90, 500)
    old = pub(db, "futurework-2026-11-01-old-style")                             # old style stays hidden
    snap(db, old, 300, 10); snap(db, old, 5, 9999)
    pub(db, "hiddenpowers-2026-12-14-lab-owl", status="failed", changed=12)
    db.insert("comments", {"publication_id": a, "platform": "youtube", "platform_comment_id": "c1", "text": "hi", "fetched_at": ago(8)})
    db.insert("costs", {"at": ago(20), "usd": 0.25, "step": "lab_x"})
    db.insert("costs", {"at": ago(60 * 24 * 3), "usd": 1.0, "step": "lab_x"})
    return db


def test_gain_matches_the_dashboard_rules(db):
    start = NOW - timedelta(minutes=30)
    r = js.build(js.load(db, start, NOW), start, NOW)
    assert r["audience"] == {"views": 70, "likes": 3, "comments": 1,
                             "groups": [{"key": "tentongues", "views": 70, "likes": 3, "comments": 1}]}
    assert (r["uploads"]["live"], r["uploads"]["failed"]) == (1, 1)
    assert [t["views"] for t in r["top"]] == [40, 30]
    two = NOW - timedelta(hours=2)
    rows = js.load(db, two, NOW)
    assert js.build(rows, two, NOW, "youtube")["audience"]["views"] == 80       # 180 now, 100 two hours ago
    assert js.build(rows, two, NOW, "facebook")["audience"]["views"] == 500     # first snapshot inside the window


def test_windows_follow_each_other_without_gap_or_overlap():
    assert js.short_window(NOW, {}) == (NOW - timedelta(minutes=30), NOW)
    assert js.short_window(NOW, {"short_to": ago(47)}) == (NOW - timedelta(minutes=47), NOW)
    assert js.short_window(NOW, {"short_to": ago(5)}) is None                   # a second run right after
    assert js.short_window(NOW, {"short_to": ago(600)}) == (NOW - timedelta(hours=2), NOW)


@pytest.mark.parametrize("utc,hours", [("10:35", 2), ("10:07", None), ("11:05", 2), ("19:05", 2), ("20:35", None),
                                       ("02:35", 8), ("03:05", 8), ("03:35", 8), ("04:35", 2)])
def test_summary_is_sent_around_even_karachi_hours(utc, hours):
    h, m = map(int, utc.split(":"))
    assert js.summary_hours(NOW.replace(hour=h, minute=m), {}) == hours


def test_run_sends_saves_and_keeps_the_window_when_jarvis_is_down(db, monkeypatch):
    sent = []
    answer = {"status": None}
    monkeypatch.setattr(js.jarvis, "post", lambda payload, timeout=None: (sent.append(payload), answer["status"])[1])
    assert js.run(db, NOW) == 1
    assert not (db.setting(js.STATE_KEY) or {}).get("short_to")
    answer["status"] = 202
    later = NOW + timedelta(minutes=28)                                         # 15:35: short + summary
    sent.clear()
    assert js.run(db, later) == 0
    assert [(p["hours"], p.get("platform")) for p in sent] == [(0.5, None), (2, "youtube"), (2, "facebook"), (2, "instagram"), (2, None)]
    overall = sent[-1]["report"]
    assert overall["top"][0]["title"].startswith("Title ")
    assert overall["spend"]["usd"] == 0.25 and overall["snapshot"]["monthSpendUsd"] == 1.25
    assert all(len(json.dumps(p, separators=(",", ":"))) < 4096 for p in sent)
    sent.clear()
    assert js.run(db, later + timedelta(minutes=2)) == 0 and sent == []


def test_overnight_moves_the_window_without_sending(db, monkeypatch):
    monkeypatch.setattr(js.jarvis, "post", lambda *a, **k: pytest.fail("asleep"))
    night = NOW.replace(hour=22)                                                # 03:07 in Karachi
    assert js.run(db, night) == 0
    assert db.setting(js.STATE_KEY)["short_to"] == night.isoformat()


def test_reports_stay_half_hourly_when_the_job_runs_every_5_minutes():
    def sent_at(skip=()):
        state, out = {"short_to": NOW.replace(hour=9, minute=35).isoformat()}, []
        for i in range(0, 180, 5):
            t = NOW.replace(hour=10, minute=0) + timedelta(minutes=i, seconds=30)
            if i not in skip and js.on_beat(t, state) and js.short_window(t, state):
                state["short_to"] = t.isoformat()
                out.append(i)
        return out
    assert sent_at() == [5, 35, 65, 95, 125, 155]
    assert sent_at(skip=(35,)) == [5, 40, 65, 95, 125, 155]        # one missed run: 5 minutes late
    assert sent_at(skip=(35, 40, 45)) == [5, 50, 70, 95, 125, 155]  # outage: reports as soon as it is back
