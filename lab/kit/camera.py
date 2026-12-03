"""lab/kit/camera.py: the camera rig (kit-art s6), computed per frame in Python.

Python owns the camera so the collision check sees exactly what the render shows.
The TSX side only applies the arrays (kit/world.tsx camTransform / toScreen).
"""
from __future__ import annotations

import math


def _ease(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 0.5 - 0.5 * math.cos(math.pi * t)


def _rand(seed: str, *idx: int) -> float:
    h = 2166136261
    for ch in f"{seed}:{','.join(map(str, idx))}":
        h = ((h ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    return h / 2**32


def camera(n: int, seam: int, seed: str, shakes=(), whips=(), pushes=(), dim=None,
           drift=0.04, punch=0.06) -> dict:
    """pushes: [(at, len, zoom, cx, cy, hold, back)]; dim: (at, len, until) zooms to 0.96.
    Returns arrays {zoom, cx, cy, dx, dy} (len n). The last `seam` frames return to frame 0."""
    out = {k: [] for k in ("zoom", "cx", "cy", "dx", "dy")}
    for f in range(n):
        z = 1 + drift * f / max(1, n - 1)
        z *= 1 + punch * (1 - _ease(f / 12))
        cx, cy = 540.0, 960.0
        for at, ln, zm, px, py, hold, back in pushes:
            a = _ease((f - at) / ln) * (1 - _ease((f - at - ln - hold) / back))
            z *= 1 + (zm - 1) * a
            cx += (px - 540) * a
            cy += (py - 960) * a
        if dim:
            at, ln, until = dim
            a = _ease((f - at) / ln) * (1 - _ease((f - until) / 18) if until else 1)
            z *= 1 - 0.04 * a
        dx = 6 * math.sin(f / 240 * 2 * math.pi)
        dy = 0.0
        for s in shakes:
            k = f - s
            if 0 <= k < 8:
                amp = 10 * 0.7 ** k
                ang = _rand(seed, s, k) * 2 * math.pi
                dx += amp * math.cos(ang)
                dy += amp * math.sin(ang)
        for w in whips:
            k = f - w
            if 0 <= k < 8:
                dx += 40 * math.sin(k / 8 * math.pi) * (1 if k < 4 else -0.6)
        s = _ease((f - (n - seam)) / (seam - 1))
        z0 = (1 + punch)
        z = z + (z0 - z) * s
        cx += (540 - cx) * s
        cy += (960 - cy) * s
        dx0 = 0.0
        dx = dx + (dx0 - dx) * s
        dy *= 1 - s
        for k, v in zip(out, (z, cx, cy, dx, dy)):
            out[k].append(round(v, 4))
    return out


def to_screen(cam: dict, f: int, x: float, y: float) -> tuple[float, float]:
    z = cam["zoom"][f]
    return 540 + cam["dx"][f] + (x - cam["cx"][f]) * z, 960 + cam["dy"][f] + (y - cam["cy"][f]) * z
