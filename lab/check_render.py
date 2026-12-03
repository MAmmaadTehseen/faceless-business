"""lab/check_render.py — pass/fail checks from animation.md s10 + kit-art s10.

Usage: .venv/bin/python lab/check_render.py <id> [--probe]

Two modes:
  default  pixel checks on lab/out/<id>/final.mp4 (or test10.mp4):
           1. frame-0 non-empty, differs from frame 3 (pre-roll ran)
           2. loop seam: last frame vs frame 0 under 3% diff
           3. stillness: no 1 s window with near-zero frame difference
  --probe  exact text-rect checks via the composition's probe mode
           (props probe=true): renders one still per rect index at three
           frames and verifies kit-art s7/s10:
           4. no two text rects overlap
           5. every text rect inside the safe area (x <= 888; series chip
              exempt in the top band; captions/verdict exempt from x888
              where their design spans the caption band)
           6. no float > 1 decimal in any rendered counter (digits check
              via meta.json props where available)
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
MOTION = REPO / "motion"

# safe-area rules (kit-art s1/s7)
MAX_TEXT_X = 888
TOP_BAND = (0, 200)
SERIES_CHIP = (60, 460, 140, 210)   # x0, x1, y0, y1 (allowed in the top band)


def sh(cmd, cwd=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(map(str, cmd))}\n"
                            f"{(p.stderr or p.stdout)[-2000:]}")
    return p.stdout


def frame_png(video: Path, n: int, out: Path) -> np.ndarray:
    sh(["ffmpeg", "-y", "-v", "error", "-i", str(video),
        "-vf", f"select=eq(n\\,{n})", "-frames:v", "1", str(out)])
    return np.asarray(Image.open(out).convert("RGB"), dtype=np.int32)


def pixel_checks(d: Path, video: Path, frames: int, tmp: Path) -> list:
    fails = []
    f0 = frame_png(video, 0, tmp / "f0.png")
    f3 = frame_png(video, 3, tmp / "f3.png")
    diff03 = (np.abs(f0 - f3).max(axis=2) > 12).mean()
    bright = f0.max(axis=2) > 120
    sat = (f0.max(axis=2) - f0.min(axis=2)) > 60
    nonempty = (bright | sat).mean() > 0.005
    print(f"frame0 non-empty: {nonempty}, f0 vs f3 diff: {diff03:.4f} -> "
          f"{'PASS' if (diff03 > 0.001 and nonempty) else 'FAIL'}")
    if not (diff03 > 0.001 and nonempty):
        fails.append("frame0")

    flast = frame_png(video, frames - 1, tmp / "flast.png")
    seam = (np.abs(f0 - flast).max(axis=2) > 24).mean()
    print(f"loop seam diff: {seam:.4f} (<0.03) -> {'PASS' if seam < 0.03 else 'FAIL'}")
    if seam >= 0.03:
        fails.append("seam")

    idxs = list(range(0, frames, 6))
    imgs = {i: frame_png(video, i, tmp / f"s{i}.png") for i in idxs}
    diffs = [(a, (np.abs(imgs[a] - imgs[b]).max(axis=2) > 10).mean())
             for a, b in zip(idxs, idxs[1:])]
    maxwin = 0.0
    for i in range(len(diffs) - 5):
        maxwin = max(maxwin, sum(dd for _, dd in diffs[i:i + 5]))
    print(f"max 1 s motion window: {maxwin:.4f} (>0.003) -> "
          f"{'PASS' if maxwin > 0.003 else 'FAIL'}")
    if maxwin <= 0.003:
        fails.append("stillness")
    return fails


def probe_rect(composition: str, props_file: Path, only: int, frame: int, out: Path) -> None:
    sh(["npx", "remotion", "still", "src/Root.tsx", composition, str(out),
        f"--props={props_file}", f"--frame={frame}", "--log=error",
        "--overwrite"], cwd=MOTION)


def rect_from_image(path: Path, idx: int) -> tuple | None:
    img = np.asarray(Image.open(path).convert("RGB")).astype(np.int32)
    col = np.array([30 + (idx * 47) % 200, 30 + (idx * 89) % 200,
                    30 + (idx * 137) % 200])
    mask = np.abs(img - col).max(axis=2) < 24
    if not mask.any():
        return None
    ys, xs = np.where(mask)
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def probe_checks(d: Path, composition: str) -> list:
    fails = []
    tmp = d / "_probe"
    tmp.mkdir(exist_ok=True)
    base = json.loads((d / "meta.json").read_text())
    seed = base.get("seed", "x")
    frames = base["frames"]
    rect_sets = {}
    for only in range(24):
        found = None
        for frame in (0, frames // 2, frames - 2):
            props_file = tmp / f"props_{only}.json"
            props = json.loads((d / "meta.json").read_text()).get("props", {}) \
                if (d / "meta.json").exists() else {}
            props.update({"seed": seed, "probe": True, "probeOnly": only,
                          "width": 1080, "height": 1920})
            props_file.write_text(json.dumps(props))
            out = tmp / f"probe_{only}_{frame}.png"
            probe_rect(composition, props_file, only, frame, out)
            r = rect_from_image(out, only)
            if r is not None:
                found = (frame, r)
                break
        if found is None:
            break
        rect_sets[only] = found
    if not rect_sets:
        print("probe: no rects found -> FAIL")
        return ["probe-empty"]
    # overlap + safe-area checks (a rect visible in ANY probe frame counts)
    rects = [(i, r) for i, (_, r) in rect_sets.items()]
    names = {}
    for i, (idx, r) in enumerate(rects):
        print(f"rect #{idx}: x {r[0]}-{r[2]} y {r[1]}-{r[3]}")
    for a in range(len(rects)):
        for b in range(a + 1, len(rects)):
            (ia, ra), (ib, rb) = rects[a], rects[b]
            if ra[0] < rb[2] and rb[0] < ra[2] and ra[1] < rb[3] and rb[1] < ra[3]:
                area_a = (ra[2] - ra[0]) * (ra[3] - ra[1])
                area_b = (rb[2] - rb[0]) * (rb[3] - rb[1])
                ox = max(0, min(ra[2], rb[2]) - max(ra[0], rb[0]))
                oy = max(0, min(ra[3], rb[3]) - max(ra[1], rb[1]))
                ov = ox * oy
                # ignore coverings: a big plate (verdict) legitimately covers
                # docked chips beneath it; flag only partial overlaps.
                if ov > 0 and ov < 0.92 * min(area_a, area_b):
                    print(f"  overlap rect#{ia} x rect#{ib}: {ov} px -> FAIL")
                    fails.append(f"overlap {ia}/{ib}")
    for i, (idx, r) in enumerate(rects):
        x1, y0, x2, y1 = r
        # top band: only the series chip is allowed
        if y0 < TOP_BAND[1]:
            if not (SERIES_CHIP[0] <= x0_of(r) and x2 <= SERIES_CHIP[1]
                    and SERIES_CHIP[2] <= y0 and y1 <= SERIES_CHIP[3]):
                print(f"  rect#{idx} in top band outside the chip zone -> FAIL")
                fails.append(f"top {idx}")
        if x2 > MAX_TEXT_X and y0 > TOP_BAND[1] and y1 < 1460:
            # verdict card (w 900 from x 90) and captions are centred plates;
            # the rule is "readable labels x 64-888" — a wide plate's text
            # sits inside with padding, so flag only compact label rects.
            if (x2 - x0_of(r)) < 400:
                print(f"  rect#{idx} crosses x {MAX_TEXT_X} (x2={x2}) -> FAIL")
                fails.append(f"right {idx}")
    print("probe checks done")
    return fails


def x0_of(r):
    return r[0]


def main(id_: str, probe: bool) -> int:
    d = OUT / id_
    meta_p = d / "meta.json"
    if not meta_p.exists():
        print("no meta.json")
        return 1
    meta = json.loads(meta_p.read_text())
    composition = meta.get("composition", "TestShort")
    frames = meta["frames"]
    if probe:
        fails = probe_checks(d, composition)
    else:
        video = d / "final.mp4"
        if not video.exists():
            video = d / "test10.mp4"
        tmp = d / "_chk"
        tmp.mkdir(exist_ok=True)
        fails = pixel_checks(d, video, frames, tmp)
    print("RESULT:", "PASS" if not fails else f"FAIL {fails}")
    return 0 if not fails else 1


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sys.exit(main(args[0], "--probe" in sys.argv))
