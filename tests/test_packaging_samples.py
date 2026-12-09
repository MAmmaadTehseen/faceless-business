"""Sprint 3 item 6 test: the packaging sampler (scripts/packaging_samples.py)."""
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from pipeline import hooks


@pytest.fixture(autouse=True)
def _hook_cache(tmp_path, monkeypatch):
    """Never write hook/thumbnail caches to the real data/cache from the sampler test."""
    monkeypatch.setattr(hooks, 'CACHE_DIR', tmp_path / 'hooks')
    import pipeline.thumbnail as thumb
    monkeypatch.setattr(thumb, 'PLAN_CACHE_DIR', tmp_path / 'tplan')
    monkeypatch.setattr(thumb, 'JUDGE_CACHE_DIR', tmp_path / 'tjudge')
    return tmp_path


def _load_module():
    spec = importlib.util.spec_from_file_location('packaging_samples', 'scripts/packaging_samples.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _fake_client(recorded):
    class FakeClaude:
        provider = 'anthropic'

        def run(self, step, prompt, **kw):
            recorded.setdefault('steps', []).append(step)
            if step == 'hook_candidates':
                return ({'openings': [{'angle': a, 'text': f'Open {a}'} for a in hooks.ANGLES]}, 0.0)
            if step == 'hook_judge':
                return ({'scores': [{'index': 0, 'score': 9, 'reason': 'strong'}]}, 0.0)
            if step == 'thumb_plan':
                return ({'concepts': [{'kind': 'subject', 'words': '38,000 CUTS',
                                       'image_queries': ['empty office', 'office boxes', 'packing']}]}, 0.0)
            raise AssertionError(step)

        def vision(self, step, prompt, images, schema, content_id=None):
            recorded.setdefault('steps', []).append(step)
            if step == 'thumb_judge':
                return ({'verdicts': [{'number': 1, 'score': 9, 'reason': 'clear'}], 'best': 1}, 0.0)
            raise AssertionError(step)
    return FakeClaude()


def test_packaging_samples_run_hooks_and_thumbnails(tmp_path, monkeypatch):
    """The sampler loads a saved script.json, runs the hook + thumbnail pipelines with a
    mocked client, and writes the artifacts for the supervisor - never a production DB."""
    import sqlite3
    mod = _load_module()
    monkeypatch.setattr(mod, 'OUT_BASE', tmp_path / 'samples')
    recorded = {}
    inserts = []

    class FakeDB:
        def __init__(self):
            self.conn = sqlite3.connect(':memory:')

        def select(self, *a, **k):
            return []

        def month_to_date_cost(self):
            return 0.0

        def insert(self, table, row):
            inserts.append(table)  # the sampler never writes model costs anywhere

        def update(self, *a, **k):
            pass

        def setting(self, key, default=None):
            return default
    client = _fake_client(recorded)

    # a real tiny render so best_frame works
    content_id = 'futurework-2026-12-02-x'
    vid_dir = tmp_path / 'out' / content_id
    vid_dir.mkdir(parents=True)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=30',
                    '-t', '1', '-pix_fmt', 'yuv420p', str(vid_dir / f'{content_id}.mp4')], check=True)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', '0.5', '-i', str(vid_dir / f'{content_id}.mp4'),
                    '-frames:v', '1', '-pix_fmt', 'yuvj420p', str(vid_dir / f'{content_id}.clean.jpg')], check=True)
    (vid_dir / 'script.json').write_text(json.dumps({
        'title': 'Amazon cuts 14,000 jobs', 'thumbnail_text': 'AMAZON CUTS',
        'script': ['Amazon said 14,000 corporate roles will go.', 'Second paragraph.']}))
    monkeypatch.setattr(mod, 'ROOT', tmp_path)

    data = json.loads((vid_dir / 'script.json').read_text())
    out_dir = tmp_path / 'samples' / content_id
    from pipeline.common import Channel
    channel = Channel('futurework')
    opening = mod.run_hooks(client, channel, content_id, data, out_dir)
    assert opening and opening.get('text')
    assert (out_dir / 'hooks.json').exists()
    assert (out_dir / 'hook_before.txt').exists() and (out_dir / 'hook_after.txt').exists()
    thumb = mod.run_thumbnails(client, channel, content_id, data, out_dir)
    assert thumb.exists() and Image.open(thumb).size == (1280, 720)
    assert 'hook_candidates' in recorded['steps']
    assert 'thumb_plan' in recorded['steps'] and 'thumb_judge' in recorded['steps']
    # losing candidates are kept for the A/B test
    assert list(out_dir.glob('thumb.alt*.jpg'))
    # the sampler never wrote model costs anywhere
    assert not inserts
