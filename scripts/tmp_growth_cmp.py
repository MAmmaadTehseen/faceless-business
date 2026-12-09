import json

old = json.load(open("data/scoreboard/2026-12-01T13.json"))["videos"]
new = json.load(open("data/scoreboard/2026-12-01T15.json"))["videos"]

om = {v["id"]: v for v in old}
nm = {v["id"]: v for v in new}
print("old n:", len(old), "new n:", len(new))

fresh = [v for v in new if v["id"] not in om]
print("new videos since 13:12:", len(fresh))
for v in sorted(fresh, key=lambda x: x["published"], reverse=True):
    print(" ", v["id"], v["published"], v["channel"], v["kind"], repr(v["title"])[:58], v["views"], "views", v["age_days"], "d", v["seconds"], "s")

print()
print("biggest view gains since 13:12:")
gains = []
for v in new:
    o = om.get(v["id"])
    if o:
        g = v["views"] - o["views"]
        if g >= 5:
            gains.append((g, v["views"], v["channel"], v["kind"], v["title"], round(v["age_days"], 1), v["seconds"]))
for g in sorted(gains, reverse=True)[:20]:
    print(f"  +{g[0]:>3} -> {g[1]:>4} | {g[2]:15} {g[3]:6} {g[4][:44]:44} age {g[5]:>4}d {g[6]}s")

# summary by channel/kind
def summarize(vs):
    out = {}
    for v in vs:
        k = (v["channel"], v["kind"])
        out.setdefault(k, []).append(v)
    return out

os_ = summarize(old)
ns = summarize(new)
print()
print(f"{'channel':16} {'kind':6} {'n':>4} {'med':>5} {'best':>5}  old n/med/best")
import statistics
for k in sorted(ns):
    n = ns[k]
    o = os_.get(k, [])
    print(f"{k[0]:16} {k[1]:6} {len(n):>4} {int(statistics.median(x['views'] for x in n)):>5} {max(x['views'] for x in n):>5}  {len(o)}/{int(statistics.median(x['views'] for x in o)) if o else '-'}/{max(x['views'] for x in o) if o else '-'}")
