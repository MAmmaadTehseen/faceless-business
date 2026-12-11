"""classic: the current Explain look (lab/explain/build.py <id> all: voice, Remotion Explain, check_explain gates)."""
from __future__ import annotations

import json
import time

from styles import Job, Result, StyleFailed

NAME = "classic"


def render(job: Job) -> Result:
    t0 = time.time()
    job.data.pop("acting", None)
    p = job.build("all")
    if p.returncode:
        raise StyleFailed(f"build failed: {(p.stderr or p.stdout)[-1500:]}")
    checks = json.loads((job.out / "checks.json").read_text())
    return Result(NAME, job.out / "final.mp4", checks, round(time.time() - t0, 1), {"composition": "Explain"})
