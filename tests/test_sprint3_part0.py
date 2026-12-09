"""Sprint 2 close-out (2026-12-02 items 0a-0f) + sprint 3 footage-verify tests.

Real fonts, real renders where geometry matters; mocked model clients everywhere.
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
    monkeypatch.setattr(fm, 'CACHE_DIR', tmp_path / 'fmatch')
    monkeypatch.setattr(fm, 'PLAN_CACHE_DIR', tmp_path / 'fplan')
    monkeypatch.setattr(fv, 'CACHE_DIR', tmp_path / 'fverify')
    monkeypatch.setattr('pipeline.footage.CACHE', tmp_path / 'footage')
    return tmp_path


# ---------- 0a: never break a word; text above the caption band, also under a hook ----------

def test_fit_card_lines_never_splits_inside_a_word():
    """'8,471 FOLDERS' must render as whole words (was 'FOL / DERS'), shrinking the font instead."""
    from pipeline.render import fit_card_lines, font_for, CAPTION_BAND_PORTRAIT
    from PIL import ImageFont
    for key in ('futurework', 'escapevelocity'):
        style = Channel(key).style
        for text in ('8,471 FOLDERS', '2 BILLION LOGINS', 'DIMORPHOS ' * 8):
            lines = fit_card_lines(text, style, 1080, max_lines=3,
                                   start_size=1080 // 6, zoom_factor=1.05)
            joined = " ".join(l for l, _ in lines)
            for word in text.split():
                assert word in joined, (key, text, lines)  # every whole word survives
            for line, size in lines:
                f = ImageFont.truetype(str(font_for(style, 'headline')), size)
                assert f.getlength(line) * 1.05 <= 1080 * (1 - 2 * 0.08)


def test_stat_card_block_ends_above_the_caption_band_under_a_hook(tmp_path, monkeypatch):
    """The '2 BILLION LOGINS' card under a hook title ends above the burned captions."""
    import pipeline.render as render
    import re as _re
    captured = {}

    def fake_run(cmd, **kw):
        if '-vf' in cmd and 'drawtext=' in cmd[cmd.index('-vf') + 1]:
            captured['vf'] = cmd[cmd.index('-vf') + 1]
        out = Path(cmd[-1])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b'x')
        return 0
    monkeypatch.setattr(render.subprocess, 'run', fake_run)
    hook_band = 488  # two fitted hook lines on portrait
    render._background_card('2 BILLION LOGINS', 2.5, 'portrait', tmp_path / 'card.mp4',
                            {'accent': (251, 191, 36), 'bg': (32, 32, 40)}, big=True, top_px=hook_band)
    vf = captured['vf']
    band = render.caption_band_top('portrait', 1920)
    y = [int(m) for m in _re.findall(r'y=(\d+)', vf)]
    # drawtext y positions (the drawbox y=0 at the top bar is not a drawtext y)
    ys = [int(m) for m in _re.findall(r'drawtext=[^:]*:[^:]*:.*?y=(\d+)', vf)]
    assert ys and all(v >= hook_band for v in ys), vf        # starts below the hook box
    size = int(_re.search(r'fontsize=(\d+)', vf).group(1))
    step = int(size * 1.18)
    assert max(ys) + step * len(ys) < band, (max(ys), step * len(ys), band)  # ends above captions


def test_fallback_card_under_hook_shrinks_to_stay_above_captions(tmp_path, monkeypatch):
    import pipeline.render as render
    captured = {}

    def fake_run(cmd, **kw):
        if '-vf' in cmd and 'drawtext=' in cmd[cmd.index('-vf') + 1]:
            captured['vf'] = cmd[cmd.index('-vf') + 1]
        out = Path(cmd[-1])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b'x')
        return 0
    monkeypatch.setattr(render.subprocess, 'run', fake_run)
    render._background_card('Nearly 2 billion logins were leaked this week.', 2.5, 'portrait',
                            tmp_path / 'fb.mp4', {'accent': (34, 211, 238), 'bg': (4, 7, 14)},
                            top_px=488, keywords=True)
    vf = captured['vf']
    import re as _re
    band = render.caption_band_top('portrait', 1920)
    sizes = [int(s) for s in _re.findall(r'fontsize=(\d+)', vf)]
    ys = [int(m) for m in _re.findall(r'y=(\d+)', vf)]
    assert sizes and ys
    step = int(max(sizes) * 1.15)
    assert max(ys) + step * len(set(ys)) < band, (max(ys), step, band)


# ---------- 0b/0f: judge rules ----------

def test_matcher_prompt_carries_named_thing_and_tone_rules():
    from pipeline.footage_match import _prompt, NAMED_THING_RULE, VIOLENCE_RULE, TEXT_SCREEN_RULE
    prompt = _prompt('DART spacecraft', 'DART hit Dimorphos.', 4, 'DART', 'NASA crashed DART into Dimorphos.')
    assert NAMED_THING_RULE in prompt
    assert 'Space Shuttle for DART' in prompt          # the supervisor's exact miss
    assert 'Victoria crater' in prompt or 'asteroid impact' in prompt
    assert VIOLENCE_RULE in prompt
    assert 'weapons' in prompt and 'guns' in prompt
    assert TEXT_SCREEN_RULE in prompt
    assert 'title card' in prompt and 'countdown clock' in prompt


def test_sheet_labels_tiles_video_and_photo(tmp_path):
    from pipeline.footage_match import contact_sheet
    imgs = []
    for i in range(4):
        p = tmp_path / f'p{i}.jpg'
        Image.new('RGB', (320, 180), (i * 40, 80, 120)).save(p, 'JPEG')
        imgs.append(p)
    sheet = contact_sheet(imgs, tmp_path / 'sheet.jpg', kinds=['video', 'photo', 'video', 'photo'])
    img = Image.open(sheet).convert('RGB')
    # the corner labels are drawn: sample the label strip colour difference between a VIDEO
    # and a PHOTO tile (green-ish 120,255,140 vs yellow-ish 255,214,90)
    px = img.load()
    greens = sum(1 for x in range(320 - 92, 320, 2) for y in range(180 - 32, 180, 2)
                 if px[x, y][1] > px[x, y][0])
    assert greens > 0, 'no VIDEO label found on any tile'


def test_photo_never_beats_a_video_and_runs_are_a_preference(tmp_path):
    """0d: a photo is accepted only when no video scored >= 7. Sprint 4 (A3): a run of 2
    photos is fine, and a good moving photo ALWAYS beats a card - the run rule defers the
    third pick to reserves/moments first, but the photo still wins over carding the slot."""
    import pipeline.footage_match as fm
    from tests.test_footage_match import _ready, _image, FakeFootage

    cands = [{'id': 'pb-photo', 'kind': 'photo', 'text': 'rocket engine photo',
              'preview': {'url': 'https://img.example/photo.jpg'},
              'media': {'url': 'https://cdn.example/photo.img'}},
             {'id': 'pb-video', 'kind': 'video', 'text': 'rocket engine video',
              'preview': {'url': 'https://img.example/video.jpg'},
              'media': {'url': 'https://cdn.example/video.mp4'}}]
    previews = {c['preview']['url']: _image(tmp_path / f"pv{c['id']}.jpg") for c in cands}
    files = {c['id']: tmp_path / f"{c['id']}.mp4" for c in cands}
    footage = FakeFootage(cands, previews=previews, files=files)
    # the judge picks the PHOTO tile (tile 1) with score 9; the code must still take the video
    m = fm.FootageMatch(Mock(provider='anthropic'), footage, call_cap=12)
    m._client = Mock(vision=Mock(return_value=({'best': 1, 'score': 9, 'reason': 'bright photo'}, 0.0)))
    path = m.pick('rocket engine', {'caption': 'The engine fires.'}, 4.0)
    assert path == files['pb-video']
    assert m.last_pick_was_photo is False
    # a second, video-only judgement can return the video directly
    cands2 = [cands[1]]
    footage2 = FakeFootage(cands2, previews={cands[1]['preview']['url']: _image(tmp_path / 'pv2.jpg')},
                           files={cands[1]['id']: tmp_path / 'v2.mp4'})
    m2 = fm.FootageMatch(Mock(provider='anthropic'), footage2, call_cap=12)
    m2._client = Mock(vision=Mock(return_value=({'best': 1, 'score': 9, 'reason': 'ok'}, 0.0)))
    assert m2.pick('rocket engine', {'caption': 'Again.'}, 4.0) == tmp_path / 'v2.mp4'
    # photos ARE allowed when no video qualifies
    cands3 = [{'id': 'pb-photo', 'kind': 'photo', 'text': 'rocket engine photo',
               'preview': {'url': 'https://img.example/photo.jpg'},
               'media': {'url': 'https://cdn.example/photo.img'}},
              {'id': 'pb-photo-b', 'kind': 'photo', 'text': 'rocket engine nozzle photo',
               'preview': {'url': 'https://img.example/photob.jpg'},
               'media': {'url': 'https://cdn.example/photob.img'}},
              {'id': 'pb-photo-c', 'kind': 'photo', 'text': 'engine test stand photo',
               'preview': {'url': 'https://img.example/photoc.jpg'},
               'media': {'url': 'https://cdn.example/photoc.img'}}]
    previews3 = {c['preview']['url']: _image(tmp_path / f"pv{c['id']}.jpg") for c in cands3}
    files3 = {c['id']: tmp_path / f"{c['id']}.mp4" for c in cands3}
    footage3 = FakeFootage(cands3, previews=previews3, files=files3)
    m3 = fm.FootageMatch(Mock(provider='anthropic'), footage3, call_cap=12)
    m3._client = Mock(vision=Mock(return_value=({'best': 1, 'score': 9, 'reason': 'ok'}, 0.0)))
    assert m3.pick('rocket engine', {'caption': 'Third shot.'}, 4.0) == files3['pb-photo']
    assert m3.last_pick_was_photo is True
    # sprint 4 A3: more photo-only shots keep taking photos - a photo beats a card, the run
    # rule is only a preference for reserves/moments, never a starvation rule
    m3._client = Mock(vision=Mock(return_value=({'best': 1, 'score': 9, 'reason': 'ok'}, 0.0)))
    assert m3.pick('engine nozzle', {'caption': 'Fourth shot, different words.'}, 4.0) == files3['pb-photo-b']
    m3._client = Mock(vision=Mock(return_value=({'best': 1, 'score': 9, 'reason': 'ok'}, 0.0)))
    assert m3.pick('engine test stand', {'caption': 'Fifth shot, other words.'}, 4.0) == files3['pb-photo-c']


def test_salvage_prefers_videos_and_photos_beat_cards(tmp_path):
    """The salvage path (download-failure fallback) prefers videos; sprint 4 (A3) a photo is
    still taken over carding the slot - the run rule is a preference, never starvation."""
    import pipeline.footage_match as fm
    from tests.test_footage_match import _image, FakeFootage
    cands = [{'id': 'pb-photo', 'kind': 'photo', 'text': 'rocket engine photo',
              'preview': {'url': 'https://img.example/photo.jpg'},
              'media': {'url': 'https://cdn.example/photo.img'}},
             {'id': 'pb-photo-2', 'kind': 'photo', 'text': 'rocket engine test photo',
              'preview': {'url': 'https://img.example/photo2.jpg'},
              'media': {'url': 'https://cdn.example/photo2.img'}},
             {'id': 'pb-photo-3', 'kind': 'photo', 'text': 'engine test stand photo',
              'preview': {'url': 'https://img.example/photo3.jpg'},
              'media': {'url': 'https://cdn.example/photo3.img'}}]
    previews = {c['preview']['url']: _image(tmp_path / f"pv{c['id']}.jpg") for c in cands}
    files = {c['id']: tmp_path / f"{c['id']}.mp4" for c in cands}
    footage = FakeFootage(cands, previews=previews, files=files)
    m = fm.FootageMatch(Mock(provider='anthropic'), footage, call_cap=12)
    m._client = Mock(vision=Mock(return_value=({'best': 1, 'score': 9, 'reason': 'ok'}, 0.0)))
    assert m.pick('rocket engine', {'caption': 'First.'}, 4.0) == files['pb-photo']
    # photo-only slots keep taking photos past the run limit: a photo beats a card (A3)
    m._client = Mock(vision=Mock(return_value=({'best': 1, 'score': 9, 'reason': 'ok'}, 0.0)))
    assert m.pick('engine nozzle', {'caption': 'Second, different narration.'}, 4.0) == files['pb-photo-2']
    m._client = Mock(vision=Mock(return_value=({'best': 1, 'score': 9, 'reason': 'ok'}, 0.0)))
    assert m.pick('engine test stand', {'caption': 'Third, more different words.'}, 4.0) == files['pb-photo-3']


def test_photo_motion_is_clearer_than_the_old_push(tmp_path):
    """0d: photos get visible motion - the new filter pans diagonally, not just a centre push."""
    from pipeline.footage import Footage
    from pipeline.qa import probe
    img = tmp_path / 'photo.bmp'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i',
                    'testsrc2=s=320x180:r=1', '-t', '1', '-frames:v', '1', str(img)], check=True)
    Footage._dims = staticmethod(lambda orientation: (160, 90))
    footage = Footage(placeholder=True)
    out = footage._ken_burns(img, 6, 'landscape')
    assert probe(out)['duration'] == pytest.approx(6, abs=0.034)
    # the first frame and the last frame differ by more than a pure-zoom push would:
    # the pan guarantees horizontal displacement on top of the zoom
    f0, f1 = tmp_path / 'f0.png', tmp_path / 'f1.png'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', '0', '-i', str(out), '-frames:v', '1', str(f0)], check=True)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', '5.5', '-i', str(out), '-frames:v', '1', str(f1)], check=True)
    import numpy as np
    a = np.asarray(Image.open(f0).convert('L'), dtype=float)
    b = np.asarray(Image.open(f1).convert('L'), dtype=float)
    assert abs(a - b).mean() > 2.0  # clearly not a static frame


# ---------- 0e: the portrait chart ----------

def test_portrait_chart_lives_above_the_caption_band():
    from pipeline import graphics
    from pipeline.render import caption_band_top
    img = graphics.chart_image('US tariff on Chinese EVs | 2023=25%, 2024=100%',
                               (1080, 1920), {'accent': (251, 191, 36), 'bg': (14, 18, 26)})
    w, h = img.size
    px = img.load()
    band = caption_band_top('portrait', h)
    bar_h = max(8, h // 60)
    # the block (title + bars) is drawn between 16% and the caption band minus a gap
    drawn = sum(1 for y in range(int(h * 0.16), band - int(h * 0.02), 4) for x in range(0, w, 8)
                if sum(px[x, y]) > 250)
    assert drawn > 200
    below = sum(1 for y in range(band, h, 4) for x in range(0, w, 8)
                if sum(px[x, y]) > 250 and y > bar_h * 3)
    assert below == 0, 'chart content sits inside the burned-caption band'


# ---------- 0c: verify what is really used ----------

def _seg_clip(tmp_path, i, colour=(90, 120, 200), duration=1.0):
    """A tiny real mp4 for the verify pass to cut frames from."""
    out = tmp_path / f'seg_{i:03d}.mp4'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i',
                    f'color=c=0x{colour[0]:02x}{colour[1]:02x}{colour[2]:02x}:s=160x90:r=30',
                    '-t', str(duration), '-pix_fmt', 'yuv420p', str(out)], check=True, timeout=30)
    return out


def test_verify_segments_cards_rejected_and_keeps_passed(tmp_path):
    """One sheet per 24 segments; rejected segments come back with their reasons; cards/charts never verify."""
    import pipeline.footage_verify as fv
    from pipeline.render import _render  # noqa: F401 - proves the import path used in render
    segs = [{'query': 'rocket engine', 'caption': 'The engine fires.'},
            {'query': 'CARD: 14,000 JOBS', 'card': '14,000 JOBS'},
            {'query': 'telescope dome night', 'caption': 'The dome opens.'},
            {'query': 'CHART: T | a=1, b=2', 'graphic': ('chart', 'T | a=1, b=2')}]
    parts = [_seg_clip(tmp_path, i) for i in range(4)]
    seen = {}

    def fake_vision(step, prompt, images, schema, content_id=None):
        seen['step'] = step
        seen['prompt'] = prompt
        seen['n'] = len(images)
        return ({'segments': [{'number': 1, 'ok': False, 'reason': 'shows a Space Shuttle, not DART'},
                              {'number': 2, 'ok': True, 'reason': 'dome fits'}]}, 0.0)
    client = Mock(provider='anthropic')
    client.vision = Mock(side_effect=fake_vision)
    rejects = fv.verify_segments(Mock(provider='anthropic'), parts, segs,
                                 sec_of=lambda i: 1.0, topic='DART', script='DART hit the asteroid.',
                                 work=tmp_path, content_id='cid', client=client)
    # only the two stock segments were judged (the CARD and CHART segments are skipped)
    assert seen['step'] == 'footage_verify'
    assert 'Space Shuttle' in seen['prompt'] or 'NAMED THINGS' in seen['prompt']
    assert set(rejects) == {0}                      # segment 1 rejected, segment 3 passed
    assert 'Space Shuttle' in rejects[0]
    # cached: the same cuts verify for free next time
    calls = client.vision.call_count
    rejects2 = fv.verify_segments(Mock(provider='anthropic'), parts, segs,
                                  sec_of=lambda i: 1.0, topic='DART', script='DART hit the asteroid.',
                                  work=tmp_path, content_id='cid', client=client)
    assert client.vision.call_count == calls
    assert rejects2 == rejects


def test_verify_model_defaults_to_sonnet_and_env_overrides(monkeypatch):
    from pipeline.common import Claude
    import pipeline.footage_verify as fv
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'test-only-key')
    monkeypatch.setenv('LLM_PROVIDER', 'anthropic')
    ch = Channel('futurework')
    client = fv.verify_client(Mock(provider='anthropic', db=None, channel=ch))
    assert client.model == 'claude-sonnet-5-5'
    monkeypatch.setenv('FOOTAGE_VERIFY_MODEL', 'claude-opus-5-5')
    assert fv.verify_client(Mock(provider='anthropic', db=None, channel=ch)).model == 'claude-opus-5-5'
    monkeypatch.delenv('FOOTAGE_VERIFY_MODEL')


def test_verify_vision_error_cards_the_batch(tmp_path):
    import pipeline.footage_verify as fv
    segs = [{'query': 'rocket engine', 'caption': 'x'}]
    parts = [_seg_clip(tmp_path, 0)]
    client = Mock(provider='anthropic')
    client.vision = Mock(side_effect=RuntimeError('vision down'))
    rejects = fv.verify_segments(Mock(provider='anthropic'), parts, segs,
                                 sec_of=lambda i: 1.0, topic='t', script='s',
                                 work=tmp_path, client=client)
    assert set(rejects) == {0}


def test_render_verifies_after_the_cut_and_cards_second_rejects(tmp_path, monkeypatch, caplog):
    """The render runs the verify pass once per render, re-picks once, then cards."""
    import pipeline.render as render
    import pipeline.footage_verify as fv
    monkeypatch.setattr(fv, 'verify_segments',
                        Mock(side_effect=[{0: 'shows only digits'},
                                          {0: 'still digits'}]))
    monkeypatch.setattr(render, '_build_matcher', lambda *a, **k: Mock(call_cap=40))
    from pipeline.render import _CardingMatcher  # noqa: F401
    card_calls = []

    def fake_fill(seg, sec, orientation, out, footage, style=None, matcher=None, hook_band=None,
                  state=None, slot_index=-1):
        if seg.get('_retry'):
            # the re-pick produced a DIFFERENT file
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b'new')
            return out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b'old')
        return out

    def fake_card(text, sec, orientation, out, style=None, big=False, top_px=None, keywords=False):
        card_calls.append(text)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b'card')
        return out

    def fake_fallback(words, sec, orientation, out, style, top_px, background=None):
        card_calls.append(words)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b'fallback card')
        return out
    monkeypatch.setattr(render, '_fill_slot', fake_fill)
    monkeypatch.setattr(render, '_background_card', fake_card)
    monkeypatch.setattr(render, '_fallback_card', fake_fallback)
    monkeypatch.setattr(render, '_check_black', Mock())
    monkeypatch.setattr(render, '_music', lambda: None)
    monkeypatch.setattr('pipeline.qa.freeze_segments', lambda path: [])
    monkeypatch.setattr(render.subprocess, 'run', Mock())
    segs = [{'query': 'nasa countdown', 'caption': 'The launch begins.', 'start': 0, 'end': 1}]
    # sprint 4 (A8) + sprint 5 (item 4): a render whose only footage slot carded now fails
    # closed on the honest picture share, AFTER the verify rounds ran and the card was written
    with pytest.raises(RuntimeError, match='picture share'):
        render._render(segs, tmp_path / 'a.wav', tmp_path / 'c.srt', tmp_path / 'out.mp4',
                      'portrait', footage=MagicMock(placeholder=False), claude=Mock(provider='anthropic'))
    # the reject was carded after the failed re-verify round (the key-words card is uppercase)
    assert any('LAUNCH BEGINS' in str(c).upper() or 'NASA COUNTDOWN' in str(c).upper()
               for c in card_calls)
    # and the render report records the verify card for diagnosis
    import json as _json
    report = _json.loads((tmp_path / 'out.render_report.json').read_text())
    assert report['slots'] and report['slots'][0]['kind'] == 'card'
    assert report['footage_share'] == 0.0


def test_render_skips_verify_without_a_real_matcher(tmp_path, monkeypatch):
    """Dry runs (claude=None) and carding matchers make no verify call."""
    import pipeline.render as render
    import pipeline.footage_verify as fv
    called = []
    monkeypatch.setattr(fv, 'verify_segments', lambda *a, **k: called.append(1) or {})
    monkeypatch.setattr(render, '_fill_slot', lambda *a, **k: a[3])
    monkeypatch.setattr(render, '_check_black', Mock())
    monkeypatch.setattr(render, '_music', lambda: None)
    monkeypatch.setattr('pipeline.qa.freeze_segments', lambda path: [])
    monkeypatch.setattr(render.subprocess, 'run', Mock())
    render._render([{'query': 'q', 'start': 0, 'end': 1}], tmp_path / 'a.wav', tmp_path / 'c.srt',
                   tmp_path / 'dry.mp4', footage=Mock(), claude=None)
    assert called == []
