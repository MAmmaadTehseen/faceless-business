"""Extract text-rect blocks from a probe still (white bg, black blocks).

Flood fill by BFS, no scipy.
"""
import sys
from collections import deque

import numpy as np
from PIL import Image


def blocks(path, min_px=50):
    img = np.asarray(Image.open(path).convert("L"))
    black = img < 60
    h, w = black.shape
    seen = np.zeros_like(black, dtype=bool)
    out = []
    for y in range(h):
        for x in range(w):
            if black[y, x] and not seen[y, x]:
                q = deque([(y, x)])
                seen[y, x] = True
                ys = [y]
                xs = [x]
                n = 0
                while q:
                    cy, cx = q.popleft()
                    n += 1
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < h and 0 <= nx < w and black[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            q.append((ny, nx))
                            ys.append(ny)
                            xs.append(nx)
                if n >= min_px:
                    out.append((min(ys), max(ys), min(xs), max(xs), n))
    return out


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(p)
        for (y0, y1, x0, x1, n) in blocks(p):
            print(f"  y {y0}-{y1} x {x0}-{x1} ({n} px)")
