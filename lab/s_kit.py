"""lab/s_kit.py — spec for the 10-second kit-proof Short (build step 1).

A tiny seeded dot-catching sim: two stacked panels, orange vs blue. Orange
("the obvious answer") leads during the Commit beat; blue's counter is driven
faster so it crosses at 17 s... compressed to the 10 s proof window by
scaling the beats. Verdict at 7.2 s, loop seam in the last 0.8 s.

Nothing here is a claim about the world: it is a kit proof, and the on-screen
MODEL tag says so.
"""
from pathlib import Path

HOOK = "Orange or blue: which panel catches more dots? Watch both counters."
BODY1 = "Orange starts ahead, because most dots land early on the top panel."
BODY2 = "Then the blue panel speeds up, and the counters cross."
VERDICT = "Blue wins, thirty-one against twenty-four."
LOOP = "So: orange, or blue?"


def build(seed: str = "kit-1") -> dict:
    paragraphs = [
        {"text": HOOK, "kind": "hook"},
        {"text": BODY1, "kind": "body"},
        {"text": BODY2, "kind": "body"},
        {"text": VERDICT, "kind": "verdict", "lead": 0.35},
        {"text": LOOP, "kind": "loop"},
    ]
    cues = [
        {"t": 0.0, "kind": "tick"},
        {"t": 3.2, "kind": "blip", "pitch": 700},
        {"t": 6.0, "kind": "sweep"},
        {"t": 8.6, "kind": "hit"},        # the turn (counters cross)
        {"t": 10.6, "kind": "hit"},       # the verdict number
    ]
    return {
        "seed": seed,
        "composition": "TestShort",
        "paragraphs": paragraphs,
        "cues": cues,
        "seconds": 10,
        "fps": 30,
        "voice": "bf_emma",
        "hi_rule": lambda w: w.lower().strip(".,?!") in
        ("orange", "blue", "wins", "thirty-one", "twenty-four"),
        "props": {},
    }
