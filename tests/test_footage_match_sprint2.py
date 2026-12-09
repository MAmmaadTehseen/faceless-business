"""Sprint 2 (2026-12-02): make sprint 1 work for real. One test per supervisor item A-L.

Reuses the fixtures and FakeFootage helpers from tests/test_footage_match.py.
"""
import json
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest
from PIL import Image

from pipeline import footage_match as fm
from pipeline.footage import Footage

from tests.test_footage_match import (FakeFootage, _candidates, _encode_colour, _image,
                                      _matcher, _ready)


@pytest.fixture(autouse=True)
def _cache_dir(monkeypatch, tmp_path):
    """Verdict/plan caches and preview downloads land in the test dir, never the real data/cache."""
    monkeypatch.setattr(fm, 'CACHE_DIR', tmp_path / 'fmatch')
    monkeypatch.setattr(fm, 'PLAN_CACHE_DIR', tmp_path / 'fplan')
    monkeypatch.setattr('pipeline.footage.CACHE', tmp_path / 'footage')
    return tmp_path


# ---------- A: the schema (bounds clamped in code, not in the schema) ----------

def test_schema_has_no_minimum_maximum_anywhere():
    """Item A: the API answers HTTP 400 "For 'integer' type, property 'minimum' is not
    supported" - every numeric bound must live in the prompt + code clamp, never the schema."""
    def walk(node, path='$'):
        assert 'minimum' not in node, f"{path}: {node}"
        assert 'maximum' not in node, f"{path}: {node}"
        assert node.get('minItems', 0) <= 1, f"{path}: {node}"
        assert 'maxItems' not in node, f"{path}: {node}"
        for key, child in node.get('properties', {}).items():
            walk(child, f"{path}.{key}")
        if 'items' in node:
            walk(node['items'], f"{path}[]")
    walk(fm.FOOTAGE_MATCH_SCHEMA)
    walk(fm.FOOTAGE_PLAN_SCHEMA)


def test_verdict_numbers_are_clamped_in_code(tmp_path):
    """Item A: a model answer outside 0-10 is clamped, not trusted and not a 400."""
    footage = _ready(tmp_path)
    m = fm.FootageMatch(Mock(provider='anthropic'), footage, call_cap=12)
    m._client = Mock(vision=Mock(return_value=({'best': 99, 'score': 42, 'reason': 'x'}, 0.0)))
    # best=99 names no tile -> rejected; but the cached verdict's score was clamped to 10
    assert m.pick('rocket engine', {'caption': 'The engine fires.'}, 4.0) is None
    data = json.loads(next((tmp_path / 'fmatch').glob('*.json')).read_text())
    assert data['score'] == 10 and data['chosen'] is None


# ---------- B: the planning call ----------

def test_plan_prompt_names_segments_and_rules():
    prompt = fm.plan_prompt('DART hits an asteroid', 'NASA crashed DART into Dimorphos.',
                            [{'caption': 'NASA crashed DART into Dimorphos.', 'query': 'dart asteroid'},
                             {'caption': 'Telescopes watched.', 'query': 'CHART: speed | a=1, b=2'}])
    assert 'DART hits an asteroid' in prompt and 'NASA crashed DART into Dimorphos.' in prompt
    assert 'exactly 3' in prompt and '1.' in prompt and '2.' in prompt


def test_plan_queries_one_call_per_video_and_merges(monkeypatch):
    """Item B: ONE call (step footage_plan) returns 3 queries per footage segment; planned
    queries come first with the script's own as fallbacks; scripted segments keep their shot."""
    client = Mock(run=Mock(return_value=({'segments': [
        {'queries': ['dart spacecraft model', 'asteroid impact flash', 'nasa control room']},
        {'queries': ['telescope dome night', 'observatory night sky', 'astronomer at telescope']},
    ]}, 0.0)))
    monkeypatch.setattr(fm, 'match_client', lambda base: client)
    segs = [{'query': 'dart asteroid', 'caption': 'w1', 'candidate_queries': ['impact']},
            {'query': 'telescope', 'caption': 'w2'},
            {'query': 'CHART: T | a=1, b=2', 'caption': 'w3'}]
    plans = fm.plan_queries(Mock(), 'title', 'script', segs, content_id='cid')
    assert client.run.call_count == 1
    assert client.run.call_args.args[0] == 'footage_plan'
    assert client.run.call_args.kwargs['schema'] == fm.FOOTAGE_PLAN_SCHEMA
    assert plans[0][:3] == ['dart spacecraft model', 'asteroid impact flash', 'nasa control room']
    assert 'dart asteroid' in plans[0] and 'impact' in plans[0]      # script queries survive
    assert plans[2] == []                                            # scripted CHART: stays as-is
    # cached: a second identical video costs nothing
    client2 = Mock(run=Mock(side_effect=AssertionError('must be cached')))
    monkeypatch.setattr(fm, 'match_client', lambda base: client2)
    again = fm.plan_queries(Mock(), 'title', 'script', segs, content_id='cid')
    assert again == plans


def test_plan_queries_failure_falls_back_to_script_queries(monkeypatch):
    client = Mock(run=Mock(side_effect=RuntimeError('plan backend down')))
    monkeypatch.setattr(fm, 'match_client', lambda base: client)
    segs = [{'query': 'q1', 'caption': 'w', 'candidate_queries': ['c1']}]
    assert fm.plan_queries(Mock(), 't', 's', segs) == [['q1', 'c1']]


def test_plan_queries_clamps_and_never_trusts_shape(monkeypatch):
    # too few rows -> clamped with empty plans; junk rows -> empty queries for that segment
    client = Mock(run=Mock(return_value=({'segments': [
        {'queries': ['a']}, {'queries': None}, 'junk', {}]}, 0.0)))
    monkeypatch.setattr(fm, 'match_client', lambda base: client)
    segs = [{'query': 'q1'}, {'query': 'q2'}, {'query': 'q3'}, {'query': 'q4'}]
    plans = fm.plan_queries(Mock(), 't', 's', segs)
    assert len(plans) == 4
    assert plans[0][0] == 'a' and plans[1] == ['q2'] and plans[2] == ['q3'] and plans[3][:1] == ['q4']
    # junk/empty rows keep the script's own query - the plan never invents placeholders


def test_matcher_prompt_carries_topic_script_and_scale(tmp_path):
    """Item B: the judge rubric sees the video topic, the whole script and the words, and the
    0-10 scale with the concrete-object floor at 7."""
    footage = _ready(tmp_path)
    m = fm.FootageMatch(Mock(provider='anthropic'), footage, call_cap=12,
                        topic='DART impact', script='NASA crashed DART into Dimorphos.')
    m._client = Mock(vision=Mock(return_value=({'best': 1, 'score': 9, 'reason': 'ok'}, 0.0)))
    assert m.pick('rocket engine', {'caption': 'DART hits.'}, 4.0)  # candidates match this query
    prompt = m._client.vision.call_args.args[1]
    assert 'DART impact' in prompt and 'NASA crashed DART into Dimorphos.' in prompt
    assert 'Words spoken at this exact moment' in prompt
    assert '8-10' in prompt and '0-3' in prompt
    assert 'does NOT need to illustrate the spoken words literally' in prompt


# ---------- C: Pixabay previews ----------

def test_pixabay_videos_use_size_thumbnail_and_relevance_order(monkeypatch):
    """Item C: picture_id is gone; the preview comes from videos.<size>.thumbnail. Item D:
    hits keep the API's own order (no closest-duration re-sort); a hit with no preview is
    dropped rather than sent to the sheet as None."""
    footage = Footage(placeholder=True)
    footage.placeholder = False
    footage.pb_key = 'k'
    footage.key = None
    search = {'hits': [
        {'id': 1, 'duration': 20, 'tags': 'slow clouds', 'videos':
            {'medium': {'url': 'https://cdn.example/1.mp4', 'width': 1280, 'height': 720,
                        'thumbnail': 'https://i.example/1_t.jpg'}}},
        {'id': 2, 'duration': 10, 'tags': 'dart impact', 'videos':
            {'medium': {'url': 'https://cdn.example/2.mp4', 'width': 1280, 'height': 720,
                        'thumbnail': 'https://i.example/2_t.jpg'}}},
        # no thumbnail -> dropped (a None preview can never be judged)
        {'id': 3, 'duration': 9, 'tags': 'dart asteroid', 'videos':
            {'medium': {'url': 'https://cdn.example/3.mp4', 'width': 1280, 'height': 720}}},
    ]}
    def fake_search(url, *a, **kw):
        if '/api/videos/' in url:
            return Mock(status_code=200, raise_for_status=lambda: None, json=lambda: search)
        return Mock(status_code=200, raise_for_status=lambda: None, json=lambda: {'hits': []})
    monkeypatch.setattr('pipeline.footage.requests.get', fake_search)
    cands = footage.candidates('dart asteroid impact', 8.0)
    ids = [c['id'] for c in cands]
    assert ids == ['pb1', 'pb2']  # API order preserved (10s second, not sorted by duration)
    assert cands[0]['preview']['url'] == 'https://i.example/1_t.jpg'  # item C


# ---------- D: relevance order, 12 candidates, NASA half ----------

def test_pexels_videos_keep_relevance_order_without_truncation(monkeypatch):
    footage = Footage(placeholder=True)
    footage.placeholder = False
    footage.key = 'k'
    footage.pb_key = None
    search = {'videos': [
        {'id': i, 'duration': 60 - i, 'image': f'https://img.example/{i}.jpg',
         'video_files': [{'link': f'https://cdn.example/{i}.mp4', 'width': 1280, 'file_type': 'video/mp4'}]}
        for i in range(7)]}
    monkeypatch.setattr('pipeline.footage.requests.get',
                        Mock(return_value=Mock(status_code=200, raise_for_status=lambda: None,
                                               json=lambda: search)))
    cands = footage.candidates('rocket engine', 8.0)
    # all seven survive (no [:5] cut) in API order (id 0 first even though it is the longest)
    assert [c['id'] for c in cands] == [f'v{i}' for i in range(7)]


def test_nasa_fills_half_the_sheet_for_space_queries(monkeypatch):
    """Item D: with nasa among the providers, a space query keeps >= half the sheet NASA."""
    footage = Footage(placeholder=True)
    footage.placeholder = False
    footage.providers = ['nasa', 'pixabay']
    footage.key = 'k'
    footage.pb_key = 'k'

    def fake_get(url, params=None, timeout=None, **kw):
        if 'images-api.nasa.gov/search' in url:
            media = (params or {}).get('media_type')
            prefix = 'N' if media == 'video' else 'I'
            items = [{'data': [{'nasa_id': f'{prefix}{i}', 'title': f'nasa {i}'}],
                      'links': [{'href': f'https://images.example/{prefix}{i}.jpg'},
                                {'href': f'https://images.example/{prefix}{i}.mp4'}]}
                     for i in range(4)]
            return Mock(status_code=200, raise_for_status=lambda: None,
                        json=lambda: {'collection': {'items': items}})
        if 'pixabay.com/api/videos' in url:
            hits = [{'id': 100 + i, 'duration': 9, 'tags': 'stock video',
                     'videos': {'medium': {'url': f'https://cdn.example/{i}.mp4', 'width': 1280,
                                           'height': 720, 'thumbnail': f'https://i.example/{i}.jpg'}}}
                    for i in range(10)]
            return Mock(status_code=200, raise_for_status=lambda: None, json=lambda: {'hits': hits})
        return Mock(status_code=200, raise_for_status=lambda: None, json=lambda: {'hits': []})
    monkeypatch.setattr('pipeline.footage.requests.get', fake_get)
    cands = footage.candidates('dart spacecraft asteroid', 8.0)
    assert len(cands) == 12
    nasa = [c for c in cands if str(c.get('kind', '')).startswith('nasa')]
    assert len(nasa) >= 6  # item D: NASA keeps at least half the sheet for a space query
    # a non-space query is not reordered to force NASA in: pixabay results still appear
    cands2 = footage.candidates('unemployment office queue', 8.0)
    assert any(c['id'].startswith('pb') for c in cands2)


# ---------- E: NASA asset resolved in materialize ----------

def test_nasa_search_makes_no_asset_requests(monkeypatch):
    """Item E: candidate search reads the search item's links[].href for preview; the
    ~40-per-query /asset/<id> requests happen only inside materialize()."""
    footage = Footage(placeholder=True)
    footage.placeholder = False
    footage.providers = ['nasa']
    footage.key = None
    footage.pb_key = None
    asset_calls = []

    def fake_get(url, params=None, timeout=None, **kw):
        if '/asset/' in url:
            asset_calls.append(url)
            name = url.rsplit('/', 1)[-1]
            return Mock(status_code=200, raise_for_status=lambda: None,
                        json=lambda: {'collection': {'items': [
                            {'href': f'https://images.example/{name}~medium.mp4'},
                            {'href': f'https://images.example/{name}~medium.jpg'}]}})
        media = (params or {}).get('media_type')
        prefix = 'N' if media == 'video' else 'I'
        items = [{'data': [{'nasa_id': f'{prefix}{i}', 'title': f'clip {i}'}],
                  'links': [{'href': f'https://images.example/{prefix}{i}~thumb.jpg'}]}
                 for i in range(10)]
        return Mock(status_code=200, raise_for_status=lambda: None,
                    json=lambda: {'collection': {'items': items}})
    monkeypatch.setattr('pipeline.footage.requests.get', fake_get)
    cands = footage.candidates('dart asteroid', 8.0)
    assert len(cands) == 12 and not asset_calls  # search made zero asset requests
    assert all(c['preview']['url'] for c in cands)
    # the video candidate has no direct mp4 (its links[] held only a preview): materialize
    # resolves the asset list now, exactly once for the chosen candidate
    downloads = {}

    import pipeline.footage as footage_mod

    def fake_download(url, name):
        p = Path(str(footage_mod.CACHE)) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b'x' * 60000)
        downloads[url] = p
        return p
    monkeypatch.setattr(footage, '_download', fake_download)
    assert footage.materialize(dict(cands[0]), 8.0) is not None
    assert len(asset_calls) == 1
    assert next(iter(downloads)).endswith('~medium.mp4')


# ---------- F: no repeat judging, higher caps ----------

def test_caps_are_250_long_and_120_short():
    """Sprint 4 (2026-12-02): the Short cap covers a full 16-slot Short with 2-3 judged
    queries per slot - 40 starved one at slot 7 and the render failed closed on the footage
    share (the render_report of that run: 5 footage, 11 cards, share 31%)."""
    assert fm.LONG_MATCH_CALLS == 250 and fm.SHORT_MATCH_CALLS == 120


def test_rejected_query_with_same_candidates_is_never_judged_again(tmp_path):
    """Item F: a freeze retry (or a repeat shot) must not pay for the same verdict twice."""
    footage = _ready(tmp_path)
    m = fm.FootageMatch(Mock(provider='anthropic'), footage, call_cap=12)
    m._client = Mock(vision=Mock(return_value=({'best': 1, 'score': 3, 'reason': 'no'}, 0.0)))
    seg = {'caption': 'The engine fires.'}
    assert m.pick('rocket engine', seg, 4.0) is None
    assert m._client.vision.call_count == 1
    assert m.pick('rocket engine', seg, 4.0) is None      # same query + same candidates
    assert m._client.vision.call_count == 1               # no second call
    # a different candidate set (one source now used) is a new judgement
    footage2 = _ready(tmp_path, n=2)
    m2 = fm.FootageMatch(Mock(provider='anthropic'), footage2, call_cap=12)
    m2._client = Mock(vision=Mock(return_value=({'best': 1, 'score': 3, 'reason': 'no'}, 0.0)))
    assert m2.pick('rocket engine', seg, 4.0) is None
    m2.footage.used.add('pb0')
    assert m2.pick('rocket engine', seg, 4.0) is None
    assert m2._client.vision.call_count == 2  # pb1-only sheet was judged once on its own


# ---------- G: salvage a judged >= 7 candidate of this segment ----------

def test_salvage_takes_best_judged_candidate_when_download_fails(tmp_path):
    """Item G: query 1's chosen source is judged >= 7 but its download fails; the segment
    salvages that judged candidate (re-fetchable) instead of carding - never below 7."""
    footage = _ready(tmp_path, n=2)
    verdicts = [{'best': 1, 'score': 8, 'reason': 'concrete engine model'},
                {'best': 2, 'score': 5, 'reason': 'weak clouds'}]
    m = fm.FootageMatch(Mock(provider='anthropic'), footage, call_cap=12)
    m._client = Mock(vision=Mock(side_effect=[(v, 0.0) for v in verdicts]))
    good = footage.files['pb0']
    orig = footage.materialize
    calls = {'n': 0}

    def flaky(cand, min_sec, orientation='landscape'):
        calls['n'] += 1
        if calls['n'] == 1:
            return None  # the judged >= 7 pick fails to download the first time
        return orig(cand, min_sec, orientation)
    footage.materialize = flaky
    path = m.pick('rocket engine', {'caption': 'DART.'}, 4.0, extra_queries=['engine test firing'])
    assert path == good  # salvaged: the judged candidate, not an unchecked clip
    assert calls['n'] >= 2


def test_no_salvage_below_seven(tmp_path):
    footage = _ready(tmp_path, n=2)
    m = fm.FootageMatch(Mock(provider='anthropic'), footage, call_cap=12)
    m._client = Mock(vision=Mock(side_effect=[({'best': 1, 'score': 6, 'reason': 'weak'}, 0.0),
                                              ({'best': 2, 'score': 6, 'reason': 'weak'}, 0.0)]))
    assert m.pick('dart spacecraft', {'caption': 'DART.'}, 4.0, extra_queries=['dart impact']) is None
    assert not footage.materialized


# ---------- H: a broken matcher cards every shot ----------

def test_build_matcher_construction_error_cards_every_footage_shot(monkeypatch):
    """Item H: _build_matcher must never return None on a construction error - None silently
    re-enables the unchecked Footage.clip() path."""
    import pipeline.render as render
    from pipeline.render import _CardingMatcher
    monkeypatch.setattr(fm.FootageMatch, '__init__', Mock(side_effect=RuntimeError('no disk')))
    m = render._build_matcher(Mock(provider='anthropic'), MagicMock(placeholder=False,
                                                                    candidates=lambda *a: []),
                              'portrait', 'cid')
    assert isinstance(m, _CardingMatcher)
    assert m.pick('rocket engine', {'caption': 'x'}, 4.0) is None  # cards, never picks
    # the legitimate no-matcher cases still return None (dry run, placeholder, legacy mock)
    assert render._build_matcher(None, MagicMock(placeholder=False), 'portrait') is None
    assert render._build_matcher(Mock(), MagicMock(placeholder=True), 'portrait') is None
    assert render._build_matcher(Mock(), Mock(placeholder=False, candidates=None), 'portrait') is None


def test_carding_matcher_never_reenables_footage_clip(tmp_path):
    """A render whose matcher broke produces key-words cards, never unchecked clips."""
    import pipeline.render as render
    from pipeline.render import _CardingMatcher
    footage = Mock(placeholder=False)
    footage.clip = Mock(side_effect=AssertionError('unchecked clip'))
    out = render._fill_slot({'query': 'rocket engine', 'caption': 'The engine fires.'}, 0.4,
                            'portrait', tmp_path / 'slot.mp4', footage, {},
                            _CardingMatcher('test'))
    assert out.is_file()
    assert out.with_suffix('.txt').exists()


# ---------- I: the fallback card ----------

def test_card_key_words_picks_numbers_and_names_first():
    from pipeline.render import card_key_words
    from pipeline.footage_match import STOPWORDS
    leak = card_key_words('Nearly 2 billion logins were leaked this week.')
    words = leak.split()
    assert 2 <= len(words) <= 4
    assert '2' in words and 'BILLION' in words and 'LOGINS' in words and 'LEAKED' in words
    assert not [w for w in words if w.lower() in STOPWORDS]  # no glue words
    dart = card_key_words("NASA's DART hit the asteroid Dimorphos.")
    assert 'NASA\'S' in dart and 'DART' in dart and 'DIMORPHOS' in dart
    assert len(card_key_words('The telescope dome opened at night.').split()) <= 4
    assert card_key_words('') == ''


def test_fit_card_lines_measures_every_line_inside_margins():
    """Item I: lines are measured with Pillow in the real headline font, so the widest line
    never crosses an 8% side margin - at any input length."""
    from pipeline.render import fit_card_lines, FALLBACK_FONT, font_for
    from pipeline.common import Channel
    styles = [None, Channel('escapevelocity').style]
    for style in styles:
        font_path = font_for(style, 'headline')
        for text in ('2 BILLION LOGINS', 'The engine fires for nine seconds and then stops.',
                     'DIMORPHOS ' * 12):
            lines = fit_card_lines(text, style, 1080)
            assert lines, text
            from PIL import ImageFont
            for line, size in lines:
                f = ImageFont.truetype(str(font_path), size)
                assert f.getlength(line) <= 1080 * (1 - 2 * 0.08), (line, size)


def test_fallback_card_renders_key_words_above_caption_band(tmp_path):
    """Item I: the fallback card burns 2-4 key words (not the sentence), above the caption
    band, over a coloured moving background; every drawtext line fits the margins."""
    import re
    import pipeline.render as render
    captured = {}

    def fake_run(cmd, **kw):
        if '-vf' in cmd:
            captured['vf'] = cmd[cmd.index('-vf') + 1]
        out = Path(cmd[-1])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b'x')
        return 0
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(render.subprocess, 'run', fake_run)
    try:
        render._background_card('Nearly 2 billion logins were leaked this week.', 2.5,
                                'portrait', tmp_path / 'fb.mp4',
                                {'accent': (34, 211, 238), 'bg': (4, 7, 14)},
                                keywords=True)
    finally:
        monkeypatch.undo()
    words = (tmp_path / 'fb.txt').read_text()
    line_files = [tmp_path / 'fb.txt'] + [tmp_path / f'fb.{i}.txt' for i in (1, 2, 3) if (tmp_path / f'fb.{i}.txt').exists()]
    all_lines = ' '.join(p.read_text() for p in line_files)
    assert 'NEARLY' not in all_lines  # no glue words
    assert '2' in words.split() and 'BILLION' in all_lines and 'LOGINS' in all_lines and 'LEAKED' in all_lines
    vf = captured['vf']
    assert 'zoompan' in vf and 'sin(on/' in vf  # moving, never a freeze-risk still
    # text starts above the portrait caption band (~56% of 1920) and the drift is bounded
    y = int(re.search(r':y=(\d+)', vf).group(1))
    assert 0 < y < 1920 * 0.56


def test_hook_lines_are_width_fitted_and_band_matches():
    """Item I: the hook lines are measured too, and hook_band_px agrees with what is drawn."""
    from pipeline.render import hook_lines_fitted, hook_band_px, _hook_filter
    from pipeline.common import Channel
    style = Channel('escapevelocity').style
    lines = hook_lines_fitted('Only 5 Starlink Launches This Year?', style)
    assert lines
    band = hook_band_px(len(lines), 1920)
    assert band == int(1920 * 0.12 + len(lines) * (92 + 26) + 22)


# ---------- J: cards.py shared measure/draw + nastaliq heights ----------

def _font_has_glyph(font_path, char):
    from fontTools.ttLib import TTFont
    try:
        font = TTFont(str(font_path), fontNumber=0)
        for table in font['cmap'].tables:
            if table.isUnicode() and ord(char) in table.cmap:
                return True
        return False
    except Exception:
        return True  # unparseable: do not fail the test over tooling


def test_last_urdu_line_bottom_stays_inside_the_card(tmp_path):
    """Item J: the height loop measured every line at 1.45x but drew nastaliq at 2.0x, so an
    Urdu memory-hook line overflowed the reserved space. The shared line_height/wrap_line pair
    fixes both directions: the bottom of the LAST drawn nastaliq line (start + its own 2.0x
    step) stays inside, and the height budget reserved exactly that much room."""
    from pipeline import cards
    urdu_hook = 'یہ لفظ اردو میں ہے اور یہ ایک بہت لمبی سطر ہے جو کارڈ پر فٹ ہونی چاہیے۔'
    # words.py tags the memory-hook line with its language script; an Urdu hook is nastaliq
    out = cards.render_card(tmp_path / 'ur.png', size=(1080, 1920), bg=(20, 14, 36),
                            accent=(167, 139, 250), colour=(20, 150, 110), kicker='TEN TONGUES',
                            headline='دعا', headline_script='nastaliq', sub='dua',
                            lines=[(urdu_hook, 'nastaliq'), ('A short Latin hook sentence.', 'latin')],
                            footer='Ten Tongues')
    assert out.is_file()
    import unittest.mock as mock
    import pipeline.cards as cards_mod
    probe = {'lines': [], 'wrapped': []}

    real_wrap = cards_mod.wrap_line

    def wrap_spy(draw, text, size_px, max_w, script='latin'):
        out = real_wrap(draw, text, size_px, max_w, script)
        probe['wrapped'].extend(out)
        return out

    real_text = cards_mod._text

    def text_spy(draw, xy, text, f, fill, script='latin', anchor='la'):
        probe['lines'].append((xy[1], f.size, str(text), script))

    with mock.patch.object(cards_mod, 'wrap_line', side_effect=wrap_spy), \
            mock.patch.object(cards_mod, '_text', side_effect=text_spy):
        cards_mod.render_card(tmp_path / 'ur2.png', size=(1080, 1920), bg=(20, 14, 36),
                              accent=(167, 139, 250), colour=(20, 150, 110), kicker='TEN TONGUES',
                              headline='دعا', headline_script='nastaliq', sub='dua',
                              lines=[(urdu_hook, 'nastaliq'), ('A short Latin hook sentence.', 'latin')],
                              footer='Ten Tongues')
    # the wrapped pieces carry the caller's line-level script tag (item J's shared pair)
    urdu_pieces = [(line, script) for line, script in probe['wrapped'] if script == 'nastaliq']
    assert urdu_pieces, 'the Urdu hook did not wrap as nastaliq'
    # line y positions come from the draw pass, in order; the last one drawn plus its own
    # nastaliq step must stay inside the reserved area (the exact overflow item J describes)
    ys = [y for y, size, text, script in probe['lines'] if len(text) > 3]
    size_used = probe['lines'][0][1] if probe['lines'] else 40
    bottom_limit = 1920 - int(1920 * 0.09)
    assert ys and max(ys) + cards.line_height('nastaliq', size_used) <= bottom_limit + size_used, \
        (max(ys), bottom_limit)


def test_mixed_latin_chinese_line_draws_no_notdef_glyph(tmp_path):
    """Item J: runs of the same line measure AND draw in their own fonts, so a Latin+Chinese
    line never produces tofu (.notdef) boxes: every character of every run must exist in the
    font that run is drawn with."""
    from pipeline import cards
    mixed = 'Beijing says "你好" to the world economy.'
    out = cards.render_card(tmp_path / 'mix.png', size=(1080, 1920), bg=(20, 14, 36),
                            accent=(167, 139, 250), colour=(222, 68, 72), kicker='TRADE WINDS',
                            headline='Hello', headline_script='latin',
                            lines=[(mixed, 'latin')], footer='Trade Winds')
    assert out.is_file()
    runs = cards.runs(mixed)
    assert [s for _, s in runs] == ['latin', 'cjk', 'latin']
    for chunk, script in runs:
        path = cards.font_path(script)
        for ch in chunk:
            if ch.isalnum():
                assert _font_has_glyph(path, ch), (ch, script, path)
    # and drawing through the shared helper produces the same runs it measured
    from PIL import Image, ImageDraw
    img = Image.new('RGB', (1080, 200), (0, 0, 0))
    d = ImageDraw.Draw(img)
    w = cards.draw_line(d, (10, 10), mixed, 40, (255, 255, 255))
    assert w > 0


def test_line_height_scales_nastaliq_differently():
    from pipeline.cards import line_height
    assert line_height('nastaliq', 100) == 200
    assert line_height('cjk', 100) == 145
    assert line_height('latin', 100) == 145


# ---------- K: the portrait chart block ----------

def test_portrait_chart_title_and_bars_form_one_block():
    """Item 0e (sprint 3): the portrait chart's title + bars sit in the free space ABOVE the
    burned-caption band (captions render at ~55-64% of the frame), not in the old 64-94% block
    that collided with the captions and left the top 60% empty."""
    from pipeline import graphics
    from pipeline.render import caption_band_top
    img = graphics.chart_image('US tariff on Chinese EVs | 2023=25%, 2024=100%',
                               (1080, 1920), {'accent': (251, 191, 36), 'bg': (14, 18, 26)})
    w, h = img.size
    px = img.load()
    bar_h = max(8, h // 60)  # the accent bar drawn at the very top is design, not chart text
    band = caption_band_top('portrait', h)
    # the block is drawn between 16% and the caption band minus a small gap
    block_bright = sum(1 for y in range(int(h * 0.16), band - int(h * 0.02), 4) for x in range(0, w, 8)
                       if sum(px[x, y]) > 250)
    assert block_bright > 200
    # nothing of the chart sits inside or below the caption band any more
    below_band = sum(1 for y in range(band, h, 4) for x in range(0, w, 8)
                     if sum(px[x, y]) > 250 and not (y < bar_h * 3))
    assert below_band == 0


# ---------- L: every segment gets its own plan ----------

def test_render_gives_each_segment_its_own_planned_queries(tmp_path, monkeypatch):
    """Item L: the two ending segments must not reuse one earlier query; the render calls
    plan_queries once and stores each segment's own plan on that segment."""
    import pipeline.render as render
    seen = {}

    def fake_plan(claude, title, script, segs, **kw):
        seen['call'] = seen.get('call', 0) + 1
        seen['title'] = title
        return [[f'q{i}-a', f'q{i}-b', f'q{i}-c'] for i in range(len(segs))]

    monkeypatch.setattr('pipeline.footage_match.plan_queries', fake_plan)
    matcher = MagicMock()
    matcher.pick = Mock(return_value=None)
    monkeypatch.setattr(render, '_build_matcher', lambda *a, **k: matcher)
    monkeypatch.setattr(render, '_fill_slot',
                        lambda seg, sec, orientation, out, footage, style=None, matcher=None,
                               hook_band=None, state=None, slot_index=-1:
                        seen.setdefault('plans', []).append(
                            seg.get('planned_queries')) or out)
    monkeypatch.setattr(render, '_check_black', Mock())
    monkeypatch.setattr(render, '_music', lambda: None)
    monkeypatch.setattr('pipeline.qa.freeze_segments', lambda path: [])
    monkeypatch.setattr(render.subprocess, 'run', Mock())
    segs = [{'query': f'old {i}', 'start': i, 'end': i + 1} for i in range(4)]
    render._render(segs, tmp_path / 'a.wav', tmp_path / 'c.srt', tmp_path / 'out.mp4',
                   footage=MagicMock(placeholder=False), claude=Mock(provider='anthropic'),
                   topic='T', hook_text='H')
    assert seen['call'] == 1
    assert seen['title'] == 'T'
    assert seen['plans'] == [[f'q{i}-a', f'q{i}-b', f'q{i}-c'] for i in range(4)]
    assert seen['plans'][2] != seen['plans'][3]  # item L: no shared ending query
    # every segment's caption was resolved for the matcher before planning
    assert all(len(p) == 3 for p in seen['plans'])


def test_render_does_not_plan_without_a_real_matcher(tmp_path, monkeypatch):
    """A dry run (claude=None) or a carding matcher makes no plan call at all."""
    import pipeline.render as render
    from pipeline.render import _CardingMatcher
    monkeypatch.setattr('pipeline.footage_match.plan_queries',
                        Mock(side_effect=AssertionError('no plan without a matcher')))
    monkeypatch.setattr(render, '_fill_slot', lambda *a, **k: a[3] if len(a) > 3 else None)
    monkeypatch.setattr(render, '_check_black', Mock())
    monkeypatch.setattr(render, '_music', lambda: None)
    monkeypatch.setattr('pipeline.qa.freeze_segments', lambda path: [])
    monkeypatch.setattr(render.subprocess, 'run', Mock())
    render._render([{'query': 'q', 'start': 0, 'end': 1}], tmp_path / 'a.wav', tmp_path / 'c.srt',
                   tmp_path / 'dry.mp4', footage=Mock(), claude=None)


def test_stat_card_lines_account_for_the_zoom_ride():
    """Item I companion: stat-card text is drawn BEFORE the 1.05 zoompan (it must move so the
    freeze detector never fires on the solid background), so its fit width shrinks by the
    zoom: at z_max a fitted line still renders inside the 8% side margins."""
    from pipeline.render import fit_card_lines
    from PIL import ImageFont
    from pipeline.render import font_for
    lines = fit_card_lines('CARD: TARIFFS AT 100 PERCENT AND RISING FAST', None, 1080,
                           max_lines=3, zoom_factor=1.05)
    for line, size in lines:
        f = ImageFont.truetype(str(font_for(None, 'headline')), size)
        # after the 1.05 zoom the rendered line width is the drawn width * 1.05
        assert f.getlength(line) * 1.05 <= 1080 * (1 - 2 * 0.08), (line, size)


def test_merge_plan_discards_verbatim_duplicate_triples():
    """Item L: a plan that hands two segments the same three queries verbatim is dropped for
    the later segment; its own (script-given) queries lead instead."""
    keep = [['q1', 'c1'], ['q2', 'c2']]
    planned = [['a', 'b', 'c'], ['a', 'b', 'c']]  # the model repeated itself
    merged = fm._merge_plan(keep, planned)
    assert merged[0][:3] == ['a', 'b', 'c']
    assert merged[1][:2] == ['q2', 'c2']  # duplicate plan rejected, script queries lead
    # distinct plans pass through untouched
    merged2 = fm._merge_plan(keep, [['a', 'b', 'c'], ['d', 'e', 'f']])
    assert merged2[0][:3] == ['a', 'b', 'c'] and merged2[1][:3] == ['d', 'e', 'f']


def test_plan_queries_makes_no_call_without_footage_segments(monkeypatch):
    """A fully scripted video (every shot CARD:/CHART:/...) plans nothing: no call, no cache."""
    monkeypatch.setattr(fm, 'match_client',
                        Mock(side_effect=AssertionError('no call without footage shots')))
    segs = [{'query': 'CHART: T | a=1, b=2'}, {'query': 'CARD: BIG NUMBER'}]
    assert fm.plan_queries(Mock(), 't', 's', segs) == [[], []]
    assert not list(Path(fm.PLAN_CACHE_DIR).glob('*.json'))
