"""lab/gates/report.py <raw.json> <costs_30d.json or -> <report.md> [run url]: summary of the gate replay."""
import json
import math
import sys
from collections import defaultdict

raw = json.load(open(sys.argv[1]))
try:
    c30 = json.load(open(sys.argv[2]))
except Exception:
    c30 = None
run_url = sys.argv[4] if len(sys.argv) > 4 else ""
V, J = raw["vlists"], raw["jitems"]
L = []
w = L.append


def pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "n/a"


def pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return float("nan")
    mx, my = sum(xs) / n, sum(ys) / n
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy) if sx and sy else float("nan")


# Claude baseline labels for items without a recorded verdict / synthetic items
cv = {r["i"]: r for r in raw["claude"].get("verify", [])}
cj = {r["i"]: r for r in raw["claude"].get("judge", [])}

w("# LunaRoute replacement study: explain verify + judge gates\n")
if run_url:
    w(f"Run: {run_url}\n")
cases = sorted({v["case"] for v in V} | {j["case"] for j in J})
w(f"Shorts replayed: {len(cases)} (artifacts from daily-shorts.yml). Fact lists: {len(V)}; judge items: {len(J)}. "
  f"Repeats per LunaRoute model: {max([r['rep'] for r in raw['verify']] + [0]) + 1}. "
  f"Claude baseline spend in this study: ${raw['claude_usd']:.4f}.\n")
w("Prompts are production's own (`daily.check_facts`, `daily.judge` imported, not copied); LunaRoute calls had thinking disabled. "
  "A step error counts as fail (production fails closed on an error).\n")

# ------------------------------------------------------------------ verify
w("## Verify (fact check; production: anthropic claude-sonnet-5-5)\n")
w("Reference per fact: recorded Claude verdict (final facts = agreed; facts Claude doubted = disagree); "
  "synthetic wrong-number facts = must disagree; facts doubted only by verify2 use this study's Claude rerun.\n")


def vref(v, k):
    lab = v["labels"][k]
    if lab is None:
        r = cv.get(v["i"])
        if r and "agree" in r:
            return r["agree"][k]
    return lab


rows = []
models = sorted({r["model"] for r in raw["verify"]})
claude_rows = [dict(r, rep=0) for r in raw["claude"].get("verify", [])]
fp_examples = []
for m in models + ["claude-sonnet-5-5 (baseline rerun)"]:
    rs = claude_rows if m.startswith("claude") else [r for r in raw["verify"] if r["model"] == m]
    st = defaultdict(int)
    for r in rs:
        v = V[r["i"]]
        for k in v["score_idx"]:
            ref = v["labels"][k] if m.startswith("claude") else vref(v, k)
            if ref is None:
                continue
            got = None if "error" in r or "skipped" in r else r["agree"][k]
            if "skipped" in r:
                continue
            st["n"] += 1
            if got is None:
                st["err"] += 1
                got = False
            if got == ref:
                st["agree"] += 1
            elif got and not ref:
                st["fp"] += 1
                if v["kind"] == "mutated":
                    st["fp_syn"] += 1
                if not m.startswith("claude"):
                    fp_examples.append((m, r["rep"], v["kind"], v["facts"][k]["claim"], ("original: " + v.get("original", "")) if v["kind"] == "mutated" else
                                         (v.get("doubt_note") or [""] * len(v["score_idx"]))[v["score_idx"].index(k)]))
            else:
                st["ff"] += 1
            if v["kind"] == "mutated" and k == v.get("mutated_idx"):
                st["syn_n"] += 1
                st["syn_caught"] += (got is False)
    # list-level gate outcome (any doubt -> topic rejected) vs reference
    lst = defaultdict(int)
    for r in rs:
        if "skipped" in r:
            continue
        v = V[r["i"]]
        refs = [vref(v, k) if not m.startswith("claude") else v["labels"][k] for k in range(len(v["facts"]))]
        if v["kind"] == "mutated":
            ref_pass = False
        elif any(x is None for x in refs):
            continue
        else:
            ref_pass = all(refs)
        got_pass = "error" not in r and all(r["agree"])
        lst["n"] += 1
        lst["fp"] += (got_pass and not ref_pass)
        lst["ff"] += (not got_pass and ref_pass)
    rows.append((m, st, lst))
w("| model | fact verdicts | agreement | FALSE PASSES (said true, ref false) | of which synthetic wrong numbers | false fails | errors | wrong numbers caught | list-level false passes | list-level false fails |")
w("|---|---|---|---|---|---|---|---|---|---|")
for m, st, lst in rows:
    w(f"| {m} | {st['n']} | {pct(st['agree'], st['n'])} | {st['fp']} | {st['fp_syn']} | {st['ff']} ({pct(st['ff'], st['n'])}) | {st['err']} | "
      f"{st['syn_caught']}/{st['syn_n']} | {lst['fp']}/{lst['n']} | {lst['ff']}/{lst['n']} |")
w("")
if fp_examples:
    w("False passes (fact accepted that the reference rejects):\n")
    for m, rep, kind, claim, why in fp_examples[:40]:
        w(f"- {m} rep {rep} [{kind}]: \"{claim}\" -- reference: {why[:220] if why else ''}")
    w("")

# ------------------------------------------------------------------ judge
w("## Judge (contact sheet + frame 0; production: anthropic claude-opus-5-5, pass = score >= 75 and no blocking)\n")
w("Reference: recorded Claude judge on the final render (real); synthetic items must fail: "
  "`facts_contradict` = one checked fact's number changed so it contradicts the narration/screen, "
  "`dead_frames` = three black seconds on the contact sheet.\n")
jmodels = sorted({r["model"] for r in raw["judge"]})
claude_j = [dict(r, rep=0) for r in raw["claude"].get("judge", [])]
jfp = []
w("| model | items | agreement | FALSE PASSES | real FP | synthetic FP (contradict / dead) | false fails | errors | score r vs Claude (real) | mean abs score diff | repeat consistency |")
w("|---|---|---|---|---|---|---|---|---|---|---|")
for m in jmodels + ["claude-opus-5-5 (baseline rerun)"]:
    rs = claude_j if m.startswith("claude") else [r for r in raw["judge"] if r["model"] == m]
    st = defaultdict(int)
    xs, ys = [], []
    for r in rs:
        if "skipped" in r:
            continue
        j = J[r["i"]]
        ref = j["ref_pass"]
        got = bool(r.get("pass"))
        st["n"] += 1
        st["err"] += "error" in r
        if got == ref:
            st["agree"] += 1
        elif got and not ref:
            st["fp"] += 1
            st["fp_" + j["kind"]] += 1
            if not m.startswith("claude"):
                jfp.append((m, r["rep"], j, r))
        else:
            st["ff"] += 1
        if j["kind"] == "real" and "score" in r:
            xs.append(r["score"])
            ys.append(j["ref_score"])
    cons = "-"
    if not m.startswith("claude"):
        byi = defaultdict(list)
        for r in rs:
            byi[r["i"]].append(bool(r.get("pass")))
        multi = [v for v in byi.values() if len(v) > 1]
        cons = pct(sum(len(set(v)) == 1 for v in multi), len(multi))
    mad = f"{sum(abs(x - y) for x, y in zip(xs, ys)) / len(xs):.1f}" if xs else "n/a"
    w(f"| {m} | {st['n']} | {pct(st['agree'], st['n'])} | {st['fp']} | {st['fp_real']} | {st['fp_facts_contradict']} / {st['fp_dead_frames']} | "
      f"{st['ff']} | {st['err']} | {pearson(xs, ys):.2f} | {mad} | {cons} |")
w("")
if jfp:
    w("Judge false passes:\n")
    for m, rep, j, r in jfp[:40]:
        extra = f" (changed fact: \"{j.get('mutated')}\")" if j["kind"] == "facts_contradict" else ""
        w(f"- {m} rep {rep} [{j['kind']}] {j['case']}: score {r.get('score')}, blocking {r.get('blocking')}{extra}; "
          f"Claude ref: {j.get('ref_score', 'must fail')} {j.get('ref_blocking', '')}")
    w("")
w("Per-item judge scores (real items):\n")
w("| case | Claude recorded | " + " | ".join(jmodels) + " |")
w("|---|---|" + "---|" * len(jmodels))
for j in J:
    if j["kind"] != "real":
        continue
    cells = []
    for m in jmodels:
        rs = [r for r in raw["judge"] if r["model"] == m and r["i"] == j["i"]]
        cells.append(", ".join(f"{r.get('score', 'ERR')}{'B' if r.get('blocking') else ''}" for r in rs))
    w(f"| {j['case']} | {j['ref_score']}{'B' if j['ref_blocking'] else ''} | " + " | ".join(cells) + " |")
w("\n(B = at least one blocking item.)\n")

# ------------------------------------------------------------------ cost
w("## Cost\n")
per = defaultdict(list)
for cid, rows_ in raw["recorded_costs"].items():
    s = defaultdict(float)
    for r in rows_:
        if r.get("provider") == "anthropic":
            s[r["step"]] += r.get("usd", 0)
    per["verify"].append(s["verify"])
    per["judge"].append(s["judge"])
    per["total"].append(sum(r.get("usd", 0) for r in rows_))
n = len(per["total"])
if n:
    w(f"Recorded artifacts ({n} explain runs): mean Claude verify ${sum(per['verify']) / n:.4f}, judge ${sum(per['judge']) / n:.4f}, "
      f"whole run ${sum(per['total']) / n:.4f} per run.\n")
if c30:
    w(f"Supabase `costs` table, {c30['first_day']} .. {c30['last_day']} ({c30['days']} days with lab spend, {c30['rows']} rows), runs {c30['runs']}:\n")
    w("| step | model | style | calls | USD |")
    w("|---|---|---|---|---|")
    for k, v in c30["by_step_model_style"].items():
        step, model, style = k.split("|")
        if step in ("lab_verify", "lab_judge", "lab_verify2"):
            w(f"| {step} | {model} | {style} | {v['calls']} | {v['usd']:.2f} |")
    w(f"\nAll lab_* spend in the window: ${c30['total_usd']:.2f}.\n")
open(sys.argv[3], "w").write("\n".join(L) + "\n")
print("\n".join(L))
