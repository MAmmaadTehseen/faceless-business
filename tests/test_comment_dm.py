"""Comment -> DM on Instagram (AI Shift): queue new viewer comments, send once the article exists. All mocked."""
from datetime import datetime, timedelta, timezone

import pytest

from pipeline.common import Channel
from pipeline.db import DB
from pipeline.publish import comment_dm as dm
from pipeline.publish import meta
from pipeline.publish.cross_promotion import instagram_caption

NOW = datetime(2026, 12, 23, 10, 0, tzinfo=timezone.utc)
CID = "aishift-2026-12-22-lab-voice"


class R:
    def __init__(self, d): self.d, self.content = d, b"x"
    def json(self): return self.d


@pytest.fixture
def env(monkeypatch):
    db = DB()
    ch = Channel("aishift")
    meta.use_channel(ch)
    db.insert("content", {"id": CID, "channel": "aishift", "kind": "short", "topic": "t", "title": "T", "status": "published"})
    monkeypatch.setattr(meta, "ig_configured", lambda: True)
    monkeypatch.setattr(meta, "ig_blocked", lambda key=None: False)
    monkeypatch.setattr(meta, "_ig_tok", lambda: "t")
    monkeypatch.setenv("META_IG_USER_ID_AISHIFT", "u1")
    calls = []
    monkeypatch.setattr(meta, "_ig_call", lambda method, url, **k: calls.append((url, k.get("json"))) or R({"message_id": "m"}))
    return db, ch, calls


def rows(*items):
    return [{"platform_comment_id": i, "text": t, "author": a, "posted_at": NOW.isoformat(), "is_own": own}
            for i, t, a, own in items]


def test_waits_for_article_then_sends_once(env):
    db, ch, calls = env
    pubs = {"m1": {"content_id": CID}}
    added = dm.queue(db, ch, [("m1", rows(("c1", "nice", "ann", False), ("c2", "ours", "aishifttoday", True)))], pubs, NOW)
    assert added == 1
    assert dm.send(db, ch, NOW) == 0 and calls == []                # no article yet
    db.insert("articles", {"id": CID, "slug": "chatgpt-voice", "channel": "aishift", "title": "T"})
    assert dm.send(db, ch, NOW) == 1
    url, body = calls[0]
    assert url.endswith("/u1/messages") and body["recipient"] == {"comment_id": "c1"}
    assert "https://hub.ammaad.online/a/chatgpt-voice" in body["message"]["text"]
    assert dm.queue(db, ch, [("m1", rows(("c1", "nice", "ann", False)))], pubs, NOW) == 0   # already sent
    assert dm.send(db, ch, NOW) == 0 and len(calls) == 1


def test_one_dm_per_person_per_short_and_daily_cap(env):
    db, ch, calls = env
    db.insert("articles", {"id": CID, "slug": "s", "channel": "aishift", "title": "T"})
    pubs = {"m1": {"content_id": CID}}
    dm.queue(db, ch, [("m1", rows(("c1", "a", "ann", False), ("c2", "b", "ann", False), ("c3", "c", "bob", False)))], pubs, NOW)
    db.set_setting("comment_dm_max_per_day", 1)
    assert dm.send(db, ch, NOW) == 1
    db.set_setting("comment_dm_max_per_day", 50)
    assert dm.send(db, ch, NOW) == 1
    assert sorted(b["recipient"]["comment_id"] for _, b in calls) == ["c1", "c3"]


def test_old_comments_and_keyword_and_pause(env, monkeypatch):
    db, ch, calls = env
    old = [{"platform_comment_id": "c9", "text": "x", "author": "z", "is_own": False,
            "posted_at": (NOW - timedelta(days=8)).isoformat()}]
    assert dm.queue(db, ch, [("m1", old)], {"m1": {"content_id": CID}}, NOW) == 0
    assert dm.wants({"keyword": "LINK"}, "send the link pls") and not dm.wants({"keyword": "LINK"}, "cool")
    assert dm.wants({"keyword": None}, "cool") and not dm.wants({"keyword": None}, "  ")
    dm.queue(db, ch, [("m1", rows(("c1", "nice", "ann", False)))], {"m1": {"content_id": CID}}, NOW)
    db.insert("articles", {"id": CID, "slug": "s", "channel": "aishift", "title": "T"})
    db.set_setting("comment_dm_paused", ["aishift"])
    assert dm.send(db, ch, NOW) == 0 and calls == []


def test_permission_error_stops_run_and_is_recorded(env, monkeypatch):
    db, ch, calls = env
    db.insert("articles", {"id": CID, "slug": "s", "channel": "aishift", "title": "T"})
    monkeypatch.setattr(meta, "_ig_call", lambda *a, **k: calls.append(1) or R({"error": {"code": 10, "message": "no permission"}}))
    dm.queue(db, ch, [("m1", rows(("c1", "a", "ann", False), ("c2", "b", "bob", False)))], {"m1": {"content_id": CID}}, NOW)
    assert dm.send(db, ch, NOW) == 0 and len(calls) == 1
    assert db.setting("comment_dm_error_aishift")["error"].startswith("10/")


def test_other_channels_do_nothing(env):
    db, _, calls = env
    assert dm.config(Channel("hiddenpowers")) is None
    assert dm.queue(db, Channel("hiddenpowers"), [("m1", rows(("c1", "a", "ann", False)))], {"m1": {"content_id": CID}}, NOW) == 0


def test_caption_uses_dm_line_for_aishift(env):
    db, ch, _ = env
    text, _ = instagram_caption(db, {"id": CID}, ch, "Hook\n\n#ai #shorts")
    assert "Comment anything and I'll DM you the full story" in text and "link in bio" not in text
    assert text.rstrip().endswith("#ai #shorts")
    text, _ = instagram_caption(db, {"id": "hiddenpowers-2026-12-06-lab-bee"}, Channel("hiddenpowers"), "Hook")
    assert "link in bio" in text
