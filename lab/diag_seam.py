"""Quantify the remaining seam-diff sources (one-off)."""
import numpy as np
from PIL import Image

img0 = np.asarray(Image.open("lab/out/kit/_chk/f0.png").convert("RGB"), dtype=np.int32)
img299 = np.asarray(Image.open("lab/out/kit/_f299.png").convert("RGB"), dtype=np.int32)
d = np.abs(img0 - img299).max(axis=2) > 24
print("clock diff:", int(d[500:600, :].sum()))
print("verdict diff:", int(d[780:1020, 110:980].sum()))
print("panelA diff:", int(d[560:880, 60:1020].sum()))
print("panelB diff:", int(d[920:1240, 60:1020].sum()))
print("chipA diff:", int(d[560:660, 60:470].sum()))
print("chipB diff:", int(d[920:1020, 60:470].sum()))
print("delta chip diff:", int(d[920:1020, 400:700].sum()))
print("total:", int(d.sum()), "of", d.size, "=", round(float(d.mean()), 4))

if "--dots" in __import__("sys").argv:
    sub = d.copy()
    sub[500:600, :] = False          # clock row
    sub[780:1030, 100:990] = False   # verdict card zone
    sub[920:1030, 60:720] = False    # chips B + delta
    sub[560:670, 60:720] = False     # chips A
    sub[140:240, 40:520] = False     # series chip
    print("dot-only diff px:", int(sub.sum()), "fraction:", round(float(sub.mean()), 5))
    pa = d[560:880, :].copy()
    pa[0:110, 60:720] = False
    pb = d[920:1240, :].copy()
    pb[0:110, 60:720] = False
    print("panelA dots diff:", int(pa.sum()), "panelB dots diff:", int(pb.sum()))

if "--chipa" in __import__("sys").argv:
    sub = d[570:660, 70:470]
    ys, xs = np.where(sub)
    if len(ys):
        print("chipA diff y:", ys.min() + 570, ys.max() + 570,
              "x:", xs.min() + 70, xs.max() + 70)
        print("sample f0:", img0[ys[:4] + 570, xs[:4] + 70].tolist())
        print("sample f299:", img299[ys[:4] + 570, xs[:4] + 70].tolist())
