from pipeline.db import DB
from pipeline.sync import comments_grew


def test_comment_threads_read_only_when_count_rises():
    db = DB()
    assert comments_grew(db, 1, 0) is False
    assert comments_grew(db, 1, 3) is True  # never measured
    db.insert_many("metrics", [{"publication_id": 1, "views": 10, "likes": 0, "comments": 3}])
    assert comments_grew(db, 1, 3) is False
    assert comments_grew(db, 1, 2) is False  # a deletion is not new comments
    assert comments_grew(db, 1, 4) is True


def test_comment_answered_by_hand_is_not_answered_again():
    from pipeline.sync import store_comments
    db = DB()
    pub = {"id": 1}
    rows = lambda: [{"platform_comment_id": "a", "text": "why?", "posted_at": "2026-12-18T10:00:00+0000", "is_own": False},
                    {"platform_comment_id": "a.1", "text": "because", "posted_at": "2026-12-18T11:00:00+0000", "is_own": True},
                    {"platform_comment_id": "a.2", "text": "and now?", "posted_at": "2026-12-18T12:00:00+0000", "is_own": False},
                    {"platform_comment_id": "b", "text": "wow", "posted_at": "2026-12-18T10:00:00+0000", "is_own": False}]
    store_comments(db, pub, "instagram", rows())
    status = {c["platform_comment_id"]: c["reply_status"] for c in db.select("comments")}
    assert status == {"a": "skipped", "a.2": "new", "b": "new"}


def test_our_automatic_reply_does_not_hide_a_second_comment():
    from pipeline.sync import store_comments
    db = DB()
    db.insert("comments", {"publication_id": 1, "platform": "youtube", "platform_comment_id": "a", "text": "why?",
                           "reply_status": "sent", "reply_text": "because"})
    store_comments(db, {"id": 1}, "youtube", [
        {"platform_comment_id": "a.1", "text": "hello?", "posted_at": "2026-12-18T10:00:00Z", "is_own": False},
        {"platform_comment_id": "a.2", "text": "because", "posted_at": "2026-12-18T10:01:00Z", "is_own": True}])
    assert db.one("comments", {"platform_comment_id": "a.1"})["reply_status"] == "new"
