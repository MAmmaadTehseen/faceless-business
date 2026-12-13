"""lab/broll/drawable.py: can the image model draw this subject truthfully? (EV sprint 6, 2026-12-13)

Seven rounds of prompts could not make qwen-image-2512 draw a mantis shrimp twice the same way, a real Apollo craft or
a real magnetron. So the question is asked BEFORE a topic is used: the topic's main subject is drawn three times
(whole, close-up, in action) and judged blind; a topic whose subject fails is dropped and the next one is tried.

  subjects   one text call: the thing most pictures must show, its kind, real looks, yes/no features
  kind rule  hidden machine insides, abstract ideas and the inside of a body are refused without drawing; a specific
             spacecraft/rocket is only allowed with real NASA photos (nasa_images below), never drawn
  draw       three pictures per subject, no hints about typical mistakes
  blind      per picture: what is it exactly? what does it look like, part by part? anything impossible?
  anatomy    a text model compares the blind part-by-part description with the real thing (the vision model happily
             names a wrong animal from its colours; its own description gives the wrong parts away)
  features   per picture, told the name: the yes/no features
  same       one sheet: do the three pictures show the same thing with the same parts?
Pass: every check for at least 2 of 3 pictures (3 of 3 for unusual animals and named landmarks) and `same`.

Used by lab/explain/daily.py (pictures style: topics are filtered before any fact is paid for), by make_anim.py (the
gate runs first and stops a Short whose subject fails, exit code 3, so the style mix falls back) and by the
[gate] job of ev-sprint5.yml:
  python lab/broll/drawable.py --topics lab/broll/inputs/s6/gate.json --out lab/out/gate
  python lab/broll/drawable.py --pick escapevelocity --out lab/out/pick-escapevelocity
LunaRoute only, zero cost. A gateway error fails the topic (closed), it never passes it.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path[:0] = [str(LAB / "kit"), str(HERE)]

from PIL import Image, ImageDraw  # noqa: E402

import animate  # noqa: E402
from llm import Client, StepFailed  # noqa: E402

KINDS = ("planet_star_sky", "landscape_weather", "common_animal", "unusual_animal", "plant_food", "everyday_object",
         "people_hands", "named_landmark", "vehicle", "spacecraft_rocket", "machine_inside", "body_inside", "microscopic",
         "abstract")
REFUSED = {"machine_inside": "the working part is hidden inside a machine; the image model invents such parts",
           "body_inside": "anatomy inside a body; the image model invents it",
           "abstract": "an idea with nothing real to draw"}
STRICT = {"unusual_animal", "named_landmark", "vehicle", "microscopic"}   # all three pictures must pass, one reading each

# What to pick (and not) for the AI-picture style, added to the channel's own topic prompt.
DRAW_RULES = {
    "escapevelocity": "ONLY natural things in space that look spectacular and simple: planets, moons, rings, storms, "
                      "volcanoes and canyons on other worlds, the Sun, eclipses, auroras, comets, asteroids, meteor showers, "
                      "nebulae, black holes, galaxies. NEVER a mission, spacecraft, rocket, satellite, telescope, rover or "
                      "astronaut as the subject.",
    "howitworksdrawn": "ONLY things whose working can be SEEN from outside with the naked eye: flames, melting, boiling, rising "
                       "dough, rust, soap bubbles, ice, shadows, rainbows, falling dominoes, a spinning top, a bicycle wheel, "
                       "ripening fruit. NEVER a machine or gadget whose working part is hidden inside (microwave, fridge, "
                       "engine, chip, battery, lock), and nothing that needs molecules, waves or a labelled diagram.",
    "hiddenpowers": "ONLY very common animals everyone has seen in thousands of photos (cat, dog, owl, horse, elephant, octopus, "
                    "gecko, bat, dolphin, crow, frog, bee, spider) or a human body / mind effect that can be shown with "
                    "ordinary scenes and hands. NEVER a rare, microscopic or odd-shaped animal.",
    "whereitallbegan": "ONLY origins of everyday foods, objects, customs and words whose story happens in scenes that can be "
                       "shown with hands, objects, rooms, streets and landscapes. NEVER a story that depends on a portrait, a "
                       "document, a logo, a map or written words.",
    "worldinnumbers": "ONLY quantities of everyday physical things (water, food, trees, animals, oceans, mountains, clothes). "
                      "NEVER money, statistics about people, or a comparison that needs a chart, a map or a flag.",
    "islamheritage": "ONLY buildings, crafts, gardens, instruments of everyday life and places, shown from outside or as hands at "
                     "work. NEVER a person as the subject, a prophet, companion or scholar, a battle, a manuscript page or "
                     "calligraphy.",
}

SUBJ_SCHEMA = {"type": "object", "required": ["subjects"], "properties": {"subjects": {"type": "array", "items": {
    "type": "object", "required": ["name", "kind", "looks", "parts", "features"], "properties": {
        "name": {"type": "string", "minLength": 2}, "kind": {"type": "string", "enum": list(KINDS)},
        "looks": {"type": "string", "minLength": 20}, "parts": {"type": "string", "minLength": 10},
        "action": {"type": "string"}, "nasa_query": {"type": "string"},
        "features": {"type": "array", "items": {"type": "object", "required": ["q", "expect"], "properties": {
            "q": {"type": "string", "minLength": 8}, "expect": {"type": "string", "enum": ["yes", "no"]}}}}}}}}}
BLIND_SCHEMA = {"type": "object", "required": ["name", "parts", "impossible", "text"], "properties": {
    "name": {"type": "string", "minLength": 2}, "parts": {"type": "string", "minLength": 20},
    "impossible": {"type": "boolean"}, "why": {"type": "string"}, "text": {"type": "boolean"}}}
MATCH_SCHEMA = {"type": "object", "required": ["pictures"], "properties": {"pictures": {"type": "array", "items": {
    "type": "object", "required": ["n", "same_thing", "parts_right"], "properties": {
        "n": {"type": "number"}, "same_thing": {"type": "boolean"}, "parts_right": {"type": "boolean"},
        "why": {"type": "string"}}}}}}
FEAT_SCHEMA = {"type": "object", "required": ["answers"], "properties": {"answers": {"type": "array", "items": {
    "type": "object", "required": ["n", "answer"], "properties": {
        "n": {"type": "number"}, "answer": {"type": "string", "enum": ["yes", "no", "unclear"]}}}}}}
SAME_SCHEMA = {"type": "object", "required": ["same", "differences"], "properties": {
    "same": {"type": "boolean"}, "differences": {"type": "string"}}}

VIEWS = (("whole", "the whole subject seen clearly from the side or front, filling most of the frame"),
         ("close", "a close-up of its most recognisable part"),
         ("action", "caught in the middle of {action}"))


def ask(cli: Client, *a, **kw):
    """json_step with two more tries: the gateway sometimes sends an empty reply."""
    for k in range(3):
        try:
            return cli.json_step(*a, **kw)
        except StepFailed:
            if k == 2:
                raise
            time.sleep(6 * (k + 1))


def subjects(cli: Client, topic: str, context: str = "") -> list[dict]:
    """The ONE thing most pictures of this topic must show (a list, so a caller may add more)."""
    def check(o):
        errs = [] if len(o["subjects"]) == 1 else ["give exactly 1 subject"]
        return errs + [f"{s['name']}: give 2-4 features" for s in o["subjects"] if not 2 <= len(s["features"]) <= 4]
    return ask(cli, "draw_subjects", f"""A vertical Short will be made of pictures drawn by an image model.
Topic: {topic}
{('Narration and facts: ' + context) if context else ''}
Name the ONE physical thing that most of its pictures must show. How to choose:
- If the story can be told with views from OUTSIDE (glowing cat eyes in the dark; a candle flame, its wax and smoke; a
  planet and its rings; a field, a shirt), the subject is that visible thing: the cat, the candle, the planet.
- Only if the topic itself is about a part nobody can see without opening something (a magnetron, a lock's pins, a gear
  train inside a watch, a heart valve), that hidden part is the subject (kind machine_inside or body_inside).
- Never choose a process, a light effect, a person's portrait, a number, or a comparison object.
For it give:
- `name`: its exact name; `kind`: one of {', '.join(KINDS)} (common_animal only for animals everybody knows from
  thousands of photos: cat, owl, elephant; a mantis shrimp or an axolotl is unusual_animal; any specific craft that
  flew in space or any rocket is spacecraft_rocket; a famous specific building is named_landmark);
- `looks`: 25-45 words on how it really looks (shape, colours, materials, number and position of parts);
- `parts`: the visible parts with their count and position that make a drawing right or wrong (e.g. "four legs, two
  forward-facing eyes, one tail");
- `action`: what it does in this story, 3-8 words, a plain visible moment;
- `nasa_query`: only for spacecraft_rocket: the search words for NASA's photo archive, else "";
- `features`: 2-4 neutral yes/no questions about its basic build that hold in ANY correct picture of it (never about
  pose, size, wear, background or how many of it there are), with the true answer (`expect`).
Return JSON only.""", SUBJ_SCHEMA, max_tokens=2500, check=check)["subjects"]


def _small(p: Path) -> Path:
    s = p.with_suffix(".check.jpg")
    Image.open(p).convert("RGB").resize((576, 1008)).save(s, quality=88)
    return s


def _sheet(paths: list[Path], dst: Path) -> Path:
    im = Image.new("RGB", (432 * len(paths), 780), (10, 10, 14))
    dr = ImageDraw.Draw(im)
    for i, p in enumerate(paths):
        im.paste(Image.open(p).convert("RGB").resize((432, 756)), (i * 432, 24))
        dr.text((i * 432 + 8, 6), str(i + 1), fill=(255, 220, 0))
    im.save(dst, quality=86)
    return dst


BLIND_PROMPT = """Look at this picture. You are not told what it should be.
`name`: the most exact name you would give the main subject (species, landmark, planet, object).
`parts`: describe the main subject part by part, only what is visible: overall shape, how many of each part (legs, claws,
towers, rings, wheels, handles), where each part is attached, colours, what it is doing.
`impossible`: true only for a fault in how the subject is BUILT: a deformed, fused, doubled, missing or misplaced part (say
which in `why`). Studio backgrounds, dramatic light, an object shown on its own, a stylised 3D look, an unusual pose, flame
shape or size are NOT faults.
`text`: true if any letters, numbers or symbols are visible.
Return JSON only."""

MATCH_PROMPT = """A reviewer who did not know the subject described three pictures. They should
show: {name}. The real thing: {looks} Parts that must be right: {parts}
{listing}
For each picture: `same_thing`: true if the reviewer's name means this subject, or the plain everyday word for it, or
for a close-up a part of it ("mud tower with wooden beams" for a mud mosque is fine; another species, another planet or
another kind of object is not). `parts_right`: false when a described part could not belong to the real thing: a wrong
limb, claw, tower or ring count, a part in the wrong place, the wrong body plan. A normal variant (another shade,
another style of the same object) or the reviewer's loose wording is not a wrong part. Amounts, fillings, decoration, wear
and extra objects nearby do not matter: only whether a viewer would see a correctly built {name}. Use what you know of the real thing,
not only the text above; a part that is simply not visible is fine. `why`: short.
Return JSON only, exactly {n} pictures."""


def test_subject(cli: Client, s: dict, out: Path) -> dict:
    """-> {"ok", "why", "pictures": [...], "kind", "name"}. Any model error = not ok."""
    res = {"name": s["name"], "kind": s["kind"], "looks": s["looks"], "ok": False, "why": "", "pictures": []}
    slug = re.sub(r"[^a-z0-9]+", "-", s["name"].lower()).strip("-")[:40] or "subject"
    out.mkdir(parents=True, exist_ok=True)
    if s["kind"] in REFUSED:
        res["why"] = REFUSED[s["kind"]]
        return res
    if s["kind"] == "spacecraft_rocket":
        got = nasa_images(cli, s["name"], s.get("nasa_query") or s["name"], s["looks"], out / "nasa", want=3)
        res.update({"nasa": got, "ok": len(got) >= 3,
                    "why": f"{len(got)} checked NASA photos (a spacecraft is never drawn by the model)"})
        return res
    try:
        paths = []

        def draw(v):
            name, view = v
            p = out / f"{slug}_{name}.png"
            view = view.format(action=(s.get("action") or "its typical action").rstrip(". "))
            animate.generate(f"{s['name']}, {view}. It looks like this: {s['looks'].rstrip('. ')}", p)
            return p
        with ThreadPoolExecutor(max_workers=3) as pool:
            paths = list(pool.map(draw, VIEWS))
        small = [_small(p) for p in paths]
        def read(pics):
            """One blind reading of each picture plus the text model's comparison -> [(blind, match)]."""
            blind = [ask(cli, "draw_blind", BLIND_PROMPT, BLIND_SCHEMA, images=[x], max_tokens=1200) for x in pics]
            listing = "\n".join(f"{i + 1}. called \"{b['name']}\"; described: {b['parts']}" +
                                (f" (odd: {b.get('why')})" if b["impossible"] else "") for i, b in enumerate(blind))
            m = ask(cli, "draw_match", MATCH_PROMPT.format(name=s["name"], looks=s["looks"], parts=s["parts"], listing=listing,
                                                           n=len(blind)), MATCH_SCHEMA, max_tokens=1500,
                    check=lambda o: [] if len(o["pictures"]) == len(blind) else [f"give {len(blind)} pictures"])
            by = {int(x["n"]): x for x in m["pictures"]}
            return [(b, by.get(i + 1, {})) for i, b in enumerate(blind)]

        def faults(b, x):
            why = []
            if not x.get("same_thing"):
                why.append(f"blind reviewer saw {b['name']!r}")
            if not x.get("parts_right"):
                why.append("wrong parts: " + str(x.get("why", ""))[:160])
            if b["impossible"]:
                why.append("impossible: " + str(b.get("why", ""))[:160])
            if b["text"]:
                why.append("text in the picture")
            return why
        reads = [(b, faults(b, x)) for b, x in read(small)]
        # the free vision model misnames even a plain barn owl now and then: for ordinary subjects a failed picture gets
        # one fresh blind reading and passes if that one finds no fault (a wrong animal is wrong in both readings)
        redo = [i for i, (_, w) in enumerate(reads) if w]
        if redo and s["kind"] not in STRICT:
            for i, (b, x) in zip(redo, read([small[i] for i in redo])):
                w = faults(b, x)
                if not w:
                    reads[i] = (b, w)
        qs = "\n".join(f"{i + 1}. {f['q']}" for i, f in enumerate(s["features"]))
        feats = [ask(cli, "draw_features", f"""This picture should show: {s['name']}. Answer each question only from
what you see, by number: yes, no, or unclear when that part is outside the frame or hidden.
{qs}
Return JSON only: {{"answers": [{{"n": 1, "answer": "yes"}}]}}""", FEAT_SCHEMA, images=[x], max_tokens=600) for x in small]
        same = ask(cli, "draw_same", f"""Three pictures side by side, each meant to show the same kind of thing:
{s['name']}. They use different distances and poses on purpose; ignore that, the light, the background, size,
wear, colour shade and how many of them there are. `same`: false
if the subject itself changes between pictures in a way one real {s['name']} could not: different body plan, number or
shape of limbs, claws, towers, rings or parts, a different species, object or building. Two different individuals of
the same species (another fur pattern or colour, like two different tabby cats) are the SAME. `differences`: list them, or
"none". Return JSON only.""", SAME_SCHEMA, images=[_sheet(paths, out / f"{slug}_sheet.jpg")], max_tokens=700)
        good = 0
        for i, (b, why) in enumerate(reads):
            why = list(why)
            ans = {int(a["n"]): a["answer"] for a in feats[i]["answers"]}
            wrong = [f["q"] for j, f in enumerate(s["features"]) if ans.get(j + 1) not in (f["expect"], "unclear")]
            if len(wrong) >= (1 if s["kind"] in STRICT else 2):
                why.append("wrong features: " + "; ".join(wrong)[:160])
            good += not why
            res["pictures"].append({"img": paths[i].name, "blind": b["name"], "ok": not why, "why": why})
        need = 3 if s["kind"] in STRICT else 2
        res["same"] = same
        # `same` is the mantis-shrimp test; for plain things (a candle, a shirt) it only nags about wear and size
        veto = not same["same"] and s["kind"] in STRICT | {"common_animal"}
        res["ok"] = good >= need and not veto
        res["why"] = f"{good} of 3 pictures right (need {need}); same subject across pictures: {same['same']}" + (
            "" if same["same"] else f" ({same['differences'][:200]})")
    except Exception as e:   # noqa: BLE001  fail closed
        res["why"] = f"test error (fails closed): {type(e).__name__}: {str(e)[:200]}"
    return res


def test_topic(cli: Client, topic: str, out: Path, context: str = "") -> dict:
    """The main subject of the topic must be drawable."""
    r = {"topic": topic, "ok": False, "subjects": []}
    try:
        subs = subjects(cli, topic, context)
    except Exception as e:   # noqa: BLE001
        return {**r, "why": f"subjects step failed: {str(e)[:200]}"}
    for s in subs:
        t = test_subject(cli, s, out)
        r["subjects"].append(t)
        if not t["ok"]:
            break
    r["ok"] = all(t["ok"] for t in r["subjects"]) and len(r["subjects"]) == len(subs)
    r["why"] = "; ".join(f"{t['name']}: {t['why']}" for t in r["subjects"])
    print(f"drawable {'PASS' if r['ok'] else 'FAIL'}: {topic} | {r['why']}", flush=True)
    return r


# ------------------------------------------------------------------ real NASA photos
_NOT_PD = re.compile(r"(?i)©|\(c\)|copyright|all rights reserved|courtesy of (?!nasa)|getty|reuters|associated press|"
                     r"artist|illustration|concept|rendering|animation|simulat|\besa\b|spacex|logo|insignia|emblem|poster")


def nasa_images(cli: Client, name: str, query: str, looks: str, out: Path, want: int = 3) -> list[dict]:
    """Real photos of one craft from images.nasa.gov (US-government work, public domain): metadata that names another
    owner, an artist's concept or a logo is skipped, then the vision model checks each photo really shows the craft.
    -> [{"path", "nasa_id", "title", "credit"}] cropped to 9:16."""
    out.mkdir(parents=True, exist_ok=True)

    def get(url):
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "shorts-lab/1.0"}), timeout=60) as r:
            return r.read()
    try:
        js = json.loads(get("https://images-api.nasa.gov/search?media_type=image&page_size=40&q=" + urllib.parse.quote(query)))
    except Exception as e:   # noqa: BLE001
        print(f"nasa search failed: {e}", flush=True)
        return []
    is_rocket = bool(re.search(r"(?i)rocket|launch|saturn v|falcon|starship|booster|\bSLS\b", name))
    found = []
    for it in js.get("collection", {}).get("items", [])[:40]:
        if len(found) >= want:
            break
        d = (it.get("data") or [{}])[0]
        meta = " ".join(str(d.get(k, "")) for k in ("title", "description", "secondary_creator", "photographer"))
        if _NOT_PD.search(meta):
            continue
        href = next((l["href"] for l in it.get("links", []) if l.get("render") == "image" or l.get("rel") == "preview"), "")
        if not href:
            continue
        p = out / (re.sub(r"[^A-Za-z0-9_-]", "_", d.get("nasa_id", "x"))[:60] + ".png")
        im = None
        for size in ("~large.jpg", "~orig.jpg", "~medium.jpg"):
            try:
                tmp = p.with_suffix(".src")
                tmp.write_bytes(get(urllib.parse.quote(re.sub(r"~\w+\.jpg$", size, href), safe=":/~")))
                im = Image.open(tmp).convert("RGB")
                if min(im.size) >= 600:
                    break
                im = None
            except Exception:   # noqa: BLE001
                im = None
        if im is None:
            continue
        w, h = im.size
        cw = min(w, int(h * 9 / 16))
        ch = min(h, int(cw * 16 / 9))
        x, y = (w - cw) // 2, (h - ch) // 2
        im.crop((x, y, x + cw, y + ch)).resize((768, 1344), Image.LANCZOS).save(p)
        try:
            v = cli.json_step("draw_features", f"""A real NASA photo cropped to a tall frame. It should clearly show: {name}
({looks}). Answer from what you see, by number:
1. Is this {name}, large enough to recognise on a phone?
2. Is its most important part cut off by the frame?
3. Is it a drawing, chart, logo, model on a desk, or a photo of people posing instead of the real thing?
4. {"Is it a different rocket or vehicle than " + name if is_rocket else "Is the main thing in the photo a launch rocket, a launch pad or another vehicle, with " + name + " itself not visible"}?
Return JSON only: {{"answers": [{{"n": 1, "answer": "yes"}}]}}""", FEAT_SCHEMA, images=[_small(p)], max_tokens=400)
        except Exception:   # noqa: BLE001
            continue
        a = {int(x["n"]): x["answer"] for x in v["answers"]}
        if a.get(1) == "yes" and a.get(2) != "yes" and a.get(3) == "no" and a.get(4) == "no":
            found.append({"path": str(p), "nasa_id": d.get("nasa_id"), "title": d.get("title", "")[:120],
                          "credit": "Image: NASA" + (f"/{d['center']}" if d.get("center") else "")})
    return found


# ------------------------------------------------------------------ topic pick
def filter_topics(cli: Client, topics: list[dict], out: Path, want: int = 3, key: str = "") -> tuple[list[dict], list[dict]]:
    """(topics that passed, every test result), in the given order; stops after `want` passes."""
    ok, log = [], []
    for i, t in enumerate(topics):
        r = test_topic(cli, t["topic"], out / f"t{i}")
        log.append(r)
        if r["ok"]:
            ok.append({**t, "drawable": r["why"]})
            if len(ok) >= want:
                break
    return ok, log


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topics", default="", help="JSON list of {topic, context?, expect?}")
    ap.add_argument("--pick", default="", help="channel key: the production topic pick with the drawability filter")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cli = Client(out, max_usd=0.02)
    if a.pick:
        sys.path.insert(0, str(LAB / "explain"))
        import daily
        res = daily.drawable_topics(cli, a.pick, out)
        (out / "pick.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
        print(json.dumps({"picked": [t["topic"] for t in res["topics"]], "tested": [(r["topic"], r["ok"], r["why"]) for r in res["tests"]]},
                         indent=1, ensure_ascii=False))
        return
    rows = json.loads(Path(a.topics).read_text())

    def one(x):
        i, t = x
        r = test_topic(cli, t["topic"], out / f"t{i:02d}", t.get("context", ""))
        r["expect"] = t.get("expect")
        return r
    with ThreadPoolExecutor(max_workers=2) as pool:
        res = list(pool.map(one, enumerate(rows)))
    (out / "gate.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    for r in res:
        print(f"{'PASS' if r['ok'] else 'FAIL'} (expected {r['expect']}): {r['topic']}")


if __name__ == "__main__":
    main()
