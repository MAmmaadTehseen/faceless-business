"""lab/broll/animate.py: animation-only shots for explain Shorts (EV sprint 2, 2026-12-11).

Owner: "animation only, no stock videos". Every shot is a still drawn by LunaRoute's free image model
(qwen-image-2512, Apache 2.0) in ONE stylised 3D-animation look, checked by LunaRoute's vision model against the
facts, then turned into real camera motion: Depth Anything V2 Small (Apache 2.0) estimates near/far, and each frame
is re-projected so near things move more than far things (dolly in, orbit, crane, push-pan): 2.5D parallax.
"""
from __future__ import annotations

import base64
import json
import math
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
# Sprint 5 (2026-12-11): the plan picks a move that ACTS the narrated verb, and an optional particle effect.
ACT_MOVES = ("push_in", "pull_back", "orbit_left", "orbit_right", "crane_up", "crane_down", "impact", "rise", "fall",
             "spin", "drift")
FX = ("none", "dust", "sparks", "embers", "smoke", "steam", "bubbles", "snow", "stars", "debris", "spray", "rain",
      "pollen", "sand")


def _camera(move: str, u: float, f: int, n: int, k: float, d0: np.ndarray, rng: np.random.Generator):
    """(zoom map, sx, sy, rot_deg, shake_x, shake_y) for frame f. Larger than Sprint 4 (owner: pictures must move)."""
    one = np.ones_like(d0)
    shx = shy = rot = 0.0
    if move in ("dolly", "push_in"):         # camera flies in: near things grow much faster than far things
        zoom, sx, sy = 1 + 0.22 * k * u * (0.25 + d0), 0.0, -22 * k * u
    elif move == "pull_back":                # starts close on the subject and pulls back to reveal the scene
        zoom, sx, sy = 1.02 + 0.22 * k * (1 - u) * (0.25 + d0), 0.0, 18 * k * u
    elif move in ("orbit", "orbit_left", "orbit_right"):   # sideways arc: near layers slide hard against the far ones
        s = -1 if move == "orbit_right" else 1
        zoom, sx, sy = 1.05 + 0.06 * k * u * one, s * (-80 + 160 * u) * k, 0.0
        rot = s * (-1.2 + 2.4 * u) * k
    elif move in ("crane", "crane_up", "rise"):   # camera (or subject) rises
        zoom, sx, sy = 1 + 0.08 * k * u * (0.3 + d0), 0.0, (90 - 180 * u) * k
    elif move in ("crane_down", "fall"):
        zoom, sx, sy = 1 + 0.08 * k * u * (0.3 + d0), 0.0, (-90 + 180 * u) * k
    elif move == "impact":                   # a hit: hard punch-in over 6 frames, decaying shake, then a slow push
        t = f / max(1, n - 1)
        punch = max(0.0, 1 - f / 6.0)
        zoom = (1 + 0.10 * k * u * (0.3 + d0)) * (1 + 0.10 * k * punch)
        sx, sy = 0.0, -10 * k * u
        decay = math.exp(-5 * t)
        shx, shy = float(rng.normal(0, 18 * k * decay)), float(rng.normal(0, 18 * k * decay))
    elif move == "spin":                     # slow roll around the subject (things in space, gears, wheels)
        zoom, sx, sy = 1.08 + 0.10 * k * u * (0.3 + d0), 0.0, 0.0
        rot = (-6 + 12 * u) * k
    else:                                    # drift / push_pan: push with a diagonal drift
        zoom = 1 + 0.12 * k * u * (0.4 + d0)
        sx, sy = (70 - 140 * u) * k, (35 - 70 * u) * k
    return zoom, sx, sy, rot, shx, shy


class Particles:
    """Cheap depth-aware particles drawn over the moved picture (dust in light, sparks, bubbles, snow ...)."""
    SPEC = {   # count, size px (near), vx, vy (px/frame, near), colour, additive, blur, alpha
        "dust": (160, 5, 0.4, -0.25, (255, 236, 200), False, 2, 0.55),
        "pollen": (140, 6, 0.8, -0.3, (255, 230, 150), False, 2, 0.6),
        "sand": (260, 3, 5.0, 0.6, (225, 190, 140), False, 1, 0.6),
        "sparks": (90, 4, 1.5, -6.0, (255, 190, 90), True, 1, 1.0),
        "embers": (110, 5, 0.8, -2.2, (255, 140, 50), True, 2, 0.9),
        "smoke": (36, 70, 0.6, -1.0, (190, 190, 195), False, 25, 0.22),
        "steam": (40, 60, 0.3, -2.0, (240, 240, 245), False, 22, 0.25),
        "bubbles": (90, 9, 0.3, -3.0, (210, 240, 255), False, 1, 0.55),
        "snow": (220, 6, 0.6, 2.2, (255, 255, 255), False, 2, 0.8),
        "rain": (260, 3, -1.2, 26.0, (200, 210, 230), False, 1, 0.45),
        "stars": (130, 3, 0.0, 0.0, (255, 255, 255), True, 1, 0.9),
        "debris": (70, 8, 3.0, 4.0, (150, 140, 130), False, 1, 0.9),
        "spray": (200, 4, 0.0, -5.0, (220, 240, 255), False, 1, 0.7),
    }

    def __init__(self, kind: str, seed: int):
        self.kind = kind
        self.on = kind in self.SPEC
        if not self.on:
            return
        r = np.random.default_rng(seed)
        n, *_ = self.SPEC[kind]
        self.x, self.y = r.uniform(0, W, n), r.uniform(0, H, n)
        self.z = r.uniform(0.25, 1.0, n)          # 1 = near (bigger, faster)
        self.ph = r.uniform(0, 2 * np.pi, n)
        if kind == "spray":                       # a burst from the lower middle
            self.x, self.y = r.normal(W / 2, 120, n), r.uniform(H * 0.55, H * 0.8, n)
            self.vx = r.normal(0, 7, n)
        else:
            self.vx = None

    def draw(self, frame: np.ndarray, f: int, cam_sx: float, cam_sy: float) -> np.ndarray:
        if not self.on:
            return frame
        import cv2
        n, size, vx, vy, col, add, blur, alpha = self.SPEC[self.kind]
        x = self.x + ((self.vx if self.vx is not None else vx) + 0.6 * np.sin(self.ph + f / 11)) * f * self.z \
            - cam_sx * self.z * 0.9
        y = self.y + vy * f * self.z + (0.25 * f * f * self.z if self.kind == "spray" else 0) - cam_sy * self.z * 0.9
        x, y = np.mod(x, W), np.mod(y, H)
        layer = np.zeros((H, W), np.float32)
        tw = 0.6 + 0.4 * np.sin(self.ph + f / 5) if self.kind == "stars" else np.ones_like(self.z)
        for xi, yi, zi, ti in zip(x, y, self.z, tw):
            r = max(1, int(size * zi))
            if self.kind == "rain":
                cv2.line(layer, (int(xi), int(yi)), (int(xi + vx * 2), int(yi + 30 * zi)), float(ti), max(1, r // 2))
            elif self.kind == "sparks":
                cv2.line(layer, (int(xi), int(yi)), (int(xi - vx * 3), int(yi + 14 * zi)), float(ti), r)
            else:
                cv2.circle(layer, (int(xi), int(yi)), r, float(ti), -1, lineType=cv2.LINE_AA)
        if blur > 1:
            layer = cv2.GaussianBlur(layer, (0, 0), blur)
        a = (layer * alpha)[..., None]
        c = np.array(col, np.float32)[None, None, :]
        out = frame.astype(np.float32)
        out = out + a * c if add else out * (1 - a) + a * c
        return np.clip(out, 0, 255).astype(np.uint8)


def render_clip(img: Path, seconds: float, move: str, dst: Path, strength: float = 1.4, fx: str = "none",
                seed: int = 0) -> Path:
    """2.5D camera move over a still: near pixels shift/scale more than far ones, plus optional particles.
    1080x1920, 30 fps, no audio. Sprint 5: stronger moves (default strength 1.4), act-the-verb moves, particles."""
    import cv2
    src = Image.open(img).convert("RGB")
    # overscan so edges never show while the camera moves
    ow, oh = int(W * 1.18), int(H * 1.18)
    src = src.resize((ow, oh), Image.LANCZOS)
    rgb = np.asarray(src)
    dp = depth(img)
    dp = cv2.resize(dp, (ow, oh), interpolation=cv2.INTER_LINEAR)
    # soft depth: fewer tearing artefacts at object edges. Sprint 6: sigma 6 folded steep depth edges over themselves
    # during strong crane/fall moves (a barn owl's face showed twice); sigma 22 keeps the parallax without the fold
    dp = cv2.GaussianBlur(dp, (0, 0), 22)
    n = max(2, int(round(seconds * FPS)))
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W / 2, H / 2
    ox, oy = (ow - W) / 2, (oh - H) / 2
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                          "-pix_fmt", "yuv420p", str(dst)], stdin=subprocess.PIPE)
    # depth sampled at the output grid's source position (approximation: from the un-moved frame)
    d0 = dp[int(oy):int(oy) + H, int(ox):int(ox) + W]
    par = d0 - 0.5            # parallax weight: near positive, far negative
    rng = np.random.default_rng(seed)
    parts = Particles(fx, seed)
    for f in range(n):
        u = float(_ease(f / (n - 1)))
        zoom, sx, sy, rot, shx, shy = _camera(move, u, f, n, strength, d0, rng)
        dx, dy = xs - cx, ys - cy
        if rot:
            a = math.radians(rot)
            dx, dy = dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)
        mx = cx + dx / zoom - sx * par * 2.2 + shx + ox
        my = cy + dy / zoom - sy * par * 2.2 + shy + oy
        frame = cv2.remap(rgb, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        frame = parts.draw(frame, f, sx * u, sy * u)
        p.stdin.write(frame.tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg failed writing the parallax clip")
    return dst
