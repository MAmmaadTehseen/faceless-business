"""Vertical Shorts/Reels cut from the long video's extra scripts (same TTS voice, bigger captions)."""
from __future__ import annotations

import re
from pathlib import Path

from .common import Channel, log
from .footage import Footage
from .render import apply_shots, render, segments_from_timings
from .tts import synthesize


def make_short(short: dict, out_dir: Path, voice, footage: Footage, name: str, style: dict | None = None,
               claude=None, channel: Channel | None = None, max_words: tuple[int, int] | None = None) -> dict:
    """Render one Short from its script dict.

    Sprint 3 item 3: the narration ends with the deterministic spoken follow/subscribe line
    (`outro.cta_line`), added here in code after script generation, counted in the word
    budget (`max_words` upper bound) and burned as a 1-2 s end card over the final beat.
    Sprint 3 item 1: when the run carries a Claude client, the five-candidate hook pass
    (`hooks.choose_opening`) rewrites the opening; a failure keeps the script's own opening.

    Sprint 6 (item 1a): `hooks.finalize_short` is the ONE call that finishes the narration -
    the hook_weave rewrite (validated in code, original kept on failure), the trailing-question
    drop and the CTA. The old apply_opening + ensure_answered + drop_trailing_question chain
    destroyed meaning on the sprint 5 samples and is gone."""
    from . import hooks, outro
    script = str(short["script"] or "").strip()
    accept_hi = (max_words or (0, 115))[1]
    if channel is not None and not outro.has_cta(script):
        script = outro.add_cta(script, channel.key, name, max_words=accept_hi)
        short = {**short, "script": script}
    if claude is not None and channel is not None:
        opening = hooks.choose_opening(claude, kind="short", topic=short.get("hook_title") or "",
                                       script_text=script, title=short.get("hook_title") or "",
                                       content_id=name)
        if opening:
            script = hooks.finalize_short(claude, script, opening, channel_key=channel.key,
                                           content_id=name, max_words=accept_hi)
            short = {**short, "script": script}
    paragraphs = [p.strip() for p in short["script"].replace("\n\n", "\n").split("\n") if p.strip()]
    if len(paragraphs) == 1:
        # split into sentence groups for shot variety
        sents = re.split(r"(?<=[.!?])\s+", paragraphs[0])
        paragraphs = [" ".join(sents[i:i + 2]) for i in range(0, len(sents), 2)]
    tts = synthesize(paragraphs, out_dir, voice=voice, name=f"{name}_voice")
    shots = [{"paragraph_index": i, "query": short["query"], "mood": "bright"} for i in range(len(paragraphs))]
    # 2.5-4 s per visual (was 3-5 s of one repeated query); each gets its own shot from the script.
    segs = apply_shots(segments_from_timings(tts["timings"], shots, min_shot=2.5, max_shot=4.0), short.get("shots"), short["query"])
    # Sprint 3 item 2: the first 2.5 s shows the strongest on-topic picture moving, not a flat
    # card. When the first segment is a CARD/TEXT card and any later segment is footage, the
    # first footage shot leads the video and the card plays second.
    first_type = segs[0].get("type") or "footage" if segs else "footage"
    if first_type in ("text",) and any((s.get("type") or "footage") == "footage" for s in segs[1:]):
        j = next(i for i, s in enumerate(segs) if (s.get("type") or "footage") == "footage")
        segs = [segs[j], *segs[:j], *segs[j + 1:]]
    out = out_dir / f"{name}.mp4"
    # claude (the run's client) turns on picture matching against each shot's narration
    # (sprint 1); None keeps the previous behaviour for dry runs and legacy callers.
    render(segs, tts["audio"], tts["srt"], out, orientation="portrait", footage=footage, music_db=-20.0, style=style,
           hook_text=short.get("hook_title"), timings=tts["timings"], claude=claude, content_id=name,
           topic=short.get("hook_title"), voice=voice,
           end_card_text=outro.end_card_text(channel.key) if channel is not None else None,
           channel_name=channel.name if channel is not None else "")
    log.info("short: %s (%.1fs)", out, tts["duration"])
    return {"file": out, "duration": tts["duration"], "title": short["hook_title"], "script": short["script"]}
