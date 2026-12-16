"""Daily (lab) Short packaging: plain search-phrase first line, at most 3 relevant hashtags (reach sprint 2026-12-15)."""
import importlib.util
from pathlib import Path

from pipeline.common import Channel
from pipeline.publish.captions import hook_line, plain_title, reels_caption, row_hashtags

ROOT = Path(__file__).resolve().parents[1]


def load_pls(monkeypatch):
    monkeypatch.setenv("PUBLISH_NOW", "")
    spec = importlib.util.spec_from_file_location("pls", ROOT / "scripts" / "publish_lab_short.py")
    pls = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pls)
    return pls


LAB = {"id": "hiddenpowers-lab-20261215-x", "channel": "hiddenpowers", "parent_id": None, "script": "",
       "title": "How do bats see in the dark? 🦇 #animalfacts",
       "tags": ["shorts", "animalfacts", "bats", "echolocation", "viral", "nature"]}


def test_plain_title_strips_trailing_hashtags_only():
    assert plain_title("How do bats see in the dark? 🦇 #animalfacts") == "How do bats see in the dark? 🦇"
    assert plain_title("Why is #1 the loneliest number?") == "Why is #1 the loneliest number?"
    assert plain_title("Freight up 342 percent. Demand isn't.") == "Freight up 342 percent. Demand isn't."


def test_lab_reels_caption_opens_with_search_phrase_and_three_topic_tags():
    text = reels_caption(LAB, Channel("hiddenpowers"))
    assert text.startswith("How do bats see in the dark? 🦇\n")
    assert hook_line(LAB) == "How do bats see in the dark? 🦇"
    last = text.splitlines()[-1]
    assert last == "#animalfacts #bats #echolocation"
    assert "#shorts" not in text and "#viral" not in text


def test_row_hashtags_ignore_old_pipeline_phrase_tags():
    assert row_hashtags({"id": "futurework-2026-11-16-x-short-1", "tags": ["AI jobs", "Layoffs"]}) == []
    assert row_hashtags({"id": "x-lab-y", "tags": ["AI jobs", "Layoffs", "fyp"]}) == ["Layoffs"]


def test_channel_tags_still_used_when_short_has_none():
    text = reels_caption({**LAB, "id": "escapevelocity-lab-1", "tags": []}, Channel("escapevelocity"))
    assert text.splitlines()[-1] == "#Space #NASA #SpaceX"


def test_facebook_caption_plain_first_line_and_no_filler_tags(monkeypatch):
    pls = load_pls(monkeypatch)
    d = {"title": "How many Earths fit inside Jupiter? 🪐 #space", "hashtags": ["#shorts", "#space", "#jupiter"]}
    cap = pls.facebook_caption(d, "explain")
    assert cap.splitlines()[0] == "How many Earths fit inside Jupiter? 🪐"
    assert cap.splitlines()[-1] == "#space #jupiter"
    assert "#reels" not in cap and "#facts" not in cap and "#learn" not in cap and "#shorts" not in cap
    many = {"title": "T", "hashtags": ["#a1", "#b2", "#c3", "#d4", "#e5", "#viral"]}
    assert pls.topic_hashtags(many) == ["#a1", "#b2", "#c3"]
    assert pls.facebook_caption({"title": "T", "hashtags": ["#shorts"]}, "chant").endswith("too.")
