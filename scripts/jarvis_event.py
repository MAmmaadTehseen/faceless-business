"""Owner alerts for Jarvis: only when a human is needed. Reports (hourly, 10:00/22:00, weekly,
monthly) are built by Jarvis itself from the dashboard; this script only raises problems.

    python scripts/jarvis_event.py check            # run every check below, alert on problems
    python scripts/jarvis_event.py alert --key K --text "..." [--channel C] [--url U]
    python scripts/jarvis_event.py test             # one real test alert
    python scripts/jarvis_event.py comments-report [--force]   # weekly comments report (Sundays from 12:00 UTC)

Checks (each alert once, then a reminder every REMIND_DAYS while it stays broken):
  - a login/token check (settings.integration_health) that WAS working turns red, or says it expires;
    channels that were never connected are setup work, not alerts
  - a channel that posted on YouTube in the last 14 days but nothing in the last 48 hours
  - today's daily-Shorts spend above today's share, or the month's spend at 90% of the budget
  - Shorts uploaded unlisted waiting for owner review (setting review_ok_<channel> not true)
Upload failures already reach Jarvis from the publisher (pipeline/publish/jarvis.py).
Needs JARVIS_WEBHOOK_URL/SECRET and the Supabase env; missing webhook config prints and exits 0.
"""
from __future__ import annotations

import argparse
import calendar
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.publish import jarvis  # noqa: E402

REMIND_DAYS = 3
STATE_KEY = "jarvis_alert_state"
DASH = "https://faceless.ammaad.online"
PARTS = ("youtube", "instagram", "facebook")
PART_NAMES = {"youtube": "YouTube", "instagram": "Instagram", "facebook": "Facebook"}


def name(key: str) -> str:
    try:
        import json
        return json.loads((Path(__file__).resolve().parents[1] / "channels" / key / "channel.json").read_text())["name"]
    except Exception:
        return key


def _period(now: datetime) -> str:
    """Same value for REMIND_DAYS days, so one key = one alert per reminder period."""
    return str(now.toordinal() // REMIND_DAYS)


def health_problems(report: dict | None, state: dict) -> list[dict]:
    """Broken checks that used to work (or expire soon). Updates state['seen'] in place."""
    if not report:
        return []
    seen = state.setdefault("seen", {})
    worked = state.setdefault("worked", {})
    found = []
    items = [(n, None, n, r) for n, r in (report.get("global") or {}).items()]
    for key, ch in (report.get("channels") or {}).items():
        for part in PARTS:
            if ch.get(part):
                items.append((f"{key}/{part}", key, f"{ch.get('name', key)} {PART_NAMES[part]}", ch[part]))
    for path, channel, label, r in items:
        status, detail = r.get("status"), r.get("detail", "")
        seen[path] = status
        if status == "green":
            worked[path] = True
        expiring = status == "amber" and "expires" in detail.lower()
        if (status == "red" and worked.get(path)) or expiring:
            fix = f" Fix: {r['fix']}" if r.get("fix") else ""
            found.append({"key": f"health-{path}", "channel": channel, "url": f"{DASH}/accounts",
                          "text": f"{label}: {detail}{fix}"})
    return found


def active_channels() -> set[str] | None:
    """The daily-Shorts matrix is the list of channels that should post every day."""
    import re
    try:
        text = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "daily-shorts.yml").read_text()
    except OSError:
        return None
    found = set(re.findall(r"-\s*\{\s*channel:\s*([a-z0-9]+)\s*,", text))
    return found or None


def silent_channels(pubs: list[dict], now: datetime, active: set[str] | None = None) -> list[dict]:
    """Active channels with a live YouTube upload in the last 14 days but none in the last 48 hours
    (a channel never connected yet is setup work, not an alert)."""
    last: dict[str, datetime] = {}
    for p in pubs:
        at = p.get("published_at")
        if p.get("platform") != "youtube" or p.get("status") != "live" or not at:
            continue
        when = datetime.fromisoformat(str(at).replace("Z", "+00:00"))
        ch = str(p.get("content_id", "")).split("-")[0]
        if ch and (ch not in last or when > last[ch]):
            last[ch] = when
    out = []
    for ch, when in sorted(last.items()):
        if active is not None and ch not in active:
            continue
        hours = (now - when).total_seconds() / 3600
        if hours > 48:
            out.append({"key": f"silent-{ch}", "channel": ch, "url": f"{DASH}/content",
                        "text": f"{name(ch)}: nothing posted on YouTube for {hours / 24:.0f} days (last {when:%d %b %H:%M} UTC)."})
    return out


def budget_problems(today_lab: float, shorts_budget: float, month_all: float, month_budget: float,
                    now: datetime) -> list[dict]:
    out = []
    share = shorts_budget / calendar.monthrange(now.year, now.month)[1]
    if today_lab > share:
        out.append({"key": f"budget-day-{now:%Y-%m-%d}", "url": f"{DASH}/automation",
                    "text": f"Daily Shorts spent ${today_lab:.2f} today, over today's ${share:.2f} share."})
    if month_budget and month_all >= 0.9 * month_budget:
        out.append({"key": f"budget-month-{now:%Y-%m}", "url": f"{DASH}/automation",
                    "text": f"Spend this month is ${month_all:.2f} of the ${month_budget:.2f} budget."})
    return out


def review_waiting(pubs: list[dict], review_ok: dict[str, bool]) -> list[dict]:
    waiting: dict[str, int] = {}
    for p in pubs:
        ch = str(p.get("content_id", "")).split("-")[0]
        if (p.get("platform") == "youtube" and p.get("status") == "live" and p.get("privacy") == "unlisted"
                and not review_ok.get(ch)):
            waiting[ch] = waiting.get(ch, 0) + 1
    return [{"key": f"review-{ch}", "channel": ch, "url": f"{DASH}/content",
             "text": f"{name(ch)}: {n} Short{'s' if n != 1 else ''} uploaded unlisted, waiting for your review "
                     f"(set review_ok_{ch} to true to go public)."} for ch, n in sorted(waiting.items())]


def _spend(db, since: datetime, lab_only: bool) -> float:
    rows = db.select("costs", gte={"at": since.isoformat()})
    return sum(float(r.get("usd") or 0) for r in rows if not lab_only or str(r.get("step", "")).startswith("lab_"))


def collect(db, now: datetime, state: dict) -> list[dict]:
    problems = health_problems(db.setting("integration_health", None), state)
    pubs = db.select("publications", match={"platform": "youtube"}, gte={"published_at": (now - timedelta(days=14)).isoformat()})
    problems += silent_channels(pubs, now, active_channels())
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    problems += budget_problems(_spend(db, day, True), float(db.setting("shorts_budget_usd", 90)),
                                _spend(db, day.replace(day=1), False), float(db.setting("monthly_budget_usd", 100)), now)
    channels = {str(p.get("content_id", "")).split("-")[0] for p in pubs}
    problems += review_waiting(pubs, {ch: db.setting(f"review_ok_{ch}", False) is True for ch in channels})
    return problems


def _channel_of(content_id: str) -> str:
    return str(content_id or "").split("-")[0]


def held(c: dict, channel: str) -> bool:
    return c.get("reply_status") == "drafted" and (bool(c.get("flagged")) or channel == "islamheritage")


def interesting(comments: list[dict], n: int = 3) -> list[dict]:
    """No model call: real sentences from viewers, questions first, then the longer ones."""
    pool = [c for c in comments if 20 <= len((c.get("text") or "").strip()) <= 280 and not c.get("flagged")]
    pool.sort(key=lambda c: ("?" in c["text"], len(c["text"])), reverse=True)
    return pool[:n]


def comments_report(comments: list[dict], channel_of_pub: dict, ideas: list[tuple[str, str]],
                    engage_usd: float, engage_budget: float) -> str:
    rows: dict[tuple[str, str], dict] = {}
    held_total = 0
    for c in comments:
        ch = channel_of_pub.get(c.get("publication_id"), "?")
        r = rows.setdefault((ch, c.get("platform", "?")), {"n": 0, "sent": 0, "held": 0})
        r["n"] += 1
        r["sent"] += c.get("reply_status") == "sent"
        if held(c, ch):
            r["held"] += 1
            held_total += 1
    lines = [f"Comments this week: {len(comments)}"]
    for (ch, platform), r in sorted(rows.items()):
        lines.append(f"• {name(ch)} {PART_NAMES.get(platform, platform)}: {r['n']} in, {r['sent']} answered"
                     + (f", {r['held']} held for you" if r["held"] else ""))
    best = interesting(comments)
    if best:
        lines += ["", "Worth a look:"]
        for c in best:
            ch = channel_of_pub.get(c.get("publication_id"), "?")
            text = " ".join(c["text"].split())
            lines.append(f"• {name(ch)}: \"{text[:160]}{'…' if len(text) > 160 else ''}\"")
    lines += ["", f"New video ideas from comments: {len(ideas)}"]
    lines += [f"• {name(ch)}: {topic[:100]}" for ch, topic in ideas[:5]]
    lines += ["", f"Reply cost this month: ${engage_usd:.2f} of ${engage_budget:.2f}",
              f"{held_total} repl{'y' if held_total == 1 else 'ies'} waiting in Held"]
    return "\n".join(lines)


def collect_comments_report(db, now: datetime) -> str:
    since = now - timedelta(days=7)
    comments = [c for c in db.select("comments", gte={"fetched_at": since.isoformat()})
                if str(c.get("posted_at") or c.get("fetched_at") or "") >= since.isoformat()[:19]]
    pub_ids = sorted({c["publication_id"] for c in comments if c.get("publication_id")})
    pubs = db.select("publications", in_={"id": pub_ids}) if pub_ids else []
    channel_of_pub = {p["id"]: _channel_of(p.get("content_id")) for p in pubs}
    ideas: list[tuple[str, str]] = []
    for ch in sorted(p.name for p in (Path(__file__).resolve().parents[1] / "channels").iterdir() if p.is_dir()):
        for item in db.setting(f"topic_suggestions_{ch}", None) or []:
            if item.get("status") == "new" and str(item.get("at", "")) >= since.isoformat()[:19]:
                ideas.append((ch, item.get("topic", "")))
    for row in db.select("topic_queue", match={"added_by": "comment"}, gte={"created_at": since.isoformat()}):
        ideas.append((row.get("channel", "?"), row.get("topic", "")))
    month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    engage = sum(float(r.get("usd") or 0) for r in db.select("costs", match={"step": "engage"}, gte={"at": month.isoformat()}))
    return comments_report(comments, channel_of_pub, ideas, engage, float(db.setting("engage_budget_usd", 10)))


def send_all(problems: list[dict], now: datetime, send=jarvis.alert) -> int:
    sent = 0
    for p in problems:
        status = send(f"{p['key']}-{_period(now)}", p["text"], channel=p.get("channel"), url=p.get("url"))
        print(f"{p['key']}: {status}")
        sent += status == 202
    return sent


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("test")
    cr = sub.add_parser("comments-report")
    cr.add_argument("--force", action="store_true", help="send now, not only on Sundays")
    al = sub.add_parser("alert")
    al.add_argument("--key", required=True)
    al.add_argument("--text", required=True)
    al.add_argument("--channel")
    al.add_argument("--url")
    a = ap.parse_args(argv)
    now = datetime.now(timezone.utc)
    if a.cmd == "test":
        status = jarvis.alert(f"test-{now:%Y%m%d%H%M%S}", "Test alert from the Faceless business. Nothing to do.", url=DASH)
        print(f"test alert: {status}")
        return 0 if status == 202 else 1
    if a.cmd == "alert":
        print(f"alert: {jarvis.alert(a.key, a.text, a.channel, a.url)}")
        return 0
    from pipeline.db import DB
    db = DB()
    if a.cmd == "comments-report":
        if not a.force and (now.weekday() != 6 or now.hour < 12):
            print("comments report: only on Sundays from 12:00 UTC")
            return 0
        year, week, _ = now.isocalendar()
        key = f"comments-week-{year}-W{week:02d}" + (f"-{now:%H%M%S}" if a.force else "")
        print(f"comments report: {jarvis.report(key, 'Faceless comments · this week', collect_comments_report(db, now))}")
        return 0
    state = db.setting(STATE_KEY, None) or {}
    problems = collect(db, now, state)
    print(f"{len(problems)} problem(s)")
    send_all(problems, now)
    db.set_setting(STATE_KEY, state)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
