"""YouTube spacing between a channel's daily Shorts (growth round 2026-12-17, setting yt_min_gap_minutes)."""
import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)


def load_pls(monkeypatch):
    monkeypatch.setenv("PUBLISH_NOW", "")
    spec = importlib.util.spec_from_file_location("pls_spacing", ROOT / "scripts" / "publish_lab_short.py")
    pls = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pls)
    return pls


class FakeDB:
    def __init__(self, settings=None, pubs=None):
        self.settings = dict(settings or {})
        self.pubs = pubs or []
        self.queries = []

    def setting(self, key, default=None):
        v = self.settings.get(key)
        return default if v is None else v

    def set_setting(self, key, value):
        self.settings[key] = value

    def select(self, table, match=None, like=None, gte=None, cols="*", **_):
        self.queries.append((table, match, like, gte))
        assert table == "publications" and match == {"platform": "youtube"}
        prefix = like["content_id"].split("-%")[0] + "-"
        return [p for p in self.pubs if p["content_id"].startswith(prefix) and "-lab-" in p["content_id"]
                and p["publish_at"] >= gte["publish_at"]]


def pub(cid, minutes_ago, status="live"):
    return {"content_id": cid, "status": status, "publish_at": (NOW - timedelta(minutes=minutes_ago)).isoformat()}


def test_off_by_default(monkeypatch):
    pls = load_pls(monkeypatch)
    db = FakeDB(pubs=[pub("tentongues-2026-12-17-lab-zebra", 5)])
    assert pls.spacing_slot(db, "tentongues", NOW) is None
    assert db.queries == []   # no read at all while the setting is off


def test_posts_now_when_gap_already_passed(monkeypatch):
    pls = load_pls(monkeypatch)
    db = FakeDB({"yt_min_gap_minutes": 60}, [pub("tentongues-2026-12-17-lab-zebra", 75)])
    assert pls.spacing_slot(db, "tentongues", NOW) is None


def test_too_soon_schedules_at_least_61_minutes_ahead(monkeypatch):
    pls = load_pls(monkeypatch)
    db = FakeDB({"yt_min_gap_minutes": 60}, [pub("tentongues-2026-12-17-lab-zebra", 10)])
    assert pls.spacing_slot(db, "tentongues", NOW) == NOW + timedelta(minutes=61)


def test_chains_after_an_already_scheduled_short(monkeypatch):
    pls = load_pls(monkeypatch)
    later = {"content_id": "tentongues-2026-12-17-lab-peach", "status": "live",
             "publish_at": (NOW + timedelta(minutes=50)).isoformat()}
    db = FakeDB({"yt_min_gap_minutes": 60}, [pub("tentongues-2026-12-17-lab-zebra", 10), later])
    assert pls.spacing_slot(db, "tentongues", NOW) == NOW + timedelta(minutes=110)


def test_failed_rows_and_other_channels_do_not_count(monkeypatch):
    pls = load_pls(monkeypatch)
    db = FakeDB({"yt_min_gap_minutes": {"tentongues": 60, "default": 0}},
                [pub("tentongues-2026-12-17-lab-zebra", 5, status="failed"), pub("worldinnumbers-2026-12-17-lab-x", 5)])
    assert pls.spacing_slot(db, "tentongues", NOW) is None
    # per-channel value: other channels fall back to "default" (0 = off)
    db2 = FakeDB({"yt_min_gap_minutes": {"tentongues": 60, "default": 0}}, [pub("worldinnumbers-2026-12-17-lab-x", 5)])
    assert pls.spacing_slot(db2, "worldinnumbers", NOW) is None


def test_bad_setting_value_is_off(monkeypatch):
    pls = load_pls(monkeypatch)
    db = FakeDB({"yt_min_gap_minutes": "soon"}, [pub("tentongues-2026-12-17-lab-zebra", 5)])
    assert pls.spacing_slot(db, "tentongues", NOW) is None


def test_pin_slot_dedupes_and_caps(monkeypatch):
    pls = load_pls(monkeypatch)
    db = FakeDB({"schedule_pinned_tentongues": [f"c{i}" for i in range(60)]})
    pls.pin_slot(db, "tentongues", "c5")
    pinned = db.settings["schedule_pinned_tentongues"]
    assert pinned[-1] == "c5" and pinned.count("c5") == 1 and len(pinned) == 50


def _run_main(monkeypatch, tmp_path, slot):
    import json
    import sys
    pls = load_pls(monkeypatch)
    (tmp_path / "final.mp4").write_bytes(b"x")
    (tmp_path / "data.json").write_text(json.dumps({"word": "zebra", "title": "Zebra in 5 languages? 🦓 #languages",
                                                    "hashtags": ["#languages"], "description": "d"}))
    (tmp_path / "result.json").write_text(json.dumps({"pass": True, "judge": {"score": 80}, "usd": 0.1}))
    calls = []

    class DB:
        def setting(self, key, default=None):
            return default
        def one(self, *a, **k):
            return None
        def upsert(self, *a, **k):
            pass

    monkeypatch.setattr(pls, "DB", DB)
    monkeypatch.setattr(pls, "stretch_keywords", lambda ch, d: None)
    monkeypatch.setattr(pls, "spacing_slot", lambda db, key: slot)
    monkeypatch.setattr(pls, "pin_slot", lambda db, key, cid: calls.append(("pin", cid)))
    monkeypatch.setattr(pls, "post_facebook", lambda *a: calls.append(("facebook",)))
    monkeypatch.setattr(pls, "mark_published_now", lambda db, cid: calls.append(("now", cid)))

    def fake_publish(db, row, ch, privacy, **kw):
        calls.append(("publish", privacy, kw.get("slot"), kw.get("instagram", True)))
        return [{"platform": "youtube", "id": "v1"}, {"platform": "instagram", "id": "i1"}]

    monkeypatch.setattr(pls, "publish_short", fake_publish)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["x", "--channel", "tentongues", "--video", str(tmp_path / "final.mp4"),
                                      "--data", str(tmp_path / "data.json"), "--result", str(tmp_path / "result.json")])
    pls.main()
    return calls


def test_main_spaced_short_uploads_private_with_slot_then_reels(monkeypatch, tmp_path):
    slot = NOW + timedelta(minutes=61)
    calls = _run_main(monkeypatch, tmp_path, slot)
    kinds = [c[0] for c in calls]
    assert kinds == ["pin", "publish", "publish", "facebook"]
    assert calls[1] == ("publish", "private", slot, False)
    assert calls[2][1] == "public"
    assert "now" not in kinds   # publish_at stays the scheduled slot


def test_main_unspaced_short_unchanged(monkeypatch, tmp_path):
    calls = _run_main(monkeypatch, tmp_path, None)
    assert [c[0] for c in calls] == ["publish", "facebook", "now"]
    assert calls[0][1] == "public"


def test_a_short_scheduled_for_tomorrow_does_not_push_todays_behind_it(monkeypatch):
    # 2026-12-18: the Panama Canal Short waited 34 h behind a Short scheduled for the next day
    pls = load_pls(monkeypatch)
    tomorrow = pub("worldinnumbers-2026-12-15-lab-jupiter", -33 * 60)
    db = FakeDB({"yt_min_gap_minutes": 60}, [pub("worldinnumbers-2026-12-17-lab-x", 300), tomorrow])
    assert pls.spacing_slot(db, "worldinnumbers", NOW) is None
    db = FakeDB({"yt_min_gap_minutes": 60}, [pub("worldinnumbers-2026-12-17-lab-x", 10), tomorrow])
    assert pls.spacing_slot(db, "worldinnumbers", NOW) == NOW + timedelta(minutes=61)
