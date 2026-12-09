"""What words remain unused after today, and what would tomorrow's 03:30 run pick?

pick_word takes min by (-demand, position). Simulate it with the DB's used markers."""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
inv = json.loads(open("channels/tentongues/words.json").read())["words"]
used = {w.lower() for w in (d.setting("words_used_tentongues") or [])}
for row in d.select("content", {"channel": "tentongues", "kind": "long"}):
    if row.get("topic"):
        used.add(str(row["topic"]).lower())
unused = [(i, e) for i, e in enumerate(inv) if e["word"].lower() not in used]
print("unused count:", len(unused))
picks = []
for _ in range(3):
    if not unused:
        break
    i, e = min(unused, key=lambda pair: (-pair[1].get("demand", 0), pair[0]))
    picks.append((e["word"], e.get("demand")))
    unused.remove((i, e))
print("next 3 picks:", picks)
