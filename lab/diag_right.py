"""Diagnose right-zone pixels (1 arg), loop-seam diff bands (2 args), or
white-pixel extents in the scene band (flag --white) in a frame."""
import numpy as np
from PIL import Image
import sys

img = np.asarray(Image.open(sys.argv[1]).convert("RGB"), dtype=np.int32)
if "--white" in sys.argv:
    imgf = img.astype(np.float64)
    white = (imgf.min(axis=2) > 200)
    ys, xs = np.where(white)
    print("near-white px total:", len(ys))
    sel = (ys > 550) & (ys < 1250)
    print("in scene band:", int(sel.sum()))
    if sel.sum():
        print("x range:", xs[sel].min(), "-", xs[sel].max())
        print("y range:", ys[sel].min(), "-", ys[sel].max())
        for lo, hi in ((560, 880), (920, 1240)):
            s2 = (ys >= lo) & (ys < hi)
            if s2.sum():
                print(lo, hi, "x", xs[s2].min(), "-", xs[s2].max(), "count", int(s2.sum()))
    sys.exit()
if len(sys.argv) > 2 and not sys.argv[2].startswith("--"):
    img2 = np.asarray(Image.open(sys.argv[2]).convert("RGB"), dtype=np.int32)
    d = np.abs(img - img2).max(axis=2) > 24
    ys, xs = np.where(d)
    print("diff px:", len(ys))
    for band in range(0, 1920, 160):
        sel = (ys >= band) & (ys < band + 160)
        if sel.sum() > 200:
            print(f"y {band}-{band+160}: {int(sel.sum())} px")
    sys.exit()

bright = img.max(axis=2) > 120
sat = (img.max(axis=2) - img.min(axis=2)) > 60
mask = bright | sat
ys, xs = np.where(mask[:, 888:])
print("count:", len(ys))
if len(ys):
    print("x range:", 888 + xs.min(), 888 + xs.max())
    print("y range:", ys.min(), ys.max())
    print("colors:", img[ys[:6], xs[:6] + 888].tolist())
    # cluster by y bands of 40
    for band in range(0, 1920, 80):
        sel = (ys >= band) & (ys < band + 80)
        if sel.sum() > 30:
            print(f"y {band}-{band+80}: {int(sel.sum())} px, sample color {img[ys[sel][:1], xs[sel][:1]+888].tolist()}")
