"""Sprint 5 (2026-12-02, fixes from the real sprint 4 samples in out/s4s/cs_*.jpg):

  1. QUESTION OPENINGS - when prefer_question is true only valid question candidates reach
     the judge, so the winner is a question (all three sprint 4 samples opened on a
     statement because the judge could pick any angle).
  2. NO REPEATS, REAL ANSWER - apply_opening drops body sentences that repeat the opening
     ('Researcher Jeremiah Fowler found it' twice, '32 minutes' twice); ensure_answered runs
     for Shorts too and a script never ends (before the follow line) on an unanswered question.
  3. CARDS - never two cards/charts in a row anywhere in a video, at most 20% of the video's
     time in cards+charts+fallback cards, scripted cards render over a blurred on-topic
     picture, and a scripted card applies to ONE slot only (five slots shared one spec).
  4. HONEST REPORT - the report names seconds per FINAL kind after all replacement, the share
     is (video + photo) / total excluding the end card, it fails closed under 0.75, and it is
     written as <stem>.render_report.json.
  5. WORSE PICTURES - the planner names real subjects (never metaphors/icons/symbols), the
     judge and verify reject icons, props, readable foreign text, map labels, cropped heads,
     letterboxed/black-bordered frames and wrong bodies; borders are detected in code and
     cropped or rejected.
  6. END CARD - always drawn (the suppression is gone), bigger Short end-card text.
  7. THUMBNAILS - words >= 14% of frame height and >= 45% of the block width or rejected
     before judging, text never covers the subject's focus, never repeats the title, plan and
     judge prompts demand a tension or surprise, sonnet per-step override even when CLAUDE_MODEL
     is set globally, the judge call stays reserved.

Real pixels, real text, real Pillow + ffmpeg where pictures are involved; only network and
the model client are mocked."""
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


@pytest.fixture(autouse=True)
def no_llm_network(monkeypatch):
    """Sprint 5 item 8: no test in this file may pay a real model retry ladder - any step that
    would reach a client gets a fast, explicit stub instead (the code under test is never the
    HTTP transport)."""
    import pipeline.common as common
    monkeypatch.setattr(common.time, 'sleep', lambda sec: None)
    return monkeypatch


@pytest.fixture()
def no_footage_plan(monkeypatch):
    """Render tests that do not assert on the plan: the plan call is stubbed so the offline
    anthropic client never burns its 15+30+45 s retry ladder (the 94 s sprint 4 tests)."""
    import pipeline.footage_match as fm
    monkeypatch.setattr(fm, 'plan_queries', lambda *a, **k: [[]])
    monkeypatch.setattr(fm, 'plan_extras',
                        lambda *a, **k: {'card_phrases': [], 'reserve_queries': []})
    return monkeypatch


def _clip(tmp_path, name, colour, sec=1.0, size='320x180'):
    out = tmp_path / name
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i',
                    f'color=c=0x{colour[0]:02x}{colour[1]:02x}{colour[2]:02x}:s={size}:r=30',
                    '-t', str(sec), '-pix_fmt', 'yuv420p', str(out)], check=True, timeout=60)
    return out


# ---------- item 1: question openings ----------

def test_question_bucket_sends_only_questions_to_the_judge():
    """All three sprint 4 samples opened with a statement because the judge may pick any
    angle. When prefer_question is true, only valid question candidates reach the judge and
    the winner MUST be a question."""
    from pipeline import hooks
    judged = {}

    def run(step, prompt, **kw):
        if step == 'hook_candidates':
            return ({'openings': [
                {'angle': 'question', 'text': 'Why did 14,000 Amazon jobs disappear in one month?'},
                {'angle': 'consequence', 'text': 'Amazon cut 14,000 corporate roles in one month.'},
                {'angle': 'contradiction', 'text': 'Amazon says AI helps workers, yet it cut 14,000 jobs.'},
            ]}, 0.0)
        if step == 'hook_judge':
            judged['list'] = prompt
            # the judge (adversarially) scores the statement highest
            return ({'scores': [{'index': 1, 'score': 10, 'reason': 'strongest'},
                                {'index': 0, 'score': 7, 'reason': 'weaker'}]}, 0.0)
        raise AssertionError(step)
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    client.run = Mock(side_effect=run)
    out = hooks.choose_opening(client, kind='short', topic='t', script_text='s',
                               content_id='fw-q1', prefer_question=True)
    assert out, 'a question opening must be chosen'
    assert hooks.is_question_opening(out['text']), f'the winner is a statement: {out}'
    assert out['style'] == 'question'
    # only the valid question candidate reached the judge
    assert 'Amazon cut 14,000 corporate roles in one month.' not in judged['list']
    assert 'Why did 14,000 Amazon jobs disappear' in judged['list']


def test_question_bucket_falls_back_to_statements_only_when_no_question_is_valid():
    """A statement is possible only when every question candidate was invalid AND the
    question-only retry (sprint 6 item 1b) also found no valid question."""
    from pipeline import hooks
    seen = {'retries': 0}

    def run(step, prompt, **kw):
        if step == 'hook_candidates':
            if 'ALL FIVE openings MUST be questions' in prompt:
                seen['retries'] += 1
                return ({'openings': [
                    {'angle': 'question', 'text': 'Did you know Amazon cut 14,000 jobs?'}]}, 0.0)
            return ({'openings': [
                {'angle': 'question', 'text': 'Did you know Amazon cut 14,000 jobs?'},   # banned
                {'angle': 'consequence', 'text': 'Amazon cut 14,000 roles, and AI wrote the memo.'},
            ]}, 0.0)
        if step == 'hook_judge':
            return ({'scores': [{'index': 0, 'score': 9, 'reason': 'ok'}]}, 0.0)
        raise AssertionError(step)
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    client.run = Mock(side_effect=run)
    out = hooks.choose_opening(client, kind='short', topic='t', script_text='s',
                               content_id='fw-q2', prefer_question=True)
    assert seen['retries'] == 1, 'a batch with no valid question must retry questions once first'
    assert out and out['style'] == 'statement', 'no valid question even after the retry: the statement stands'


def test_all_question_candidates_are_questions_in_the_prompt():
    """The candidate prompt asks for five QUESTION candidates (different question words)."""
    from pipeline import hooks
    prompt = hooks.candidates_prompt('short', 'Energy bills', 'script', prefer_question=True)
    assert 'EVERY opening is one spoken question' in prompt
    assert 'five DIFFERENT question words' in prompt
    assert 'Why, Where, How, Who, What, Which or When' in prompt


def test_valid_question_rejects_banned_and_statements():
    from pipeline import hooks
    assert hooks.valid_question('Why did bills rise 26 percent?')
    assert not hooks.valid_question('Did you know bills rose?')       # banned
    assert not hooks.valid_question('Have you ever wondered why?')    # banned
    assert not hooks.valid_question('Bills rose 26 percent.')         # statement
    assert not hooks.valid_question('Why bills rose')                 # no question mark


def test_statement_bucket_unchanged():
    """STATEMENT_OPENING_EVERY stays: a statement-bucket video still judges statements."""
    from pipeline import hooks
    seen = {}

    def run(step, prompt, **kw):
        if step == 'hook_candidates':
            seen['prompt'] = prompt
            return ({'openings': [{'angle': 'number',
                                   'text': 'Bills rose 26 percent before the war.'}]}, 0.0)
        if step == 'hook_judge':
            return ({'scores': [{'index': 0, 'score': 9, 'reason': 'ok'}]}, 0.0)
        raise AssertionError(step)
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    client.run = Mock(side_effect=run)
    out = hooks.choose_opening(client, kind='short', topic='t', script_text='s',
                               content_id='fw-q3', prefer_question=False)
    assert 'no question this time' in seen['prompt']
    assert out and out['style'] == 'statement'


def test_statement_opening_every_fourth_stays():
    """Sprint 6 (item 1b) REPLACED the 1-in-4 statement bucket: the owner wants every video
    to open with a question, so STATEMENT_OPENING_EVERY is 0 (= never) and the modulo is
    guarded. Every content id now prefers a question."""
    from pipeline import hooks
    assert hooks.STATEMENT_OPENING_EVERY == 0
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    prompts = []

    def run(step, prompt, **kw):
        prompts.append((step, prompt))
        if step == 'hook_candidates':
            return ({'openings': [{'angle': 'question',
                                   'text': 'Why did DART move Dimorphos?'}]}, 0.0)
        if step == 'hook_judge':
            return ({'scores': [{'index': 0, 'score': 9, 'reason': 'ok'}]}, 0.0)
        raise AssertionError(step)
    client.run = Mock(side_effect=run)
    for i in range(4):  # four different content ids: all four must prefer questions
        out = hooks.choose_opening(client, kind='short', topic='t', script_text=f's{i}',
                                    content_id=f'fw-2026-12-0{i}')
        assert out and out['style'] == 'question', f'content {i} did not open on a question: {out}'
    asked = [p for s, p in prompts if s == 'hook_candidates']
    assert len(asked) == 4, f'every video must ask for candidates: {len(asked)}'
    assert all('EVERY opening is one spoken question' in p for p in asked)


# ---------- item 2 (sprint 6: the weave replaces the dedupe) ----------

def test_apply_opening_splices_and_never_drops_a_sentence():
    """Sprint 6 (item 1a): the word-overlap dedupe is DELETED - it destroyed meaning on the
    real sprint 5 samples (the answer sentence 'debris pushed 2.7 times harder' was deleted,
    'That factor is the whole game' was spoken twice). apply_opening now SPLICES the opening
    in front and drops only a hook sentence the opening itself covers; every other sentence
    of the original script is kept verbatim - the sentence-level rewrite is hook_weave's job."""
    from pipeline import hooks
    script = ('Researcher Jeremiah Fowler found the leak. '
              'The database held two billion logins with no password. '
              'Researcher Jeremiah Fowler found it unencrypted. '
              'Fowler believes criminals built it from malware logs.')
    out = str(hooks.apply_opening(script, {'text': 'Why did 2 billion logins sit in an open database?'}))
    # nothing is dropped for word overlap: every original sentence survives the splice
    assert 'Fowler found the leak' in out
    assert 'two billion logins with no password' in out
    assert 'malware logs' in out
    assert out.startswith('Why did 2 billion logins sit in an open database?')


def test_apply_opening_drops_only_a_covered_hook_sentence():
    """A first sentence the opening itself states is replaced by the opening (a hook covered),
    never a content sentence below it."""
    from pipeline import hooks
    script = ('Two billion logins sat in an open database with no password at all. '
              'Researcher Jeremiah Fowler found the leak on 18 June.')
    out = str(hooks.apply_opening(script, {'text': 'Why did 2 billion logins sit in an open database?'}))
    assert out.startswith('Why did 2 billion logins sit in an open database?')
    assert 'sat in an open database with no password' not in out  # the covered hook sentence goes
    assert 'Fowler found the leak on 18 June.' in out               # the content stays


def test_apply_opening_keeps_list_paragraphs_intact_below_the_first():
    """Sprint 6 (item 1a): a list script's LATER paragraphs are never touched - the old code
    dropped sentences out of every paragraph for word overlap."""
    from pipeline import hooks
    script = ['Why did 14,000 Amazon jobs disappear in one month?',
              'Amazon cut 14,000 corporate jobs in one month. Managers went first.',
              'An internal memo named the reporting layer.']
    out = hooks.apply_opening(script, {'text': 'Why did 14,000 Amazon jobs disappear in one month?'})
    assert out[0].startswith('Why did 14,000 Amazon jobs disappear')
    assert out[1] == 'Amazon cut 14,000 corporate jobs in one month. Managers went first.'
    assert out[2] == 'An internal memo named the reporting layer.'


def test_ends_on_unanswered_question_and_drop():
    from pipeline import hooks
    body = ('Fowler found the database. The owner may be the last party you would expect. '
            'So who else copied two billion logins before it closed?')
    assert hooks.ends_on_unanswered_question(body)
    fixed = hooks.drop_trailing_question(body)
    assert not hooks.ends_on_unanswered_question(fixed)
    assert 'who else copied' not in fixed
    assert 'Fowler found the database.' in fixed
    # an answered closing statement is kept
    assert not hooks.ends_on_unanswered_question('The answer: criminals left the vault open.')
    assert not hooks.ends_on_unanswered_question('')


def test_ensure_answered_runs_for_shorts_in_finalize_scripts():
    """run_all.finalize_scripts must finish every child Short through hooks.finalize_short
    (the futurework Short ended on 'So who else copied two billion logins before it closed?'):
    ONE hook_weave call rewrites the whole narration so the question is ANSWERED after 60% of
    the words and the script never ends on a question."""
    from pipeline.run_all import finalize_scripts
    channel = Channel('futurework')
    short_script = ('Why did 2 billion logins sit in an open database? '
                    'Fowler found it unencrypted. '
                    'So who else copied two billion logins before it closed?')
    data = {'script': ['Long body paragraph one. Long body paragraph two.'], 'shorts': [
        {'script': short_script, 'hook_title': '2 billion logins', 'query': 'laptop'}]}
    client = Mock(provider='anthropic', db=None, channel=channel)
    steps = []

    def run(step, prompt, **kw):
        steps.append(step)
        if step == 'hook_candidates':
            return ({'openings': [{'angle': 'question',
                                   'text': 'Why did 2 billion logins sit in an open database?'}]}, 0.0)
        if step == 'hook_judge':
            return ({'scores': [{'index': 0, 'score': 9, 'reason': 'strong'}]}, 0.0)
        if step == 'hook_weave':
            assert 'answering' in prompt or 'answer' in prompt, 'the weave must answer the question'
            return ({'script': 'Why did 2 billion logins sit in an open database? '
                               'Fowler found it unencrypted in plain text. '
                               'The answer: criminals built the vault and left it open.',
                     'answer_sentence': 'The answer: criminals built the vault and left it open.'}, 0.0)
        raise AssertionError(step)
    client.run = Mock(side_effect=run)
    finalize_scripts(client, channel, data, 'fw-s5', db=Mock(
        one=Mock(return_value={'qa_notes': '{}'}), update=Mock()))
    text = data['shorts'][0]['script']
    assert 'hook_weave' in steps, 'the Short never went through the weave'
    assert 'criminals built the vault and left it open.' in text
    assert not hooks_ends_on_question(text), f'the Short still ends on a question: {text}'


def hooks_ends_on_question(text):
    from pipeline import hooks, outro
    body = outro.strip_existing_cta(text)
    return hooks.ends_on_unanswered_question(body)


def test_short_never_ends_on_unanswered_question_when_answer_fails():
    """When the weave fails validation, the ORIGINAL script is kept untouched (dropping only a
    trailing question) - never a half-rewritten narration."""
    from pipeline.run_all import finalize_scripts
    channel = Channel('futurework')
    short_script = ('Why did 2 billion logins sit in an open database? '
                    'Fowler found it unencrypted. '
                    'So who else copied two billion logins before it closed?')
    data = {'script': ['Long body one. Long body two.'],
            'shorts': [{'script': short_script, 'hook_title': 't', 'query': 'laptop'}]}
    client = Mock(provider='anthropic', db=None, channel=channel)

    def run(step, prompt, **kw):
        if step == 'hook_candidates':
            return ({'openings': [{'angle': 'question',
                                   'text': 'Why did 2 billion logins sit in an open database?'}]}, 0.0)
        if step == 'hook_judge':
            return ({'scores': [{'index': 0, 'score': 9, 'reason': 'strong'}]}, 0.0)
        if step == 'hook_weave':
            # a weave that loses the script's number fails validation twice
            return ({'script': 'Why did 2 billion logins sit in an open database? '
                               'The vault was wide open.',
                     'answer_sentence': ''}, 0.0)
        raise AssertionError(step)
    client.run = Mock(side_effect=run)
    finalize_scripts(client, channel, data, 'fw-s5b', db=Mock(
        one=Mock(return_value={'qa_notes': '{}'}), update=Mock()))
    text = data['shorts'][0]['script']
    assert 'who else copied' not in text, f'the unanswered question survived: {text}'
    assert 'Fowler found it unencrypted.' in text, f'the original script was not kept: {text}'
    assert text.rstrip().endswith('.'), 'the CTA stays the last thing spoken'


def test_make_short_drops_a_trailing_unanswered_question(tmp_path, monkeypatch):
    """End to end through make_short (the render entry): the weave lands and the trailing
    question never reaches TTS."""
    import pipeline.shorts as shorts_mod
    from pipeline.footage import Footage
    channel = Channel('futurework')
    captured = {}

    def run(step, prompt, **kw):
        if step == 'hook_candidates':
            return ({'openings': [{'angle': 'question',
                                   'text': 'Why did 2 billion logins sit in an open database?'}]}, 0.0)
        if step == 'hook_judge':
            return ({'scores': [{'index': 0, 'score': 9, 'reason': 'strong'}]}, 0.0)
        if step == 'hook_weave':
            return ({'script': 'Why did 2 billion logins sit in an open database? '
                               'Fowler found it unencrypted in plain text. '
                               'The answer: criminals left the vault open.',
                     'answer_sentence': 'The answer: criminals left the vault open.'}, 0.0)
        raise AssertionError(step)
    client = Mock(provider='anthropic', db=None, channel=channel)
    client.run = Mock(side_effect=run)

    def spy(paragraphs, out_dir, voice=None, name='voice'):
        captured['paragraphs'] = paragraphs
        timings = [{'index': i, 'start': float(i), 'end': float(i + 1), 'words': []}
                   for i in range(max(1, len(paragraphs)))]
        return {'timings': timings, 'duration': 2.0, 'audio': out_dir / 'v.mp3',
                'srt': out_dir / 'v.srt'}
    monkeypatch.setattr(shorts_mod, 'synthesize', spy)
    monkeypatch.setattr(shorts_mod, 'render',
                        lambda segs, audio, srt, out, **kw: (out.write_bytes(b'x'), out)[1])
    data = {'script': 'Two billion logins sat unencrypted. Who else copied them before it closed?',
            'hook_title': '2 billion logins', 'query': 'laptop password'}
    res = shorts_mod.make_short(data, tmp_path, channel.voice, Footage(placeholder=True),
                                name='probe', style=None, claude=client, channel=channel)
    spoken = ' '.join(captured['paragraphs'])
    assert 'Who else copied' not in spoken, f'the unanswered question reached TTS: {spoken}'
    assert 'criminals left the vault open' in spoken, 'the answering close is missing'
    assert res['script'].rstrip().endswith('.'), 'the CTA stays the last thing spoken'


# ---------- item 3: cards ----------

def test_never_two_card_or_graphic_slots_in_a_row(tmp_path, monkeypatch, no_footage_plan):
    """Two scripted cards back to back filled 8 s of a 36 s Short. A graphic slot after a
    card (or a card after a graphic) must fall back to footage for that slot, anywhere in the
    video - the sprint 4 rule only gated card-after-card inside one shot."""
    import pipeline.render as render
    state = render._RenderState()
    footage_clip = _clip(tmp_path, 'real.mp4', (60, 200, 90), sec=3.0)

    class RealFootage:
        placeholder = False

        def clip(self, query, sec, orientation='landscape', mood='calm'):
            return footage_clip
    monkeypatch.setattr(render, '_uniform', lambda p: p)
    monkeypatch.setattr(render, '_graphic_clip',
                        lambda kind, spec, sec, orientation, out, style=None: _clip(
                            tmp_path, f'graph_{out.stem}.mp4', (40, 40, 180), sec=sec))
    seg = {'graphic': ('chart', 'Logins | 2 billion=2, 4=1'), 'query': 'CHART: Logins | 2 billion=2, 4=1',
           'caption': 'The chart shows the leak.'}
    out = tmp_path / 'seg.mp4'
    state.last_was_card = True
    render._fill_slot_raw(seg, 2.0, 'portrait', out, RealFootage(), {}, None, None, state, 0)
    kinds = [r['kind'] for r in state.report]
    assert 'graphic' not in kinds, f'a graphic followed a card: {state.report}'
    assert kinds == ['footage']
    assert state.last_was_card is False


def test_card_time_budget_twelve_percent_shorts(tmp_path, monkeypatch, no_footage_plan):
    """Sprint 6 (item 3): at most 12% of a Short and 15% of a long may be cards + charts +
    fallback cards, and no card may start in the first CARD_FREE_START seconds of a video -
    the sprint 5 long opening showed 4 cards. A render that would exceed the share or the
    start rule turns the scripted card into footage."""
    import pipeline.render as render
    footage_clip = _clip(tmp_path, 'real.mp4', (60, 200, 90), sec=10.0)

    class RealFootage:
        placeholder = False

        def clip(self, query, sec, orientation='landscape', mood='calm'):
            return footage_clip
    monkeypatch.setattr(render, '_uniform', lambda p: p)
    monkeypatch.setattr(render, '_background_card',
                        lambda text, sec, orientation, out, style=None, big=False, top_px=None,
                        keywords=False, background=None:
                        (_clip(tmp_path, f'card_{out.stem}.mp4', (40, 40, 180), sec=sec), out)[1])
    # ---- the start rule: a card never appears in the first 6 s ----
    state = render._RenderState()
    state.orientation = 'portrait'
    state.total_seconds = 30.0
    seg = {'card': 'NO PASSWORD', 'query': 'CARD: NO PASSWORD', 'caption': 'No password.'}
    render._fill_slot_raw(dict(seg), 3.0, 'portrait', tmp_path / 'seg_first.mp4',
                          RealFootage(), {}, None, None, state, 0)
    assert state.last_report_kind(0) == 'footage', \
        f'a card rendered inside the first {render.CARD_FREE_START}s of the video'
    # ---- the share rule: 12% on a Short ----
    state = render._RenderState()
    state.orientation = 'portrait'
    state.total_seconds = 24.0  # the whole Short the slots below belong to
    # slots 0-1 carry 6 s of footage, so slot 2 is past the 6 s card-free start; the budget
    # for a 24 s Short is 12% = 2.88 s, so ONE 2.4 s card fits and the SECOND does not.
    state.report.append({'slot': 0, 'kind': 'footage', 'query': 'q', 'source': 's', 'seconds': 3.0})
    state.report.append({'slot': 1, 'kind': 'footage', 'query': 'q', 'source': 's', 'seconds': 3.0})
    segs = [{'card': '2 BILLION LOGINS', 'query': 'CARD: 2 BILLION LOGINS', 'caption': 'Two billion logins.'},
            {'card': '8,471 FOLDERS', 'query': 'CARD: 8,471 FOLDERS', 'caption': 'Folders.'}]
    for i, seg in enumerate(segs):
        render._fill_slot_raw(dict(seg), 2.4, 'portrait', tmp_path / f'seg_{i}.mp4',
                              RealFootage(), {}, None, None, state, i + 2)
    kinds = [r['kind'] for r in state.report if r['slot'] >= 2]
    cardish = sum(r['seconds'] for r in state.report
                  if r['kind'] in ('card', 'scripted_card', 'graphic'))
    assert kinds == ['scripted_card', 'footage'], \
        f'the card budget never forced footage: {kinds}'
    assert cardish == pytest.approx(2.4), f'cards fill {cardish}s of a 24s Short: {state.report}'
    # and the share caps really are 12% / 15%
    assert render.SHORT_CARD_SHARE == pytest.approx(0.12)
    assert render.LONG_CARD_SHARE == pytest.approx(0.15)
    assert render.SHORT_MAX_CARD_SECONDS == pytest.approx(2.5)
    assert render.CARD_FREE_START == pytest.approx(6.0)


def test_scripted_card_renders_over_a_blurred_on_topic_picture(tmp_path):
    """A scripted CARD also goes over a blurred, darkened on-topic still from this render
    (only the FALLBACK card did before)."""
    import pipeline.render as render
    state = render._RenderState()
    state.note_source(_clip(tmp_path, 'used.mp4', (90, 140, 200), sec=2.0))
    out = tmp_path / 'card.mp4'
    card = render._background_card('2 BILLION LOGINS', 2.5, 'portrait', out,
                                   {'accent': (251, 191, 36), 'bg': (14, 18, 26)},
                                   big=True, top_px=None)
    assert card == out and out.exists()
    frame = tmp_path / 'f.jpg'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(out), '-ss', '1.0',
                    '-frames:v', '1', str(frame)], check=True, timeout=60)
    import numpy as np
    arr = np.asarray(Image.open(frame).convert('RGB'), dtype=float)
    # a flat branded background is near-uniform; a blurred photo has real colour variance
    assert arr.std(axis=1).mean() > 3.0, 'the scripted card background is flat, not a picture'


def test_scripted_card_applies_to_one_slot_only(tmp_path, monkeypatch, no_footage_plan):
    """The long opening had five slots sharing one scripted card spec ('NO CRATER'); a card
    applies to ONE slot only - apply_shots must not stamp the same CARD onto every segment."""
    import pipeline.render as render
    footage_clip = _clip(tmp_path, 'real.mp4', (60, 200, 90), sec=4.0)

    class RealFootage:
        placeholder = False

        def clip(self, query, sec, orientation='landscape', mood='calm'):
            return footage_clip
    monkeypatch.setattr(render, '_uniform', lambda p: p)
    shots = ['CARD: NO CRATER ON RUBBLE'] + ['asteroid surface boulders'] * 4
    segs = [{'query': 'asteroid surface boulders', 'caption': f'Words {i}.', 'start': 0, 'end': 3}
            for i in range(5)]
    segs = render.apply_shots(segs, shots, 'asteroid surface boulders')
    cards = [i for i, s in enumerate(segs) if s.get('card')]
    assert cards == [0], f'the CARD spec leaked onto slots {cards}'


# ---------- item 4: honest report ----------

def test_split_card_slot_reports_both_parts(tmp_path, monkeypatch, no_footage_plan):
    """A 'card + footage' split slot reports BOTH its card seconds and its footage seconds -
    never 100% footage (the sprint 4 report's lie) and never 100% card.

    Sprint 6 (item 3): the slot sits PAST the card-free start (a card may never open a
    video), and the split's card part is capped at SHORT_MAX_CARD_SECONDS on a Short."""
    import pipeline.render as render
    captured = {}

    def fake_bg_card(text, sec, orientation, out, style=None, big=False, top_px=None,
                     keywords=False, background=None):
        captured.setdefault('card_secs', []).append(sec)
        out.parent.mkdir(parents=True, exist_ok=True)
        _clip(out.parent, out.name, (40, 40, 180), sec=sec)
        return out
    monkeypatch.setattr(render, '_background_card', fake_bg_card)

    def fake_fill(seg, sec, orientation, out, footage, style=None, matcher=None,
                  hook_band=None, state=None, slot_index=-1):
        out.parent.mkdir(parents=True, exist_ok=True)
        _clip(out.parent, out.name, (60, 200, 90), sec=sec)
        if state is not None:
            state.add(slot_index, 'footage', seg.get('query', ''), 'rest', sec)
        return out
    monkeypatch.setattr(render, '_fill_slot', fake_fill)
    monkeypatch.setattr(render, '_uniform', lambda p: p)
    state = render._RenderState()
    state.orientation = 'portrait'
    state.total_seconds = 20.0
    # slots 0-1 already carry 8 s of footage, so slot 2 starts past CARD_FREE_START
    state.report.append({'slot': 0, 'kind': 'footage', 'query': 'q', 'source': 's', 'seconds': 4.0})
    state.report.append({'slot': 1, 'kind': 'footage', 'query': 'q', 'source': 's', 'seconds': 4.0})
    seg = {'card': 'NO CRATER ON RUBBLE', 'query': 'CARD: NO CRATER ON RUBBLE',
           'caption': 'The surface shows no crater.', 'start': 0, 'end': 8.0}
    out = tmp_path / 'seg.mp4'
    out.parent.mkdir(parents=True, exist_ok=True)
    render._fill_slot_raw(seg, 8.0, 'portrait', out, MagicMock(placeholder=False), {}, None, None,
                          state, 2)
    assert captured['card_secs'] == [min(render.SHORT_MAX_CARD_SECONDS, render.MAX_CARD_SECONDS)]
    parts = {r['kind']: r['seconds'] for r in state.report if r['slot'] == 2}
    assert parts.get('scripted_card') == pytest.approx(min(render.SHORT_MAX_CARD_SECONDS,
                                                           render.MAX_CARD_SECONDS))
    assert parts.get('footage') == pytest.approx(8.0 - render.SHORT_MAX_CARD_SECONDS)
    assert sum(parts.values()) == pytest.approx(8.0)


def test_a_split_card_slot_still_sets_the_card_flag_for_the_next_slot(tmp_path, monkeypatch, no_footage_plan):
    """Sprint 6 (item 3): the sprint 5 sample ran two scripted cards back to back for ~8 s
    (2 BILLION LOGINS: card part 3.5 s + a 0.24 s footage sliver, then 8,471 FOLDERS: card
    3.5 s + 0.36 s) because the split path RESET last_was_card. A split whose footage rest is
    an invisible sliver must leave the card flag set, so the next slot's in-a-row check
    demotes the second card to footage. Tested on the REAL segment list from
    out/s5s/futurework.render_report.json."""
    import pipeline.render as render
    footage_clip = _clip(tmp_path, 'real.mp4', (60, 200, 90), sec=10.0)

    class RealFootage:
        placeholder = False

        def clip(self, query, sec, orientation='landscape', mood='calm'):
            return footage_clip
    monkeypatch.setattr(render, '_uniform', lambda p: p)
    state = render._RenderState()
    state.orientation = 'portrait'
    state.total_seconds = 36.0
    # slots 0-1 carry 7.5 s of accepted footage, so the first card slot starts PAST the
    # 6 s card-free start (the sample's card opened at 3.7 s; sprint 6 forbids that)
    state.report.append({'slot': 0, 'kind': 'footage', 'query': 'laptop login password screen',
                         'source': 's', 'seconds': 3.742})
    state.report.append({'slot': 1, 'kind': 'footage', 'query': 'unlocked padlock closeup',
                         'source': 's', 'seconds': 3.742})
    # the REAL two scripted-card slots: 3.742 s each -> card part 2.5 s + 1.24 s rest on a Short
    segs = [{'card': '2 BILLION LOGINS', 'query': 'CARD: 2 BILLION LOGINS',
             'caption': 'Two billion logins.', 'start': 0, 'end': 3.742},
            {'card': '8,471 FOLDERS', 'query': 'CARD: 8,471 FOLDERS',
             'caption': 'Folders.', 'start': 0, 'end': 3.862}]
    render._fill_slot_raw(dict(segs[0]), 3.742, 'portrait', tmp_path / 'seg_a.mp4',
                          RealFootage(), {}, None, None, state, 2)
    assert state.last_was_card is True, \
        'a mostly-card split slot must leave the card flag set for the next slot'
    render._fill_slot_raw(dict(segs[1]), 3.862, 'portrait', tmp_path / 'seg_b.mp4',
                          RealFootage(), {}, None, None, state, 3)
    assert state.last_report_kind(3) == 'footage', \
        f'a second card followed a split card: {state.report}'
    # and a split whose footage rest really dominates behaves like footage again
    state2 = render._RenderState()
    state2.orientation = 'portrait'
    state2.total_seconds = 36.0
    state2.report.append({'slot': 0, 'kind': 'footage', 'query': 'q', 'source': 's', 'seconds': 8.0})
    render._fill_slot_raw({'card': 'LONG CARD', 'query': 'CARD: LONG CARD',
                           'caption': 'Words.', 'start': 0, 'end': 6.0},
                          6.0, 'portrait', tmp_path / 'seg_c.mp4', RealFootage(), {}, None,
                          None, state2, 1)
    assert state2.last_was_card is False, 'a 2.5 s card + 3.5 s footage split is not cardish'


def test_mixed_footage_then_card_slot_reports_both_parts(tmp_path, monkeypatch, no_footage_plan):
    """A footage slot that ran footage then carded its tail reports BOTH parts - the
    sprint 4 report's total hid the footage seconds of mixed slots."""
    import pipeline.render as render
    # a 0.8 s source: too short to loop and shorter than the slot, so the slot carded its tail
    tiny_clip = _clip(tmp_path, 'tinysrc.mp4', (60, 200, 90), sec=0.8)

    class ShortThenNothing:
        placeholder = False

        def clip(self, query, sec, orientation='landscape', mood='calm'):
            # only the FIRST query gets the clip; the rest find nothing, so the tail cards
            if not getattr(self, '_served', False):
                self._served = True
                return tiny_clip
            return None
    state = render._RenderState()
    state.total_seconds = 6.0
    monkeypatch.setattr(render, '_uniform', lambda p: p)
    seg = {'query': 'asteroid surface', 'caption': 'The surface.'}
    out = tmp_path / 'seg.mp4'
    render._fill_slot_raw(seg, 6.0, 'portrait', out, ShortThenNothing(), {}, None, None, state, 0)
    kinds = {r['kind']: r['seconds'] for r in state.report if r['slot'] == 0}
    assert kinds.get('card', 0) > 0, 'the carded tail is missing from the report'
    assert kinds.get('footage', 0) > 0, 'the footage head was dropped from the report'
    assert sum(kinds.values()) == pytest.approx(6.0, abs=0.6)


def test_report_seconds_are_true_per_final_kind_and_named_per_video(tmp_path, monkeypatch, no_footage_plan):
    """The sprint 4 sample's report said 100% footage while verify carded 3 of 11 slots:
    scripted_card entries must be replaced by their final kind, and every slot's seconds
    must be true after all replacement. The report file is named <stem>.render_report.json."""
    import pipeline.render as render
    state = render._RenderState()
    # slot 0 scripted card, later carded by verify; slot 1 stays footage
    state.add(0, 'scripted_card', 'CARD: NO CRATER', 'seg_000.mp4', 5.0)
    state.add(1, 'footage', 'asteroid surface', 'a.mp4', 5.0)
    state.add(0, 'card', 'NO CRATER', 'verify card: wrong subject', 5.0)
    kinds = {r['slot']: r['kind'] for r in state.report}
    assert kinds[0] == 'card', f'a carded scripted_card slot still reports as scripted: {kinds}'
    assert kinds[1] == 'footage'
    assert len([r for r in state.report if r['slot'] == 0]) == 1, \
        'the scripted_card entry was not replaced, so seconds would count twice'
    per_kind = state.seconds_by_kind()
    assert per_kind.get('card') == pytest.approx(5.0)
    assert per_kind.get('footage') == pytest.approx(5.0)
    total, share = state.honest_share(total_excluding=0.0)
    assert share == pytest.approx(0.5)
    # and the report file itself is named per video
    monkeypatch.setattr(render, '_build_matcher', lambda *a, **k: None)
    monkeypatch.setattr(render, '_check_black', Mock())
    monkeypatch.setattr(render, '_music', lambda: None)
    monkeypatch.setattr('pipeline.qa.freeze_segments', lambda path: [])
    monkeypatch.setattr(render.subprocess, 'run', Mock())

    def slot(seg, sec, orientation, out, footage, style=None, matcher=None, hook_band=None,
             state=None, slot_index=-1):
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b'x')
        if state is not None:
            # every slot cards: the honest share is 0 and the render must fail closed
            state.add(slot_index, 'card', seg.get('query', ''), 'fallback card', sec)
        return out
    monkeypatch.setattr(render, '_fill_slot', slot)
    segs = [{'query': 'office', 'caption': 'Words.', 'start': 0, 'end': 5},
            {'query': 'office two', 'caption': 'Words two.', 'start': 5, 'end': 10}]
    out = tmp_path / 'out.mp4'
    with pytest.raises(RuntimeError, match='render_report'):
        render._render(segs, tmp_path / 'a.wav', tmp_path / 'c.srt', out, 'portrait',
                       footage=MagicMock(placeholder=False), claude=None)
    report_path = tmp_path / 'out.render_report.json'
    assert report_path.is_file(), 'the report is named <stem>.render_report.json'
    report = json.loads(report_path.read_text())
    assert 'seconds_by_kind' in report
    assert report['slots'], 'the report lists its slots'
    assert 'share_basis' in report


def test_share_counts_photos_and_excludes_the_end_card():
    from pipeline.render import _RenderState, END_CARD_SECONDS
    state = _RenderState()
    state.add(0, 'footage', 'q', 's.mp4', 10.0)
    state.add(1, 'photo', 'q', 'p.jpg', 5.0)
    state.add(2, 'card', 'q', 'card', 5.0)
    # (video + photo) / total excluding the end card
    total, share = state.honest_share(total_excluding=END_CARD_SECONDS)
    assert share == pytest.approx(15 / (20 - END_CARD_SECONDS))
    total0, share0 = state.honest_share(total_excluding=0.0)
    assert share0 == pytest.approx(0.75)
    assert total0 == pytest.approx(20.0)


def test_share_fails_closed_at_0_75():
    """The fail-closed floor moves from 60% to 75% for Shorts and longs."""
    import pipeline.render as render
    assert render.MIN_FOOTAGE_SHARE == pytest.approx(0.75)


def test_fail_closed_message_names_the_report():
    import pipeline.render as render
    state = render._RenderState()
    state.add(0, 'card', 'q', 'card', 10.0)
    with pytest.raises(RuntimeError, match='out.render_report'):
        state.fail_closed('out.mp4', raise_on_fail=True)


# ---------- item 5: worse pictures ----------

def test_plan_prompt_demands_real_subjects_never_metaphors():
    from pipeline.footage_match import plan_prompt
    prompt = plan_prompt('The twist in the login leak', 'script',
                         [{'query': 'download icon', 'caption': 'But here is the twist.'}])
    assert 'never' in prompt
    assert 'metaphor' in prompt or 'icon' in prompt
    assert 'symbol' in prompt or 'emotion' in prompt


def test_judge_rubric_rejects_icons_props_foreign_text_and_letterboxing():
    from pipeline.footage_match import _prompt, PICTURE_DEFECT_RULE
    prompt = _prompt('asteroid orbit', 'words', 6, 't', 's')
    assert PICTURE_DEFECT_RULE in prompt
    low = PICTURE_DEFECT_RULE.lower()
    for rule in ('icon', 'symbol', 'prop', 'another language', 'letterbox', 'cropped out'):
        assert rule in low, f'the judge rubric never names {rule!r}'


def test_verify_rubric_rejects_the_same_picture_defects():
    from pipeline.footage_verify import _prompt
    prompt = _prompt(4, 't', 's')
    low = prompt.lower()
    for rule in ('icon', 'symbol', 'prop', 'another language', 'letterbox', 'cropped out'):
        assert rule in low, f'the verify rubric never names {rule!r}'


def test_letterboxed_frame_is_cropped_before_use(tmp_path):
    """A letterboxed/black-bordered frame is detected IN CODE and cropped (or rejected):
    the sprint 4 sample shipped an old rocket letterboxed inside black bars."""
    import numpy as np
    from pipeline.footage_match import detect_borders, crop_borders
    img = Image.new('RGB', (320, 180), (0, 0, 0))
    for y in range(30, 150):
        for x in range(20, 300):
            img.putpixel((x, y), (90 + (y % 40), 140, 200))
    p = tmp_path / 'letterbox.jpg'
    img.save(p)
    borders = detect_borders(p)
    assert borders, 'letterbox bars were not detected'
    cropped = crop_borders(p, tmp_path / 'cropped.jpg')
    arr = np.asarray(Image.open(cropped).convert('L'))
    assert arr.min() > 16, f'black bars survived the crop: {arr.min()}'
    # a clean photo is left alone (no false-positive crop)
    clean = tmp_path / 'clean.jpg'
    Image.new('RGB', (320, 180), (120, 60, 40)).save(clean)
    assert detect_borders(clean) == []
    assert crop_borders(clean, tmp_path / 'clean_out.jpg') is not None


def test_matcher_sheet_crops_letterboxed_previews(tmp_path):
    """The matcher builds its contact sheet from CROPPED previews, so a black-barred archive
    frame can never be accepted as-is (real pixels through FootageMatch._judge)."""
    import pipeline.footage_match as fm
    from tests.test_footage_match import FakeFootage
    # one letterboxed preview, one clean one
    letterboxed = tmp_path / 'pv_letterbox.jpg'
    img = Image.new('RGB', (320, 180), (0, 0, 0))
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    d.rectangle((0, 25, 320, 155), fill=(200, 120, 40))
    img.save(letterboxed)
    clean = tmp_path / 'pv_clean.jpg'
    Image.new('RGB', (320, 180), (60, 160, 90)).save(clean)
    previews = {'https://img.example/a.jpg': letterboxed, 'https://img.example/b.jpg': clean}
    cands = [{'id': 'pb-a', 'kind': 'video', 'text': 'rocket engine',
              'preview': {'url': 'https://img.example/a.jpg'},
              'media': {'url': 'https://cdn.example/a.mp4'}},
             {'id': 'pb-b', 'kind': 'video', 'text': 'rocket engine test',
              'preview': {'url': 'https://img.example/b.jpg'},
              'media': {'url': 'https://cdn.example/b.mp4'}}]
    files = {c['id']: tmp_path / f"{c['id']}.mp4" for c in cands}
    seen = {}

    def fake_vision(step, prompt, images, schema, content_id=None):
        seen['pixels'] = np.asarray(Image.open(images[0]).convert('RGB'))
        return ({'best': 2, 'score': 9, 'reason': 'ok'}, 0.0)
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    client.vision = Mock(side_effect=fake_vision)
    m = fm.FootageMatch(client, FakeFootage(cands, previews=previews, files=files),
                        call_cap=4, cache_dir=tmp_path / 'mc')
    import numpy as np
    m._client = client  # the sheet is judged through the mock, never a real client
    assert m.pick('rocket engine', {'caption': 'One.'}, 4.0) is not None
    # the judged sheet shows the letterboxed tile WITHOUT its black bars: the visible top
    # quarter of tile 1 is mostly the picture, not the near-black padding
    sheet = seen['pixels']
    tile_h = sheet.shape[0]
    top_rows = sheet[:tile_h // 4, :320]
    assert float(np.mean(top_rows <= 20)) < 0.6, 'the black bars reached the judge sheet'


# ---------- item 6: end card ----------

def test_end_card_is_always_drawn_even_over_a_final_card(tmp_path):
    """Escape Velocity's end card was suppressed when the final slot was a card; the
    suppression is gone and the card is always drawn in the last 1.5 s."""
    import pipeline.render as render
    vf = render._end_card_filter('FOLLOW OR SUBSCRIBE', tmp_path, 'portrait', 40.0,
                                 {'accent': (251, 191, 36), 'bg': (14, 18, 26)},
                                 channel_name='Escape Velocity')
    assert vf, 'the end card filter must exist'
    assert "enable='gte(t,38.5" in vf


def test_render_draws_end_card_over_a_final_card(tmp_path, monkeypatch, no_footage_plan):
    """_render itself must not skip the end card when the last slot is a card."""
    import pipeline.render as render
    seen = {}
    real_filter = render._end_card_filter

    def spy(text, work, orientation, total, style=None, channel_name=''):
        seen['called'] = True
        return real_filter(text, work, orientation, total, style, channel_name)
    monkeypatch.setattr(render, '_end_card_filter', spy)
    monkeypatch.setattr(render, '_build_matcher', lambda *a, **k: None)
    monkeypatch.setattr(render, '_check_black', Mock())
    monkeypatch.setattr(render, '_music', lambda: None)
    monkeypatch.setattr('pipeline.qa.freeze_segments', lambda path: [])
    monkeypatch.setattr(render.subprocess, 'run', Mock())

    def slot(seg, sec, orientation, out, footage, style=None, matcher=None, hook_band=None,
             state=None, slot_index=-1):
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b'x')
        if state is not None:
            # the FINAL slot is a card; the rest footage (so the honest share passes and the
            # end-card assertion, not the fail-closed raise, is what the test exercises)
            kind = 'card' if slot_index == 3 else 'footage'
            state.add(slot_index, kind, seg.get('query', ''), kind, sec)
        return out
    monkeypatch.setattr(render, '_fill_slot', slot)
    segs = [{'query': 'office', 'caption': 'Words.', 'start': i * 10, 'end': (i + 1) * 10}
            for i in range(4)]
    render._render(segs, tmp_path / 'a.wav', tmp_path / 'c.srt', tmp_path / 'out.mp4',
                   'portrait', footage=MagicMock(placeholder=False), claude=None,
                   end_card_text='FOLLOW OR SUBSCRIBE', channel_name='Escape Velocity')
    assert seen.get('called'), 'the end card was suppressed over a final card'


def test_short_end_card_text_is_bigger(tmp_path):
    """The channel name on the Short end card was tiny; the big FOLLOW OR SUBSCRIBE text and
    the name both render at readable sizes, and both stay inside the fitted margins."""
    import re
    import pipeline.render as render
    vf = render._end_card_filter('FOLLOW OR SUBSCRIBE', tmp_path, 'portrait', 40.0,
                                 {'accent': (251, 191, 36), 'bg': (14, 18, 26)},
                                 channel_name='Escape Velocity')
    sizes = [int(s) for s in re.findall(r'fontsize=(\d+)', vf)]
    big = max(sizes)
    name = min(sizes)
    # the sprint 4 sizes: 16% of the frame for the big text, name 30% of THAT with an 18 px
    # floor - the name came out barely readable on a phone. Both must grow.
    assert big >= int(1080 * 0.12), f'the big text is only {big}px on a 1080px-wide frame'
    assert name >= max(48, int(big * 0.40)), f'the channel name is tiny: {name}px of {big}px'
    # the fitted lines must still sit inside the 8% margins (no cropped letters)
    from PIL import ImageFont
    f = ImageFont.truetype(str(render.FALLBACK_FONT), big)
    widest = max(f.getlength(l) for l in ('FOLLOW OR', 'SUBSCRIBE'))
    assert widest <= 1080 * 0.92, f'the big text overflows the frame: {widest:.0f}px'


# ---------- item 7: thumbnails ----------

def test_thumbnail_words_must_be_large_or_rejected_before_judging(tmp_path):
    """Words >= 14% of the frame height and the text block >= 45% of the frame width, or the
    candidate is rejected by the pre-check before the judge ever sees it."""
    import pipeline.thumbnail as thumb
    from PIL import ImageDraw
    # a tiny-text candidate: small words on a busy photo
    small = tmp_path / 'small.jpg'
    img = Image.new('RGB', (1280, 720), (70, 120, 60))
    d = ImageDraw.Draw(img)
    for y in range(0, 720, 3):
        d.line([(0, y), (1280, y)], fill=(70 + y // 18, 120, 60))
    d.text((60, 300), '608 MILLION GMAIL', font=thumb._font(52), fill=(255, 255, 255))
    img.save(small, 'JPEG')
    reason = thumb.precheck_candidate(small)
    assert reason, 'a tiny-text candidate passed the pre-check'
    assert 'tiny' in reason or 'words fill' in reason or 'width' in reason


def test_precheck_words_width_share_is_forty_five_percent(tmp_path):
    """The pre-check's width floor moved from 35% to 45%: a text block spanning only ~40% of
    the frame width (which passed the sprint 4 35% check) is rejected before the judge."""
    import pipeline.thumbnail as thumb
    from PIL import ImageDraw
    p = tmp_path / 'narrow.jpg'
    img = Image.new('RGB', (1280, 720), (70, 120, 60))
    d = ImageDraw.Draw(img)
    for y in range(0, 720, 3):
        d.line([(0, y), (1280, y)], fill=(70 + y // 18, 120, 60))
    # big enough in height (over 14%) but narrow: one short word high on the frame
    d.text((80, 120), '608M', font=thumb._font(130), fill=(255, 255, 255))
    img.save(p, 'JPEG')
    left, right, top, bottom = thumb._text_extent(p)
    width_share = (right - left + 1) / 1280
    assert width_share < 0.45, f'the fixture is {width_share:.0%} wide; want under the 45% floor'
    reason = thumb.precheck_candidate(p) or ''
    assert 'words fill only' in reason, f'a {width_share:.0%}-wide text block passed the 45% floor: {reason!r}'


def test_precheck_rejects_words_covering_the_subjects_focus(tmp_path):
    """Sprint 5 (item 7): the words may not sit on the subject's focus. A subject with one
    clearly busy region (a bright object on a plain background) plus words drawn straight
    over it is rejected before the judge; the same words on the quiet side pass."""
    import pipeline.thumbnail as thumb
    from PIL import Image, ImageDraw

    def subject_with_focus() -> Path:
        s = Image.new('RGB', (1280, 720), (40, 44, 52))
        d = ImageDraw.Draw(s)
        # one busy object left-of-centre, quiet everywhere else
        for k in range(90):
            d.ellipse((180 + k // 2, 200 + k // 3, 460 - k // 2, 480 - k // 3),
                      outline=(200, 40 + k % 100, 60), width=2)
        return s

    # words ON the focus
    on_focus = tmp_path / 'on_focus.jpg'
    img = subject_with_focus()
    d = ImageDraw.Draw(img)
    d.text((120, 250), '608 MILLION', font=thumb._font(150), fill=(255, 255, 255))
    img.save(on_focus, 'JPEG')
    subj = tmp_path / 'subject.jpg'
    subject_with_focus().save(subj)
    reason = thumb.precheck_candidate(on_focus, subject=subj)
    assert reason and 'focus' in reason, f'words over the focus passed the pre-check: {reason!r}'

    # the same words on the quiet right side pass
    aside = tmp_path / 'aside.jpg'
    img = subject_with_focus()
    d = ImageDraw.Draw(img)
    d.text((600, 250), '608 MILLION', font=thumb._font(150), fill=(255, 255, 255))
    img.save(aside, 'JPEG')
    assert thumb.precheck_candidate(aside, subject=subj) is None, \
        f'words on the quiet side were rejected: {thumb.precheck_candidate(aside, subject=subj)!r}'


def test_composed_candidates_meet_the_size_rules(tmp_path):
    """compose_layouts output satisfies the 14% height and 45% width rules."""
    import pipeline.thumbnail as thumb
    subject = tmp_path / 'sub.jpg'
    img = Image.new('RGB', (1280, 720), (70, 120, 60))
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    for y in range(0, 720, 3):
        d.line([(0, y), (1280, y)], fill=(70 + y // 18, 120, 60))
    img.save(subject, 'JPEG')
    outs = thumb.compose_layouts(subject, '14,000 CUTS', (251, 191, 36), None, tmp_path, 't')
    assert len(outs) == 3
    for p in outs:
        assert thumb.precheck_candidate(p) is None, f'{p.name}: {thumb.precheck_candidate(p)}'


def test_plan_prompt_demands_tension_or_surprise():
    from pipeline.thumbnail import plan_prompt
    prompt = plan_prompt('Title', 'OLD TEXT', 'script text here')
    low = prompt.lower()
    assert 'tension' in low or 'surprise' in low, 'the plan prompt never asks for curiosity'
    assert 'never repeat' in low, 'the plan prompt must ban repeating the title'


def test_judge_prompt_demands_tension_and_no_title_repeat():
    from pipeline.thumbnail import judge_prompt
    prompt = judge_prompt('Title', 3, 'script')
    low = prompt.lower()
    assert 'tension' in low or 'surprise' in low
    assert 'repeat' in low, 'the judge must punish words that repeat the title'


def test_thumb_models_override_the_global_claude_model(monkeypatch):
    """thumb_plan/thumb_judge use claude-sonnet-5-5 even when CLAUDE_MODEL is set globally.
    The per-step env vars are cleared first: they legitimately override the default (the
    local samplers set glm models), so the default itself is what this test asserts."""
    import importlib
    import pipeline.common as common
    import pipeline.thumbnail as thumb
    for var in ('LLM_MODEL_THUMB_PLAN', 'LLM_MODEL_THUMB_JUDGE', 'THUMB_PLAN_MODEL',
                'THUMB_JUDGE_MODEL'):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv('CLAUDE_MODEL', 'claude-opus-5-5')
    importlib.reload(common)
    importlib.reload(thumb)
    assert common.MODEL == 'claude-opus-5-5'      # the global override really applied
    assert thumb.THUMB_PLAN_MODEL == 'claude-sonnet-5-5'
    # a REAL client built under the global override: the step client must still pick sonnet
    base = common.Claude(db=None, channel=Channel('futurework'))
    assert base.model == 'claude-opus-5-5'
    plan_client = thumb._step_client(base, 'THUMB_PLAN_MODEL', thumb.THUMB_PLAN_MODEL)
    assert plan_client.model_for('thumb_plan') == 'claude-sonnet-5-5', \
        f'the plan step fell back to the global model: {plan_client.model_for("thumb_plan")}'
    judge_client = thumb._vision_client(base)
    assert judge_client.model_for('thumb_judge', vision=True) == 'claude-sonnet-5-5', \
        f'the judge step fell back to the global model: {judge_client.model}'
    # the env override still wins over the step default
    monkeypatch.setenv('THUMB_JUDGE_MODEL', 'claude-opus-5-5')
    assert thumb._vision_client(base).model == 'claude-opus-5-5'


def test_subject_image_stops_one_call_early_for_the_judge(tmp_path):
    """Sprint 4 (D, kept): the subject search leaves the last call of the budget for the
    judge - subject_image must not consume the 4th call."""
    import pipeline.thumbnail as thumb
    calls = {'n': 0}
    photos = []
    for i, c in enumerate([(220, 60, 60), (60, 220, 90)]):
        p = tmp_path / f'ph{i}.img'
        Image.new('RGB', (640, 400), c).save(p, 'JPEG')
        photos.append(p)

    class FakeFootage:
        placeholder = False
        used = set()

        def candidates(self, query, min_sec, orientation='landscape'):
            return [{'id': f'p{i}', 'kind': 'photo', 'text': query,
                     'preview': {'url': f'u{i}'}, 'media': {'url': f'm{i}'}} for i in range(2)]

        def fetch_preview(self, preview):
            return photos[int(preview['url'][1:])]

        def materialize(self, cand, min_sec, orientation='landscape'):
            return photos[0]
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))

    def fake_vision(step, prompt, images, schema, content_id=None):
        calls['n'] += 1
        return ({'best': 1, 'score': 9, 'reason': 'ok'}, 0.0)
    client.vision = Mock(side_effect=fake_vision)
    model_calls = {'calls': 3}  # plan + 2 earlier sheets: one call left before the cap
    out = thumb.subject_image(client, FakeFootage(), ['rocket engine', 'engine nozzle'],
                              tmp_path, model_calls=model_calls)
    assert calls['n'] == 0, 'subject_image spent the judge-reserved call'
    assert out is None or model_calls['calls'] < thumb.THUMB_CALL_CAP + 1
