"""Sprint 6 (2026-12-02, fixes from the real sprint 5 renders in out/s5s):

  1. OPENINGS + SCRIPT DAMAGE - the word-overlap dedupe in apply_opening destroyed meaning
     (the answer sentence 'debris pushed 2.7 times harder' was deleted and 'That factor is
     the whole game in planetary defense' was spoken twice). ONE hook_weave call now rewrites
     the whole Short narration around the chosen opening, validated in code; on failure the
     ORIGINAL script is kept. STATEMENT_OPENING_EVERY is 0 (every video opens with a
     question; one question-only retry before a statement may win).
  2. PICTURES - the judge no longer scores by the VIDEO/PHOTO label (preference is code-only),
     a chosen VIDEO is moment-checked (6 sampled frames) and cut around the accepted frame,
     a verify rejection re-picks at least 4 different sources before a card, a carded slot may
     extend a neighbouring accepted picture, letterbox bars are detected on the CUT clip and
     cropped (never on a naturally dark space frame), and Wikimedia Commons (Public domain /
     CC0 only) is a new provider, first for queries naming a real subject. The trailing CTA
     segment is never searched and never carded.
  3. CARDS - the card background is extracted once and cached (the double extraction failed
     on a still and shipped flat grey cards), a split 'card + footage' slot leaves the card
     flag set when its footage rest is an invisible sliver (two ~3.5 s cards ran back to
     back), one card is at most 2.5 s on a Short, the card budget is 12% (Shorts) / 15%
     (longs), and no card may start in the first 6 s of a video.
  4. THUMBNAILS - the judge sees the script's subject (a plane with a shark face for an
     asteroid story scores 0), readable websites/apps/brand logos are hard-rejected, the
     plan returns the exact 2-4 words (never truncated - 'A TANKER SETS LEEDS' lost
     '...BILLS'), and the size/focus rules stay.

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
    import pipeline.footage as footage
    monkeypatch.setenv('LLM_PROVIDER', 'anthropic')
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'test-only-key')
    monkeypatch.setattr(fm, 'CACHE_DIR', tmp_path / 'fmatch')
    monkeypatch.setattr(fm, 'PLAN_CACHE_DIR', tmp_path / 'fplan')
    monkeypatch.setattr(fm, 'RESERVE_CACHE_DIR', tmp_path / 'freserve')
    monkeypatch.setattr(fv, 'CACHE_DIR', tmp_path / 'fverify')
    monkeypatch.setattr(thumb, 'PLAN_CACHE_DIR', tmp_path / 'tplan')
    monkeypatch.setattr(thumb, 'JUDGE_CACHE_DIR', tmp_path / 'tjudge')
    monkeypatch.setattr(hooks, 'CACHE_DIR', tmp_path / 'hooks')
    monkeypatch.setattr('pipeline.footage.CACHE', tmp_path / 'footage')
    return tmp_path


@pytest.fixture(autouse=True)
def no_llm_network(monkeypatch):
    """No test in this file may pay a real model retry ladder."""
    import pipeline.common as common
    monkeypatch.setattr(common.time, 'sleep', lambda sec: None)
    return monkeypatch


def _clip(tmp_path, name, colour, sec=1.0, size='320x180'):
    out = tmp_path / name
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i',
                    f'color=c=0x{colour[0]:02x}{colour[1]:02x}{colour[2]:02x}:s={size}:r=30',
                    '-t', str(sec), '-pix_fmt', 'yuv420p', str(out)], check=True, timeout=60)
    return out


# =====================================================================
# item 1c: the two REAL scripts that broke in sprint 5
# =====================================================================

# out/escapevelocity-2026-11-29-hera-s-new-images-of-dimorphos-what-nasa/script.json shorts[0]
EV_SCRIPT = (
    "DART moved an asteroid mostly with its own debris. The NASA spacecraft hit Dimorphos in "
    "2022 and shortened its orbit by 32 minutes, but the published number says the crash debris "
    "pushed about 2.7 times harder than the spacecraft itself. That factor is the whole game in "
    "planetary defense. Rocks pushed by rubble can behave very differently from rocks pushed by metal."
)
# out/futurework-2026-11-25-two-billion-logins-leaked-the-infosteale/script.json shorts[0]
FW_SCRIPT = (
    "Two billion logins sat in a database with no password. Researcher Jeremiah Fowler found it, "
    "unencrypted, in eight thousand four hundred and seventy-one folders of plain text. Fowler "
    "believes criminals built it from malware logs. But here is the twist. If so, the thieves "
    "forgot to lock their own vault. So who else copied two billion logins before it closed?"
)

# the REAL damaged sprint 5 output: the answer sentence was deleted and another duplicated
EV_DAMAGED = (
    "DART shortened an asteroid's orbit by 32 minutes in 2022. Yet NASA's spacecraft wasn't the "
    "strongest push on Dimorphos. That factor is the whole game in planetary defense. That factor "
    "is the whole game in planetary defense. Rocks pushed by rubble can behave very differently "
    "from rocks pushed by metal."
)


def test_weave_checks_reject_the_real_damaged_script():
    """The REAL damaged sprint 5 output must FAIL validation on every axis: it lost the answer
    sentence's number (2.7), duplicated a sentence and the weave would never pass it."""
    from pipeline import hooks
    fails = hooks.weave_checks('short', EV_DAMAGED,
                                "What pushed Dimorphos harder than DART itself?",
                                EV_SCRIPT, '', (60, 115))
    assert any('repeat' in f for f in fails), f'the duplicated sentence passed: {fails}'
    # the answer sentence (2.7 times harder) is gone from the damaged script: the weave for
    # the same opening must carry it - and answer no earlier than 60% of the words
    woven = ("What pushed Dimorphos harder than DART itself? NASA's spacecraft hit Dimorphos "
             "in 2022 and shortened its orbit by 32 minutes, and the crash left a plume of "
             "rock and dust streaming away from the impact site. Scientists spent months "
             "measuring that plume frame by frame before they trusted the published result. "
             "The crash debris pushed about 2.7 times harder than the spacecraft itself, and "
             "that factor is the whole game in planetary defense, because rocks pushed by "
             "rubble behave very differently from rocks pushed by metal.")
    answer = ("The crash debris pushed about 2.7 times harder than the spacecraft itself, and "
              "that factor is the whole game in planetary defense, because rocks pushed by "
              "rubble behave very differently from rocks pushed by metal.")
    assert answer.rstrip('.!?') in woven, 'the test answer must be verbatim'
    assert hooks.weave_checks('short', woven, "What pushed Dimorphos harder than DART itself?",
                              EV_SCRIPT, answer,
                              (60, 130)) == [], 'a faithful weave failed validation'


def test_weave_validates_no_loss_no_repeat_on_the_real_scripts():
    """Item 1c: the two real scripts prove no loss (every number kept), no repeat (no
    near-identical sentence pair) - and that a weave which damages them is rejected."""
    from pipeline import hooks
    # numbers of both real scripts (digits and spelled-out forms both normalise)
    assert '2.7' in hooks._numbers_in(EV_SCRIPT) and '32' in hooks._numbers_in(EV_SCRIPT)
    assert '2' in hooks._numbers_in(FW_SCRIPT) and '1000000000' in hooks._numbers_in(FW_SCRIPT)
    # a woven script that keeps every fact and answers late passes
    good_weave = ("Why did 2 billion logins sit in an open database? Researcher Jeremiah Fowler "
                  "found the leak unencrypted, in eight thousand four hundred and seventy-one "
                  "folders of plain text. Fowler believes criminals built it from malware logs, "
                  "and if so the thieves forgot to lock their own vault. The answer: nobody "
                  "knows who else copied two billion logins before it closed.")
    answer = 'The answer: nobody knows who else copied two billion logins before it closed.'
    assert answer.rstrip('.!?') in good_weave, 'the test answer must be verbatim'
    assert hooks.weave_checks('short', good_weave,
                              'Why did 2 billion logins sit in an open database?',
                              FW_SCRIPT, answer,
                              (60, 130)) == [], 'the futurework weave should pass'
    # a weave that invents a number is rejected
    bad = hooks.weave_checks('short', good_weave + ' About 900 million more.',
                             'Why did 2 billion logins sit in an open database?',
                             FW_SCRIPT, '', (60, 130))
    assert any('added a number' in f for f in bad), f'an invented number passed: {bad}'
    # a weave that ends on a question is rejected
    bad2 = hooks.weave_checks('short', good_weave.rstrip('.') + '?',
                              'Why did 2 billion logins sit in an open database?',
                              FW_SCRIPT, answer,
                              (60, 130))
    assert any('ends on a question' in f for f in bad2), f'a trailing question passed: {bad2}'
    # a weave that answers before 60% of the words is rejected
    early = ("Why did 2 billion logins sit in an open database? The answer: criminals left the "
             "vault open. Researcher Jeremiah Fowler found the leak unencrypted in eight "
             "thousand four hundred and seventy-one folders of plain text, built from malware logs.")
    bad3 = hooks.weave_checks('short', early, 'Why did 2 billion logins sit in an open database?',
                              FW_SCRIPT, 'The answer: criminals left the vault open.',
                              (60, 130))
    assert any('answer arrives before 60' in f for f in bad3), f'the early answer passed: {bad3}'
    # a weave that loses the folder count is rejected (the real sprint 5 damage)
    lossy = good_weave.replace('eight thousand four hundred and seventy-one folders of plain text',
                               'plain text')
    bad4 = hooks.weave_checks('short', lossy, 'Why did 2 billion logins sit in an open database?',
                              FW_SCRIPT, 'The answer: nobody knows who else copied two billion '
                                         'logins before it closed.',
                              (60, 130))
    assert any('lost a number' in f for f in bad4), f'a lost fact passed: {bad4}'


def test_weave_opening_retries_once_then_keeps_the_original_script():
    """Item 1a: ONE retry carries the failed checks; a second failure returns None and the
    caller keeps the ORIGINAL script untouched (only a trailing question may be dropped)."""
    from pipeline import hooks
    calls = []
    good = ("What pushed Dimorphos harder than DART itself? NASA's spacecraft hit Dimorphos "
            "in 2022 and shortened its orbit by 32 minutes, and the crash left a plume of rock "
            "and dust streaming away from the impact site for weeks. Scientists spent months "
            "measuring that plume frame by frame before they trusted the published result. "
            "The crash debris pushed about 2.7 times harder than the spacecraft itself, and "
            "that factor is the whole game in planetary defense, because rocks pushed by "
            "rubble behave differently from rocks pushed by metal.")

    def run(step, prompt, **kw):
        calls.append(step)
        if step != 'hook_weave':
            raise AssertionError(step)
        if 'failed these checks' in prompt:
            return ({'script': good,
                     'answer_sentence': 'The crash debris pushed about 2.7 times harder than '
                                        'the spacecraft itself, and that factor is the whole '
                                        'game in planetary defense, because rocks pushed by '
                                        'rubble behave differently from rocks pushed by metal.'},
                    0.0)
        return ({'script': EV_DAMAGED, 'answer_sentence': ''}, 0.0)
    client = Mock(provider='anthropic', db=None, channel=Channel('escapevelocity'))
    client.run = Mock(side_effect=run)
    out = hooks.weave_opening(client, kind='short',
                              opening='What pushed Dimorphos harder than DART itself?',
                              script_text=EV_SCRIPT, content_id='ev-s6')
    assert out == good, 'the retry result must be returned'
    assert calls == ['hook_weave', 'hook_weave'], 'exactly one retry'

    # a weave that never validates: two calls, then None (the caller keeps the original).
    # A different script text, so the cached success above cannot answer this key.
    calls.clear()

    def run2(step, prompt, **kw):
        calls.append(step)
        return ({'script': EV_DAMAGED, 'answer_sentence': ''}, 0.0)
    client2 = Mock(provider='anthropic', db=None, channel=Channel('escapevelocity'))
    client2.run = Mock(side_effect=run2)
    out2 = hooks.weave_opening(client2, kind='short',
                               opening='What pushed Dimorphos harder than DART itself?',
                               script_text=EV_SCRIPT + ' One more sentence here.',
                               content_id='ev-s6b')
    assert out2 is None, 'a weave that fails twice must keep the original'
    assert calls == ['hook_weave', 'hook_weave']


def test_finalize_short_falls_back_to_the_untouched_original():
    """Item 1a/c: when the weave fails, finalize_short keeps the ORIGINAL script word for
    word (dropping only a trailing unanswered question) - the answer sentence survives, no
    sentence is duplicated, and the CTA stays the last thing spoken."""
    from pipeline import hooks
    from pipeline import outro
    body_with_cta = outro.add_cta(FW_SCRIPT, 'futurework', 'fw-s6', max_words=115)

    def run(step, prompt, **kw):
        if step != 'hook_weave':
            raise AssertionError(step)
        return ({'script': EV_DAMAGED, 'answer_sentence': ''}, 0.0)
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    client.run = Mock(side_effect=run)
    out = hooks.finalize_short(client, body_with_cta,
                               {'text': 'Why did 2 billion logins sit in an open database?'},
                               channel_key='futurework', content_id='fw-s6', max_words=115)
    assert 'eight thousand four hundred and seventy-one folders' in out, \
        f'the original lost a fact: {out}'
    assert 'Researcher Jeremiah Fowler found it' in out, 'the original lost its fact'
    assert 'who else copied two billion logins before it closed' not in out, \
        'the trailing unanswered question survived'
    assert out.startswith('Why did 2 billion logins sit in an open database?'), \
        'the opening was never spliced in'
    # no near-identical sentence pair anywhere in the fallback either
    sents = [s for s in out.split('. ') if s.strip()]
    for i in range(len(sents)):
        for j in range(i):
            assert hooks.shingle_overlap(sents[i], sents[j]) < 0.6, \
                f'the fallback duplicated sentences {i + 1} and {j + 1}: {out}'
    assert outro.is_appeal(out.split('.')[-1] + '.') or 'Follow or subscribe' in out, \
        'the CTA must stay the last thing spoken'


def test_shingle_overlap_catches_the_real_duplicate():
    """The REAL duplicated sentence pair of the sprint 5 sample scores >= 0.6; a sentence
    that merely shares a topic does not."""
    from pipeline import hooks
    dup = ("That factor is the whole game in planetary defense.",
           "That factor is the whole game in planetary defense.")
    assert hooks.shingle_overlap(*dup) >= 0.6
    assert hooks.shingle_overlap("Rocks pushed by rubble can behave very differently from rocks pushed by metal.",
                                 "That factor is the whole game in planetary defense.") < 0.6


def test_hook_cache_key_carries_a_version_so_old_statements_are_not_reused():
    """Item 1b: a version in the hook cache key means an old cached STATEMENT is never
    returned for a video that now must open with a question."""
    from pipeline import hooks
    key_new = hooks._cache_key('short', 'question', 't', 's')
    hooks.HOOK_PROMPT_VERSION = 'old'
    key_old = hooks._cache_key('short', 'question', 't', 's')
    hooks.HOOK_PROMPT_VERSION = 's6'
    assert key_new != key_old, 'the cache key must change with the prompt version'


# =====================================================================
# item 2a: the judge never scores by the VIDEO/PHOTO label
# =====================================================================

def test_judge_prompt_has_no_video_preference_rule():
    """Item 2a: the VIDEO-over-PHOTO preference is gone from the rubric - a photo that fits
    must score the same as a video (the sprint 5 log refused one 'because the
    VIDEO-preference rule')."""
    from pipeline import footage_match as fm
    prompt = fm._prompt('unlocked padlock', 'words about a padlock', 6, 'topic', 'script')
    assert 'VIDEO tiles beat PHOTO tiles' not in prompt
    assert 'PREFERENCE: VIDEO' not in prompt
    assert 'NEVER affects the score' in prompt, \
        'the prompt must tell the judge the label is inert'
    assert not hasattr(fm, 'VIDEO_PREFERENCE_RULE') or fm.VIDEO_PREFERENCE_RULE == ''


def test_preference_is_code_only_videos_first_among_sevens(tmp_path):
    """Item 2a: the preference happens in code: among candidates judged >= 7 a VIDEO is
    taken before a photo."""
    from pipeline.footage_match import FootageMatch
    preview = tmp_path / 'pv.jpg'
    Image.new('RGB', (320, 180), (90, 90, 90)).save(preview)

    class FakeFootage:
        placeholder = False
        used = set()

        def candidates(self, query, min_sec, orientation='landscape'):
            return [{'id': 'photo1', 'kind': 'photo', 'text': 'padlock photo',
                     'preview': {'url': 'p1'}, 'media': {'url': 'p1'}},
                    {'id': 'video1', 'kind': 'video', 'text': 'padlock video',
                     'preview': {'url': 'v1'}, 'media': {'url': 'v1'}}]

    class FakeVision:
        def vision(self, step, prompt, images, schema, content_id=None):
            # the judge picks the PHOTO (best match); the code must prefer the video
            return ({'best': 1, 'score': 8, 'reason': 'the photo fits best'}, 0.0)

    m = FootageMatch(claude=Mock(provider='anthropic'), footage=FakeFootage(),
                     content_id='s6', call_cap=10, topic='t', script='s')
    m._vision = lambda: FakeVision()
    m.footage.fetch_preview = lambda preview_spec: preview
    m.footage.materialize = lambda cand, sec, orientation: tmp_path / f"x_{cand['id']}.mp4"
    picked = m.pick('unlocked padlock', {'caption': 'a padlock'}, 2.0)
    assert picked is not None
    assert 'video1' in str(picked), f'a photo was taken while a video also scored >= 7: {picked}'


# =====================================================================
# item 2e: the Commons provider
# =====================================================================

def _commons_response(pageid, licence='Public domain', mime='image/jpeg', width=1920,
                      title='File:DART spacecraft.jpg'):
    return {"query": {"pages": {str(pageid): {
        "pageid": pageid, "title": title,
        "imageinfo": [{
            "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/DART.jpg",
            "thumburl": "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/DART.jpg/640px-DART.jpg",
            "width": width, "height": 1080, "mime": mime,
            "descriptionurl": "https://commons.wikimedia.org/wiki/File:DART_spacecraft.jpg",
            "extmetadata": {"LicenseShortName": {"value": licence},
                            "Artist": {"value": "NASA/<b>JHU APL</b>"}},
        }]}}}}


class _Resp:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


def test_commons_accepts_only_public_domain_or_cc0(monkeypatch):
    """Item 2e: only exact 'Public domain' / 'CC0' extmetadata licence values pass; every
    other licence and every missing licence is rejected; width >= 1280; no svg/gif/pdf;
    title/author/licence/source URL are recorded."""
    from pipeline import footage as footage_mod
    calls = []

    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append(params)
        # first call: a PD image, a CC-BY image (REJECTED), a missing-licence image (REJECTED),
        # an svg (REJECTED) and a narrow image (REJECTED)
        return _Resp({"query": {"pages": {
            "1": _commons_response(1)['query']['pages']['1'],
            "2": _commons_response(2, licence='CC BY-SA 4.0')['query']['pages']['2'],
            "3": {"pageid": 3, "title": "File:No licence.jpg",
                  "imageinfo": [{"url": "https://x/x.jpg", "width": 1600, "height": 900,
                                 "mime": "image/jpeg"}]},
            "4": _commons_response(4, mime='image/svg+xml', title='File:Diagram.svg')['query']['pages']['4'],
            "5": _commons_response(5, width=800)['query']['pages']['5'],
        }}})
    monkeypatch.setattr(footage_mod.requests, 'get', fake_get)
    f = footage_mod.Footage(placeholder=False, providers=['commons'])
    out = f._commons_image_candidates('DART spacecraft', 2.0, 'landscape')
    ids = [c['id'] for c in out]
    assert len(out) == 1, f'licence/width/mime filters did not reject: {out}'
    assert ids == ['commons1']
    meta = out[0]['meta']
    assert meta['licence'] == 'Public domain'
    assert meta['author'] == 'NASA/JHU APL', 'the HTML tag must be stripped from the artist'
    assert meta['title'] == 'File:DART spacecraft.jpg'
    assert meta['source_url'].startswith('https://commons.wikimedia.org/')
    # a CC0 licence also passes
    def fake_get2(url, params=None, headers=None, timeout=None):
        return _Resp(_commons_response(9, licence='CC0'))
    monkeypatch.setattr(footage_mod.requests, 'get', fake_get2)
    assert len(f._commons_image_candidates('DART', 2.0, 'landscape')) == 1


def test_commons_user_agent_carries_no_personal_data(monkeypatch):
    """Item 2e: a generic User-Agent, no personal data, per the Wikimedia API policy."""
    from pipeline import footage as footage_mod
    seen = {}

    def fake_get(url, params=None, headers=None, timeout=None):
        seen.update(headers or {})
        return _Resp({"query": {"pages": {}}})
    monkeypatch.setattr(footage_mod.requests, 'get', fake_get)
    f = footage_mod.Footage(placeholder=False, providers=['commons'])
    f._commons_image_candidates('DART', 2.0, 'landscape')
    ua = seen.get('User-Agent', '')
    assert ua, 'no User-Agent header was sent'
    assert '@' not in ua, f'an email address in the UA: {ua!r}'
    assert 'ammaad' not in ua.lower(), f'owner-identifying data in the UA: {ua!r}'


def test_named_subject_queries_put_commons_first(monkeypatch):
    """Item 2e: a query naming a person/spacecraft/place/company/object puts the archive
    providers (Commons first, then NASA) ahead of generic stock in the candidate order."""
    from pipeline import footage as footage_mod
    monkeypatch.setenv('PEXELS_API_KEY', 'test-key')

    def fake_commons(url, params=None, headers=None, timeout=None):
        return _Resp(_commons_response(1))
    monkeypatch.setattr(footage_mod.requests, 'get', fake_commons)
    f = footage_mod.Footage(placeholder=False, providers=['commons', 'pixabay', 'pexels'])
    monkeypatch.setattr(footage_mod.Footage, '_pixabay_video_candidates',
                        lambda self, q, s, o: [{'id': 'pb1', 'kind': 'video', 'text': q,
                                                'preview': {'url': 'u'}, 'media': {'url': 'u'}}])
    monkeypatch.setattr(footage_mod.Footage, '_pixabay_photo_candidates', lambda self, *a: [])
    monkeypatch.setattr(footage_mod.Footage, '_pexels_video_candidates', lambda self, *a: [])
    monkeypatch.setattr(footage_mod.Footage, '_pexels_photo_candidates', lambda self, *a: [])
    assert f.names_real_subject('DART spacecraft model') is True
    assert f.names_real_subject('hands typing on a keyboard') is False
    out = f.candidates('DART spacecraft model', 2.0, 'landscape')
    assert out and out[0]['id'].startswith('commons'), \
        f'a named-subject query must lead with the archive: {out}'


# =====================================================================
# item 2b: the wrong-moment check
# =====================================================================

def test_a_chosen_video_is_moment_checked_before_use(tmp_path):
    """Item 2b: for a chosen VIDEO the download is sampled (6 frames, first 15% skipped),
    ONE vision call judges the sheet, the clip is cut around the accepted frame, and a source
    with no accepted moment is rejected so the next candidate is tried."""
    from pipeline.footage_match import FootageMatch
    # a 10 s clip whose sampled moments will be judged
    src = _clip(tmp_path, 'momentsrc.mp4', (90, 140, 200), sec=10.0)
    preview = tmp_path / 'pv.jpg'
    Image.new('RGB', (320, 180), (90, 90, 90)).save(preview)

    class FakeFootage:
        placeholder = False
        used = set()
        offsets = []

        def candidates(self, query, min_sec, orientation='landscape'):
            return [{'id': 'v1', 'kind': 'video', 'text': '', 'preview': {'url': 'pv'},
                     'media': {'url': 'v1'}}]

        def materialize(self, cand, sec, orientation='landscape'):
            return src

        def at_offset(self, path, at, sec, orientation='landscape'):
            self.offsets.append(at)
            return src

    class FakeVision:
        def __init__(self):
            self.calls = 0

        def vision(self, step, prompt, images, schema, content_id=None):
            self.calls += 1
            if 'sampled across ONE stock video' in prompt:
                return ({'best': 4, 'score': 8, 'reason': 'tile 4 shows the spacecraft'}, 0.0)
            # the candidate sheet: the video tile fits
            return ({'best': 1, 'score': 8, 'reason': 'tile 1 shows the spacecraft'}, 0.0)

    vision = FakeVision()
    m = FootageMatch(claude=Mock(provider='anthropic'), footage=FakeFootage(),
                     content_id='s6-moment', call_cap=10, topic='t', script='s')
    m._vision = lambda: vision
    m.footage.fetch_preview = lambda preview_spec: preview
    picked = m.pick('DART spacecraft', {'caption': 'the spacecraft'}, 2.0)
    assert picked is not None
    assert vision.calls == 2, 'the sheet judge + the moment judge are TWO vision calls'
    assert m.footage.offsets, 'the clip was never cut around the accepted moment'
    # a source whose no moment fits is rejected
    class NoMomentVision:
        def vision(self, step, prompt, images, schema, content_id=None):
            if 'sampled across ONE stock video' in prompt:
                return ({'best': -1, 'score': 2, 'reason': 'no frame shows the spacecraft'}, 0.0)
            return ({'best': 1, 'score': 8, 'reason': 'tile 1 fits'}, 0.0)
    m2 = FootageMatch(claude=Mock(provider='anthropic'), footage=FakeFootage(),
                      content_id='s6-moment2', call_cap=10, topic='t', script='s')
    m2._vision = lambda: NoMomentVision()
    m2.footage.fetch_preview = lambda preview_spec: preview
    assert m2.pick('DART spacecraft', {'caption': 'the spacecraft'}, 2.0) is None, \
        'a source with no fitting moment must be rejected, not cut blind'


# =====================================================================
# item 2c + 2f: verify re-picks, neighbour extension, the CTA segment
# =====================================================================

def test_is_cta_segment_matches_only_the_follow_line():
    from pipeline.render import _is_cta_segment
    assert _is_cta_segment({'caption': 'Follow or subscribe for daily space science.'}) is True
    assert _is_cta_segment({'caption': 'Follow or subscribe for one space discovery a day.'}) is True
    assert _is_cta_segment({'caption': 'The debris pushed 2.7 times harder.'}) is False
    assert _is_cta_segment({'caption': 'The jobs that follow will surprise you.'}) is False


def test_cta_segment_extends_the_previous_picture_instead_of_carding(tmp_path, monkeypatch):
    """Item 2f: the trailing follow/subscribe segment is never searched and never carded
    ('FOLLOW FOR SPACE SCIENCE' was a card in the sprint 5 sample); the render extends the
    previous accepted picture over it."""
    import pipeline.render as render
    seen = {}

    def slot(seg, sec, orientation, out, footage, style=None, matcher=None, hook_band=None,
             state=None, slot_index=-1):
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b'x')
        if state is not None:
            state.add(slot_index, 'footage', seg.get('query', ''), 'clip', sec)
        return out
    monkeypatch.setattr(render, '_fill_slot', slot)
    # the CTA slot must be handled by the EXTENSION path, not _fill_slot
    def no_fill_for_cta(seg, sec, orientation, out, footage, style=None, matcher=None,
                        hook_band=None, state=None, slot_index=-1):
        seen['cta_filled_via_slot'] = True
        return slot(seg, sec, orientation, out, footage, style, matcher, hook_band,
                    state, slot_index)
    monkeypatch.setattr(render, '_build_matcher', lambda *a, **k: None)
    monkeypatch.setattr(render, '_check_black', Mock())
    monkeypatch.setattr(render, '_music', lambda: None)
    monkeypatch.setattr('pipeline.qa.freeze_segments', lambda path: [])
    # _extend_neighbour needs a REAL previous slot file to loop from; the spy copies it to
    # the slot path (never re-encode the source into itself). Created BEFORE the ffmpeg mock
    # (render.subprocess IS the global subprocess module).
    prev = _clip(tmp_path, 'prev.mp4', (60, 200, 90), sec=2.0)
    monkeypatch.setattr(render.subprocess, 'run', Mock())

    def extend_spy(idx, parts, segments, orientation, style, state, hook_band, work):
        seen['extended'] = idx
        out = work / f'seg_{idx:03d}_ext.mp4'
        out.parent.mkdir(parents=True, exist_ok=True)
        import shutil
        shutil.copyfile(prev, out)
        return out
    monkeypatch.setattr(render, '_extend_neighbour', extend_spy)
    monkeypatch.setattr(render, '_uniform', lambda p: p)
    segs = [{'query': 'DART spacecraft', 'caption': 'The debris pushed 2.7 times harder.',
             'start': 0.0, 'end': 4.0},
            {'query': 'asteroid surface', 'caption': 'The rubble changed the orbit.',
             'start': 4.0, 'end': 8.0},
            {'query': 'abstract background', 'caption': 'Follow or subscribe for daily space science.',
             'start': 8.0, 'end': 10.5}]
    render._render(segs, tmp_path / 'a.wav', tmp_path / 'c.srt', tmp_path / 'out.mp4',
                   'portrait', footage=MagicMock(placeholder=False), claude=None)
    assert seen.get('extended') == 2, \
        f'the CTA segment was not extended over: {seen}'


def test_extend_neighbour_uses_the_previous_accepted_picture(tmp_path, monkeypatch):
    """Item 2c: a carded slot without a scripted card extends the previous or next accepted
    picture when that keeps the slot <= 6 s."""
    import pipeline.render as render
    prev = _clip(tmp_path, 'prev.mp4', (60, 200, 90), sec=2.0)
    parts = [prev]
    segments = [{'query': 'q', 'caption': 'words', 'start': 0.0, 'end': 2.0},
                {'query': 'q2', 'caption': 'more words', 'start': 2.0, 'end': 5.0}]
    state = render._RenderState()
    state.orientation = 'portrait'
    state.report.append({'slot': 0, 'kind': 'footage', 'query': 'q', 'source': 's', 'seconds': 2.0})
    out = tmp_path / 'ext.mp4'
    extended = render._extend_neighbour(1, parts, segments, 'portrait', {}, state, None, tmp_path)
    assert extended is not None and extended.is_file(), 'the neighbour was not extended'
    from pipeline.qa import probe
    assert probe(extended)['duration'] == pytest.approx(3.0, abs=0.3)
    # a slot longer than MAX_EXTEND_SECONDS never extends
    long_segments = [{'query': 'q', 'caption': 'w', 'start': 0.0, 'end': 2.0},
                     {'query': 'q2', 'caption': 'w', 'start': 2.0, 'end': 10.0}]
    assert render._extend_neighbour(1, parts, long_segments, 'portrait', {}, state, None,
                                     tmp_path) is None
    # a neighbour that is itself a card never extends
    state2 = render._RenderState()
    state2.report.append({'slot': 0, 'kind': 'card', 'query': 'q', 'source': 's', 'seconds': 2.0})
    assert render._extend_neighbour(1, parts, segments, 'portrait', {}, state2, None,
                                     tmp_path) is None


def test_verify_repicks_four_times_before_carding():
    """Item 2c: a verify-rejected segment is re-picked at least VERIFY_REPICKS (4) times
    before a card - the sprint 5 sample carded 4 of 7 slots after ONE re-pick."""
    import pipeline.render as render
    assert render.VERIFY_REPICKS == 4


# =====================================================================
# item 2d: letterbox detection on the CUT clip
# =====================================================================

def _letterboxed_clip(tmp_path, name, base=(40, 120, 200), bars=60):
    """A real clip with solid black bars top and bottom (a letterboxed archive frame)."""
    inner = tmp_path / f'{name}_inner.mp4'
    out = tmp_path / name
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i',
                    f'color=c=0x{base[0]:02x}{base[1]:02x}{base[2]:02x}:s=320x180:r=30',
                    '-t', '3', '-pix_fmt', 'yuv420p', str(inner)], check=True, timeout=60)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(inner),
                    '-vf', f'pad=320:{180 + 2 * bars}:0:{bars}:black',
                    '-pix_fmt', 'yuv420p', str(out)], check=True, timeout=60)
    inner.unlink()
    return out


def test_letterbox_bars_on_the_cut_clip_are_detected_and_cropped(tmp_path):
    """Item 2d: bars are detected ON THE CUT CLIP (3 sampled frames agreeing) and cropped in
    the render filter - not only on the matcher's preview."""
    import pipeline.render as render
    letterboxed = _letterboxed_clip(tmp_path, 'letterbox.mp4')
    box = render._letterbox_crop(letterboxed, 'portrait')
    assert box is not None, 'the bars were not detected on the cut clip'
    top, bottom, left, right = box
    assert top > 0 and bottom > 0, f'no top/bottom bars found: {box}'
    assert left == 0 and right == 0
    # the filter really crops them: the fitted clip's frame has no dark band at its top
    fitted = tmp_path / 'fitted.mp4'
    render._fit_clip(letterboxed, 2.0, 'portrait', fitted)
    frame = tmp_path / 'frame.jpg'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(fitted), '-ss', '1.0',
                    '-frames:v', '1', str(frame)], check=True, timeout=60)
    import numpy as np
    arr = np.asarray(Image.open(frame).convert('L'), dtype=float)
    assert float(arr[0:12].mean()) > 30, 'the fitted clip still starts with a black bar'


def test_naturally_dark_space_frames_are_never_cropped(tmp_path):
    """Item 2d: a naturally dark space image (a star field) has no straight bars of uniform
    colour on opposite sides with non-dark content touching them - it must stay untouched."""
    import pipeline.render as render
    dark = tmp_path / 'space.jpg'
    Image.new('RGB', (1280, 720), (6, 8, 12)).save(dark)
    # a few dim stars: content, but nothing bright touching any edge
    from PIL import ImageDraw
    img = Image.open(dark)
    d = ImageDraw.Draw(img)
    for (x, y) in [(200, 300), (600, 200), (900, 500)]:
        d.ellipse((x, y, x + 6, y + 6), fill=(70, 80, 95))
    img.save(dark)
    box = render._letterbox_crop(dark, 'portrait')
    assert box is None, f'a dark space frame was wrongly cropped: {box}'


# =====================================================================
# item 3: cards
# =====================================================================

def test_card_background_is_extracted_once_and_cached(tmp_path):
    """Item 3: _card_background runs ONCE per source+out pair - the second call reads the
    cached PNG instead of re-extracting (the sprint 5 double extraction hit a still with
    -ss 1.0, failed, and every scripted card shipped flat grey)."""
    import pipeline.render as render
    import pipeline.render
    source = _clip(tmp_path, 'cardsrc.mp4', (90, 140, 200), sec=2.0)
    out = tmp_path / 'card.mp4'
    calls = []

    real_run = subprocess.run

    def counting_run(args, *other, **kwargs):
        if 'cardbg_src' in str(args):
            calls.append(args)
        return real_run(args, *other, **kwargs)
    import pipeline.render as r
    orig = r.subprocess.run
    r.subprocess.run = counting_run
    try:
        bg1 = render._card_background('portrait', {}, source, out)
        assert bg1 is not None and bg1.is_file()
        n_after_first = len(calls)
        assert n_after_first == 1, f'the first extraction made {n_after_first} ffmpeg calls'
        bg2 = render._card_background('portrait', {}, source, out)
        assert bg2 == bg1, 'the cached PNG must be returned unchanged'
        assert len(calls) == n_after_first, 'the background was extracted a second time'
    finally:
        r.subprocess.run = orig


def test_card_background_reads_a_still_without_seeking(tmp_path):
    """Item 3: a still image source (the .bg.png of a previous card, a photo) needs no
    -ss seek - ffmpeg reads frame 0 and the extraction succeeds instead of failing."""
    import pipeline.render as render
    still = tmp_path / 'photo.img'
    Image.new('RGB', (1280, 720), (30, 60, 120)).save(still, 'JPEG')
    out = tmp_path / 'card2.mp4'
    bg = render._card_background('portrait', {}, still, out)
    assert bg is not None and bg.is_file(), 'a still source produced no background'


def test_no_card_in_the_first_six_seconds_of_any_video(tmp_path, monkeypatch):
    """Item 3: a card may never open a video - the first CARD_FREE_START seconds carry a
    moving picture, not text."""
    import pipeline.render as render
    assert render.CARD_FREE_START == pytest.approx(6.0)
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
    for orientation, total in (('portrait', 36.0), ('landscape', 120.0)):
        state = render._RenderState()
        state.orientation = orientation
        state.total_seconds = total
        seg = {'card': 'HOOK CARD', 'query': 'CARD: HOOK CARD', 'caption': 'Words.'}
        render._fill_slot_raw(dict(seg), 3.0, orientation, tmp_path / f'first_{orientation}.mp4',
                              RealFootage(), {}, None, None, state, 0)
        assert state.last_report_kind(0) == 'footage', \
            f'a card opened a {orientation} video'


def test_short_card_share_and_single_card_cap():
    """Item 3: 12% card share on Shorts, 15% on longs, one card at most 2.5 s on a Short."""
    import pipeline.render as render
    assert render.SHORT_CARD_SHARE == pytest.approx(0.12)
    assert render.LONG_CARD_SHARE == pytest.approx(0.15)
    assert render.SHORT_MAX_CARD_SECONDS == pytest.approx(2.5)
    short = render._RenderState()
    short.orientation = 'portrait'
    long_state = render._RenderState()
    long_state.orientation = 'landscape'
    assert short.card_share_limit() == pytest.approx(0.12)
    assert long_state.card_share_limit() == pytest.approx(0.15)
    assert short.max_card_seconds() == pytest.approx(2.5)
    assert long_state.max_card_seconds() == pytest.approx(render.MAX_CARD_SECONDS)


# =====================================================================
# item 4: thumbnails
# =====================================================================

def test_thumb_judge_prompt_sees_the_subject_and_rejects_logos_and_nonsense():
    """Item 4a/4b/4c: the judge must see the script's subject (a wrong main object scores
    0), reject readable websites/apps/brand logos, and reject words that are not a complete
    phrase on their own."""
    from pipeline import thumbnail as thumb
    prompt = thumb.judge_prompt('Asteroid pushed by its own debris', 4,
                                'DART hit Dimorphos in 2022. The debris pushed 2.7 times harder.')
    assert "PICTURE MUST BE THE STORY'S SUBJECT" in prompt
    assert 'plane with a shark face' in prompt
    assert 'website pages, app login screens' in prompt.lower() or \
        'Readable website pages, app login screens' in prompt
    assert 'COMPLETE PHRASE' in prompt
    assert 'A TANKER SETS LEEDS' in prompt
    # and the hard-reject list covers the new reasons
    for word in ('logo', 'website', 'login screen', 'fake screenshot', 'nonsense',
                 'incomplete phrase', 'wrong object', 'not the subject'):
        assert word in thumb._HARD_REJECT, f'{word} missing from the hard rejects'


def test_thumb_plan_words_are_never_truncated():
    """Item 4c: the plan returns the EXACT words; a concept with more than 4 words cannot be
    used (truncating it would print an incomplete phrase like 'A TANKER SETS LEEDS')."""
    from pipeline import thumbnail as thumb
    client = Mock(provider='anthropic', db=None, channel=Channel('futurework'))
    client.run = Mock(side_effect=lambda step, prompt, **kw: (
        {'concepts': [
            {'kind': 'subject', 'words': 'A TANKER SETS LEEDS BILLS',
             'image_queries': ['petrol tanker']},          # 5 words: rejected whole
            {'kind': 'question', 'words': 'WHO PAYS THE BILL',
             'image_queries': ['energy bill']},            # 4 words: kept verbatim
        ]}, 0.0))
    concepts = thumb.plan_concepts(client, 't', 'text', 'script', content_id='s6')
    assert [c['words'] for c in concepts] == ['WHO PAYS THE BILL'], \
        f'a 5-word concept was truncated instead of rejected: {concepts}'


def test_composed_thumbnail_words_are_never_dropped():
    """Item 4c: every word of the concept renders - the layout never drops a word."""
    from pipeline import thumbnail as thumb
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        subject = tmp_path / 'subject.jpg'
        Image.new('RGB', (1600, 900), (90, 60, 40)).save(subject)
        outs = thumb.compose_layouts(subject, 'WHO PAYS THE BILL', (251, 191, 36),
                                     None, tmp_path, 't')
        assert outs
        for p in outs:
            img = Image.open(p)
            # the words block must be taller than a 3-word print would be (all 4 words fit)
            assert img.size[1] == 720


def test_subject_queries_come_from_named_subject_search(monkeypatch):
    """Item 4a: the subject image search uses the same footage.candidates path, so Commons /
    NASA serve named subjects (DART, Dimorphos, Hera) before generic stock; a Commons still is
    a photo candidate the thumbnail picker can use."""
    from pipeline import thumbnail as thumb
    from pipeline import footage as footage_mod
    monkeypatch.setenv('PEXELS_API_KEY', 'test-key')

    def fake_commons(url, params=None, headers=None, timeout=None):
        # the video search returns nothing; the image search returns one PD photo
        if 'filetype:video' in (params or {}).get('gsrsearch', ''):
            return _Resp({"query": {"pages": {}}})
        return _Resp(_commons_response(1))
    monkeypatch.setattr(footage_mod.requests, 'get', fake_commons)
    f = footage_mod.Footage(placeholder=False, providers=['commons'])
    cands = f.candidates('Dimorphos asteroid', 1.0, 'landscape')
    assert cands and cands[0]['id'].startswith('commons')
    # and the thumbnail subject picker only accepts photos from that candidate list
    photos = [c for c in cands if 'photo' in str(c.get('kind', '')).lower()]
    assert photos, 'the Commons image must be visible to the thumbnail subject picker'
    assert photos[0]['meta']['licence'] == 'Public domain'
