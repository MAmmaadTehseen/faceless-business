"""Quantify seam diffs by region (one-off diagnostic)."""
import numpy as np
from PIL import Image
import sys

f0 = np.asarray(Image.open(sys.argv[1]).convert("RGB"), dtype=np.int32)
f1 = np.asarray(Image.open(sys.argv[2]).convert("RGB"), dtype=np.int32)
d = np.abs(f0 - f1).max(axis=2) > 24
regions = {
    "panel A (y560-880)": d[560:880, :],
    "panel B (y920-1240)": d[920:1240, :],
    "chipA (y570-650, x70-460)": d[570:650, 70:460],
    "chipB (y930-1010, x70-460)": d[930:1010, 70:460],
    "clock row (y515-560)": d[515:560, :],
    "series chip (y140-215, x60-460)": d[140:215, 60:460],
    "speed badge (y1080-1130, x60-300)": d[1080:1130, 60:300],
    "verdict (y780-1020, x110-980)": d[780:1020, 110:980],
    "headline (y270-530)": d[270:530, :],
    "caption band (y1260-1470)": d[1260:1470, :],
}
for name, m in regions.items():
    print(f"{name}: {int(m.sum())}")

if "--chip" in sys.argv:
    ys, xs = np.where(d[130:230, 40:560])
    print("chip zone diff:", len(ys))
    if len(ys):
        print("x:", xs.min() + 40, xs.max() + 40, "y:", ys.min() + 130, ys.max() + 130)
        yy, xx = ys[:8] + 130, xs[:8] + 40
        print("f0 colors:", f0[yy, xx].tolist())
        print("f1 colors:", f1[yy, xx].tolist())
