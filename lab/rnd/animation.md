# animation.md: reusable 2D scene specs for the master Short

Scope: 1080x1920, 30 fps, 25-40 s, code-built in Remotion (`motion/`, pinned 4.0.547) and rendered on GitHub Actions. There is no 3D, no stock footage and no copied characters, songs or art. Structure comes from hooks.md (beats), audio from voice.md, and the frame-0 zones and palette from covers.md. This file turns those into scene specs that can be built.

Evidence labels as in hooks.md: **strong** = primary docs (Remotion, GitHub, YouTube/Google), a peer-reviewed study, or our own data with n >= 30; **weak** = craft convention, vendor claim, ref observation or our inference. No study links any animation parameter to Shorts views, so every timing and size below is a **weak** craft default unless it is marked otherwise. Treat them as starting values to A/B, not facts.

## 0. Non-negotiables (engineering, strong)
- **Frames are pure functions.** Remotion renders frames out of order in several browser tabs. `Math.random()` gives different values per tab, so use `random(seed)` from `remotion` [Remotion docs: random]. Any simulation (fire, traffic, crowd) must be precomputed from a seed into per-frame state with `useMemo`, then indexed by `useCurrentFrame()`. Never step the state inside render. Seed = content id, so a `--rerender` reproduces the same Short.
- **Truthful numbers.** A counter shown on screen must come from the sim state or from a sourced figure in the script, never typed in by hand. If the sim is tuned to reproduce a published result (for example Braess's 65 vs 80 min), the series label says so ("SIMULATED", "MODEL") and the description cites the source (seo.md section 3). QA asserts that the verdict number in the script equals the sim's final counter.
- **CPU-only runners.** Headless Chrome on cloud runners has no GPU. `box-shadow`, `text-shadow`, gradients, `filter: blur()` and `drop-shadow()` are GPU-dependent and slow there [Remotion docs: performance, GPU]. Rules: no blur and no glow filters; no stacked text shadows (our `lib.darkStroke` uses 12 per label, so replace it with solid plates on new scenes); fake glows with a pre-rendered PNG sprite. Measure with `npx remotion benchmark` and `--log=verbose` before setting `--concurrency`.
- **Runner size.** Standard `ubuntu-latest` is 2 vCPU / 8 GB RAM for private repos and 4 vCPU for public ones [GitHub docs; GitHub blog 2024-01-17]. Budget for render: <= 12 min per 35 s Short at 2 vCPU. If a scene misses that, cut element count before adding runners.
- **Element budget.** <= 400 DOM/SVG nodes per frame. Above that (forest cells, crowds, cars) draw the panel on one `<canvas>` per panel from the precomputed state, and keep text in DOM. **weak** (our own rule of thumb; benchmark it).
- **Licence.** Remotion is free "for individuals and companies of up to 3 people"; anything bigger needs a Company Licence [Remotion pricing page]. **strong.** Re-check if the business ever hires.
- **Extra packages** (not installed yet; add pinned to exactly 4.0.547, matching `remotion`): `@remotion/paths` (`evolvePath` for self-drawing lines and routes), `@remotion/shapes`, `@remotion/transitions` (note that a `TransitionSeries` transition *overlaps* the two scenes and shortens the total length, so the audio timeline must be computed after transitions [Remotion docs: TransitionSeries]), `@remotion/noise` (frame-driven wobble for hand-drawn lines).

## 1. Master canvas (all scene types)
Zones are copied from covers.md section 3 and are fixed for every scene. Scene art may bleed into the margins; text and numbers may not.

| zone | y px | x px | holds |
|---|---|---|---|
| top UI margin | 0-200 | — | background; series label chip at y 150-200 |
| headline | 288-520 | 72-1008 | the pinned question, 2 lines max |
| scene | 560-1240 | 48-1032 | the scene type (sections 3-8) |
| labels/numbers | inside scene | 48-888 | option chips, live counters; never x > 888 (right UI column) |
| caption band | 1260-1460 | 90-900 | spoken captions (talk) or one watch-only line |
| bottom UI margin | 1460-1920 | — | art only (ground, road, sea); no text |

**Palette** (covers.md, Okabe-Ito pair for colour-blind safety [Okabe & Ito 2008; Wong, Nature Methods 2011]):

| role | hex | use |
|---|---|---|
| background | #0E1420 | full frame |
| panel fill | #151E2E | panels, plates |
| panel border | #2A3850, 2 px | every panel |
| text | #F5F7FA | headline, captions |
| muted text | #8A97AD | units, small labels (>= 32 px only) |
| option A | #E69F00 orange | first option everywhere: chip, agents, line |
| option B | #56B4E9 sky blue | second option everywhere |
| danger/fire | #D55E00 vermillion | only when it is not an option colour |
| good | #009E73 green | only when it is not an option colour |
| highlight | #F0E442 yellow | the one spoken word in captions; the verdict number |
- Option colours never swap during a Short. A = the "obvious" answer (shown winning first, hooks.md Commit beat).
- Series label chip colour by vertical (the only per-vertical colour): space #22D3EE, languages #A78BFA, everyday science #F0E442, ideas #CC79A7, behaviour #009E73. Chip text #0E1420.

**Type** (all OFL; files in `assets/fonts/ofl`):

| element | font | size px | weight/case | rules |
|---|---|---|---|---|
| headline | Poppins ExtraBold | 88-104 (default 96) | sentence case | line height 1.1; <= 22 chars/line; ends "?"; only option words coloured |
| series label | Poppins ExtraBold | 32 | UPPERCASE, tracking +6% | on chip, padding 10x20, radius 10 |
| option chip | Poppins ExtraBold label 40-48 + counter 44-56 | | label UPPERCASE | chip fill = option colour at 85%, text #0E1420; radius 12; padding 12x18 |
| counters | same font with `font-variant-numeric: tabular-nums` | 44-56 (hero number 140-180) | | fixed-width box, right-aligned so digits never jitter |
| caption (talk) | channel caption font (ASS, existing `render.write_ass`) | 72-84 | 2-3 words | white, black outline, spoken word #F0E442 |
| watch-only line | Poppins ExtraBold | 56-64 | sentence case | on #151E2E plate at 90%, radius 16 |
| small print (units, years) | Poppins ExtraBold | 32-36 | | muted text colour; never below 32 |
- Tabular figures: Poppins may lack a `tnum` table. Test: render "0000" and "1111"; if widths differ, add Inter (OFL 1.1, has `tnum`) for counters only. **weak** until tested.
- Reading time: hold any on-screen line for at least max(1.2 s, characters / 17) seconds. 17 cps is Netflix's children's subtitle rate (adults: 20 cps); we use the slower one because the eye is also following the sim. Max 42 characters per line, 2 lines [Netflix Timed Text Style Guide]. **strong** as subtitle practice, **weak** as transfer to Shorts.

**Motion tokens** (30 fps; frames in brackets). Craft defaults: ease-out for entrances, ease-in for exits, no linear UI motion except counters and sim time. **weak.**

| token | duration | easing | used for |
|---|---|---|---|
| pop | 0.20 s [6] | spring mass 1, stiffness 180, damping 14 (one small overshoot) | chip, label, icon appears |
| move | 0.33 s [10] | `Easing.bezier(0.2, 0, 0, 1)` | element slides, value bar grows |
| scene | 0.50 s [15] | ease-in-out cubic | panel swap, camera pan, zoom |
| count | 0.6-1.2 s [18-36] | ease-out cubic (`lib.easeOutCubic`) | number counting to a value |
| hold | >= 0.5 s [15] | — | any key number stays still before it changes |
| breathe | whole Short | 1-3% scale over 10 s (`lib.PushIn`) | stops still tails, never the main motion |
- Spring defaults in Remotion are mass 1, damping 10, stiffness 100 [Remotion docs: spring]; that bounces visibly, so raise damping to 14 for pops and to 200 (no bounce) for anything carrying text.
- Change cadence: at least one visible change every 2-3 s, and never more than 1.0 s without motion (hooks.md section 5). Two simultaneous moves at most; the eye follows one focal change.
- Speed-ups: a badge "▶▶ ×10" or "YEAR 120 ▶▶" in muted text inside the panel's top-left, plus the rising sweep sound (voice.md). Sim time may jump; UI time may not.
- Transitions between beats: hard cuts or 15-frame slides only. No fades to black, no zoom blurs, no spinning.
- Loop seam: the last 15-30 frames tween every element back to its frame-0 position and counter value (hooks.md section 6). Frame N-1 must differ from frame 0 by less than ~3% of pixels, so the replay looks continuous. QA checks this with a frame diff.

## 2. Shared components to build once
`SeriesChip`, `Headline` (pinned, wraps to 2 lines, colours option words), `Panel` (fill, border, 24 px radius, clip), `OptionChip` (label + tabular counter, pop in), `Counter` (value source, update rate, hold), `SpeedBadge`, `CaptionLine` (watch-only), `VerdictCard`, `LoopTween`, `StickFigure` (section 6), `PathDraw` (wraps `evolvePath`). Every scene type below is a layout of these. Counters update at most 10 times per second (every 3 frames) so digits stay readable, even when the sim runs every frame.

**Beat clock (default 32 s = 960 frames, from hooks.md section 5).** Every scene type maps its events onto this clock. For other lengths, scale the Run beat only.

| beat | s | frames | what the scene must do |
|---|---|---|---|
| pre-roll | -0.8-0 | (not shown) | sim state advanced, so frame 0 already shows motion and non-zero counters |
| Hook | 0-2.5 | 0-75 | headline, both option chips, motion by frame 3, counters live by frame 30 |
| Commit | 2.5-6 | 75-180 | option A visibly "winning" |
| Run | 6-22 | 180-660 | a change every 60-90 frames: speed-up, event, label, number jump |
| Turn | 22-26 | 660-780 | the flip, shown before it is said: 6 px danger border flash for 10 frames + low hit |
| Verdict | 26-30.5 | 780-915 | `VerdictCard` pops; the number is #F0E442 |
| Loop | 30.5-32 | 915-960 | `LoopTween` back to frame-0 layout and values |

---

## 3. Scene A: side-by-side simulation (refs c1, c3)
Use for "which one?" contrasts: two forests, two cars, two strategies, two planets. Two copies of the same world differ in one rule.
- **Layout (stacked, default):** panel A x 60-1020, y 560-880; panel B x 60-1020, y 920-1240 (each 960x320, 40 px gap, 24 px radius). Option chip at panel inset (x 76, top +16), height 64. Sim clock row (small print "YEAR 120 ▶▶ · 3 lightning strikes a year") at y 524-556, x 72-888.
- **Layout (columns, variant):** A x 48-528, B x 552-1032, y 560-1240 (480x680 each). Use when each world is tall (rockets, towers, cups). The B chip sits at x 568, which keeps it left of 888.
- **Sim rendering:** one canvas per panel. Grid worlds: 8 px cells (120x40 per stacked panel). Agent worlds: <= 150 agents per panel. Cell colours: alive/tree #009E73, burning #F0E442 to #D55E00 over 3 frames per stage, burnt #3B2A22, empty #151E2E. Burning cells are the only bright pixels, so the eye lands on them.
- **Motion:** the sim ticks every frame at 1x (1 step = 1 frame); speed-ups run 5-20 steps per frame with the badge visible. Never more than 3 speed-ups. Per-panel counters (`TREES 52%`) update at 10 Hz.
- **Turn:** the B panel's flip event (the big fire, the car engine reheating) is staged inside a 1.5-2.0 s window; the camera never moves, the counter does the talking.
- **Verdict card:** x 120-960, centred on the panel gap (y 790-1010), #151E2E at 94% with a 3 px border in the winning option's colour; line 1 at 64 px #F5F7FA, line 2 at 36 px muted. Both option chips stay visible above and below it.
- **Variation knobs:** cell glyph (square, dot, triangle), world subject (trees, cells, buyers, satellites), stacked vs columns, rule being varied. Change at least two per Short in the same week.
- **Model honesty:** toy models (cellular automaton fire, Drossel-Schwabl-like growth and lightning) show a mechanism, not a forecast. The series label says "MODEL", and the spoken claim must match a real source (example: the wildfire "suppression paradox", Nature Communications 2024, doi 10.1038/s41467-024-46702-0).

## 4. Scene B: agents and traffic (refs c6, c8)
Use for systems where individual choices add up: Braess's paradox, queues, crowds, desire paths, network effects.
- **Strictly top-down 2D.** The refs c6 and c8 are isometric 2.5D; we flatten them (no 3D rule).
- **Layout:** one scene x 48-1032, y 560-1240 (984x680). Node circles r 36 px, 4 px option-colour ring, labels 32 px (START, EXIT) on plates inside the node or left of it. Roads 36 px wide #1C2638, centre dashes 18 on/18 off #2A3850. Two summary chips top-left of the scene (x 64, y 576 and y 652): one per option, each with its hero number ("ROUTE A · 65 min").
- **Agents:** cars are 22x12 px rounded rectangles; people are 10 px circles. Colour by option/route, never by random hue. Budget: <= 300 per frame on one canvas. Spawn 1 agent every 2-4 frames until steady state, so the scene is never empty (pre-roll covers the fill).
- **Movement:** each agent's position is precomputed as distance along a path. Travel time per road uses a congestion function: for idealised paradox demos, the textbook linear form (T/100 min; 4,000 drivers give 65 min without the shortcut and 80 min with it [Braess; standard example on Wikipedia]); for realistic roads, the Bureau of Public Roads curve t = t0(1 + 0.15(v/c)^4). Agents never overlap: minimum gap 6 px, queue behind the car in front.
- **Crowds:** use the boids rules (separation, alignment, cohesion) from Reynolds (SIGGRAPH 1987), with the goal point as a fourth pull. Desire paths: a wear layer under the agents gains 2% opacity per pass and is drawn in #F0E442 at up to 50%.
- **Events:** a road opens with `evolvePath` over 15 frames; a road closes with a vermillion "CLOSED" chip (pop) and a 6 px X. The car stream reroutes within the next 30 frames. A live graph (section 7) may sit in y 1000-1240 if the scene shrinks to y 560-980.
- **Cut from the refs:** slider dashboards, formula banners and three-stat rows. One or two numbers only.

## 5. Scene C: step-by-step experiment (ref c5)
Use for real studies: sunflowers facing east, the marshmallow test, placebo pills, bees and colour.
- **Structure:** SETUP, CHANGE, MEASURE, RESULT, 5-7 s each. A step chip ("STEP 2 · TURN HALF WEST") pops at the scene's top-left (x 64, y 576). The pinned headline stays the question, while the step text goes in the caption band as the watch-only line (c5 swaps its headline every beat, and we do not, per covers.md section 2).
- **Layout:** subjects (plants, cups, people, pots) in one row of 4-8 flat icons on a baseline at y 1100, spaced evenly across x 96-984. Ground fills y 1100-1920 as art. Group labels on chips under the row at y 1130 (still inside the scene). Per-group counters above the groups at y 620-700.
- **Motion per step:** step chip pops in (6 frames), the manipulation animates over 30 frames (rotate, flip with scaleX, heat glow from a PNG sprite), the measurement counts up over 36 frames, and then holds for 30 frames before the next step.
- **Honesty:** every number comes from the paper. Sunflowers example: Atamian et al., Science 2016 (doi 10.1126/science.aaf9793), and Creux et al., New Phytologist 2021 for the heater test. Show the citation in small print (32 px) at the end of the RESULT step, inside the caption band.
- **Variation knobs:** subject icon set, row vs 2x2 grid, which step carries the surprise.

## 6. Scene D: stick figures (refs c2, c4, c7)
Use for expectation vs reality (Jevons paradox, Hofstadter's law, planning fallacy), two-person "who's right?" and language dialogues.
- **Original characters only.** Do not reproduce the refs' painter, mower or the turbaned character. Each figure gets one prop in its option colour (a cap, scarf or bag) and nothing that resembles a known cartoon.
- **Figure geometry (SVG, unit H = figure height; H = 240 px in a stacked panel, 400 px in dialogue):** head circle diameter 0.22H; stroke 0.035H (8 px at H 240), round caps and joins, #F5F7FA; torso 0.32H; arms two segments 0.13H each; legs two segments 0.18H each; eyes 2 dots of radius 0.012H; mouth an arc.
- **Rig:** shoulders, elbows, hips and knees are angles, so poses are data (`pose: {lArm:[-20,40], ...}`). Poses tween with the `move` token. Expressions: neutral, smile, surprise (O mouth, raised brows), tired (droop).
- **Walk cycle:** 16 frames per step, which is about 1.9 steps per second (normal adult walking is above 100 steps per minute [CADENCE-Adults, Tudor-Locke et al.]). Hip swing ±22°, knee 0-35°, body bob 0.02H. Idle: breathe 0.01H over 90 frames; blink 4 frames every 60-120 frames (seeded).
- **Gestures:** anticipation (4 frames the opposite way), action (8 frames, ease-out), settle (4 frames, small overshoot). These are Disney's classic principles [Thomas & Johnston 1981]. **weak** as a views lever.
- **Expectation vs reality layout:** scene A layout (stacked), panel A labelled `EXPECTATION` and panel B labelled `REALITY` on chips. The same figure appears in both. One counter per panel ("fences painted: 1"). A clock or progress icon sits at x 700-860 inside each panel, never right of 888.
- **Dialogue / language layout:** figures stand on a floor line at y 1180, with centres at x 300 and x 780 (H 400). A speech bubble is a plate #F5F7FA, text #0E1420 at 48-56 px, with the tail toward the speaker. For language Shorts, a word card sits above the bubbles at y 580-900: the native word at 140-200 px in its own script (Noto stacks in `lib.FONT_STACKS`), romanisation at 56 px and the English gloss at 40 px muted (reuse the `WordReveal` composition). The mouth opens for 3 frames on each word start from the TTS word timings.
- **No song.** c7 ends in a song; we never use music (voice.md section 5).

## 7. Scene E: self-building graph (ref c8)
Use when the answer is a trend: costs over time, adoption curves, temperature, compounding.
- **Layout (full):** plot area x 120-888, y 600-1180. Axes 3 px #2A3850; gridlines 1 px #1E2940 at quarters; axis labels 32 px muted, y-axis on the left, x labels under y 1180. The plot never extends right of 888, so the end of the line stays clear of the UI column.
- **Layout (paired with a sim):** sim y 560-980, graph y 1000-1240 (axis labels inside the plot area).
- **Line:** 8 px, round caps, option colour; at most 2 series. Draw with `evolvePath` at a constant x-speed locked to sim time. The leading dot (radius 12 px) carries a value chip that sits to its right, flipping to its left once the dot passes x 700.
- **Axes:** fix the range from the data's final extent before rendering, so the y-axis never rescales mid-draw. If one rescale is unavoidable (exponential reveal), animate it once over 15 frames and say it in the caption ("now zoom out").
- **Event markers:** a 2 px dashed vertical line plus a 32 px label pops when the line reaches it. At most 3 markers.
- **Data honesty:** the plotted series is either sim output or a sourced dataset (URL in the description). No smoothing that changes peaks; label units on the axis.

## 8. Scene F: flat map and routes
Use for space (ground tracks, launch sites), languages (where a word is spoken), trade routes, migrations.
- **Data:** Natural Earth 1:110m, already at `motion/public/ne_110m_countries.geojson`. It is public domain and needs no attribution [Natural Earth terms]. **strong.**
- **Projection:** for regions under about 40° across, equirectangular with cos(latitude) x-scaling at the region's centre (what `Map.tsx` already does). For world views that compare areas, use an equal-area projection (Equal Earth via `d3-geo`, ISC licence) so countries are not size-distorted.
- **Style:** sea = background #0E1420; land #2A3850; borders 1.5 px #0E1420; highlighted countries in option colours at 90%; nothing else coloured.
- **Routes:** sampled great-circle arcs, 6 px stroke, drawn with `evolvePath` over 30-45 frames; a 14 px moving dot with a trail of the previous 10 positions fading from 60% to 0% opacity (no blur). City dots radius 8 px with a 36 px label on a plate. If a label would land right of x 888, draw it left of its dot with a leader line.
- **Camera:** at most one pan or zoom per beat, 15-24 frames ease-in-out, zoom no more than 3x per move. Counters (distance, days, speakers) live in chips at the scene's top-left.
- **Space variant:** orbits and ground tracks use the existing `Orbit` composition style; planets are flat discs with one highlight crescent, never textured spheres.

## 9. Scene choice by vertical
| vertical | first choice | second choice |
|---|---|---|
| space | A (two worlds/orbits) | F (ground track map) |
| languages | D (dialogue + word card) | F (where it is spoken) |
| everyday science | A (two cars, two cups) | C (experiment) |
| ideas | D (expectation vs reality) | E (graph) |
| behaviour | B (crowd/traffic) | C (experiment) + E |
- Rotate types so that no two consecutive Shorts on a channel share a scene type, and no scene's art (glyph set, subject icons) repeats within 7 days (covers.md section 5; the 2026-10-01 originality update in hooks.md section 1).

## 10. Pass/fail checks for each render (feed rubric.md)
Automate where marked [auto]; the others are a human or vision-QA look.
- [auto] PASS: no text or number pixels at x > 888 or y > 1460, or in y < 200 except the series chip. FAIL: any chip, counter or caption under the UI columns.
- [auto] PASS: the frame-0 sim state is non-empty (pre-roll ran) and differs from frame 3. FAIL: an empty board or a still first frame.
- [auto] PASS: the last frame differs from frame 0 by under 3% of pixels (loop seam). FAIL: a jump cut, a black tail, an end card.
- [auto] PASS: no 1.0 s window with frame difference below the stillness threshold (the pipeline already checks this). FAIL: a frozen tail while the voice finishes.
- [auto] PASS: two renders from the same seed are byte-identical on 5 sampled frames. FAIL: any `Math.random()` or state stepped in render.
- [auto] PASS: the verdict number in the script equals the sim's final counter (or the sourced figure). FAIL: a hand-typed number.
- [auto] PASS: render time <= 12 min per 35 s on a 2-vCPU runner. FAIL: blur, glow, stacked text shadows, or more than 400 DOM nodes per frame.
- PASS: each on-screen line holds >= max(1.2 s, chars/17). FAIL: a line that flashes by.
- PASS: option colours are distinguishable under a deuteranopia simulation and never swap. FAIL: red/green options, or A changes colour mid-Short.
- PASS: figures, props and scenes are original; no ref's character, layout art, logo or song. FAIL: anything a viewer could match to a ref video.
- PASS: top-down 2D only; flat discs for planets. FAIL: isometric 3D, textured spheres, stock clips.
- PASS: the Short's scene type differs from the previous Short on the channel, and its art set has not appeared in the last 7 days. FAIL: the same template twice in a row.

## 11. Build order (cheapest proof first)
1. Shared components (section 2) plus scene A, because one render shows the whole beat clock. Prove that the frame-0, loop-seam and render-time checks pass.
2. Scene D (stick figures), because two verticals (ideas, languages) use it.
3. Scenes E, B, F, C, in that order. Each reuses the components and adds one new technique (path drawing, agents, projection, step chips).
4. Only after 10 published Shorts per scene type, change any token in section 1, and change one at a time (hooks.md section 8).

## Uncertainties
- No study ties any motion token, size or colour here to Shorts views. All are craft defaults chosen to match the refs and our zones; the only test is Studio "viewed vs swiped" and retention per batch.
- The runner render budget (12 min per 35 s at 2 vCPU) is a guess until `npx remotion benchmark` runs on a real scene. Canvas drawing is also listed as GPU-sensitive, so a dense grid may be slower than expected.
- The 400-node budget and the 3% loop-seam threshold are our own numbers, not Remotion guidance.
- Poppins' tabular figures are untested; Inter may be needed for counters.
- The UI-column limits (x 888, y 1460) come from covers.md, which itself relies on vendor estimates of organic Shorts UI.
- Toy models (fire, traffic, crowds) show a mechanism; viewers may read them as forecasts. The "MODEL" label and sourced verdicts are the mitigation; whether viewers notice the label is unknown.
- Remotion's free licence covers individuals and companies of up to 3 people; if the business grows past that, a paid Company Licence applies.
- I could not open Material Design's motion token page, so the `move` easing (0.2, 0, 0, 1) is the commonly cited M3 "emphasized" curve and is unverified at the source.

Sources: [Remotion: random()](https://www.remotion.dev/docs/random) · [Remotion: spring()](https://www.remotion.dev/docs/spring) · [Remotion: TransitionSeries](https://www.remotion.dev/docs/transitions/transitionseries) · [Remotion: performance](https://www.remotion.dev/docs/performance) · [Remotion: GPU](https://www.remotion.dev/docs/gpu) · [Remotion: server-side rendering](https://www.remotion.dev/docs/ssr) · [Remotion: licence pricing](https://www.remotion.dev/docs/license/pricing) · [Remotion: noise](https://www.remotion.dev/docs/noise-visualization) · [GitHub: hosted runner hardware](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) · [GitHub blog: 4-vCPU runners for public repos, 2024](https://github.blog/news-insights/product-news/github-hosted-runners-double-the-power-for-open-source/) · [Netflix: English timed text style guide](https://partnerhelp.netflixstudios.com/hc/en-us/articles/217350977-English-USA-Timed-Text-Style-Guide) · [Okabe-Ito palette reference (R docs)](https://rdrr.io/github/clauswilke/colorblindr/src/R/palettes.R) · [Wikipedia: Braess's paradox](https://en.wikipedia.org/wiki/Braess%27s_paradox) · [FHWA: BPR volume-delay function](https://ops.fhwa.dot.gov/publications/fhwahop21014/chap4.htm) · [Reynolds 1987, Flocks, herds and schools](https://www.cs.toronto.edu/~dt/siggraph97-course/cwr87) · [Tudor-Locke et al. 2018, walking cadence review](https://pubmed.ncbi.nlm.nih.gov/29858465/) · [Natural Earth: terms of use](https://www.naturalearthdata.com/about/terms-of-use/) · [Atamian et al. 2016 (PDF)](https://nature.berkeley.edu/garbelottoat/wp-content/uploads/atamian-etal-2016.pdf) · [Creux et al. 2021, New Phytologist (PDF)](https://nature.berkeley.edu/blackmanlab/Blackman_Lab/Publications_files/Creux_NewPhyt_2021.pdf) · [Wildfire suppression paradox, Nature Communications 2024](https://research.fs.usda.gov/download/treesearch/67747.pdf) · Thomas & Johnston, *The Illusion of Life* (1981) · `motion/src/lib.tsx`, `motion/src/Map.tsx`, `motion/package.json` · lab/rnd/hooks.md, voice.md, covers.md · lab/refs/c1-c8

COMPLETE
