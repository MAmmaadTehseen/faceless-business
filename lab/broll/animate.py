"""lab/broll/animate.py: animation-only shots for explain Shorts (EV sprint 2, 2026-12-11).

Owner: "animation only, no stock videos". Every shot is a still drawn by LunaRoute's free image model
(qwen-image-2512, Apache 2.0) in ONE stylised 3D-animation look, checked by LunaRoute's vision model against the
facts, then turned into real camera motion: Depth Anything V2 Small (Apache 2.0) estimates near/far, and each frame
is re-projected so near things move more than far things (dolly in, orbit, crane, push-pan): 2.5D parallax.
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

W, H, FPS = 1080, 1920, 30
STYLE = ("stylised 3D animated film still, cinematic lighting, rich colour, soft volumetric light, clean shapes, "
         "high detail, vertical 9:16 composition, subject centred with breathing room, no text, no letters, no logos, "
         "no watermark, no real person's face")


def _lr(path: str, body: dict | None = None, timeout: float = 180):
    base = os.environ.get("LUNAROUTE_BASE_URL") or "https://gw.lunaroute.com"
    req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": "Bearer " + os.environ["LUNAROUTE_API_KEY"],
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def generate(prompt: str, dst: Path, model: str = "qwen-image-2512", tries: int = 6) -> Path:
    """One 768x1344 image from LunaRoute (free). Retries transient errors."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    last = None
    for k in range(tries):
        try:
            d = json.loads(_lr("/v1/images/generations", {"model": model, "prompt": f"{prompt}. {STYLE}",
                                                          "size": "768x1344", "n": 1}))["data"][0]
            if d.get("b64_json"):
                dst.write_bytes(base64.b64decode(d["b64_json"]))
            else:
                req = urllib.request.Request(d["url"], headers={"Authorization": "Bearer " + os.environ["LUNAROUTE_API_KEY"]})
                with urllib.request.urlopen(req, timeout=120) as r:
                    dst.write_bytes(r.read())
            Image.open(dst).verify()
            return dst
        except Exception as e:
            last = e
            time.sleep(min(60, 8 * (k + 1)))   # LunaRoute images return 504 under load: back off
    raise RuntimeError(f"image generation failed: {last}")


_DEPTH = None


def depth(img: Path) -> np.ndarray:
    """Relative depth, 0 = far .. 1 = near, at the image's size (Depth Anything V2 Small, CPU)."""
    global _DEPTH
    if _DEPTH is None:
        from transformers import pipeline
        _DEPTH = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=-1)
    im = Image.open(img).convert("RGB")
    d = np.asarray(_DEPTH(im)["depth"], dtype=np.float32)
    d = np.asarray(Image.fromarray(d).resize(im.size, Image.BILINEAR), dtype=np.float32)
    d = (d - d.min()) / max(1e-6, float(d.max() - d.min()))
    return d


def _ease(t: np.ndarray | float):
    return 0.5 - 0.5 * np.cos(np.pi * np.clip(t, 0, 1))


MOVES = ("dolly", "orbit", "crane", "push_pan")


def render_clip(img: Path, seconds: float, move: str, dst: Path, strength: float = 1.0) -> Path:
    """2.5D camera move over a still: near pixels shift/scale more than far ones. 1080x1920, 30 fps, no audio."""
    import cv2
    src = Image.open(img).convert("RGB")
    # overscan so edges never show while the camera moves
    ow, oh = int(W * 1.12), int(H * 1.12)
    src = src.resize((ow, oh), Image.LANCZOS)
    rgb = np.asarray(src)
    dp = depth(img)
    dp = cv2.resize(dp, (ow, oh), interpolation=cv2.INTER_LINEAR)
    dp = cv2.GaussianBlur(dp, (0, 0), 6)   # soft depth: fewer tearing artefacts at object edges
    n = max(2, int(round(seconds * FPS)))
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W / 2, H / 2
    ox, oy = (ow - W) / 2, (oh - H) / 2
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                          "-pix_fmt", "yuv420p", str(dst)], stdin=subprocess.PIPE)
    # depth sampled at the output grid's source position (approximation: from the un-moved frame)
    d0 = dp[int(oy):int(oy) + H, int(ox):int(ox) + W]
    for f in range(n):
        u = float(_ease(f / (n - 1)))
        k = strength
        if move == "dolly":        # camera flies in: near things grow faster than far things
            zoom = 1 + 0.10 * k * u * (0.35 + d0)
            sx, sy = 0.0, -14 * k * u
        elif move == "orbit":      # sideways arc: near layers slide against the background
            zoom = 1 + 0.03 * k * u * np.ones_like(d0)
            sx, sy = (-60 + 120 * u) * k, 0.0
        elif move == "crane":      # camera rises: near layers drop faster
            zoom = 1 + 0.04 * k * u * (0.3 + d0)
            sx, sy = 0.0, (50 - 100 * u) * k
        else:                      # push_pan: slow push with a diagonal drift
            zoom = 1 + 0.07 * k * u * (0.4 + d0)
            sx, sy = (40 - 80 * u) * k, (20 - 40 * u) * k
        par = d0 - 0.5            # parallax weight: near positive, far negative
        mx = cx + (xs - cx) / zoom - sx * par * 2 + ox
        my = cy + (ys - cy) / zoom - sy * par * 2 + oy
        frame = cv2.remap(rgb, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        p.stdin.write(frame.tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg failed writing the parallax clip")
    return dst
