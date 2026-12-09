"""Sprint 1: pictures must match the words (footage_match + candidates + hook overlap)."""
import json
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest
from PIL import Image

from pipeline import footage_match as fm
from pipeline.footage import Footage


@pytest.fixture(autouse=True)
def _cache_dir(monkeypatch, tmp_path):
    """Verdict/plan caches and preview downloads land in the test dir, never the real data/cache."""
    monkeypatch.setattr(fm, 'CACHE_DIR', tmp_path / 'fmatch')
    monkeypatch.setattr(fm, 'PLAN_CACHE_DIR', tmp_path / 'fplan')
    monkeypatch.setattr('pipeline.footage.CACHE', tmp_path / 'footage')
    return tmp_path


def _image(path, size=(320, 180), colour=(90, 120, 200)):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new('RGB', size, colour).save(path, 'JPEG')
    return path


class FakeFootage:
    """The candidate interface FootageMatch consumes, with no network."""

    def __init__(self, candidates, previews=None, files=None, placeholder=False):
        self.placeholder = placeholder
        self.candidates_map = {c['id']: c for c in candidates}
        self.searches = []
        self.previews = previews or {}
        self.files = files or {}
        self.used = set()
        self.materialized = []

    def candidates(self, query, min_sec, orientation='landscape'):
        self.searches.append((query, min_sec, orientation))
        return [dict(c) for c in self.searches and self.candidates_map.values()]

    def fetch_preview(self, preview):
        url = (preview or {}).get('url')
        if url not in self.previews:
            return None
        return self.previews[url]

    def materialize(self, cand, min_sec, orientation='landscape'):
        if cand['id'] in self.used:
            return None
        self.materialized.append(cand['id'])
        return self.files.get(cand['id'])


def _footage(footage_cls=FakeFootage, **kw):
    return footage_cls(**kw)


# ---------- cheap text filter ----------

def test_meaningful_words_and_overlap():
    q = fm.meaningful_words('password leak server')
    assert 'password' in q and 'leak' in q and 'the' not in q
    assert fm.text_overlap('password leak', 'hacker password on screen') is True
    assert fm.text_overlap('password leak', 'cows grazing meadow sunset') is False
    # naive plural/stem forms: 'logins' matches 'login'
    assert fm.text_overlap('stolen logins', 'login credentials') is True
    # numbers always count
    assert fm.text_overlap('dart 2022', 'mission 2022 impact') is True
    # a provider that returned no descriptive text cannot be pre-judged: passes to the picture check
    assert fm.text_overlap('rocket engine', '') is True
    assert fm.text_overlap('rocket engine', 'the a of') is False  # stopwords only -> no real words


# ---------- schema rules ----------

def test_schema_follows_structured_output_rules():
    """AGENTS.md: no minItems > 1, no maxItems anywhere; sprint 2 item A adds: NO minimum or
    maximum on any node - the Claude API answers HTTP 400 "For 'integer' type, property
    'minimum' is not supported" and every sprint 1 vision call failed on it. Limits live in the
    prompt and are clamped in code."""
    def walk(node):
        assert node.get('minItems', 0) <= 1, node
        assert 'maxItems' not in node, node
        assert 'minimum' not in node, node
        assert 'maximum' not in node, node
        assert set(node) <= {'type', 'properties', 'required', 'additionalProperties', 'items',
                             'enum', 'anyOf', 'description', 'title'}, node
        for child in node.get('properties', {}).values():
            walk(child)
        if 'items' in node:
            walk(node['items'])
    walk(fm.FOOTAGE_MATCH_SCHEMA)
    walk(fm.FOOTAGE_PLAN_SCHEMA)
    from pipeline.common import validate_output
    validate_output({'best': 2, 'score': 8, 'reason': 'shows the server'}, fm.FOOTAGE_MATCH_SCHEMA)
    validate_output({'best': -1, 'score': 0, 'reason': 'none'}, fm.FOOTAGE_MATCH_SCHEMA)  # -1 allowed
    # out-of-range values are clamped by _judge, not rejected by the schema
    validate_output({'best': 99, 'score': 42, 'reason': ''}, fm.FOOTAGE_MATCH_SCHEMA)
    with pytest.raises(ValueError):
        validate_output({'best': 1, 'score': 8}, fm.FOOTAGE_MATCH_SCHEMA)  # required reason
    # sprint 4 (A5/A6): the plan also carries each segment's card phrase and the video's
    # reserve queries
    validate_output({'segments': [{'queries': ['a', 'b', 'c'], 'card_phrase': '2 BILLION LOGINS'}],
                      'reserve_queries': ['server racks data center']}, fm.FOOTAGE_PLAN_SCHEMA)
    with pytest.raises(ValueError):
        validate_output({'segments': [{'queries': ['a']}]}, fm.FOOTAGE_PLAN_SCHEMA)  # reserve_queries required


def test_match_client_reuses_provider_and_defaults_to_haiku(monkeypatch):
    from pipeline.common import Channel
    monkeypatch.setenv('LLM_PROVIDER', 'anthropic')
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'test-only-key')
    ch = Channel('futurework')
    base = Mock(provider='anthropic', db=None, channel=ch)
    client = fm.match_client(base)
    assert client.model == 'claude-haiku-5-5'
    assert client.provider == 'anthropic'
    monkeypatch.setenv('FOOTAGE_MATCH_MODEL', 'claude-sonnet-5-5')
    assert fm.match_client(base).model == 'claude-sonnet-5-5'
    # the run client's db and channel are carried over (costs rows + persona stay correct)
    db = Mock(setting=lambda key, default=None: default, month_to_date_cost=lambda: 0.0, insert=lambda *a, **k: None)
    base = Mock(provider='anthropic', db=db, channel=ch)
    client = fm.match_client(base)
    assert client.db is db and client.channel is ch
    monkeypatch.delenv('ANTHROPIC_API_KEY')
    monkeypatch.delenv('FOOTAGE_MATCH_MODEL')


def test_match_client_keeps_lunaroute_step_model(monkeypatch):
    """lunaroute: no explicit model is forced, so the existing vision selection applies."""
    from pipeline.common import Channel
    monkeypatch.setenv('LLM_PROVIDER', 'lunaroute')
    monkeypatch.setenv('LUNAROUTE_API_KEY', 'test-only-key')
    base = Mock(provider='lunaroute', db=None, channel=Channel('futurework'))
    client = fm.match_client(base)
    assert client.model_for('footage_match', vision=True) == 'glm-5.3-vision'
    monkeypatch.setenv('LLM_MODEL_VISION', 'glm-5.3-vision-custom')
    assert client.model_for('footage_match', vision=True) == 'glm-5.3-vision-custom'
    monkeypatch.delenv('LLM_MODEL_VISION')


# ---------- contact sheet ----------

def test_contact_sheet_labels_tiles(tmp_path):
    imgs = [_image(tmp_path / f'p{i}.jpg', colour=(i * 40, 60, 90)) for i in range(12)]
    sheet = fm.contact_sheet(imgs, tmp_path / 'sheet.jpg')
    img = Image.open(sheet)
    # sprint 2 item D: one 4x3 sheet carries all 12 candidates
    assert img.size == (4 * 320, 3 * 180)
    assert sheet.suffix == '.jpg'
    # twelve distinct tiles -> the sheet is not one repeated image
    colours = set()
    for tx in range(4):
        for ty in range(3):
            px = img.getpixel((tx * 320 + 160, ty * 180 + 90))
            colours.add(px)
    assert len(colours) >= 8
    # an unreadable preview becomes a dark tile, not a crash
    bad = tmp_path / 'broken.jpg'
    bad.write_bytes(b'not an image')
    ok = fm.contact_sheet([bad, imgs[0]], tmp_path / 'sheet2.jpg')
    assert ok.is_file()


# ---------- FootageMatch.pick ----------

def _candidates(n=3, prefix='pb'):
    return [{'id': f'{prefix}{i}', 'kind': 'video', 'text': f'rocket engine {i} firing',
             'preview': {'url': f'https://img.example/{i}.jpg'},
             'media': {'url': f'https://cdn.example/{i}.mp4'}} for i in range(n)]


def _ready(tmp_path, n=3):
    cands = _candidates(n)
    previews = {c['preview']['url']: _image(tmp_path / f'pv{c["id"]}.jpg') for c in cands}
    files = {c['id']: tmp_path / f"{c['id']}.mp4" for c in cands}
    return FakeFootage(cands, previews=previews, files=files)


def _matcher(footage, verdict, cap=12):
    m = fm.FootageMatch(Mock(provider='anthropic'), footage, call_cap=cap)
    m._client = Mock(vision=Mock(return_value=(verdict, 0.0)))
    return m


def test_pick_accepts_high_score_and_materializes(tmp_path):
    footage = _ready(tmp_path)
    m = _matcher(footage, {'best': 2, 'score': 8, 'reason': 'tile 2 shows the engine firing'})
    path = m.pick('rocket engine', {'caption': 'The engine fires for nine seconds.'}, 4.0)
    assert path == footage.files['pb1']  # tile 2 -> candidate index 1
    assert footage.materialized == ['pb1']
    assert footage.used == {'pb1'}  # marks used: no repeat within one video
    prompt = m._client.vision.call_args.args[1]
    assert 'rocket engine' in prompt and 'The engine fires' in prompt
    assert m._client.vision.call_args.args[0] == 'footage_match'
    assert m._client.vision.call_args.args[3] == fm.FOOTAGE_MATCH_SCHEMA


def test_pick_rejects_low_score_and_tries_candidate_queries_in_render(tmp_path):
    footage = _ready(tmp_path)
    m = _matcher(footage, {'best': 1, 'score': 4, 'reason': 'generic clouds, not the subject'})
    assert m.pick('rocket engine', {'caption': 'The engine fires.'}, 4.0) is None
    assert footage.materialized == []  # nothing was downloaded


def test_pick_best_minus_one_rejects_all(tmp_path):
    footage = _ready(tmp_path)
    m = _matcher(footage, {'best': -1, 'score': 3, 'reason': 'none shows the subject'})
    assert m.pick('dart spacecraft', {'caption': 'DART hits the asteroid.'}, 4.0) is None
    assert not footage.materialized


def test_pick_uses_cache_and_costs_nothing_on_second_call(tmp_path):
    footage = _ready(tmp_path)
    m = _matcher(footage, {'best': 3, 'score': 9, 'reason': 'third tile matches'})
    assert m.pick('rocket engine', {'caption': 'The engine fires.'}, 4.0)
    assert m._client.vision.call_count == 1
    # second identical shot (a re-render or a repeated query): served from disk, no new call
    fresh = _ready(tmp_path)
    m2 = _matcher(fresh, {'best': 1, 'score': 0, 'reason': 'never called'})  # would be wrong
    path = m2.pick('rocket engine', {'caption': 'The engine fires.'}, 4.0)
    assert m2._client.vision.call_count == 0
    assert path == fresh.files['pb2']
    cache_files = list((tmp_path / 'fmatch').glob('*.json'))
    assert len(cache_files) == 1 and json.loads(cache_files[0].read_text())['ids'] == ['pb0', 'pb1', 'pb2']


def test_cache_key_covers_query_narration_and_ids():
    a = fm.cache_key('q', 'n', ['1'])
    assert a == fm.cache_key('q', 'n', ['1'])
    assert a != fm.cache_key('q2', 'n', ['1'])
    assert a != fm.cache_key('q', 'n2', ['1'])
    assert a != fm.cache_key('q', 'n', ['1', '2'])


def test_stale_cache_entry_for_changed_ids_is_ignored(tmp_path):
    """A cached verdict only applies to the exact candidate set it was written for."""
    footage = _ready(tmp_path)
    m = _matcher(footage, {'best': 1, 'score': 9, 'reason': 'ok'})
    m.pick('rocket engine', {'caption': 'The engine fires.'}, 4.0)
    key = fm.cache_key('rocket engine', 'The engine fires.', ['pb0', 'pb1', 'pb2'])
    path = m._cache_path(key)
    data = json.loads(path.read_text())
    data['ids'] = ['other', 'ids']
    data['chosen'] = 'other'
    path.write_text(json.dumps(data))
    fresh = _ready(tmp_path)
    m2 = _matcher(fresh, {'best': 1, 'score': 9, 'reason': 'ok'})
    assert m2.pick('rocket engine', {'caption': 'The engine fires.'}, 4.0) == fresh.files['pb0']
    assert m2._client.vision.call_count == 1  # the tampered entry did not apply


def test_pick_respects_call_cap_then_cards(tmp_path, caplog):
    caplog.set_level('INFO')
    footage = _ready(tmp_path)
    m = _matcher(footage, {'best': 1, 'score': 9, 'reason': 'ok'}, cap=1)
    assert m.pick('rocket engine', {'caption': 'a'}, 4.0)
    assert m.calls == 1
    assert m.pick('rocket engine', {'caption': 'b'}, 4.0) is None  # different narration -> new key
    assert 'call cap' in caplog.text
    assert m._client.vision.call_count == 1


def test_pick_on_vision_error_returns_none_never_unchecked_clip(tmp_path, caplog):
    caplog.set_level('WARNING')
    footage = _ready(tmp_path)
    m = fm.FootageMatch(Mock(provider='anthropic'), footage, call_cap=12)
    m._client = Mock(vision=Mock(side_effect=RuntimeError('vision backend down')))
    assert m.pick('rocket engine', {'caption': 'The engine fires.'}, 4.0) is None
    assert 'vision failed' in caplog.text
    assert not footage.materialized


def test_pick_on_bad_verdict_numbers_cards(tmp_path):
    footage = _ready(tmp_path)
    m = _matcher(footage, {'best': 'tile two', 'score': 'high', 'reason': 'x'})
    assert m.pick('rocket engine', {'caption': 'The engine fires.'}, 4.0) is None
    out_of_range = _matcher(footage, {'best': 99, 'score': 9, 'reason': 'x'})
    assert out_of_range.pick('rocket engine', {'caption': 'The engine fires.'}, 4.0) is None


def test_pick_filters_textless_overlap_before_the_call(tmp_path):
    """Candidates with no shared meaningful word never reach the vision call."""
    cands = [{'id': 'pb-cow', 'kind': 'video', 'text': 'cows grazing meadow sunset',
              'preview': {'url': 'https://img.example/cow.jpg'}, 'media': {'url': 'https://cdn.example/cow.mp4'}},
             {'id': 'pb-engine', 'kind': 'video', 'text': 'rocket engine test firing',
              'preview': {'url': 'https://img.example/eng.jpg'}, 'media': {'url': 'https://cdn.example/eng.mp4'}}]
    previews = {c['preview']['url']: _image(tmp_path / f"{c['id']}.jpg") for c in cands}
    files = {c['id']: tmp_path / f"{c['id']}.mp4" for c in cands}
    footage = FakeFootage(cands, previews=previews, files=files)
    m = _matcher(footage, {'best': 1, 'score': 9, 'reason': 'ok'})
    assert m.pick('rocket engine firing', {'caption': 'The engine fires.'}, 4.0) == files['pb-engine']
    prompt = m._client.vision.call_args.args[1]
    assert 'cows' not in prompt  # the cow never reached the sheet (its id/text are not in the prompt)
    assert 'shows 1 numbered' in prompt  # only the surviving candidate is numbered


def test_pick_skips_used_sources(tmp_path):
    footage = _ready(tmp_path, n=3)
    footage.used.add('pb0')
    m = _matcher(footage, {'best': 1, 'score': 9, 'reason': 'ok'})
    # tile 1 of the survivors is pb1: the used pb0 never comes back as a choice
    assert m.pick('rocket engine', {'caption': 'The engine fires.'}, 4.0) == footage.files['pb1']
    assert footage.materialized == ['pb1']
    # once a source is picked it cannot be picked again within the same video: the next
    # shot (new narration -> new key) can only ever return a different source, or none
    footage2 = _ready(tmp_path, n=2)
    m3 = _matcher(footage2, {'best': 1, 'score': 9, 'reason': 'ok'})
    assert m3.pick('rocket engine', {'caption': 'The engine fires.'}, 4.0) == footage2.files['pb0']
    assert m3.pick('rocket engine', {'caption': 'Later the second stage burns.'}, 4.0) != footage2.files['pb0']
    assert footage2.materialized.count('pb0') == 1


def test_pick_without_candidates_cards(tmp_path):
    footage = FakeFootage([], previews={}, files={})
    m = _matcher(footage, {'best': 1, 'score': 9, 'reason': 'ok'})
    assert m.pick('anything', {'caption': 'x'}, 4.0) is None
    assert m._client.vision.call_count == 0
    broken = FakeFootage([])
    broken.candidates = Mock(side_effect=RuntimeError('provider outage'))
    m2 = _matcher(broken, {'best': 1, 'score': 9, 'reason': 'ok'})
    assert m2.pick('anything', {'caption': 'x'}, 4.0) is None


def test_preview_failure_drops_only_that_candidate(tmp_path):
    cands = _candidates(3)
    previews = {c['preview']['url']: _image(tmp_path / f"pv{c['id']}.jpg") for c in cands[:2]}
    files = {c['id']: tmp_path / f"{c['id']}.mp4" for c in cands}
    footage = FakeFootage(cands, previews=previews, files=files)
    m = _matcher(footage, {'best': 3, 'score': 8, 'reason': 'third tile'})
    # best=3 refers to the third USABLE tile, but pb2's preview failed leaving 2 tiles: reject
    assert m.pick('rocket engine', {'caption': 'The engine fires.'}, 4.0) is None
    assert m._client.vision.call_count == 1
    # a verdict naming the second usable tile picks pb1; the sheet only had the two renderable
    # candidates, so tile numbering counts usable tiles, not raw search results
    m2 = _matcher(footage, {'best': 2, 'score': 8, 'reason': 'second tile'})
    assert m2.pick('rocket engine', {'caption': 'Another sentence entirely.'}, 4.0) == files['pb1']


def test_narration_prefers_caption_and_falls_back(tmp_path):
    from pipeline.render import _narration_for
    seg = {'caption': 'exact spoken words', 'text': 'other', 'query': 'q'}
    assert _narration_for(seg, [seg], 0) == 'exact spoken words'
    bare = {'query': 'the query'}
    segs = [bare, {'caption': 'neighbour words'}, bare]
    assert _narration_for(segs[0], segs, 0) == 'neighbour words'
    lonely = [{'query': 'only a query'}]
    assert _narration_for(lonely[0], lonely, 0) == 'only a query'


# ---------- Footage.candidates / materialize (mocked HTTP) ----------

def test_candidates_and_materialize_pexels_video(monkeypatch, tmp_path):
    footage = Footage(placeholder=True)
    footage.placeholder = False
    footage.key = 'k'
    footage.pb_key = None
    search = {'videos': [{'id': 7, 'duration': 9, 'image': 'https://img.example/7.jpg',
                          'video_files': [{'link': 'https://cdn.example/7_1280.mp4', 'width': 1280, 'file_type': 'video/mp4'},
                                          {'link': 'https://cdn.example/7_640.mp4', 'width': 640, 'file_type': 'video/mp4'}]}]}
    downloads = {}
    def fake_get(url, **kw):
        if 'videos/search' in url:
            return Mock(status_code=200, raise_for_status=lambda: None, json=lambda: search)
        return Mock(status_code=200, raise_for_status=lambda: None,
                   iter_content=lambda size: iter([b'x' * 60000]), __enter__=lambda s: s,
                   __exit__=lambda s, *a: False)
    monkeypatch.setattr('pipeline.footage.requests.get', fake_get)
    cands = footage.candidates('rocket engine', 8.0)
    assert len(cands) == 1
    assert cands[0]['id'] == 'v7' and cands[0]['kind'] == 'video'
    assert cands[0]['media']['url'] == 'https://cdn.example/7_1280.mp4'  # smallest >=1280 wide
    assert cands[0]['preview']['url'] == 'https://img.example/7.jpg'
    path = footage.materialize(cands[0], 8.0)
    assert path.is_file() and path.stat().st_size >= 60000
    assert cands[0]['id'] in footage.used
    assert footage.materialize(cands[0], 8.0) is None  # used: never repeats


def test_materialize_failure_does_not_mark_used(monkeypatch, tmp_path):
    footage = Footage(placeholder=True)
    footage.placeholder = False
    cand = {'id': 'v9', 'kind': 'video', 'media': {'url': 'https://cdn.example/9.mp4'}}
    def fail(url, **kw):
        raise OSError('connection lost')
    monkeypatch.setattr('pipeline.footage.requests.get', fail)
    assert footage.materialize(cand, 8.0) is None
    assert 'v9' not in footage.used
    # an unknown kind is refused, not guessed
    assert footage.materialize({'id': 'x', 'kind': 'hologram', 'media': {'url': 'u'}}, 8.0) is None
    assert footage.materialize({'id': 'y', 'kind': 'video', 'media': {}}, 8.0) is None


def test_clip_still_works_through_candidates(monkeypatch, tmp_path):
    """Footage.clip() keeps its contract for existing callers, now via the candidate path."""
    footage = Footage(placeholder=True)
    footage.placeholder = False
    footage.key = 'k'
    footage.pb_key = None
    search = {'videos': [{'id': 3, 'duration': 12, 'image': None,
                          'video_files': [{'link': 'https://cdn.example/3.mp4', 'width': 1920, 'file_type': 'video/mp4'}]}]}
    def fake_get(url, **kw):
        if 'videos/search' in url:
            return Mock(status_code=200, raise_for_status=lambda: None, json=lambda: search)
        return Mock(status_code=200, raise_for_status=lambda: None,
                   iter_content=lambda size: iter([b'y' * 70000]), __enter__=lambda s: s,
                   __exit__=lambda s, *a: False)
    monkeypatch.setattr('pipeline.footage.requests.get', fake_get)
    path = footage.clip('city street timelapse', 10.0)
    assert path is not None and path.is_file()
    assert footage.clip('city street timelapse', 10.0) is None  # source consumed


def test_placeholder_makes_no_calls():
    footage = Footage(placeholder=True)
    assert footage.candidates('anything', 5.0) == []
    out = footage.clip('anything', 5.0)
    assert out.is_file()  # placeholder colour clip still renders


def test_fetch_preview_downloads_and_caches(monkeypatch, tmp_path):
    footage = Footage(placeholder=True)
    footage.placeholder = False
    calls = []
    def fake_get(url, **kw):
        calls.append(url)
        return Mock(status_code=200, raise_for_status=lambda: None,
                    iter_content=lambda size: iter([b'j' * 5000]), __enter__=lambda s: s,
                    __exit__=lambda s, *a: False)
    monkeypatch.setattr('pipeline.footage.requests.get', fake_get)
    p1 = footage.fetch_preview({'url': 'https://img.example/a.jpg'})
    p2 = footage.fetch_preview({'url': 'https://img.example/a.jpg'})
    assert p1 == p2 and p1.is_file()
    assert calls.count('https://img.example/a.jpg') == 1  # second hit served from cache
    # a query string in the url does not leak into the cache file name
    q = footage.fetch_preview({'url': 'https://img.example/b.jpg?token=abc'})
    assert q.name.endswith('.jpg') and '?' not in q.name and '=' not in q.name
    assert footage.fetch_preview({}) is None
    assert footage.fetch_preview(None) is None


def test_candidates_interleave_providers_and_cap_at_twelve(monkeypatch, tmp_path):
    """One provider's long result list cannot crowd out the others; the sheet stays <= 12 tiles
    (sprint 2 item D: 4x3). NASA search items carry their own preview links[].href (item E):
    no per-hit /asset request happens during candidate search."""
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
        prefix = 'NASAN' if media == 'video' else 'NASAIMG'
        items = [{'data': [{'nasa_id': f'{prefix}{i}', 'title': f'clip {i}'}],
                  'links': [{'href': f'https://images.example/{prefix}{i}~thumb.jpg'},
                             {'href': f'https://images.example/{prefix}{i}~mobile.mp4'}]}
                 for i in range(20)]
        return Mock(status_code=200, raise_for_status=lambda: None,
                    json=lambda: {'collection': {'items': items}})
    monkeypatch.setattr('pipeline.footage.requests.get', fake_get)
    cands = footage.candidates('dart asteroid', 8.0)
    assert len(cands) == 12  # capped at one 4x3 contact sheet
    assert not asset_calls  # item E: previews came from the search item's links, no /asset hit
    kinds = [c['kind'] for c in cands]
    # round-robin: videos and photos alternate, neither provider hogs the sheet
    assert kinds[0] == 'nasa_video' and kinds[1] == 'nasa_photo'
    ids = [c['id'] for c in cands]
    assert len(set(ids)) == len(ids)
    # every candidate has a preview (the matcher's sheet needs one)
    assert all(c['preview']['url'] for c in cands)
    # a chosen NASA candidate resolves its asset only on materialize (item E): the search item
    # links carried the preview; the mp4 url comes from the /asset list at download time.
    picked = dict(cands[0])
    assert picked['media'] is not None  # this search item had a direct mp4 link
    monkeypatch.setattr(footage, '_download', _fake_download_factory(tmp_path))
    path = footage.materialize(picked, 8.0)
    assert path is not None and path.stat().st_size >= 50_000
    assert picked['id'] in footage.used
    # a candidate whose search item carried no direct file resolves the asset in materialize
    bare = {**picked, 'id': 'nasaNASAN99', 'media': None}
    assert footage.materialize(bare, 8.0) is not None
    assert any('/asset/' in u for u in asset_calls)


def _fake_download_factory(tmp_path):
    def fake_download(url, name):
        p = tmp_path / 'footage' / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b'x' * 60000)
        return p
    return fake_download


def test_pexels_used_ids_use_the_same_key_format(monkeypatch):
    """A materialized 'v7' must be excluded from later candidate lists for this Footage."""
    footage = Footage(placeholder=True)
    footage.placeholder = False
    footage.key = 'k'
    footage.pb_key = None
    footage.used.add('v7')
    search = {'videos': [
        {'id': 7, 'duration': 9, 'image': None,
         'video_files': [{'link': 'https://cdn.example/7.mp4', 'width': 1280, 'file_type': 'video/mp4'}]},
        {'id': 8, 'duration': 9, 'image': None,
         'video_files': [{'link': 'https://cdn.example/8.mp4', 'width': 1280, 'file_type': 'video/mp4'}]}]}
    monkeypatch.setattr('pipeline.footage.requests.get',
                        Mock(return_value=Mock(status_code=200, raise_for_status=lambda: None, json=lambda: search)))
    cands = footage.candidates('city street', 8.0)
    assert [c['id'] for c in cands] == ['v8']  # 'v7' is used and filtered with the string key


# ---------- render wiring ----------

def test_render_without_claude_keeps_previous_behaviour(tmp_path, monkeypatch):
    """No claude client (dry run) or a legacy Footage mock: no matcher, clip() used as before."""
    import pipeline.render as render
    footage = Mock(placeholder=False)
    footage.candidates = None  # legacy mock without the candidate interface
    monkeypatch.setattr(render, '_build_matcher', lambda *a, **k: None)
    seen = {}
    real_fill = render._fill_slot

    def spy(seg, sec, orientation, out, f, style=None, matcher=None, hook_band=None,
            state=None, slot_index=-1):
        seen['matcher'] = matcher
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b'x')
        return out

    monkeypatch.setattr(render, '_fill_slot', spy)
    monkeypatch.setattr(render, '_check_black', Mock())
    monkeypatch.setattr(render, '_music', lambda: None)
    monkeypatch.setattr('pipeline.qa.freeze_segments', lambda path: [])
    monkeypatch.setattr(render.subprocess, 'run', Mock())
    render._render([{'query': 'q', 'start': 0, 'end': 1}], tmp_path / 'a.wav',
                   tmp_path / 'c.srt', tmp_path / 'out.mp4', footage=footage)
    assert seen.get('matcher') is None


def test_render_builds_matcher_with_short_cap_for_portrait(tmp_path, monkeypatch):
    import pipeline.render as render
    built = {}
    real_build = render._build_matcher

    def spy(claude, footage, orientation, content_id=None, call_cap=None):
        m = real_build(claude, footage, orientation, content_id, call_cap)
        built['cap'] = m.call_cap if m else None
        built['orientation'] = orientation
        return m

    monkeypatch.setattr(render, '_build_matcher', spy)
    monkeypatch.setattr(render, '_fill_slot',
                        lambda seg, sec, orientation, out, *a, **k: out)
    monkeypatch.setattr(render, '_check_black', Mock())
    monkeypatch.setattr(render, '_music', lambda: None)
    monkeypatch.setattr('pipeline.qa.freeze_segments', lambda path: [])
    monkeypatch.setattr(render.subprocess, 'run', Mock())
    footage = MagicMock(placeholder=False)
    footage.candidates = lambda *a, **k: []
    for orientation, expected in (('portrait', fm.SHORT_MATCH_CALLS), ('landscape', fm.LONG_MATCH_CALLS)):
        built.clear()
        render._render([{'query': 'q', 'start': 0, 'end': 1}], tmp_path / 'a.wav',
                       tmp_path / 'c.srt', tmp_path / f'{orientation}.mp4', orientation=orientation,
                       footage=footage, claude=Mock(provider='anthropic'))
        assert built['cap'] == expected, orientation
    # no claude -> None; placeholder footage -> None; legacy Footage without candidates -> None
    assert render._build_matcher(None, MagicMock(placeholder=False), 'portrait') is None
    assert render._build_matcher(Mock(), MagicMock(placeholder=True), 'portrait') is None
    assert render._build_matcher(Mock(), Mock(placeholder=False, candidates=None), 'portrait') is None


def test_fill_slot_rejected_match_falls_to_candidate_query_then_card(tmp_path, monkeypatch):
    """A rejected primary query tries candidate_queries once, then cards - never an unchecked clip."""
    import pipeline.render as render
    src = tmp_path / 'src.mp4'
    _encode_colour(src)
    calls = []
    matcher = Mock(pick=Mock(side_effect=lambda query, seg, sec, o, extra_queries=None:
                             calls.append(query) or None))
    footage = Mock(placeholder=False)
    out = render._fill_slot({'query': 'rocket engine', 'candidate_queries': ['engine test'],
                             'caption': 'The engine fires.'}, 0.4, 'portrait',
                            tmp_path / 'slot.mp4', footage, {}, matcher)
    assert calls == ['rocket engine', 'engine test']  # primary rejected -> one candidate retry
    assert not footage.clip.called  # no unchecked clip behind the matcher's back
    assert out.with_suffix('.txt').exists()  # and then the branded key-words card


def test_fill_slot_accepts_matched_clip_without_clip_call(tmp_path):
    import pipeline.render as render
    src = tmp_path / 'src.mp4'
    _encode_colour(src, duration=1.2)
    matcher = Mock(pick=Mock(return_value=src))
    footage = Mock(placeholder=False)
    out = render._fill_slot({'query': 'rocket engine', 'caption': 'The engine fires.'}, 0.4,
                            'portrait', tmp_path / 'slot.mp4', footage, {}, matcher)
    assert out.is_file()
    assert not footage.clip.called


def _encode_colour(path, duration=0.5, size='160x90'):
    import subprocess
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i',
                    f'color=c=red:s={size}:r=30:d={duration}', '-t', str(duration),
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(path)], check=True, timeout=30)


# ---------- hook overlap (item 7) ----------

def test_hook_band_px_matches_hook_filter_geometry(tmp_path):
    from pipeline.render import _hook_filter, hook_band_px, hook_lines
    title = '2 BILLION LOGINS'
    lines = hook_lines(title, max_chars=15)
    vf = _hook_filter(title, tmp_path, 'portrait')
    assert vf is not None
    assert vf.count('drawtext=') == len(lines)
    # the band for those lines covers every hook box y the filter draws
    band = hook_band_px(len(lines), 1920)
    for i in range(len(lines)):
        assert 1920 * 0.12 + i * (92 + 26) < band
    assert band == int(1920 * 0.12 + len(lines) * (92 + 26) + 22)


def test_first_card_starts_below_hook_band(tmp_path, monkeypatch):
    """A first-segment CARD on a hooked Short draws its text below the hook band, not under it."""
    import pipeline.render as render
    captured = {}

    def fake_run(cmd, **kw):
        vf = cmd[cmd.index('-vf') + 1]
        if 'drawtext=' in vf:
            captured['vf'] = vf
        out = Path(cmd[-1])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b'')
        return 0

    monkeypatch.setattr(render.subprocess, 'run', fake_run)
    render._background_card('2 BILLION LOGINS', 2.5, 'portrait', tmp_path / 'card.mp4',
                            {'accent': (251, 191, 36), 'bg': (32, 32, 40)}, big=True, top_px=558)
    vf = captured['vf']
    import re as _re
    # drawtext y positions only (the accent drawbox's y=0 is the top bar, not text)
    y = [int(m) for m in _re.findall(r'drawtext=[^:]*:[^:]*:.*?y=(\d+)', vf)]
    assert y and all(v >= 558 for v in y), vf  # text starts at/below the band, hook box cannot cover it
    # without top_px the portrait stat card sits in the upper third AND its whole block
    # now ends above the burned-caption band (sprint 2 item 0a: '2 BILLION LOGINS' touched
    # the caption), so the y is a computed integer, not the legacy h*0.06 expression.
    captured.clear()
    render._background_card('2 BILLION LOGINS', 2.5, 'portrait', tmp_path / 'card2.mp4',
                             {'accent': (251, 191, 36), 'bg': (32, 32, 40)}, big=True)
    vf2 = captured['vf']
    ys2 = [int(m) for m in _re.findall(r'drawtext=[^:]*:[^:]*:.*?y=(\d+)', vf2)]
    band = render.caption_band_top('portrait', 1920)
    assert ys2 and max(ys2) < band, (ys2, band)  # block ends above the caption band
    assert max(ys2) < 1920 * 0.34               # still the upper third of the frame


def test_render_passes_hook_band_only_to_first_segment_and_drops_hook_over_unmovable(tmp_path, monkeypatch):
    import pipeline.render as render
    seen = []

    def fake_fill(seg, sec, orientation, out, footage, style=None, matcher=None, hook_band=None,
                  state=None, slot_index=-1):
        seen.append({'query': seg.get('query'), 'type': seg.get('type'), 'band': hook_band})
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b'x')
        return out

    monkeypatch.setattr(render, '_fill_slot', fake_fill)
    monkeypatch.setattr(render, '_check_black', Mock())
    monkeypatch.setattr(render, '_music', lambda: None)
    monkeypatch.setattr('pipeline.qa.freeze_segments', lambda path: [])
    runner = Mock()
    monkeypatch.setattr(render.subprocess, 'run', runner)

    hook = '2 BILLION LOGINS'
    # CARD first segment: the band reaches the card, and the hook is still drawn
    render.render([{'query': 'CARD: 2 BILLION LOGINS', 'start': 0, 'end': 2},
                   {'query': 'city street', 'start': 2, 'end': 4}],
                  tmp_path / 'v.wav', tmp_path / 'c.srt', tmp_path / 'hookcard.mp4',
                  'portrait', footage=Mock(), hook_text=hook)
    # '2 BILLION LOGINS' wraps to two 15-char lines: band = 0.12*1920 + 2*(92+26) + 22 = 488
    from pipeline.render import hook_band_px, hook_lines
    expected_band = hook_band_px(len(hook_lines(hook, max_chars=15)), 1920)
    assert seen[0]['band'] == expected_band
    assert seen[1]['band'] is None
    assert seen[0]['query'] == 'CARD: 2 BILLION LOGINS'  # the typed conversion happens in _fill_slot
    vf = _last_vf(runner)
    assert 'drawtext=' in vf  # hook burned

    # CHART first segment: layout cannot move, so no hook box at all
    seen.clear()
    runner.reset_mock()
    render.render([{'query': 'CHART: T | a=1, b=2', 'start': 0, 'end': 2},
                   {'query': 'city street', 'start': 2, 'end': 4}],
                  tmp_path / 'v.wav', tmp_path / 'c.srt', tmp_path / 'hookchart.mp4',
                  'portrait', footage=Mock(), hook_text=hook)
    assert seen[0]['band'] is None  # no hook band passed: nothing to move below
    vf = _last_vf(runner)
    assert 'drawtext=' not in vf  # the hook box is suppressed, the chart is never covered

    # no hook text: unchanged behaviour, no band anywhere
    seen.clear()
    render.render([{'query': 'CARD: 2 BILLION LOGINS', 'start': 0, 'end': 2}],
                  tmp_path / 'v.wav', tmp_path / 'c.srt', tmp_path / 'nohook.mp4',
                  'portrait', footage=Mock(), hook_text=None)
    assert seen[0]['band'] is None


def _last_vf(runner):
    for call in reversed(runner.call_args_list):
        cmd = call.args[0] if call.args else None
        if cmd and any(isinstance(x, str) and x.startswith('subtitles=') for x in cmd):
            return next(x for x in cmd if isinstance(x, str) and x.startswith('subtitles='))
    return ''


# ---------- Ten Tongues per-run font fallback (item 8) ----------

def test_mixed_script_lines_draw_per_run_even_when_first_char_is_cjk(tmp_path):
    """A line whose first non-Latin char is CJK still draws its Latin part with the Latin font.

    This is the regression behind the tofu boxes: the old code drew the whole line in one
    dominant-script font, so the second script in the sentence came out as empty boxes."""
    from pipeline import cards
    mixed = "水 is water: Taiwan writes it in traditional characters."
    runs = cards.runs(mixed)
    assert [s for _, s in runs] == ['cjk', 'latin']
    out = cards.render_card(tmp_path / 'card.png', size=(1080, 1920), bg=(20, 14, 36),
                            accent=(167, 139, 250), colour=(222, 68, 72), kicker='TEN TONGUES',
                            headline='水', headline_script='cjk', sub='shuǐ', sub2='/ˈʂweɪ/',
                            lines=[(mixed, 'latin')], footer='Ten Tongues')
    assert out.is_file()
    from PIL import Image
    img = Image.open(out)
    assert img.size == (1080, 1920)


def test_caption_band_reserved_on_portrait_cards(tmp_path):
    """Card paragraph text starts below the burned-caption band on portrait, above it on landscape."""
    from pipeline import cards
    img_probe = {}

    real_text = cards._text

    def spy(draw, xy, text, f, fill, script='latin', anchor='la'):
        real_text(draw, xy, text, f, fill, script, anchor)
        if len(text) > 12:  # line text, not chips/kicker
            img_probe.setdefault('y', []).append(xy[1])

    import pipeline.cards as cards_mod
    orig_render = cards_mod.render_card

    from unittest.mock import patch
    with patch.object(cards_mod, '_text', side_effect=spy):
        orig_render(tmp_path / 'p.png', size=(1080, 1920), bg=(20, 14, 36), accent=(167, 139, 250),
                    colour=(222, 68, 72), kicker='K', headline='水', headline_script='cjk',
                    lines=[('A long memory hook that wraps onto several lines on a portrait card. ' * 2, 'latin')])
    assert img_probe['y'] and min(img_probe['y']) >= 1920 * 0.64 - 1  # below the caption band
    img_probe.clear()
    with patch.object(cards_mod, '_text', side_effect=spy):
        orig_render(tmp_path / 'l.png', size=(1920, 1080), bg=(20, 14, 36), accent=(167, 139, 250),
                    colour=(222, 68, 72), kicker='K', headline='水', headline_script='cjk',
                    lines=[('A long memory hook that wraps onto several lines. ' * 2, 'latin')])
    assert img_probe['y'] and max(img_probe['y']) <= 1080 * (1 - 0.24)  # stays above landscape captions


def test_words_shorts_pass_their_narration_to_render(monkeypatch, tmp_path):
    """make_short forwards the run's claude client to render (picture matching on Shorts)."""
    import pipeline.shorts as shorts_mod
    captured = {}
    monkeypatch.setattr(shorts_mod, 'synthesize', lambda *a, **k: {
        'timings': [{'index': 0, 'start': 0, 'end': 1.2, 'words': []}], 'duration': 1.2,
        'audio': tmp_path / 'v.mp3', 'srt': tmp_path / 'v.srt'})
    monkeypatch.setattr(shorts_mod, 'render',
                        lambda segs, audio, srt, out, **kw: captured.update(kw) or out)
    data = {'script': 'One short script.', 'query': 'rocket engine', 'hook_title': 'Engine fires'}
    claude = Mock(provider='anthropic')
    shorts_mod.make_short(data, tmp_path, 'voice', Mock(), name='x', style={}, claude=claude)
    assert captured['claude'] is claude and captured['content_id'] == 'x'
    captured.clear()
    shorts_mod.make_short(data, tmp_path, 'voice', Mock(), name='x', style={})
    assert 'claude' not in captured or captured.get('claude') is None
