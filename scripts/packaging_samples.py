#!/usr/bin/env python
"""Sprint 3 item 6: packaging samples for the supervisor to judge.

Given one or more saved production artifacts (out/<content-id>/script.json), this script runs
the sprint 3 hook and thumbnail pipelines against them locally with the Claude API and prints
what to look at. It never writes to the production database (DB_BACKEND is forced to sqlite in
a throwaway file), never publishes, never uploads, and never touches .env keys beyond what the
Claude client needs.

What it produces per script, under out/s3/samples/<content-id>/:
    hooks.json             the 5 candidate openings, the judge scores and the winner
    hook_before.txt / hook_after.txt   the first paragraph before and after the hook pass
    thumb_plan.json         the 3 thumbnail concepts
    thumb.jpg               the winning judged thumbnail
    thumb.alt*.jpg          the losing candidates kept for the A/B test
    verify_sheet.jpg        (when the script has a rendered video) the footage_verify sheet

Usage from the repo root:
    .venv/bin/python scripts/packaging_samples.py out/<content-id>/script.json [more.json ...]

Costs: 2 hook calls + 2-4 thumbnail calls per script (all cached; a re-run is free).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Never the production DB: a throwaway sqlite file under out/s3/samples.
os.environ["DB_BACKEND"] = "sqlite"
os.environ.setdefault("SQLITE_PATH", str(ROOT / "out" / "s3" / "samples" / "packaging.db"))
# The sampler follows the provider the environment/DB gives, exactly like production; on this
# local machine no LLM_PROVIDER means the anthropic path through the session's base-URL proxy,
# which cannot serve the gateway's glm models, so default the sampler to the production provider.
os.environ.setdefault("LLM_PROVIDER", "lunaroute")
# Local sampling convenience: the same per-step gateway models as the sprint 3 sample script;
# an owner's LLM_MODEL_* env vars still win (pipeline.common.Claude.model_for).
os.environ.setdefault("LLM_MODEL_THUMB_PLAN", "glm-5.3")
os.environ.setdefault("LLM_MODEL_THUMB_JUDGE", "glm-5.3-vision")
os.environ.setdefault("LLM_MODEL_HOOK_CANDIDATES", "glm-5.3")
os.environ.setdefault("LLM_MODEL_HOOK_JUDGE", "glm-5.3-flash")
os.environ.setdefault("LLM_MODEL_HOOK_REWRITE", "glm-5.3")

OUT_BASE = ROOT / "out" / "s3" / "samples"


def load_script(path: Path) -> dict:
    data = json.loads(path.read_text())
    for key in ("script", "title", "thumbnail_text"):
        if not data.get(key):
            raise ValueError(f"{path}: script.json lacks {key!r}")
    return data


def channel_for(content_id: str) -> "Channel":
    from pipeline.common import Channel
    key = content_id.split("-20")[0] if not content_id.startswith("20") else "futurework"
    return Channel(key if (ROOT / "channels" / key / "channel.json").exists() else "futurework")


def run_hooks(claude, channel, content_id: str, data: dict, out_dir: Path) -> dict:
    from pipeline import hooks
    out_dir.mkdir(parents=True, exist_ok=True)
    script_text = "\n\n".join(str(p) for p in data["script"]) if isinstance(data["script"], list) \
        else str(data["script"])
    kind = "long"
    opening = hooks.choose_opening(claude, kind=kind, topic=data.get("title") or "",
                                  script_text=script_text, title=data.get("title") or "",
                                  content_id=content_id)
    report = {"candidates": [], "winner": opening}
    # surface the raw candidates/scores for the supervisor: run them un-cached via prompts
    try:
        res, _ = claude.run("hook_candidates", hooks.candidates_prompt(kind, data.get("title") or "",
                                                                     script_text, data.get("title") or ""),
                           schema=hooks.CANDIDATES_SCHEMA, effort="medium", max_tokens=2500)
        report["candidates"] = (res or {}).get("openings") or []
    except Exception as exc:  # noqa: BLE001
        report["candidates_error"] = str(exc)[:200]
    (out_dir / "hook_before.txt").write_text(str(data["script"][0]) if isinstance(data["script"], list)
                                            else first_sentences(script_text, 3))
    (out_dir / "hook_after.txt").write_text(opening.get("text") or "(unchanged: hook pass failed)")
    (out_dir / "hooks.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    return opening


def first_sentences(text: str, n: int) -> str:
    import re
    return " ".join(re.split(r"(?<=[.!?])\s+", text.strip())[:n])


def run_thumbnails(claude, channel, content_id: str, data: dict, out_dir: Path) -> Path:
    from pipeline.thumbnail import make_thumbnail, plan_concepts
    from pipeline.render import font_for
    plan = plan_concepts(claude, data.get("title") or "", data.get("thumbnail_text", ""),
                         "\n\n".join(map(str, data["script"])) if isinstance(data["script"], list)
                         else str(data["script"]), content_id=content_id)
    (out_dir / "thumb_plan.json").write_text(json.dumps(plan, indent=2, ensure_ascii=False))
    thumb = out_dir / "thumb.jpg"
    # No Footage object: the matcher cannot search stock, so the subject comes from the best
    # matched frame of the saved render (or the legacy overlay when the video is gone).
    video = ROOT / "out" / content_id / f"{content_id}.mp4"
    if not video.exists():
        video = out_dir / "missing.mp4"
    make_thumbnail(video, data.get("thumbnail_text", ""), thumb,
                   accent=tuple(channel.style.get("accent", (255, 214, 0))),
                   font_path=font_for(channel.style, "headline"),
                   claude=claude, title=data.get("title") or "",
                   script="\n\n".join(map(str, data["script"])) if isinstance(data["script"], list)
                   else str(data["script"]),
                   footage=None, content_id=content_id)
    return thumb


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scripts", nargs="+", help="paths to out/<content-id>/script.json files")
    args = ap.parse_args()
    from pipeline.common import Channel, Claude
    from pipeline.db import DB
    db = DB()
    for path in map(Path, args.scripts):
        path = ROOT / path if not path.is_absolute() else path
        content_id = path.parent.name
        out_dir = OUT_BASE / content_id
        out_dir.mkdir(parents=True, exist_ok=True)
        channel = channel_for(content_id)
        data = load_script(path)
        claude = Claude(db, channel=channel)
        print(f"\n=== {content_id} ({channel.key}) ===")
        opening = run_hooks(claude, channel, content_id, data, out_dir)
        if opening:
            print(f"hook winner ({opening.get('angle')}): {opening.get('text')}")
        else:
            print("hook: kept the script's own opening (pass failed or produced nothing)")
        thumb = run_thumbnails(claude, channel, content_id, data, out_dir)
        print(f"thumbnail: {thumb.relative_to(ROOT)} (+ {len(list(out_dir.glob('thumb.alt*.jpg')))} A/B alternates)")
        print(f"artifacts: {out_dir.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
