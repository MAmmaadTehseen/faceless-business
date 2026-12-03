"""Check chip presence in several frames (one-off diagnostic)."""
import subprocess

import numpy as np
from PIL import Image

for n in (3, 10, 30, 60):
    vf = "select=eq(n\\," + str(n) + ")"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", "lab/out/kit/final.mp4",
         "-vf", vf, "-frames:v", "1", f"lab/out/kit/_ff{n}.png"],
        check=True)
    img = np.asarray(Image.open(f"lab/out/kit/_ff{n}.png").convert("RGB"), dtype=np.int32)
    bright = img.max(axis=2) > 120
    print(n, "bright px y120-260:", int(bright[120:260, :].sum()))
