"""pipeline/monetization.py: everything mocked, no network."""
from datetime import datetime, timezone

from pipeline import monetization as m

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


class Exec:
    def __init__(self, value):
        self.value = value

    def execute(self):
        if isinstance(self.value, Exception):
            raise self.value
        return self.value


class FakeYT:
    def __init__(self, stats):
        self.stats = stats

    def channels(self):
        return self

    def list(self, **kw):
        return Exec({"items": [{"id": "UC1", "statistics": self.stats}]})


class FakeYTA:
    def __init__(self, fail=False):
        self.fail, self.calls = fail, []

    def reports(self):
        return self

    def query(self, **kw):
        self.calls.append(kw)
        if self.fail:
            return Exec(RuntimeError("analytics scope missing"))
        if kw.get("dimensions") == "creatorContentType":
            return Exec({"columnHeaders": [{"name": "creatorContentType"}, {"name": "views"}, {"name": "estimatedMinutesWatched"}],
                         "rows": [["shorts", 9000, 600], ["videoOnDemand", 100, 1200], ["liveStream", 5, 60]]})
        return Exec({"columnHeaders": [{"name": "subscribersGained"}, {"name": "subscribersLost"}], "rows": [[30, 4]]})


class Resp:
    def __init__(self, status, body):
        self.status_code, self._b, self.content = status, body, b"x"

    def json(self):
        return self._b


class FakeHTTP:
    def __init__(self, routes):
        self.routes = routes

    def get(self, url, params=None, timeout=None):
        for frag, resp in self.routes.items():
            if frag in url:
                return resp
        raise AssertionError(url)


class FakeDB:
    def __init__(self, settings=None):
        self.settings = dict(settings or {})

    def setting(self, key, default=None):
        return self.settings.get(key, default)

    def set_setting(self, key, value):
        self.settings[key] = value

    def select(self, table, where=None, **_kw):
        if table == "content":
            return [{"id": "c1"}, {"id": "c2"}]
        return [{"content_id": "c1", "published_at": "2026-11-20T00:00:00+00:00", "privacy": "public"},
                {"content_id": "c2", "published_at": "2026-06-01T00:00:00+00:00", "privacy": "public"},
                {"content_id": "other", "published_at": "2026-12-01T00:00:00+00:00", "privacy": "public"}]


class Chan:
    def __init__(self, key, env=None):
        self.key, self._env = key, env or {}

    def env(self, base, default=None):
        return self._env.get(base, default)


def test_youtube_numbers_split_shorts_and_long_hours():
    out = m.youtube_numbers(FakeYT({"subscriberCount": "120", "viewCount": "5000", "videoCount": "40"}), FakeYTA(), NOW.date())
    assert out["subscribers"] == 120 and out["total_views"] == 5000
    assert out["shorts_views_90d"] == 9000
    assert out["watch_hours_365d"] == 21.0  # (1200 + 60) / 60: Shorts minutes never count
    assert out["subscribers_net_28d"] == 26


def test_hidden_subscribers_and_analytics_failure_keep_basic_numbers():
    out = m.youtube_numbers(FakeYT({"hiddenSubscriberCount": True, "viewCount": "1"}), FakeYTA(fail=True), NOW.date())
    assert out["subscribers"] is None
    assert "shorts_views_90d" not in out and "analytics_error" in out


def test_snapshot_counts_recent_public_uploads_and_reads_meta():
    http = FakeHTTP({"graph.instagram.com": Resp(200, {"followers_count": 42, "media_count": 7, "username": "x"}),
                     "graph.facebook.com": Resp(200, {"followers_count": 9, "name": "Page"})})
    ch = Chan("escapevelocity", {"META_ACCESS_TOKEN": "t", "META_PAGE_ID": "p"})
    db = FakeDB({"ig_token_escapevelocity": "ig"})
    snap = m.channel_snapshot(db, ch, {}, now=NOW, http=http,
                              yt_clients=(FakeYT({"subscriberCount": "5"}), FakeYTA()))
    assert snap["youtube"]["public_uploads_90d"] == 1
    assert snap["instagram"]["followers"] == 42 and snap["facebook"]["followers"] == 9
    assert all("error" not in v for v in snap.values())


def test_failed_platform_keeps_previous_numbers_and_is_not_a_history_point():
    http = FakeHTTP({"graph.instagram.com": Resp(400, {"error": {"message": "checkpoint required"}})})
    prev = {"instagram": {"followers": 30, "at": "2026-12-03T00:00:00+00:00"}}
    snap = m.channel_snapshot(FakeDB(), Chan("tradewinds", {"IG_ACCESS_TOKEN": "x"}), prev, now=NOW, http=http,
                              yt_clients=(FakeYT({"subscriberCount": "5"}), FakeYTA()))
    assert snap["instagram"]["followers"] == 30 and "checkpoint" in snap["instagram"]["error"]
    assert snap["facebook"]["error"] == "no Facebook Page token"
    point = m.history_point(snap, "2026-12-04")
    assert "ig" not in point and "fb" not in point and point["yt_subs"] == 5


def test_history_one_point_per_day_and_trimmed():
    hist = [{"d": "2026-07-01", "yt_subs": 1}, {"d": "2026-12-04", "yt_subs": 3}, {"d": "2026-12-03", "yt_subs": 2}]
    out = m.merge_history(hist, {"d": "2026-12-04", "yt_subs": 4}, NOW.date())
    assert out == [{"d": "2026-12-03", "yt_subs": 2}, {"d": "2026-12-04", "yt_subs": 4}]
    assert m.merge_history(out, {"d": "2026-12-05"}, NOW.date()) == out  # empty point is not stored


def test_update_writes_one_setting_and_survives_a_broken_channel(monkeypatch):
    def factory(key):
        if key == "bad":
            raise ValueError("no channel.json")
        return Chan(key)

    monkeypatch.setattr(m, "channel_snapshot", lambda db, ch, prev, now, http: {"youtube": {"subscribers": 7, "at": "x"}})
    db = FakeDB()
    state = m.update(db, ["bad", "worldinnumbers"], now=NOW, channel_factory=factory)
    assert list(state["channels"]) == ["worldinnumbers"]
    assert db.settings[m.SETTING]["history"]["worldinnumbers"] == [{"d": "2026-12-04", "yt_subs": 7}]
