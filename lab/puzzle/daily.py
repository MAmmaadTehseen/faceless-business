"""lab/puzzle/daily.py: today's puzzle Short for a cartoon channel (Leo & Mia, Biscuit & Pepper), unattended.

  python lab/puzzle/daily.py --channel leomia|pets --id <id> [--max-usd 0.40] [--tries 3] [--minutes 100]

Owner 2026-12-22: the cartoon channels post puzzles only (the 18 Dec puzzle Shorts did best there). Formats alternate by
day: "cups" (follow the item while things in the room change) and "odd" (find the odd one out, three levels). The puzzle
is built from a seed, so its answer is known by construction; no model writes anything. Each try: make -> render ->
automatic checks -> the FINAL judge (Claude, owner rule: 75 or higher, no blocking item) on the frames as posted.
Same outputs as lab/toon/daily.py: lab/out/toon-<id>/{final.mp4,sheet.jpg,result.json,costs.json} + lab/toon/<id>.json.
Nothing is published from here.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
TOON = LAB / "toon"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(LAB / "kit"))
import make  # noqa: E402

JUDGE_STEP = "puzzle_judge"
JUDGE_MODEL = "anthropic:claude-opus-5-5"
WORST_USD = 0.10   # do not start a judge call that could pass the cap
PASS = 75
SCHEMA = {"type": "object", "required": ["score", "first_second_clear", "fair", "readable", "blocking", "fixes", "notes"],
          "properties": {"score": {"type": "integer"}, "first_second_clear": {"type": "boolean"}, "fair": {"type": "boolean"},
                         "readable": {"type": "boolean"}, "blocking": {"type": "array", "items": {"type": "string"}},
                         "fixes": {"type": "array", "items": {"type": "string"}}, "notes": {"type": "string"}}}


def load(p: Path, default):
    return json.loads(p.read_text()) if p.exists() else default


def formats_today(channel: str, day: dt.date) -> list[str]:
    """the two channels never show the same format on the same day; tomorrow they swap"""
    k = (day.toordinal() + (1 if channel == "leomia" else 0)) % 2
    return [make.FORMATS[k], make.FORMATS[1 - k]]


def pick(channel: str, fmt: str, day: dt.date, n: int, used: set[str]) -> dict:
    for j in range(40):
        sp = make.spec(channel, fmt, f"{day.isoformat()}-{n}-{j}")
        if f"puzzle:{sp['signature']}" not in used:
            return sp
    return sp


def checks(sp: dict, info: dict, out: Path) -> list[str]:
    """things a machine can see for sure, before anyone pays to look"""
    errs = []
    if not (out / "final.mp4").exists() or (out / "final.mp4").stat().st_size < 200_000:
        errs.append("no final.mp4")
    if not 15 <= info["dur"] <= 45:
        errs.append(f"length {info['dur']:.1f} s outside 15-45 s")
    said = {i for i, _, _ in info["lines"]}
    missing = [ln["id"] for ln in sp["say"] if ln["id"] not in said]
    if missing:
        errs.append(f"voice lines missing: {missing}")
    if info["lines"] and max(e for _, _, e in info["lines"]) > info["dur"] - 0.3:
        errs.append("voice runs past the end")
    first = min((s for _, s, _ in info["lines"]), default=9)
    if first > 0.5:
        errs.append(f"first word at {first:.2f} s (hook must start at once)")
    lu = (info.get("loudness") or {}).get("I")
    if lu is None or not -17 <= lu <= -11:
        errs.append(f"loudness {lu} LUFS outside -17..-11")
    ans = info.get("answer") or {}
    if sp["scene"] == "cups":
        if ans.get("cup") != sp["answer"]["cup"]:
            errs.append(f"scene says cup {ans.get('cup')}, the key says {sp['answer']['cup']}")
        if ans.get("changes") != len(sp["answer"]["changes"]):
            errs.append("number of changes differs between scene and key")
    else:
        if ans.get("odd") != [r["odd"] for r in sp["P"]["rounds"]]:
            errs.append("odd ones differ between scene and key")
        # each level's voice cue must come after the level before it is over
        ends = ans.get("ends") or []
        starts = {i: s for i, s, _ in info["lines"]}
        for lid, k in (("l2", 0), ("l3", 1), ("end", 2)):
            if lid in starts and k < len(ends) and starts[lid] < ends[k] - 0.05:
                errs.append(f"line {lid} starts at {starts[lid]:.2f} s, before level {k + 1} ends at {ends[k]:.2f} s")
    return errs


def judge_prompt(sp: dict, info: dict, channel: str) -> str:
    show = {"pets": "Biscuit & Pepper (a golden dog, a grey cat, Grandpa Sal, Zoe)",
            "leomia": "The Leo & Mia Show (Leo, Mia, Dad, Mum, Waffles the dog)"}[channel]
    lines = "\n".join(f"  {s:.1f}-{e:.1f} s: \"{next(x['text'] for x in sp['say'] if x['id'] == i)}\"" for i, s, e in info["lines"])
    if sp["scene"] == "cups":
        what = (f"A cup-shuffle puzzle. The {sp['P']['item']} starts under a cup, the cups swap {len(sp['P']['swaps'])} times, "
                f"then the viewer is asked which cup. Answer: cup {sp['answer']['cup']}. Then the video reveals that while you watched "
                f"the cups, these things changed in the room: {'; '.join(sp['answer']['changes'])}. The viewer is invited to find them "
                "on a second watch (change blindness, it is meant to be missed on the first watch but plainly visible when you look).")
    else:
        what = ("A find-the-odd-one-out puzzle in three levels, each a grid of the same character with one different copy, a timer, "
                "then the odd one is circled. Key: " + "; ".join(f"level {a['level']}: {a['who']} at row {a['row']}, column {a['column']}, "
                                                                f"has {a['difference']}" for a in sp["answer"]["levels"]))
    return f"""You are the final quality judge for a YouTube Short (vertical, 1080x1920) on the cartoon channel {show}.
It is posted only if you pass it. Viewers decide in the first 1.5 seconds whether to stay.

What the video is: {what}
Title: {sp['title']}
Voice lines:
{lines}
Length: {info['dur']:.1f} s.

Image 1 is the very first frame. Image 2 is a contact sheet: each panel is labelled with its time and, where the scene
names it, the moment (for example "paint before" / "paint after", "level 2 answer", "reveal"). Look at every panel.

Judge it as a viewer on a phone:
- first_second_clear: does frame one show at once what the game is (the text and the thing to watch are readable)?
- readable: is every text big, inside the frame, not overlapping anything, spelled right?
- fair: does what is drawn match the key (the item really ends under cup {sp['answer'].get('cup', '-')}; each change differs
  between its before/after panels; each odd one really differs and the circle is on it; the difference is findable at phone size)?
- Anything broken: characters cut off where they should not be, drawing glitches, empty or black frames, text clashing,
  a face that looks wrong or creepy, a change that cannot be seen at all, the end card missing.
Put a problem in "blocking" only if it would embarrass the channel or make the puzzle wrong or impossible.
Score 0-100 for how good and watchable this Short is (75 = good enough to post). "fixes": concrete changes, most
important first. "notes": two sentences at most."""


def judge(sp: dict, info: dict, out: Path, channel: str, budget: float) -> dict:
    import llm as R
    os.environ[f"LAB_STEP_{JUDGE_STEP.upper()}"] = os.environ.get("PUZZLE_JUDGE_MODEL") or JUDGE_MODEL
    cli = R.Client(out, max_usd=budget)
    j = cli.json_step(JUDGE_STEP, judge_prompt(sp, info, channel), SCHEMA,
                      images=[out / "first_second_judge.jpg", out / "sheet_judge.jpg"], max_tokens=1600)
    j["blocking"] = [b for b in j.get("blocking", []) if str(b).strip()]
    return j


def passes(j: dict | None) -> bool:
    return bool(j) and j["score"] >= PASS and not j["blocking"] and j.get("fair") is not False


def answer_text(sp: dict) -> str:
    if sp["scene"] == "cups":
        return (f"ANSWER: the {sp['P']['item']} is under cup {sp['answer']['cup']}. What changed: "
                + "; ".join(sp["answer"]["changes"]) + ".")
    return "ANSWER: " + "; ".join(f"level {a['level']}: row {a['row']}, column {a['column']} ({a['difference']})" for a in sp["answer"]["levels"]) + "."


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True, choices=sorted(make.SHOW))
    ap.add_argument("--id", required=True)
    ap.add_argument("--max-usd", type=float, default=0.40)
    ap.add_argument("--tries", type=int, default=3)
    ap.add_argument("--minutes", type=float, default=100, help="start no new try after this long")
    ap.add_argument("--no-judge", action="store_true", help="render and check only (samples without a model key)")
    a = ap.parse_args()
    import build
    build.ensure_browser()
    used_f = TOON / f"used_{a.channel}.json"
    used = {u.get("episode") for u in load(used_f, [])}
    dst = LAB / "out" / f"toon-{a.id}"
    dst.mkdir(parents=True, exist_ok=True)
    costs: list[dict] = []
    rejected: list[dict] = []
    res: dict = {"id": a.id, "channel": a.channel, "pass": False, "format": "puzzle"}
    t0, day = time.time(), dt.datetime.now(dt.timezone.utc).date()
    spent = lambda: sum(float(c.get("usd") or 0) for c in costs)   # noqa: E731
    fmts = formats_today(a.channel, day)
    for n in range(1, a.tries + 1):
        if n > 1 and (time.time() - t0) / 60 > a.minutes:
            break
        if not a.no_judge and spent() + WORST_USD > a.max_usd:
            rejected.append({"error": f"budget: {spent():.2f} of {a.max_usd:.2f} USD used"})
            break
        fmt = fmts[(n - 1) % 2]
        sp = pick(a.channel, fmt, day, n, used)
        src = LAB / "out" / f"toon-{a.id}-t{n}"
        print(f"== try {n}: {fmt} {sp['signature']}", flush=True)
        why: dict = {"episode": f"puzzle:{sp['signature']}", "title": sp["title"], "format": fmt}
        try:
            src.mkdir(parents=True, exist_ok=True)
            (src / "spec.json").write_text(json.dumps(sp, indent=1, ensure_ascii=False))
            info = build.build(sp, src)
            errs = checks(sp, info, src)
            if errs:
                why["error"] = "checks: " + "; ".join(errs)[:300]
                print(why["error"], flush=True)
                rejected.append(why)
                continue
            if a.no_judge:
                j = {"score": None, "blocking": [], "notes": "not judged (--no-judge)"}
            else:
                j = judge(sp, info, src, a.channel, a.max_usd - spent())
            costs += load(src / "costs.json", [])
            why.update(score=j["score"], blocking=j["blocking"][:3], notes=str(j.get("notes", ""))[:300], fixes=j.get("fixes", [])[:4])
            print(f"judge: {j['score']} blocking {j['blocking']} fixes {j.get('fixes', [])[:3]}", flush=True)
        except Exception as x:  # noqa: BLE001 - this try is out, the next seed may still work
            costs += load(src / "costs.json", [])
            why["error"] = f"{type(x).__name__}: {str(x)[:300]}"
            print(why["error"], flush=True)
            rejected.append(why)
            continue
        if a.no_judge or passes(j):
            shutil.copyfile(src / "final.mp4", dst / "final.mp4")
            shutil.copyfile(src / "sheet_judge.jpg", dst / "sheet.jpg")
            shutil.copyfile(src / "spec.json", dst / "spec.json")
            res.update({"pass": not a.no_judge, "judge": j, "title": sp["title"], "episode": why["episode"], "topic": sp["title"],
                        "checks_pass": True, "puzzle": fmt, "answer": sp["answer"]})
            if not a.no_judge:
                (TOON / f"{a.id}.json").write_text(json.dumps({
                    "id": a.id, "channel": a.channel, "topic": f"puzzle {fmt} {sp['signature'].split(':')[1]}", "title": sp["title"],
                    "hook": sp["say"][0]["text"], "description": sp["description"], "hashtags": sp["hashtags"], "facts": [],
                    "script": answer_text(sp), "puzzle": {"format": fmt, "answer": sp["answer"]}}, indent=1, ensure_ascii=False))
                used_f.write_text(json.dumps(load(used_f, []) + [{"id": a.id, "episode": why["episode"], "title": sp["title"],
                                                                   "format": fmt, "signature": sp["signature"]}], indent=1, ensure_ascii=False))
            break
        rejected.append(why)
    if not res["pass"] and not a.no_judge:
        best = max((x for x in rejected if x.get("score") is not None), key=lambda x: x["score"], default={})
        res.update({"error": "StepFailed: no puzzle passed today", "topic": best.get("title"),
                    "judge": {"score": best.get("score"), "blocking": best.get("blocking", [])}})
    res.update({"rejected": rejected, "usd": round(spent(), 4), "seconds": round(time.time() - t0, 1)})
    (dst / "costs.json").write_text(json.dumps(costs, indent=1))
    (dst / "result.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False)[:3000])
    return 0 if res["pass"] or (a.no_judge and "judge" in res) else 1


if __name__ == "__main__":
    sys.exit(main())
