"""resume_schedule.py restores videos parked by pause_schedule.py (owner decision 2026-12-02).

No network, no quota: YouTube and the store are mocked; the DB is the in-memory fixture.
"""
from datetime import datetime, timedelta, timezone

import pytest

from pipeline.common import Channel
from tests.test_schedule import MemoryDB

NOW = datetime(2026, 12, 2, 12, tzinfo=timezone.utc)
PARKED = "2099-01-01T00:00:00+00:00"


class PauseDB(MemoryDB):
    """MemoryDB plus the settings pause/resume rely on."""

    def __init__(self):
        super().__init__()
        self.settings = {}

    def setting(self, key, default=None):
        return self.settings.get(key, default)

    def set_setting(self, key, value):
        self.settings[key] = value


def _seed_parked(db, channel, originals):
    """One long + two child Shorts, all parked at 2099, with saved original slots."""
    db.tables["content"].append({"id": "L", "channel": channel.key, "kind": "long"})
    db.upsert("publications", {"content_id": "L", "platform": "youtube", "status": "live",
              "platform_id": "vL", "privacy": "private", "publish_at": PARKED}, "content_id,platform")
    for i, cid in enumerate(("S1", "S2")):
        db.tables["content"].append({"id": cid, "channel": channel.key, "kind": "short", "parent_id": "L"})
        db.upsert("publications", {"content_id": cid, "platform": "youtube", "status": "live",
                  "platform_id": f"v{i + 1}", "privacy": "private", "publish_at": PARKED},
                  "content_id,platform")
    # a public video: must never be touched
    db.tables["content"].append({"id": "P", "channel": channel.key, "kind": "short"})
    db.upsert("publications", {"content_id": "P", "platform": "youtube", "status": "live",
              "platform_id": "vP", "privacy": "public", "publish_at": PARKED}, "content_id,platform")
    db.set_setting("paused_publish_at", {"vL": originals[0], "v1": originals[1], "v2": originals[2]})
    return db


@pytest.fixture
def yt_mock(monkeypatch):
    import scripts.resume_schedule as rs
    calls = []

    class V:
        def list(self, part, id):
            privacy = "public" if id == "vP" else "private"
            return type("E", (), {"execute": lambda s: {"items": [{"status": {"privacyStatus": privacy}}]}})()

        def update(self, part, body):
            calls.append(body)
            return type("E", (), {"execute": lambda s: {}})()

    monkeypatch.setattr(rs.youtube, "yt", lambda: type("Y", (), {"videos": lambda s: V()})())
    monkeypatch.setattr(rs.youtube, "use_channel", lambda c: None)
    monkeypatch.setattr(rs, "reserve", lambda db, units: True)
    return calls


def test_parked_lists_only_parked_rows_with_saved_slots():
    import scripts.resume_schedule as rs
    db, channel = PauseDB(), Channel("tradewinds")
    originals = ["2026-12-10T11:00:00+00:00", "2026-12-11T15:00:00+00:00", "2026-12-12T15:00:00+00:00"]
    _seed_parked(db, channel, originals)
    rows = rs.parked(db, {})
    assert [p["platform_id"] for p, _ in rows] == ["vL", "v1", "v2"]  # earliest original first, public excluded
    assert rows[0][1] == originals[0]


def test_apply_slots_restores_original_publishat_and_db(yt_mock):
    import scripts.resume_schedule as rs
    db, channel = PauseDB(), Channel("tradewinds")
    originals = ["2026-12-10T11:00:00+00:00", "2026-12-11T15:00:00+00:00", "2026-12-12T15:00:00+00:00"]
    _seed_parked(db, channel, originals)
    slots = [datetime.fromisoformat(o) for o in originals]
    rows = rs.parked(db, {})
    updates = [(p, slot) for (p, _), slot in zip(rows, slots)]
    done = rs._apply_slots(db, channel, updates)
    assert done == 3
    assert {b["id"] for b in yt_mock} == {"vL", "v1", "v2"}
    assert all(b["status"]["publishAt"].endswith("Z") and b["status"]["privacyStatus"] == "private" for b in yt_mock)
    assert all(b["status"]["embeddable"] and b["status"]["publicStatsViewable"] for b in yt_mock)
    assert db.one("publications", {"platform_id": "vL"})["publish_at"] == originals[0]


@pytest.fixture
def no_quota(monkeypatch):
    import scripts.resume_schedule as rs
    monkeypatch.setattr(rs, "reserve", lambda db, units: False)


def test_apply_slots_stops_on_quota_exhaustion(yt_mock, no_quota):
    import scripts.resume_schedule as rs
    db, channel = PauseDB(), Channel("tradewinds")
    originals = ["2026-12-10T11:00:00+00:00", "2026-12-11T15:00:00+00:00", "2026-12-12T15:00:00+00:00"]
    _seed_parked(db, channel, originals)
    rows = rs.parked(db, {})
    updates = [(p, datetime.fromisoformat(o)) for p, o in rows]
    assert rs._apply_slots(db, channel, updates) == 0
    assert yt_mock == []


def test_apply_slots_skips_public_without_api_write(yt_mock):
    import scripts.resume_schedule as rs
    db, channel = PauseDB(), Channel("tradewinds")
    originals = ["2026-12-10T11:00:00+00:00", "2026-12-11T15:00:00+00:00", "2026-12-12T15:00:00+00:00"]
    _seed_parked(db, channel, originals)
    p = db.one("publications", {"platform_id": "vP"})
    done = rs._apply_slots(db, channel, [(p, datetime(2026, 12, 20, 11, tzinfo=timezone.utc))])
    assert done == 1  # DB row updated; no update call for an already-public video
    assert yt_mock == []
    assert db.one("publications", {"platform_id": "vP"})["publish_at"] == "2026-12-20T11:00:00+00:00"


def test_update_youtube_failure_reason_is_reported(yt_mock, monkeypatch):
    import scripts.resume_schedule as rs
    db, channel = PauseDB(), Channel("tradewinds")

    class Boom(Exception):
        pass

    def raise_always(part, body):
        raise Boom("x")

    class V:
        def list(self, part, id):
            return type("E", (), {"execute": lambda s: {"items": [{"status": {"privacyStatus": "private"}}]}})()

        def update(self, part, body):
            raise Boom("x")

    monkeypatch.setattr(rs.youtube, "yt", lambda: type("Y", (), {"videos": lambda s: V()})())
    outcome = rs._update_youtube(db, channel, "vL", datetime(2026, 12, 20, 11, tzinfo=timezone.utc))
    assert outcome.startswith("failed")


def test_restore_slots_gives_stale_slots_the_next_calendar_slot():
    """A slot that went stale while parked must not be restored as a past publishAt."""
    import scripts.resume_schedule as rs
    db, channel = PauseDB(), Channel("tradewinds")
    # vL's original slot is in the future; the two Shorts' original slots went stale.
    originals = ["2027-01-10T11:00:00+00:00", "2026-11-11T15:00:00+00:00", "2026-11-12T15:00:00+00:00"]
    _seed_parked(db, channel, originals)
    group = rs.parked(db, {})
    updates = rs.restore_slots(db, channel, group, now=NOW)
    by = {p["platform_id"]: slot for p, slot in updates}
    assert by["vL"] == datetime.fromisoformat(originals[0])  # future slot restored verbatim
    for vid in ("v1", "v2"):
        assert by[vid] > NOW + timedelta(hours=1)  # stale slots moved to the next free slot
    # children keep distinct slots on the parent's day or after (calendar order)
    assert by["v1"] != by["v2"]

