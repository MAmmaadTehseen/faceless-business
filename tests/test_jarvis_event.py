"""Owner alerts for Jarvis: offline, no webhook or database calls."""
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import jarvis_event as j  # noqa: E402

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


def report(**parts):
    ch = {"name": "Ten Tongues", "youtube": {"status": "green", "detail": "ok"},
          "instagram": {"status": "green", "detail": "ok"}, "facebook": {"status": "green", "detail": "ok"}}
    ch.update(parts)
    return {"global": {"supabase": {"status": "green", "detail": "ok"}}, "channels": {"tentongues": ch}}


def test_health_alerts_only_when_something_that_worked_breaks():
    state = {}
    never = report(youtube={"status": "red", "detail": "No YouTube refresh token.", "fix": "auth"})
    assert j.health_problems(never, state) == []  # never connected: setup work, no alert
    assert j.health_problems(report(), state) == []
    broken = j.health_problems(report(youtube={"status": "red", "detail": "Login expired", "fix": "Re-authorise"}), state)
    assert [p["key"] for p in broken] == ["health-tentongues/youtube"]
    assert "Ten Tongues YouTube: Login expired" in broken[0]["text"] and "Re-authorise" in broken[0]["text"]


def test_expiring_token_alerts_even_without_history():
    out = j.health_problems(report(instagram={"status": "amber", "detail": "Works, but expires in 5 days"}), {})
    assert [p["key"] for p in out] == ["health-tentongues/instagram"]
    assert j.health_problems(report(instagram={"status": "amber", "detail": "expiry date unknown"}), {}) == []


def test_silent_channel_only_for_active_channels_after_two_days():
    pubs = [{"platform": "youtube", "status": "live", "content_id": "tentongues-2026-12-01-a", "published_at": "2026-12-01T09:00:00+00:00"},
            {"platform": "youtube", "status": "live", "content_id": "escapevelocity-2026-12-04-a", "published_at": "2026-12-04T09:00:00+00:00"},
            {"platform": "youtube", "status": "live", "content_id": "futurework-2026-11-25-a", "published_at": "2026-11-25T09:00:00Z"}]
    out = j.silent_channels(pubs, NOW, {"tentongues", "escapevelocity"})
    assert [p["key"] for p in out] == ["silent-tentongues"]
    assert out[0]["text"].startswith("Ten Tongues: nothing posted on YouTube for 3 days")


def test_budget_alerts_on_overspend_and_month_near_cap():
    assert j.budget_problems(2.0, 90, 10, 100, NOW) == []
    keys = [p["key"] for p in j.budget_problems(3.1, 90, 95, 100, NOW)]
    assert keys == ["budget-day-2026-12-04", "budget-month-2026-12"]


def test_review_waiting_until_owner_approves():
    pubs = [{"platform": "youtube", "status": "live", "privacy": "unlisted", "content_id": f"islamheritage-2026-12-04-{i}"} for i in range(3)]
    assert j.review_waiting(pubs, {"islamheritage": True}) == []
    out = j.review_waiting(pubs, {"islamheritage": False})
    assert out[0]["key"] == "review-islamheritage" and "3 Shorts" in out[0]["text"]


def test_reminder_keys_repeat_every_three_days():
    sent = []
    send = lambda key, text, channel=None, url=None: sent.append(key) or 202
    p = [{"key": "silent-x", "text": "t"}]
    for day in (3, 4, 5, 6):
        j.send_all(p, NOW.replace(day=day), send)
    assert len(set(sent)) == 2  # one key per three-day period


def test_alert_payload_is_signed_typed_and_bounded(monkeypatch):
    from pipeline.publish import jarvis
    monkeypatch.setenv("JARVIS_WEBHOOK_URL", "https://fixture.invalid/hooks/faceless")
    monkeypatch.setenv("JARVIS_WEBHOOK_SECRET", "fixture-secret")
    with patch("pipeline.publish.jarvis.requests.post") as post:
        post.return_value.status_code = 202
        assert jarvis.alert("k" * 200, "x" * 999, channel="tentongues") == 202
    import json
    body = json.loads(post.call_args.kwargs["data"])
    assert body["type"] == "alert" and len(body["key"]) == 120 and len(body["text"]) == 300
    monkeypatch.delenv("JARVIS_WEBHOOK_URL")
    assert jarvis.alert("k", "t") is None


def test_comments_report_counts_held_ideas_and_cost():
    comments = [
        {"publication_id": 1, "platform": "youtube", "reply_status": "sent", "text": "How do you say thank you in Urdu?"},
        {"publication_id": 1, "platform": "youtube", "reply_status": "drafted", "flagged": True, "text": "I lost my job, any advice"},
        {"publication_id": 2, "platform": "instagram", "reply_status": "drafted", "flagged": False, "text": "Beautiful calligraphy, which mosque is this one?"},
        {"publication_id": 2, "platform": "instagram", "reply_status": "skipped", "text": "nice"},
    ]
    text = j.comments_report(comments, {1: "tentongues", 2: "islamheritage"}, [("tentongues", "the word for snow")], 1.234, 10)
    assert text.splitlines()[0] == "Comments this week: 4"
    assert "• Ten Tongues YouTube: 2 in, 1 answered, 1 held for you" in text
    assert "• Islam Heritage Daily Instagram: 2 in, 0 answered, 1 held for you" in text
    assert "lost my job" not in text  # flagged hardship is counted, never quoted
    assert 'Islam Heritage Daily: "Beautiful calligraphy, which mosque is this one?"' in text
    assert "• Ten Tongues: the word for snow" in text
    assert "Reply cost this month: $1.23 of $10.00" in text
    assert text.endswith("2 replies waiting in Held")


def test_report_payload(monkeypatch):
    from pipeline.publish import jarvis
    monkeypatch.setenv("JARVIS_WEBHOOK_URL", "https://fixture.invalid/hooks/faceless")
    monkeypatch.setenv("JARVIS_WEBHOOK_SECRET", "fixture-secret")
    with patch("pipeline.publish.jarvis.requests.post") as post:
        post.return_value.status_code = 202
        jarvis.report("comments-week-2026-W49", "t" * 99, "x" * 2000)
    import json
    body = json.loads(post.call_args.kwargs["data"])
    assert body["type"] == "report" and len(body["title"]) == 80 and len(body["text"]) == 1500
