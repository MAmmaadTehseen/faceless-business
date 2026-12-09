#!/usr/bin/env python
"""Sprint 3 item 4: render the SAME 20-second hook text for each channel in four
licence-safe Kokoro voices at two speeds, plus the improved delivery.

The owner picks a voice by listening; this script never changes which voice a channel uses
(channel.json stays untouched) and never uses the owner's cloned voice. For every channel it
renders the current voice plus three other Kokoro voices of the same language family, each at
two speeds (the channel's own rate and a 6 percent slower read), with the pipeline's new
delivery: sentence-level pauses from punctuation, a slower emphasised first sentence, no dead
gap right after the hook, -14 LUFS loudness, gentle compression and de-ess.

Files land in out/s3/voice/<channel>/:
    <voice>__<speed>x.mp3          the rendered hook
    <voice>__<speed>x.timings.json word timings (caption sync proof)

Run from the repo root:
    .venv/bin/python scripts/voice_samples.py [--channels futurework tradewinds]

TTS_BACKEND is forced to kokoro. No model calls, no DB writes, no publish.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TTS_BACKEND", "kokoro")

OUT = ROOT / "out" / "s3" / "voice"

# The SAME hook text for every channel (item 4): one 20-second read, ~55 words, concrete
# subject-first opening, sentences of varied length so the pause delivery is audible.
HOOK_TEXT = (
    "NASA's Voyager 1 still calls home from twenty-four billion kilometres away. "
    "It launched in 1977, on hardware weaker than a phone. "
    "Nobody has touched it since. "
    "And yet, every single day, it whispers a signal that takes twenty-two hours to arrive. "
    "Here is the part nobody mentions: the signal is fading, and one instrument after another "
    "has already gone quiet."
)

# Four licence-safe Kokoro voices per family (Apache-2.0 model, all bundled voices are
# licence-safe). Column 1 is the channel's current voice; the owner picks by listening.
# (bm_brian does not exist in hexgrad/Kokoro-82M; bm_daniel is the fourth British male.)
VOICE_SETS = {
    "am": ["am_michael", "am_fenrir", "am_adam", "am_onyx"],
    "bm": ["bm_george", "bm_fable", "bm_lewis", "bm_daniel"],
    "af": ["af_heart", "af_bella", "af_nicole", "af_sky"],
}

CHANNEL_FAMILY = {
    "futurework": "am",
    "tradewinds": "bm",
    "escapevelocity": "af",
    "tentongues": "af",
    "filmreview": "am",
}

SPEEDS = {"channel": None, "slow": 0.94}  # None = the channel's own rate; slow = 6% slower


def synth_hook(voice_name: str, speed: float, out_dir: Path, tag: str) -> Path:
    """One Kokoro render of HOOK_TEXT with the pipeline's delivery (tts.synthesize)."""
    from pipeline.tts import synthesize
    out = out_dir / f"{tag}.mp3"
    if out.exists():
        return out
    stem = tag.replace("__", "_at_")
    synthesize([HOOK_TEXT], out_dir, voice={"kokoro": voice_name, "edge": "", "rate": f"{round((speed - 1) * 100):+d}%"},
               name=stem)
    produced = out_dir / f"{stem}.mp3"
    if produced.exists():
        produced.replace(out)
    # keep only the finished mp3 and its word timings (caption-sync proof); drop synth scratch
    timings = out_dir / f"{stem}_timings.json"
    if timings.exists():
        timings.replace(out_dir / f"{tag}.timings.json")
    for scratch in out_dir.glob(f"{stem}*"):
        if scratch.name not in (out.name, f"{tag}.timings.json"):
            scratch.unlink(missing_ok=True)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--channels", nargs="*", default=None,
                    help="channel keys to render (default: the explainer channels plus Ten Tongues)")
    args = ap.parse_args()
    from pipeline.common import Channel
    keys = args.channels or [k for k in ("futurework", "tradewinds", "escapevelocity", "tentongues") if k in Channel.keys()]
    for key in keys:
        channel = Channel(key)
        current = channel.voice.get("kokoro")
        family = CHANNEL_FAMILY.get(key, "am")
        voices = VOICE_SETS[family]
        if current and current not in voices:
            voices = [current, *voices][:4]
        out_dir = OUT / key
        out_dir.mkdir(parents=True, exist_ok=True)
        rate = channel.voice.get("rate", "+0%")
        base_speed = 1.0 + int(str(rate).replace("%", "").replace("+", "") or 0) / 100.0
        print(f"{key}: current voice {current}, rendering {len(voices)} voices x 2 speeds")
        for voice in voices:
            for label, factor in SPEEDS.items():
                speed = base_speed if label == "channel" else round(base_speed * factor, 3)
                tag = f"{voice}__{label}"
                try:
                    path = synth_hook(voice, speed, out_dir, tag)
                    print(f"  {path.name}: {path.stat().st_size // 1024} KB")
                except Exception as exc:  # noqa: BLE001 - one voice failing must not stop the rest
                    print(f"  {tag}: FAILED ({type(exc).__name__}: {exc})")
    print(f"done: {OUT}")


if __name__ == "__main__":
    main()
