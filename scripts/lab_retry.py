"""Self-improving retries for the daily lab Shorts (owner 2026-12-13: "if a short fails we self-improve and add a
retry of one failed video, whoever failed first").

  python scripts/lab_retry.py fail  --channel KEY --style explain|chant --result R.json --run RUN_ID
      after a slot that did not pass the quality checks: learn its reasons (setting lab_lessons_<key>, read by
      lab/kit/lessons.py and added to that channel's prompts) and queue ONE retry (setting lab_retry_queue).
  python scripts/lab_retry.py next                     -> writes channel/style/topic/retry_id to $GITHUB_OUTPUT
      the oldest queued failure (first failed = first retried); nothing when the queue is empty.
  python scripts/lab_retry.py start --id ID            -> exit 0 if this run may retry it (marks it running)
  python scripts/lab_retry.py done  --id ID [--passed] -> removes it (a retry is tried once; a failed retry
      still teaches its lessons through `fail --no-queue`).

Rules: a failure is queued once; only quality failures (checks/judge/fact checks), never crashes or an empty API
balance; entries expire after 48 h; at most 20 queued; a running entry older than 3 h goes back to queued.
Retries are normal runs: same checks, same judge >= 75, same daily USD share (lab_budget.py check --retry only
lifts the per-channel run cap by one). Stdlib + supabase only.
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
from lab_budget import client, setting  # noqa: E402

QUEUE = "lab_retry_queue"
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
    if judge and judge.get("score") is not None and judge["score"] < 75 and not judge.get("blocking") and judge.get("notes"):
        out.append(f"The final judge scored under 75: {str(judge.get('notes', ''))[:160]}")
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
        if e.get("state") == "running" and now - datetime.fromisoformat(e.get("started", e["at"])) > STALE_RUNNING:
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
    q.append({"id": f"{a.channel}-{a.run}", "channel": a.channel, "style": a.style, "topic": topic or "",
              "at": _now().isoformat(), "run": a.run, "state": "queued", "why": why[:3]})
    _save(sb, QUEUE, q[-MAX_QUEUE:])
    print(f"queued retry {a.channel}-{a.run} (topic: {topic or 'fresh pick'})")
    return 0


def cmd_next(a) -> int:
    sb = client()
    q = _clean(setting(sb, QUEUE, []) or [])
    _save(sb, QUEUE, q)
    e = next((e for e in sorted(q, key=lambda e: e["at"]) if e.get("state") == "queued"), None)
    if not e:
        print("retry queue empty")
        return 0
    print(f"next retry: {e['id']} ({e['channel']}, topic {e['topic'] or 'fresh'}), {len(q)} in queue")
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
        f.write(f"retry_id={e['id']}\nchannel={e['channel']}\nstyle={e['style']}\ntopic={e['topic']}\n")
    return 0


def cmd_start(a) -> int:
    sb = client()
    q = _clean(setting(sb, QUEUE, []) or [])
    e = next((e for e in q if e["id"] == a.id), None)
    if not e or e.get("state") != "queued":
        print(f"retry {a.id} is not queued (already running, done or expired): skipping")
        _save(sb, QUEUE, q)
        return 3
    e.update(state="running", started=_now().isoformat())
    _save(sb, QUEUE, q)
    print(f"retry {a.id} started")
    return 0


def cmd_done(a) -> int:
    sb = client()
    q = [e for e in (setting(sb, QUEUE, []) or []) if e["id"] != a.id]
    _save(sb, QUEUE, q)
    log = (setting(sb, "lab_retry_log", []) or []) + [{"id": a.id, "passed": a.passed, "at": _now().isoformat()}]
    _save(sb, "lab_retry_log", log[-200:])
    print(f"retry {a.id} done ({'passed' if a.passed else 'failed again; dropped'})")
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
    sub.add_parser("next")
    s = sub.add_parser("start")
    s.add_argument("--id", required=True)
    d = sub.add_parser("done")
    d.add_argument("--id", required=True)
    d.add_argument("--passed", action="store_true")
    a = ap.parse_args()
    return {"fail": cmd_fail, "next": cmd_next, "start": cmd_start, "done": cmd_done}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
