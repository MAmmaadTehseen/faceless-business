import json
from datetime import datetime, timezone

import pytest

from pipeline import release_banked, stockpile, words
from pipeline.common import Channel
from pipeline.db import DB
from tests.test_stockpile import FakeDrive, mock_publish

CID = 'tentongues-2026-11-25-water'


def words_bundle(tmp_path, monkeypatch):
    db = DB()
    monkeypatch.setattr(stockpile, 'OUT_DIR', tmp_path)
    monkeypatch.setattr(release_banked, 'OUT_DIR', tmp_path)
    out = tmp_path / CID
    out.mkdir()
    for i in range(3):
        key = CID if i == 0 else f'{CID}-short-{i:02d}'
        path = out / f'{key}.mp4'
        path.write_bytes(('video' + str(i)).encode())
        db.insert('content', {'id': key, 'channel': 'tentongues', 'kind': 'short' if i else 'long',
            'parent_id': CID if i else None, 'title': key, 'topic': 'water',
            'description': 'Full episode: {LONG_URL}' if i else 'water', 'file_path': str(path),
            'qa_status': 'passed', 'status': 'rendered', 'qa_notes': json.dumps({'issues': [], 'words_episode': {'word': 'water'}})})
    (out / 'episode.json').write_text('{"word": "water"}')
    return db, FakeDrive()


def test_words_bank_skips_explainer_article_and_keeps_episode(tmp_path, monkeypatch):
    db, drive = words_bundle(tmp_path, monkeypatch)
    monkeypatch.setattr('pipeline.article.write_article', lambda *a, **k: (_ for _ in ()).throw(AssertionError('no article call')))
    meta = stockpile.bank_bundle(db, CID, Channel('tentongues'), drive=drive)
    manifest = json.loads(drive.data[meta['manifest_id']])
    assert manifest['article'] is None and manifest['article_failed'] is False
    assert 'episode.json' in manifest['files'] and len(manifest['content']) == 3
    assert stockpile.notes(db.one('content', {'id': CID}))['words_episode'] == {'word': 'water'}
    assert not db.select('publications')


def test_fill_gap_releases_only_when_day_uncovered(tmp_path, monkeypatch):
    db, drive = words_bundle(tmp_path, monkeypatch)
    ch = Channel('tentongues')
    stockpile.bank_bundle(db, CID, ch, drive=drive)
    mock_publish(monkeypatch)
    written = []
    monkeypatch.setattr('pipeline.words_article.write_words_article', lambda db, cid: written.append(cid))
    early = datetime(2026, 11, 25, 5, tzinfo=timezone.utc)
    noon = datetime(2026, 11, 25, 12, tzinfo=timezone.utc)
    assert release_banked.fill_gap(db, ch, now=early, drive=drive) == 0  # live run may still be producing
    # The live daily run scheduled today's episode: nothing is released.
    db.insert('content', {'id': 'tentongues-2026-11-25-live', 'channel': 'tentongues', 'kind': 'long', 'topic': 'live', 'title': 'live'})
    db.insert('publications', {'content_id': 'tentongues-2026-11-25-live', 'platform': 'youtube', 'status': 'live',
                               'publish_at': '2026-11-25T07:00:00+00:00', 'platform_id': 'x'})
    assert release_banked.fill_gap(db, ch, now=noon, drive=drive) == 0
    # A live words run still in flight also blocks the fill.
    db.conn.execute("delete from publications"); db.conn.commit()
    db.insert('runs', {'workflow': 'words', 'channel': 'tentongues', 'status': 'running', 'started_at': '2026-11-25T11:00:00+00:00'})
    assert release_banked.fill_gap(db, ch, now=noon, drive=drive) == 0
    db.conn.execute("update runs set status='failed'"); db.conn.commit()
    db.set_setting('words_bank_fill_enabled', False)
    assert release_banked.fill_gap(db, ch, now=noon, drive=drive) == 0
    db.set_setting('words_bank_fill_enabled', True)
    assert release_banked.fill_gap(db, ch, now=noon, drive=drive) == 1
    assert written == [CID]
    assert len([p for p in db.select('publications') if p.get('platform') == 'youtube' and p.get('platform_id')]) == 3
    # Day now covered by the released episode (or queue empty): a second fill does nothing.
    assert release_banked.fill_gap(db, ch, now=noon, drive=drive) == 0


def test_fill_gap_ignores_explainer_channels(tmp_path, monkeypatch):
    assert release_banked.fill_gap(DB(), Channel('futurework')) == 0


def test_released_bundle_deleted_when_setting_on(tmp_path, monkeypatch):
    db, drive = words_bundle(tmp_path, monkeypatch)
    ch = Channel('tentongues')
    meta = stockpile.bank_bundle(db, CID, ch, drive=drive)
    mock_publish(monkeypatch)
    monkeypatch.setattr('pipeline.words_article.write_words_article', lambda db, cid: None)
    db.set_setting('stockpile_delete_released', True)
    assert release_banked.release(db, ch, drive=drive) == 1
    assert drive.moves == ['deleted:' + meta['folder_id']]


def test_extra_language_entry_is_dropped():
    from pipeline import words
    langs = words.languages(Channel('tentongues'))
    data = json.loads(words.FIXTURE.read_text())
    data['languages'].append({**data['languages'][0], 'code': 'fr-example-note'})
    assert [l['code'] for l in words.validate_episode(data, langs)['languages']] == [l['code'] for l in langs]


def test_homelab_store_bank_and_release_roundtrip(tmp_path, monkeypatch):
    from pipeline.homelab_store import HomelabStore, backend_for
    db, _ = words_bundle(tmp_path, monkeypatch)
    store = HomelabStore(root=str(tmp_path / 'server'), local=True)
    monkeypatch.setattr('pipeline.homelab_store.FLOOR', 0)
    ch = Channel('tentongues')
    meta = stockpile.bank_bundle(db, CID, ch, drive=store)
    assert meta['backend'] == 'homelab' and meta['folder_id'].startswith(str(tmp_path / 'server'))
    assert isinstance(backend_for(meta), HomelabStore)
    mock_publish(monkeypatch)
    monkeypatch.setattr('pipeline.words_article.write_words_article', lambda db, cid: None)
    db.set_setting('stockpile_delete_released', True)
    assert release_banked.release(db, ch, drive=store) == 1
    assert not (tmp_path / 'server' / 'Faceless Stockpile' / 'tentongues' / CID).exists()
    import pytest
    with pytest.raises(RuntimeError):
        store.delete_folder(str(tmp_path))  # outside the root


def _banked_word(db, tmp_path, word, cid):
    """One banked words long for `word`, like the real Nov 25-27 inventory rows."""
    from tests.test_stockpile import FakeDrive
    out = tmp_path / cid
    out.mkdir(exist_ok=True)
    (out / f'{cid}.mp4').write_bytes(b'v')
    db.insert('content', {'id': cid, 'channel': 'tentongues', 'kind': 'long', 'topic': word,
                          'title': f'{word.upper()} in 10 languages', 'file_path': str(out / f'{cid}.mp4'),
                          'qa_status': 'passed', 'status': 'rendered', 'qa_notes': '{"issues": []}'})
    stockpile._bank_bundle(db, cid, Channel('tentongues'), drive=FakeDrive())
    return db.one('content', {'id': cid})


def test_words_pending_releases_by_search_demand_not_bank_time(tmp_path, monkeypatch):
    """Growth loop 2026-12-03: the banked inventory predates demand scoring (2026-11-30), so
    oldest-first released demand-23 'stomach' in the same early slots as demand-94 'day'.
    pending() must order words by words.json demand; unscored/inventory-missing words keep
    banked_at order, and explainer channels are unchanged."""
    from pipeline import words
    db = DB()
    ch = Channel('tentongues')
    monkeypatch.setattr(stockpile, 'OUT_DIR', tmp_path)
    monkeypatch.setattr(release_banked, 'OUT_DIR', tmp_path)

    # bank low-demand 'stomach' (23) FIRST and high-demand 'day' (94) LAST: bank order says
    # stomach goes out first, demand order says day does.
    scored = {'words': [{'word': 'day', 'demand': 94, 'demand_top': 10},
                        {'word': 'stomach', 'demand': 23, 'demand_top': 10}]}
    monkeypatch.setattr(words, 'word_inventory', lambda ch: scored['words'])
    low = _banked_word(db, tmp_path, 'stomach', 'tentongues-2026-11-27-stomach')
    high = _banked_word(db, tmp_path, 'day', 'tentongues-2026-11-27-day')
    order = [r['id'] for r in release_banked.pending(db, ch)]
    assert order.index('tentongues-2026-11-27-day') < order.index('tentongues-2026-11-27-stomach')

    # An unscored inventory keeps the banked_at order exactly (inert until scored).
    monkeypatch.setattr(words, 'word_inventory', lambda ch: [{'word': 'day'}, {'word': 'stomach'}])
    order = [r['id'] for r in release_banked.pending(db, ch)]
    assert order.index('tentongues-2026-11-27-stomach') < order.index('tentongues-2026-11-27-day')

    # A word missing from the scored inventory scores 0 and stays behind scored ones.
    monkeypatch.setattr(words, 'word_inventory',
                        lambda ch: [{'word': 'day', 'demand': 94, 'demand_top': 10}])
    order = [r['id'] for r in release_banked.pending(db, ch)]
    assert order[0] == 'tentongues-2026-11-27-day'

    # Explainer channels never take the words branch: word_inventory is not even called
    # (futurework has no words.json), and the banked row keeps banked_at ordering.
    from unittest.mock import Mock
    guard = Mock(side_effect=AssertionError('words branch taken for an explainer channel'))
    monkeypatch.setattr(words, 'word_inventory', guard)
    fw = Channel('futurework')
    db.insert('content', {'id': 'futurework-2026-11-27-x', 'channel': 'futurework', 'kind': 'long',
                          'topic': 'x', 'title': 'x', 'file_path': 'x', 'qa_status': 'passed',
                          'status': 'banked', 'qa_notes': json.dumps({'stockpile': {
                              'banked_at': '2026-11-27T00:00:00+00:00', 'released': False}})})
    assert [r['id'] for r in release_banked.pending(db, fw)] == ['futurework-2026-11-27-x']
