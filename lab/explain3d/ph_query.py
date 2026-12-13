"""lab/explain3d/ph_query.py: look up Poly Haven (CC0) assets and their 1k file URLs (helper for ASSETS.json).

Usage: python lab/explain3d/ph_query.py hdris name1 name2 ...   |   python lab/explain3d/ph_query.py search hdris office
"""
from __future__ import annotations

import json
import sys
import urllib.request

UA = {"User-Agent": "lab-asset-check/0.1"}


def get(u: str):
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30))


def main() -> None:
    mode = sys.argv[1]
    if mode == "search":
        t, words = sys.argv[2], sys.argv[3:]
        a = get(f"https://api.polyhaven.com/assets?t={t}")
        for k, v in a.items():
            hay = (k + " " + " ".join(v.get("categories", [])) + " " + " ".join(v.get("tags", []))).lower()
            if all(w in hay for w in words):
                print(k, v.get("categories"))
        return
    for name in sys.argv[2:]:
        f = get(f"https://api.polyhaven.com/files/{name}")
        if mode == "hdris":
            x = f["hdri"]["1k"]["hdr"]
            print(json.dumps({"name": name, "url": x["url"], "md5": x.get("md5"), "size": x.get("size")}))
        else:
            out = {"name": name}
            for m in ("Diffuse", "nor_gl", "Rough", "AO"):
                if m in f:
                    x = f[m]["1k"]["jpg"]
                    out[m] = x["url"]
            print(json.dumps(out))


if __name__ == "__main__":
    main()
