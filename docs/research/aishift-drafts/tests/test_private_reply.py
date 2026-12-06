"""DRAFT for main (not wired): tests for pipeline/publish/private_reply.py with a fake DB and mocked HTTP."""
from datetime import datetime, timedelta, timezone

from pipeline.publish import private_reply as PR

NOW = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)


class FakeDB:
    def __init__(self, enabled=True):
        self.rows = {"go_pages": [{"slug": "claude-on-apple-watch", "keyword": "WRIST", "ig_media_id": "m1", "published": True}],
                     "private_replies": [], "comments": []}
        self.enabled = enabled

    def setting(self, k, d=None):
        return self.enabled if k == "private_replies_enabled" else d

    def select(self, t, match=None, **_):
        return [r for r in self.rows[t] if all(r.get(k) == v for k, v in (match or {}).items())]

    def insert(self, t, row):
        if t == "private_replies" and self.select(t, {"platform": row["platform"], "comment_id": row["comment_id"]}):
            raise RuntimeError("duplicate key")
        self.rows[t].append(dict(row))

    def update(self, t, match, vals):
        for r in self.select(t, match):
            r.update(vals)


def C(cid, text, mins=5, own=False):
    return {"platform_comment_id": cid, "text": text, "posted_at": (NOW - timedelta(minutes=mins)).isoformat(), "is_own": own}


def test_keyword_match():
    assert PR.keyword_match("wrist", "WRIST") and PR.keyword_match("WRIST please 🙏", "WRIST")
    assert not PR.keyword_match("wristwatch", "WRIST") and not PR.keyword_match("x" * 90 + " wrist", "WRIST")


def test_one_dm_per_comment(monkeypatch):
    sent = []
    monkeypatch.setattr(PR, "send_instagram", lambda cid, text: sent.append((cid, text)) or "mid")
    db = FakeDB()
    rows = [C("c1", "Wrist"), C("c2", "nice video"), C("c3", "wrist", mins=8 * 24 * 60), C("c4", "wrist", own=True), C("c1.r1", "wrist")]
    assert PR.handle(db, None, "instagram", "m1", rows, NOW) == 1
    assert sent == [("c1", "Here's the link: https://hub.ammaad.online/go/claude-on-apple-watch?utm_source=ig_dm")]
    assert PR.handle(db, None, "instagram", "m1", rows, NOW) == 0     # never twice
    assert PR.handle(FakeDB(enabled=False), None, "instagram", "m1", rows, NOW) == 0


def test_failure_is_not_retried(monkeypatch):
    def boom(cid, text):
        raise RuntimeError("(#10) not allowed")
    monkeypatch.setattr(PR, "send_instagram", boom)
    db = FakeDB()
    assert PR.handle(db, None, "instagram", "m1", [C("c1", "wrist")], NOW) == 0
    assert db.rows["private_replies"][0]["status"] == "failed"
    monkeypatch.setattr(PR, "send_instagram", lambda cid, text: "mid")
    assert PR.handle(db, None, "instagram", "m1", [C("c1", "wrist")], NOW) == 0
