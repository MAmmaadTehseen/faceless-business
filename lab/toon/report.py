"""lab/toon/report.py: one table of toon runs (judge scores + cost per Short) and copies of the videos.

  .venv/bin/python lab/toon/report.py [glob, default 'toon-pilot-*'] [--copy out/toon]

Cost per Short = the sum of that run's model calls (lab/out/toon-<id>/costs.json; GLM rows are 0 USD), i.e. exactly
what `scripts/lab_budget.py log` would write to the `costs` table for it.
"""
import argparse
import json
import shutil
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
REPO = LAB.parent


def rows(pattern: str) -> list[dict]:
    out = []
    for d in sorted((LAB / "out").glob(pattern)):
        rf = d / "result.json"
        if not rf.exists():
            continue
        r = json.loads(rf.read_text())
        costs = json.loads((d / "costs.json").read_text()) if (d / "costs.json").exists() else []
        by_step: dict[str, float] = {}
        for c in costs:
            by_step[c["step"]] = round(by_step.get(c["step"], 0) + c.get("usd", 0), 4)
        tries = [(k.split("_")[1], r[k]) for k in ("judge_first", "judge_repair") if k in r]
        best_tag, best = max(tries, key=lambda x: x[1]["score"]) if tries else (None, None)
        out.append({"id": r.get("id", d.name), "series": r.get("series"), "episode": r.get("episode"), "title": r.get("title"),
                    "pass": bool(r.get("pass")), "usd": round(sum(c.get("usd", 0) for c in costs), 4), "usd_by_step": by_step,
                    "calls": len(costs), "seconds": r.get("seconds"), "error": r.get("error"),
                    "scores": {t: {k: j[k] for k in ("score", "funny", "look", "first_second_clear", "joke_clear")} for t, j in tries},
                    "best": best_tag, "best_score": best["score"] if best else None,
                    "best_video": str(d / f"final_{best_tag}.mp4") if best_tag else None,
                    "judge_saw": best["what_you_see"] if best else None, "judge_notes": best["notes"] if best else None})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pattern", nargs="?", default="toon-pilot-*")
    ap.add_argument("--copy", default="")
    a = ap.parse_args()
    rs = rows(a.pattern)
    if a.copy:
        dst = (REPO / a.copy) if not Path(a.copy).is_absolute() else Path(a.copy)
        dst.mkdir(parents=True, exist_ok=True)
        for r in rs:
            for tag in ("first", "repair"):
                src = LAB / "out" / f"toon-{r['id']}" / f"final_{tag}.mp4"
                if src.exists():
                    shutil.copyfile(src, dst / f"{r['series']}-{r['episode']}-{tag}.mp4")
                sheet = LAB / "out" / f"toon-{r['id']}" / f"sheet_{tag}.jpg"
                if sheet.exists():
                    shutil.copyfile(sheet, dst / f"{r['series']}-{r['episode']}-{tag}-sheet.jpg")
        (dst / "pilot_results.json").write_text(json.dumps(rs, indent=1, ensure_ascii=False))
    print(f"{'series':12} {'episode':10} {'pass':5} {'best':>4} {'funny':>5} {'usd':>6}  title")
    for r in rs:
        b = r["scores"].get(r["best"] or "", {})
        print(f"{r['series'] or '':12} {r['episode'] or '':10} {str(r['pass']):5} {r['best_score'] or '-':>4} {b.get('funny', '-'):>5} "
              f"{r['usd']:>6.3f}  {r['title'] or r['error']}")
    if rs:
        print(f"mean cost per Short: {sum(r['usd'] for r in rs) / len(rs):.3f} USD over {len(rs)} runs")


if __name__ == "__main__":
    main()
