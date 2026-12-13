"""lab/explain3d/build_manifest.py: write lab/explain3d/assets.json from the Poly Haven API (CC0 only).

Poly Haven (polyhaven.com/license): every HDRI, texture and model is CC0 1.0. The manifest pins every file's URL and
md5 (as published by the API), so lab/explain3d/fetch.py on the runner fails loudly if an upstream file changes.
Run on the laptop only to (re)build the manifest; it downloads nothing but the small API JSON.

Usage: python lab/explain3d/build_manifest.py
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
UA = {"User-Agent": "lab-asset-check/0.1"}

# key -> (poly haven id, what it is used for)
HDRIS = {
    "office": ("blender_institute", "office set: soft interior bounce light"),
    "home": ("lythwood_room", "home set: warm living-room window light"),
    "night": ("hotel_room", "home set at night: lamp-lit interior"),
    "lab": ("aerodynamics_workshop", "lab / workshop set: cool skylight + practicals"),
    "street": ("potsdamer_platz", "street set: overcast city daylight"),
    "nature": ("kloofendal_48d_partly_cloudy_puresky", "nature set: open sky"),
    "courtyard": ("bellapais_abbey_cloister", "courtyard set: warm stone cloister light"),
    "oldroom": ("cowboy_town_hall", "historic interior set (newsroom, print shop)"),
}
TEXTURES = {
    "floor_laminate": ("laminate_floor_02", "office floor"),
    "floor_parquet": ("herringbone_parquet", "home floor"),
    "floor_concrete": ("brushed_concrete", "lab floor"),
    "floor_oldwood": ("old_wood_floor", "historic interior floor"),
    "floor_sandstone": ("red_sandstone_tiles", "courtyard floor"),
    "wall_beige": ("beige_wall_001", "interior walls"),
    "wall_sandstone": ("large_sandstone_blocks", "courtyard walls and arches"),
    "wall_brick": ("brick_wall_04", "street facades"),
    "ground_asphalt": ("asphalt_02", "street road"),
    "ground_grass": ("forrest_ground_01", "nature ground"),
    "wood_table": ("wood_table_001", "table tops"),
    "plaster": ("plastered_wall_02", "historic house facades, bakery walls"),
    "timber": ("medieval_wood", "timber beams of historic houses"),
    "roof_tiles": ("clay_roof_tiles", "historic roofs"),
    "cobble": ("cobblestone_floor_01", "historic streets and markets"),
    "castle_wall": ("castle_brick_07", "city walls and parapets"),
    "oak_planks": ("oak_wood_planks", "bakery / market floors and counters"),
    "oven_brick": ("red_brick", "bread oven"),
    "linen": ("fabric_pattern_07", "market awnings and cloths"),
}
MODELS = {
    "desk": ("metal_office_desk", "office desk"),
    "laptop": ("classic_laptop", "laptop on a desk"),
    "chair": ("SchoolChair_01", "desk chair"),
    "armchair": ("modern_arm_chair_01", "living room armchair"),
    "sofa": ("Sofa_01", "living room sofa"),
    "plant": ("potted_plant_01", "office / home plant"),
    "plant2": ("potted_plant_02", "office / home plant"),
    "lamp": ("desk_lamp_arm_01", "desk lamp"),
    "wall_clock": ("wall_clock", "wall clock (hands animated in code)"),
    "microwave": ("vintage_microwave", "microwave oven"),
    "bed": ("old_bed_frame", "bed"),
    "pillows": ("throw_pillows_01", "pillows / cushions"),
    "books": ("book_encyclopedia_set_01", "books on a shelf"),
    "bookshelf": ("wooden_bookshelf_worn", "bookshelf"),
    "chemistry": ("chemistry_set", "lab bench glassware"),
    "microscope": ("industrial_microscope", "lab microscope"),
    "box": ("cardboard_box_01", "cardboard box to carry"),
    "street_lamp": ("street_lamp_01", "street lamp"),
    "elephant": ("carved_wooden_elephant", "carved elephant (Islam Heritage elephant clock body)"),
    "brass_pot": ("brass_pot_01", "brass vessel"),
    "lantern": ("brass_diya_lantern", "brass lantern"),
    "chalkboard": ("standing_chalkboard_01", "standing chalkboard"),
    "notepads": ("office_notepads", "notepads on a desk"),
    "coffee_table": ("CoffeeTable_01", "coffee table"),
    "table": ("wooden_table_02", "wooden table"),
    "fern": ("fern_02", "fern (nature, home)"),
    "shrub": ("shrub_01", "shrub (nature, street)"),
    "crate": ("wooden_crate_01", "wooden crate"),
    "jug": ("jug_01", "jug"),
    "bowl": ("wooden_bowl_01", "bowl (food)"),
    "vase": ("ceramic_vase_01", "ceramic vase"),
    "cabinet": ("drawer_cabinet", "drawer cabinet"),
    "shelves": ("steel_frame_shelves_01", "lab shelves"),
    "side_table": ("side_table_01", "bedside table"),
    "kettle": ("vintage_electric_kettle", "kitchen kettle"),
    "stove": ("electric_stove", "kitchen stove"),
    "croissant": ("croissant", "croissant (food)"),
    "barrel": ("Barrel_01", "wooden barrel (historic sets)"),
    "oil_lamp": ("vintage_oil_lamp", "oil lamp (historic interiors)"),
    "tea_set": ("tea_set_01", "tea set on a cafe table"),
    "bulb": ("lightbulb_01", "light bulb (generic 'bulb' object)"),
    "castle_door": ("large_castle_door", "city gate door"),
    "buns": ("hamburger_buns", "bread rolls on a market stall"),
}


def get(u: str):
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60))


def main() -> None:
    info = get("https://api.polyhaven.com/assets")
    out = {"_note": ("Every asset of the Explain3D library that is downloaded on the runner (lab/explain3d/fetch.py). "
                     "All from Poly Haven, licence CC0 1.0 (polyhaven.com/license): free for any use, no credit "
                     "required. md5 values are Poly Haven's published checksums; a mismatch stops the render."),
           "hdris": [], "textures": [], "models": []}
    for key, (pid, use) in HDRIS.items():
        f = get(f"https://api.polyhaven.com/files/{pid}")["hdri"]["1k"]["hdr"]
        out["hdris"].append({"key": key, "id": pid, "use": use, "licence": "CC0 1.0", "author": ", ".join(info[pid]["authors"]),
                             "page": f"https://polyhaven.com/a/{pid}", "files": {f"{key}.hdr": {"url": f["url"], "md5": f["md5"]}}})
    for key, (pid, use) in TEXTURES.items():
        f = get(f"https://api.polyhaven.com/files/{pid}")
        files = {}
        for m, suffix in (("Diffuse", "diff"), ("nor_gl", "nor"), ("Rough", "rough")):
            if m in f:
                x = f[m]["1k"]["jpg"]
                files[f"{key}_{suffix}.jpg"] = {"url": x["url"], "md5": x["md5"]}
        out["textures"].append({"key": key, "id": pid, "use": use, "licence": "CC0 1.0", "author": ", ".join(info[pid]["authors"]),
                                "page": f"https://polyhaven.com/a/{pid}", "files": files})
    for key, (pid, use) in MODELS.items():
        g = get(f"https://api.polyhaven.com/files/{pid}")["gltf"]["1k"]["gltf"]
        files = {f"{key}/{pid}_1k.gltf": {"url": g["url"], "md5": g["md5"]}}
        size = g["size"]
        for rel, x in g["include"].items():
            files[f"{key}/{rel}"] = {"url": x["url"], "md5": x["md5"]}
            size += x["size"]
        out["models"].append({"key": key, "id": pid, "use": use, "licence": "CC0 1.0", "author": ", ".join(info[pid]["authors"]),
                              "page": f"https://polyhaven.com/a/{pid}", "gltf": f"{key}/{pid}_1k.gltf", "bytes": size, "files": files})
    (HERE / "assets.json").write_text(json.dumps(out, indent=1) + "\n")
    print(len(out["hdris"]), "hdris", len(out["textures"]), "textures", len(out["models"]), "models",
          round(sum(m["bytes"] for m in out["models"]) / 1e6, 1), "MB of models")


if __name__ == "__main__":
    main()
