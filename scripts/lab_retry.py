"""Self-improving free retries for the daily lab Shorts.

Owner 2026-12-13: learn from every failed Short and retry it. Owner 2026-12-14: a channel that has posted nothing that
day keeps retrying on the free models, up to 5 retries a day; retries 1-3 need judge >= 75, retries 4 and 5 need >= 70.

  python scripts/lab_retry.py fail  --channel KEY --style explain|chant --result R.json --run RUN_ID [--no-queue]
      after a slot that did not pass the quality checks: learn its reasons (setting lab_lessons_<key>, read by
      lab/kit/lessons.py and added to that channel's prompts) and queue the channel (setting lab_retry_queue).
  python scripts/lab_retry.py next [--backfill]        -> writes channel/style/topic/retry_id to $GITHUB_OUTPUT
      the queued channel with the fewest retries today, then the oldest failure; nothing while another retry is in
      flight. --backfill (after a slot for all channels) also queues explain channels with no Short today and no
      recorded failure (skipped by the budget, a crash, an empty API balance).
  python scripts/lab_retry.py start --id ID            -> exit 0 if this run may do it; writes LAB_PASS_SCORE to $GITHUB_ENV
  python scripts/lab_retry.py done  --id ID [--passed] -> passed: removed; failed: queued again until 5 retries are used

Rules: only blocking-free Shorts that pass every automatic check and both fact checkers can post, whatever the pass mark.
The Sonnet fact check and the Opus final judge stay on Claude for retries (scripts/lab_hold.py PAID_GATES); a retry is
handed out only while today's share has room for them (lab_budget.gate_ok, after the Ten Tongues reserve).
Every retry is counted when it is handed out, so a crashing run can never loop. Entries expire after 48 h. A channel that
has a public lab Short today (UTC) leaves the queue. Kill switches: lab_paused, or lab_free_retries_enabled = false.
LAB_RETRY_TEST=1 (dry runs) uses separate settings and ignores what was posted today. Stdlib + supabase only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lab_budget import client, day_spend, gate_ok, setting  # noqa: E402

TEST = os.environ.get("LAB_RETRY_TEST") == "1"
_P = "test_" if TEST else ""
QUEUE = _P + "lab_retry_queue"
ATTEMPTS = _P + "lab_retry_attempts"     # [{channel, id, at}], one row per retry handed out
LOG = _P + "lab_retry_log"
MAX_RETRIES = 5                          # per channel and UTC day
PASS_FROM = {4: 70, 5: 70}               # owner 2026-12-14; every other run keeps 75
EXPLAIN = ("escapevelocity", "worldinnumbers", "howitworksdrawn", "hiddenpowers", "whereitallbegan", "islamheritage")
MAX_QUEUE = 20
EXPIRE = timedelta(hours=48)
STALE_RUNNING = timedelta(hours=3)
MAX_LESSONS = 25
NOT_QUALITY = ("credit balance", "BudgetExceeded", "rate_limit", "overloaded", "HTTP 5", "Timeout", "timed out")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _save(sb, key: str, value) -> None:
    sb.table("settings").upsert({"key": key, "value": value}, on_conflict="key").execute()


def reasons(r: dict) -> list[str]:
    """Short, reusable failure reasons from a result.json (no model call)."""
    out: list[str] = []
    judge = r.get("judge") or {}
    for b in judge.get("blocking") or []:
        out.append(f"The final judge blocked: {str(b)[:180]}")
    if judge and judge.get("score") is not None and judge["score"] < int(r.get("pass_score") or 75) and not judge.get("blocking") and judge.get("notes"):
        out.append(f"The final judge scored too low: {str(judge.get('notes', ''))[:160]}")
    for k, v in (r.get("checks_failed") or {}).items():
        out.append(f"Automatic check '{k}' failed ({str(v)[:80]})")
    texts = [str(x.get("why", x)) if isinstance(x, dict) else str(x) for x in r.get("rejected") or []]
    if r.get("error"):
        texts.append(str(r["error"]))
    for t in texts:
        lists = re.findall(r"invalid after one repair: \[(.*?)\]", t)
        for body in lists:
            for item in re.findall(r"'([^']{8,})'|\"([^\"]{8,})\"", body):
                out.append(next(x for x in item if x)[:200])
        if "fact doubts remain" in t or "translation doubts remain" in t:
            out.append("A fact checker doubted a fact: use only plain, settled facts stated exactly as the source says, "
                       "no 'largest/first/most' claims without a dated source")
        if "hit max_tokens" in t:
            out.append("An answer ran out of space: keep every answer short and exactly in the requested format")
    seen, uniq = set(), []
    for x in out:
        k = _norm(x)
        if k not in seen:
            seen.add(k)
            uniq.append(x)
    return uniq[:8]


def _norm(s: str) -> str:
    return re.sub(r"\d+", "#", s.lower()).strip()


def is_quality_failure(r: dict) -> bool:
    if r.get("pass"):
        return False
    blob = json.dumps(r, ensure_ascii=False)[:20000]
    return not any(x in blob for x in NOT_QUALITY)


def learn(sb, channel: str, new: list[str]) -> list[dict]:
    items = setting(sb, f"lab_lessons_{channel}", []) or []
    now = _now().isoformat()
    for text in new:
        k = _norm(text)
        hit = next((i for i in items if _norm(i.get("text", "")) == k), None)
        if hit:
            hit.update(count=int(hit.get("count") or 1) + 1, last=now, text=text)
        else:
            items.append({"text": text, "count": 1, "last": now})
    items.sort(key=lambda i: (int(i.get("count") or 1), str(i.get("last"))), reverse=True)
    items = items[:MAX_LESSONS]
    _save(sb, f"lab_lessons_{channel}", items)
    return items


def _clean(q: list[dict]) -> list[dict]:
    now, out = _now(), []
    for e in q:
        at = datetime.fromisoformat(e["at"])
        if now - at > EXPIRE:
            continue
        if e.get("state") in ("running", "dispatched") and now - datetime.fromisoformat(e.get("started", e["at"])) > STALE_RUNNING:
            e["state"] = "queued"
        out.append(e)
    return out[-MAX_QUEUE:]


def cmd_fail(a) -> int:
    if not a.result.exists():
        print("no result.json: a crash, nothing learned or queued")
        return 0
    r = json.loads(a.result.read_text())
    if not is_quality_failure(r):
        print("not a quality failure (passed, or an API/infra problem): nothing queued")
        return 0
    sb = client()
    why = reasons(r)
    if why:
        learn(sb, a.channel, why)
        print(f"learned for {a.channel}: {json.dumps(why, ensure_ascii=False)[:600]}")
    if a.no_queue:
        return 0
    q = _clean(setting(sb, QUEUE, []) or [])
    # the topic passed its fact checks and failed later (render/judge): retry the same topic; else pick a fresh one
    topic = r.get("topic") if a.style == "explain" and r.get("judge") else ""
    q = [e for e in q if e["channel"] != a.channel or e.get("state") == "running"]   # one entry per channel: the newest failure
    q.append({"id": f"{a.channel}-{a.run}", "channel": a.channel, "style": a.style, "topic": topic or "",
              "at": _now().isoformat(), "run": a.run, "state": "queued", "why": why[:3]})
    _save(sb, QUEUE, q[-MAX_QUEUE:])
    print(f"queued retry {a.channel}-{a.run} (topic: {topic or 'fresh pick'})")
    return 0


def _day_start() -> datetime:
    return _now().replace(hour=0, minute=0, second=0, microsecond=0)


def posted_today(sb) -> set[str]:
    """Channels with a public lab Short on YouTube since 00:00 UTC."""
    if TEST:
        return set()
    rows = (sb.table("publications").select("content_id").eq("platform", "youtube").eq("status", "live")
            .gte("published_at", _day_start().isoformat()).like("content_id", "%-lab-%").execute().data)
    return {str(r["content_id"]).split("-")[0] for r in rows}


def tries_today(sb) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in setting(sb, ATTEMPTS, []) or []:
        if datetime.fromisoformat(r["at"]) >= _day_start():
            out[r["channel"]] = out.get(r["channel"], 0) + 1
    return out


def cmd_next(a) -> int:
    sb = client()
    if setting(sb, "lab_paused", False) is True or setting(sb, "lab_free_retries_enabled", True) is False:
        print("retries are off (lab_paused or lab_free_retries_enabled)")
        return 0
    q, posted, tries = _clean(setting(sb, QUEUE, []) or []), posted_today(sb), tries_today(sb)
    q = [e for e in q if e["channel"] not in posted or e.get("state") == "running"]
    if a.backfill:
        for ch in EXPLAIN:
            if ch not in posted and not any(e["channel"] == ch for e in q) and tries.get(ch, 0) < MAX_RETRIES:
                q.append({"id": f"{ch}-day-{_now():%Y%m%d}", "channel": ch, "style": "explain", "topic": "",
                          "at": _now().isoformat(), "run": "", "state": "queued", "why": ["nothing posted today"]})
    flying = next((e for e in q if e.get("state") in ("running", "dispatched")), None)
    ready = [e for e in q if e.get("state") == "queued" and tries.get(e["channel"], 0) < MAX_RETRIES]
    e = None if flying else min(ready, key=lambda e: (tries.get(e["channel"], 0), e["at"]), default=None)
    if not e:
        _save(sb, QUEUE, q)
        print(f"retry {flying['id']} is in flight" if flying else f"nothing to retry ({len(q)} in queue, tries today {tries})")
        return 0
    if not TEST:   # the retry's Claude checks are paid from today's share; wait for the next day when it is used up
        ok, why = gate_ok(sb, day_spend(sb, _now()), float(setting(sb, "shorts_budget_usd", 90)), _now())
        if not ok:
            _save(sb, QUEUE, q)
            print(f"retry {e['id']} waits: {why}")
            return 0
    n = tries.get(e["channel"], 0) + 1
    e.update(state="dispatched", started=_now().isoformat(), n=n)
    _save(sb, QUEUE, q)
    log = (setting(sb, ATTEMPTS, []) or []) + [{"channel": e["channel"], "id": e["id"], "n": n, "at": _now().isoformat()}]
    _save(sb, ATTEMPTS, log[-300:])
    print(f"retry {n} of {MAX_RETRIES} today: {e['id']} (topic {e['topic'] or 'fresh'}), {len(q)} in queue")
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
        f.write(f"retry_id={e['id']}\nchannel={e['channel']}\nstyle={e['style']}\ntopic={e['topic']}\n")
    return 0


def cmd_start(a) -> int:
    sb = client()
    q = _clean(setting(sb, QUEUE, []) or [])
    e = next((e for e in q if e["id"] == a.id), None)
    if not e or e.get("state") not in ("queued", "dispatched"):
        print(f"retry {a.id} is not waiting (already running, done or expired): skipping")
        _save(sb, QUEUE, q)
        return 3
    if e["channel"] in posted_today(sb):
        print(f"{e['channel']} already has a Short today: retry dropped")
        _save(sb, QUEUE, [x for x in q if x["id"] != a.id])
        return 3
    n = int(e.get("n") or 1)
    mark = PASS_FROM.get(n, 75)
    e.update(state="running", started=_now().isoformat())
    _save(sb, QUEUE, q)
    print(f"::notice::{e['channel']}: free retry {n} of {MAX_RETRIES} today, judge pass mark {mark}")
    if os.environ.get("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a") as f:
            f.write(f"LAB_PASS_SCORE={mark}\n")
    return 0


def cmd_done(a) -> int:
    sb = client()
    q = setting(sb, QUEUE, []) or []
    e = next((e for e in q if e["id"] == a.id), None)
    n = int((e or {}).get("n") or 0)
    again = bool(e) and not a.passed and n < MAX_RETRIES
    if again:
        # the first retry repeats the failed topic; after that a fresh topic has the better chance
        e.update(state="queued", topic="")
    else:
        q = [x for x in q if x["id"] != a.id]
    _save(sb, QUEUE, q)
    log = (setting(sb, LOG, []) or []) + [{"id": a.id, "n": n, "passed": a.passed, "at": _now().isoformat()}]
    _save(sb, LOG, log[-200:])
    print(f"retry {a.id} done ({'passed' if a.passed else 'failed, queued again' if again else 'failed, no retries left today'})")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fail")
    f.add_argument("--channel", required=True)
    f.add_argument("--style", required=True)
    f.add_argument("--result", type=Path, required=True)
    f.add_argument("--run", required=True)
    f.add_argument("--no-queue", action="store_true", help="learn only (a failed retry is not queued again)")
    n = sub.add_parser("next")
    n.add_argument("--backfill", action="store_true", help="also queue explain channels with no Short today")
    s = sub.add_parser("start")
    s.add_argument("--id", required=True)
    d = sub.add_parser("done")
    d.add_argument("--id", required=True)
    d.add_argument("--passed", action="store_true")
    a = ap.parse_args()
    return {"fail": cmd_fail, "next": cmd_next, "start": cmd_start, "done": cmd_done}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
