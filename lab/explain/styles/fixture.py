"""Render a saved, already-checked data file in one style through the same interface and fallback as production,
then run the shared judge. For samples only (no topic/fact steps, so a style can be tested without topic luck).

  python lab/explain/styles/fixture.py --data lab/explain/act-hours.json --style 3d --id fx-3d [--no-judge]

Writes lab/out/explain-<id>/result.json (style, style_log, checks, judge). Never publishes.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
from pathlib import Path

EXPLAIN = Path(__file__).resolve().parents[1]
LAB = EXPLAIN.parent
sys.path[:0] = [str(LAB / "kit"), str(EXPLAIN)]
import styles  # noqa: E402
from llm import Client  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--style", required=True)
    ap.add_argument("--id", required=True)
    ap.add_argument("--no-judge", action="store_true")
    a = ap.parse_args()
    spec = importlib.util.spec_from_file_location("explain_daily", EXPLAIN / "daily.py")
    DY = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(DY)
    d = json.loads(Path(a.data).read_text())
    d["id"] = a.id
    d.setdefault("channel_name", DY.EB.channel_cfg(d["channel"])["name"])   # older fixtures lack it (judge prompt)
    out = LAB / "out" / f"explain-{a.id}"
    out.mkdir(parents=True, exist_ok=True)
    res: dict = {"id": a.id, "fixture": a.data, "requested_style": a.style}
    t0 = time.time()
    cli = Client(out, max_usd=0.60)
    try:
        job = styles.Job(id=a.id, channel=d["channel"], data=d, cfg=DY.EB.channel_cfg(d["channel"]), out=out)
        job.save_data()
        r = styles.render_with_fallback(a.style, job, res, cli)
        res.update({"style": r.style, "style_fallback": r.style != a.style, "checks_pass": r.checks_ok,
                    "checks_failed": {k: v["value"] for k, v in r.checks.items() if not k.startswith("_") and not v["ok"]}})
        if not a.no_judge:
            rules = "Channel rules:\n" + (EXPLAIN / "channels" / d["channel"] / "beliefs.md").read_text()
            facts = d.get("facts") or [{"claim": b["say"]} for b in d["beats"]]
            res["judge"] = DY.judge(cli, out, d, facts, rules, sources_on_screen=r.style in ("classic", "cartoon"))
            res["pass"] = bool(r.checks_ok and res["judge"]["score"] >= 75 and not res["judge"]["blocking"])
    except Exception as e:   # noqa: BLE001
        res.update({"pass": False, "error": f"{type(e).__name__}: {e}"})
    res["seconds"] = round(time.time() - t0, 1)
    (out / "result.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str))
    print(json.dumps({k: v for k, v in res.items() if k != "style_log"}, indent=1, default=str))
    print(json.dumps(res.get("style_log"), indent=1, default=str))


if __name__ == "__main__":
    main()
