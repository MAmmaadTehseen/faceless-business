"""Stock fills spend only the month's unspent money (scripts/lab_budget.py stock_ok)."""
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lab_budget  # noqa: E402

DEC15 = datetime(2026, 12, 15, 15, 0, tzinfo=timezone.utc)


def test_stock_uses_money_left_from_earlier_days():
    # 15 Dec: pace 90/31*15 = 43.55; spent 24.18 (today's share already used) -> about 18.8 left
    ok, why = lab_budget.stock_ok(24.18, 90, DEC15, 0.6)
    assert ok and "left" in why


def test_stock_never_passes_the_month_pace():
    pace = 90 / 31 * 15
    ok, _ = lab_budget.stock_ok(pace - 0.6 - lab_budget.GATE_USD / 2, 90, DEC15, 0.6)
    assert not ok


def test_stock_keeps_the_ten_tongues_reserve():
    pace = 90 / 31 * 15
    ok, _ = lab_budget.stock_ok(pace - 0.65, 90, DEC15, 0.6)   # only 0.05 above the reserve
    assert not ok


def test_first_day_of_month_only_todays_share():
    d1 = datetime(2026, 12, 1, 22, 0, tzinfo=timezone.utc)
    assert lab_budget.stock_ok(1.0, 90, d1, 0.6)[0]          # 2.90 pace - 0.6 - 1.0 = 1.3 left
    assert not lab_budget.stock_ok(2.25, 90, d1, 0.6)[0]     # 0.05 left
