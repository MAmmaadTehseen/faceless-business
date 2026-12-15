"""Judge pass mark: 75 everywhere. The 4th and 5th free retry of a channel that posted nothing that day run with
LAB_PASS_SCORE=70 (owner 2026-12-14; scripts/lab_retry.py on main sets it). Never below 70. Only the score changes:
blocking items, automatic checks and fact checks stay exactly as strict."""
import os

DEFAULT, FLOOR = 75, 70


def pass_score() -> int:
    try:
        return max(FLOOR, min(DEFAULT, int(os.environ.get("LAB_PASS_SCORE") or DEFAULT)))
    except ValueError:
        return DEFAULT
