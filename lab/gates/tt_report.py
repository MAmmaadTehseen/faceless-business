"""lab/gates/tt_report.py <tt_testset.json> <results.json> <out.md> [run url]: translation-judge study report.
An error counts as 'wrong' (fail closed), i.e. it can flag a correct word."""
import itertools
import json
import sys
from collections import defaultdict

ts = json.load(open(sys.argv[1]))
rs = json.load(open(sys.argv[2]))
url = sys.argv[4] if len(sys.argv) > 4 else ""
items = {x["id"]: x for x in ts["items"]}
models = rs["models"]
R = rs["repeats"]
v = defaultdict(dict)   # (model, rep) -> id -> verdict (True = says correct)
err = defaultdict(int)
for r in rs["results"]:
    ok = r.get("correct") if "error" not in r else False
    if "error" in r:
        err[r["model"]] += 1
    v[(r["model"], r["rep"])][r["id"]] = bool(ok)
ids = [i for i in items if all(i in v[(m, rep)] for m in models for rep in range(R))]
wrong_ids = [i for i in ids if not items[i]["correct"]]
right_ids = [i for i in ids if items[i]["correct"]]


def score(verdict):   # verdict: id -> says-correct
    caught = sum(not verdict[i] for i in wrong_ids)
    flagged = sum(not verdict[i] for i in right_ids)
    return caught, flagged


def combo(ms, rep, rule):
    out = {}
    for i in ids:
        says_wrong = [not v[(m, rep)][i] for m in ms]
        out[i] = not (any(says_wrong) if rule == "any" else sum(says_wrong) * 2 > len(ms))
    return out


L = []
w = L.append
w("\n---\n\n# Ten Tongues translation judge on LunaRoute (free), both directions\n")
if url:
    w(f"Run: {url}\n")
w(f"Test set: {ts['words']} published Ten Tongues words; {len(right_ids)} correct items (184 bare real words + 32 with the correct "
  f"article) and {len(wrong_ids)} wrong ({', '.join(f'{k} {n}' for k, n in ts['counts'].items() if k not in ('correct', 'correct_article'))}). "
  f"Doubtful real words kept out: {[(d['word'], d['language'], d['native']) for d in ts['doubtful']]}. One focused call per item, "
  f"thinking off, {R} repeats. Models that answered >= 8/10 probe items: {models}; probe: "
  + "; ".join(f"{m} {p['ok']}/10" for m, p in rs["probe"].items()) + ". Errors count as 'wrong'.\n")
w("| judge | wrong caught (per repeat) | correct flagged (per repeat) | errors | same verdict in all repeats |")
w("|---|---|---|---|---|")
rows = []
for m in models:
    per = [score(v[(m, rep)]) for rep in range(R)]
    stable = sum(len({v[(m, rep)][i] for rep in range(R)}) == 1 for i in ids)
    rows.append((m, per, stable))
    w(f"| {m} | " + ", ".join(f"{c}/{len(wrong_ids)}" for c, _ in per) + " | " + ", ".join(f"{f}/{len(right_ids)}" for _, f in per)
      + f" | {err[m]} | {100 * stable / len(ids):.0f}% |")
w("")
# combos
cands = []
for k in (2, 3):
    for ms in itertools.combinations(models, k):
        for rule in (("any", "majority") if k == 3 else ("any",)):
            per = [score(combo(ms, rep, rule)) for rep in range(R)]
            miss = max(len(wrong_ids) - c for c, _ in per)
            flag = max(f for _, f in per)
            cands.append((miss + flag, miss, flag, ms, rule, per))
cands.sort(key=lambda x: (x[0], x[1]))
w("Best combinations (worst repeat shown; 'any' = one says wrong -> wrong):\n")
w("| combo | rule | wrong missed (worst repeat) | correct flagged (worst repeat) | per repeat caught / flagged |")
w("|---|---|---|---|---|")
for tot, miss, flag, ms, rule, per in cands[:8]:
    w(f"| {' + '.join(ms)} | {rule} | {miss}/{len(wrong_ids)} | {flag}/{len(right_ids)} | " +
      "; ".join(f"{c}/{f}" for c, f in per) + " |")
w("")
both = [c for c in cands if c[1] == 0 and c[2] == 0]
w("**Targets (100% of wrong caught AND 0 correct flagged, in every repeat): " +
  ("reached by " + ", ".join(f"{' + '.join(c[3])} ({c[4]})" for c in both) if both else "NOT reached by any single model or combination") + ".**\n")
# best single and best combo detail: per kind and per language
best_single = min(rows, key=lambda r: max(len(wrong_ids) - c for c, _ in r[1]) + max(f for _, f in r[1]))
best = cands[0]
for title, verdicts in ((f"best single model: {best_single[0]}", [v[(best_single[0], rep)] for rep in range(R)]),
                        (f"best combination: {' + '.join(best[3])} ({best[4]})", [combo(best[3], rep, best[4]) for rep in range(R)])):
    w(f"Where {title} goes wrong (summed over {R} repeats):\n")
    kind = defaultdict(lambda: [0, 0])
    lang = defaultdict(lambda: [0, 0, 0, 0])
    for vd in verdicts:
        for i in ids:
            it = items[i]
            bad = vd[i] if not it["correct"] else not vd[i]
            kind[it["kind"]][0] += bad
            kind[it["kind"]][1] += 1
            j = 0 if not it["correct"] else 2
            lang[it["language"]][j] += bad
            lang[it["language"]][j + 1] += 1
    w("- by kind (errors/judged): " + ", ".join(f"{k} {a}/{b}" for k, (a, b) in sorted(kind.items())))
    w("- by language (wrong missed / wrong judged; correct flagged / correct judged): " +
      ", ".join(f"{k} {a}/{b}; {c}/{d}" for k, (a, b, c, d) in sorted(lang.items())))
    ex = []
    for i in ids:
        it = items[i]
        n = sum((vd[i] if not it["correct"] else not vd[i]) for vd in verdicts)
        if n:
            ex.append((n, it))
    ex.sort(key=lambda x: -x[0])
    w("- items it got wrong (times out of %d): " % R + "; ".join(
        f"{it['word']}/{it['language']} '{it['native']}' [{it['kind']}{', ' + it['note'] if it.get('note') else ''}] x{n}" for n, it in ex[:25]))
    w("")
open(sys.argv[3], "w").write("\n".join(L) + "\n")
print("\n".join(L))
