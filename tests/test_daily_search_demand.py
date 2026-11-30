"""Daily Shorts prompts must carry the YouTube autocomplete search-phrase block.

Long videos have had it since 2026-11-23 (pipeline.script.search_block); the daily Shorts path
(one per channel per day, the network's highest Shorts volume) never did, so its titles could not
match what people actually search. This pins the wiring without network access: the module-level
stub supplies the phrases that the (network-disabled in tests) real lookup cannot.
"""
from datetime import datetime, timezone
from unittest.mock import Mock

from pipeline.common import Channel
from pipeline import shorts_daily as daily


def _stub_env(monkeypatch, tmp_path, phrases_block):
    monkeypatch.setattr(daily, 'OUT_DIR', tmp_path)
    monkeypatch.setattr(daily, 'CostGuard', Mock(check=lambda *a, **kw: True))
    captured = {}

    def fake_run(step, prompt, **kwargs):
        captured['prompt'] = prompt
        # Enough to fail early: an unverified-facts-free script of the wrong length stops the run.
        return ({'hook_title': 'Example', 'script': 'bad', 'query': 'desk', 'shots': [],
                 'description': 'd', 'tags': [], 'facts_check': []}, None)

    client = Mock()
    client.run = Mock(side_effect=fake_run)
    client.provider = 'anthropic'
    monkeypatch.setattr(daily, 'Claude', Mock(return_value=client))
    monkeypatch.setattr(daily, 'fresh_topic', lambda db, ch: (
        {'topic': 'Ofgem energy price cap', 'source_url': 'https://example.com/x',
         'source_headline': 'Ofgem raises the energy price cap', 'queue_id': None}, []))
    monkeypatch.setattr(daily, 'search_block', lambda topic: phrases_block)
    db = Mock()
    db.setting.side_effect = lambda k, default=None: default
    db.select.return_value = []
    db.month_to_date_cost.return_value = 0.0
    return captured, db


def test_daily_prompt_carries_search_demand_block(tmp_path, monkeypatch):
    block = ('Real YouTube search phrases people type about this subject (from autocomplete): '
             'energy price cap; energy price cap explained; energy price cap uk.\n')
    captured, db = _stub_env(monkeypatch, tmp_path, block)
    with __import__('pytest').raises(RuntimeError, match='word range'):
        daily.produce_daily(db, Channel(), dry_run=False)
    prompt = captured.get('prompt') or ''
    assert 'Real YouTube search phrases people type about this subject' in prompt
    assert 'energy price cap explained' in prompt
    # The block sits with the topic line, before the persona instructions.
    assert prompt.index('energy price cap explained') < prompt.index('Follow the channel persona')


def test_daily_prompt_survives_empty_demand(tmp_path, monkeypatch):
    """No autocomplete result (offline, unknown subject) must not break the prompt."""
    captured, db = _stub_env(monkeypatch, tmp_path, '')
    with __import__('pytest').raises(RuntimeError, match='word range'):
        daily.produce_daily(db, Channel(), dry_run=False)
    prompt = captured.get('prompt') or ''
    assert 'Write a standalone daily Short about Ofgem energy price cap' in prompt


def test_queue_topic_keeps_source_headline():
    """fresh_topic passes the queued row's source_headline through for demand lookup."""
    from pipeline.db import DB
    db = DB()
    db.insert('topic_queue', {'channel': 'futurework', 'topic': 'Ofgem price cap rise',
                              'source_headline': 'Ofgem raises energy price cap in February',
                              'source_url': 'https://example.com/ofgem', 'status': 'queued'})
    topic, _recent = daily.fresh_topic(db, Channel())
    assert topic['source_headline'] == 'Ofgem raises energy price cap in February'
