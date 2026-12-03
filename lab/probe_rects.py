"""Extract color-coded text rects from a probe still.

Each rect is filled rgb(30+47i%200, 30+89i%200, 30+137i%200) on white.
Exact-match each colour, return rects with index order preserved.
"""
import sys

import numpy as np
from PIL import Image


def rects_from_probe(path):
    img = np.asarray(Image.open(path).convert("RGB")).astype(np.int32)
    seen = {}
    h, w, _ = img.shape
    flat = img.reshape(-1, 3)
    # quantise to the generator's exact values
    for i in range(24):
        col = np.array([30 + (i * 47) % 200, 30 + (i * 89) % 200, 30 + (i * 137) % 200])
        mask = np.abs(flat - col).max(axis=1) < 24
        if not mask.any():
            continue
        m = mask.reshape(h, w)
        ys, xs = np.where(m)
        seen[i] = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()), int(m.sum()))
    return seen


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(p)
        for i, (x0, y0, x1, y1, n) in sorted(rects_from_probe(p).items()):
            print(f"  #{i}: x {x0}-{x1} y {y0}-{y1} ({n}px)")
