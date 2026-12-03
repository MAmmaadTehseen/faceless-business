# Duel report: "Run or walk in the rain" (2026-12-03)

Build: `.venv/bin/python lab/duel/build.py rain all` → `lab/out/duel-rain/` (final.mp4, frame0.png, cover.png,
sheet.jpg, hook.jpg, script.txt, meta.json, props.json, checks.json). 26.97 s, 1080x1920, 30 fps, am_eric, 176.7 wpm.

## What was built
- `lab/duel/rain.json`: the single data file (hook, options A/B, environment `rain-street`, model + params, paragraphs
  with `{model.value}` number markers and `@arriveA` / `@turn` reveal markers, verdict, note, title, description,
  hashtags, sources, `speed_scale`). Validated by `lab/duel/schema.json` (hand validator in build.py; there's no jsonschema dependency).
- `lab/duel/models.py`: `rain_run_walk` model plus `_test()`: hand-derived values; front water does not depend on speed;
  series is monotone and clamped; doubling the rain doubles everything. Results: run 10 g top + 32 g front = **42 g**;
  walk 28 g top + 32 g front = **60 g**. The rounded parts add up, and the build asserts this.
- `lab/duel/build.py`: validate / audio / stills / video / all / check. It reuses lab/kit (TTS cache, captions, mix, render, check.py)
  and adds duel checks. Fonts and grain are copied from tracked files (`assets/fonts/ofl`, `lab/assets/grain.png`).
  Concurrency is `min(6, cpu)`. The build makes no model API calls.
- Remotion: `motion/src/lab/Duel.tsx` (composition, registered in Root.tsx), `motion/src/lab/duel/Figure.tsx` (whole flat-shaded
  person with leg/arm IK, separate walk and run cycles, and a jacket that darkens with top or front water), and `motion/src/lab/duel/RainStreet.tsx`
  (`ENVS` registry. A new environment is one component pair, Back and Front).

## Numbers and truthfulness
- The script has no typed digits; the build fails if it finds any. Every spoken number is filled from the model, and a check
  recomputes the model independently and compares it with the spoken words. Typed numbers in the title, verdict, description and
  note must be model values or parameters.
- Each sim-time segment is linear (×2.4, then ×4.8), and the clock plate shows the rate (1 decimal). Counters show whole grams.
- Total "42 g" appears when "forty-two" is spoken. "60 g" and the verdict headline numbers appear on their words. The tolerance is 0..3 frames, and the check passes.
- Caveat: the TOP/FRONT bar values tick live from frame 0, so 32 g and 28 g are visible before they are spoken. I treated them as the
  "live counters" the brief asks for at frame 0; only the totals are held back.
- Sources: Bocci 2012 (EJP 33, 1321) for the two-surface model and Gunn & Kinzer 1949 for the ~6 m/s drop speed. **I cited
  them from memory and did not check them against lab/rnd** (I was told not to read it). Please verify before publishing.

## Checks (lab/out/duel-rain/checks.json): all 28 pass
Format, loudness -14.0 LUFS / -1.5 dBTP, speech start 0.06 s, wpm 176.7, pauses, turn 0.707 (shown 5 frames before
"Both fronts"), payoff 0.82, loop seam 1.74 % pixels, motion by frame 3, coverage bands, cover option colours (A 1.9 %, B 2.38 %),
collisions 0, determinism, spoken numbers = model, wet meters = series (max err < 0.02 g, finals 10/32 and 28/32),
fronts equal at the turn, reveal timing, text fit (PIL ink boxes inside plates with ≥ 8 px, no glyphs touching, plates disjoint and
inside x 56-888 / y 120-1460), captions fit, figures whole and inside the frame and clear of all text for every frame, length 24-31 s.

## Honest weaknesses
- `lab/look.py` returned HTTP 401 (no credentials in this environment), so the vision-model review did not run. I reviewed stills and
  sheet.jpg myself instead.
- The bottom ~20 % (y 1540-1920) is a dark wet foreground with rain, ripples and a faint reflection of the walker. It is not empty, but it is the weakest
  area; a curb or lamp-post layer or a stronger reflection would help.
- 19-26 s has less motion: both people stand under the shelters. The changes in that stretch are the FRONT glow, the verdict plate and the numbers.
- The MODEL note is 26 px, small on a phone. Feet slide slightly, because the stylised stride is not true scale.
- Voice: I chose am_eric without a listening A/B against bf_isabella, since I cannot hear audio. Its pace was tuned with per-sentence
  speeds × 0.92. The owner should compare both voices.
- The loop rewinds the figures with a rewind SFX, the same approach as in Planet.
