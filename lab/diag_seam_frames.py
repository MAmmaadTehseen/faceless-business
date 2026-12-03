"""Track seam diff across the final frames (one-off)."""
import subprocess

import numpy as np
from PIL import Image

img0 = np.asarray(Image.open("lab/out/kit/_chk/f0.png").convert("RGB"), dtype=np.int32)
for n in (270, 276, 282, 288, 292, 294, 296, 298, 299):
    vf = "select=eq(n\\," + str(n) + ")"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", "lab/out/kit/final.mp4",
         "-vf", vf, "-frames:v", "1", f"lab/out/kit/_seam{n}.png"], check=True)
    img = np.asarray(Image.open(f"lab/out/kit/_seam{n}.png").convert("RGB"), dtype=np.int32)
    d = (np.abs(img0 - img).max(axis=2) > 24).mean()
    print(n, round(float(d), 4))
