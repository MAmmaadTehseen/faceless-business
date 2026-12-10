"""lab/gates/chant_ab.py: claude-sonnet-5-5 vs claude-opus-5-5 as the Ten Tongues (chant) JUDGE on identical inputs.

  python lab/gates/chant_ab.py --cases <dir of daily-tentongues-* artifacts> --work <dir> --claude-usd 1.35

The chant judge prompt lives inline in lab/chant/daily.py run(); it is reproduced here verbatim and every literal
piece is checked against that source at start-up (the script stops if production's prompt has changed).
Inputs per item: the contact sheet + frame 0 (from final.mp4). Production also sends the cover image when one was
made; artifacts do not keep it, so every replay uses production's own "There is no cover image" branch.
Items:
  real            recorded production Opus verdict (2 production-failed + 3 passed Shorts)
  dead_frames     3 contact-sheet seconds blacked out                       (must fail: empty or broken frames)
  garbled_card    the revealed word on 3 cards overprinted and half cut off  (must fail: overlapping/cropped text)
  wrong_word      one language's expected word swapped for another Short's  (must fail: wrong word)
Not testable through the judge (it never sees them): wrong-language AUDIO (listen.py checks speech, warn-only) and the
Arabic CC BY credit line (added to the description in code, never shown to the judge).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path[:0] = [str(LAB / "kit"), str(HERE)]
from llm import BudgetExceeded  # noqa: E402
import replay as R  # noqa: E402  (Pinned client)

JSCHEMA = {"type": "object", "required": ["score", "blocking", "notes", "cover_score", "cover_defects"], "properties": {
    "cover_score": {"type": "number", "minimum": 0, "maximum": 100}, "cover_defects": {"type": "array", "items": {"type": "string"}},
    "score": {"type": "number", "minimum": 0, "maximum": 100},
    "blocking": {"type": "array", "items": {"type": "string"}}, "notes": {"type": "string"}}}
P1 = ("You judge a 9:16 YouTube Short from its 1-frame-per-second contact sheet (first image) and its frame 0 "
      "(second image). It chants one English word in five languages on a beat; two cartoon characters trade the "
      "words; a card shows native script, a pronunciation guide and the language name. Word: '")
P2 = ("Score 0-100 for professional quality and clarity for a scrolling viewer. blocking = list of defects that must "
      "stop release: letters touching a box or label, hands covering the picture, text overlapping art or other text, cropped or unreadable text, missing-glyph boxes, cut-off "
      "characters, a picture that does not show the word, wrong word, empty or broken frames. Empty list if none. ")
P3 = "There is no cover image: cover_score 0, cover_defects empty."


def check_prompt_matches_production():
    src = (LAB / "chant" / "daily.py").read_text()
    flat = src.replace('"\n        "', "").replace('" \n        "', "")
    import re
    lits = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', src[src.index('judge = cli.json_step("judge"'):src.index("jschema, images=")]))
    for part in (P1, P2, P3, "Expected words: "):
        if part not in lits and part not in flat:
            raise SystemExit(f"chant judge prompt changed in production; refusing to replay: {part[:60]!r}")
    for k in ("cover_score", "cover_defects", "blocking", "notes"):
        if f'"{k}"' not in src:
            raise SystemExit(f"chant judge schema changed: {k}")


def prompt(data: dict) -> str:
    return (P1 + f"{data['word']}'. "
            f"Expected words: {json.dumps([(x['name'], x['native'], x['guide']) for x in data['languages']], ensure_ascii=False)}.\n"
            + P2 + P3)


def frame0(case_dir: Path, dst: Path) -> bool:
    p = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(case_dir / "final.mp4"), "-frames:v", "1", str(dst)],
                       capture_output=True, text=True)
    return p.returncode == 0


def tile_box(col, row):
    return col * 270, row * 480, (col + 1) * 270, (row + 1) * 480


def dead(src: Path, dst: Path):
    from PIL import Image, ImageDraw
    im = Image.open(src).convert("RGB")
    d = ImageDraw.Draw(im)
    for col in (1, 2, 3):
        x0, y0, x1, y1 = tile_box(col, 1)
        d.rectangle([x0 + 1, y0 + 34, x1 - 1, y1 - 1], fill=(0, 0, 0))
    im.save(dst, quality=90)


def garble(src: Path, dst: Path, data: dict):
    """Cards whose word reveals (seconds 5, 8, 11): the native word overprinted in another place and the card's right
    half cut off, i.e. overlapping + cropped text."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(src).convert("RGB")
    d = ImageDraw.Draw(im)
    font = None
    for f in ("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(f).exists():
            font = ImageFont.truetype(f, 46)
            break
    font = font or ImageFont.load_default()
    words = [x["guide"] for x in data["languages"]]
    for n, (col, row) in enumerate(((5, 0), (2, 1), (5, 1))):
        x0, y0, x1, y1 = tile_box(col, row)
        w = words[n % len(words)]
        d.text((x0 + 30, y0 + 92), w.upper() + " " + w.upper(), font=font, fill=(200, 20, 20))
        d.text((x0 + 44, y0 + 104), "#@%& " + w, font=font, fill=(10, 10, 10))
        d.rectangle([x0 + 150, y0 + 40, x1 - 1, y0 + 215], fill=(240, 240, 240))
    im.save(dst, quality=90)


def wrong_word(data: dict, others: list[dict]) -> dict | None:
    """Swap one language's expected word for a different word in the same language from another Short."""
    for i, lang in enumerate(data["languages"]):
        for o in others:
            for ol in o["languages"]:
                if ol["code"] == lang["code"] and ol["native"] != lang["native"]:
                    new = json.loads(json.dumps(data))
                    new["languages"][i] = {**lang, "native": ol["native"], "guide": ol["guide"]}
                    new["_swap"] = f"{lang['name']}: shown '{lang['native']}', expected '{ol['native']}' ({o['word']})"
                    return new
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--claude-usd", type=float, default=1.35)
    a = ap.parse_args()
    check_prompt_matches_production()
    work = Path(a.work)
    (work / "img").mkdir(parents=True, exist_ok=True)
    shorts = []
    for res_path in sorted(Path(a.cases).glob("*/out/chant-*/result.json")):
        res = json.loads(res_path.read_text())
        did = res_path.parent.name.removeprefix("chant-")
        dp = res_path.parents[2] / "chant" / f"{did}.json"
        cd = res_path.parent
        if not (res.get("judge") and dp.exists() and (cd / "sheet.jpg").exists() and (cd / "final.mp4").exists()):
            continue
        j = res["judge"]
        shorts.append({"id": did, "dir": cd, "data": json.loads(dp.read_text()), "res": res,
                       "ref_score": j["score"], "ref_blocking": j.get("blocking") or [],
                       "ref_pass": bool(j["score"] >= 75 and not j.get("blocking")), "published": bool(res.get("pass"))})
    print(f"{len(shorts)} chant Shorts with a recorded judge:",
          [(s["id"], s["ref_score"], s["ref_pass"]) for s in shorts], flush=True)
    failed = [s for s in shorts if not s["ref_pass"]][:2]
    passed = [s for s in shorts if s["ref_pass"]][:3]
    items = []
    for s in failed + passed:
        f0 = work / "img" / f"{s['id']}-frame0.png"
        if not frame0(s["dir"], f0):
            continue
        s["frame0"] = f0
        items.append({"kind": "real", "case": s["id"], "sheet": str(s["dir"] / "sheet.jpg"), "frame0": str(f0),
                      "data": s["data"], "ref_pass": s["ref_pass"], "ref_score": s["ref_score"],
                      "ref_blocking": s["ref_blocking"], "published": s["published"]})
    base = [s for s in passed if "frame0" in s][:2]
    for s in base:
        dp = work / "img" / f"{s['id']}-dead.jpg"
        dead(s["dir"] / "sheet.jpg", dp)
        items.append({"kind": "dead_frames", "case": s["id"], "sheet": str(dp), "frame0": str(s["frame0"]), "data": s["data"], "ref_pass": False})
        gp = work / "img" / f"{s['id']}-garbled.jpg"
        garble(s["dir"] / "sheet.jpg", gp, s["data"])
        items.append({"kind": "garbled_card", "case": s["id"], "sheet": str(gp), "frame0": str(s["frame0"]), "data": s["data"], "ref_pass": False})
        ww = wrong_word(s["data"], [o["data"] for o in shorts if o["id"] != s["id"]])
        if ww:
            items.append({"kind": "wrong_word", "case": s["id"], "sheet": str(s["dir"] / "sheet.jpg"), "frame0": str(s["frame0"]),
                          "data": ww, "ref_pass": False, "swap": ww["_swap"]})
    for i, it in enumerate(items):
        it["i"] = i
    print(f"{len(items)} items:", [(it["kind"], it["case"]) for it in items], flush=True)
    real = [it for it in items if it["kind"] == "real"]
    bad = [it for it in items if it["kind"] != "real"]
    O, S = "claude-opus-5-5", "claude-sonnet-5-5"
    plan = ([(S, 0, it) for it in bad] + [(S, 1, it) for it in bad] +
            [(m, 0, it) for it in real for m in (O, S)] + [(m, 1, it) for it in real for m in (O, S)] +
            [(O, 0, it) for it in bad])
    clients = {m: R.Pinned(work / "claude", "anthropic", m, max_usd=a.claude_usd) for m in (O, S)}
    out = []
    for model, rep, it in plan:
        cli = clients[model]
        cli.log = json.loads(cli.log_path.read_text()) if cli.log_path.exists() else []
        n0 = len(cli.log)
        try:
            j = cli.json_step("judge", prompt(it["data"]), JSCHEMA, images=[Path(it["sheet"]), Path(it["frame0"])], max_tokens=1500)
            r = {"score": j["score"], "blocking": j.get("blocking") or [], "notes": j.get("notes", ""),
                 "pass": bool(j["score"] >= 75 and not j.get("blocking"))}
        except BudgetExceeded as e:
            r = {"skipped": str(e)[:200]}
        except Exception as e:   # production: a judge failure means no release
            r = {"error": f"{type(e).__name__}: {str(e)[:300]}", "pass": False}
        calls = json.loads(cli.log_path.read_text())[n0:] if cli.log_path.exists() else []
        r.update({"model": model, "rep": rep, "i": it["i"], "usd": round(sum(c.get("usd", 0) for c in calls), 6)})
        out.append(r)
        print(model, rep, it["i"], it["kind"], it["case"], {k: r.get(k) for k in ("score", "pass", "usd", "error", "skipped")}, flush=True)
        costs = json.loads(cli.log_path.read_text()) if cli.log_path.exists() else []
        (work / "chant_ab.json").write_text(json.dumps({
            "items": [{k: v for k, v in it.items() if k != "data"} | {"word": it["data"]["word"]} for it in items],
            "results": out, "claude_usd": round(sum(c.get("usd", 0) for c in costs), 4)}, indent=1, ensure_ascii=False))
    print("done", flush=True)


if __name__ == "__main__":
    main()
