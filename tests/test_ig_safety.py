"""Instagram safety (2026-12-11, after 5 of 7 new accounts were locked): post limits, lock circuit breaker,
capped Reels follow-up, duplicate-safe retries and cautious comment replies. All HTTP is mocked."""
import json
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

import pipeline.publish as publish
from pipeline import engage
from pipeline.common import Channel
from pipeline.db import DB
from pipeline.publish import meta


class R:
    def __init__(self, d, ok=True):
        self.d, self.ok = d, ok

    def json(self):
        return self.d


def ago(**kw):
    return (datetime.now(timezone.utc) - timedelta(**kw)).isoformat()


@pytest.fixture
def ig(monkeypatch):
    db = DB()
    ch = Channel("escapevelocity")
    monkeypatch.setattr(meta, "_current", ch)
    monkeypatch.setattr(meta, "_ig_paused_cache", {"v": False})
    monkeypatch.setattr(meta, "_ig_tok", lambda: "t")
    monkeypatch.setenv("META_IG_USER_ID_ESCAPEVELOCITY", "u1")
    todos = []
    monkeypatch.setattr("pipeline.publish.jarvis.todo", lambda key, text=None, **kw: todos.append((key, text, kw)))
    return db, ch, todos


def live_reel(db, n, published_at, channel="escapevelocity"):
    cid = f"{channel}-r{n}"
    db.insert("content", {"id": cid, "channel": channel, "kind": "short", "topic": "t", "title": "T", "qa_status": "passed"})
    db.insert("publications", {"content_id": cid, "platform": "instagram", "platform_id": f"m{n}", "status": "live",
                               "published_at": published_at})


# ---------- lock detection ----------

@pytest.mark.parametrize("err,locked", [
    ({"code": 190, "error_subcode": 460, "message": "The session has been invalidated because the user changed their password"}, True),
    ({"code": 4, "error_subcode": 2207051, "message": "Action is blocked"}, True),
    ({"code": 368, "message": "temporarily blocked for policies"}, True),
    ({"code": 9, "message": "Application request limit"}, True),
    ({"code": 100, "message": "The user must complete a checkpoint"}, True),
    ({"code": 100, "message": "Invalid parameter"}, False),
    ({"message": "bad token"}, False),
])
def test_lock_reason_classifies_graph_errors(err, locked):
    assert bool(meta.lock_reason({"error": err})) is locked


def test_lock_error_stops_all_instagram_calls_and_tells_owner(ig, monkeypatch):
    db, ch, todos = ig
    calls = []
    monkeypatch.setattr(meta.requests, "get", lambda *a, **k: calls.append(a) or R(
        {"error": {"code": 190, "error_subcode": 459, "message": "checkpoint required"}}))
    with pytest.raises(meta.IgLocked):
        meta.ig_comments("m1")
    saved = db.setting("ig_locked_escapevelocity")
    assert saved["reason"].startswith("code 190/459") and saved["at"]
    assert todos and todos[0][0] == "ig-locked-escapevelocity" and "Instagram app" in todos[0][1]
    assert not meta.ig_configured()
    with pytest.raises(meta.IgLocked):
        meta.ig_insights("m1")
    with pytest.raises(meta.IgLocked):
        meta.ig_reply("c1", "hi")
    assert len(calls) == 1  # nothing after the lock reaches Instagram
    db.set_setting("ig_locked_escapevelocity", False)  # owner clears it
    assert meta.ig_locked() is None


# ---------- post limits ----------

def test_post_limits_per_day_and_gap(ig):
    db, ch, _ = ig
    assert meta.ig_post_block_reason(db, "escapevelocity") is None
    live_reel(db, 1, ago(hours=5))
    assert "ig_max_posts_per_day" in meta.ig_post_block_reason(db, "escapevelocity")
    db.set_setting("ig_max_posts_per_day", {"escapevelocity": 2, "default": 1})
    assert meta.ig_post_block_reason(db, "escapevelocity") is None
    db.set_setting("ig_min_gap_hours", 6)
    assert "ig_min_gap_hours" in meta.ig_post_block_reason(db, "escapevelocity")
    live_reel(db, 2, ago(hours=30), channel="tradewinds")  # other accounts never count
    assert meta.ig_post_block_reason(db, "tradewinds") is None


def test_publish_skips_quietly_over_limit_without_any_post(ig, monkeypatch, tmp_path):
    db, ch, _ = ig
    live_reel(db, 1, ago(hours=2))
    post = Mock()
    monkeypatch.setattr(meta.requests, "post", post)
    with pytest.raises(meta.IgSkip):
        meta.publish_instagram_reel(tmp_path / "v.mp4", "caption")
    post.assert_not_called()


def test_publish_skips_when_meta_quota_usage_is_high(ig, monkeypatch, tmp_path):
    db, ch, _ = ig
    urls = []
    monkeypatch.setattr(meta.requests, "get", lambda url, **k: urls.append(url) or R(
        {"data": [{"quota_usage": 1, "config": {"quota_total": 100}}]}))
    post = Mock()
    monkeypatch.setattr(meta.requests, "post", post)
    with pytest.raises(meta.IgSkip):
        meta.publish_instagram_reel(tmp_path / "v.mp4", "caption")
    assert urls[0].endswith("/u1/content_publishing_limit")
    post.assert_not_called()


# ---------- Reels follow-up ----------

def test_follow_up_posts_at_most_one_fresh_instagram_reel(ig, monkeypatch, tmp_path):
    db, ch, _ = ig
    for n, when in ((1, ago(hours=3)), (2, ago(hours=1)), (3, ago(hours=60))):
        f = tmp_path / f"s{n}.mp4"
        f.write_bytes(b"x")
        cid = f"escapevelocity-s{n}"
        db.insert("content", {"id": cid, "channel": "escapevelocity", "kind": "short", "topic": "t", "title": "T",
                              "qa_status": "passed", "file_path": str(f)})
        db.insert("publications", {"content_id": cid, "platform": "youtube", "platform_id": f"y{n}", "status": "live",
                                   "privacy": "public", "publish_at": when})
    monkeypatch.setattr(meta, "use_channel", lambda c: None)
    monkeypatch.setattr(meta, "ig_configured", lambda: True)
    monkeypatch.setattr(meta, "fb_configured", lambda: True)
    calls = []

    def fake_publish(db_, s, channel, privacy, long_url=None, instagram=True, **kw):
        calls.append((s["id"], instagram))
        return [{"platform": "facebook"}] + ([{"platform": "instagram"}] if instagram else [])

    monkeypatch.setattr(publish, "publish_short", fake_publish)
    publish.follow_youtube_to_reels(db, ch)
    assert calls == [("escapevelocity-s2", True), ("escapevelocity-s1", False), ("escapevelocity-s3", False)]


# ---------- retries ----------

def _failed_reel(db):
    db.set_setting("publish_privacy", "public")
    db.insert("content", {"id": "escapevelocity-x", "channel": "escapevelocity", "kind": "short", "topic": "t",
                          "title": "Why Mars looks red from Earth", "qa_status": "passed", "file_path": "/nonexistent.mp4"})
    return db.insert("publications", {"content_id": "escapevelocity-x", "platform": "instagram", "status": "failed",
                                      "error": "Meta publishing API error"})


def test_retry_records_reel_that_already_went_up(ig, monkeypatch):
    import pipeline.retry as retry
    db, ch, _ = ig
    pub = _failed_reel(db)
    monkeypatch.setattr(retry, "restore", lambda db_, row, p: row)
    monkeypatch.setattr(meta.requests, "get", lambda *a, **k: R({"data": [
        {"id": "m9", "caption": "Why Mars looks red from Earth\n\n#space", "permalink": "https://ig/p/m9",
         "timestamp": ago(hours=1)}]}))
    send = Mock()
    monkeypatch.setattr(meta, "publish_instagram_reel", send)
    assert retry.retry_one(db, pub)
    send.assert_not_called()
    saved = db.one("publications", {"id": pub["id"]})
    assert saved["status"] == "live" and saved["platform_id"] == "m9"


def test_retry_never_runs_after_lock_error_or_while_locked(ig, monkeypatch):
    import pipeline.retry as retry
    db, ch, _ = ig
    pub = _failed_reel(db)
    restore = Mock(side_effect=AssertionError("no restore for a lock"))
    monkeypatch.setattr(retry, "restore", restore)
    db.update("publications", {"id": pub["id"]}, {"error": json.dumps(
        {"error": "HTTPError", "message": "Error validating access token: The session has been invalidated"})})
    assert retry.retry_one(db, pub) is False
    db.update("publications", {"id": pub["id"]}, {"error": "timeout"})
    db.set_setting("ig_locked_escapevelocity", {"at": ago(hours=1), "reason": "code 190"})
    assert retry.retry_one(db, pub) is False
    saved = db.one("publications", {"id": pub["id"]})
    assert saved["status"] == "failed" and saved["error"] == "timeout"  # nothing burned or overwritten


# ---------- comment replies ----------

@pytest.fixture
def eng(ig, monkeypatch):
    db, ch, _ = ig
    sent = []

    class FakeClaude:
        provider = "lunaroute"
        answer = {}

        def __init__(self, db, channel=None):
            pass

        def run(self, step, prompt, **kw):
            return {"replies": [{"id": i, "skip": False, "hold": False, "suggested_topic": "", "comment_en": "",
                                 "reply_en": "", **v} for i, v in FakeClaude.answer.items()]}, 0

    monkeypatch.setattr(engage, "Claude", FakeClaude)
    monkeypatch.setattr(meta, "use_channel", lambda c: None)
    monkeypatch.setattr(publish.youtube, "use_channel", lambda c: None)
    monkeypatch.setattr(meta, "ig_reply", lambda pid, t: sent.append((pid, t)) or "r")
    db.set_setting("auto_reply", {"instagram": True})
    db.insert("content", {"id": "escapevelocity-v1", "channel": "escapevelocity", "kind": "short", "topic": "t",
                          "title": "Mars", "status": "published"})
    pub = db.insert("publications", {"content_id": "escapevelocity-v1", "platform": "instagram", "platform_id": "m1",
                                     "status": "live"})["id"]

    def comment(pcid, text):
        return db.insert("comments", {"publication_id": pub, "platform": "instagram", "platform_comment_id": pcid,
                                      "text": text, "posted_at": "2026-12-11T10:00:00Z", "reply_status": "new"})["id"]
    return db, ch, sent, FakeClaude, comment


def test_young_account_drafts_but_never_auto_replies(eng):
    db, ch, sent, fake, comment = eng
    cid = comment("c1", "Is Mars really red?")
    fake.answer = {cid: {"reply": "Mostly rusty dust, yes.", "hostile": False}}
    engage.engage_channel(db, ch)
    assert sent == [] and db.one("comments", {"id": cid})["reply_status"] == "drafted"
    assert db.setting("ig_account_started_escapevelocity")  # first sight recorded


def test_old_account_capped_and_never_roasts(eng):
    db, ch, sent, fake, comment = eng
    db.set_setting("ig_account_started_escapevelocity", ago(days=40))
    db.set_setting("ig_max_replies_per_day", 1)
    a, b, c = comment("c1", "Cool!"), comment("c2", "Nice one"), comment("c3", "boring AI garbage")
    fake.answer = {a: {"reply": "Thanks a lot.", "hostile": False}, b: {"reply": "Glad you liked it.", "hostile": False},
                   c: {"reply": "Bold words from someone still watching.", "hostile": True}}
    engage.engage_channel(db, ch)
    assert len(sent) == 1
    assert db.one("comments", {"id": c})["reply_status"] == "skipped"
