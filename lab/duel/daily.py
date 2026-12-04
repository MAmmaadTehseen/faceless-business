"""lab/duel/daily.py: data file -> voice -> render -> checks -> AI judge -> result.json. No publishing.

  python lab/duel/daily.py --id rain [--max-usd 0.60]
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path[:0] = [str(LAB / "kit")]
from llm import Client  # noqa: E402

JUDGE = {"type": "object", "required": ["score", "blocking", "notes"], "properties": {
    "score": {"type": "number", "minimum": 0, "maximum": 100},
    "blocking": {"type": "array", "items": {"type": "string"}}, "notes": {"type": "string"}}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", default="rain")
    ap.add_argument("--max-usd", type=float, default=0.60)
    a = ap.parse_args()
    out = LAB / "out" / f"duel-{a.id}"
    out.mkdir(parents=True, exist_ok=True)
    t0, res = time.time(), {"id": a.id, "pass": False}
    cli = Client(out, max_usd=a.max_usd)
    try:
        subprocess.run([sys.executable, str(HERE / "build.py"), a.id, "all"], check=True)
        res["build_seconds"] = round(time.time() - t0, 1)
        checks = json.loads((out / "checks.json").read_text())
        res["checks_pass"] = bool(checks["_all_ok"])
        d = json.loads((HERE / f"{a.id}.json").read_text())
        res["judge"] = cli.json_step("judge", (
            "You judge a 9:16 YouTube Short from its one-frame-per-second contact sheet (first image) and its frame 0 "
            f"(second image). Topic: {d['title']} Verdict it must show: {d['verdict']} Model note: {d['note']}\n"
            "Score 0-100 for professional quality and clarity for a scrolling viewer; 75 is good enough to publish. "
            "blocking = defects that must stop release: overlapping, cropped or unreadable text, numbers that contradict "
            "each other, broken or empty frames, a result a viewer cannot understand. Empty list if none."),
            JUDGE, images=[out / "sheet.jpg", out / "frame0.png"], max_tokens=1500)
        res["pass"] = res["checks_pass"] and res["judge"]["score"] >= 75 and not res["judge"]["blocking"]
    except Exception as e:  # fail loudly, but always write result.json
        res["error"] = f"{type(e).__name__}: {e}"
    costs = json.loads((out / "costs.json").read_text()) if (out / "costs.json").exists() else []
    res["usd"] = round(sum(c.get("usd", 0) for c in costs), 4)
    res["seconds"] = round(time.time() - t0, 1)
    (out / "result.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    sys.exit(0 if res["pass"] else 1)


if __name__ == "__main__":
    main()
