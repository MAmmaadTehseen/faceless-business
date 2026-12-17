"""First-gate report (growth round 2026-12-17): pure summary logic, no database or API."""
import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("gate", ROOT / "scripts" / "shorts_gate_report.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
NOW = datetime(2026, 12, 17, 12, tzinfo=timezone.utc)


def s(ch, hours_ago, views, stayed=None):
    return {"channel": ch, "published_at": NOW - timedelta(hours=hours_ago), "views": views, "stayed": stayed}


def test_gap_band():
    assert gate.gap_band(None) == ">2 h"
    assert gate.gap_band(10) == "<45 min"
    assert gate.gap_band(45) == "45-120 min"
    assert gate.gap_band(500) == ">2 h"


def test_summarise_rates_gaps_and_young_shorts_left_out():
    rows = [s("tt", 50, 1000, 0.5), s("tt", 49.8, 40, 0.3), s("tt", 47, 1200, 0.45), s("tt", 2, 5, None),
            s("win", 30, 300, None)]
    out = gate.summarise(rows, min_age_h=24, now=NOW)
    assert out["tt"]["n"] == 3 and out["tt"]["passed"] == 2 and out["tt"]["max_views"] == 1200
    assert out["tt"]["median_stayed"] == 0.45
    assert out["tt"]["pass_if_stayed_40"] == "2/2" and out["tt"]["pass_if_stayed_under_40"] == "0/1"
    assert out["win"]["median_stayed"] is None and out["win"]["pass_if_stayed_40"] == "-"
    gaps = out["_gap"]
    assert gaps["tt"]["<45 min"] == [1, 0]    # the 40-view Short came 12 min after the previous one
    assert gaps["tt"][">2 h"] == [2, 2]       # the first Short and the one 2.8 h later
    assert gaps["win"] == {">2 h": [1, 0]}
    assert "45-120 min" not in gaps["tt"]
