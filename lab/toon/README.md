# lab/toon: wordless cartoon Shorts (2026-12-07, pilot)

Two original test series, one engine. Music, sound effects and wordless grunts only; no speech, no on-screen text.
General-audience family comedy (YouTube "not made for kids"): humour for teens/adults, nothing baby-ish.

| series | cast | sets | look |
|---|---|---|---|
| `crabwatch` Crab Watch | crab (hero, serious kiosk owner), gull (smug thief) | kiosk, pier, rocks; weather sun / rain / sunset | bright seaside |
| `nightkettle` Night Kettle | kettle (hero, grumpy, wants silence), tap (fixed, drips), toaster (jumpy), moth (loves light) | counter, window, table | 3 a.m. kitchen |

## Pipeline (`run.py`, one Short, nobody watching)
episode seed -> beat sheet (free GLM `toon_story`; Sonnet `toon_story_fb` only if GLM cannot produce a valid sheet after
its one repair) -> **code validator** -> deterministic render -> automatic checks -> keyframe contact sheet ->
**Opus vision judge** (`toon_judge`) -> one repair round from the judge's notes (`toon_repair`, Sonnet: GLM's repairs did not improve the jokes) -> else skip.
GLM gets up to 4 free validator rounds before Sonnet (`toon_story_fb`) is tried.
Nothing is published from here. Every model call lands in `lab/out/toon-<id>/costs.json` (the format
`scripts/lab_budget.py log` already writes to the `costs` table).

```
.venv/bin/python lab/toon/run.py --series crabwatch --episode lid            # needs ANTHROPIC_API_KEY + LUNAROUTE_API_KEY in env
.venv/bin/python lab/toon/build.py crabwatch lab/toon/fixtures/crab_lid.json lab/out/toon-x   # render a hand-written sheet, no model
.venv/bin/python lab/toon/test_offline.py                                    # engine/validator/sound tests, no keys
.venv/bin/python lab/toon/wordless.py lab/out/toon-wordless.json             # Whisper audit: no grunt sounds like a word
```

## Files
- `series/<key>.json`: cast (rig, size, palette, personality, abilities, voice pitch, leitmotif), props (size/edible/
  breakable/switch/cover), 3 sets with named marks and surfaces, weathers, underscore music, episode seeds.
- `engine.py`: the beat grammar (16 verbs: walk_to, fly_to, jump, slip, grab, throw, place, eat, chase, hide,
  react(expression, pose), prop_break, toggle, sfx, camera_zoom, pause), 14 poses, 11 expressions, the validator
  (physics: surfaces, jump heights, reach, lifting, one held prop, fixed/flying characters; structure: 6-10 beats,
  20-40 s, conflict visible at 0.5 s, button gag at the end; no kids wording; repeats: used gags and >60% same action
  sequence), and the frame compiler (anticipation, squash-and-stretch, overshoot/settle, takes, auto camera framing,
  zooms that follow, impact shakes). Cartoon common sense is automatic: a character walks/hops over to a prop it wants,
  drops what it holds to grab something else, hops onto a nearby higher surface.
- `sound.py`: everything synthesised in code (no samples, so no licences or Content ID claims): ~35 SFX, a leitmotif per
  character, a series underscore that stops dead on a 'take', ambience (waves/rain, fridge hum + clock), wordless
  grunts (glottal pulses through vowel filters, one vowel per sound, no syllable glides), two-pass loudnorm -14 LUFS.
- `build.py`: episode -> props.json -> audio -> Remotion `Toon` render -> mux -> keyframe sheet -> checks.
- `run.py`: the model steps (story, judge, repair) and result.json; `used_<series>.json` remembers passed episodes' gags.
- Remotion: `motion/src/lab/Toon.tsx` + `motion/src/lab/toon/{face,rigs,props,sets,fx}.tsx` (code-drawn SVG rigs).

## Not wired yet (waits for the owner's OK on the look)
daily-shorts.yml matrix entry, budget wiring in `scripts/lab_budget.py`, publishing, the YouTube/IG/FB accounts.
