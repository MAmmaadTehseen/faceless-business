"""Scoreboard deep-dive: hello cohort views vs network medians, by language and age."""
import json
import statistics

new = json.load(open("data/scoreboard/2026-12-01T15.json"))["videos"]

# hello cohort + star + recent tentongues
tt = [v for v in new if v["channel"] == "tentongues"]
hello = [v for v in tt if "hello" in (v["title"] or "").lower() or "star" in (v["title"] or "").lower()]
for v in sorted(hello, key=lambda x: x["published"], reverse=True)[:16]:
    print(f"{v['published']} {v['id']:12} {v['views']:>4} views {v['age_days']:>5}d {v['seconds']:>3}s | {v['title'][:60]}")

print()
mature = [v for v in tt if v["kind"] == "short" and v["age_days"] >= 2]
print("tentongues mature short median:", statistics.median(v["views"] for v in mature))
recent = [v for v in tt if v["kind"] == "short" and v["age_days"] < 2]
print("tentongues fresh (<2d) shorts:", [(v["title"][:30], v["views"], round(v["age_days"], 1)) for v in recent])
