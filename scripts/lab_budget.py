"""Budget for the daily lab Shorts (stdlib + supabase only, so it runs before the heavy installs).

  python scripts/lab_budget.py check --slot am|pm|eve      # appends SKIP_CHANNEL=1 to $GITHUB_ENV when not allowed
  python scripts/lab_budget.py log --channel KEY --costs out/.../costs.json [--content-id ID]

Every model call of a daily Short (failed runs too) goes into the `costs` table with a `lab_` step.
Owner rule 2026-12-04: the Shorts budget (setting shorts_budget_usd, default 90 USD a month; comment
replies and development are separate) is split evenly per day, decided up front: each UTC day may
spend shorts_budget_usd / days-in-month, so nothing can front-load the month. Every slot (am, pm,
eve) runs only while today's spend + one average run stays inside today's share.
"""
from __future__ import annotations

import argparse
import calendar
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

# Growth sprint 1 (2026-12-06): per-channel daily caps + a Ten Tongues reserve. Explain Shorts cost
# ~0.35 USD per posted Short and reach ~150 views; Ten Tongues costs ~0.05 and breaks out to ~1.5K,
# but the 07:30 explain round was using ~95% of the day's share, so later Ten Tongues slots skipped.
# Override per channel with setting lab_channel_daily_max ({"tentongues": 8, ...}) and the reserve
# with lab_tt_reserve_usd. A channel's "runs today" = distinct content ids it spent money on today.
DEFAULT_DAILY_MAX = {"tentongues": 8}
DEFAULT_EXPLAIN_MAX = 1
TT_RUN_USD = 0.08
GATE_USD = 0.10  # a free retry's Claude gates (Sonnet verify ~0.011 x2-3 + Opus judge ~0.032 x1-2, measured Dec 2026)
# Owner 2026-12-16: AI Shift and the two cartoons run last (12:10/16:10/20:10 UTC) and found the day's share spent by
# earlier rounds and their retries. Until each has posted today, NEW_RUN_USD per channel is held back from every
# other run (setting lab_new_reserve_usd overrides the per-channel amount).
NEW_CHANNELS = ("aishift", "leomia", "pets")
NEW_RUN_USD = 0.30
RUN_USD = 0.20  # measured average Short incl. repairs (explain ~0.16, Ten Tongues ~0.10), 2026-12-04 (each run is still hard-capped by its own --max-usd 0.60)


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


def day_spend(sb, now) -> float:
    start = now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
    total, offset = 0.0, 0
    while True:
        rows = (sb.table("costs").select("usd,step").gte("at", start).like("step", "lab\\_%")
                .range(offset, offset + 999).execute().data)
        # Stock fills (lab_stock_*) are paid from the month's unspent money (stock_ok), not today's share: counting
        # them here let the 03:00 fill starve the day's live rounds (16 Dec: Hidden Powers never got a try).
        total += sum(float(r.get("usd") or 0) for r in rows if not str(r.get("step") or "").startswith("lab_stock_"))
        if len(rows) < 1000:
            return total
        offset += 1000


def channel_runs_today(sb, channel: str, now) -> int:
    """Distinct Short runs (posted or failed) of this channel today. Blog articles (lab_article*, pipeline/lab_articles.py)
    are not Shorts: counted, one written just after 00:00 UTC used up the channel's only Short of the day (2026-12-11, -14).
    Free retries log as labfree_* ($0) and lab_gate_* (their paid Claude checks, counted in the day's spend) and are
    capped by scripts/lab_retry.py instead."""
    start = now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
    rows = (sb.table("costs").select("content_id,at,step").gte("at", start).eq("channel", channel)
            .like("step", "lab\\_%").limit(5000).execute().data)
    rows = [r for r in rows if not str(r.get("step") or "").startswith(("lab_article", "lab_gate_", "lab_stock_"))]
    # Costs of one run are logged in one insert with one timestamp; count distinct timestamps (minute).
    return len({str(r.get("at"))[:16] for r in rows})


def posted_today(sb, channel: str, now) -> bool:
    """This channel already has a lab Short on YouTube (or uploading) with today's UTC date in its id."""
    rows = (sb.table("publications").select("content_id,status").eq("platform", "youtube")
            .like("content_id", f"{channel}-{now:%Y-%m-%d}-lab-%").execute().data)
    return any(r.get("status") != "failed" for r in rows)


def new_reserve(sb, now, channel: str | None = None) -> float:
    """Money held back for the new channels that have not posted today (never for the channel asking)."""
    per = float(setting(sb, "lab_new_reserve_usd", NEW_RUN_USD))
    return per * sum(1 for c in NEW_CHANNELS if c != channel and not posted_today(sb, c, now))


def gate_ok(sb, spent: float, budget: float, now: datetime) -> tuple[bool, str]:
    """Room in today's share for one free retry's Claude gates, keeping the Ten Tongues and new-channel reserves."""
    room = daily_share(budget, now) - float(setting(sb, "lab_tt_reserve_usd", 0.6)) - new_reserve(sb, now) - spent
    if room < GATE_USD:
        return False, f"no room for the Claude checks ({spent:.2f} spent, {room:.2f} left after the Ten Tongues reserve)"
    return True, f"Claude checks fit ({spent:.2f} spent, {room:.2f} left)"


def month_spend(sb, now) -> float:
    """lab_* spend this UTC month so far, today included."""
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()
    total, offset = 0.0, 0
    while True:
        rows = (sb.table("costs").select("usd").gte("at", start).like("step", "lab\\_%")
                .range(offset, offset + 999).execute().data)
        total += sum(float(r.get("usd") or 0) for r in rows)
        if len(rows) < 1000:
            return total
        offset += 1000


def stock_ok(month_spent: float, budget: float, now: datetime, reserve: float) -> tuple[bool, str]:
    """A stock fill (scripts/lab_stock.py) spends only money the month left unspent: after its Claude gates the
    month must stay inside its even pace up to and including today, minus the Ten Tongues reserve. Today's normal
    runs are already in month_spent, so they always come first; the monthly budget is never exceeded."""
    pace = daily_share(budget, now) * now.day
    room = pace - reserve - month_spent
    if room < GATE_USD:
        return False, f"stock fill: no unspent money this month ({month_spent:.2f} of {pace:.2f} pace, {room:.2f} left)"
    return True, f"stock fill: uses unspent money ({month_spent:.2f} of {pace:.2f} pace, {room:.2f} left)"


def daily_share(budget: float, now: datetime) -> float:
    return budget / calendar.monthrange(now.year, now.month)[1]


def decide(spent_today: float, budget: float, slot: str, now: datetime, run_usd: float = RUN_USD) -> tuple[bool, str]:
    share = daily_share(budget, now)
    if spent_today + run_usd > share:
        return False, f"{slot}: today's share used ({spent_today:.2f} of {share:.2f} USD)"
    return True, f"{slot}: ok ({spent_today:.2f} of today's {share:.2f} USD)"


def _now() -> datetime:   # one clock for check(), so tests can pin the day
    return datetime.now(timezone.utc)


def check(slot: str, ignore_budget: bool = False, channel: str | None = None, hold: bool = False, retry: bool = False,
          until_posted: bool = False, free: bool = False, stock: bool = False) -> int:
    sb, now = client(), _now()
    spent, budget = day_spend(sb, now), float(setting(sb, "shorts_budget_usd", 90))
    ok, why = decide(spent, budget, slot, now, TT_RUN_USD if channel == "tentongues" else RUN_USD)
    if hold:   # hold mode (scripts/lab_hold.py): every step runs on free LunaRoute, so the USD share cannot be spent
        ok, why = True, f"{slot}: hold mode, no Claude spend (USD share not checked)"
    if free:   # free retry (scripts/lab_retry.py): LunaRoute except the two Claude gates; no channel cap (lab_retry caps it)
        ok, why = gate_ok(sb, spent, budget, now)
        why = f"{slot}: free retry, {why}"
    if stock:  # stock fill: free writing + Claude gates, paid only from the month's unspent money (stock_ok)
        ok, why = stock_ok(month_spend(sb, now), budget, now, float(setting(sb, "lab_tt_reserve_usd", 0.6)))
    if ok and channel and not free and not stock:
        caps = {**DEFAULT_DAILY_MAX, **(setting(sb, "lab_channel_daily_max", {}) or {})}
        cap = int(caps.get(channel, DEFAULT_EXPLAIN_MAX)) + (1 if retry else 0)   # a retry of a failed Short (scripts/lab_retry.py) gets one extra run
        runs = channel_runs_today(sb, channel, now)
        if until_posted:   # one Short a day; a later slot runs only while today has none (at most 3 runs a day)
            cap = 3
            if posted_today(sb, channel, now):
                ok, why, cap = False, f"{slot}: {channel} already posted today", runs + 1
        if runs >= cap:
            ok, why = False, f"{slot}: {channel} already ran {runs} of its {cap} Shorts today"
        elif channel != "tentongues" and channel not in NEW_CHANNELS and not hold:   # the reserves exist for these, so they never block them
            reserve = float(setting(sb, "lab_tt_reserve_usd", 0.6))
            held = new_reserve(sb, now, channel)
            if spent + RUN_USD > daily_share(budget, now) - reserve - held:
                ok, why = False, (f"{slot}: rest of today's share is reserved for Ten Tongues"
                                  f"{' and the new channels' if held else ''} ({spent:.2f} spent)")
    if ignore_budget and not ok:
        ok, why = True, f"owner retry, budget check skipped ({why})"
    if setting(sb, "lab_paused", False) is True:
        ok, why = False, "lab_paused is true"
    print(why)
    if not ok and os.environ.get("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a") as f:
            f.write("SKIP_CHANNEL=1\n")
    return 0


def log_costs(channel: str, path: Path, content_id: str | None, dev: bool = False, free: bool = False,
              stock: bool = False) -> int:
    if not path.exists():
        print(f"no costs file at {path}")
        return 0
    rows = json.loads(path.read_text())
    now = datetime.now(timezone.utc).isoformat()
    # Owner-requested test runs (ignore_budget) are development spend: step "devlab_*" so the
    # daily Shorts share (which counts "lab_*" only) is never used up by tests.
    prefix = "devlab_" if dev else "lab_"
    # A free retry must not count as the channel's Short of the day: its $0 calls are labfree_*, and its paid Claude
    # checks are lab_gate_* (still lab_*, so the day's spend counts them; channel_runs_today skips them).
    # A stock fill logs the same way, but its paid checks are lab_stock_* (month spend only, not today's share).
    def step(r: dict) -> str:
        if stock and not dev:
            return f"{'lab_stock_' if float(r.get('usd') or 0) else 'labfree_'}{r.get('step', '?')}"
        if free and not dev:
            return f"{'lab_gate_' if float(r.get('usd') or 0) else 'labfree_'}{r.get('step', '?')}"
        return f"{prefix}{r.get('step', '?')}"

    out = [{"at": now, "step": step(r), "channel": channel, "content_id": content_id,
            "model": f"{r.get('provider', '')}/{r.get('model', '')}" if r.get("provider") == "lunaroute" else r.get("model"),
            "input_tokens": int(r.get("in") or 0), "cache_read_tokens": 0, "output_tokens": int(r.get("out") or 0),
            "usd": float(r.get("usd") or 0)} for r in rows]
    if out:
        client().table("costs").insert(out).execute()
    print(f"logged {len(out)} calls, {sum(r['usd'] for r in out):.4f} USD")
    return 0


def log_skip(channel: str, result: Path, run_id: str | None) -> int:
    """Keep the last 300 skipped/failed slots with their reason (setting lab_skips) so recurring
    causes can be found and fixed later (owner request 2026-12-04)."""
    if not result.exists():
        reason = {"error": "no result.json (crashed before the engine started)"}
    else:
        r = json.loads(result.read_text())
        if r.get("pass"):
            return 0
        judge = r.get("judge") or {}
        reason = {k: v for k, v in {"error": str(r.get("error", ""))[:400], "score": judge.get("score"),
                  "blocking": (judge.get("blocking") or [])[:3], "rejected": [str(x)[:200] for x in (r.get("rejected") or [])][:3],
                  "checks_pass": r.get("checks_pass"), "topic": r.get("topic") or r.get("word")}.items() if v not in (None, "", [])}
    sb = client()
    rows = setting(sb, "lab_skips", []) or []
    rows = (rows + [{"at": datetime.now(timezone.utc).isoformat(), "channel": channel, "run": run_id, **reason}])[-300:]
    sb.table("settings").upsert({"key": "lab_skips", "value": rows}, on_conflict="key").execute()
    print(f"skip recorded for {channel}: {json.dumps(reason)[:300]}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--slot", choices=["am", "pm", "eve"], required=True)
    c.add_argument("--channel", help="apply per-channel daily caps and the Ten Tongues reserve")
    c.add_argument("--ignore-budget", action="store_true", help="owner-requested retry; lab_paused still applies")
    c.add_argument("--retry", action="store_true", help="retry of a failed Short: one run over the channel cap; the USD share still applies")
    c.add_argument("--until-posted", action="store_true", help="one Short a day: skip once today has one, else up to 3 runs")
    c.add_argument("--hold", action="store_true", help="hold mode: free models only; daily caps and lab_paused still apply")
    c.add_argument("--free", action="store_true", help="free retry: free models only, capped by lab_retry.py; lab_paused still applies")
    c.add_argument("--stock", action="store_true", help="stock fill: Claude gates paid only from the month's unspent money; lab_paused still applies")
    lg = sub.add_parser("log")
    lg.add_argument("--channel", required=True)
    lg.add_argument("--costs", type=Path, required=True)
    lg.add_argument("--content-id")
    lg.add_argument("--dev", action="store_true", help="development/test run: not counted in the daily Shorts share")
    lg.add_argument("--free", action="store_true", help="free retry: $0 calls are logged as labfree_*")
    lg.add_argument("--stock", action="store_true", help="stock fill: paid checks logged as lab_stock_* (month spend, not today's share)")
    sk = sub.add_parser("skip")
    sk.add_argument("--channel", required=True)
    sk.add_argument("--result", type=Path, required=True)
    sk.add_argument("--run")
    a = ap.parse_args()
    if a.cmd == "skip":
        return log_skip(a.channel, a.result, a.run)
    return (check(a.slot, a.ignore_budget, a.channel, a.hold, a.retry, until_posted=a.until_posted, free=a.free, stock=a.stock) if a.cmd == "check"
            else log_costs(a.channel, a.costs, a.content_id, a.dev, a.free, a.stock))


if __name__ == "__main__":
    sys.exit(main())
