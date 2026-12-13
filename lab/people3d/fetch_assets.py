"""lab/people3d/fetch_assets.py: download every People3D asset at its pinned URL and verify its checksum.

Runs on the GitHub runner (never commits binaries). Fails loudly on any mismatch so a changed upstream file can
never slip into a render. Writes motion/public/people3d/<file> and copies assets.json next to them as the manifest.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DST = REPO / "motion/public/people3d"


def get(url: str) -> bytes:
    for k in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "faceless-lab-assets/1.0"})
            return urllib.request.urlopen(req, timeout=60).read()
        except Exception as e:  # transient network errors: retry with backoff
            if k == 3:
                raise
            print(f"retry {url}: {e}", flush=True)
            time.sleep(3 * (k + 1))
    raise RuntimeError("unreachable")


def main() -> None:
    man = json.loads((HERE / "assets.json").read_text())
    DST.mkdir(parents=True, exist_ok=True)
    total = 0
    for a in man["assets"]:
        out = DST / a["file"]
        if a.get("vendored") and (REPO / a["vendored"]).exists():
            data = (REPO / a["vendored"]).read_bytes()
        else:
            data = out.read_bytes() if out.exists() else get(a["url"])
        if "sha256" in a:
            ok = hashlib.sha256(data).hexdigest() == a["sha256"]
        else:
            ok = hashlib.md5(data).hexdigest() == a["md5"]
        if not ok:
            sys.exit(f"checksum mismatch for {a['key']} ({a['url']})")
        if a["licence"] not in ("CC0 1.0", "Public Domain"):
            sys.exit(f"licence not allowed for {a['key']}: {a['licence']}")
        out.write_bytes(data)
        total += len(data)
        print(f"ok {a['key']:18s} {len(data) / 1024:8.0f} KB  {a['licence']}  {a['author']}")
    shutil.copyfile(HERE / "assets.json", DST / "assets.json")
    print(f"{len(man['assets'])} assets, {total / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
