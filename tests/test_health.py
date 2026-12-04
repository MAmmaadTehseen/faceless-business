"""Integration health checks (pipeline/health.py) with mocked HTTP; no network, no real tokens."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from pipeline import health


class Resp:
    def __init__(self, status=200, body=None):
        self.status_code, self._body = status, body or {}

    def json(self):
        return self._body


class FakeHTTP:
    """Routes by URL substring; records calls so tests can assert no token leaks into results."""

    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def _match(self, method, url, **kw):
        self.calls.append((method, url, kw))
        for part, resp in self.routes.items():
            if part in url:
                return resp(kw) if callable(resp) else resp
        raise AssertionError(f"unexpected {method} {url}")

    def get(self, url, **kw):
        return self._match("GET", url, **kw)

    def post(self, url, **kw):
        return self._match("POST", url, **kw)


class FakeDB:
    def __init__(self, settings=None, spent=0.0):
        self.settings, self.spent = settings or {}, spent

    def setting(self, key, default=None):
        return self.settings.get(key, default)

    def set_setting(self, key, value):
        self.settings[key] = value

    def month_to_date_cost(self):
        return self.spent


SECRET = "ya29.super-secret-refresh-token-value"


@pytest.fixture
def yt_env(monkeypatch):
    monkeypatch.setenv("YT_CLIENT_ID", "cid")
    monkeypatch.setenv("YT_CLIENT_SECRET", "csecret-value")
    monkeypatch.setenv("YT_REFRESH_TOKEN_ESCAPEVELOCITY", SECRET)


def test_youtube_green_when_title_matches(yt_env):
    http = FakeHTTP({"oauth2": Resp(200, {"access_token": "acc"}),
                     "youtube/v3/channels": Resp(200, {"items": [{"id": "UC1", "snippet": {"title": "Escape Velocity", "customUrl": "@escapevelocitydaily"}}]})})
    r = health.check_youtube("escapevelocity", "Escape Velocity", http)
    assert r["status"] == "green"
    assert r["identity"] == {"title": "Escape Velocity", "id": "UC1", "handle": "escapevelocitydaily"}


def test_youtube_amber_on_wrong_channel(yt_env):
    http = FakeHTTP({"oauth2": Resp(200, {"access_token": "acc"}),
                     "youtube/v3/channels": Resp(200, {"items": [{"id": "UC2", "snippet": {"title": "Ten Tongues"}}]})})
    r = health.check_youtube("escapevelocity", "Escape Velocity", http)
    assert r["status"] == "amber" and "Ten Tongues" in r["detail"]


def test_youtube_red_on_invalid_grant_and_never_leaks_token(yt_env):
    http = FakeHTTP({"oauth2": Resp(400, {"error": "invalid_grant", "error_description": f"Token {SECRET} has been expired or revoked."})})
    r = health.check_youtube("escapevelocity", "Escape Velocity", http)
    assert r["status"] == "red"
    assert SECRET not in str(r) and "[hidden]" in r["detail"]
    assert "youtube_auth.py steps escapevelocity" in r["fix"]


def test_youtube_red_without_token(monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    r = health.check_youtube("hiddenpowers", "Hidden Powers", FakeHTTP({}))
    assert r["status"] == "red" and "No YouTube refresh token" in r["detail"] and "youtube_auth.py" in r["fix"]
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    r = health.check_youtube("hiddenpowers", "Hidden Powers", FakeHTTP({}))
    assert "YT_REFRESH_TOKEN_HIDDENPOWERS" in r["fix"] and "gh secret set" in r["fix"]


def test_futurework_uses_unsuffixed_token(monkeypatch):
    monkeypatch.setenv("YT_REFRESH_TOKEN", "fw-token-123456")
    assert health.channel_env("futurework", "YT_REFRESH_TOKEN") == "fw-token-123456"
    assert health.channel_env("tradewinds", "YT_REFRESH_TOKEN") == ""
    assert health.secret_names("futurework")[0] == "YT_REFRESH_TOKEN"
    assert health.secret_names("tradewinds")[0] == "YT_REFRESH_TOKEN_TRADEWINDS"


def _ig_ok(username="escapevelocitydaily"):
    return FakeHTTP({"graph.instagram.com": Resp(200, {"user_id": "17841", "username": username})})


def test_instagram_days_left_green_and_settings_token_wins(monkeypatch):
    monkeypatch.setenv("IG_ACCESS_TOKEN_ESCAPEVELOCITY", "env-token-xxxxxxxx")
    refreshed = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
    db = FakeDB({"ig_token_escapevelocity": "settings-token-yyyyyyyy", "ig_token_refreshed_escapevelocity": refreshed})
    http = _ig_ok()
    r = health.check_instagram(db, "escapevelocity", "escapevelocitydaily", http)
    assert r["status"] == "green" and r["days_left"] in (49, 50)
    assert http.calls[0][2]["params"]["access_token"] == "settings-token-yyyyyyyy"


def test_instagram_amber_close_to_expiry():
    refreshed = (datetime.now(timezone.utc) - timedelta(days=55)).isoformat()
    db = FakeDB({"ig_token_escapevelocity": "tok-aaaaaaaa", "ig_token_refreshed_escapevelocity": refreshed})
    r = health.check_instagram(db, "escapevelocity", "escapevelocitydaily", _ig_ok())
    assert r["status"] == "amber" and r["days_left"] <= 5


def test_instagram_red_on_checkpoint():
    db = FakeDB({"ig_token_tradewinds": "tok-bbbbbbbb"})
    http = FakeHTTP({"graph.instagram.com": Resp(400, {"error": {"message": "This Instagram account needs to complete a checkpoint"}})})
    r = health.check_instagram(db, "tradewinds", "tradewindsreport", http)
    assert r["status"] == "red" and "checkpoint" in r["detail"]


def test_instagram_amber_on_wrong_account():
    db = FakeDB({"ig_token_tradewinds": "tok-cccccccc", "ig_token_refreshed_tradewinds": datetime.now(timezone.utc).isoformat()})
    r = health.check_instagram(db, "tradewinds", "tradewindsreport", _ig_ok("someoneelse"))
    assert r["status"] == "amber" and "@someoneelse" in r["detail"]


@pytest.fixture
def fb_env(monkeypatch):
    monkeypatch.setenv("META_ACCESS_TOKEN_TENTONGUES", "EAAG-page-token-zzzz")
    monkeypatch.setenv("META_PAGE_ID_TENTONGUES", "123")
    monkeypatch.setenv("META_APP_ID", "app")
    monkeypatch.setenv("META_APP_SECRET", "appsecret-value")


def test_facebook_green_with_all_scopes(fb_env):
    http = FakeHTTP({"/me": Resp(200, {"id": "123", "name": "Ten Tongues", "link": "https://facebook.com/tt"}),
                     "debug_token": Resp(200, {"data": {"is_valid": True, "expires_at": 0, "scopes": list(health.FB_SCOPES)}})})
    r = health.check_facebook("tentongues", http)
    assert r["status"] == "green" and r["identity"]["link"] == "https://facebook.com/tt"


def test_facebook_amber_without_read_insights(fb_env):
    http = FakeHTTP({"/me": Resp(200, {"id": "123", "name": "Ten Tongues"}),
                     "debug_token": Resp(200, {"data": {"is_valid": True, "scopes": ["pages_manage_posts", "pages_read_engagement", "pages_manage_engagement"]}})})
    r = health.check_facebook("tentongues", http)
    assert r["status"] == "amber" and r["missing"] == ["read_insights"]


def test_facebook_red_on_rejected_token(fb_env):
    http = FakeHTTP({"/me": Resp(400, {"error": {"message": "Session has expired"}})})
    assert health.check_facebook("tentongues", http)["status"] == "red"


def test_facebook_amber_on_wrong_page(fb_env):
    http = FakeHTTP({"/me": Resp(200, {"id": "999", "name": "Other Page"})})
    assert health.check_facebook("tentongues", http)["status"] == "amber"


def test_secrets_lists_missing_names_only():
    r = health.check_secrets(health.secret_names("worldinnumbers"), {"YT_REFRESH_TOKEN_WORLDINNUMBERS"})
    assert r["status"] == "red" and "META_PAGE_ID_WORLDINNUMBERS" in r["missing"]
    assert health.check_secrets(["A"], None)["status"] == "amber"
    assert health.check_secrets(["A"], {"A"})["status"] == "green"


def test_present_secrets_in_actions_uses_non_empty_env(monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("META_PAGE_ID_HIDDENPOWERS", "")
    monkeypatch.setenv("META_PAGE_ID_TENTONGUES", "1")
    names = health.present_secrets()
    assert "META_PAGE_ID_TENTONGUES" in names and "META_PAGE_ID_HIDDENPOWERS" not in names


def test_claude_budget_states(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key-1234")
    ok = FakeHTTP({"api.anthropic.com": Resp(200, {"data": []})})
    assert health.check_claude(FakeDB({"monthly_budget_usd": 100}, spent=10), ok)["status"] == "green"
    assert health.check_claude(FakeDB({"monthly_budget_usd": 100}, spent=90), ok)["status"] == "amber"
    assert health.check_claude(FakeDB({"monthly_budget_usd": 100}, spent=101), ok)["status"] == "red"
    bad = FakeHTTP({"api.anthropic.com": Resp(401, {"error": {"message": "invalid x-api-key"}})})
    r = health.check_claude(FakeDB({"monthly_budget_usd": 100}, spent=1), bad)
    assert r["status"] == "red" and r["spent_usd"] == 1


def test_lunaroute_states(monkeypatch):
    monkeypatch.setenv("LUNAROUTE_API_KEY", "lr-key-12345678")
    monkeypatch.setenv("LUNAROUTE_BASE_URL", "https://gw.example/v1")
    http = FakeHTTP({"gw.example/v1/models": Resp(200, {})})
    assert health.check_lunaroute(http)["status"] == "green"
    assert health.check_lunaroute(FakeHTTP({"gw.example": Resp(401)}))["status"] == "red"
    assert health.check_lunaroute(FakeHTTP({"gw.example": Resp(503)}))["status"] == "red"


def test_supabase_reports_missing_migrations(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://db.example")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "service-key-123456")

    def route(kw):
        params = kw.get("params") or {}
        return Resp(400, {"message": "column does not exist"}) if params.get("select") == "status_changed_at" else Resp(200, [])
    http = FakeHTTP({"rest/v1/rpc/": Resp(200, []), "rest/v1/": route})
    r = health.check_supabase(http)
    assert r["status"] == "amber" and r["missing"] == ["015"]
    assert health.check_supabase(FakeHTTP({"rest/v1/": Resp(503)}))["status"] == "red"


def test_github_runs_and_global_secrets(monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "ghs_token_1234567890")
    runs = {"daily-shorts.yml": "success", "sync.yml": "failure", "engage.yml": "success"}
    routes = {f"workflows/{wf}/runs": Resp(200, {"workflow_runs": [{"conclusion": "skipped"}, {"conclusion": c, "updated_at": "t", "html_url": "u"}]})
              for wf, c in runs.items()}
    r = health.check_github(set(health.GLOBAL_SECRETS), FakeHTTP(routes))
    assert r["status"] == "red" and "sync" in r["detail"] and r["runs"]["sync.yml"]["conclusion"] == "failure"
    ok = {k: Resp(200, {"workflow_runs": [{"conclusion": "success"}]}) for k in routes}
    assert health.check_github(set(health.GLOBAL_SECRETS), FakeHTTP(ok))["status"] == "green"
    r = health.check_github(set(), FakeHTTP(ok))
    assert r["status"] == "red" and "SUPABASE_URL" in r["detail"]


def test_homelab_states(monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    run = lambda *a, **k: SimpleNamespace(returncode=0, stdout=str(200 * 2**30) + "\n")
    assert health.check_homelab(run)["status"] == "green"
    run = lambda *a, **k: SimpleNamespace(returncode=0, stdout=str(10 * 2**30))
    assert health.check_homelab(run)["status"] == "red"
    run = lambda *a, **k: SimpleNamespace(returncode=255, stdout="")
    assert health.check_homelab(run)["status"] == "red"


def test_drive_states(monkeypatch):
    monkeypatch.setenv("GDRIVE_REFRESH_TOKEN", "drive-refresh-123456")
    monkeypatch.setenv("YT_CLIENT_ID", "cid")
    monkeypatch.setenv("YT_CLIENT_SECRET", "csecret-value")
    http = FakeHTTP({"oauth2": Resp(200, {"access_token": "a"}),
                     "drive/v3/about": Resp(200, {"storageQuota": {"limit": str(15 * 2**30), "usage": str(2**30)}})})
    r = health.check_drive(http)
    assert r["status"] == "green" and "14 GB free" in r["detail"]
    assert health.check_drive(FakeHTTP({"oauth2": Resp(400, {"error": "invalid_grant"})}))["status"] == "red"


def test_redact_hides_secret_env_values(monkeypatch):
    monkeypatch.setenv("SOME_API_KEY", "abcdefgh12345")
    out = health.redact("failed with abcdefgh12345 and access_token=xyz&x=1")
    assert "abcdefgh12345" not in out and "xyz" not in out


def test_run_all_covers_every_channel(monkeypatch):
    http = FakeHTTP({"": Resp(500)})
    run = lambda *a, **k: SimpleNamespace(returncode=255, stdout="")
    monkeypatch.setattr(health, "present_secrets", lambda: set())
    report = health.run_all(FakeDB(), http, run)
    keys = set(report["channels"])
    assert {"escapevelocity", "tentongues", "worldinnumbers", "islamheritage"} <= keys
    assert not keys & health.RETIRED
    for ch in report["channels"].values():
        assert {"youtube", "instagram", "facebook", "secrets"} <= set(ch)
        for part in ("youtube", "instagram", "facebook", "secrets"):
            assert ch[part]["status"] in ("green", "amber", "red") and ch[part]["checked_at"]
    assert set(report["global"]) == {"supabase", "claude", "lunaroute", "github", "homelab", "drive"}


def test_instagram_without_refresh_counts_from_first_seen_and_stores_no_token():
    db = FakeDB({"ig_token_hiddenpowers": "fresh-token-dddddddd"})
    r = health.check_instagram(db, "hiddenpowers", "hiddenpowersdaily", _ig_ok("hiddenpowersdaily"))
    assert r["status"] == "green" and r["days_left"] in (59, 60) and "first check" in r["detail"]
    seen = db.settings["ig_token_seen_hiddenpowers"]
    assert "fresh-token" not in str(seen) and len(seen["fp"]) == 16
    # A different (new) token restarts the count; the same token keeps the old date.
    old = (datetime.now(timezone.utc) - timedelta(days=55)).isoformat()
    db.settings["ig_token_seen_hiddenpowers"] = {"fp": seen["fp"], "at": old}
    assert health.check_instagram(db, "hiddenpowers", "hiddenpowersdaily", _ig_ok("hiddenpowersdaily"))["status"] == "amber"
    db.settings["ig_token_hiddenpowers"] = "another-token-eeeeeeee"
    assert health.check_instagram(db, "hiddenpowers", "hiddenpowersdaily", _ig_ok("hiddenpowersdaily"))["status"] == "green"
