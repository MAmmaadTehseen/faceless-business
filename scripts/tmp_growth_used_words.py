"""Check used markers: are learn/speak/new/good marked used (they failed QA)?"""
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
v = d.one("settings", {"key": "words_used_tentongues"})
used = (v or {}).get("value") or []
print("used count:", len(used))
print("recent:", used[-25:])
for w in ("learn", "speak", "hello", "star", "new", "good"):
    print(w, "used" if w in used else "NOT used")
