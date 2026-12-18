"""Guided Meta reconnect: right account only, every copy of the token replaced, lock removed. All mocked."""
import sys
from pathlib import Path

import pytest

from pipeline.db import DB

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import reconnect_meta as rm  # noqa: E402


@pytest.fixture
def run(monkeypatch):
    db, saved, secrets = DB(), [], []
    db.set_setting("ig_locked_pets", {"at": "x", "reason": "y"})
    db.set_setting("ig_token_pets", "old")
    monkeypatch.setattr(rm, "KEYS", ["pets"])
    monkeypatch.setattr(rm, "dotenv_values", lambda p: {"IG_APP_ID": "1", "IG_APP_SECRET": "2"})
    monkeypatch.setattr(rm, "ig_works", lambda *a: False)
    monkeypatch.setattr(rm.webbrowser, "open", lambda u: True)
    monkeypatch.setattr("builtins.input", lambda *a: "")
    monkeypatch.setattr(rm.getpass, "getpass", lambda *a: "https://x/login?code=c")
    monkeypatch.setattr(rm.ig_connect, "save", lambda *a: saved.append(a))
    monkeypatch.setattr(rm, "set_secrets", lambda k: secrets.append(k))
    from pipeline.publish import jarvis
    monkeypatch.setattr(jarvis, "todo", lambda *a, **k: None)

    def go(username):
        monkeypatch.setattr(rm.ig_connect, "exchange", lambda *a: ("new", "9", username))
        rm.instagram(db)
        return db, saved, secrets
    return go


def test_right_account_is_saved_everywhere_and_unlocked(run):
    db, saved, secrets = run("biscuitandpeppertoons")
    assert saved == [("PETS", "new", "9")] and secrets == [["pets"]]
    assert db.setting("ig_token_pets") == "new" and not db.setting("ig_locked_pets")


def test_wrong_account_changes_nothing(run):
    db, saved, secrets = run("someone.else")
    assert saved == [] and secrets == [] and db.setting("ig_token_pets") == "old" and db.setting("ig_locked_pets")
