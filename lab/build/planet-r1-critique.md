# planet r1: self-critique log (builder, not the judge)

Automated gates: lab/out/planet/checks.json (all pass): 1080x1920 30 fps, -14.1 LUFS / -1.4 dBTP, speech at 0.06 s,
172 wpm, max pause 0.30 s, turn at 70.4 %, payoff at 77.6 %, 35.1 s, loop seam 1.7 % pixels, band coverage, thumbnail
colours (A 1.9 %, B 1.8 %), planet/text collisions 0 frames, deterministic frames. Whisper (base.en) transcript
matches the script; the only diffs are digits vs words and the US spelling "kilometers" (lab/out/planet/asr.json).

## Round 0 (first stills)
- Mercury's line ran through the Sun and Venus (start angle 175°). Fixed: 210°, which still never re-crosses (facts).
- Empty AVG slot at frame 0; tag touching the cards; bottom third thin. Fixed: "–" placeholder, slots, 1.5x race tracks + Sun marker.
- Turn at 57 % of runtime (rubric 70-85 %). Fixed: "closest pass" caveat moved pre-turn, "Closer. Closer." build,
  whip moved into the pre-verdict gap, verdict trimmed. Now 70.4 %.
- Changing the start angle moved Mercury's 8-year average to 155 (not 156): VO, card and description now use the sim's 155; assert added.

## Round 1 (full render, contact sheet)
- Caption highlight slid under long words, leaving dark text on dark ("and k an"). Fixed: the box snaps to the word with a 5-frame pop.
- Verdict card static for about 6 s (A3). Fixed: lines arrive with the voice (155 before it is said, Venus 170 on "155",
  delta chip on "170", closest pass and MODEL print last); the race tracks stay lit under the dim.
- Seam: the card faded while the chips faded in (overlapping text), and the cards swapped back while visible. Fixed: card out in 6 f,
  chips reset while hidden and return after it.
- Top 120 px band nearly empty (3 %). Fixed: sky top lifted, two nebula glows; Sun glow banding smoothed (7 rings).
- Decimals check scanned caption timestamps; it now scans caption words only.

## Round 2 (final render)
- Hook: Venus hugging Earth versus Mercury's long line reads in one glance; counters tick every frame. The early clock is kept slow
  (0.15 d/frame) because a faster one would let Mercury's NOW dip under Venus while the VO says "winning easily".
- Known residuals for the judge: the 0.6 s whip (day 290 to year 8) is quick; the delta chip reads "15 million km closer" from the
  rounded 170 - 155 (sim gap 14.5); the trails are subtle; render is 2 min on 8 cores (2-vCPU runner time not measured).
