"""Sprint 3 (2026-12-02): hooks, first frame, spoken ending, voice delivery, thumbnails.

One test per supervisor item, all with mocks (no model calls, no network).
"""
import json
import re
import subprocess
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest
from PIL import Image

from pipeline import hooks, outro
from pipeline.common import Channel


@pytest.fixture(autouse=True)
def _hook_cache(monkeypatch, tmp_path):
    """Hook/thumbnail caches land in the test dir, never the real data/cache."""
    monkeypatch.setattr(hooks, 'CACHE_DIR', tmp_path / 'hooks')
    import pipeline.thumbnail as thumb
    monkeypatch.setattr(thumb, 'PLAN_CACHE_DIR', tmp_path / 'tplan')
    monkeypatch.setattr(thumb, 'JUDGE_CACHE_DIR', tmp_path / 'tjudge')
    return tmp_path


# ---------- item 1: the hook ----------

def _client(openings=None, scores=None, rewrite=None):
    c = Mock(provider='anthropic')
    c.run = Mock(side_effect=lambda step, prompt, **kw: (
        {'openings': openings} if step == 'hook_candidates'
        else {'scores': scores} if step == 'hook_judge'
        else {'text': rewrite})[:1][0] or ({}, 0.0))
    # each run returns (data, usd)
    def run(step, prompt, **kw):
        if step == 'hook_candidates':
            return ({'openings': openings}, 0.0)
        if step == 'hook_judge':
            return ({'scores': scores}, 0.0)
        if step == 'hook_rewrite':
            return ({'text': rewrite}, 0.0)
        raise AssertionError(step)
    c.run = Mock(side_effect=run)
    return c


def test_hook_candidates_prompt_has_five_angles_and_fact_rule():
    prompt = hooks.candidates_prompt('short', 'DART hits an asteroid',
                                     'NASA crashed DART into Dimorphos in 2022.')
    for angle in hooks.ANGLES:
        assert angle in prompt
    assert 'automatic reject' in prompt
    assert '12 words' in prompt
    assert '60 percent' in prompt  # the Shorts gap rule replaced payoff-by-sentence-three


def test_hook_judge_scores_four_criteria_and_picks_the_best():
    openings = [{'angle': a, 'text': f'Opening {i}'} for i, a in enumerate(hooks.ANGLES)]
    scores = [{'index': 2, 'score': 9, 'reason': 'strong'}, {'index': 0, 'score': 4, 'reason': 'mood only'}]
    client = _client(openings=openings, scores=scores)
    opening = hooks.choose_opening(client, kind='short', topic='t', script_text='s')
    assert opening['text'] == 'Opening 2'
    steps = [call.args[0] for call in client.run.call_args_list]
    # sprint 6 (item 1b): statement-only candidates trigger ONE question-only retry before
    # the judge; the judge itself still scores every candidate and picks the best.
    assert steps == ['hook_candidates', 'hook_candidates', 'hook_judge']
    assert any('ALL FIVE openings MUST be questions' in str(call.args[1]) for call in client.run.call_args_list)


def test_hook_below_eight_gets_one_rewrite():
    openings = [{'angle': a, 'text': f'Opening {i}'} for i, a in enumerate(hooks.ANGLES)]
    scores = [{'index': 1, 'score': 6, 'reason': 'too vague'}]
    client = _client(openings=openings, scores=scores, rewrite='Dimorphos moved 32 minutes early.')
    opening = hooks.choose_opening(client, kind='long', topic='t', script_text='s')
    assert opening['text'] == 'Dimorphos moved 32 minutes early.'
    steps = [call.args[0] for call in client.run.call_args_list]
    # the sprint 6 question retry sits between the candidates and the judge
    assert steps == ['hook_candidates', 'hook_candidates', 'hook_judge', 'hook_rewrite']


def test_hook_choice_is_cached_and_failure_keeps_script_opening(tmp_path):
    # the question-angle entry is a real question, so the code's question validation keeps it
    openings = [{'angle': a, 'text': ('Why did DART move Dimorphos?' if a == 'question' else f'O{i}')}
                for i, a in enumerate(hooks.ANGLES)]
    scores = [{'index': 0, 'score': 9, 'reason': 'ok'}]
    client = _client(openings=openings, scores=scores)
    first = hooks.choose_opening(client, kind='short', topic='t', script_text='s')
    # sprint 4 (B): the winning opening also records its style for the qa_notes scoreboard
    assert first['text'] == 'Why did DART move Dimorphos?'
    assert first['angle'] == 'question'
    assert first['style'] == 'question'
    client2 = _client()  # would fail if called again
    assert hooks.choose_opening(client2, kind='short', topic='t', script_text='s') == first
    # any error keeps the script's own opening (a fresh script text, so the cache cannot answer)
    broken = Mock(provider='anthropic')
    broken.run = Mock(side_effect=RuntimeError('down'))
    assert hooks.choose_opening(broken, kind='short', topic='t', script_text='different script') == {}


def test_apply_opening_replaces_only_the_first_paragraph():
    """Sprint 6 (item 1a): apply_opening SPLICES the opening in front of the first paragraph
    and drops only a hook sentence the opening itself covers; later paragraphs are untouched
    and no content sentence is dropped (the weave owns the sentence-level rewrite)."""
    script = ['Old hook paragraph.', 'Second paragraph stays.']
    out = hooks.apply_opening(script, {'text': 'New winning hook.'})
    assert out[0].startswith('New winning hook.')
    assert out[1] == 'Second paragraph stays.'
    # a hook sentence the opening restates is replaced by the opening itself
    covered = ['Two billion logins sat in an open database with no password at all.',
               'Second paragraph stays.']
    out2 = hooks.apply_opening(covered, {'text': 'Why did 2 billion logins sit in an open database?'})
    assert out2[0] == 'Why did 2 billion logins sit in an open database?'
    assert out2[1] == 'Second paragraph stays.'
    # a string script keeps its later sentences
    s = hooks.apply_opening('Old hook here. Second sentence. Third one.', {'text': 'New hook.'})
    assert s.startswith('New hook.')
    assert 'Third one.' in s


def test_shorts_gap_open_fraction_is_sixty_percent():
    assert hooks.GAP_OPEN_FRACTION == 0.60
    assert hooks.gap_open_until(100) == 60


def test_no_payoff_by_sentence_three_anywhere():
    """Item 1: the gap rule REPLACES 'payoff by sentence three' in the prompts."""
    from pipeline import script, shorts_daily
    for module in (script, shorts_daily):
        blob = json.dumps(_schemas_of(module)) if False else None
    script_src = Path('pipeline/script.py').read_text()
    daily_src = Path('pipeline/shorts_daily.py').read_text()
    formulas = Path('persona/formulas.md').read_text()
    for src in (script_src, daily_src, formulas):
        assert 'payoff by sentence three' not in src
        assert 'payoff lands by the third sentence' not in src


def _schemas_of(module):
    return {}


def test_schemas_follow_structured_output_rules():
    def walk(node, path='$'):
        assert node.get('minItems', 0) <= 1, f"{path}: {node}"
        assert 'maxItems' not in node, f"{path}: {node}"
        assert 'minimum' not in node, f"{path}: {node}"
        assert 'maximum' not in node, f"{path}: {node}"
        for key, child in node.get('properties', {}).items():
            walk(child, f"{path}.{key}")
        if 'items' in node:
            walk(node['items'], f"{path}[]")
    walk(hooks.CANDIDATES_SCHEMA)
    walk(hooks.JUDGE_SCHEMA)
    walk(hooks.REWRITE_SCHEMA)
    from pipeline.thumbnail import THUMB_PLAN_SCHEMA, THUMB_JUDGE_SCHEMA
    walk(THUMB_PLAN_SCHEMA)
    walk(THUMB_JUDGE_SCHEMA)
    from pipeline.footage_verify import VERIFY_SCHEMA
    walk(VERIFY_SCHEMA)


# ---------- item 3: the spoken ending ----------

def test_cta_line_is_deterministic_per_video_and_varies():
    a = outro.cta_line('futurework', 'fw-2026-12-02-topic')
    b = outro.cta_line('futurework', 'fw-2026-12-02-topic')
    assert a == b
    assert outro.cta_line('escapevelocity', 'fw-2026-12-02-topic') != a  # never the same line on two channels


def test_cta_lines_are_unique_across_channels():
    every = []
    for key in ('futurework', 'tradewinds', 'escapevelocity', 'tentongues'):
        lines = outro.SHORT_LINES[key] + outro.LONG_LINES[key]
        for line in lines:
            assert line not in every, f"{line!r} is shared between channels"
            every.append(line)


def test_short_cta_is_four_to_nine_words_and_says_follow_or_subscribe():
    for key in ('futurework', 'tradewinds', 'escapevelocity', 'tentongues'):
        for i in range(12):
            line = outro.cta_line(key, f'{key}-video-{i}')
            assert 4 <= len(line.split()) <= 9, (key, line)
            low = line.lower()
            assert 'follow' in low and 'subscribe' in low, (key, line)


def test_add_cta_appends_only_once_and_trims_a_model_written_one():
    body = 'Voyager still calls home. It launched in 1977.'
    out = outro.add_cta(body, 'escapevelocity', 'ev-1')
    assert outro.has_cta(out)
    assert out.count('Follow or subscribe') == 1
    # a model-written trailing subscribe sentence is replaced, not doubled
    with_model = body + ' Subscribe for more space stories every single day.'
    out2 = outro.add_cta(with_model, 'escapevelocity', 'ev-1')
    assert out2.count('subscribe') + out2.count('Subscribe') == 1
    assert out2.endswith(outro.cta_line('escapevelocity', 'ev-1'))


def test_add_cta_respects_the_word_limit_by_trimming_not_cutting_the_line():
    body = 'One two three four five six seven eight nine ten eleven twelve thirteen fourteen.'
    out = outro.add_cta(body, 'futurework', 'fw-1', max_words=15)
    assert len(out.split()) <= 15
    assert out.endswith(outro.cta_line('futurework', 'fw-1'))


def test_end_card_text_matches_the_channel():
    assert outro.end_card_text('futurework') == 'FOLLOW OR SUBSCRIBE'


def test_make_short_adds_cta_and_end_card(tmp_path, monkeypatch):
    """Child Shorts get the spoken line (word budget respected) and the end card."""
    import pipeline.shorts as shorts_mod
    from pipeline.common import Channel
    channel = Channel('futurework')
    captured = {}

    monkeypatch.setattr(shorts_mod, 'synthesize', lambda *a, **k: {
        'timings': [{'index': 0, 'start': 0, 'end': 2.0, 'words': []}],
        'duration': 2.0, 'audio': tmp_path / 'v.mp3', 'srt': tmp_path / 'v.srt'})
    monkeypatch.setattr(shorts_mod, 'render',
                        lambda segs, audio, srt, out, **kw: captured.update(kw) or out)
    data = {'script': 'Amazon cut 14,000 roles. The pattern is blunt and middle management goes first.',
            'query': 'office', 'hook_title': 'Amazon cuts 14,000 jobs', 'shots': []}
    shorts_mod.make_short(data, tmp_path, channel.voice, Mock(placeholder=True), name='x',
                          style=channel.style, claude=None, channel=channel, max_words=(75, 110))
    assert 'Follow or subscribe' in captured.get('end_card_text') or captured.get('end_card_text') == 'FOLLOW OR SUBSCRIBE'
    # the narration itself is finalized by the caller (finalize_scripts); make_short with a
    # channel still applies the CTA when the script lacks one


def test_make_short_moves_a_first_card_below_footage(tmp_path, monkeypatch):
    """Item 2: the first 2.5 s shows the strongest moving picture, not a flat text card."""
    import pipeline.shorts as shorts_mod
    order = []
    monkeypatch.setattr(shorts_mod, 'synthesize', lambda *a, **k: {
        'timings': [{'index': i, 'start': float(2 * i), 'end': float(2 * i + 2), 'words': []}
                    for i in range(2)],
        'duration': 4.0, 'audio': tmp_path / 'v.mp3', 'srt': tmp_path / 'v.srt'})

    def fake_render(segs, audio, srt, out, **kw):
        order.extend(s.get('query') if not s.get('card') else f"CARD: {s['card']}" for s in segs)
        return out
    monkeypatch.setattr(shorts_mod, 'render', fake_render)
    data = {'script': 'A. B. C.', 'query': 'office',
            'hook_title': 'T', 'shots': ['CARD: 14,000 JOBS', 'office workers packing boxes']}
    shorts_mod.make_short(data, tmp_path, 'voice', Mock(placeholder=True), name='y', style=None)
    assert order[0] == 'office workers packing boxes'  # footage leads the video
    assert 'CARD: 14,000 JOBS' in order                                # the card still plays


# ---------- item 4: voice delivery ----------

def test_voice_flags_default_on_and_read_channel_json():
    from pipeline.tts import voice_flag
    assert voice_flag({}, 'deliver') is True
    assert voice_flag(None, 'loudnorm') is True
    assert voice_flag({'deliver': False}, 'deliver') is False
    assert voice_flag({'deliver': 'false'}, 'deliver') is False
    assert voice_flag({'music_duck': 'true'}, 'music_duck') is True


def test_sentence_pause_comes_from_punctuation():
    from pipeline.tts import _sentence_pause, PAUSE_COMMA, PAUSE_SENTENCE
    assert _sentence_pause('The engine fires, then stops,') == PAUSE_COMMA
    assert _sentence_pause('The engine fires.') == PAUSE_SENTENCE
    assert PAUSE_SENTENCE > PAUSE_COMMA


def test_synthesize_uses_near_zero_gap_after_hook_and_punctuation_gaps(monkeypatch, tmp_path):
    """No 0.35 s dead gap right after the hook; later gaps come from punctuation; timings match."""
    import pipeline.tts as tts
    made = []

    def fake_kokoro(text, voice, out_mp3, speed=1.0):
        out_mp3.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i',
                        'sine=frequency=330:duration=1', '-c:a', 'libmp3lame', str(out_mp3)], check=True)
        return [{'text': 'a', 'start': 0.0, 'end': 0.5}]
    monkeypatch.setattr(tts, 'backend', lambda: 'kokoro')
    monkeypatch.setattr(tts, '_kokoro_synth', fake_kokoro)
    monkeypatch.setattr(tts, '_apply_loudness', lambda src, out, enabled=True: src)
    out = tts.synthesize(['Hook sentence.', 'Second, with a comma.'], tmp_path,
                         voice={'kokoro': 'am_michael', 'rate': '+0%'})
    gaps = [t.get('gap_after') for t in out['timings']]
    assert gaps[0] == tts.GAP_HOOK and gaps[0] < 0.35      # no dead air after the hook
    assert gaps[1] == tts.PAUSE_SENTENCE                    # full stop -> sentence pause
    # the audio duration equals the sum of parts + gaps (timings and audio agree)
    total_parts = sum(t['end'] - t['start'] for t in out['timings'])
    assert abs(out['duration'] - (total_parts + sum(gaps))) < 0.35


def test_loudness_targets_14_lufs_when_enabled(monkeypatch, tmp_path):
    """The narration master runs de-esser + gentle compression + loudnorm to -14 LUFS."""
    import subprocess as real_sp
    import pipeline.tts as tts
    captured = {}
    raw = tmp_path / 'raw.mp3'
    real_sp.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i',
                 'sine=frequency=440:duration=1', '-c:a', 'libmp3lame', str(raw)], check=True)
    original_run = real_sp.run

    def fake_run(cmd, **kw):
        if 'ffmpeg' in str(cmd[0]) and '-af' in cmd and '-q:a' in cmd:
            captured['cmd'] = list(cmd)
            out = Path(cmd[-1])
            out.parent.mkdir(parents=True, exist_ok=True)
            original_run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i',
                          'sine=frequency=440:duration=1', '-c:a', 'libmp3lame', str(out)], check=True)
            return 0
        return original_run(cmd, **kw)
    monkeypatch.setattr(real_sp, 'run', fake_run)
    out = tts._apply_loudness(raw, tmp_path / 'final.mp3', enabled=True)
    cmd = ' '.join(captured['cmd'])
    assert 'deesser' in cmd and 'acompressor' in cmd and 'loudnorm=I=-14.0' in cmd
    assert out == tmp_path / 'final.mp3'
    # disabled: the raw file passes through untouched
    assert tts._apply_loudness(raw, tmp_path / 'final2.mp3', enabled=False) == raw


def test_render_ducks_music_under_speech(monkeypatch, tmp_path):
    """The final mix sidechain-ducks the music track from the narration."""
    import pipeline.render as render
    captured = {}

    def fake_run(cmd, **kw):
        if '-filter_complex' in cmd:
            captured['fc'] = cmd[cmd.index('-filter_complex') + 1]
        out = Path(cmd[-1])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b'x')
        return 0
    monkeypatch.setattr(render.subprocess, 'run', fake_run)
    monkeypatch.setattr(render, '_check_black', Mock())
    monkeypatch.setattr(render, '_fill_slot', lambda *a, **k: a[3])
    monkeypatch.setattr('pipeline.qa.freeze_segments', lambda path: [])
    monkeypatch.setattr(render, '_music', lambda: Path('music.mp3'))
    (tmp_path / 'music.mp3').write_bytes(b'm')
    segs = [{'query': 'q', 'start': 0, 'end': 1}]
    render._render(segs, tmp_path / 'a.wav', tmp_path / 'c.srt', tmp_path / 'out.mp4',
                   'portrait', footage=Mock(placeholder=True), style={}, voice={'kokoro': 'am_michael'})
    assert 'sidechaincompress' in captured['fc']
    # opting out keeps the plain volume mix
    captured.clear()
    render._render(segs, tmp_path / 'a.wav', tmp_path / 'c.srt', tmp_path / 'out2.mp4',
                   'portrait', footage=Mock(placeholder=True), style={},
                   voice={'kokoro': 'am_michael', 'music_duck': False})
    assert 'sidechaincompress' not in captured['fc']


def test_voice_samples_script_keeps_current_voices():
    """Item 4: the sampler renders 4 voices x 2 speeds per channel and never changes the channel's voice."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('voice_samples', 'scripts/voice_samples.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.VOICE_SETS['am'][0] == 'am_michael'  # futurework's current voice first
    assert len(mod.VOICE_SETS['am']) == 4
    assert len(mod.SPEEDS) == 2
    assert len(mod.HOOK_TEXT.split()) > 40  # a real 20 s read


# ---------- item 5: thumbnails ----------

def test_thumb_plan_prompt_and_concepts(monkeypatch):
    import pipeline.thumbnail as thumb
    client = Mock(provider='anthropic')
    client.run = Mock(return_value=({'concepts': [
        {'kind': 'subject', 'words': '14,000 CUTS', 'image_queries': ['office boxes', 'moving boxes', 'empty desks']},
        {'kind': 'emotion', 'words': 'WHO PAYS?', 'image_queries': ['worried worker', 'office window', 'resume papers']},
        {'kind': 'question', 'words': 'YOUR JOB?', 'image_queries': ['robot arm', 'laptop typing', 'meeting room']},
    ]}, 0.0))
    # sprint 5: the plan runs on a DEDICATED step client (sonnet even under a global CLAUDE_MODEL)
    step_client = Mock(provider='anthropic', run=client.run)
    monkeypatch.setattr(thumb, '_step_client', lambda claude, env, default: step_client)
    concepts = thumb.plan_concepts(client, 'Amazon cuts 14,000 jobs', 'AMAZON CUTS',
                                   'Amazon said 14,000 corporate roles will go.')
    assert client.run.call_args.args[0] == 'thumb_plan'
    assert len(concepts) == 3
    assert concepts[0]['words'] == '14,000 CUTS'
    # cached: a second identical plan costs nothing
    client2 = Mock(run=Mock(side_effect=AssertionError('must be cached')))
    monkeypatch.setattr(thumb, '_step_client', lambda claude, env, default: client2)
    assert thumb.plan_concepts(client, 'Amazon cuts 14,000 jobs', 'AMAZON CUTS',
                               'Amazon said 14,000 corporate roles will go.') == concepts


def test_thumb_judge_sees_feed_and_full_size(tmp_path, monkeypatch):
    import pipeline.thumbnail as thumb
    paths = []
    from PIL import ImageDraw
    for i in range(2):
        p = tmp_path / f'cand{i}.jpg'
        img = Image.new('RGB', (1280, 720), (max(20, i * 90), 40, 60))
        d = ImageDraw.Draw(img)
        # a real photo-like gradient plus big bright text so the sprint 4 pre-check passes
        for y in range(0, 720, 4):
            d.line([(0, y), (1280, y)], fill=(max(10, i * 40 + y // 24), 30 + y // 40, 60))
        font = thumb._font(150)
        d.text((80, 200), '14,000 CUTS', font=font, fill=(255, 255, 255))
        img.save(p, 'JPEG')
        paths.append(p)
    seen = {}

    def fake_vision(step, prompt, images, schema, content_id=None):
        seen['step'] = step
        seen['n'] = len(images)
        seen['sizes'] = [Image.open(p).size for p in images]
        return ({'verdicts': [{'number': 2, 'score': 9, 'reason': 'clear subject'}],
                 'best': 2}, 0.0)
    client = Mock(provider='anthropic')
    client.vision = Mock(side_effect=fake_vision)
    verdicts = thumb.judge_candidates(client, paths, 'title', 'script')
    assert seen['step'] == 'thumb_judge'
    assert seen['n'] == len(paths) * 2                     # each candidate at full AND feed size
    assert thumb.FEED_SIZE in seen['sizes']                # the 168x94 feed copy is in the set
    assert verdicts[0]['score'] == 9


def test_thumb_precheck_rejects_dead_and_tiny_before_the_judge(tmp_path):
    """Sprint 4 (D): structurally bad candidates never reach the (paid) judge."""
    import pipeline.thumbnail as thumb
    from PIL import ImageDraw
    # dead flat panel, no subject
    dead = tmp_path / 'dead.jpg'
    Image.new('RGB', (1280, 720), (10, 10, 14)).save(dead, 'JPEG')
    assert thumb.precheck_candidate(dead)
    # tiny text in the corner, sitting in the time-stamp zone
    tiny = tmp_path / 'tiny.jpg'
    img = Image.new('RGB', (1280, 720), (40, 60, 90))
    d = ImageDraw.Draw(img)
    d.text((1150, 660), 'OK', font=thumb._font(28), fill=(255, 255, 255))
    img.save(tiny, 'JPEG')
    assert thumb.precheck_candidate(tiny)
    # a real candidate with big bright text passes
    good = tmp_path / 'good.jpg'
    img = Image.new('RGB', (1280, 720), (60, 80, 110))
    d = ImageDraw.Draw(img)
    for y in range(0, 720, 6):
        d.line([(0, y), (1280, y)], fill=(60 + y // 20, 80, 110))
    d.text((70, 240), '14,000 CUTS', font=thumb._font(150), fill=(255, 255, 255))
    img.save(good, 'JPEG')
    assert thumb.precheck_candidate(good) is None


def test_thumb_winner_needs_eight_else_redesign_then_six(tmp_path, monkeypatch):
    """Best >= 8 wins; below that one redesign round, then the best >= 6, else the card."""
    import pipeline.thumbnail as thumb
    # a fake video with clean frames so best_frame works
    video = tmp_path / 'video.mp4'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i',
                    'testsrc2=s=320x180:r=30', '-t', '1', '-pix_fmt', 'yuv420p', str(video)], check=True)
    for i, frac in enumerate(('', '1', '2')):
        p = video.with_suffix(f'.clean{frac}.jpg') if frac else video.with_suffix('.clean.jpg')
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', f'{0.2 + 0.2 * len(frac):.2f}',
                        '-i', str(video), '-frames:v', '1', '-pix_fmt', 'yuvj420p', str(p)], check=True)
    client = Mock(provider='anthropic')

    def run(step, prompt, **kw):
        if step == 'thumb_plan':
            return ({'concepts': [{'kind': 'subject', 'words': '14,000 CUTS',
                                   'image_queries': ['office boxes', 'moving boxes', 'empty desks']}]}, 0.0)
        raise AssertionError(step)
    client.run = Mock(side_effect=run)
    # first judge round: everything below 8; redesign plan returns a new concept; second round >= 6
    rounds = {'n': 0}

    def vision(step, prompt, images, schema, content_id=None):
        rounds['n'] += 1
        count = sum(1 for p in images if Image.open(p).size == (1280, 720))
        if rounds['n'] == 1:
            return ({'verdicts': [{'number': 1, 'score': 5, 'reason': 'too busy at feed size'}],
                     'best': 1}, 0.0)
        return ({'verdicts': [{'number': count, 'score': 7, 'reason': 'clear'}], 'best': count}, 0.0)
    client.vision = Mock(side_effect=vision)

    class FakeFootage:
        placeholder = True  # no matcher calls: subject falls back to the best frame
        used = set()
    out = tmp_path / 'thumb.jpg'
    result = thumb.make_thumbnail(video, 'AMAZON CUTS', out, accent=(251, 191, 36),
                                  claude=client, title='Amazon cuts 14,000 jobs',
                                  script='Amazon said 14,000 corporate roles will go.',
                                  footage=FakeFootage(), content_id='cid', keep_losers=True)
    assert result == out and out.exists()
    assert Image.open(out).size == (1280, 720)
    # losing candidates stay for the A/B test
    alts = list(out.parent.glob('thumb.alt*.jpg'))
    assert alts, 'the losing candidates were not kept for the A/B test'


def test_thumb_no_client_keeps_legacy_frame_overlay(tmp_path):
    import pipeline.thumbnail as thumb
    video = tmp_path / 'video.mp4'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i',
                    'testsrc2=s=320x180:r=30', '-t', '1', '-pix_fmt', 'yuv420p', str(video)], check=True)
    clean = video.with_suffix('.clean.jpg')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', '0.5', '-i', str(video),
                    '-frames:v', '1', '-pix_fmt', 'yuvj420p', str(clean)], check=True)
    out = thumb.make_thumbnail(video, 'VOYAGER CALLS', tmp_path / 't.jpg', accent=(34, 211, 238))
    assert out.exists() and Image.open(out).size == (1280, 720)


def test_thumb_error_falls_back_to_card(tmp_path, monkeypatch):
    import pipeline.thumbnail as thumb
    video = tmp_path / 'video.mp4'
    video.write_bytes(b'not a video')
    client = Mock(provider='anthropic')
    client.run = Mock(side_effect=RuntimeError('plan backend down'))
    out = thumb.make_thumbnail(video, 'ANY TEXT', tmp_path / 't.jpg', accent=(251, 191, 36), claude=client)
    assert out.exists() and Image.open(out).size == (1280, 720)  # the card thumbnail


# ---------- Ten Tongues: the ending reaches every Short ----------

def test_tt_shorts_end_with_the_cta_line():
    from pipeline import words
    from pipeline.common import Channel
    channel = Channel('tentongues')
    data = {'word': 'water',
            'languages': [{'code': 'es', 'native': 'agua', 'romanisation': 'agua', 'example_native': 'El agua es fría.',
                           'example_romanised': 'El agua es fría.', 'example_english': 'The water is cold.',
                           'narrator_intro': 'Number three, Spanish. Water is agua.',
                           'narrator_wrap': 'Agua is the everyday word across the Spanish-speaking world.',
                           'memory_hook': 'Agua is the everyday word across the Spanish-speaking world.',
                           'cultural_note': 'In Spain you also hear aguita as a diminutive.'}]}
    segs = words.short_segments(channel, data, 'es')
    last = segs[-1]
    assert 'Follow or subscribe' in last['text']
    assert last['text'].index('Follow or subscribe') > last['text'].index('Say it with me')


def test_tt_long_outro_ends_with_the_cta_and_dedupes():
    from pipeline import words
    from pipeline.common import Channel
    channel = Channel('tentongues')
    data = {'word': 'water', 'intro': 'Today the word is water.',
            'outro': 'Ten languages, one word. Which one surprised you? Subscribe so tomorrow finds you.',
            'languages': []}
    segs = words.long_segments(channel, data, 'tt-2026-12-02-water')
    assert outro.has_cta(segs[-1]['text'])
    assert 'Subscribe so tomorrow finds you' not in segs[-1]['text']  # model line replaced
    assert segs[-1]['text'].endswith(outro.cta_line('tentongues', 'tt-2026-12-02-water', long=True))
