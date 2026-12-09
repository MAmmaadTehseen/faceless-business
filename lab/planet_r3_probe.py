"""lab/planet_r3_probe.py: quick label/tag/collision probe on lab/out/planet/props.json (no render)."""
import itertools
import json
import sys

sys.path.insert(0, "lab/kit")
sys.path.insert(0, "lab")
import s_planet as sp  # noqa: E402
from camera import to_screen  # noqa: E402

p = json.load(open("lab/out/planet/props.json"))
for k in "VM":
    h = [f for f in range(p["frames"]) if p["labels"][k][f][3] < 0.5]
    runs = []
    for _, g in itertools.groupby(enumerate(h), lambda t: t[1] - t[0]):
        g = list(g)
        runs.append((g[0][1], g[-1][1]))
    print(k, len(h), runs[:12])
print(p["tags"])
for k, v in sp.extra_checks(p, {"fast_forward_s": 1.83, "seconds": p["seconds"]}).items():
    print(k, v)
rects = sp.text_rects(p)
worst = (0, None)
for obj in sp.moving_objects(p):
    run = 0
    for fr in range(p["frames"]):
        x, y, r = obj["at"](fr)
        hit = [R["id"] for R in rects if x + r > R["x"] and x - r < R["x"] + R["w"] and y + r > R["y"] and y - r < R["y"] + R["h"]
               and R.get("active", lambda f: True)(fr)]
        run = run + 1 if hit else 0
        if run > worst[0]:
            worst = (run, (obj["id"], fr, hit))
print("collision worst", worst)
