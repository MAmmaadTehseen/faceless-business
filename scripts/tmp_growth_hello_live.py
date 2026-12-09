"""Which hello language Shorts are live on YouTube right now (from scoreboard videos)?"""
import json

new = json.load(open("data/scoreboard/2026-12-01T15.json"))["videos"]
# hello Shorts have "Hello" in title; the long is "HELLO in 10 languages"
hel = [v for v in new if v["channel"] == "tentongues" and "hello" in (v["title"] or "").lower()]
print("hello videos in scoreboard:", len(hel))
for v in hel:
    print(f"  {v['id']:12} {v['kind']:6} {v['views']:>4} views {v['age_days']}d | {v['title']}")
