"""Budget for the daily lab Shorts (stdlib + supabase only, so it runs before the heavy installs).

  python scripts/lab_budget.py check --slot am|pm|eve      # appends SKIP_CHANNEL=1 to $GITHUB_ENV when not allowed
  python scripts/lab_budget.py log --channel KEY --costs out/.../costs.json [--content-id ID]

Every model call of a lab run (failed runs too) goes into the `costs` table, so the monthly
budget (setting monthly_budget_usd, default 100) covers it, like CostGuard does for the pipeline.
Regular slots (am, pm) run while month-to-date spend + one run stays under the budget.
The bonus slot (eve) runs only while spend is under an even pace that ends the month at the budget.
"""
from __future__ import annotations

import argparse
import calendar
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

RUN_USD = 0.60  # worst case for one Short (each run's own --max-usd cap)


def client():
    from supabase import create_client
    return create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])


def setting(sb, key, default):
    rows = sb.table("settings").select("value").eq("key", key).execute().data
    if not rows:
        return default
    v = rows[0]["value"]
    try:
        return json.loads(v) if isinstance(v, str) else v
    except ValueError:
        return v


def month_spend(sb, now) -> float:
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()
    total, offset = 0.0, 0
    while True:
        rows = sb.table("costs").select("usd").gte("at", start).range(offset, offset + 999).execute().data
        total += sum(float(r.get("usd") or 0) for r in rows)
        if len(rows) < 1000:
            return total
        offset += 1000


def decide(spent: float, budget: float, slot: str, now: datetime) -> tuple[bool, str]:
    if spent + RUN_USD > budget:
        return False, f"budget: {spent:.2f} of {budget:.2f} USD spent this month"
    if slot == "eve":
        days = calendar.monthrange(now.year, now.month)[1]
        pace = budget * now.day / days  # even spend that ends the month at the budget
        if spent + RUN_USD > pace:
            return False, f"bonus slot: {spent:.2f} spent, pace allows {pace:.2f} by end of today"
    return True, f"ok: {spent:.2f} of {budget:.2f} USD spent this month"


def check(slot: str) -> int:
    sb, now = client(), datetime.now(timezone.utc)
    ok, why = decide(month_spend(sb, now), float(setting(sb, "monthly_budget_usd", 100)), slot, now)
    if setting(sb, "lab_paused", False) is True:
        ok, why = False, "lab_paused is true"
    print(why)
    if not ok and os.environ.get("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a") as f:
            f.write("SKIP_CHANNEL=1\n")
    return 0


def log_costs(channel: str, path: Path, content_id: str | None) -> int:
    if not path.exists():
        print(f"no costs file at {path}")
        return 0
    rows = json.loads(path.read_text())
    now = datetime.now(timezone.utc).isoformat()
    out = [{"at": now, "step": f"lab_{r.get('step', '?')}", "channel": channel, "content_id": content_id,
            "model": f"{r.get('provider', '')}/{r.get('model', '')}" if r.get("provider") == "lunaroute" else r.get("model"),
            "input_tokens": int(r.get("in") or 0), "cache_read_tokens": 0, "output_tokens": int(r.get("out") or 0),
            "usd": float(r.get("usd") or 0)} for r in rows]
    if out:
        client().table("costs").insert(out).execute()
    print(f"logged {len(out)} calls, {sum(r['usd'] for r in out):.4f} USD")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--slot", choices=["am", "pm", "eve"], required=True)
    lg = sub.add_parser("log")
    lg.add_argument("--channel", required=True)
    lg.add_argument("--costs", type=Path, required=True)
    lg.add_argument("--content-id")
    a = ap.parse_args()
    return check(a.slot) if a.cmd == "check" else log_costs(a.channel, a.costs, a.content_id)


if __name__ == "__main__":
    sys.exit(main())
