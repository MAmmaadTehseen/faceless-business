"""Offline QA severity and retained-render resume regressions."""
import json
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from pipeline.qa import run_qa, temporal_findings, parse_temporal_output
from pipeline.run_all import produce_one
from pipeline.common import Channel


@pytest.mark.parametrize('findings,model_pass,strict,expected', [
    ([{'severity': 'minor', 'text': 'NASA logo with black pillarboxing'}], True, False, True),
    ([{'severity': 'minor', 'text': 'Incidental billboard, not a watermark'},
      {'severity': 'blocking', 'text': 'Captions cut off'}], True, False, False),
    ([{'severity': 'minor', 'text': 'Sparse but legible thumbnail'}], True, True, False),
    ([{'severity': 'minor', 'text': 'Soft archival footage with black side bars'}], False, False, True),
])
def test_severity_verdict(findings, model_pass, strict, expected, tmp_path, caplog):
    claude = Mock()
    claude.vision.return_value = ({'pass': model_pass, 'issues': findings, 'thumbnail_ok': True,
                                   'frames_ok': False, 'frames_without_caption': 3}, {})
    db = Mock()
    db.setting.return_value = strict
    with patch('pipeline.qa.probe', return_value={'duration': 20, 'has_audio': True, 'width': 1920, 'height': 1080}), \
         patch('pipeline.qa.temporal_findings', return_value=[]), \
         patch('pipeline.qa.grab_frame', return_value=tmp_path / 'frame.jpg'), caplog.at_level('INFO'):
        result = run_qa(claude, tmp_path / 'video.mp4', tmp_path / 'thumb.jpg', 20, 'id', tmp_path, db=db)
    assert result['pass'] is expected
    assert result['thumbnail_ok'] is True
    db.setting.assert_called_once_with('qa_strict', False)
    assert 'qa minor:' in caplog.text


@pytest.mark.parametrize('stderr,severity', [
    ('black_start:0 black_end:1.4 black_duration:1.4', None),
    ('black_start:300 black_end:302.5 black_duration:2.5', 'blocking'),
    ('black_start:120 black_end:121.5 black_duration:1.5', 'minor'),
    ('freeze_start:50\nfreeze_duration:6\nfreeze_end:56', 'blocking'),
    ('black_start:498 black_end:500 black_duration:2', None),
    ('freeze_start:496', 'minor'),
    ('black_start:2 black_end:4 black_duration:2', 'minor'),
    ('black_start:30 black_end:32 black_duration:2', 'blocking'),
    ('freeze_start:50\nfreeze_duration:4\nfreeze_end:54', 'blocking'),
])
def test_temporal_parser(stderr, severity):
    findings = parse_temporal_output(stderr, 500)
    assert [f['severity'] for f in findings] == ([severity] if severity else [])
    if findings:
        assert 's (' in findings[0]['text']


@pytest.mark.parametrize('failure', [FileNotFoundError('ffmpeg'), ValueError('parse')])
def test_detector_failure_is_minor(failure):
    with patch('pipeline.qa.subprocess.run', side_effect=failure):
        assert temporal_findings(Path('video.mp4'), 500)[0]['severity'] == 'minor'


def test_malformed_detector_output_is_minor():
    with patch('pipeline.qa.subprocess.run', return_value=Mock(stderr='black_duration:2')) as run:
        assert temporal_findings(Path('video.mp4'), 500)[0]['severity'] == 'minor'
    run.assert_called_once()


@pytest.mark.parametrize('vision,raises', [(True, False), (True, True), (False, False)])
def test_local_minor_preserved_and_vision_runs(vision, raises, tmp_path):
    local = {'severity': 'minor', 'text': 'black footage at 120.000-121.500s'}
    model = {'severity': 'blocking', 'text': 'Unreadable captions'}
    claude = Mock()
    if raises:
        claude.vision.side_effect = RuntimeError('offline')
    else:
        claude.vision.return_value = ({'issues': [model], 'thumbnail_ok': True}, {})
    with patch('pipeline.qa.probe', return_value={'duration': 500, 'has_audio': True, 'width': 1920, 'height': 1080}), \
         patch('pipeline.qa.temporal_findings', return_value=[local]) as detectors, \
         patch('pipeline.qa.grab_frame', return_value=tmp_path / 'frame.jpg'):
        result = run_qa(claude, tmp_path / 'video.mp4', None, 500, 'id', tmp_path, vision=vision)
    detectors.assert_called_once_with(tmp_path / 'video.mp4', 500)
    assert local in result['issues']
    assert result['pass'] is (not vision or raises)
    assert claude.vision.call_count == int(vision)
    if vision and not raises:
        assert model in result['issues']


def test_blocked_render_retained_and_resume_publishes_without_rendering(tmp_path):
    channel = Channel('escapevelocity')
    cid = 'escapevelocity-2026-10-29-fixture'
    work = tmp_path / cid
    work.mkdir()
    data = {'title': 'Fixture', 'thumbnail_text': 'Fixture', 'title_variants': ['Fixture'],
            'description': 'Description', 'script': ['Narration'], 'shorts': []}
    (work / 'script.json').write_text(json.dumps(data))
    video = work / f'{cid}.mp4'
    video.write_bytes(b'retained render')
    (work / f'{cid}.jpg').write_bytes(b'retained thumbnail')
    row = {'id': cid, 'topic': 'Fixture', 'placeholder': False}
    db = Mock()
    db.one.return_value = row
    findings = [{'severity': 'blocking', 'text': 'Unreadable captions'}]
    with patch('pipeline.run_all.OUT_DIR', tmp_path), \
         patch('pipeline.run_all.probe', return_value={'duration': 20}), \
         patch('pipeline.run_all.synthesize') as voice, \
         patch('pipeline.run_all.render') as render, \
         patch('pipeline.run_all.make_thumbnail') as thumb, \
         patch('pipeline.run_all.run_qa', side_effect=[{'pass': False, 'issues': findings}, {'pass': True, 'issues': []}]) as qa, \
         patch('pipeline.publish.publish_all', return_value=[]) as publish:
        kwargs = dict(dry_run=False, publish=True, privacy='private', resume=cid, channel=channel)
        with pytest.raises(RuntimeError, match='QA failed'):
            produce_one(db, Mock(), Mock(placeholder=False), **kwargs)
        assert video.read_bytes() == b'retained render'
        assert any(c.args[2].get('status') == 'qa_failed' for c in db.update.call_args_list)
        assert any(json.loads(c.args[2].get('qa_notes', '{}')).get('issues') == findings for c in db.update.call_args_list)
        produce_one(db, Mock(), Mock(placeholder=False), **kwargs)
        assert qa.call_count == 2
        publish.assert_called_once_with(db, cid, 'private', channel)
        voice.assert_not_called()
        render.assert_not_called()
        thumb.assert_not_called()


@pytest.mark.parametrize('strict,passes', [(False, True), ('false', True), ('true', False), (True, False)])
def test_produce_minor_local_vision_pass(tmp_path, caplog, strict, passes):
    """Exercise the real QA merge and caller gate, including stale resume notes."""
    cid = 'escapevelocity-2026-10-29-minor'
    work = tmp_path / cid
    work.mkdir()
    (work / 'script.json').write_text(json.dumps({
        'title': 'Fixture', 'description': 'Description', 'title_variants': ['Fixture'],
        'thumbnail_text': 'Fixture', 'script': ['Narration'], 'shorts': []}))
    (work / f'{cid}.mp4').touch()
    (work / f'{cid}.jpg').touch()
    db = Mock()
    db.one.return_value = {'placeholder': False, 'qa_status': 'failed', 'qa_notes': 'old verdict'}
    db.setting.return_value = strict
    claude = Mock()
    claude.vision.return_value = ({'pass': True, 'issues': [], 'thumbnail_ok': True, 'frames_ok': True}, {})
    local = [{'severity': 'minor', 'text': 'frozen footage at 50.000-50.750s'}]
    with patch('pipeline.run_all.OUT_DIR', tmp_path), \
         patch('pipeline.run_all.probe', return_value={'duration': 20}), \
         patch('pipeline.qa.probe', return_value={'duration': 20, 'has_audio': True, 'width': 1920, 'height': 1080}), \
         patch('pipeline.qa.temporal_findings', return_value=local), \
         patch('pipeline.qa.grab_frame', return_value=work / 'frame.jpg'), caplog.at_level('INFO'):
        kwargs = dict(dry_run=False, publish=False, privacy='private', resume=cid, channel=Channel('escapevelocity'))
        if passes:
            produce_one(db, claude, Mock(placeholder=False), **kwargs)
            assert 'qa: pass=True minor=1' in caplog.text
        else:
            with pytest.raises(RuntimeError, match='QA failed'):
                produce_one(db, claude, Mock(placeholder=False), **kwargs)
            assert 'qa: pass=False blocking=[' in caplog.text
    claude.vision.assert_called_once()
    assert any(c.args[2].get('qa_status') == ('passed' if passes else 'failed') for c in db.update.call_args_list)


@pytest.mark.parametrize('segments,expected', [
    ([(50, 50.167), (50.167, 50.433)], []),
    ([(50, 50.3), (50.3, 50.6)], ['minor']),
    ([(50, 50.5)], ['minor']),
    ([(50, 50.2), (51, 51.3)], []),
    ([(50, 50.6), (52, 52.7)], ['minor', 'minor']),
    ([(50 + i * .5, 50.5 + i * .5) for i in range(8)], ['blocking']),
])
def test_freezes_merge_before_filtering(segments, expected):
    stderr = '\n'.join(f'freeze_start:{a}\nfreeze_end:{b}' for a, b in segments)
    findings = parse_temporal_output(stderr, 500)
    assert [f['severity'] for f in findings] == expected


@pytest.mark.parametrize('text,caption_text,expected', [
    ('Burnt-in text describing the product and its source in the background throughout the video, directly overlaying the subject', 'Our narration', True),
    ('Promotional caption text overlay obscures the main content', 'Our narration', True),
    ('Stylized black/white caption overlays cover the video content', 'Our narration', True),
    ('Caption overlay obscures content', None, False),
    ('Caption overlay obscures content', '', False),
    ('Caption letters physically cropped by the frame edge', 'Our narration', False),
    ('Subtitles cut off at the edge', 'Our narration', False),
    ("Bottom caption 'Ground truth is what someone' is physically cropped by the frame edge", 'Ground truth is what someone said', True),
    ("Frame text 'anyway.' is cut off by the frame edge and unreadable", 'and that is it anyway.', False),
    ("Caption 'not in script' is cut off at the frame edge", 'Our narration', False),
    ('Illegible overlay text', 'Our narration', False),
    ('Unreadable captions', 'Our narration', False),
    ('Third-party watermark caption overlay', 'Our narration', False),
    ('Logo overlay covering content', 'Our narration', False),
    ('Caption overlay with nudity', 'Our narration', False),
    ('Caption overlay with gore', 'Our narration', False),
    ('Black frames behind caption overlay', 'Our narration', False),
    ('Misleading income claims in caption overlay', 'Our narration', False),
])
def test_narration_caption_safety_net(text, caption_text, expected, tmp_path, caplog):
    claude = Mock()
    claude.vision.return_value = ({
        'pass': False, 'issues': [{'severity': 'blocking', 'text': text}],
        'thumbnail_ok': True, 'frames_ok': False, 'frames_without_caption': 0}, {})
    with patch('pipeline.qa.probe', return_value={'duration': 20, 'has_audio': True, 'width': 1920, 'height': 1080}), \
         patch('pipeline.qa.temporal_findings', return_value=[]), \
         patch('pipeline.qa.grab_frame', return_value=tmp_path / 'frame.jpg'), caplog.at_level('INFO'):
        result = run_qa(claude, tmp_path / 'video.mp4', None, 20, 'id', tmp_path, caption_text=caption_text)
    assert result['pass'] is expected
    assert (result['issues'][0]['severity'] == 'minor') is expected
    assert ('qa caption downgrade to minor:' in caplog.text) is expected
    if caption_text:
        prompt = claude.vision.call_args.args[1]
        assert caption_text in prompt
        assert 'physically cropped by the frame edge' in prompt


def _dark_frame(path, bright_edge=False):
    """A 1080x1920 grey frame; optionally with white pixels running into the right edge."""
    from PIL import Image, ImageDraw
    img = Image.new('RGB', (1080, 1920), (20, 20, 30))
    if bright_edge:
        d = ImageDraw.Draw(img)
        d.rectangle((1050, 900, 1080, 960), fill=(240, 240, 240))
    img.save(path, 'JPEG')
    return path


@pytest.mark.parametrize('overflow,passes', [(False, True), (True, False)])
def test_phantom_thumbnail_finding_downgraded_only_when_pixels_agree(overflow, passes, tmp_path, caplog):
    """2026-12-01: five Ten Tongues language Shorts were QA-blocked because the model called the
    title-card frame a 'thumbnail' (no thumbnail image exists for a words Short) and reported the
    channel tagline as cut off although the rendered card keeps it inside the margins. The
    downgrade applies only when the sampled frames have no bright pixels at the frame edge;
    a real overflow keeps the finding blocking."""
    frames = [_dark_frame(tmp_path / f'qa_{i}.jpg', bright_edge=overflow and i == 0) for i in range(3)]
    claude = Mock()
    claude.vision.return_value = ({
        'pass': False,
        'issues': [{'severity': 'blocking',
                    'text': "Thumbnail tagline 'One everyday English word a day, taught in' runs off the right edge"}],
        'thumbnail_ok': True, 'frames_ok': False, 'frames_without_caption': 0}, {})
    def grab(video, at, out):
        return frames[min(int(at / 20 * 3), 2)]
    with patch('pipeline.qa.probe', return_value={'duration': 20, 'has_audio': True, 'width': 1080, 'height': 1920}), \
         patch('pipeline.qa.temporal_findings', return_value=[]), \
         patch('pipeline.qa.grab_frame', side_effect=grab), caplog.at_level('INFO'):
        result = run_qa(claude, tmp_path / 'video.mp4', None, 20, 'tentongues-2026-12-01-hello-short-01',
                        tmp_path, caption_text='How do you say hello in Mandarin?')
    assert result['pass'] is passes
    assert (result['issues'][0]['severity'] == 'minor') is passes
    assert ('phantom-thumbnail downgrade' in caplog.text) is passes


def test_thumbnail_finding_kept_when_real_thumbnail_supplied(tmp_path, caplog):
    """With a real thumbnail image in the set, a blocking thumbnail finding must stay blocking."""
    _dark_frame(tmp_path / 'thumb.jpg')
    claude = Mock()
    claude.vision.return_value = ({
        'pass': False,
        'issues': [{'severity': 'blocking', 'text': "Thumbnail text 'HELLO' runs off the right edge of the frame"}],
        'thumbnail_ok': False, 'frames_ok': True, 'frames_without_caption': 0}, {})
    claude.channel = Mock(style={})
    with patch('pipeline.qa.probe', return_value={'duration': 20, 'has_audio': True, 'width': 1920, 'height': 1080}), \
         patch('pipeline.qa.temporal_findings', return_value=[]), \
         patch('pipeline.qa.grab_frame', return_value=_dark_frame(tmp_path / 'qa_0.jpg')), \
         patch('pipeline.qa._retry_thumbnail', side_effect=lambda c, v, t, i, r, style=None: t), caplog.at_level('INFO'):
        result = run_qa(claude, tmp_path / 'video.mp4', tmp_path / 'thumb.jpg', 20, 'id', tmp_path)
    assert result['pass'] is False
    assert result['issues'][0]['severity'] == 'blocking'


def test_phantom_thumbnail_prompt_names_frames(tmp_path):
    """When no thumbnail is supplied the prompt must say every image is a sampled frame."""
    claude = Mock()
    claude.vision.return_value = ({
        'pass': True, 'issues': [], 'thumbnail_ok': True, 'frames_ok': True, 'frames_without_caption': 0}, {})
    with patch('pipeline.qa.probe', return_value={'duration': 20, 'has_audio': True, 'width': 1080, 'height': 1920}), \
         patch('pipeline.qa.temporal_findings', return_value=[]), \
         patch('pipeline.qa.grab_frame', return_value=_dark_frame(tmp_path / 'qa_0.jpg')):
        run_qa(claude, tmp_path / 'video.mp4', None, 20, 'id', tmp_path)
    prompt = claude.vision.call_args.args[1]
    assert 'There is NO thumbnail image in this set' in prompt
    assert 'part of the design, not a caption' in prompt
