"""Code-generated motion graphics: Pillow frames piped into ffmpeg (growth log 2026-11-24, round 6).

Each graphic is a function draw(progress) -> PIL image, where progress runs 0 -> 1 over the
animation (eased), then holds at 1 with a slow push-in so the freeze detector never sees a still
frame. Free on GitHub runners: Pillow + ffmpeg only, no browser, no GPU, no model calls.
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Callable

from PIL import Image

FPS = 30


def ease(t: float) -> float:
    """Ease-out cubic: fast start, soft landing."""
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def animate(draw: Callable[[float], Image.Image], sec: float, size: tuple[int, int], out: Path,
            anim_sec: float = 1.0, push: float = 0.04) -> Path:
    """Render `draw` over `sec` seconds: progress eases 0->1 over anim_sec, then holds while the
    frame pushes in by `push` (fraction of the frame) across the whole clip."""
    w, h = size
    frames = max(1, round(sec * FPS))
    anim = max(1, round(min(anim_sec, sec * 0.8) * FPS))
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
                             "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(out)],
                            stdin=subprocess.PIPE)
    last = None
    try:
        for i in range(frames):
            p = ease(i / anim) if i < anim else 1.0
            if p < 1.0 or last is None:
                last = draw(p).convert("RGB")
                if last.size != (w, h):
                    last = last.resize((w, h))
            img = last
            z = 1 + push * i / max(1, frames - 1)
            if z > 1.0005:
                cw, ch = w / z, h / z
                img = last.resize((w, h), Image.BILINEAR, box=((w - cw) / 2, (h - ch) / 2, (w + cw) / 2, (h + ch) / 2))
            proc.stdin.write(img.tobytes())
        proc.stdin.close()
        if proc.wait(timeout=max(60, sec * 10)) != 0:
            raise RuntimeError(f"ffmpeg failed rendering {out.name}")
    except BaseException:
        proc.kill()
        raise
    return out
