"""Compare the series chip bounding box between two frames (one-off)."""
import numpy as np
from PIL import Image
import sys

f0 = np.asarray(Image.open(sys.argv[1]).convert("RGB"), dtype=np.int32)
f1 = np.asarray(Image.open(sys.argv[2]).convert("RGB"), dtype=np.int32)


def yellow(img):
    return (np.abs(img - np.array([240, 228, 79])).max(axis=2) < 40)


for name, img in (("f0", f0), ("f1", f1)):
    y = yellow(img[130:240, 40:560])
    print(name, "yellow px:", int(y.sum()))
    if y.sum():
        rows = np.where(y.any(axis=1))[0]
        cols = np.where(y.any(axis=0))[0]
        print("  rows:", rows.min() + 130, rows.max() + 130,
              "cols:", cols.min() + 40, cols.max() + 40)
