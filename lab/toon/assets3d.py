"""lab/toon/assets3d.py: the CC0 Poly Haven models and textures that dress the 3D cartoon sets (owner 2026-12-13:
"the objects are not very good, work on them in detail, see the 3D work"). Same source and rules as the Explain3D
library (lab/explain3d/LICENSES.md): Poly Haven only, CC0 1.0, md5-checked, downloaded on the runner, never committed.

  python lab/toon/assets3d.py build    # (dev) ask the Poly Haven API for 1k file URLs + md5s -> lab/toon/assets3d.json
  python lab/toon/assets3d.py fetch    # (runner) download into motion/public/toon3d/ and write models.json
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DST = REPO / "motion/public/toon3d"
MAN = HERE / "assets3d.json"
UA = {"User-Agent": "faceless-lab-assets/1.0"}

# key -> Poly Haven id, what it is in the cartoon
MODELS = {
    "sofa": ("sofa_02", "living room sofa (the sofa surface the cast sits/stands on)"),
    "coffee_table": ("CoffeeTable_01", "coffee table in front of the sofa"),
    "tv": ("Television_01", "the television"),
    "tv_stand": ("ClassicConsole_01", "the TV stand"),
    "shelf": ("Shelf_01", "wall shelf with books"),
    "plant": ("potted_plant_01", "potted plant"),
    "plant2": ("potted_plant_02", "potted plant"),
    "wall_clock": ("wall_clock", "wall clock"),
    "pillows": ("throw_pillows_01", "sofa cushions"),
    "armchair": ("ArmChair_01", "armchair"),
    "lamp": ("modern_ceiling_lamp_01", "ceiling lamp"),
    "picture": ("hanging_picture_frame_01", "picture on the wall"),
    "picture2": ("hanging_picture_frame_02", "picture on the wall"),
    "basket": ("wicker_basket_01", "toy basket"),
    "duck": ("rubber_duck_toy", "toy on the floor"),
    "box": ("cardboard_box_01", "the cardboard box prop"),
    "vase": ("ceramic_vase_01", "the vase prop"),
    "bucket": ("wooden_bucket_01", "the bucket prop"),
    "ball": ("football", "ball (yard dressing)"),
    "bench": ("painted_wooden_bench", "garden / playground bench"),
    "picnic": ("wooden_picnic_table", "picnic table in the yard"),
    "tree": ("island_tree_01", "tree"),
    "tree2": ("island_tree_02", "tree"),
    "bush": ("fern_02", "fern bush"),
    "gnome": ("garden_gnome", "garden gnome (yard gag dressing)"),
    "hose_reel": ("garden_hose_wall_mounted_01", "hose reel on the house wall"),
    "trash": ("metal_trash_can", "bin"),
    "flower": ("flower_gazania", "flowers"),
    "boots": ("rubber_boots", "boots by the door"),
}
TEXTURES = {
    "floor_wood": ("laminate_floor_02", "living room floor"),
    "wall_beige": ("beige_wall_001", "living room walls"),
    "grass": ("forrest_ground_01", "yard / playground ground"),
    "brick": ("brick_wall_04", "school / house wall"),
    "wood_fence": ("wood_table_001", "fence planks"),
}


def get(url: str) -> bytes:
    for k in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90).read()
        except Exception as e:  # noqa: BLE001  transient network errors: retry with backoff
            if k == 3:
                raise
            print(f"retry {url}: {e}", flush=True)
            time.sleep(3 * (k + 1))
    raise RuntimeError("unreachable")


def build() -> None:
    info = json.loads(get("https://api.polyhaven.com/assets?t=all"))
    out = {"_note": "Poly Haven CC0 1.0 assets for the 3D cartoon sets (lab/toon/assets3d.py). md5 = Poly Haven's.",
           "models": [], "textures": []}
    for key, (pid, use) in MODELS.items():
        f = json.loads(get(f"https://api.polyhaven.com/files/{pid}"))["gltf"]["1k"]["gltf"]
        files = {f"{key}/{pid}_1k.gltf": {"url": f["url"], "md5": f["md5"]}}
        for rel, inc in f.get("include", {}).items():
            files[f"{key}/{rel}"] = {"url": inc["url"], "md5": inc["md5"]}
        out["models"].append({"key": key, "id": pid, "use": use, "licence": "CC0 1.0",
                              "author": ", ".join(info.get(pid, {}).get("authors", {})),
                              "page": f"https://polyhaven.com/a/{pid}", "gltf": f"{key}/{pid}_1k.gltf", "files": files})
    for key, (pid, use) in TEXTURES.items():
        f = json.loads(get(f"https://api.polyhaven.com/files/{pid}"))
        files = {}
        for src, suf in (("Diffuse", "diff"), ("nor_gl", "nor"), ("Rough", "rough")):
            if src in f:
                x = f[src]["1k"]["jpg"]
                files[f"{key}_{suf}.jpg"] = {"url": x["url"], "md5": x["md5"]}
        out["textures"].append({"key": key, "id": pid, "use": use, "licence": "CC0 1.0",
                                "author": ", ".join(info.get(pid, {}).get("authors", {})),
                                "page": f"https://polyhaven.com/a/{pid}", "files": files})
    MAN.write_text(json.dumps(out, indent=1) + "\n")
    print(f"{len(out['models'])} models, {len(out['textures'])} textures -> {MAN}")


def one(rel: str, f: dict) -> int:
    out = DST / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    data = out.read_bytes() if out.exists() else get(f["url"])
    if hashlib.md5(data).hexdigest() != f["md5"]:
        raise SystemExit(f"md5 mismatch for {rel} ({f['url']})")
    out.write_bytes(data)
    return len(data)


def fetch() -> None:
    man = json.loads(MAN.read_text())
    jobs = []
    for item in man["models"] + man["textures"]:
        if item["licence"] != "CC0 1.0":
            sys.exit(f"licence not allowed: {item['key']}")
        jobs += list(item["files"].items())
    DST.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(8) as ex:
        total = sum(ex.map(lambda j: one(*j), jobs))
    (DST / "models.json").write_text(json.dumps({m["key"]: m["gltf"] for m in man["models"]}))
    print(f"{len(jobs)} files, {total / 1e6:.1f} MB")


if __name__ == "__main__":
    {"build": build, "fetch": fetch}[sys.argv[1]]()
