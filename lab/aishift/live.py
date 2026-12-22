"""lab/aishift/live.py: today's AI Shift Today Short, unattended.

  python lab/aishift/live.py --id <id> [--max-usd 0.60] [--tries 4] [--minutes 90]

Days alternate (owner 2026-12-23): on even date ordinals (UTC) the Short is the two-character explainer (daily.py
--explainer: a curious friend asks, a tech friend answers in numbered steps from an official help page); on odd ones it
is news. --format news|explainer (or env AISHIFT_FORMAT) overrides the day. An explainer day whose explainer tries all
fail spends its last try on news, so the channel still posts.

Runs daily.py on one official news item after another until a Short passes (fact checks and the final Claude judge at 75
or higher stay exactly as they are; only the number of tries grows). The writing steps run on free LunaRoute models, so
a new try costs only its checks; all tries together stay under --max-usd. Output: lab/out/explain-<id>/ and
lab/explain/<id>.json, as if a single daily.py run had made it. Nothing is published from here.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
FREE = {f"LAB_STEP_{s}": "lunaroute:glm-5.3" for s in ("FACTS", "REPAIR", "BEATS_FB", "TOPIC_FB", "ICON_FB", "PICTURE", "HOOK", "TITLE")}
FREE["LAB_NO_THINKING"] = "facts,repair,beats_fb,topic_fb,icon_fb,picture,hook,title"


def load(p: Path, default):
    return json.loads(p.read_text()) if p.exists() else default


def why(r: dict) -> str:
    """One line saying why a try did not pass. Run 49752024795 logged 'score 77, no blocking' and nothing else: the
    real cause was an automatic check (max_pause_<=0.6s = 0.8) that only result.json's checks_failed held."""
    if r.get("pass"):
        return "passed"
    out = []
    if r.get("error"):
        out.append(str(r["error"])[:200])
    if r.get("checks_failed"):
        out.append("automatic checks failed: " + ", ".join(f"{k}={v}" for k, v in r["checks_failed"].items()))
    j = r.get("judge") or {}
    if j.get("blocking"):
        out.append("judge blocking: " + " | ".join(str(b)[:120] for b in j["blocking"][:3]))
    if isinstance(j.get("score"), (int, float)) and j["score"] < 75:
        out.append(f"judge score {j['score']} < 75")
    return "; ".join(out) or "no result recorded (crash?)"


def day_format(now: datetime | None = None) -> str:
    """'explainer' on even UTC date ordinals, 'news' on odd ones: one format one day, the other the next."""
    d = (now or datetime.now(timezone.utc)).date()
    return "explainer" if d.toordinal() % 2 == 0 else "news"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--max-usd", type=float, default=0.60)
    ap.add_argument("--tries", type=int, default=4)
    ap.add_argument("--minutes", type=float, default=90, help="start no new try after this long")
    ap.add_argument("--format", choices=["news", "explainer"], default=os.environ.get("AISHIFT_FORMAT") or None)
    a = ap.parse_args()
    fmt = a.format or day_format()
    print("format:", fmt, flush=True)
    env = {**os.environ, **FREE}
    dst = LAB / "out" / f"explain-{a.id}"
    dst.mkdir(parents=True, exist_ok=True)
    costs, rejected, r, t0 = [], [], {}, time.time()
    for n in range(a.tries):
        left = a.max_usd - sum(float(c.get("usd") or 0) for c in costs)
        if n and ((time.time() - t0) / 60 > a.minutes or left < 0.12):
            break
        tid = f"{a.id}-t{n + 1}"
        # news: the last try uses a how-to from the evergreen list, so a quiet news day still has a Short;
        # explainer: every try but the last is an explainer (another topic each), the last one is news
        if fmt == "explainer":
            pick = ["--nth", "0"] if n == a.tries - 1 and a.tries > 1 else ["--explainer", "--no-poll", "--nth", str(2 * n)]
        else:
            pick = ["--evergreen", "--no-poll"] if n == a.tries - 1 and a.tries > 1 else ["--nth", str(n)]
        subprocess.run([sys.executable, str(HERE / "daily.py"), "--id", tid, "--max-usd", f"{left:.2f}", "--no-ig", *pick], env=env)
        src = LAB / "out" / f"explain-{tid}"
        r = load(src / "result.json", {"error": "daily.py left no result"})
        costs += load(src / "costs.json", [])
        if r.get("pass"):
            for f in src.iterdir():
                if f.is_file():
                    shutil.copyfile(f, dst / f.name)
            d = load(LAB / "explain" / f"{tid}.json", {})
            (LAB / "explain" / f"{a.id}.json").write_text(json.dumps({**d, "id": a.id}, indent=1, ensure_ascii=False))
            break
        j = r.get("judge") or {}
        rejected.append({"format": "explainer" if "--explainer" in pick else "news", "topic": r.get("topic"), "why": why(r), "error": str(r.get("error", ""))[:300], "score": j.get("score"),
                         "blocking": (j.get("blocking") or [])[:3], "checks_failed": r.get("checks_failed") or {},
                         **({"first_try": r["first_try"]} if r.get("first_try") else {})})
        print("try", n + 1, "did not pass:", json.dumps(rejected[-1], ensure_ascii=False), flush=True)
    res = {**r, "id": a.id, "day_format": fmt, "pass": bool(r.get("pass")), "rejected": rejected + (r.get("rejected") or []), "tries": len(rejected) + bool(r.get("pass")),
           "usd": round(sum(float(c.get("usd") or 0) for c in costs), 4), "seconds": round(time.time() - t0, 1)}
    if not res["pass"] and "judge" not in res and not str(res.get("error", "")).startswith(("StepFailed", "BudgetExceeded")):
        res["crashed"] = True
    if not res["pass"]:
        res["fail_reason"] = rejected[-1]["why"] if rejected else why(r)
    (dst / "costs.json").write_text(json.dumps(costs, indent=1))
    (dst / "result.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in res.items() if k != "trace"}, indent=1, ensure_ascii=False))
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
