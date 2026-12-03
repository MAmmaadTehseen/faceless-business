"""One-off: prototype a run-length text detector for the zone check."""
import numpy as np
from PIL import Image


def text_like(img):
    def near(h, tol=36):
        rgb = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)])
        return np.abs(img - rgb).max(axis=2) < tol
    return (img.max(axis=2) > 200) | near("E69F00") | near("56B4E9") | near("F0E442")


def text_row_groups(mask, min_run=6, min_rows=8):
    """Rows whose longest ON run >= min_run; then vertical groups of >= min_rows."""
    h = mask.shape[0]
    rows = []
    for y in range(h):
        row = mask[y]
        best = cur = 0
        for v in row:
            cur = cur + 1 if v else 0
            if cur > best:
                best = cur
        rows.append(best >= min_run)
    groups = []
    y = 0
    while y < h:
        if rows[y]:
            y2 = y
            while y2 < h and rows[y2]:
                y2 += 1
            if y2 - y >= min_rows:
                groups.append((y, y2))
            y = y2
        else:
            y += 1
    return groups


img = np.asarray(Image.open("lab/out/kit/_seamB_f0.png").convert("RGB"), dtype=np.int32)
mask = text_like(img)
print("right zone groups:", text_row_groups(mask[:, 888:]))
print("bottom zone groups:", text_row_groups(mask[1460:, :]))
top_allowed = np.zeros_like(mask[:200])
top_allowed[140:210, 60:460] = True
print("top zone groups (all):", text_row_groups(mask[:200, :]))
print("top zone groups outside chip:", text_row_groups((mask[:200, :] & ~top_allowed)[:, :]))
