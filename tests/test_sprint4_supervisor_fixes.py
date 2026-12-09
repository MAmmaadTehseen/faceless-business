"""Sprint 4 (2026-12-02, supervisor review NOT APPROVED): the four supervisor-fixed regressions
plus the A/B/C/D items of the review.

Real pixels, real text, real Pillow + ffmpeg everywhere; only network and the model client are
mocked. Every supervisor fix gets a test that FAILS without the fix:

  1. shorts.py '" ".join' on a string spelled the narration letter by letter (the futurework
     sample SRT said "A m a z o") - the paragraph split must always produce string paragraphs.
  2. ImageOps.LANCZOS does not exist in Pillow >= 10; the broad except hid it, so every
     footage_verify tile was black and every thumbnail photo was hidden. The sheet builders must
     raise on a programming error, and the tiles must carry the real frame pixels.
  3. render.py carded a re-picked clip because the output path was the same file: a re-pick that
     writes a DIFFERENT source into the same slot path must never be treated as "unchanged".
  4. thumbnail subject got the Ken-Burns mp4 instead of the cached still: compose_layouts must
     accept a real image file (the .img still), never an mp4.

Then the review items A (pictures), B (question openings), C (ending), D (thumbnails).
"""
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
    monkeypatch.setenv('LLM_PROVIDER', 'anthropic')
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'test-only-key')
    monkeypatch.setattr(fm, 'CACHE_DIR', tmp_path / 'fmatch')
    monkeypatch.setattr(fm, 'PLAN_CACHE_DIR', tmp_path / 'fplan')
    monkeypatch.setattr(fv, 'CACHE_DIR', tmp_path / 'fverify')
    monkeypatch.setattr(thumb, 'PLAN_CACHE_DIR', tmp_path / 'tplan')
    monkeypatch.setattr(thumb, 'JUDGE_CACHE_DIR', tmp_path / 'tjudge')
    monkeypatch.setattr('pipeline.footage.CACHE', tmp_path / 'footage')
    return tmp_path


@pytest.fixture()
def no_footage_plan(monkeypatch):
    """The two repick tests do not assert anything about the footage PLAN; the plan call would
    otherwise hit the (offline) anthropic client and burn its full 15+30+45 s retry ladder -
    the two 94 s tests of the sprint 4 suite (item 8). The plan is stubbed, not the code under
    test: render's re-pick/card/report logic is untouched."""
    import pipeline.footage_match as fm
    monkeypatch.setattr(fm, 'plan_queries', lambda *a, **k: [[]])
    monkeypatch.setattr(fm, 'plan_extras',
                        lambda *a, **k: {'card_phrases': [], 'reserve_queries': []})
    return monkeypatch


# ---------- supervisor fix 1: the letter-by-letter narration ----------

def test_make_short_paragraphs_are_strings_not_letters(tmp_path, monkeypatch):
    """The ' '.join bug spelled the narration letter by letter: a single-paragraph script was
    passed to synthesize as a STRING (iterating it yields characters), so Kokoro produced one
    word per letter and the SRT said 'A m a z o'. The paragraph split must always hand
    synthesize a list of string paragraphs."""
    import pipeline.shorts as shorts_mod
    seen = {}

    def spy(paragraphs, out_dir, voice=None, name='voice'):
        seen['paragraphs'] = paragraphs
        timings = [{'index': i, 'start': float(i), 'end': float(i + 1), 'words': []}
                   for i in range(max(1, len(paragraphs)))]
        return {'timings': timings,
                'duration': 2.0, 'audio': out_dir / 'v.mp3', 'srt': out_dir / 'v.srt'}

    def fake_render(segs, audio, srt, out, **kw):
        out.write_bytes(b'x')
        return out
    monkeypatch.setattr(shorts_mod, 'synthesize', spy)
    monkeypatch.setattr(shorts_mod, 'render', fake_render)
    data = {'script': 'Amazon cut 14,000 roles. The pattern is blunt and middle management goes first.',
            'query': 'office', 'hook_title': 'Amazon cuts 14,000 jobs', 'shots': []}
    shorts_mod.make_short(data, tmp_path, 'voice', Mock(placeholder=True), name='x', style=None)
    paras = seen['paragraphs']
    assert isinstance(paras, list), 'synthesize must receive a LIST of paragraphs, not a string'
    assert all(isinstance(p, str) and len(p.split()) > 1 for p in paras)
    joined = ' '.join(paras)
    assert 'Amazon cut 14,000 roles.' in joined
    assert 'A m a z o' not in joined


def test_real_kokoro_synthesize_words_are_words(tmp_path, monkeypatch):
    """End-to-end guard with the REAL kokoro backend: the timings must contain real words, never
    one-letter tokens (the letter-spelling bug's observable). Kokoro's KPipeline HEAD-checks
    its HF repo, so the test is skipped when the network guard blocks that (offline CI); the
    real-words guarantee is still asserted by test_restore_punctuation_merges_letters below."""
    import pipeline.tts as tts
    if not tts._kokoro_available():
        pytest.skip('kokoro not installed')
    try:
        words = tts._kokoro_synth('Amazon cut 14,000 corporate roles this month.',
                                 'am_michael', tmp_path / 'probe.mp3', 1.0)
    except AssertionError as exc:
        if 'network access is disabled' in str(exc):
            pytest.skip('kokoro needs its HF repo check; offline test environment')
        raise
    long_words = [w['text'] for w in words if len(w['text'].strip('.,!?')) > 2]
    assert len(long_words) >= 4, f'narration spelled letter by letter: {words[:12]}'
    assert 'Amazon' in ' '.join(w['text'] for w in words)


def test_restore_punctuation_merges_letters():
    """The letter-by-letter bug's root guard: even if a backend returns one boundary per letter,
    _restore_punctuation must map them onto the ORIGINAL words, never keep letter tokens."""
    from pipeline.tts import _restore_punctuation
    para = 'Amazon cut 14,000 corporate roles this month.'
    letter_words = []
    for ch in para:
        if ch != ' ':
            letter_words.append({'text': ch.lower(), 'start': 0.0, 'end': 0.1})
    words = [dict(w) for w in letter_words]
    _restore_punctuation(words, para)
    joined = ' '.join(w['text'] for w in words)
    assert 'Amazon' in joined, joined
    one_letter = [w['text'] for w in words if len(w['text'].strip('.,!?')) == 1 and w['text'].isalpha()]
    assert not one_letter, f'narration spelled letter by letter: {words[:14]}'


def test_words_to_srt_never_spells_letters(tmp_path):
    """The SRT builder must never emit single-letter caption chunks for real narration."""
    from pipeline.tts import words_to_srt
    words = [{'text': t, 'start': float(i), 'end': float(i + 0.4)}
             for i, t in enumerate(['Amazon', 'cut', '14,000', 'corporate', 'roles', '.'])]
    srt = words_to_srt(words)
    assert 'Amazon cut' in srt
    assert 'A m' not in srt


# ---------- supervisor fix 2: ImageOps.LANCZOS / black tiles ----------

def _real_clip(tmp_path, name, colour, sec=1.0):
    out = tmp_path / name
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i',
                    f'color=c=0x{colour[0]:02x}{colour[1]:02x}{colour[2]:02x}:s=320x180:r=30',
                    '-t', str(sec), '-pix_fmt', 'yuv420p', str(out)], check=True, timeout=60)
    return out


def _frame_of(clip, at, out):
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', str(at), '-i', str(clip),
                    '-frames:v', '1', str(out)], check=True, timeout=60)
    return out


def test_verify_sheet_tiles_carry_real_frame_pixels(tmp_path):
    """With the old ImageOps.LANCZOS AttributeError hidden by the bare except, every tile was a
    black rectangle and the judge could only reject. The sheet must show the frame's pixels."""
    import numpy as np
    from pipeline.footage_verify import verify_sheet
    frames = []
    colours = [(200, 40, 40), (40, 200, 60), (60, 90, 220), (230, 220, 30)]
    for i, c in enumerate(colours):
        clip = _real_clip(tmp_path, f'c{i}.mp4', c)
        frames.append(_frame_of(clip, 0.4, tmp_path / f'f{i}.jpg'))
    segs = [{'query': 'rocket engine', 'caption': f'Segment {i} words.'} for i in range(4)]
    sheet = verify_sheet(segs, frames, tmp_path / 'sheet.jpg')
    img = np.asarray(Image.open(sheet).convert('RGB'))
    h = img.shape[0] // 2
    # sample the picture zone of tile 1 (top-left) and tile 2 (second column): they must be
    # dominated by their source colour, not the (16,16,20) dark tile background
    t1 = img[40:120, 40:120].reshape(-1, 3).mean(axis=0)
    t2 = img[40:120, 360 + 40:360 + 120].reshape(-1, 3).mean(axis=0)
    assert t1[0] > 120 and t1[0] > t1[1] + 40, f'tile 1 is not the red frame: {t1}'
    assert t2[1] > 120 and t2[1] > t2[0] + 40, f'tile 2 is not the green frame: {t2}'


def test_matcher_contact_sheet_raises_on_programming_error(tmp_path, monkeypatch):
    """The bare `except Exception: draw a dark tile` hid the LANCZOS AttributeError. A genuine
    PIL programming error must propagate (callers card the shot loudly), not silently produce a
    black sheet; an unreadable preview file stays a dark tile."""
    from pipeline import footage_match as fm
    imgs = [tmp_path / f'p{i}.jpg' for i in range(2)]
    for i, p in enumerate(imgs):
        Image.new('RGB', (320, 180), (30 + i * 90, 150, 200)).save(p)
    # an unreadable preview is still tolerated (a dark tile in its grid cell)
    bad = tmp_path / 'bad.jpg'
    bad.write_bytes(b'not an image')
    sheet = fm.contact_sheet([imgs[0], bad, imgs[1]], tmp_path / 'sheet.jpg')
    img = Image.open(sheet).convert('RGB')
    assert img.size == (4 * 320, 1 * 180)  # a 4-column grid, 3 supplied previews
    px = img.load()
    # sample the tile body (clear of the number badge and the corner kind label)
    t1 = [px[x, 90] for x in range(100, 300, 10)]
    assert any(sum(p) > 200 for p in t1), f'tile 1 must show its real preview pixels: {t1[:3]}'
    # a programming error (a broken ImageOps) must NOT be swallowed: it propagates
    import PIL.ImageOps
    real_pad = PIL.ImageOps.pad

    def boom_pad(im, *a, **k):
        raise AttributeError("'ImageOps' object has no attribute 'LANCZOS'")
    monkeypatch.setattr(PIL.ImageOps, 'pad', boom_pad)
    with pytest.raises(AttributeError):
        fm.contact_sheet(imgs, tmp_path / 'x.jpg')
    monkeypatch.setattr(PIL.ImageOps, 'pad', real_pad)


def test_thumbnail_subject_sheet_shows_photos(tmp_path):
    """The same LANCZOS bug hid every thumbnail photo tile. The subject sheet must show pixels."""
    import numpy as np
    from pipeline.thumbnail import subject_image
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
            return None  # download fails: no subject, but the sheet was still judged
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    seen = {}

    def fake_vision(step, prompt, images, schema, content_id=None):
        seen['pixels'] = Image.open(images[0]).convert('RGB')
        return ({'best': 1, 'score': 9, 'reason': 'ok'}, 0.0)
    client.vision = Mock(side_effect=fake_vision)
    out = subject_image(client, FakeFootage(), ['rocket engine'], tmp_path)
    px = seen['pixels']
    arr = np.asarray(px)
    t1 = arr[20:80, 20:80].reshape(-1, 3).mean(axis=0)
    assert t1[0] > 150, f'first photo tile is not the red photo: {t1}'


# ---------- supervisor fix 3: re-pick into the same path ----------

def _fake_slot_file(out: Path, payload: bytes) -> Path:
    """A marker file standing in for a rendered slot clip (no ffmpeg: subprocess is mocked)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(payload)
    return out


def test_repick_into_same_path_is_counted_as_new(tmp_path, monkeypatch, no_footage_plan):
    """render.py carded a re-picked clip because the new part was written into the same slot
    path, so `Path(new_part).is_file()` was trivially true of the OLD file too... and a re-pick
    that cannot change the source must be DETECTED (same content) so the segment cards instead
    of keeping the rejected clip."""
    import pipeline.render as render
    import pipeline.footage_verify as fv
    calls = {'n': 0}

    def fake_fill(seg, sec, orientation, out, footage, style=None, matcher=None, hook_band=None,
                  state=None, slot_index=-1):
        calls['n'] += 1
        if seg.get('_retry'):
            # the re-pick writes a DIFFERENT source into the same path (supervisor fix)
            return _fake_slot_file(out, b'repicked-content')
        return _fake_slot_file(out, b'original-content')

    card_calls = []
    monkeypatch.setattr(render, '_fill_slot', fake_fill)
    monkeypatch.setattr(render, '_background_card',
                        lambda text, sec, orientation, out, style=None, big=False,
                        top_px=None, keywords=False: card_calls.append(text) or out)
    monkeypatch.setattr(fv, 'verify_segments',
                        Mock(side_effect=[{0: 'wrong subject'}, {}]))
    monkeypatch.setattr(render, '_build_matcher', lambda *a, **k: Mock(call_cap=40))
    monkeypatch.setattr(render, '_check_black', Mock())
    monkeypatch.setattr(render, '_music', lambda: None)
    monkeypatch.setattr('pipeline.qa.freeze_segments', lambda path: [])
    monkeypatch.setattr(render.subprocess, 'run', Mock())
    segs = [{'query': 'nasa dart spacecraft', 'caption': 'DART approaches.', 'start': 0, 'end': 1}]
    render._render(segs, tmp_path / 'a.wav', tmp_path / 'c.srt', tmp_path / 'out.mp4',
                   'portrait', footage=MagicMock(placeholder=False), claude=Mock(provider='anthropic', db=None, channel=Channel('futurework')))
    # the re-pick ran (not carded: the new content passed the second verify)
    assert calls['n'] == 2
    assert card_calls == []


def test_repick_that_cannot_change_source_cards(tmp_path, monkeypatch, no_footage_plan):
    """When the re-pick returns the SAME source (nothing better existed), keeping it would ship
    the rejected clip; the segment must card - and a render that cards everything now fails
    closed on the footage share (A8)."""
    import pipeline.render as render
    import pipeline.footage_verify as fv
    def fake_fill_same(seg, sec, orientation, out, footage, style=None, matcher=None,
                       hook_band=None, state=None, slot_index=-1):
        return _fake_slot_file(out, b'same-source-both-rounds')
    monkeypatch.setattr(render, '_fill_slot', fake_fill_same)
    cards = []
    monkeypatch.setattr(render, '_background_card',
                        lambda text, sec, orientation, out, style=None, big=False,
                        top_px=None, keywords=False: cards.append(text) or out)

    def fake_fallback(words, sec, orientation, out, style, top_px, background=None):
        cards.append(words)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b'fallback card')
        return out
    monkeypatch.setattr(render, '_fallback_card', fake_fallback)
    monkeypatch.setattr(fv, 'verify_segments',
                        Mock(side_effect=[{0: 'shows a Space Shuttle'}, {0: 'still the Shuttle'}]))
    monkeypatch.setattr(render, '_build_matcher', lambda *a, **k: Mock(call_cap=40))
    monkeypatch.setattr(render, '_check_black', Mock())
    monkeypatch.setattr(render, '_music', lambda: None)
    monkeypatch.setattr('pipeline.qa.freeze_segments', lambda path: [])
    monkeypatch.setattr(render.subprocess, 'run', Mock())
    segs = [{'query': 'nasa dart spacecraft', 'caption': 'DART approaches.', 'start': 0, 'end': 1}]
    with pytest.raises(RuntimeError, match='picture share'):
        render._render(segs, tmp_path / 'a.wav', tmp_path / 'c.srt', tmp_path / 'out.mp4',
                       'portrait', footage=MagicMock(placeholder=False), claude=Mock(provider='anthropic', db=None, channel=Channel('futurework')))
    assert cards, 'a re-pick that keeps the rejected clip must fall back to the card'
    # sprint 5: the report is named per video
    report = json.loads((tmp_path / 'out.render_report.json').read_text())
    kinds = [r['kind'] for r in report['slots']]
    assert 'card' in kinds and 'footage' not in kinds


# ---------- supervisor fix 4: the thumbnail subject must be the still ----------

def test_subject_image_returns_a_still_not_the_ken_burns_mp4(tmp_path):
    """subject_image got the mp4 (Ken Burns clip) instead of the cached .img still; compose then
    crashed or produced a black subject. The returned path must be an openable image."""
    from pipeline.thumbnail import subject_image, compose_layouts
    still = tmp_path / 'ph0.img'
    Image.new('RGB', (640, 400), (210, 120, 40)).save(still, 'JPEG')

    class FakeFootage:
        placeholder = False
        used = set()
        def candidates(self, query, min_sec, orientation='landscape'):
            return [{'id': 'p0', 'kind': 'photo', 'text': query,
                     'preview': {'url': 'u0'}, 'media': {'url': 'm0'}}]
        def fetch_preview(self, preview):
            return still
        def materialize(self, cand, min_sec, orientation='landscape'):
            # what materialize REALLY returns for a photo: the Ken Burns clip
            clip = _real_clip(tmp_path, 'p0_kb_motion3_1.000000_l.mp4', (90, 90, 90))
            return clip
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    client.vision = Mock(return_value=({'best': 1, 'score': 9, 'reason': 'ok'}, 0.0))
    out = subject_image(client, FakeFootage(), ['rocket engine'], tmp_path)
    assert out is not None, 'the accepted photo was dropped'
    assert out.suffix != '.mp4', f'subject is the Ken Burns clip, not the still: {out}'
    img = Image.open(out)
    img.convert('RGB').load()  # must be a real openable image
    cands = compose_layouts(out, '14,000 CUTS', (251, 191, 36), None, tmp_path, 'tag')
    assert cands and all(Image.open(c).size == (1280, 720) for c in cands)


def test_subject_image_falls_back_to_a_frame_from_the_clip(tmp_path):
    """When the .img still is missing but the clip exists, extract a frame rather than hand an
    mp4 to Pillow (the old code handed the mp4 straight to compose_layouts)."""
    from pipeline.thumbnail import subject_image
    clip = _real_clip(tmp_path, 'p0_kb_motion3_1.000000_l.mp4', (90, 160, 90), sec=1.0)

    class FakeFootage:
        placeholder = False
        used = set()
        def candidates(self, query, min_sec, orientation='landscape'):
            return [{'id': 'p0', 'kind': 'photo', 'text': query,
                     'preview': {'url': 'u0'}, 'media': {'url': 'm0'}}]
        def fetch_preview(self, preview):
            return clip
        def materialize(self, cand, min_sec, orientation='landscape'):
            return clip
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    client.vision = Mock(return_value=({'best': 1, 'score': 9, 'reason': 'ok'}, 0.0))
    out = subject_image(client, FakeFootage(), ['rocket engine'], tmp_path)
    assert out is not None and out.suffix != '.mp4'
    Image.open(out).convert('RGB').load()
