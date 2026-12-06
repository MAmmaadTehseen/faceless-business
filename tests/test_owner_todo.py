"""Owner to-dos for Jarvis: payload shape, validation, local record. No network."""
import json

import pytest

from pipeline.publish import jarvis
from scripts import owner_todo


class FakeDB:
    def __init__(self):
        self.settings = {}

    def setting(self, key, default=None):
        return self.settings.get(key, default)

    def set_setting(self, key, value):
        self.settings[key] = value


def test_todo_payload_is_signed_and_trimmed(monkeypatch):
    sent = {}
    monkeypatch.setenv("JARVIS_WEBHOOK_URL", "https://jarvis.invalid/hooks/faceless")
    monkeypatch.setenv("JARVIS_WEBHOOK_SECRET", "s")

    class Resp:
        status_code = 202

    def fake_post(url, data, headers, timeout):
        sent.update(json.loads(data), sig=headers["X-Faceless-Signature"])
        return Resp()

    monkeypatch.setattr(jarvis.requests, "post", fake_post)
    assert jarvis.todo("verify-x", "x" * 300, channel="worldinnumbers", url="https://www.youtube.com/verify") == 202
    assert sent["type"] == "todo" and sent["action"] == "add" and len(sent["text"]) == 200
    assert sent["channel"] == "worldinnumbers" and len(sent["sig"]) == 64
    sent.clear()
    jarvis.todo("verify-x", action="done")
    assert "text" not in sent and sent["action"] == "done" and "repeat" not in sent
    jarvis.todo("pin", "Pin a comment", repeat="daily")
    assert sent["repeat"] == "daily"


def test_unset_webhook_never_raises(monkeypatch):
    monkeypatch.delenv("JARVIS_WEBHOOK_URL", raising=False)
    assert jarvis.todo("k", "t") is None


def test_send_validates_and_records_only_on_success():
    db = FakeDB()
    calls = []
    ok = lambda *a: calls.append(a) or 202  # noqa: E731
    with pytest.raises(SystemExit):
        owner_todo.send("add", "bad/key", "t", db=db, post=ok)
    with pytest.raises(SystemExit):
        owner_todo.send("add", "k", None, db=db, post=ok)
    with pytest.raises(SystemExit):
        owner_todo.send("add", "k", "t", url="http://x", db=db, post=ok)
    assert calls == []
    assert owner_todo.send("add", "k", "Approve samples", db=db, post=ok) == 202
    assert db.settings["owner_todos"]["k"]["status"] == "open"
    owner_todo.send("done", "k", db=db, post=ok)
    assert db.settings["owner_todos"]["k"] == {**db.settings["owner_todos"]["k"], "status": "done", "text": "Approve samples"}
    owner_todo.send("add", "j", "Other", db=db, post=lambda *a: None)
    assert "j" not in db.settings["owner_todos"]


def test_seed_sends_the_phone_verifications(capsys):
    sent = []
    code = owner_todo.main(["seed"], post=lambda *a: sent.append(a) or 202, db_factory=lambda: None)
    assert code == 0
    assert [s[0] for s in sent] == ["daily-pin-comments", "daily-reel-story", "weekly-studio-reach",
                                    "verify-worldinnumbers", "verify-whereitallbegan"]
    assert [s[5] for s in sent] == ["daily", "daily", "weekly", None, None]
    assert all(s[4] == "https://www.youtube.com/verify" for s in sent[3:])
    assert all(s[4] and s[4].startswith("https://") for s in sent)


def test_repeat_is_validated_and_recorded():
    db = FakeDB()
    with pytest.raises(SystemExit):
        owner_todo.send("add", "k", "t", db=db, post=lambda *a: 202, repeat="hourly")
    owner_todo.send("add", "k", "t", db=db, post=lambda *a: 202, repeat="weekly")
    assert db.settings["owner_todos"]["k"]["repeat"] == "weekly"
