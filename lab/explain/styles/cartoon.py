"""cartoon: acting scenes (branch claude/explain-acting, merged 2026-12-11). A 2D cartoon cast acts each sentence;
the beat's chart/number/map stays as a pop-up overlay. One free LunaRoute planner call (step "acting", keyword plan
if that call fails), then the same Explain composition, voice and check_explain gates as classic.
A data file with its own `storyboard` uses scenes drawn for that script instead (styles/storyboard.py, 2026-12-14).
Runtime: classic + ~1 min (planner) + a little more render time (more SVG per frame)."""
from __future__ import annotations

import json
import time

from styles import Job, Result, StyleFailed

NAME = "cartoon"


def render(job: Job) -> Result:
    t0 = time.time()
    if job.data.get("storyboard"):   # scenes drawn for this very script (lab/explain/styles/storyboard.py)
        from styles import storyboard
        return storyboard.render(job, NAME, t0)
    import acting   # lab/explain/acting.py
    plan = acting.plan(job.data, job.work(NAME), max_usd=job.max_usd)
    if not plan.get("scenes"):
        raise StyleFailed("acting planner returned no scenes")
    job.data["acting"] = plan
    p = job.build("all")
    if p.returncode:
        raise StyleFailed(f"build failed: {(p.stderr or p.stdout)[-1500:]}")
    checks = json.loads((job.out / "checks.json").read_text())
    (job.out / "acting_plan.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False))
    return Result(NAME, job.out / "final.mp4", checks, round(time.time() - t0, 1),
                  {"composition": "Explain+acting", "planner": plan.get("planner")})
