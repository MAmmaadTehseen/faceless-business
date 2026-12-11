"""lab/longcut/pick.py: headless replacement for claude-shorts' interactive steps 4-6 (2026-12-11 test).

claude-shorts (github.com/AgriciDaniel/claude-shorts, MIT) asks Claude Code to score 8-12 candidate segments and a human
to approve them. Our channels must run unattended and spend no Claude money on this, so ONE free LunaRoute call
(step "shorts_pick", glm-5.3) scores the transcript with the same 5-dimension rubric and code validates the result
(15-55 s, inside the video, no overlaps). Writes approved_segments.json + transcript_cleaned.json (a copy: our own
long videos are scripted, nothing to clean) in claude-shorts' formats.

  python lab/longcut/pick.py <transcript.json> <out_dir> [--n 4] [--content-type talking-head]
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB / "kit")]
from llm import Client  # noqa: E402

SCHEMA = {"type": "object", "required": ["segments"], "properties": {"segments": {"type": "array", "items": {
    "type": "object", "required": ["start", "end", "hook_line1", "score", "why"], "properties": {
        "start": {"type": "number"}, "end": {"type": "number"}, "hook_line1": {"type": "string"},
        "hook_line2": {"type": "string"}, "score": {"type": "number"}, "why": {"type": "string"}}}}}}


def errors(o: dict, total: float, n: int) -> list[str]:
    e = []
    segs = sorted(o.get("segments") or [], key=lambda s: s.get("start", 0))
    if len(segs) < n:
        e.append(f"give at least {n} segments")
    for i, s in enumerate(segs, 1):
        a, b = s.get("start", -1), s.get("end", -1)
        if not (0 <= a < b <= total + 0.5):
            e.append(f"segment {i}: start/end outside the video (0-{total:.0f} s)")
        elif not 15 <= b - a <= 55:
            e.append(f"segment {i}: {b - a:.0f} s long; must be 15-55 s")
        if len((s.get("hook_line1") or "").split()) > 7:
            e.append(f"segment {i}: hook_line1 must be at most 7 words")
    for x, y in zip(segs, segs[1:]):
        if y.get("start", 0) < x.get("end", 0):
            e.append(f"segments at {x.get('start')} and {y.get('start')} overlap")
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("transcript")
    ap.add_argument("out")
    ap.add_argument("--n", type=int, default=4)
    ap.add_argument("--content-type", default="talking-head")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t = json.loads(Path(a.transcript).read_text())
    segs = t["segments"]
    total = max(s["end"] for s in segs)
    lines = "\n".join(f"[{s['start']:.1f}-{s['end']:.1f}] {s['text'].strip()}" for s in segs)
    prompt = (f"Transcript of a {total:.0f}-second video, one line per spoken segment with start-end seconds:\n{lines}\n\n"
              f"Choose the {a.n} best Shorts (15-55 seconds each, no overlaps) to cut from it. Score each 0-100 as a weighted "
              "sum: hook strength 30% (bold claim, curiosity gap, pattern interrupt in the first 3 s), standalone coherence "
              "25% (makes complete sense without the rest of the video), emotional intensity 20%, value density 15%, payoff "
              "10% (ends on a reveal or conclusion, not mid-thought). Start on the first word of a sentence and end after a "
              "sentence ends. For each: start, end (seconds, from the line times), hook_line1 (<= 7 words, a text overlay "
              "for the first 3 s, no clickbait the clip does not pay off), hook_line2 (optional, <= 7 words), score, why "
              "(one line). Best first.")
    cli = Client(out, max_usd=0.05)
    o = cli.json_step("shorts_pick", prompt, SCHEMA, max_tokens=3000, check=lambda o: errors(o, total, a.n))
    picked = sorted(o["segments"], key=lambda s: -s["score"])[: a.n]
    approved = {"segments": [{"id": i, "start": round(s["start"], 2), "end": round(s["end"], 2), "hook_line1": s["hook_line1"],
                              "hook_line2": s.get("hook_line2", ""), "score": s["score"], "why": s["why"]}
                             for i, s in enumerate(sorted(picked, key=lambda s: s["start"]), 1)],
                "style": "bold", "platform": "youtube", "content_type": a.content_type}
    (out / "approved_segments.json").write_text(json.dumps(approved, indent=1))
    shutil.copy(a.transcript, out / "transcript_cleaned.json")
    print(json.dumps(approved, indent=1))


if __name__ == "__main__":
    main()
