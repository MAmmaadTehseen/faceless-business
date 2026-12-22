"""lab/toon/daily.py: today's cartoon Short for one channel, unattended.

  python lab/toon/daily.py --channel leomia|pets --id <id> [--max-usd 0.40] [--tries 4] [--minutes 100]

Tries one episode after another until one is good enough: first the finished episodes in ready.json, then new ones the
writers' room makes up (run.py --episode auto). Everything up to here runs on free LunaRoute models, so trying again
costs nothing. An episode that passes the free judge then goes to the FINAL judge (Claude, owner rule: 75 or higher, no
blocking item), who looks at the vertical Short exactly as it will be posted. One rewrite on the final judge's notes,
then the next episode. Output: lab/out/toon-<id>/{final.mp4,result.json,costs.json,sheet.jpg} + lab/toon/<id>.json.
Nothing is published from here.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
FREE = {"LAB_STEP_TOON_STORY_FB": "lunaroute:glm-5.3", "LAB_STEP_TOON_REPAIR": "lunaroute:glm-5.3",
        "LAB_STEP_TOON_JUDGE": "lunaroute:glm-5.3-vision", "LAB_NO_THINKING": "toon_story_fb,toon_repair,toon_judge"}
FINAL = "anthropic:claude-opus-5-5"
FINAL_WORST_USD = 0.10   # do not start a final verdict that could pass the cap


def load(p: Path, default):
    return json.loads(p.read_text()) if p.exists() else default


def queue(channel: str, tries: int) -> list[dict]:
    """the episodes to try today: finished ones first, then new ones"""
    done = {u.get("episode") for u in load(HERE / f"used_{channel}.json", [])} | set(load(HERE / f"failed_{channel}.json", []))
    R = load(HERE / "ready.json", {})
    ready = [e for e in R.get(channel, []) if e not in done and (HERE / "fixtures" / f"{channel}_{e}.json").exists()]
    q = [{"episode": e, "fixture": f"{channel}_{e}"} for e in ready]
    if not (R.get("write_new") or {}).get(channel, False):
        # 2026-12-17: written episodes passed the free judge 1 time in 34 and the final judge never; when the finished
        # ones are used up the slot is skipped instead of paying the final judge for episodes that cannot pass
        return q[:tries]
    auto = [{"episode": "auto", "fixture": ""}] * tries
    return (q[:max(1, tries - 2)] + auto)[:tries]   # new episodes get a turn too: they are written, doctored and repaired


def hashtags(ep: dict) -> list[str]:
    """two of the episode's own tags, then the ones people really search"""
    own = ["#" + re.sub(r"\W", "", t) for t in ep.get("hashtags", [])]
    generic = ["#cartoon", "#animation", "#comedy"]
    return [t for t in dict.fromkeys(own) if len(t) > 2 and t.lower() not in generic + ["#silentcomedy"]][:2] + generic


def sheet(video: Path, out: Path, n: int = 30, moments: list[float] | None = None) -> None:
    """the posted vertical video as one picture: the frame at 0.5 s, one frame inside every spoken line, evenly spaced
    frames for the action between, the end; time-labelled, in order. Judge 2026-12-15: with 18 evenly spaced frames a
    line often fell between two panels of other characters and Claude ruled "speaker not visible" while the speaker was
    on screen for the whole line."""
    from PIL import Image, ImageDraw, ImageFont
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                               capture_output=True, text=True, check=True).stdout)
    cues = load(out / "cues.json", [])
    # near the END of every line: the subtitle appears word by word, and a panel near the start showed the judge half a
    # line ("I am a grown", "Fear not, small"), so the punchline never reached him (sprint 2026-12-16)
    lines = sorted(c["t"] + max(0.1, float(c.get("dur") or 1.0) * 0.9) for c in cues if c.get("kind") == "say")
    ts = [0.5, dur - 0.4]
    for t in lines + sorted(moments or []):            # every line, then the big moments the free judge also saw
        if len(ts) < n and all(abs(t - u) >= 0.4 for u in ts) and 0.5 < t < dur - 0.4:
            ts.append(t)
    k = 1
    while len(ts) < n and k < 400:                      # fill the biggest gaps with action panels
        ts.sort()
        gap, at = max((b - a, (a + b) / 2) for a, b in zip(ts, ts[1:]))
        if gap < 1.2:
            break
        ts.append(at)
        k += 1
    ts = sorted(ts)[:n]
    w, h, cols = 300, 533, 6
    big = Image.new("RGB", (cols * w, -(-len(ts) // cols) * h), "black")
    try:
        font = ImageFont.truetype(str(LAB.parent / "assets/fonts/ofl/Poppins-ExtraBold.ttf"), 22)
    except OSError:
        font = None
    f = out / "_f.png"
    for i, t in enumerate(ts):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", str(f)], check=True)
        im = Image.open(f).convert("RGB")
        if i == 0:
            im.save(out / "first_second_judge.jpg", quality=88)
        im = im.resize((w, h))
        ImageDraw.Draw(im).text((8, 6), f"{t:.1f}s", fill="white", font=font, stroke_width=3, stroke_fill="black")
        big.paste(im, ((i % cols) * w, (i // cols) * h))
    f.unlink(missing_ok=True)
    big.save(out / "sheet_judge.jpg", quality=86)
    (out / "sheet_times.json").write_text(json.dumps([round(t, 1) for t in ts]))   # run.moments_text points the free judge at these panels


def final_verdict(R, S, ep: dict, src: Path, n: int, spent: float, max_usd: float) -> tuple[dict, list[dict]]:
    out = src / f"final_judge{n}"
    out.mkdir(exist_ok=True)
    shutil.copyfile(src / "cues.json", out / "cues.json")
    moments = [f / 30 for f, lab in load(src / "build.json", {}).get("keyframes", []) if lab not in ("line", "first second", "last frame")]
    sheet(src / "short.mp4", out, moments=moments)
    os.environ["LAB_STEP_TOON_JUDGE"] = FINAL
    try:
        cli = R.Client(out, max_usd=max_usd - spent)
        return R.judge(cli, S, ep, out), load(out / "costs.json", [])
    finally:
        os.environ["LAB_STEP_TOON_JUDGE"] = FREE["LAB_STEP_TOON_JUDGE"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True)
    ap.add_argument("--id", required=True)
    ap.add_argument("--max-usd", type=float, default=0.40)
    ap.add_argument("--tries", type=int, default=4)
    ap.add_argument("--minutes", type=float, default=100, help="start no new episode after this long")
    a = ap.parse_args()
    if str((load(HERE / "ready.json", {}).get("format") or {}).get(a.channel) or "").startswith(("puzzle", "race")):
        # owner 2026-12-22: the cartoon channels post puzzles only (lab/puzzle); 2026-12-23: puzzle and race days alternate
        # ("puzzle+race", lab/puzzle/daily.py and race.py); the story engine stays for later
        return subprocess.run([sys.executable, str(LAB / "puzzle" / "daily.py"), "--channel", a.channel, "--id", a.id,
                               "--max-usd", str(a.max_usd), "--minutes", str(a.minutes)]).returncode
    os.environ.update(FREE)
    sys.path.insert(0, str(HERE))
    import run as R
    import engine
    S = engine.load_series(a.channel)
    used_f, failed_f = HERE / f"used_{a.channel}.json", HERE / f"failed_{a.channel}.json"
    dst = LAB / "out" / f"toon-{a.id}"
    dst.mkdir(parents=True, exist_ok=True)
    costs: list[dict] = []
    rejected: list[dict] = []
    res: dict = {"id": a.id, "channel": a.channel, "pass": False}
    t0 = time.time()
    spent = lambda: sum(float(c.get("usd") or 0) for c in costs)   # noqa: E731
    for n, e in enumerate(queue(a.channel, a.tries), 1):
        if n > 1 and (time.time() - t0) / 60 > a.minutes:
            break
        if spent() + FINAL_WORST_USD > a.max_usd:
            rejected.append({"error": f"budget: {spent():.2f} of {a.max_usd:.2f} USD used"})
            break
        used_before = load(used_f, [])
        eid = f"{a.id}-t{n}"
        print(f"== try {n}: {e['episode']}", flush=True)
        subprocess.run([sys.executable, str(HERE / "run.py"), "--series", a.channel, "--episode", e["episode"], "--id", eid, "--max-usd", "0.01",
                        *(["--fixture", e["fixture"]] if e["fixture"] else [])])
        src = LAB / "out" / f"toon-{eid}"
        r = load(src / "result.json", {"error": "run.py left no result"})
        costs += load(src / "costs.json", [])
        ep = r.get("episode_json") or (load(HERE / "fixtures" / f"{e['fixture']}.json", None) if e["fixture"] else None)
        used_f.write_text(json.dumps(used_before, indent=1, ensure_ascii=False))   # run.py remembers a free pass; only a final pass counts
        why = {"episode": r.get("episode", e["episode"]), "title": r.get("title"), "error": str(r.get("error", ""))[:200],
               "free_score": (r.get("judge") or {}).get("score"), "blocking": ((r.get("judge") or {}).get("blocking") or [])[:2]}
        j = None
        if r.get("pass") and ep:
            try:
                for k in (1, 2):
                    j, c = final_verdict(R, S, ep, src, k, spent(), a.max_usd)
                    costs += c
                    why.update(score=j["score"], blocking=j["blocking"][:3], notes=j.get("notes", "")[:300])
                    print(f"final judge: {j['score']} funny {j['funny']} blocking {j['blocking']}", flush=True)
                    if R.passes(j, True) or k == 2 or spent() + FINAL_WORST_USD > a.max_usd:   # a saved episode is repaired too
                        break
                    cli = R.Client(src, max_usd=0.01)
                    seed = {"id": r["episode"], "seed": r["seed"], "set": ep["set"], "weather": ep["weather"]}
                    ep = R.repair_story(cli, S, seed, used_before, ep, j, {}, r)
                    j = None
                    if not R.TB.build(S["key"], ep, src)["checks"]["_all_ok"]:
                        break
            except Exception as x:  # noqa: BLE001 - this episode is out, the next one may still work
                why["error"], j = f"{type(x).__name__}: {str(x)[:200]}", None
        if j and R.passes(j, True):
            for x, y in (("short.mp4", "final.mp4"), ("final.mp4", "wide.mp4"), ("cues.json", "cues.json")):
                if (src / x).exists():
                    shutil.copyfile(src / x, dst / y)
            last = sorted(src.glob("final_judge*"))[-1]
            shutil.copyfile(last / "sheet_judge.jpg", dst / "sheet.jpg")
            tags = hashtags(ep)
            (HERE / f"{a.id}.json").write_text(json.dumps({"id": a.id, "channel": a.channel, "topic": f"{why['episode']} {ep['title']}".strip(),
                                               "title": ep["title"], "hook": ep.get("hook", ""), "description": ep.get("description") or S["logline"], "hashtags": tags,
                                               "facts": [], "episode": ep}, indent=1, ensure_ascii=False))
            used_f.write_text(json.dumps(used_before + [{"id": a.id, "episode": why["episode"], "title": ep["title"], "gags": ep.get("gags", []),
                                                         "signature": engine.signature(ep)}], indent=1, ensure_ascii=False))
            res.update({"pass": True, "judge": j, "title": ep["title"], "episode": why["episode"], "topic": ep["title"], "checks_pass": True})
            break
        rejected.append(why)
        if e["fixture"] and not why["error"]:   # a finished episode that a judge turned down is not tried again every day
            failed_f.write_text(json.dumps(sorted(set(load(failed_f, [])) | {e["episode"]})))
    if not res["pass"] and not rejected and not queue(a.channel, a.tries):
        res["error"] = "StepFailed: no finished episode left in ready.json and writing new ones is off (ready.json write_new)"
    elif not res["pass"]:
        best = max((x for x in rejected if x.get("score") or x.get("free_score")), key=lambda x: x.get("score") or 0, default={})
        res.update({"error": "StepFailed: no episode passed today", "topic": best.get("title"), "judge": {"score": best.get("score") or best.get("free_score"), "blocking": best.get("blocking", [])}})
    res.update({"rejected": rejected, "usd": round(spent(), 4), "seconds": round(time.time() - t0, 1)})
    (dst / "costs.json").write_text(json.dumps(costs, indent=1))
    (dst / "result.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False))
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
