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
    assert ch.cfg.get("instagram_handle")   # Instagram accounts exist since 2026-12-14
    # AI Shift has a blog since 2026-12-23 (its comment -> DM sends the article); the cartoons do not.
    assert ch.cfg.get("articles", True) is (key == "aishift")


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


@pytest.mark.parametrize("posted,spent,ok", [(set(), 1.3, False), (set(), 0.8, True),
                                             ({"aishift", "leomia", "pets"}, 1.9, True)])
def test_new_channels_reserve_blocks_other_channels(monkeypatch, tmp_path, posted, spent, ok):
    # December share 2.90 - Ten Tongues 0.6 - 3 x 0.30 held for the new channels = 1.40 for an explain run of 0.20
    env = tmp_path / "env"
    monkeypatch.setenv("GITHUB_ENV", str(env))
    monkeypatch.setattr(LB, "client", lambda: None)
    monkeypatch.setattr(LB, "setting", lambda sb, k, d: d)
    monkeypatch.setattr(LB, "_now", lambda: __import__("datetime").datetime(2026, 12, 16, 8, 0,
                                                                            tzinfo=__import__("datetime").timezone.utc))
    monkeypatch.setattr(LB, "day_spend", lambda sb, now: spent)
    monkeypatch.setattr(LB, "channel_runs_today", lambda sb, c, now: 0)
    monkeypatch.setattr(LB, "posted_today", lambda sb, c, now: c in posted)
    LB.check("am", channel="hiddenpowers")
    assert (not env.exists()) is ok


@pytest.mark.parametrize("key", KEYS)
def test_reserve_never_blocks_the_new_channels_themselves(monkeypatch, tmp_path, key):
    # 17 Dec: 1.94 spent, nobody new posted -> every new-channel slot was skipped by its own reserve
    env = tmp_path / "env"
    monkeypatch.setenv("GITHUB_ENV", str(env))
    monkeypatch.setattr(LB, "client", lambda: None)
    monkeypatch.setattr(LB, "setting", lambda sb, k, d: d)
    monkeypatch.setattr(LB, "_now", lambda: datetime(2026, 12, 17, 16, 10, tzinfo=timezone.utc))
    monkeypatch.setattr(LB, "day_spend", lambda sb, now: 1.94)
    monkeypatch.setattr(LB, "channel_runs_today", lambda sb, c, now: 0)
    monkeypatch.setattr(LB, "posted_today", lambda sb, c, now: False)
    LB.check("am", channel=key, until_posted=True)
    assert not env.exists()
    monkeypatch.setattr(LB, "day_spend", lambda sb, now: 2.80)   # the full daily share still applies
    LB.check("am", channel=key, until_posted=True)
    assert env.exists()
