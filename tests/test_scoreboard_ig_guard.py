"""Scoreboard Instagram reads go through the pause/lock guard (2026-12-13). All HTTP is mocked."""
import importlib.util
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests

from pipeline.publish import meta

spec = importlib.util.spec_from_file_location("shorts_scoreboard", Path(__file__).parents[1] / "scripts/shorts_scoreboard.py")
sb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sb)


@pytest.fixture
def http(monkeypatch):
    get = Mock()
    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(meta, "_current", meta._current)
    monkeypatch.setattr(meta, "_ig_tok", lambda: "SECRET")
    monkeypatch.setattr(meta, "ig_locked", lambda key=None: None)
    return get


@pytest.mark.parametrize("paused", [True, ["escapevelocity"]])
def test_paused_makes_no_request(http, monkeypatch, paused):
    monkeypatch.setattr(meta, "_ig_paused_cache", {"v": paused})
    with pytest.raises(meta.IgSkip) as e:
        sb.ig_watch("escapevelocity", "m1")
    http.assert_not_called()
    assert "paused" in sb.safe_error(e.value)


def test_locked_makes_no_request(http, monkeypatch):
    monkeypatch.setattr(meta, "_ig_paused_cache", {"v": False})
    monkeypatch.setattr(meta, "ig_locked", lambda key=None: {"reason": "checkpoint"})
    with pytest.raises(meta.IgLocked):
        sb.ig_watch("escapevelocity", "m1")
    http.assert_not_called()


def test_unpaused_reads_insights(http, monkeypatch):
    monkeypatch.setattr(meta, "_ig_paused_cache", {"v": False})
    http.return_value.json.return_value = {"data": [{"name": "views", "values": [{"value": 7}]}]}
    assert sb.ig_watch("escapevelocity", "m1") == {"views": 7}
    assert http.call_count == 1


def test_network_error_never_shows_the_token():
    assert sb.safe_error(requests.ConnectionError("https://x/?access_token=SECRET")) == "ConnectionError"


class NoInstagram:
    """Fails the test on any Instagram request; everything else answers with a Page."""

    def get(self, url, **kw):
        assert "instagram.com" not in url, f"Instagram called while paused: {url}"
        r = Mock(status_code=200, content=b"x")
        r.json.return_value = {"followers_count": 9, "name": "Page"}
        return r


def test_health_makes_no_instagram_request_while_paused(monkeypatch):
    from pipeline import health
    monkeypatch.setattr(meta, "_ig_paused_cache", {"v": True})
    r = health.check_instagram(Mock(), "escapevelocity", "x", NoInstagram())
    assert r["status"] == "amber" and "paused" in r["detail"]


def test_monetization_keeps_last_numbers_while_paused(monkeypatch):
    from datetime import datetime, timezone
    from pipeline import monetization
    monkeypatch.setattr(meta, "_ig_paused_cache", {"v": ["escapevelocity"]})
    db = Mock()
    db.setting.return_value = "tok"
    channel = Mock(key="escapevelocity")
    channel.env.side_effect = lambda n: {"META_ACCESS_TOKEN": "t", "META_PAGE_ID": "p"}.get(n, "")
    snap = monetization.channel_snapshot(db, channel, {"instagram": {"followers": 30}},
                                         now=datetime(2026, 12, 13, tzinfo=timezone.utc), http=NoInstagram(),
                                         yt_clients=(Mock(), Mock()))
    assert snap["instagram"]["followers"] == 30 and "paused" in snap["instagram"]["error"]
    assert snap["facebook"]["followers"] == 9
