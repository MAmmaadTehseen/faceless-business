"""lab/puzzle/daily.py: today's puzzle Short for a cartoon channel (Leo & Mia, Biscuit & Pepper), unattended.

  python lab/puzzle/daily.py --channel leomia|pets --id <id> [--max-usd 0.40] [--tries 3] [--minutes 100]

Owner 2026-12-22: the cartoon channels post puzzles only (the 18 Dec puzzle Shorts did best there). Formats alternate by
day: "cups" (follow the item while things in the room change) and "odd" (find the odd one out, three levels). The puzzle
is built from a seed, so its answer is known by construction; no model writes anything. Each try: make -> render ->
automatic checks -> the FINAL judge (Claude, owner rule: 75 or higher, no blocking item) on the frames as posted.
Same outputs as lab/toon/daily.py: lab/out/toon-<id>/{final.mp4,sheet.jpg,result.json,costs.json} + lab/toon/<id>.json.
Nothing is published from here.

Owner 2026-12-23: puzzle day and RACE day alternate (lab/toon/ready.json format "puzzle+race"; Leo & Mia one day
behind Biscuit & Pepper), the race type changes each month (race.py: out, duel, stack, life). A race try that fails
is followed by another race; the last try of a race day is a puzzle, so the slot is rarely lost. format "race:<type>"
forces one race type (tests), "puzzle" or "race" one kind only.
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
sys.path.insert(0, str(LAB / "kit"))
sys.path.insert(0, str(HERE))   # lab/kit has its own build.py: this folder must come first


def _mod(name: str):
    import importlib.util
    spec = importlib.util.spec_from_file_location(f"puzzle_{name}", HERE / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


make = _mod("make")
race = _mod("race")

JUDGE_STEP = "puzzle_judge"
JUDGE_MODEL = "anthropic:claude-opus-5-5"
SHADOW_MIN_DIFF = 0.025
WORST_USD = 0.10   # do not start a judge call that could pass the cap
PASS = 75
SCHEMA = {"type": "object", "required": ["score", "first_second_clear", "fair", "readable", "blocking", "fixes", "notes"],
          "properties": {"score": {"type": "integer"}, "first_second_clear": {"type": "boolean"}, "fair": {"type": "boolean"},
                         "readable": {"type": "boolean"}, "blocking": {"type": "array", "items": {"type": "string"}},
                         "fixes": {"type": "array", "items": {"type": "string"}}, "notes": {"type": "string"}}}


def load(p: Path, default):
    return json.loads(p.read_text()) if p.exists() else default


def formats_today(channel: str, day: dt.date, every: int = 1) -> list[str]:
    """six formats in turn (owner 2026-12-22: not always the cup one); the two channels are three days apart, so they never
    show the same format on the same day. Later tries take the next formats in the list. every=2 on puzzle/race days, so
    the puzzle days alone still walk through all six formats."""
    k = (day.toordinal() // every + (3 if channel == "leomia" else 0)) % len(make.FORMATS)
    return list(make.FORMATS[k:] + make.FORMATS[:k])


def mode_today(channel: str, day: dt.date) -> tuple[str, str | None, int]:
    """("puzzle" | "race", race type, puzzle step) from lab/toon/ready.json format"""
    f = str((load(TOON / "ready.json", {}).get("format") or {}).get(channel) or "puzzle")
    rtype = race.TYPES[(day.year * 12 + day.month - 1) % len(race.TYPES)]   # one race type for a whole month
    if f == "race:test":   # tests only: one try of every race type in one run, none of them posted
        return "race", "test", 1
    if f.startswith("race:") and f[5:] in race.TYPES:
        return "race", f[5:], 1
    if f == "race":
        return "race", rtype, 1
    if f == "puzzle+race":
        racing = (day.toordinal() + (1 if channel == "leomia" else 0)) % 2 == 1
        return ("race" if racing else "puzzle"), rtype, 2
    return "puzzle", None, 1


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
        return errs
    lv, key = ans.get("levels"), sp["answer"]["levels"]
    if sp["scene"] == "odd":
        if ans.get("odd") != [r["odd"] for r in sp["P"]["rounds"]]:
            errs.append("odd ones differ between scene and key")
    elif not isinstance(lv, list) or len(lv) != len(key):
        errs.append("scene and key have a different number of levels")
    elif sp["scene"] == "lines" and [make.NAME[x["who"]] for x in lv] != [k["who"] for k in key]:
        errs.append(f"lines: scene answers {[x['who'] for x in lv]}, key {[k['who'] for k in key]}")
    elif sp["scene"] == "shadow" and [x["answer"] for x in lv] != [k["answer"] for k in key]:
        errs.append(f"shadow: scene answers {[x['answer'] for x in lv]}, key {[k['answer'] for k in key]}")
    elif sp["scene"] == "shadow":
        # every wrong shadow must really be a different shape (share of the right outline's pixels that differ)
        for i, row in enumerate(ans.get("diff") or [[0, 0, 0, 0]] * len(key)):
            weak = [("ABCD"[j], v) for j, v in enumerate(row) if "ABCD"[j] != key[i]["answer"] and v < SHADOW_MIN_DIFF]
            if weak:
                errs.append(f"shadow level {i + 1}: {weak} look almost the same as the real one")
    elif sp["scene"] == "count" and [x["count"] for x in lv] != [k["count"] for k in key]:
        errs.append(f"count: scene counts {[x['count'] for x in lv]}, key {[k['count'] for k in key]}")
    elif sp["scene"] == "spot" and [len(x["diffs"]) for x in lv] != [len(k["changes"]) for k in key]:
        errs.append("spot: number of changes differs between scene and key")
    # each level's voice cue must come after the level before it is over; an answer line must come after its timer
    ends = ans.get("ends") or []
    starts = {i: s for i, s, _ in info["lines"]}
    nxt = ["l2", "l3", "end"] if sp["scene"] == "odd" else ["l2", "end"]
    for k, lid in enumerate(nxt):
        if lid in starts and k < len(ends) and starts[lid] < ends[k] - 0.05:
            errs.append(f"line {lid} starts at {starts[lid]:.2f} s, before level {k + 1} ends at {ends[k]:.2f} s")
    secs = [r["secs"] for r in sp["P"].get("rounds", [])]
    for k, lid in enumerate(["a1", "a2"]):
        if lid in starts and k < len(ends) and k < len(secs) and starts[lid] < ends[k] - (ends[k] - (ends[k - 1] if k else 0)) + secs[k]:
            errs.append(f"answer line {lid} at {starts[lid]:.2f} s comes before the timer ends")
    return errs


def describe(sp: dict) -> str:
    a = sp["answer"]
    if sp["scene"] == "cups":
        return (f"A cup-shuffle puzzle. The {sp['P']['item']} starts under a cup, the cups swap {len(sp['P']['swaps'])} times, "
                f"then the viewer is asked which cup. Answer: cup {a['cup']}. Then the video reveals that while you watched "
                f"the cups, these things changed in the room: {'; '.join(a['changes'])}. The viewer is invited to find them "
                "on a second watch (change blindness, it is meant to be missed on the first watch but plainly visible when you look).")
    if sp["scene"] == "odd":
        return ("A find-the-odd-one-out puzzle in three levels, each a grid of the same character with one different copy, a timer, "
                "then the odd one is circled. Key: " + "; ".join(f"level {x['level']}: {x['who']} at row {x['row']}, column {x['column']}, "
                                                                f"has {x['difference']}" for x in a["levels"]))
    if sp["scene"] == "spot":
        return ("Spot the difference in two levels: two copies of a room with a cast member, the lower picture changed. A timer, then "
                "each change is circled on both pictures. Key: " + "; ".join(f"level {x['level']} ({x['who']}): " + ", ".join(x["changes"]) for x in a["levels"]))
    if sp["scene"] == "lines":
        return ("Tangled lines in two levels: cast heads at the top, items at the bottom, one line from each head winding down to one item. "
                "The question is who gets the highlighted item; after the timer the line from that item is traced in yellow up to the answer. Key: "
                + "; ".join(f"level {x['level']}: the {x['ask']} goes to {x['who']}" for x in a["levels"]))
    if sp["scene"] == "shadow":
        return ("Find the real shadow in two levels: the character in colour at the top, four black shadows A-D below; only one matches, "
                "the others each have one outline change. After the timer the wrong ones are crossed out. Key: "
                + "; ".join(f"level {x['level']} ({x['who']}): {x['answer']} is right; " + ", ".join(f"{k}: {v}" for k, v in x["others"].items()) for x in a["levels"]))
    return ("A counting puzzle in two levels: things float gently around the screen; the viewer counts the asked ones before the timer ends, "
            "then each one gets a number badge. Key: " + "; ".join(f"level {x['level']}: {x['count']} {x['ask'].lower()}" for x in a["levels"]))


def race_checks(sp: dict, info: dict, out: Path) -> list[str]:
    errs = []
    if not (out / "final.mp4").exists() or (out / "final.mp4").stat().st_size < 200_000:
        errs.append("no final.mp4")
    if not 30 <= info["dur"] <= 60:
        errs.append(f"length {info['dur']:.1f} s outside 30-60 s")
    lu = (info.get("loudness") or {}).get("I")
    if lu is None or not -17 <= lu <= -11:
        errs.append(f"loudness {lu} LUFS outside -17..-11")
    ans, key = info.get("answer") or {}, sp["answer"]
    for k, v in key.items():
        if k in ans and ans[k] != v:
            errs.append(f"scene says {k} = {ans[k]}, the key says {v}")
    if not any(k in ans for k in key):
        errs.append("the scene reported no result")
    return errs


def race_judge_prompt(sp: dict, info: dict, channel: str) -> str:
    show = {"pets": "Biscuit & Pepper (a golden dog, a grey cat, Grandpa Sal, Zoe)",
            "leomia": "The Leo & Mia Show (Leo, Mia, Dad, Mum, Waffles the dog)"}[channel]
    return f"""You are the final quality judge for a YouTube Short (vertical, 1080x1920) on the cartoon channel {show}.
It is posted only if you pass it. Viewers decide in the first 1.5 seconds whether to stay.

What the video is: {race.describe(sp)}
It is WORDLESS on purpose: music and sound effects only, no voice. The only words are the title, trait labels, tiny
speech bubbles, the counter, the twist line and the end card. The small cartoon fans at the bottom carry name tags:
viewers' comment names (with @) or "YOU?" on empty ones; that is intended.
Title: {sp['title']}
Length: {info['dur']:.1f} s.

Image 1 is the very first frame. Image 2 is a contact sheet: each panel is labelled with its time and, where the scene
names it, the moment. Look at every panel.

Judge it as a viewer on a phone:
- first_second_clear: does frame one show at once what the race is (title readable, the racers and their labels visible)?
- readable: is every text big enough, inside the frame, not covered, spelled right? Bubbles may be small but must be legible.
- fair: does what is drawn match the description (the winner shown is the one described, numbers agree, the story is
  clear from the pictures alone)?
- Anything broken: characters cut off where they should not be, drawing glitches, empty or black frames, text clashing,
  a face that looks wrong or creepy, the end card missing, anything unkind or unsafe for kids.
Put a problem in "blocking" only if it would embarrass the channel or make the video wrong or confusing.
Score 0-100 for how good and watchable this Short is (75 = good enough to post). "fixes": concrete changes, most
important first. "notes": two sentences at most."""


def judge_prompt(sp: dict, info: dict, channel: str) -> str:
    if sp["scene"].startswith("race_"):
        return race_judge_prompt(sp, info, channel)
    show = {"pets": "Biscuit & Pepper (a golden dog, a grey cat, Grandpa Sal, Zoe)",
            "leomia": "The Leo & Mia Show (Leo, Mia, Dad, Mum, Waffles the dog)"}[channel]
    lines = "\n".join(f"  {s:.1f}-{e:.1f} s: \"{next(x['text'] for x in sp['say'] if x['id'] == i)}\"" for i, s, e in info["lines"])
    what = describe(sp)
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
- fair: does what is drawn match the key (each answer shown on screen is the one in the key; each change, odd one, wrong
  shadow or counted thing really differs or is really there, and can be found at phone size; circles and badges sit on
  the right things)?
- Anything broken: characters cut off where they should not be, drawing glitches, empty or black frames, text clashing,
  a face that looks wrong or creepy, a change that cannot be seen at all, the end card missing.
Put a problem in "blocking" only if it would embarrass the channel or make the puzzle wrong or impossible.
Score 0-100 for how good and watchable this Short is (75 = good enough to post). "fixes": concrete changes, most
important first. "notes": two sentences at most."""


def judge(sp: dict, info: dict, out: Path, channel: str, budget: float) -> dict:
    import llm as R
    # a hold run (daily-new-channels.yml hold=true) routes every judge to LunaRoute: this one too, never Claude
    free = os.environ.get("LAB_STEP_JUDGE", "") if os.environ.get("LAB_STEP_JUDGE", "").startswith("lunaroute:") else ""
    os.environ[f"LAB_STEP_{JUDGE_STEP.upper()}"] = os.environ.get("PUZZLE_JUDGE_MODEL") or free or JUDGE_MODEL
    cli = R.Client(out, max_usd=budget)
    j = cli.json_step(JUDGE_STEP, judge_prompt(sp, info, channel), SCHEMA,
                      images=[out / "first_second_judge.jpg", out / "sheet_judge.jpg"], max_tokens=1600)
    j["blocking"] = [b for b in j.get("blocking", []) if str(b).strip()]
    return j


def passes(j: dict | None) -> bool:
    return bool(j) and j["score"] >= PASS and not j["blocking"] and j.get("fair") is not False


def answer_text(sp: dict) -> str:
    a = sp["answer"]
    if sp["scene"] == "cups":
        return f"ANSWER: the {sp['P']['item']} is under cup {a['cup']}. What changed: " + "; ".join(a["changes"]) + "."
    if sp["scene"] == "odd":
        return "ANSWER: " + "; ".join(f"level {x['level']}: row {x['row']}, column {x['column']} ({x['difference']})" for x in a["levels"]) + "."
    if sp["scene"] == "spot":
        return "ANSWER: " + " | ".join(f"level {x['level']}: " + ", ".join(x["changes"]) for x in a["levels"]) + "."
    if sp["scene"] == "lines":
        return "ANSWER: " + "; ".join(f"level {x['level']}: the {x['ask']} goes to {x['who']}" for x in a["levels"]) + "."
    if sp["scene"] == "shadow":
        return "ANSWER: " + "; ".join(f"level {x['level']}: shadow {x['answer']}" for x in a["levels"]) + "."
    return "ANSWER: " + "; ".join(f"level {x['level']}: {x['count']} {x['ask'].lower()}" for x in a["levels"]) + "."


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True, choices=sorted(make.SHOW))
    ap.add_argument("--id", required=True)
    ap.add_argument("--max-usd", type=float, default=0.40)
    ap.add_argument("--tries", type=int, default=3)
    ap.add_argument("--minutes", type=float, default=100, help="start no new try after this long")
    ap.add_argument("--no-judge", action="store_true", help="render and check only (samples without a model key)")
    a = ap.parse_args()
    build = _mod("build")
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
    mode, rtype, every = mode_today(a.channel, day)
    fmts = formats_today(a.channel, day, every)
    names = race.commenters(a.channel) if mode == "race" else []
    themes = [u.get("theme") or u.get("episode") for u in load(used_f, []) if str(u.get("episode", "")).startswith("race:")]
    print(f"== {a.channel} {day}: {mode}{' ' + rtype if mode == 'race' else ''}; fans: {len(names)} commenter names", flush=True)
    testing = rtype == "test"
    tests: list[dict] = []
    for n in range(1, (len(race.TYPES) if testing else a.tries) + 1):
        if testing:
            rtype = race.TYPES[n - 1]
        if n > 1 and (time.time() - t0) / 60 > a.minutes:
            break
        if not a.no_judge and spent() + WORST_USD > a.max_usd:
            rejected.append({"error": f"budget: {spent():.2f} of {a.max_usd:.2f} USD used"})
            break
        src = LAB / "out" / f"toon-{a.id}-t{n}"
        src.mkdir(parents=True, exist_ok=True)
        racing = mode == "race" and (testing or n < a.tries or a.tries == 1)   # the last try of a race day is a puzzle
        if racing:
            import llm as R
            fmt, kind = f"race_{rtype}", "race"
            sp = race.spec(a.channel, rtype, f"{day.isoformat()}-{n}", themes, names, R.Client(src, max_usd=0.0))
            if f"race:{sp['signature']}" in used:
                sp["signature"] += f"-{day.isoformat()}"
        else:
            fmt, kind = fmts[(n - 1) % len(fmts)], "puzzle"
            sp = pick(a.channel, fmt, day, n, used)
        print(f"== try {n}: {fmt} {sp['signature']} ({sp.get('writer', 'seed')})", flush=True)
        why: dict = {"episode": f"{kind}:{sp['signature']}", "title": sp["title"], "format": fmt}
        try:
            (src / "spec.json").write_text(json.dumps(sp, indent=1, ensure_ascii=False))
            info = build.build(sp, src)
            errs = race_checks(sp, info, src) if racing else checks(sp, info, src)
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
        if testing:   # keep the artifact small: the sheets are what gets reviewed
            tests.append({**why, "passed": passes(j)})
            (src / "final.mp4").unlink(missing_ok=True)
            continue
        if a.no_judge or passes(j):
            shutil.copyfile(src / "final.mp4", dst / "final.mp4")
            shutil.copyfile(src / "sheet_judge.jpg", dst / "sheet.jpg")
            shutil.copyfile(src / "spec.json", dst / "spec.json")
            res.update({"pass": not a.no_judge, "judge": j, "title": sp["title"], "episode": why["episode"], "topic": sp["title"],
                        "checks_pass": True, "puzzle": fmt, "answer": sp["answer"], "kind": kind,
                        "names": sp["P"].get("names", []) if racing else [], "writer": sp.get("writer")})
            if not a.no_judge:
                saved = {"id": a.id, "channel": a.channel, "title": sp["title"], "description": sp["description"],
                         "hashtags": sp["hashtags"], "facts": []}
                if racing:
                    saved.update(topic=f"race {rtype} {sp['episode']['theme']}", hook=sp["P"]["title"], script=race.summary(sp),
                                 race={"type": rtype, "answer": sp["answer"], "names": sp["P"]["names"]})
                else:
                    saved.update(topic=f"puzzle {fmt} {sp['signature'].split(':')[1]}", hook=sp["say"][0]["text"],
                                 script=answer_text(sp), puzzle={"format": fmt, "answer": sp["answer"]})
                (TOON / f"{a.id}.json").write_text(json.dumps(saved, indent=1, ensure_ascii=False))
                used_f.write_text(json.dumps(load(used_f, []) + [{"id": a.id, "episode": why["episode"], "title": sp["title"],
                                                                   "format": fmt, "signature": sp["signature"],
                                                                   **({"theme": sp["episode"]["theme"]} if racing else {})}],
                                             indent=1, ensure_ascii=False))
            break
        rejected.append(why)
    if not res["pass"] and not a.no_judge:
        best = max((x for x in rejected if x.get("score") is not None), key=lambda x: x["score"], default={})
        res.update({"error": f"StepFailed: no {mode} passed today", "topic": best.get("title"),
                    "judge": {"score": best.get("score"), "blocking": best.get("blocking", [])}})
    if testing:
        res.update({"tests": tests, "pass": False, "error": "race:test run (never posted)"})
    res.update({"rejected": rejected, "usd": round(spent(), 4), "seconds": round(time.time() - t0, 1)})
    (dst / "costs.json").write_text(json.dumps(costs, indent=1))
    (dst / "result.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False)[:3000])
    return 0 if res["pass"] or (a.no_judge and "judge" in res) else 1


if __name__ == "__main__":
    sys.exit(main())
