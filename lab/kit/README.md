# Lab Short kit (2026-12-03, built with S1 planet)

Python owns the numbers, timing and camera; Remotion only draws. One spec file per Short.

## Python (lab/kit/)
- `build.py <id> audio|stills N..|video|all|meta|check`: the whole build from `lab/s_<id>.py`.
- `audio.py`: Kokoro voice (one call per paragraph, word timings, cached by text hash), caption events
  (2-3 words, `SUBS` maps spoken numbers to digits, width check 810 px), synthesised SFX (tick, blip, whoosh,
  sweep, hit, chime, rewind), mix with 6 dB ducking and two-pass loudnorm to -14 LUFS / -1.5 dBTP.
- `camera.py`: drift, hook punch, pushes, shakes, whips, verdict zoom-out, seam return, as per-frame arrays.
- `check.py`: automated gates (format, loudness, wpm, pauses, turn/payoff position, loop seam, band coverage,
  thumbnail colours, collisions of `moving_objects` with `text_rects`, determinism).
- `asr.py <id>`: faster-whisper transcript diff (pronunciation proxy). `metrics.py`: font widths for the TSX kit.

## Spec contract (see lab/s_planet.py)
`ID, COMPOSITION, VOICE, SEED, FPS, paragraphs(), SUBS, schedule(timings) -> {props, cues, frames, checks}`,
`META` (title, 3 hooks, description, hashtags, tags, autocomplete, thumbnail), `text_rects(props)`, `moving_objects(props)`.
`props` must carry `frames`, `thumbFrame`, `captions` (added by build) and `cam`.

## Remotion (motion/src/lab/kit/)
- `core.ts`: zones, Okabe-Ito palette + tones, seeded rand, easing tokens (pop, move, settle, seam), fixed-cell numbers, text widths.
- `text.tsx`: font loader, SeriesChip, Headline (plate sized to text), Num (no-jitter digits), Captions, Plate, Tag, Stamp, FastIcon, Pointer.
- `world.tsx`: camera apply (`camFrom`, `camTransform`, `toScreen`), Glow (no blur), StarField, DustBand, Grain, Vignette, FgDim, TopDim.
- `space.tsx`: SpaceSky, Sun, Planet (lit sphere + terminator), Earth, OrbitRing, Trail.
- `data.tsx`: RaceTrack (foreground, text-free), Dots, StatCard.
The old `motion/src/lab/kit.tsx` + `TestShort.tsx` (v1, superseded) are unused by Planet and can be deleted.
Next Shorts need new set files (rain figures, map, chart, road) on top of core/text/world/data.
