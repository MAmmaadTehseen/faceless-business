"""Deterministic UTC calendar regressions, without network or persistent state."""
from datetime import datetime, timedelta, timezone

import pytest

from pipeline.common import Channel
from pipeline.publish import _next_slot


class MemoryDB:
    sb = None

    def __init__(self):
        self.tables = {"content": [], "publications": []}

    def select(self, table, filters=None, order=None, **_kw):
        rows = [dict(r) for r in self.tables[table]
                if all(r.get(k) == v for k, v in (filters or {}).items())]
        return sorted(rows, key=lambda r: r[order]) if order else rows

    def one(self, table, filters):
        return next(iter(self.select(table, filters)), None)

    def update(self, table, filters, fields):
        for row in self.tables[table]:
            if all(row.get(k) == v for k, v in filters.items()):
                row.update(fields)

    def setting(self, key, default=None):
        return default

    def insert(self, table, row):
        if table == "publications" and self.one(table, {k: row[k] for k in ("content_id", "platform")}):
            raise RuntimeError("unique publication")
        self.tables[table].append({"id": str(len(self.tables[table])), **row})
        return self.tables[table][-1]

    def upsert(self, table, row, on):
        filters = {k: row[k] for k in on.split(',')}
        if self.one(table, filters):
            self.update(table, filters, row)
        else:
            self.tables[table].append({"id": str(len(self.tables[table])), **row})

    def occupy(self, channel, slot, kind="short", status="live"):
        cid = str(len(self.tables['content']))
        self.tables['content'].append({"id": cid, "channel": channel.key, "kind": kind})
        self.upsert("publications", {"content_id": cid, "platform": "youtube",
                    "status": status, "publish_at": slot.isoformat()}, "content_id,platform")


NOW = datetime(2026, 10, 30, tzinfo=timezone.utc)  # Friday
CHANNELS = [("futurework", 30, 6, 13, 3), ("tradewinds", 31, 11, 15, 3),
            ("escapevelocity", 1, 16, 18, 1)]


def legacy(channel):
    """The original one-Short-per-day calendar (channel.json now enables same-day Shorts)."""
    channel.cfg = {**channel.cfg, 'shorts_same_day': False}
    return channel


@pytest.mark.parametrize('key,day,hour,short_hour,gap', CHANNELS)
def test_channel_calendar(key, day, hour, short_hour, gap):
    db, channel = MemoryDB(), legacy(Channel(key))
    expected = datetime(2026, 11 if day == 1 else 10, day, hour, tzinfo=timezone.utc)
    long = _next_slot(db, 'long', channel, now=NOW)
    assert long == expected
    db.occupy(channel, long, 'long')
    assert _next_slot(db, 'long', channel, now=NOW) == long + timedelta(days=gap)
    previous = None
    for offset in range(1, 5):
        slot = _next_slot(db, 'short', channel, now=NOW, parent_slot=long, after=previous)
        assert slot == (long + timedelta(days=offset)).replace(hour=short_hour)
        assert slot >= NOW + timedelta(hours=1)
        db.occupy(channel, slot)
        previous = slot
    daily = _next_slot(db, 'short', channel, now=NOW)
    assert daily == NOW.replace(hour=20)
    db.occupy(channel, daily)
    assert _next_slot(db, 'short', channel, now=NOW) == daily + timedelta(days=1)
    assert long >= NOW + timedelta(hours=1)


@pytest.mark.parametrize('key,day,hour,short_hour,gap', CHANNELS)
def test_daily_cap_and_failed_slots(key, day, hour, short_hour, gap):
    db, channel = MemoryDB(), Channel(key)
    daily = NOW.replace(hour=20)
    db.occupy(channel, daily, status='failed')
    assert _next_slot(db, 'short', channel, now=NOW) == daily
    for hour in (5, 10, 15):
        db.occupy(channel, NOW.replace(hour=hour), status='queued')
    assert _next_slot(db, 'short', channel, now=NOW) == daily + timedelta(days=1)


@pytest.mark.parametrize('key,day,hour,short_hour,gap', CHANNELS)
@pytest.mark.parametrize('minutes', [-60, -30, 0, 30])
def test_long_lead_time_preserves_cron(key, day, hour, short_hour, gap, minutes):
    channel, db = Channel(key), MemoryDB()
    first = _next_slot(db, 'long', channel, now=NOW)
    now = first + timedelta(minutes=minutes)
    slot = _next_slot(db, 'long', channel, now=now)
    assert slot >= now + timedelta(hours=1)
    assert slot == (first if minutes == -60 else first + timedelta(days=gap))


@pytest.mark.parametrize('key,day,hour,short_hour,gap', CHANNELS)
def test_daily_lead_time_and_config_override(key, day, hour, short_hour, gap):
    channel, db = legacy(Channel(key)), MemoryDB()
    now = NOW.replace(hour=19, minute=30)
    assert _next_slot(db, 'short', channel, now=now) == NOW.replace(hour=20) + timedelta(days=1)
    channel.cfg = {**channel.cfg, 'shorts_hour_utc': 12, 'daily_short_hour_utc': 22}
    assert _next_slot(db, 'short', channel, now=NOW) == NOW.replace(hour=22)
    assert _next_slot(db, 'short', channel, now=NOW, parent_slot=NOW) == (NOW + timedelta(days=1)).replace(hour=12)


@pytest.mark.parametrize('key,day,hour,short_hour,gap', CHANNELS)
def test_same_day_shorts_fill_the_day_then_roll_over(key, day, hour, short_hour, gap):
    """channel.json: shorts_same_day, 4 h spacing, three uploads per day. Children fill the parent's day."""
    db, channel = MemoryDB(), Channel(key)
    assert channel.cfg.get('shorts_same_day') and channel.cfg.get('max_youtube_per_day') == 3
    long = _next_slot(db, 'long', channel, now=NOW)
    db.occupy(channel, long, 'long')
    slots, previous = [], None
    for _ in range(4):
        slot = _next_slot(db, 'short', channel, now=NOW, parent_slot=long, after=previous)
        db.occupy(channel, slot)
        slots.append(slot)
        previous = slot
    assert slots[0] == long.replace(hour=short_hour)  # the long itself imposes no spacing
    assert slots[1] == slots[0] + timedelta(hours=4)
    assert slots[1].date() == long.date()
    # day full (long + 2 Shorts): the rest roll to the next day at the Shorts hour
    assert slots[2] == (long + timedelta(days=1)).replace(hour=short_hour)
    assert slots[3] == slots[2] + timedelta(hours=4)
    assert all(s >= NOW + timedelta(hours=1) for s in slots)


def test_rotate_shorts_order_shifts_child_slots_daily():
    from datetime import datetime, timezone
    from unittest.mock import MagicMock, patch
    import pipeline.publish as pub

    def run(day, rotate):
        channel = MagicMock(key='tentongues', cfg={'rotate_shorts_order': rotate})
        shorts = [{'id': f'c-short-{n:02d}', 'qa_status': 'passed', 'tags': []} for n in range(1, 11)]
        db = MagicMock()
        db.one.side_effect = lambda table, where: ({'id': 'c', 'tags': []} if table == 'content'
            else {'publish_at': f'2026-11-{day:02d}T07:00:00+00:00'})
        db.select.return_value = shorts
        order = []
        with patch.object(pub, 'youtube') as yt, patch.object(pub, 'meta'), \
             patch.object(pub, '_next_slot', return_value=datetime(2026, 11, day, 7, tzinfo=timezone.utc)), \
             patch.object(pub, 'short_tags', return_value=[]), \
             patch.object(pub, 'publish_short', side_effect=lambda db, s, *a, **k: order.append(s['id']) or []):
            yt.configured.return_value = False
            pub.publish_all(db, 'c', 'private', channel)
        return order

    assert run(24, False) == [f'c-short-{n:02d}' for n in range(1, 11)]
    first, second = run(24, True), run(25, True)
    assert sorted(first) == sorted(second) == [f'c-short-{n:02d}' for n in range(1, 11)]
    assert second == first[1:] + first[:1]   # every language moves one slot earlier the next day
