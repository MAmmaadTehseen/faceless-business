"""Revalidate calls to the dashboard and the hub: rare, small, and never a page render."""
from datetime import datetime, timedelta, timezone

import pytest

from pipeline import site_cache
from pipeline.db import DB

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def posts(monkeypatch):
    sent = []
    monkeypatch.setenv("CACHE_TOKEN", "test-token")
    monkeypatch.setattr(site_cache, "_post", lambda base, body=None: sent.append((base, body)) or True)
    return sent


def _article(db, slug, channel="hiddenpowers", published=None, updated=None):
    db.upsert("articles", {"id": slug, "content_id": slug, "channel": channel, "slug": slug, "title": slug,
                           "excerpt": "e", "body_md": "b", "published_at": published and published.isoformat(),
                           "updated_at": updated and updated.isoformat()}, on="id")


def test_no_token_means_no_calls(monkeypatch):
    monkeypatch.delenv("CACHE_TOKEN", raising=False)
    monkeypatch.setattr(site_cache.requests, "post", lambda *a, **k: pytest.fail("must not call without a token"))
    db = DB()
    assert site_cache.dashboard(db) is False
    assert site_cache.dashboard_changed(db, True, NOW) is False
    assert site_cache.flush_hub(db, NOW) == 0


def test_post_sends_the_token_to_revalidate_only(monkeypatch):
    seen = {}

    class Resp:
        status_code = 200

    def post(url, **kwargs):
        seen.update(url=url, **kwargs)
        return Resp()
    monkeypatch.setenv("CACHE_TOKEN", "test-token")
    monkeypatch.setattr(site_cache.requests, "post", post)
    assert site_cache._post("https://site.example", {"articles": []}) is True
    assert seen["url"] == "https://site.example/api/revalidate"
    assert seen["headers"] == {"Authorization": "Bearer test-token"} and seen["allow_redirects"] is False


def test_stats_job_calls_dashboard_only_on_change_and_at_most_once_an_hour(posts):
    db = DB()
    assert site_cache.dashboard_changed(db, False, NOW) is False and posts == []            # nothing changed
    assert site_cache.dashboard_changed(db, True, NOW) is True and len(posts) == 1           # first change
    for minute in range(5, 60, 5):                                                            # inside the hour
        assert site_cache.dashboard_changed(db, minute == 10, NOW + timedelta(minutes=minute)) is False
    assert len(posts) == 1
    assert site_cache.dashboard_changed(db, False, NOW + timedelta(minutes=60)) is True       # the change at :10 goes out now
    assert len(posts) == 2
    assert site_cache.dashboard_changed(db, False, NOW + timedelta(minutes=125)) is False     # nothing new since
    assert len(posts) == 2


def test_stats_call_clears_only_numbers_unless_a_post_changed(posts, monkeypatch):
    db = DB()
    site_cache.dashboard_changed(db, True, NOW)
    assert posts[-1][1] == {"scope": "all"}                                                   # first call ever

    class Pubs:
        def __init__(self, answer): self.answer = answer
        def select(self, table, **kw):
            assert table == "publications" and kw["limit"] == 1 and "status_changed_at" in kw["gte"]
            if isinstance(self.answer, Exception):
                raise self.answer
            return self.answer
    assert site_cache._scope(Pubs([]), NOW) == "metrics"                                      # only numbers moved
    assert site_cache._scope(Pubs([{"id": 1}]), NOW) == "all"                                 # a post was added
    assert site_cache._scope(Pubs(RuntimeError("db")), NOW) == "all"                          # cannot tell: clear all
    assert site_cache._scope(Pubs([]), None) == "all"
    monkeypatch.setattr(site_cache, "_scope", lambda db, last: "metrics")
    site_cache.dashboard_changed(db, True, NOW + timedelta(minutes=60))
    assert posts[-1][1] == {"scope": "metrics"}


def test_a_day_of_five_minute_runs_makes_at_most_24_dashboard_calls(posts):
    db = DB()
    for i in range(288):
        site_cache.dashboard_changed(db, True, NOW + timedelta(minutes=5 * i))
    assert len(posts) == 24


def test_hub_first_run_only_sets_the_marker(posts):
    db = DB()
    _article(db, "old-story", published=NOW - timedelta(days=1), updated=NOW - timedelta(days=1))
    assert site_cache.flush_hub(db, NOW) == 0 and posts == []
    assert site_cache.flush_hub(db, NOW + timedelta(minutes=5)) == 0 and posts == []          # nothing new: no call


def test_hub_gets_one_call_for_new_and_edited_articles(posts):
    db = DB()
    site_cache.flush_hub(db, NOW)
    later = NOW + timedelta(minutes=30)
    _article(db, "new-one", "hiddenpowers", published=later - timedelta(minutes=3), updated=later - timedelta(minutes=3))
    _article(db, "new-two", "tentongues", published=later - timedelta(minutes=2), updated=later - timedelta(minutes=2))
    _article(db, "edited", "worldinnumbers", published=NOW - timedelta(days=9), updated=later - timedelta(minutes=1))
    _article(db, "untouched", published=NOW - timedelta(days=9), updated=NOW - timedelta(days=9))
    assert site_cache.flush_hub(db, later) == 3
    assert len(posts) == 1
    base, body = posts[0]
    assert base == "https://hub.ammaad.online"
    assert sorted(a["slug"] for a in body["articles"]) == ["edited", "new-one", "new-two"]
    assert {a["channel"] for a in body["articles"]} == {"hiddenpowers", "tentongues", "worldinnumbers"}
    assert site_cache.flush_hub(db, later + timedelta(minutes=5)) == 0 and len(posts) == 1    # sent once


def test_future_dated_article_is_sent_when_its_time_comes(posts):
    db = DB()
    site_cache.flush_hub(db, NOW)
    goes_live = NOW + timedelta(hours=3)
    _article(db, "scheduled", "tentongues", published=goes_live, updated=NOW + timedelta(minutes=1))
    assert site_cache.flush_hub(db, NOW + timedelta(minutes=5)) == 0 and posts == []           # still in the future
    assert site_cache.flush_hub(db, goes_live - timedelta(minutes=1)) == 0 and posts == []
    assert site_cache.flush_hub(db, goes_live + timedelta(minutes=4)) == 1
    assert posts[0][1] == {"articles": [{"slug": "scheduled", "channel": "tentongues"}]}


def test_failed_hub_call_is_retried(monkeypatch):
    db = DB()
    monkeypatch.setenv("CACHE_TOKEN", "test-token")
    answers = iter([False, True])
    sent = []
    monkeypatch.setattr(site_cache, "_post", lambda base, body=None: sent.append(body) or next(answers))
    site_cache.flush_hub(db, NOW)
    _article(db, "story", published=NOW + timedelta(minutes=1), updated=NOW + timedelta(minutes=1))
    assert site_cache.flush_hub(db, NOW + timedelta(minutes=5)) == 0
    assert site_cache.flush_hub(db, NOW + timedelta(minutes=10)) == 1
    assert len(sent) == 2 and sent[0] == sent[1]
