"""lab/gates/judge_ab.py: claude-sonnet-5-5 vs claude-opus-5-5 as the explain JUDGE on identical inputs.

  python lab/gates/judge_ab.py --cases <artifacts dir> --work <dir> --claude-usd 1.95

Same judge items as replay.py (real final renders, 3 black seconds, checked fact contradicting the narration), same
production prompt (daily.judge). Order, all under ONE hard Claude budget across both models:
  1. Opus on the 4 real Claude-failed Shorts + 12 dead-frame + 12 contradicted items (the subset of the first study)
  2. Sonnet repeat 0 on every item
  3. Sonnet repeat 1 on the Opus subset, then on the rest, until the budget stops it.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay as R  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--claude-usd", type=float, default=1.95)
    ap.add_argument("--prev", default="", help="ab.json of round 1: run the round-2 plan instead")
    a = ap.parse_args()
    work = Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    cases = [c for c in R.load_cases(Path(a.cases)) if c["has_images"]]
    by_id = {c["id"]: c for c in cases}
    _, jitems = R.build_tasks(cases, R.Pages())
    imgs = {}
    for c in cases:
        p = work / "img" / c["id"]
        if R.judge_images(c, p):
            imgs[c["id"]] = p
            R.blank_images(p, work / "img_dead" / c["id"])
    jitems = [j for j in jitems if j["case"] in imgs]
    for i, j in enumerate(jitems):
        j["i"] = i
    print(f"{len(cases)} Shorts, {len(jitems)} judge items", flush=True)

    def img_dir(j):
        return (work / "img_dead" / j["case"]) if j["kind"] == "dead_frames" else imgs[j["case"]]

    real_fail = [j for j in jitems if j["kind"] == "real" and not j["ref_pass"]]
    syn = [j for j in jitems if j["kind"] in ("facts_contradict", "dead_frames")]
    subset = real_fail + syn[:24]   # replay.py's first-study Opus rerun reached the first 24 synthetic items
    sub_ids = {j["i"] for j in subset}
    plan = ([("claude-opus-5-5", 0, j) for j in subset] +
            [("claude-sonnet-5-5", 0, j) for j in jitems] +
            [("claude-sonnet-5-5", 1, j) for j in subset] +
            [("claude-sonnet-5-5", 1, j) for j in jitems if j["i"] not in sub_ids])
    if a.prev:   # round 2: Opus repeat 1 on the real Shorts, finish Sonnet repeat 1, Sonnet repeat 2 on everything
        prev = json.loads(Path(a.prev).read_text())
        done = {(prev["jitems"][r["i"]]["case"], prev["jitems"][r["i"]]["kind"], r["model"], r["rep"])
                for r in prev["results"] if "skipped" not in r}
        real = [j for j in jitems if j["kind"] == "real"]
        plan = ([("claude-opus-5-5", 1, j) for j in real if not j["ref_pass"]] +
                [("claude-opus-5-5", 1, j) for j in real if j["ref_pass"]] +
                [("claude-sonnet-5-5", 1, j) for j in jitems if (j["case"], j["kind"], "claude-sonnet-5-5", 1) not in done] +
                [("claude-sonnet-5-5", 2, j) for j in jitems])
    clients = {m: R.Pinned(work / "claude", "anthropic", m, max_usd=a.claude_usd) for m in ("claude-opus-5-5", "claude-sonnet-5-5")}
    out = []
    for model, rep, j in plan:
        cli = clients[model]
        cli.log = json.loads(cli.log_path.read_text()) if cli.log_path.exists() else []   # one shared budget
        n0 = len(cli.log)
        r = R.run_judge(cli, img_dir(j), by_id[j["case"]]["d"], j["facts"])
        calls = json.loads(cli.log_path.read_text())[n0:] if cli.log_path.exists() else []
        r.update({"model": model, "rep": rep, "i": j["i"], "usd": round(sum(c.get("usd", 0) for c in calls), 6),
                  "calls": len(calls)})
        out.append(r)
        print(model, rep, j["i"], j["kind"], j["case"], {k: r.get(k) for k in ("score", "pass", "usd", "error", "skipped")}, flush=True)
        save(work, jitems, out)   # after every call, so a crash never loses paid results
    print("claude spent", save(work, jitems, out), flush=True)


def save(work, jitems, out) -> float:
    costs = json.loads((work / "claude" / "costs.json").read_text()) if (work / "claude" / "costs.json").exists() else []
    usd = round(sum(c.get("usd", 0) for c in costs), 4)
    (work / "ab.json").write_text(json.dumps({"jitems": jitems, "results": out, "claude_usd": usd, "claude_calls": costs},
                                             indent=1, ensure_ascii=False))
    return usd


if __name__ == "__main__":
    main()
