"""lab/motion3d/assets.py: fetch + prepare the textures the Launch3D shot library needs (runs on GitHub, never locally).

Every asset is public domain NASA imagery, downloaded from a pinned URL; a pinned SHA-256 is verified when set,
otherwise the observed hash is recorded in the manifest (pin it from the manifest after the first run). Files are
converted to compact JPEGs in motion/public/launch3d/ (git-ignored output) and lab/motion3d/ASSETS.json is the
committed record of source + licence.

Usage: python lab/motion3d/assets.py [--out motion/public/launch3d] [--manifest out/manifest.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

from PIL import Image

Image.MAX_IMAGE_PIXELS = None
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
UA = {"User-Agent": "Mozilla/5.0 (compatible; lab-asset-fetch/1.0)"}


def fetch(url: str, dst: Path, tries: int = 2, max_time: int = 900) -> str:
    """curl with a hard deadline per attempt (a slow NASA server once hung urllib for 15+ minutes)."""
    import subprocess
    last = ""
    for k in range(tries):
        p = subprocess.run(["curl", "-4", "-sSL", "--fail", "--connect-timeout", "20", "--max-time", str(max_time), "-A", UA["User-Agent"],
                            "-o", str(dst), url], capture_output=True, text=True)
        if p.returncode == 0 and dst.exists() and dst.stat().st_size > 10000:
            return hashlib.sha256(dst.read_bytes()).hexdigest()
        last = (p.stderr or "").strip()[-300:] or f"exit {p.returncode}"
        time.sleep(3 * (k + 1))
    raise RuntimeError(f"download failed {url}: {last}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(REPO / "motion/public/launch3d"))
    ap.add_argument("--manifest", default="")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tmp = out / "_src"
    tmp.mkdir(exist_ok=True)
    spec = json.loads((HERE / "ASSETS.json").read_text())
    report = []
    for item in spec["textures"]:
        got = None
        for src in item["sources"]:
            p = tmp / (item["name"] + Path(src["url"].split("?")[0]).suffix)
            try:
                sha = fetch(src["url"], p)
            except RuntimeError as e:
                print(e, flush=True)
                continue
            if src.get("sha256") and sha != src["sha256"]:
                print(f"checksum mismatch for {src['url']}: {sha}", flush=True)
                continue
            got = (src, p, sha)
            break
        if got is None:
            if item.get("optional"):
                Image.new("RGB", (64, 32), (0, 0, 0)).save(out / item["file"], quality=90)
                report.append({"name": item["name"], "used": None, "note": "optional, all sources failed: blank"})
                continue
            raise SystemExit(f"no source worked for {item['name']}")
        src, p, sha = got
        im = Image.open(p)
        crop = item.get("crop_lonlat")
        if crop:     # equirectangular map centred on 0 deg longitude: cut out a high-resolution patch
            lon0, lon1, lat0, lat1 = crop
            W0, H0 = im.size
            box = (round((lon0 + 180) / 360 * W0), round((90 - lat1) / 180 * H0), round((lon1 + 180) / 360 * W0), round((90 - lat0) / 180 * H0))
            im = im.crop(box)
        if item.get("bits16"):   # 16-bit elevation -> 8-bit, stretched over this patch only
            import numpy as np
            arr = np.asarray(im, dtype=np.float64)
            lo, hi = np.percentile(arr, 0.3), np.percentile(arr, 99.7)
            im = Image.fromarray(np.clip((arr - lo) / max(hi - lo, 1) * 255, 0, 255).astype(np.uint8), "L")
        im = im.convert("L" if item.get("gray") else "RGB")
        w, h = item.get("size", im.size)
        if im.size != (w, h):
            im = im.resize((w, h), Image.LANCZOS)
        im.save(out / item["file"], quality=item.get("quality", 88), optimize=True)
        report.append({"name": item["name"], "file": item["file"], "used": src["url"], "sha256_observed": sha,
                       "pinned": bool(src.get("sha256")), "licence": src["licence"], "credit": src.get("credit", ""),
                       "bytes_out": (out / item["file"]).stat().st_size, "size": [w, h]})
        print(f"{item['name']}: {src['url']} sha256={sha} -> {item['file']} {w}x{h}", flush=True)
    for f in tmp.iterdir():
        f.unlink()
    tmp.rmdir()
    man = {"generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "textures": report,
           "procedural": spec["procedural"], "rejected": spec.get("rejected", [])}
    if a.manifest:
        Path(a.manifest).parent.mkdir(parents=True, exist_ok=True)
        Path(a.manifest).write_text(json.dumps(man, indent=1))
    print(json.dumps(man, indent=1))


if __name__ == "__main__":
    main()
