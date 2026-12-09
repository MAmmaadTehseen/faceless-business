"""Find the hello language Shorts among live tentongues videos."""
import json

vs = json.load(open("data/scoreboard/2026-12-01T15.json"))["videos"]
tt = [v for v in vs if v["channel"] == "tentongues"]
pats = ["llo", "hola", "bonjour", "ciao", "olá", "ola", "namaste", "konnichiwa", "annyeong", "nihao", "salam"]
for v in tt:
    t = (v["title"] or "").lower()
    if any(p in t for p in pats):
        print(v["id"], v["published"], v["views"], "|", v["title"][:60])
