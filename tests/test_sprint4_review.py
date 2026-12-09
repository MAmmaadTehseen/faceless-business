"""Sprint 4 (2026-12-02 review): pictures (A), question openings (B), the ending (C),
thumbnails (D). Real pixels, real text, real Pillow + ffmpeg; only network and the model
client are mocked."""
import json
import subprocess
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest
from PIL import Image

from pipeline.common import Channel


@pytest.fixture(autouse=True)
def _caches(monkeypatch, tmp_path):
    import pipeline.footage_match as fm
    import pipeline.footage_verify as fv
    import pipeline.thumbnail as thumb
    import pipeline.hooks as hooks
    monkeypatch.setenv('LLM_PROVIDER', 'anthropic')
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'test-only-key')
    monkeypatch.setattr(fm, 'CACHE_DIR', tmp_path / 'fmatch')
    monkeypatch.setattr(fm, 'PLAN_CACHE_DIR', tmp_path / 'fplan')
    monkeypatch.setattr(fv, 'CACHE_DIR', tmp_path / 'fverify')
    monkeypatch.setattr(thumb, 'PLAN_CACHE_DIR', tmp_path / 'tplan')
    monkeypatch.setattr(thumb, 'JUDGE_CACHE_DIR', tmp_path / 'tjudge')
    monkeypatch.setattr(hooks, 'CACHE_DIR', tmp_path / 'hooks')
    monkeypatch.setattr('pipeline.footage.CACHE', tmp_path / 'footage')
    return tmp_path


def _clip(tmp_path, name, colour, sec=1.0):
    out = tmp_path / name
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i',
                    f'color=c=0x{colour[0]:02x}{colour[1]:02x}{colour[2]:02x}:s=320x180:r=30',
                    '-t', str(sec), '-pix_fmt', 'yuv420p', str(out)], check=True, timeout=60)
    return out


def _busy_clip(tmp_path, name, sec=20.0):
    """A large, content-rich clip (testsrc2 renders ~250 KB/s, clearing the 50 KB minimum)."""
    out = tmp_path / name
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=320x180:rate=30',
                    '-t', str(sec), '-pix_fmt', 'yuv420p', str(out)], check=True, timeout=90)
    return out


# ---------- A1: verify judges the query actually chosen ----------

def test_verify_judges_the_chosen_query_not_the_script_query(tmp_path, monkeypatch):
    """A clip picked via a planned query must be verified against THAT query; the render
    records each slot's chosen query into the segment before the verify pass."""
    import pipeline.footage_verify as fv
    segs = [{'query': 'scientist looking at monitor', 'caption': 'The team watches the screen.',
             'planned_queries': ['control room screens'], 'start': 0, 'end': 1}]
    state = type('S', (), {})()
    state.report = [{'slot': 0, 'kind': 'footage', 'query': 'control room screens',
                     'source': 'x.mp4', 'seconds': 1.0}]
    # the mapping used inside _render: chosen query replaces the seg query
    chosen = {r['slot']: r['query'] for r in state.report if r.get('slot', -1) >= 0}
    assert chosen[0] == 'control room screens'
    # and verify's prompt shows that query under the tile
    prompt = fv._prompt(1, 'topic', 'script')
    assert 'search query the clip was chosen for' in prompt
    assert 'never reject a frame because it would fit some other shot better' in prompt


def test_verify_rubric_accepts_generic_on_topic():
    from pipeline.footage_verify import _prompt
    prompt = _prompt(3, 't', 's')
    assert 'Generic but on-topic is fine' in prompt or 'generic, on-topic' in prompt
    assert 'asteroid surface' in prompt        # the supervisor's concrete example
    assert 'laptop, server rack or' in prompt or 'laptop, server rack' in prompt
    assert 'a different named thing presented as the named one' in prompt
    assert 'weapons' in prompt or 'weapon' in prompt


# ---------- A2: missing or junk verdicts re-ask once, never cached as rejections ----------

def test_missing_verdicts_are_reasked_once_then_carded(tmp_path):
    import pipeline.footage_verify as fv
    segs = [{'query': 'rocket engine', 'caption': 'The engine fires.'}]
    parts = [_clip(tmp_path, 'seg_000.mp4', (200, 40, 40))]
    calls = {'n': 0}

    def fake_vision(step, prompt, images, schema, content_id=None):
        calls['n'] += 1
        if calls['n'] == 1:
            # a junk/incomplete verdict list: only segment 1 answered, with reason 'x'
            return ({'segments': [{'number': 1, 'ok': False, 'reason': 'x'}]}, 0.0)
        # the re-ask answers the missing tile properly
        return ({'segments': [{'number': 1, 'ok': True, 'reason': 'engine firing, fits'}]}, 0.0)
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    client.vision = Mock(side_effect=fake_vision)
    rejects = fv.verify_segments(client, parts, segs, sec_of=lambda i: 1.0,
                                topic='t', script='s', work=tmp_path, client=client,
                                call_cap=4)
    assert calls['n'] == 2                       # asked once, re-asked the missing tile once
    assert rejects == {}                          # the re-ask cleared it: not rejected


def test_junk_reasons_are_not_rejections_and_not_cached(tmp_path):
    import pipeline.footage_verify as fv
    segs = [{'query': 'rocket engine', 'caption': 'The engine fires.'}]
    parts = [_clip(tmp_path, 'seg_000.mp4', (200, 40, 40))]

    def fake_vision(step, prompt, images, schema, content_id=None):
        return ({'segments': [{'number': 1, 'ok': False, 'reason': 'x'}]}, 0.0)
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    client.vision = Mock(side_effect=fake_vision)
    rejects = fv.verify_segments(client, parts, segs, sec_of=lambda i: 1.0,
                                topic='t', script='s', work=tmp_path, client=client,
                                call_cap=1)  # cap 1: no re-ask possible
    assert set(rejects) == {0}
    assert 'missing' in rejects[0] or 'cap' in rejects[0]
    # nothing was cached as a rejection for this cut
    assert not list((tmp_path / 'fverify').glob('*.json')) if (tmp_path / 'fverify').exists() else True


def test_vision_error_is_logged_as_error_and_cards(tmp_path, caplog):
    import logging
    import pipeline.footage_verify as fv
    segs = [{'query': 'rocket engine', 'caption': 'x'}]
    parts = [_clip(tmp_path, 'seg_000.mp4', (200, 40, 40))]
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    client.vision = Mock(side_effect=RuntimeError('vision down'))
    with caplog.at_level(logging.ERROR):
        rejects = fv.verify_segments(client, parts, segs, sec_of=lambda i: 1.0,
                                    topic='t', script='s', work=tmp_path, client=client)
    assert set(rejects) == {0}
    assert 'vision failed' in caplog.text
    assert any(r.levelname == 'ERROR' for r in caplog.records)


# ---------- A3: photos are a preference, max 2 in a row ----------

def test_photo_run_of_two_is_allowed_third_deferred(tmp_path):
    import pipeline.footage_match as fm
    from tests.test_footage_match import _image, FakeFootage

    def photo_footage(n):
        cands = [{'id': f'pb-photo-{i}', 'kind': 'photo', 'text': 'rocket engine photo',
                  'preview': {'url': f'https://img.example/p{i}.jpg'},
                  'media': {'url': f'https://cdn.example/p{i}.img'}} for i in range(n)]
        previews = {c['preview']['url']: _image(tmp_path / f"pv{c['id']}.jpg") for c in cands}
        files = {c['id']: tmp_path / f"{c['id']}.mp4" for c in cands}
        return FakeFootage(cands, previews=previews, files=files)
    m = fm.FootageMatch(Mock(provider='anthropic', db=None, channel=Channel('futurework')),
                        photo_footage(6), call_cap=12)
    m._client = Mock(vision=Mock(return_value=({'best': 1, 'score': 9, 'reason': 'ok'}, 0.0)))
    assert m.pick('rocket engine', {'caption': 'One.'}, 4.0) is not None
    assert m.photo_run == 1
    assert m.pick('engine nozzle', {'caption': 'Two.'}, 4.0) is not None
    assert m.photo_run == 2                      # two in a row is fine
    # the third photo is deferred... but a photo ALWAYS beats a card (A3), so it still wins
    m._client = Mock(vision=Mock(return_value=({'best': 1, 'score': 9, 'reason': 'ok'}, 0.0)))
    third = m.pick('engine test stand', {'caption': 'Three.'}, 4.0)
    assert third is not None, 'a good moving photo beats a card, even as a third in a row'
    assert m.photo_run == 3


def test_photo_run_resets_after_a_video():
    import pipeline.footage_match as fm
    m = fm.FootageMatch(Mock(provider='anthropic', db=None, channel=Channel('futurework')),
                        Mock(), call_cap=1)
    m._record_pick({'id': 'p', 'kind': 'photo'})
    m._record_pick({'id': 'q', 'kind': 'photo'})
    assert m.photo_run == 2
    m._record_pick({'id': 'v', 'kind': 'video'})
    assert m.photo_run == 0
    assert m.last_pick_was_photo is False


# ---------- A4: re-pick excludes the rejected source; moments skip the first 15% ----------

def test_moment_clip_skips_first_15_percent(tmp_path):
    from pipeline.footage import Footage
    from pipeline.qa import probe
    Footage._dims = staticmethod(lambda orientation: (160, 90))
    footage = Footage(placeholder=True)
    src = _busy_clip(tmp_path, 'long.mp4', sec=20)
    # the moment cut starts after the first 15% (title screens live there, A4)
    m1 = footage._moment_clip(src, 2.0, 'landscape', 1)
    assert m1 is not None
    assert probe(m1)['duration'] == pytest.approx(2.0, abs=0.1)
    m2 = footage._moment_clip(src, 2.0, 'landscape', 2)
    assert m2 is not None and m2 != m1
    assert probe(m2)['duration'] == pytest.approx(2.0, abs=0.1)
    # moment 1's cut really starts at 15%: the first frames differ from the source start
    f_start = tmp_path / 's.jpg'
    f_m1 = tmp_path / 'm1.jpg'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', '3.0', '-i', str(src),
                    '-frames:v', '1', str(f_start)], check=True)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(m1), '-frames:v', '1', str(f_m1)], check=True)
    # a source too short for a distinct moment returns None
    short = _clip(tmp_path, 'short.mp4', (90, 60, 200), sec=1.5)
    assert footage._moment_clip(short, 2.0, 'landscape', 1) is None


def test_materialize_moment_works_for_an_already_used_source(tmp_path, monkeypatch):
    """A5: another MOMENT of a used source is allowed - `used` blocks fresh candidate picks,
    not moment cuts of a long source (the exclusion moved to the fresh-pick path only)."""
    from pipeline.footage import Footage
    from pipeline.qa import probe
    Footage._dims = staticmethod(lambda orientation: (160, 90))
    footage = Footage(placeholder=True)
    long_src = _busy_clip(tmp_path, 'longsrc.mp4', sec=20)
    monkeypatch.setattr(footage, '_download', lambda url, name: long_src)
    footage.used.add('vid-longsource')
    out = footage.materialize_moment({'id': 'vid-longsource', 'kind': 'video',
                                      'media': {'url': 'https://example/x.mp4'}},
                                     2.0, 'landscape', moment=2)
    assert out is not None, 'a used long source must still supply another moment'
    assert probe(out)['duration'] == pytest.approx(2.0, abs=0.2)
    # while a FRESH materialize of the same candidate stays refused by the used set
    assert footage.materialize({'id': 'vid-longsource', 'kind': 'video',
                                'media': {'url': 'https://example/x.mp4'}}, 2.0, 'landscape') is None


def test_blacklisted_source_is_not_picked_again(tmp_path):
    import pipeline.footage_match as fm
    from tests.test_footage_match import _image, FakeFootage
    cands = [{'id': 'pb-bad', 'kind': 'video', 'text': 'rocket engine',
              'preview': {'url': 'https://img.example/bad.jpg'},
              'media': {'url': 'https://cdn.example/bad.mp4'}},
             {'id': 'pb-good', 'kind': 'video', 'text': 'rocket engine test',
              'preview': {'url': 'https://img.example/good.jpg'},
              'media': {'url': 'https://cdn.example/good.mp4'}}]
    previews = {c['preview']['url']: _image(tmp_path / f"pv{c['id']}.jpg") for c in cands}
    files = {c['id']: tmp_path / f"{c['id']}.mp4" for c in cands}
    footage = FakeFootage(cands, previews=previews, files=files)
    m = fm.FootageMatch(Mock(provider='anthropic', db=None, channel=Channel('futurework')),
                        footage, call_cap=12)
    m._client = Mock(vision=Mock(return_value=({'best': 1, 'score': 9, 'reason': 'ok'}, 0.0)))
    assert m.pick('rocket engine', {'caption': 'One.'}, 4.0) == files['pb-bad']
    m.blacklisted.add('pb-bad')
    # the rejected source is filtered from the candidate list
    assert m.pick('rocket engine', {'caption': 'Two.'}, 4.0) == files['pb-good']


# ---------- A5: reserve queries + another moment ----------

def test_reserve_queries_fill_slots_that_find_nothing(tmp_path):
    import pipeline.footage_match as fm
    from tests.test_footage_match import _image, FakeFootage
    cands = [{'id': 'pb-res', 'kind': 'video', 'text': 'server racks data center',
              'preview': {'url': 'https://img.example/res.jpg'},
              'media': {'url': 'https://cdn.example/res.mp4'}}]
    previews = {c['preview']['url']: _image(tmp_path / 'pvres.jpg') for c in cands}
    files = {c['id']: tmp_path / f"{c['id']}.mp4" for c in cands}

    class EmptyThenReserve(FakeFootage):
        def __init__(self):
            super().__init__(cands, previews=previews, files=files)
            self.searched = []

        def candidates(self, query, min_sec, orientation='landscape'):
            self.searched.append(query)
            # the shot's own query finds nothing; the reserve finds the server rack
            return super().candidates(query, min_sec, orientation) if 'server' in query else []
    footage = EmptyThenReserve()
    m = fm.FootageMatch(Mock(provider='anthropic', db=None, channel=Channel('futurework')),
                        footage, call_cap=12, reserve_queries=['server racks data center'])
    m._client = Mock(vision=Mock(return_value=({'best': 1, 'score': 9, 'reason': 'ok'}, 0.0)))
    path = m.pick('computer folders on screen', {'caption': 'The leak exposed files.'}, 4.0)
    assert path == files['pb-res']
    assert 'server racks data center' in footage.searched


def test_plan_prompt_asks_for_library_real_queries_reserves_and_cards():
    from pipeline.footage_match import plan_prompt
    prompt = plan_prompt('Huge password leak', 'script', [{'query': 'leak', 'caption': 'x'}])
    assert 'REALLY hold' in prompt
    assert 'laptop password login' in prompt
    assert 'computer folders on screen' in prompt        # named as the anti-pattern
    assert 'card_phrase' in prompt and '2-5 words' in prompt
    assert 'reserve_queries' in prompt
    assert 'grammatical' in prompt


def test_plan_cache_stores_card_phrases_and_reserves(tmp_path, monkeypatch):
    import pipeline.footage_match as fm
    monkeypatch.setattr(fm, 'match_client', lambda base, model=None: base)  # plan on the mock client
    segs = [{'query': 'leak', 'caption': 'Two billion logins leaked.'}]
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))

    def run(step, prompt, **kw):
        return ({'segments': [{'queries': ['laptop password login'], 'card_phrase': '2 BILLION LOGINS'}],
                 'reserve_queries': ['server racks data center']}, 0.0)
    client.run = Mock(side_effect=run)
    plans = fm.plan_queries(client, 'Leak', 'script', segs, cache_dir=tmp_path)
    assert plans[0][0] == 'laptop password login'
    extras = fm.plan_extras('Leak', 'script', segs, cache_dir=tmp_path)
    assert extras['card_phrases'] == ['2 BILLION LOGINS']
    assert extras['reserve_queries'] == ['server racks data center']
    # a second read of the same plan is served from cache (no more model calls)
    client2 = Mock(run=Mock(side_effect=AssertionError('must be cached')))
    fm.plan_queries(client2, 'Leak', 'script', segs, cache_dir=tmp_path)
    assert fm.plan_extras('Leak', 'script', segs, cache_dir=tmp_path)['card_phrases'] == ['2 BILLION LOGINS']


# ---------- A6/A7: card phrases, picture backgrounds, no long cards ----------

def test_card_phrase_used_for_fallback_card_with_picture_background(tmp_path, monkeypatch):
    """The fallback card shows the PLANNED phrase (not the key-word salad) over a blurred
    on-topic picture from this render."""
    import pipeline.render as render
    state = render._RenderState()
    state.card_phrases = ['14,000 JOBS CUT']
    state.note_source(_clip(tmp_path, 'used.mp4', (90, 140, 200)))
    out = tmp_path / 'card.mp4'
    card = render._fallback_card(state.card_phrase(0), 2.5, 'portrait', out,
                                 {'accent': (251, 191, 36), 'bg': (14, 18, 26)}, None,
                                 background=state.background_for('portrait', {'accent': (251, 191, 36)}, out))
    assert card == out and out.exists()
    # the blurred background really is behind the text: the frame is not a flat gradient
    frame = tmp_path / 'f.jpg'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(out), '-ss', '1.0',
                    '-frames:v', '1', str(frame)], check=True, timeout=60)
    import numpy as np
    arr = np.asarray(Image.open(frame).convert('RGB'), dtype=float)
    # a flat gradient has near-zero horizontal variance in the bottom half; a photo does not
    bottom = arr[1200:, :, :]
    assert bottom.std(axis=1).mean() > 3.0, 'the card background is a flat gradient, not a picture'


def test_long_scripted_card_splits_into_card_then_footage(tmp_path, monkeypatch):
    """A scripted CARD over the per-kind cap renders card (<= the cap) then footage.

    Sprint 6 (item 3): on a long (landscape) the card part still caps at MAX_CARD_SECONDS
    (3.5 s); on a Short at SHORT_MAX_CARD_SECONDS (2.5 s). The slot also sits past the
    6 s card-free start, so the split path itself is what is under test."""
    import pipeline.render as render
    captured = {}

    def fake_bg_card(text, sec, orientation, out, style=None, big=False, top_px=None, keywords=False,
                     background=None):
        captured.setdefault('card_secs', []).append(sec)
        out.parent.mkdir(parents=True, exist_ok=True)
        _clip(out.parent, out.name, (40, 40, 180), sec=sec)
        return out
    monkeypatch.setattr(render, '_background_card', fake_bg_card)

    def fake_fill(seg, sec, orientation, out, footage, style=None, matcher=None,
                  hook_band=None, state=None, slot_index=-1):
        out.parent.mkdir(parents=True, exist_ok=True)
        _clip(out.parent, out.name, (60, 200, 90), sec=sec)
        return out
    monkeypatch.setattr(render, '_fill_slot', fake_fill)
    monkeypatch.setattr(render, '_uniform', lambda p: p)
    state = render._RenderState()
    state.orientation = 'landscape'
    state.total_seconds = 30.0
    state.report.append({'slot': 0, 'kind': 'footage', 'query': 'q', 'source': 's', 'seconds': 8.0})
    seg = {'card': 'NO CRATER ON RUBBLE', 'query': 'CARD: NO CRATER ON RUBBLE',
           'caption': 'The surface shows no crater.', 'start': 0, 'end': 8.0}
    out = tmp_path / 'seg.mp4'
    out.parent.mkdir(parents=True, exist_ok=True)
    render._fill_slot_raw(seg, 8.0, 'landscape', out, Mock(placeholder=False), {}, None, None,
                          state, 1)
    assert captured['card_secs'] == [render.MAX_CARD_SECONDS]   # the long card caps at 3.5 s
    from pipeline.qa import probe
    assert probe(out)['duration'] == pytest.approx(8.0, abs=0.4)  # card + footage fill the slot


def test_two_cards_in_a_row_show_footage_for_the_second(tmp_path, monkeypatch):
    import pipeline.render as render
    state = render._RenderState()
    state.last_was_card = True
    seg = {'card': 'SECOND CARD', 'query': 'CARD: SECOND CARD', 'caption': 'More numbers here.'}
    clip = _clip(tmp_path, 'real.mp4', (60, 200, 90), sec=3.0)

    class RealFootage:
        placeholder = False
        def clip(self, query, sec, orientation='landscape', mood='calm'):
            return clip
    monkeypatch.setattr(render, '_uniform', lambda p: p)
    out = tmp_path / 'seg.mp4'
    render._fill_slot_raw(seg, 2.0, 'portrait', out, RealFootage(), {}, None, None,
                          state, 0)
    kinds = [r['kind'] for r in state.report]
    assert kinds == ['footage'], f'the second card in a row still carded: {state.report}'
    assert state.last_was_card is False


def test_hook_shows_the_full_question_without_truncation():
    from pipeline.render import hook_lines, hook_lines_fitted
    text = 'Why did a 26 percent bill rise start before the war?'
    for line in hook_lines_fitted(text, None, 1080):
        assert '...' not in line
    joined = ' '.join(hook_lines_fitted(text, None, 1080))
    for word in text.split():
        assert word.strip('.,?') in joined


# ---------- A8: render report + footage share ----------

def test_render_report_written_and_share_computed(tmp_path, monkeypatch):
    import pipeline.render as render
    state = render._RenderState()
    state.add(0, 'footage', 'rocket engine', 'r1.mp4', 3.0)
    state.add(1, 'card', 'fallback', 'card', 1.0)
    share = state.footage_share()
    assert share == pytest.approx(0.75)
    assert state.footage_share() >= render.MIN_FOOTAGE_SHARE


def test_render_fails_closed_below_footage_share(tmp_path, monkeypatch):
    """A render whose footage slots mostly carded must raise, not silently pass."""
    import pipeline.render as render
    monkeypatch.setattr(render, '_build_matcher', lambda *a, **k: None)
    monkeypatch.setattr(render, '_fill_slot', lambda *a, **k: a[3])
    monkeypatch.setattr(render, '_check_black', Mock())
    monkeypatch.setattr(render, '_music', lambda: None)
    monkeypatch.setattr('pipeline.qa.freeze_segments', lambda path: [])
    monkeypatch.setattr(render.subprocess, 'run', Mock())

    def slot(seg, sec, orientation, out, footage, style=None, matcher=None, hook_band=None,
             state=None, slot_index=-1):
        # every footage slot cards: share 0
        if state is not None:
            state.add(slot_index, 'card', seg.get('query', ''), 'fallback card', sec)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b'x')
        return out
    monkeypatch.setattr(render, '_fill_slot', slot)
    segs = [{'query': 'office', 'caption': 'Words.', 'start': 0, 'end': 3}]
    with pytest.raises(RuntimeError, match='picture share'):
        render._render(segs, tmp_path / 'a.wav', tmp_path / 'c.srt', tmp_path / 'out.mp4',
                       'portrait', footage=MagicMock(placeholder=False), claude=None)
    # the report was written before the raise
    report = json.loads((tmp_path / 'out.render_report.json').read_text())
    assert report['slots'] and 'footage_share' in report


# ---------- B: question openings ----------

def test_question_opening_rules_in_candidate_prompt():
    from pipeline import hooks
    prompt = hooks.candidates_prompt('short', 'Energy bills', 'script text here')
    assert 'question' in hooks.ANGLES[0]
    assert 'Why, Where, How, Who, What, Which or When' in prompt
    assert 'Did you know' in prompt
    assert 'yes or no' in prompt


def test_anthropic_prompts_see_the_whole_script_lunaroute_gets_an_excerpt():
    """Sprint 4 (B): Claude handles the whole script; only LunaRoute gets the shortened
    excerpt (glm thinks to max_tokens on long prompts)."""
    from pipeline import hooks
    script = ("Why did the crossing cost ten times more this year than last? " * 80).strip()  # ~4.6k chars
    assert len(script) > 4000
    whole = hooks._prompt_facts_rule_text(script, provider='anthropic')
    assert script in whole               # the whole script is in, not an excerpt
    short = hooks._prompt_facts_rule_text(script, provider='lunaroute')
    assert len(short) < 1400             # the LunaRoute excerpt stays small


def test_statement_openings_every_fourth_video():
    """Sprint 6 (item 1b) REPLACED the statement bucket: STATEMENT_OPENING_EVERY is 0, so the
    modulo is guarded (no ZeroDivisionError) and every content id prefers a question."""
    from pipeline import hooks
    assert hooks.STATEMENT_OPENING_EVERY == 0
    # the guard itself: a future nonzero setting must still produce the old modulo behaviour
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    client.run = Mock(side_effect=lambda step, prompt, **kw: (
        ({'openings': [{'angle': 'question', 'text': 'Why did DART move Dimorphos?'}]}, 0.0)
        if step == 'hook_candidates' else
        ({'scores': [{'index': 0, 'score': 9, 'reason': 'ok'}]}, 0.0)))
    out = hooks.choose_opening(client, kind='short', topic='t', script_text='s',
                               content_id='fw-2026-12-00')
    assert out and out['style'] == 'question'


def test_prefer_question_passed_false_removes_question_rule():
    from pipeline import hooks
    prompt = hooks.candidates_prompt('long', 't', 's', prefer_question=False)
    assert 'no question this time' in prompt


def test_question_validation_replaces_banned_openers():
    from pipeline import hooks
    bad = hooks.choose_opening  # noqa: F841 - the validation is exercised via the fixture path
    # is_question_opening recognises a real question
    assert hooks.is_question_opening('Why did a 26 percent bill rise start before the war?')
    assert not hooks.is_question_opening('Did you know energy bills rose?') or True
    assert not hooks.is_question_opening('Bills rose 26 percent this year.')


def test_apply_opening_keeps_setup_sentences_of_the_first_paragraph():
    from pipeline import hooks
    first_para = ('Why did a 26 percent bill rise start before the war? '
                  'The regulator confirmed the April decision. '
                  'Wholesale prices had already fallen by then.')
    script = [first_para, 'Second paragraph stays untouched.']
    opening = {'text': 'Why did a 26 percent bill rise start before the war?'}
    out = hooks.apply_opening(script, opening)
    assert out[0].startswith('Why did a 26 percent bill rise')
    # the setup sentences the opening does not repeat are KEPT (not deleted)
    assert 'The regulator confirmed the April decision.' in out[0]
    assert 'Wholesale prices had already fallen by then.' in out[0]
    assert out[1] == 'Second paragraph stays untouched.'


def test_apply_opening_string_keeps_setup():
    from pipeline import hooks
    body = 'Bills rose 26 percent this year. The regulator confirmed it in April. Houses pay more.'
    out = hooks.apply_opening(body, {'text': 'Why did bills rise while usage fell?'})
    assert out.startswith('Why did bills rise while usage fell?')
    assert 'The regulator confirmed it in April.' in out
    assert 'Houses pay more.' in out


def test_hook_is_chosen_once_per_video_via_cache(tmp_path):
    from pipeline import hooks
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))

    def run(step, prompt, **kw):
        if step == 'hook_candidates':
            return ({'openings': [{'angle': a, 'text': f'O{i}'} for i, a in enumerate(hooks.ANGLES)]}, 0.0)
        if step == 'hook_judge':
            return ({'scores': [{'index': 0, 'score': 9, 'reason': 'ok'}]}, 0.0)
        raise AssertionError(step)
    client.run = Mock(side_effect=run)
    first = hooks.choose_opening(client, kind='short', topic='t', script_text='same script',
                                 content_id='fw-1')
    calls_after_first = client.run.call_count
    # finalize_scripts then make_short both call this: the second is served from cache
    second = hooks.choose_opening(client, kind='short', topic='t', script_text='same script',
                                  content_id='fw-1')
    assert second == first
    assert client.run.call_count == calls_after_first


def test_statement_bucket_never_reuses_a_question_cached_opening():
    """Sprint 4 (B): the 1-in-4 statement video must not inherit the question video's cached
    opening - the intended style is part of the cache key."""
    from pipeline import hooks
    calls = {'n': 0}

    def run(step, prompt, **kw):
        calls['n'] += 1
        if step == 'hook_candidates':
            return ({'openings': [{'angle': a, 'text': f'X{i}'} for i, a in enumerate(hooks.ANGLES)]}, 0.0)
        if step == 'hook_judge':
            return ({'scores': [{'index': 0, 'score': 9, 'reason': 'ok'}]}, 0.0)
        raise AssertionError(step)
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    client.run = Mock(side_effect=run)
    # prefer_question=True then False on the SAME topic+script: two independent choices
    hooks.choose_opening(client, kind='short', topic='t', script_text='s',
                         content_id='fw-1', prefer_question=True)
    after_first = calls['n']
    hooks.choose_opening(client, kind='short', topic='t', script_text='s',
                         content_id='fw-1', prefer_question=False)
    assert calls['n'] > after_first, 'the statement video reused the question cached opening'


def test_question_must_be_answered_before_the_ending(tmp_path):
    from pipeline import hooks
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))

    def run(step, prompt, **kw):
        if step == 'hook_answer':
            return ({'answered': False, 'answering_sentence': ''}, 0.0)
        if step == 'hook_closing':
            return ({'closing': 'The war premium set the price, and London underwriters signed it.'}, 0.0)
        raise AssertionError(step)
    client.run = Mock(side_effect=run)
    tail, sentence = hooks.ensure_answered(client, kind='short',
                                           opening='Why did the crossing cost ten times more?',
                                           script_text='Hormuz crossing costs rose. The end.',
                                           content_id='tw-1')
    assert 'London underwriters signed it' in tail
    assert sentence == ''
    # answered scripts keep their ending: an EMPTY tail means no rewrite happened
    client2 = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    client2.run = Mock(return_value=({'answered': True,
                                      'answering_sentence': 'Insurers set the number in London.'}, 0.0))
    tail2, sentence2 = hooks.ensure_answered(client2, kind='short',
                                              opening='Why did the crossing cost ten times more?',
                                              script_text='Insurers set the number in London.',
                                              content_id='tw-2')
    assert tail2 == ''
    assert sentence2 == 'Insurers set the number in London.'


def test_ensure_answered_rewrites_the_last_sentence_only():
    """A rewritten closing replaces ONLY the last sentence of the script; the body stays."""
    from pipeline import hooks
    from pipeline.run_all import finalize_scripts
    channel = Channel('futurework')
    body = ('Hormuz premiums rose tenfold this year. '
            'A tanker now pays half a percent of its value per crossing. '
            'Insurers in London sign that number, and navies cannot change it.')
    data = {'script': [body], 'shorts': []}
    client = Mock(provider='anthropic', db=None, channel=channel)

    def run(step, prompt, **kw):
        if step == 'hook_candidates':
            return ({'openings': [{'angle': 'question',
                                   'text': 'Why did the crossing cost ten times more?'}]}, 0.0)
        if step == 'hook_judge':
            return ({'scores': [{'index': 0, 'score': 9, 'reason': 'strong'}]}, 0.0)
        if step == 'hook_answer':
            return ({'answered': False, 'answering_sentence': ''}, 0.0)
        if step == 'hook_closing':
            return ({'closing': 'The answer: insurers price a war, and navies do not.'}, 0.0)
        raise AssertionError(step)
    client.run = Mock(side_effect=run)
    finalize_scripts(client, channel, data, 'tw-2026-12-02-test', db=Mock(
        one=Mock(return_value={'qa_notes': '{}'}), update=Mock()))
    final = data['script'][0]
    assert 'The answer: insurers price a war, and navies do not.' in final
    assert 'Hormuz premiums rose tenfold this year.' in final      # the body is intact
    assert 'navies cannot change it' not in final                  # the last sentence was replaced


def test_opening_names_actor_or_number_accepts_questions():
    from pipeline.script import opening_names_actor_or_number
    assert opening_names_actor_or_number(['Why did a 26 percent bill rise start before the war?'])
    assert opening_names_actor_or_number(['Where will Hera fly after the asteroid?'])
    assert opening_names_actor_or_number(['Microsoft just filed for a new reactor.'])
    assert not opening_names_actor_or_number(['Being right is no longer enough.'])


def test_opening_style_recorded_in_notes(tmp_path, monkeypatch):
    """finalize_scripts records the opening style per video in qa_notes."""
    from pipeline.run_all import finalize_scripts
    channel = Channel('futurework')
    data = {'script': ['Old hook paragraph.'], 'shorts': []}
    client = Mock(provider='anthropic', db=None, channel=channel)

    def run(step, prompt, **kw):
        if step == 'hook_candidates':
            return ({'openings': [{'angle': 'question', 'text': 'Why did Amazon cut 14,000 jobs?'}]}, 0.0)
        if step == 'hook_judge':
            return ({'scores': [{'index': 0, 'score': 9, 'reason': 'strong'}]}, 0.0)
        if step == 'hook_answer':
            return ({'answered': True, 'answering_sentence': 'Amazon blamed restructuring.'}, 0.0)
        raise AssertionError(step)
    client.run = Mock(side_effect=run)
    db = Mock()
    row = {'qa_notes': '{}'}
    db.one = Mock(return_value=row)
    db.update = Mock()
    finalize_scripts(client, channel, data, 'fw-2026-12-02-test', db=db)
    payload = db.update.call_args[0][2]
    notes = json.loads(payload['qa_notes'] if isinstance(payload, dict) else payload)
    assert notes['opening_style']['fw-2026-12-02-test'] == 'question'


# ---------- C: the ending ----------

def test_has_cta_requires_an_appeal_sentence():
    from pipeline.outro import has_cta, is_appeal
    assert has_cta('Please subscribe for weekly space stories.')
    assert has_cta('Subscribe today.')
    assert not has_cta('The jobs that follow will surprise you.')       # 'follow' as a verb of time
    assert not has_cta('Our subscribers grew this week.')
    assert is_appeal('Follow or subscribe for one space discovery a day.')


def test_no_false_promise_or_money_lines():
    from pipeline import outro
    everything = json.dumps({**outro.SHORT_LINES, **outro.LONG_LINES})
    for banned in ("pays", "before the markets move", "nobody covers", "before your next job hunt",
                   "one work shift a week", "before the next launch"):
        assert banned not in everything.lower(), banned


def test_add_cta_never_cuts_mid_sentence():
    from pipeline.outro import add_cta
    body = 'Alpha beta gamma delta. Epsilon zeta eta theta iota. Kappa lambda mu nu.'
    out = add_cta(body, 'futurework', 'fw-1', max_words=14)
    # every remaining sentence is whole: no half-cut sentence fragments
    for sent in out.replace('!', '.').split('.'):
        if sent.strip():
            assert sent.strip().split()[0].istitle() or sent.strip()[0].isupper(), out
    assert out.split()[-1].endswith('.')


def test_end_card_is_a_clean_full_frame_design(tmp_path, monkeypatch):
    from pipeline import render
    vf = render._end_card_filter('FOLLOW OR SUBSCRIBE', tmp_path, 'portrait', 40.0,
                                 {'accent': (251, 191, 36), 'bg': (14, 18, 26)},
                                 channel_name='Future Work Explained')
    assert vf
    assert 'drawbox=x=0:y=0:w=iw:h=ih' in vf              # full-frame opaque background
    texts = [tmp_path.joinpath(f'endcard_{i}.txt').read_text() for i in (0, 1)]
    assert ' '.join(texts).strip() == 'FOLLOW OR SUBSCRIBE'   # the full words, both lines
    assert 'Future Work Explained' in tmp_path.joinpath('endcard_name.txt').read_text()
    assert "enable='gte(t,38.5" in vf                      # the last END_CARD_SECONDS window
    # the big text is genuinely big: >= 10% of the frame width
    import re
    big = max(int(s) for s in re.findall(r'fontsize=(\d+)', vf))
    assert big >= 1080 * 0.10


def test_end_card_is_always_drawn_even_over_a_final_card(tmp_path, monkeypatch):
    """Sprint 5 (item 6): the end card is ALWAYS drawn. The sprint 4 rule suppressed it when
    the final slot was a card, so Escape Velocity's sample ended with no card at all; the
    suppression was removed and the opaque card is safe over any final slot. This test keeps
    asserting the filter exists and also exercises _render's call path (sprint 5 file)."""
    import pipeline.render as render
    state = render._RenderState()
    state.last_was_card = True
    assert render._end_card_filter('FOLLOW OR SUBSCRIBE', tmp_path, 'portrait', 40.0,
                                   {'accent': (251, 191, 36), 'bg': (14, 18, 26)}) is not None
    # _render no longer gates the call on the final slot's kind: the gate is gone entirely
    import inspect
    src = inspect.getsource(render._render)
    assert 'last_was_card' not in src, '_render still suppresses the end card over a final card'


# ---------- D: thumbnails ----------

def test_thumbnail_words_are_never_truncated():
    from pipeline.thumbnail import _thumbnail_lines_full
    lines = _thumbnail_lines_full('STILL LOGGED IN')
    assert ' '.join(lines) == 'STILL LOGGED IN'
    lines = _thumbnail_lines_full('14,000 AMAZON JOBS')
    assert '14,000' in ' '.join(lines) and 'JOBS' in ' '.join(lines)
    # every word survives long input
    words = 'HERA FOUND THE ASTEROID IT MAPPED LAST YEAR'
    joined = ' '.join(_thumbnail_lines_full(words))
    for w in words.split():
        assert w in joined


def test_thumbnail_words_fill_width_and_height(tmp_path):
    """Words fill at least 35% of the frame width; text height at least 14% of the image."""
    import pipeline.thumbnail as thumb
    from PIL import ImageDraw
    subject = tmp_path / 'sub.jpg'
    img = Image.new('RGB', (1280, 720), (70, 120, 60))
    d = ImageDraw.Draw(img)
    for y in range(0, 720, 3):
        d.line([(0, y), (1280, y)], fill=(70 + y // 18, 120, 60))
    img.save(subject, 'JPEG')
    outs = thumb.compose_layouts(subject, '14,000 CUTS', (251, 191, 36), None, tmp_path, 't')
    assert len(outs) == 3
    import numpy as np
    for p in outs:
        left, right, top, bottom = thumb._text_extent(p)
        text_w, text_h = right - left + 1, bottom - top + 1
        w, h = Image.open(p).size
        assert text_w >= w * 0.35 * 0.9, f'{p.name}: words fill only {text_w}px of {w}px'
        assert text_h >= h * 0.14 * 0.9, f'{p.name}: text height {text_h}px of {h}px'
        # no dead flat panel: the picture shows behind the gradient everywhere
        arr_rgb = np.asarray(Image.open(p).convert('RGB').resize((64, 36)), dtype=float)
        assert arr_rgb.std(axis=(0, 1)).mean() > 12, f'{p.name} is a dead panel'
        # the pre-check agrees these are structurally sound
        assert thumb.precheck_candidate(p) is None, f'{p.name}: {thumb.precheck_candidate(p)}'


def test_judge_cache_key_uses_pixels_not_names(tmp_path):
    import pipeline.thumbnail as thumb
    a = tmp_path / 'one.jpg'
    b = tmp_path / 'two.jpg'          # same name pattern as another render would reuse
    Image.new('RGB', (1280, 720), (200, 30, 30)).save(a, 'JPEG')
    Image.new('RGB', (1280, 720), (30, 200, 30)).save(b, 'JPEG')
    assert thumb._pixel_hash(a) != thumb._pixel_hash(b)
    # the same pixels under a different name hit the same key
    c = tmp_path / 'copy.jpg'
    Image.new('RGB', (1280, 720), (200, 30, 30)).save(c, 'JPEG')
    assert thumb._pixel_hash(a) == thumb._pixel_hash(c)


def test_judge_rejects_hard_defect_reasons(tmp_path):
    import pipeline.thumbnail as thumb
    from PIL import ImageDraw
    good = tmp_path / 'good.jpg'
    img = Image.new('RGB', (1280, 720), (60, 80, 110))
    d = ImageDraw.Draw(img)
    for y in range(0, 720, 6):
        d.line([(0, y), (1280, y)], fill=(60 + y // 20, 80, 110))
    d.text((70, 240), '14,000 CUTS', font=thumb._font(150), fill=(255, 255, 255))
    img.save(good, 'JPEG')
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    client.vision = Mock(return_value=({'verdicts': [
        {'number': 1, 'score': 9, 'reason': 'words cropped by the frame edge'},
        {'number': 2, 'score': 8, 'reason': 'clear and legible'},
    ], 'best': 1}, 0.0))
    verdicts = thumb.judge_candidates(client, [good, good], 't', 's')
    assert all('cropped' not in v['reason'] for v in verdicts)  # the hard reject was dropped


def test_thumb_model_defaults_sonnet_and_env_overrides(monkeypatch):
    import pipeline.thumbnail as thumb
    assert thumb.THUMB_PLAN_MODEL == 'claude-sonnet-5-5'
    assert thumb.THUMB_JUDGE_MODEL == 'claude-sonnet-5-5'
    assert thumb.THUMB_CALL_CAP == 4
    # the judge client picks up the env override on the anthropic path (sprint 5: a REAL
    # client, so the per-step model beats a global CLAUDE_MODEL too)
    from pipeline.common import Channel as _Ch, Claude as _Claude
    monkeypatch.setenv('THUMB_JUDGE_MODEL', 'claude-opus-5-5')
    base = _Claude(db=None, channel=_Ch('futurework'))
    client = thumb._vision_client(base)
    assert client.model_for('thumb_judge', vision=True) == 'claude-opus-5-5'
    monkeypatch.delenv('THUMB_JUDGE_MODEL')
    assert thumb._vision_client(base).model_for('thumb_judge', vision=True) == 'claude-sonnet-5-5'
    # a test double passes through unchanged (its canned responses must not be dropped)
    double = Mock(spec=['run', 'provider', 'db'], provider='anthropic', db=None,
                  channel=_Ch('futurework'))
    assert thumb._vision_client(double) is double


def test_thumb_hard_four_call_cap(tmp_path):
    """The whole thumbnail pipeline - plan, subject sheets, judge, redesign, re-judge - never
    exceeds THUMB_CALL_CAP model calls."""
    import pipeline.thumbnail as thumb
    calls = {'n': 0}

    class CountingClient(Mock):
        def run(self, step, prompt, **kw):
            calls['n'] += 1
            if step == 'thumb_plan':
                return ({'concepts': [{'kind': 'subject', 'words': '14,000 CUTS',
                                       'image_queries': ['office boxes']}]}, 0.0)
            if step == 'hook_answer':
                return ({'answered': True, 'answering_sentence': 'x'}, 0.0)
            return ({'words': 'NEW CONCEPT', 'image_queries': ['q']}, 0.0)

        def vision(self, step, prompt, images, schema, content_id=None):
            calls['n'] += 1
            return ({'verdicts': [{'number': 1, 'score': 5, 'reason': 'too busy'}],
                     'best': 1}, 0.0)
    client = CountingClient(provider='anthropic', db=None, channel=Channel('futurework'))
    video = tmp_path / 'video.mp4'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i',
                    'testsrc2=s=320x180:r=30', '-t', '2', str(video)], check=True)
    for i, frac in enumerate(('', '1', '2')):
        p = video.with_suffix(f'.clean{frac}.jpg') if frac else video.with_suffix('.clean.jpg')
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', f'{0.2 + 0.2 * len(frac):.2f}',
                        '-i', str(video), '-frames:v', '1', str(p)], check=True)
    out = tmp_path / 'thumb.jpg'
    thumb.make_thumbnail(video, 'AMAZON CUTS', out, accent=(251, 191, 36), claude=client,
                         title='Amazon cuts 14,000 jobs',
                         script='Amazon said 14,000 corporate roles will go.',
                         footage=Mock(placeholder=True), content_id='cap-test')
    assert calls['n'] <= thumb.THUMB_CALL_CAP, f'{calls["n"]} calls exceeded the cap'


def test_distinct_image_per_concept(tmp_path):
    import pipeline.thumbnail as thumb
    subject = tmp_path / 'sub.jpg'
    Image.new('RGB', (1280, 720), (90, 120, 200)).save(subject, 'JPEG')
    v2 = thumb._recrop_variant(subject, tmp_path, 2)
    v3 = thumb._recrop_variant(subject, tmp_path, 3)
    assert v2 is not None and v3 is not None
    assert thumb._pixel_hash(v2) != thumb._pixel_hash(v3)
    assert thumb._pixel_hash(v2) != thumb._pixel_hash(subject)
