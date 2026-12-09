#!/usr/bin/env python
"""Sprint 3 evidence (2026-12-02): render one real Short per explainer channel through the
sprint 3 pipeline - hook-rewritten script with the spoken follow/subscribe ending, first-frame
footage order, matched+verified footage, the end card and the new voice delivery - plus one
judged thumbnail per channel, so the supervisor can watch and judge them.

The scripts here are fixed (no model script call): each is 80-100 spoken words, first sentence
under 12 words naming the actor/number, the hook gap kept open to ~60 percent, and the
deterministic CTA line appended by pipeline/outro (the same code path production uses).

Everything else is the real production path: pipeline.shorts.make_short with the channel's
voice/style and the channel Footage providers, the sprint 2 matcher + sprint 3 footage_verify
pass, TTS_BACKEND forced to kokoro, and pipeline.thumbnail.make_thumbnail with the client for
the planned/judged thumbnail. Requires PEXELS_API_KEY or PIXABAY_API_KEY (and NASA needs no
key). Model calls: 0-2 verify sheets + 2-4 thumbnail calls per channel.

Samples land in out/s3/samples/:
    <channel>.mp4       the finished Short (portrait, end card burned, -14 LUFS voice)
    <channel>.jpg       the winning judged thumbnail (long-video style)
    <channel>.alt*.jpg  the losing thumbnail candidates kept for YouTube's A/B test

Run from the repo root:
    .venv/bin/python scripts/render_sprint3_samples.py [--only futurework]
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TTS_BACKEND", "kokoro")
# Follow the production provider on the local machine (see packaging_samples.py for why).
os.environ.setdefault("LLM_PROVIDER", "lunaroute")
# Local sampling convenience: when the configured provider is the LunaRoute gateway but .env
# carries a CLAUDE_MODEL the gateway cannot serve (the local machine's anthropic-model
# default), pin the per-step models to the gateway's own. LLM_MODEL_* env vars take precedence
# over these in pipeline.common.Claude.model_for, so an owner can still override any step.
os.environ.setdefault("LLM_MODEL_VISION", "glm-5.3-vision")
os.environ.setdefault("LLM_MODEL_QA", "glm-5.3-vision")
os.environ.setdefault("LLM_MODEL_FOOTAGE_PLAN", "glm-5.3")
os.environ.setdefault("LLM_MODEL_FOOTAGE_MATCH", "glm-5.3-vision")
os.environ.setdefault("LLM_MODEL_FOOTAGE_VERIFY", "glm-5.3-vision")
os.environ.setdefault("LLM_MODEL_THUMB_PLAN", "glm-5.3")
os.environ.setdefault("LLM_MODEL_THUMB_JUDGE", "glm-5.3-vision")
os.environ.setdefault("LLM_MODEL_HOOK_CANDIDATES", "glm-5.3")
os.environ.setdefault("LLM_MODEL_HOOK_JUDGE", "glm-5.3-flash")
os.environ.setdefault("LLM_MODEL_HOOK_REWRITE", "glm-5.3")

OUT = ROOT / "out" / "s3" / "samples"

FUTUREWORK = {
    "hook_title": "14,000 Amazon jobs cut in one month",
    "query": "office workers packing boxes",
    "script": (
        "Amazon and Intel announced 38,000 job cuts in one month. "
        "Both companies blame restructuring, not demand, and both name AI. "
        "The cuts cluster in middle management, exactly where AI tools now write, summarise and plan. "
        "An internal Amazon memo says the teams that ship reports are shrinking first. "
        "Intel's filing shows the steepest cuts in roles that coordinate other people. "
        "Amazon said 14,000 corporate roles will go."
    ),
    "shots": [
        "office workers packing boxes",
        "corporate office lobby",
        "CHART: AI job cuts announced | Amazon=14,000, Intel=24,000",
        "manager presentation meeting",
        "empty office desks",
        "laptop typing closeup",
        "workers leaving building",
        "city office towers",
    ],
}

TRADEWINDS = {
    "hook_title": "Hormuz war premium jumped tenfold",
    "query": "cargo tanker at sea",
    "script": (
        "War risk premiums for ships crossing the Strait of Hormuz jumped tenfold this year. "
        "A tanker passing Iran and Oman now pays about half a percent of the ship's value per voyage. "
        "Before the strikes the crossing cost one twentieth of that. "
        "On a hundred million dollar tanker that is fifty thousand dollars becoming five hundred thousand. "
        "Navies cannot fix that number. Insurers set it, in London."
    ),
    "shots": [
        "cargo tanker at sea",
        "navy patrol boat ocean",
        "MAP: Iran, Oman | Strait of Hormuz",
        "CHART: War risk premium, % of ship value | Before=0.05%, After=0.5%",
        "london city skyline",
        "container ship aerial",
        "oil tanker sunset",
    ],
}

ESCAPEVELOCITY = {
    "hook_title": "Voyager 1 still calls home",
    "query": "Voyager spacecraft",
    "script": (
        "Voyager 1 has been flying for 48 years and still calls home every day. "
        "It is the farthest human-made object, twenty-four billion kilometres out. "
        "Its signal takes twenty-two hours to reach Earth, on 1970s hardware with less memory than a watch. "
        "One instrument after another has gone quiet as its power runs down. "
        "In 1990 it turned its camera home and took the Pale Blue Dot photo."
    ),
    "shots": [
        "Voyager spacecraft",
        "deep space stars",
        "NASA control room",
        "gold record disc",
        "antenna dish night",
        "pale blue dot earth",
        "starfield nebula",
    ],
}

SCRIPTS = {"futurework": FUTUREWORK, "tradewinds": TRADEWINDS, "escapevelocity": ESCAPEVELOCITY}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default=None, help="one channel key")
    args = ap.parse_args()
    from pipeline.common import Channel, Claude
    from pipeline.db import DB
    from pipeline.footage import Footage
    from pipeline.shorts import make_short
    from pipeline.outro import end_card_text
    from pipeline.render import font_for
    from pipeline.thumbnail import make_thumbnail
    db = DB()
    for key, data in SCRIPTS.items():
        if args.only and key != args.only:
            continue
        channel = Channel(key)
        claude = Claude(db, channel=channel)
        out_dir = OUT / key
        out_dir.mkdir(parents=True, exist_ok=True)
        print(f"=== {key}: rendering sprint 3 sample Short ===")
        res = make_short(data, out_dir, channel.voice, Footage(providers=channel.footage.get("providers")),
                         name=key, style=channel.style, claude=claude, channel=channel, max_words=(70, 115))
        final = out_dir / f"{key}.mp4"
        res["file"].replace(final)
        print(f"short: {final.relative_to(ROOT)} ({res['duration']:.1f}s)")
        print(f"script ends: ...{res['script'][-60:]!r}")
        thumb = make_thumbnail(final, data["hook_title"].upper()[:24], out_dir / f"{key}.jpg",
                               accent=tuple(channel.style.get("accent", (255, 214, 0))),
                               font_path=font_for(channel.style, "headline"),
                               claude=claude, title=data["hook_title"], script=data["script"],
                               footage=Footage(providers=channel.footage.get("providers")),
                               content_id=f"sprint3-{key}")
        print(f"thumbnail: {thumb.relative_to(ROOT)} (+ {len(list(out_dir.glob(key + '.alt*.jpg')))} A/B alternates)")


if __name__ == "__main__":
    main()
