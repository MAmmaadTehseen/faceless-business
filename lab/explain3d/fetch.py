"""lab/explain3d/fetch.py: download the Explain3D library assets on the runner (never commits binaries).

Poly Haven (CC0 1.0) HDRIs, PBR textures and glTF models listed in lab/explain3d/assets.json, each verified against
Poly Haven's published md5 (a mismatch stops the job). Files land in motion/public/explain3d/ (git-ignored).
The CC0 People3D cast/props (lab/people3d/fetch_assets.py) and the NASA Launch3D textures (lab/motion3d/assets.py)
are fetched by their own scripts; the workflow runs all three.

Usage: python lab/explain3d/fetch.py [--only key1,key2]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DST = REPO / "motion/public/explain3d"


def get(url: str) -> bytes:
    for k in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "faceless-lab-assets/1.0"})
            return urllib.request.urlopen(req, timeout=90).read()
        except Exception as e:  # noqa: BLE001  transient network errors: retry with backoff
            if k == 3:
                raise
            print(f"retry {url}: {e}", flush=True)
            time.sleep(3 * (k + 1))
    raise RuntimeError("unreachable")


def one(rel: str, f: dict) -> int:
    out = DST / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    data = out.read_bytes() if out.exists() else get(f["url"])
    if hashlib.md5(data).hexdigest() != f["md5"]:
        raise SystemExit(f"md5 mismatch for {rel} ({f['url']})")
    out.write_bytes(data)
    return len(data)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    only = {x for x in a.only.split(",") if x}
    man = json.loads((HERE / "assets.json").read_text())
    jobs = []
    for group in ("hdris", "textures", "models"):
        for item in man[group]:
            if only and item["key"] not in only:
                continue
            if item["licence"] != "CC0 1.0":
                sys.exit(f"licence not allowed: {item['key']}")
            jobs += [(rel, f) for rel, f in item["files"].items()]
    DST.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(8) as ex:
        total = sum(ex.map(lambda j: one(*j), jobs))
    # model index for the composition: key -> gltf path
    idx = {m["key"]: m["gltf"] for m in man["models"]}
    (DST / "models.json").write_text(json.dumps(idx))
    print(f"{len(jobs)} files, {total / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
