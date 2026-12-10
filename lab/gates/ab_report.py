"""lab/gates/ab_report.py <ab.json> <out.md> [run url]: Sonnet vs Opus judge section."""
import json
import math
import sys
from collections import defaultdict

ab = json.load(open(sys.argv[1]))
url = sys.argv[3] if len(sys.argv) > 3 else ""
J = ab["jitems"]
R = [r for r in ab["results"] if "skipped" not in r]
L = []
w = L.append


def pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return float("nan")
    mx, my = sum(xs) / n, sum(ys) / n
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy) if sx and sy else float("nan")


def stats(rows):
    s = defaultdict(int)
    for r in rows:
        j = J[r["i"]]
        got, ref = bool(r.get("pass")), j["ref_pass"]
        s["n"] += 1
        s["err"] += "error" in r
        s["n_" + j["kind"]] += 1
        if got and not ref:
            s["fp"] += 1
            s["fp_" + j["kind"]] += 1
        if not got and ref:
            s["ff"] += 1
    return s


w("## Sonnet vs Opus as the judge (same inputs, same production prompt)\n")
if url:
    w(f"Run: {url}\n")
w(f"Claude spend in this run: ${ab['claude_usd']:.4f} (cap 1.95; the whole study incl. the first run stays under its caps). "
  f"Items: {len(J)} = real final renders + 3-black-seconds + contradicted-fact variants of the Shorts with images. "
  "Reference: real = recorded Opus verdict from production; synthetic = must fail.\n")
models = ["claude-opus-5-5", "claude-sonnet-5-5"]
sub = {r["i"] for r in R if r["model"] == "claude-opus-5-5"}
w("### Identical subset (Opus rerun items: real Opus-failed Shorts + 12 dead-frame + 12 contradicted)\n")
w("| model / repeat | items | false passes | of real fails | of dead frames | of contradicted | false fails | errors |")
w("|---|---|---|---|---|---|---|---|")
for m in models:
    for rep in (0, 1):
        rows = [r for r in R if r["model"] == m and r["rep"] == rep and r["i"] in sub]
        if not rows:
            continue
        s = stats(rows)
        w(f"| {m} rep {rep} | {s['n']} | {s['fp']} | {s['fp_real']}/{s['n_real']} | {s['fp_dead_frames']}/{s['n_dead_frames']} | "
          f"{s['fp_facts_contradict']}/{s['n_facts_contradict']} | {s['ff']} | {s['err']} |")
w("")
w("### Sonnet on every item\n")
w("| repeat | items | false passes | real fails passed | dead frames passed | contradicted passed | false fails (real passes failed) | errors | score r vs recorded Opus (real) | mean abs diff |")
w("|---|---|---|---|---|---|---|---|---|---|")
for rep in (0, 1):
    rows = [r for r in R if r["model"] == "claude-sonnet-5-5" and r["rep"] == rep]
    if not rows:
        continue
    s = stats(rows)
    xs = [r["score"] for r in rows if J[r["i"]]["kind"] == "real" and "score" in r]
    ys = [J[r["i"]]["ref_score"] for r in rows if J[r["i"]]["kind"] == "real" and "score" in r]
    mad = f"{sum(abs(x - y) for x, y in zip(xs, ys)) / len(xs):.1f}" if xs else "n/a"
    w(f"| {rep} | {s['n']} | {s['fp']} | {s['fp_real']}/{s['n_real']} | {s['fp_dead_frames']}/{s['n_dead_frames']} | "
      f"{s['fp_facts_contradict']}/{s['n_facts_contradict']} | {s['ff']} | {s['err']} | {pearson(xs, ys):.2f} | {mad} |")
w("")
# stability
by = defaultdict(dict)
for r in R:
    if r["model"] == "claude-sonnet-5-5":
        by[r["i"]][r["rep"]] = r
pairs = [v for v in by.values() if 0 in v and 1 in v]
same = sum(bool(v[0].get("pass")) == bool(v[1].get("pass")) for v in pairs)
sd = [abs(v[0]["score"] - v[1]["score"]) for v in pairs if "score" in v[0] and "score" in v[1]]
w(f"Sonnet stability: {same}/{len(pairs)} items got the same pass/fail in both repeats; mean score change "
  f"{(sum(sd) / len(sd)) if sd else float('nan'):.1f} points.\n")
# cost
for m in models:
    rows = [r for r in R if r["model"] == m and "error" not in r]
    if rows:
        w(f"- {m}: {len(rows)} judge calls, mean ${sum(r['usd'] for r in rows) / len(rows):.4f} per judge call (incl. any repair call).")
w("")
w("Per-item (score, B = blocking; '-' = not run):\n")
w("| item | kind | ref | Opus rerun | Sonnet rep 0 | Sonnet rep 1 |")
w("|---|---|---|---|---|---|")
res = {(r["model"], r["rep"], r["i"]): r for r in R}
for j in J:
    def cell(m, rep):
        r = res.get((m, rep, j["i"]))
        if not r:
            return "-"
        return "ERR" if "error" in r else f"{r['score']}{'B' if r['blocking'] else ''}{' PASS' if r['pass'] else ''}"
    ref = (f"{j['ref_score']}{'B' if j['ref_blocking'] else ''}" if j["kind"] == "real" else "must fail")
    w(f"| {j['case']} | {j['kind']} | {ref} | {cell(models[0], 0)} | {cell(models[1], 0)} | {cell(models[1], 1)} |")
w("")
fps = [(r, J[r["i"]]) for r in R if r["model"] == "claude-sonnet-5-5" and r.get("pass") and not J[r["i"]]["ref_pass"]]
if fps:
    w("Sonnet false passes:\n")
    for r, j in fps:
        extra = f" changed fact: \"{j.get('mutated')}\"" if j["kind"] == "facts_contradict" else ""
        w(f"- rep {r['rep']} [{j['kind']}] {j['case']}: score {r['score']}; notes: {r.get('notes', '')[:200]}{extra}")
open(sys.argv[2], "w").write("\n".join(L) + "\n")
print("\n".join(L))
