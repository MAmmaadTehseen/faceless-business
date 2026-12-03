"""One-off: attribute the f0-vs-last-frame seam diff to zones."""
import numpy as np
from PIL import Image

f0 = np.asarray(Image.open("lab/out/kit/_cur_f0.png").convert("RGB"), dtype=np.int32)
f299 = np.asarray(Image.open("lab/out/kit/_cur_f299.png").convert("RGB"), dtype=np.int32)
d = np.abs(f0 - f299).max(axis=2) > 24
total = int(d.sum())

zones = [
    ("series chip 140-230", 140, 230, 0, 1080),
    ("headline 230-470", 230, 470, 0, 1080),
    ("clock row 470-520", 470, 520, 60, 900),
    ("chip RUN row 540-620", 540, 620, 60, 900),
    ("far figure+ground 620-900", 620, 900, 0, 1080),
    ("chip WALK 900-1000", 900, 1000, 60, 900),
    ("near figure 1000-1250", 1000, 1250, 0, 1080),
    ("captions 1266-1440", 1266, 1440, 0, 1080),
    ("foreground 1460-1920", 1460, 1920, 0, 1080),
]
acc = 0
for name, y0, y1, x0, x1 in zones:
    s = int(d[y0:y1, x0:x1].sum())
    acc += s
    print("%-30s %7d  %5.1f%%" % (name, s, s / total * 100))
print("%-30s %7d  %5.1f%%  total %d" % ("explained", acc, acc / total * 100, total))
print("fraction of whole frame: %.4f" % (total / d.size))
