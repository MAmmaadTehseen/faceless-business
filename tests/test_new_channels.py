"""The three channels started 2026-12-14: configs, the one-a-day gate and the offline media store."""
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("lab_budget_new", ROOT / "scripts/lab_budget.py")
LB = importlib.util.module_from_spec(spec)
spec.loader.exec_module(LB)
KEYS = ("aishift", "leomia", "pets")


@pytest.mark.parametrize("key", KEYS)
def test_channel_config(key):
    from pipeline.common import Channel
    ch = Channel(key)
    assert ch.cfg["format"] == "lab_shorts" and ch.cfg["max_youtube_per_day"] == 1
    assert "AI-generated" in ch.cfg["description_footer"]
    assert "instagram_handle" not in ch.cfg   # none exists yet; the description must not send viewers to one
    assert ch.cfg["articles"] is False


@pytest.mark.parametrize("key", KEYS)
def test_secrets_mapped_everywhere(key):
    for w in ("comments", "engage", "sync", "stats", "health", "growth-check"):
        assert f"YT_REFRESH_TOKEN_{key.upper()}: " in (ROOT / f".github/workflows/{w}.yml").read_text(), w


@pytest.mark.parametrize("posted,runs,ok", [(False, 0, True), (False, 1, True), (False, 2, True), (False, 3, False), (True, 1, False)])
def test_until_posted_gate(monkeypatch, tmp_path, posted, runs, ok):
    env = tmp_path / "env"
    monkeypatch.setenv("GITHUB_ENV", str(env))
    monkeypatch.setattr(LB, "client", lambda: None)
    monkeypatch.setattr(LB, "setting", lambda sb, k, d: d)
    monkeypatch.setattr(LB, "day_spend", lambda sb, now: 0.5)
    monkeypatch.setattr(LB, "channel_runs_today", lambda sb, c, now: runs)
    monkeypatch.setattr(LB, "posted_today", lambda sb, c, now: posted)
    LB.check("am", channel="leomia", until_posted=True)
    assert (not env.exists()) is ok


def test_store_offline_fails_at_once(monkeypatch):
    from pipeline import homelab_store
    monkeypatch.setenv("HOMELAB_OFFLINE", "1")
    with pytest.raises(RuntimeError):
        homelab_store.store()
