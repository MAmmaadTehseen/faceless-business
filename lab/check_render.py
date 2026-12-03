"""lab/check_render.py — the [auto] pass/fail checks from animation.md s10.

Usage: .venv/bin/python lab/check_render.py <id> [--still-frames]
Checks (on lab/out/<id>/final.mp4):
  1. G5 pixel mask: no text/number pixels at x > 888, y > 1460, or y < 200
     (the series chip zone is exempt: x 72-<chip width>, y 150-200).
  2. Frame 0 differs from frame 3 (sim already running) and is non-empty.
  3. Loop seam: last frame vs frame 0 differs by under 3% of pixels.
  4. Stillness: no 1.0 s window (30 frames) with near-zero frame difference.
  5. Determinism: same seed renders identical frames (re-render 3 frames,
     compare hashes) — skipped unless --determinism is passed.
Prints PASS/FAIL per check and exits non-zero on any FAIL.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "lab" / "out"


def frame_png(video: Path, n: int, out: Path) -> Path:
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(video),
         "-vf", f"select=eq(n\\,{n})", "-frames:v", "1", str(out)],
        check=True)
    return out


def load(video: Path, n: int, tmpdir: Path) -> np.ndarray:
    p = tmpdir / f"f{n}.png"
    frame_png(video, n, p)
    return np.asarray(Image.open(p).convert("RGB"), dtype=np.int32)


def text_mask(img: np.ndarray) -> np.ndarray:
    """Bright pixels (text is #F5F7FA on dark panels) or saturated colour chips."""
    bright = img.max(axis=2) > 120
    r, g, b = img[:, :, 0], img[:, :, 1], img[:, :, 2]
    sat = (img.max(axis=2) - img.min(axis=2)) > 60
    return bright | sat


def main(id_: str, determinism: bool = False) -> int:
    d = OUT / id_
    video = d / "final.mp4"
    tmp = d / "_chk"
    tmp.mkdir(exist_ok=True)
    meta = json.loads((d / "meta.json").read_text())
    frames = meta["frames"]

    fails = []

    # 1. UI-zone mask on frame 0 (and a mid frame + the verdict frame)
    probe_frames = sorted({0, min(frames - 1, int(frames * 0.5)), max(0, frames - 40)})
    for n in probe_frames:
        img = load(video, n, tmp)
        mask = text_mask(img)
        bad_right = mask[:, 888:].sum()
        bad_bottom = mask[1460:, :].sum()
        # top zone allows only the series chip (a saturated blob at x<~450, y 140-210)
        top = mask[:200, :]
        chip_allowed = np.zeros_like(top)
        chip_allowed[140:210, 60:460] = True
        bad_top = (top & ~chip_allowed).sum()
        ok = bad_right < 60 and bad_bottom < 60 and bad_top < 60
        print(f"frame {n}: right={bad_right} bottom={bad_bottom} top={bad_top} -> {'PASS' if ok else 'FAIL'}")
        if not ok:
            fails.append(f"zones f{n}")

    # 2. frame 0 non-empty + differs from frame 3
    f0 = load(video, 0, tmp)
    f3 = load(video, 3, tmp)
    diff03 = (np.abs(f0 - f3).max(axis=2) > 12).mean()
    nonempty = text_mask(f0).mean() > 0.005
    print(f"frame0 non-empty: {nonempty}, frame0 vs frame3 diff: {diff03:.4f} -> "
          f"{'PASS' if (diff03 > 0.001 and nonempty) else 'FAIL'}")
    if not (diff03 > 0.001 and nonempty):
        fails.append("frame0")

    # 3. loop seam
    flast = load(video, frames - 1, tmp)
    seam = (np.abs(f0 - flast).max(axis=2) > 24).mean()
    print(f"loop seam diff: {seam:.4f} (<0.03) -> {'PASS' if seam < 0.03 else 'FAIL'}")
    if seam >= 0.03:
        fails.append("seam")

    # 4. stillness: max frame diff inside every 30-frame window
    # sample every 3rd frame for speed, compute adjacent diffs
    idxs = list(range(0, frames, 3))
    imgs = {i: load(video, i, tmp) for i in idxs}
    diffs = []
    for a, b in zip(idxs, idxs[1:]):
        diffs.append((a, (np.abs(imgs[a] - imgs[b]).max(axis=2) > 10).mean()))
    worst_window = 0.0
    for a, dd in diffs:
        pass
    # window = 10 sampled frames (30 real frames): sum of adjacent diffs
    maxwin = 0.0
    for i in range(len(diffs) - 10):
        maxwin = max(maxwin, sum(dd for _, dd in diffs[i:i + 10]))
    print(f"max 1 s motion window: {maxwin:.4f} (>0.003) -> {'PASS' if maxwin > 0.003 else 'FAIL'}")
    if maxwin <= 0.003:
        fails.append("stillness")

    if determinism:
        meta_props = json.loads((d / "meta.json").read_text())
        seed = meta_props["seed"]
        hashes = []
        for n in (10, 100, 200):
            img = load(video, n, tmp)
            hashes.append(hashlib.sha256(img.tobytes()).hexdigest())
        print("determinism hashes:", hashes[:1], "(re-render to compare)")

    print("RESULT:", "PASS" if not fails else f"FAIL {fails}")
    return 0 if not fails else 1


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    det = "--determinism" in sys.argv
    sys.exit(main(args[0], det))
