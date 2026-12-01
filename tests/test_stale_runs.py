"""Stale 'running' run rows must not block day-covered logic; sync reaps them."""
from datetime import datetime, timedelta, timezone

from pipeline.db import DB
from pipeline.sync import reap_stale_runs


def _iso(dt):
    return dt.isoformat()


def _insert_run(db, **row):
    # The runs table's id is autoincrement on both backends; insert without id and read it back.
    db.insert('runs', row)
    return db.select('runs', row, order='id', desc=True, limit=1)[0]


def test_reap_closes_only_provably_old_running_rows():
    db = DB()
    now = datetime.now(timezone.utc)
    old = _insert_run(db, workflow='words', channel='tentongues', status='running',
                      started_at=_iso(now - timedelta(hours=8)))
    fresh = _insert_run(db, workflow='produce', channel='futurework', status='running',
                        started_at=_iso(now - timedelta(hours=1)))
    closed = _insert_run(db, workflow='produce', channel='tradewinds', status='ok',
                         started_at=_iso(now - timedelta(days=20)))
    # No started_at at all: unknown age must be left alone.
    unknown = _insert_run(db, workflow='words-bank', channel='tentongues', status='running')
    assert reap_stale_runs(db, hours=6) == 1
    assert db.one('runs', {'id': old['id']})['status'] == 'failed'
    assert 'reaped' in (db.one('runs', {'id': old['id']})['log'] or '')
    assert db.one('runs', {'id': old['id']})['finished_at']
    assert db.one('runs', {'id': fresh['id']})['status'] == 'running'  # fresh run untouched
    assert db.one('runs', {'id': closed['id']})['status'] == 'ok'  # already closed untouched
    assert db.one('runs', {'id': unknown['id']})['status'] == 'running'  # unknown age untouched
    assert reap_stale_runs(db, hours=6) == 0  # idempotent


def test_reaped_words_row_no_longer_blocks_fill_gap(tmp_path, monkeypatch):
    from pipeline import release_banked, stockpile
    from pipeline.common import Channel
    from tests.test_stockpile import FakeDrive, mock_publish

    db = DB()
    ch = Channel('tentongues')
    CID = 'tentongues-2026-11-30-bread'
    drive = FakeDrive()
    monkeypatch.setattr(stockpile, 'OUT_DIR', tmp_path)
    monkeypatch.setattr(release_banked, 'OUT_DIR', tmp_path)
    out = tmp_path / CID
    out.mkdir()
    for i in range(3):
        key = CID if i == 0 else f'{CID}-short-{i:02d}'
        path = out / f'{key}.mp4'
        path.write_bytes(('video' + str(i)).encode())
        db.insert('content', {'id': key, 'channel': 'tentongues', 'kind': 'short' if i else 'long',
                              'parent_id': CID if i else None, 'title': key, 'topic': 'bread',
                              'file_path': str(path), 'qa_status': 'passed', 'status': 'rendered',
                              'qa_notes': '{"issues": [], "words_episode": {"word": "bread"}}'})
    (out / 'episode.json').write_text('{"word": "bread"}')
    stockpile.bank_bundle(db, CID, ch, drive=drive)
    mock_publish(monkeypatch)
    noon = datetime(2026, 11, 30, 12, tzinfo=timezone.utc)
    # A dead words run row started 1h ago (inside day_covered's 4h "in flight" window) blocks the
    # fill-gap even though its job died: the words row from the 2026-11-30 Supabase 402 crash sat
    # like this. sync's reaper closes rows older than 6h, so fill-gap is unblocked after a sync.
    dead = _insert_run(db, workflow='words', channel='tentongues', status='running',
                       started_at=_iso(noon - timedelta(hours=1)))
    assert release_banked.fill_gap(db, ch, now=noon, drive=drive) == 0
    # Still blocked right up to the reaper cutoff: a run row is only provably dead past 6h
    # (produce jobs time out at 180 min, words at 150 min). reap_stale_runs reads the real
    # clock, so pin the row's age to just under / just over 6h instead of a fixed calendar day.
    real_now = datetime.now(timezone.utc)
    db.update('runs', {'id': dead['id']}, {'started_at': _iso(real_now - timedelta(hours=5, minutes=59))})
    assert reap_stale_runs(db, hours=6) == 0
    db.update('runs', {'id': dead['id']}, {'started_at': _iso(real_now - timedelta(hours=6, minutes=1))})
    assert reap_stale_runs(db, hours=6) == 1
    assert release_banked.fill_gap(db, ch, now=noon + timedelta(hours=6), drive=drive) == 1
