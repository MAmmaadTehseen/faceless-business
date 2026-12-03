# Planet Short, round 3 report (brief: lab/judge/planet-r3-brief.md)

Output: `lab/out/planet/final.mp4` (30.33 s, 1080x1920, 30 fps). **All 22 checks pass** (`lab/out/planet/checks.json`).
I did not change the script, voice, pauses or length. I did not touch `lab/kit/check.py`, and I did not loosen or skip any check in `lab/s_planet.py`.

## 1. The verdict picture agrees with the words
- From the verdict on, two rings are drawn centred on Earth. Their radii are the sim's own 8-year averages: `fp.running(..., RUN_DAYS)` × px/AU, giving Mercury 467.6 px (1.039 AU, 155 million km) and Venus 511.1 px (1.136 AU, 170 million km). No hand-typed numbers.
- Mercury's ring is the smaller one. It is thick, blue, with a yellow core and a glow, and the gap between the two rings is shaded. Venus's ring is thin, dashed and orange.
- The rings are labelled with tags that sit on them: "MERCURY AVG" (blue fill, yellow outline) and "VENUS AVG" (dark fill). The tags are fixed in screen space and count as collision text rects while they are visible.
- Venus is the nearest planet at that instant, so it must not read as the answer. During the verdict it is dimmed to 45 %, its name tag is dimmed too, and both planet-to-Earth distance lines are hidden. The existing yellow highlight ring on Mercury stays.
- **New check:** `verdict_rings_match_computed_averages`. It recomputes each mean distance on its own (0.01-day trapezoid over the 8 years) and requires:
  - each drawn ring to be within 0.5 million km of that mean (actual error: 0.001),
  - Mercury's ring smaller than Venus's,
  - each ring to round to the spoken 155 and 170.

## 2. Big result numbers
- At the verdict the headline plate cross-fades into a result card: MERCURY **155** and VENUS **170**, numbers 124 px with "million km" under each.
  - The Mercury column is highlighted (yellow number, yellow frame); the Venus column is dimmed.
  - Each number pops when it is spoken.
- The card shows from frame 693 until the loop seam at frame 890, which is 6.6 s on screen, and it fades back to the headline across the seam.
- It sits in the headline zone, which planets never enter (collision check), and it doesn't cover the captions.

## 3. Bigger planets and the bottom band
- Sizes: Venus 44→56 px, Mercury 30→39 (1.3x), Sun 64→80, Earth 60→62.
  - Earth grew less on purpose: at Venus's inferior conjunction (the final day) a full 1.3x Earth would overlap Venus.
  - To make room, the orbit scale went from 396 to 450 px/AU and the Sun moved from y 1134 to 1188. Earth now sits at y 1638.
- Bottom band (about y 1716-1906): a new distance-versus-time strip with no text.
  - Thin lines: each planet's true distance from Earth. Thick lines: each planet's running average.
  - The time axis stretches as sim time runs, and a faint dotted preview shows the days still to come in the current window.
  - In the fast-forward it fills with Venus's wide swings against Mercury's tighter wave, and the two averages settle at 170 and 155.
  - It is all precomputed from the same sim, every 2 days.
- The Earth label moved above-left of Earth (y 1488-1532), so all essential text stays above the Shorts UI band.

## Other changes
- Label placer: I added diagonal and x-shifted above/below positions, and its glide catch-up went from 0.35 to 0.5. Without this, the bigger planets left labels hidden or crossing a disc for 7 frames. This is placement code only; the label checks are unchanged.
- The Moon's orbit is a little tighter (Earth radius + 26).
- `lab/nb.py`: a wrapper that puts nvm's Node on PATH and runs `lab/kit/build.py` (`npx` wasn't on this shell's PATH).
- `lab/planet_r3_probe.py`: a quick check of labels and collisions against props.json, without rendering.

## Looked at
I looked at frames from the final video: hook (15), fast-forward (660), verdict (700, 790, 850) and the rewind at the end (905), plus a full-resolution crop of the verdict.
- No text overlaps anything, nothing is cropped, and 155 and 170 read clearly.
- `lab/look.py` returned HTTP 401, so I did the visual review myself, not the vision model.
- Minor leftover: at frame 850 the "VENUS" and "MERCURY" name tags sit close together (separate, not overlapping).
