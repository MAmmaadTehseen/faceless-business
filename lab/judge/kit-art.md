# kit-art.md: art direction for the master Short kit (2026-12-03)

Inputs: lab/out/kit/v1_sheet.jpg and frame0.png (v1), refs c1 (forest sim), c3 (heater cars), c6 (Braess roads),
c8 (keep-off-the-grass crowd), motion/src/lab/kit.tsx, lab/rnd/SUMMARY.md, lab/rnd/scripts.md.
This doc overrides the zone, palette and figure parts of animation.md where they conflict. The facts, beats and VO in scripts.md stay as written.

## 0. Why v1 looks cheap (cause, then the fix)
| symptom | cause in kit.tsx / build | fix |
|---|---|---|
| Bottom third empty | Zones are used as art bounding boxes; the background is flat `#0E1420` outside two boxed panels | The art bleeds over all 1080x1920. Zones only limit **text**. See s1 |
| Legs cut off | `StickFigure` `y` is the **hip**, and the legs draw below it inside `Panel overflow:hidden` | Replace it with `Figure` (s3). Its prop is `groundY` (the feet), and the hip is derived from it |
| Overlapping text | `ModelTag` and `SmallPrint` sit bottom-right, where the figure stands | Each label gets a reserved rect, and moving art never enters a label rect (s7). MODEL moves into the series chip |
| `69.44444444444` | The chip `value` gets a raw float | `fmtInt(v)=String(Math.round(v))`, `fmtFix(v,d)=v.toFixed(d)`, fixed `minWidth` from the **max** string |
| `T+0.0 s`, "seeded test sim" | Debug labels shipped | Delete both. The sim clock appears only where the script asks (`DAY 80 ▶▶`) |
| Dots read as noise | 6 px static dots, no motion cue, no ground | Objects ≥ 24 px. Falling things get streaks, and landings get a splash (s5) |
| Static and boxy | No camera, no depth, every object a flat fill | Camera rig (s6), two-tone shading, ground shadows, grain (s8) |
| Bugs | `viewBox={`0 0 ${W} 240}`}` has a stray `}` (in Headline and Captions). `moveEase` returns `u^3` and drops the `3u²v` term, so it is ease-**in** | Fix both: y = `3*u*v*v*0 + 3*u*u*v*1 + u*u*u` |

The refs share four traits: (1) the world runs edge to edge, (2) objects have mass (shading, shadows, outlines), (3) the comparison is legible at thumbnail size from colour alone, (4) the text is minimal and sits on plates. Copy these traits, not their looks.

## 1. Pixel layout (1080x1920, every frame)
| y (px) | layer | rule |
|---|---|---|
| 0-1920 | **BG world** | Full bleed, never a flat fill. Painted inside the camera group |
| 0-130 | atmosphere | Sky, stars or the top of the scene. Nothing readable (phone status bar) |
| 140-196 | series chip | x 72, 32 px caps, vertical colour. Text e.g. `SCIENCE · MODEL` |
| 224-464 | headline | 2 lines, 88 px Poppins ExtraBold, line pitch 104, centred x 540, max width 936, 10 px stroke `#060A12` |
| 476-512 | clock row | x 72, 32 px muted, only when the script uses it |
| 528-1250 | **stage** | All data and characters. Readable labels x 64-888 only |
| 1266-1440 | captions | Centred x 495 (the centre of 90-900), see s7 |
| 1460-1920 | **foreground** | The world continues (ground, reflections, props, a pile/strip). It must not carry needed info. Darken it: a linear gradient `rgba(6,10,18,0)` at 1460 to `0.45` at 1920 so the YouTube title/handle stay legible |
| x 900-1080 | right rail | Art only. The YouTube buttons cover x 960-1060, y 1000-1720 |

The top 528 px are a **scene band**, not dead space: sky gradient, horizon silhouettes at ≤ 10% luminance contrast behind the headline.
Stacked variants (rain, zipper) are **two depth layers of one world**, not two boxes. The far lane uses ground line y 880 and object scale 0.78; the near lane uses ground line y 1240 and scale 1.0. No panel borders: a lane is separated by a 6 px band of the darker ground colour plus a change in value. The Turn border flash becomes a 10-frame tint of that lane's ground (option colour at 22%).

## 2. Palette
Option colours stay fixed (Okabe-Ito): A `#E69F00`, B `#56B4E9`, highlight `#F0E442`, danger `#D55E00`, good `#009E73`.
Each colour has three tones: **lit** = base, **shade** = base × 0.78 (mix with `#0B1020`), **rim** = base mixed 35% with white. Every solid object uses lit + shade (s3).
Text: `#F5F7FA`, muted `#9AA6BB` (raised from `#8A97AD`, which failed against the new mid tones).
Environment sets, one per Short, so no two consecutive Shorts share a background value (template-rule defence):
| set | sky top → horizon | ground far / near | accents |
|---|---|---|---|
| SPACE | `#05070F` → `#0D1530` | — | stars `#C9D6FF`, Sun `#F0E442`/`#FFB000`, orbits `#2A3850` |
| MAP | ocean `#0B1A2C` → `#10243A` | land `#25344D`, coast `#3C5274` | parchment grid `#163049` |
| NIGHT RAIN | `#0A1222` → `#1B2A44` | `#263650` / `#1D2A40` | lamp `#FFD27A`, windows `#F6C46A`, rain `#AFC3E0` |
| CHART | `#0E1420` → `#141E31` | floor `#1A2438` | tile alt `#22304A` |
| DAY ROAD | top band `#0E1420`; world `#D6DADF` | asphalt `#2B3445`, verge `#7DB46C` | cones `#FF7A1A`/white, trees `#4F9A58` |

## 3. Character construction (`Figure`, replaces `StickFigure`)
An original rounded "bean" person. H = full height: near lane 320 px, far 250 px. Props: `x, groundY, H, facing(±1), outfit, accessory, cycle, phase, wet(0-1)`.
- **Shadow:** ellipse at (x, groundY+2), rx 0.26H, ry 0.035H, `rgba(0,0,0,0.32)`. It shrinks 30% at peak run lift.
- **Shoes:** ellipse 0.11H × 0.05H, `#151A26`, toe toward `facing`.
- **Legs:** two-bone IK. Thigh 0.22H, shin 0.22H, stroke 0.085H, round caps. Hip at `groundY − 0.46H + bob`. Trousers `#2C3A55`; the back leg is drawn first in the shade tone.
- **Torso:** rounded rect 0.25H wide, 0.32H tall (hip-0.02H up to 0.76H), rx 0.11H, outfit lit colour. A shade half is clipped to the side away from the light (light comes from top-left in every scene).
- **Arms:** upper 0.15H, fore 0.14H, stroke 0.075H. Shoulder at torso top + 0.05H. The back arm is drawn first, shade tone; the hand is a circle r 0.04H in skin.
- **Head:** circle r 0.13H, centre at `groundY − 0.87H + bob`, skin from `["#F1C9A5","#C68E63","#8D5A3B"]` (seeded per figure). Eye: dot r 0.014H at 0.55r toward facing. Hair cap: an arc over the top 45%, `#2A1E18`. No mouth, no logo.
- **Accessory:** walker = orange A raincoat (torso lit) + hood; runner = blue B jacket + scarf tail, a 3-point polyline trailing 0.18H that waves with `sin(phase*2)`.
- **Rim light:** 3 px stroke of the rim tone on the lit edge of the torso and head (a path offset, not a blur).
- **Gait math** (φ = 2π·frame/period): walk period 32 f, stride 0.36H, lift 0.06H, arm swing ±22°, bob −0.018H·|cos φ|, lean 3°. Run: period 20 f, stride 0.62H, lift 0.17H, arms bent 95° swinging ±38°, lean 14°, bob −0.04H·|cos φ|, airborne when both feet are above 0.02H. Foot target: `fx = hipX ± facing·(stride/2)·cos φ` (legs π apart), `fy = groundY − lift·max(0, sin φ)`. Knee from the law of cosines, bending toward `facing`. Feet never cross below `groundY`. A unit test checks that over 64 frames.
- **Wet:** outfit lit/shade lerp 0→40% toward `#0B1020` with `wet`; at wet > 0.3, 4-8 seeded 3 px droplets cling to the sleeves.
Cars (zipper) and planets are "characters" too: same lit/shade/rim/shadow rules.

## 4. Environments: construction kit (SVG, all seeded)
- **Sky:** a `linearGradient` with 2-3 stops. Stars: 3 layers (1 px ×140, 2 px ×40, 3 px ×8); the layers parallax at 0.2/0.5/1.0 of camera x; 4 stars twinkle (opacity 0.4-1, period 50-90 f).
- **Silhouettes:** buildings are rects 60-140 wide, 120-420 tall, with lit windows (6x9 px, 18% lit, seeded). Each window flickers off once at most per Short.
- **Ground:** far and near planes. Each has a 2 px top highlight (rim tone at 30%) and a darker 6 px under-edge.
- **Glow without blur:** 4 concentric shapes at alpha 0.20/0.12/0.07/0.04, radii ×1/1.4/1.9/2.6.
- **Reflections** (wet street, ocean): redraw the subject with `scale(1,-1)` about groundY at opacity 0.22, masked by a horizontal stripe `pattern` (4 px on / 3 px off) offset 1 px every 3 frames.
- **Foreground props** (1460-1920): puddles, a curb, grass tufts, a tile pile, a teacup strip. They are large, low in contrast and slow-moving.

## 5. Motion and easing
Fix `moveEase` (s0). Tokens:
| token | curve | frames | use |
|---|---|---|---|
| pop | easeOutBack c1 1.70158 | 6 | chips, tags, word chips |
| settle | `spring({damping:14, stiffness:180, mass:0.6})` | ~14 | verdict card, counters landing |
| move | cubic-bezier(0.2,0,0,1) | 10-14 | UI moves, chip slides |
| camera | easeInOutSine | 30-45 | push-ins, pans |
| draw | easeInOutCubic on stroke-dashoffset | 30-40 | routes, curves, brackets |
| sim | **linear in sim time** | — | sim values are never eased |
- Counters update every 3 frames (`quantFrame`); the digit that changes scales 1.0→1.08→1.0 over 4 f.
- Falling objects (rain, tiles): a streak = a line from (x, y−v·1.5f) to (x,y) at 70% → 0% alpha gradient; a hit spawns 3 splash particles (r 3 px, parabolic, 8 f life).
- Anything idle breathes: chips ±1.5% scale on a 90 f sine, the Sun's rings rotate 0.2°/f, and trees sway ±1.5°. No frame is fully still.
- Loop seam (last 24 f): every animated value, including the camera, `seamMix`es back to its frame-0 value. Check: pixel diff frame 0 vs the last frame below 2%.

## 6. Camera (`<g transform>` wrapping the BG world + stage; text layers sit outside it)
State `{cx, cy, zoom, rot}`, default (540, 960, 1, 0).
- **Drift:** always on. Zoom 1.00→1.04 across the whole Short, plus a 6 px sine pan (period 240 f). It kills the "slideshow" read.
- **Hook punch:** frames 0-12 zoom 1.06→1.00 (the world is already moving at frame 0, so it is not a fade-in).
- **Focus push:** ×1.18 toward the subject over 36 f (camera), hold, return over 30 f. Max 2 per Short.
- **▶▶ whip:** 8 f horizontal smear: offset ±40 px and 3 ghost copies at alpha 0.15 lagging 2/4/6 px. Paired with the sweep SFX.
- **Turn hit:** shake 8 frames, amplitude 10 px decaying ×0.7/f, seeded direction, plus a 2-frame 6% white flash on the turning lane only.
- **Verdict:** zoom out to 0.96 and dim the world 35% (a `#060A12` rect at 0.35) under the card.
Labels that track world objects take their screen position from the camera transform, so text never scales.

## 7. Text system
- **Headline:** white with option words in colour, on a rounded plate `rgba(6,10,18,0.55)` (pad 24/36, r 28) sized to the text. Pinned. It does not move with the camera.
- **Captions** (from c3): 2-3 words, 80 px, white with a 10 px dark stroke. The **spoken word** sits on a `#F0E442` rounded box (pad 6/14, r 12) in `#0E1420` text. The box slides between words with move/8 f. Hard width check: if measured width > 810, split the event.
- **Chips:** `[LABEL value]`, label 34 px caps plus value 46 px tabular, option fill, `#0E1420` text, r 14, 2 px rim-tone top highlight. Docked at fixed rects: lane far x 72, y 548; lane near x 72, y 912; for one-view scenes x 72, y 548 and y 624.
- **Collision rule:** every label registers its rect; the build (check_render.py) fails if any two text rects intersect, if any text rect has x > 888, or if any figure, car or planet AABB enters a text rect for over 6 consecutive frames. Characters keep their heads ≥ 24 px below the chip bottom (far lane: head top ≥ 620).
- **Small print:** 32 px minimum, only inside the verdict card or the clock row. The MODEL disclosure lives in the series chip, plus the verdict card's small print.

## 8. Texture (CPU-safe: no CSS blur, no filters)
- **Grain:** `lab/assets/grain.png` (512², generated once with PIL: gaussian noise σ 28 around 128, grey) tiled across the frame at opacity 0.06. Its offset jumps to a seeded (x,y) every 2 frames.
- **Vignette:** radial gradient overlay, transparent at r 55% to `rgba(0,0,0,0.38)` at the corners.
- **Shading:** lit/shade split on every solid object, plus a 2 px top highlight (rim tone at 35%).
- **Line quality:** round joins and caps everywhere; strokes 3/6/10 px only (a three-weight system).
- **Halftone:** shadow areas of large shapes (land, buildings, bars) get a dot `pattern` (2 px dots on a 7 px grid at 10% black).
Budget: under 900 SVG nodes per frame. Measure on a 2-vCPU runner before the batch.

## 9. The five Shorts: scene direction
Each block: world, frame 0 (the cover, the stop moment), the build, the Turn, the verdict.

### S1: Which planet is closest to Earth? (SPACE)
**Departure from scripts.md:** one shared orrery instead of two columns. Both distance lines leave the same Earth, so the comparison is one glance and the frame fills.
- World: star field over the full frame. The Sun at (540, 860): r 46, four glow rings, with slowly rotating corona spikes (12 thin triangles, alpha 0.15). Orbits are dashed 3 px `#2A3850`: Mercury r 150, Venus r 280, Earth r 388 (scale 388 px/AU). Earth spans y 472-1248, which barely brushes the headline plate, and the orbit art passes behind it at 40% where y < 470.
- Planets: shaded spheres (radial gradient from the rim tone at 30%,30% to the shade tone), with a terminator shade half turned away from the Sun. Earth r 26 blue-green `#3FA7D6`/`#2E8B57` with a white cloud arc; Venus r 22 orange A; Mercury r 15 blue B. Each has a 6-dot fading trail.
- Lines Earth→planet: 10 px option colour, with a distance label riding the line's midpoint (`0.28 AU`), offset to the line's left normal so it stays at x < 888.
- **Frame 0:** Venus sits almost touching Earth, its orange line a stub; Mercury is across the Sun with a long blue line through the corona. It reads as "obviously Venus", with chips `VENUS NOW 0.28` / `MERCURY NOW 1.30`.
- Foreground 1460-1920: two **AVG race tracks** as 1-D rulers (0 to 2 AU, x 90-990, at y 1500 and 1570). A planet icon slides along each ruler at its running average and leaves a coloured fill behind it. These are art, not required reading: the chips carry the numbers.
- Build: ▶▶ whip, then the clock runs. Venus swings behind the Sun, and its line stretches across the whole frame (1.72 AU = 667 px), passing through the Sun's glow with the orange line shown in front.
- **Turn:** the AVG icons on the rulers cross and both rulers flash. The camera pushes ×1.18 onto the chips, and the Mercury chip swaps above Venus with move/12 f.
- Verdict: `MERCURY 1.04 AU` in `#F0E442` 120 px; `Venus 1.14` 48 px muted.

### L1: Chai or tea? (MAP)
**Crop fix:** the script's crop (lat 0-65°) cuts off the Cape, so the Dutch route around Africa cannot be drawn. Use Equal Earth lon −20° to 125°, lat −38° to 68°, fitted to width 1080, which puts the map at about y 520-1460. Ocean bleeds over the full frame.
- World: ocean with a faint graticule (15° lines, `#163049`, 2 px) and halftone in deep water; land with a 2 px coastline highlight. China glows `#F0E442` (4 rings), and a big steaming teacup icon (120 px; steam = 3 sine-wobbling strokes) sits on it.
- Routes are 8 px option-coloured lines with **marching dashes** (dash 18/12, offset −2 px/f), each with a vehicle on its head. Land = a caravan (3 rounded camel-like blobs of decreasing size, bobbing alternately). Sea = a ship (hull trapezoid + triangular sail in the route colour, rocking ±4°, with a V-wake of 2 fading lines).
- Word chips: native word 52 px + romanisation 32 px on a plate, an option-colour left bar, a 2 px leader to a pulsing dot on the country. They pop as the vehicle passes.
- **Frame 0:** the teacup over a glowing China, with a caravan already 80 px west on an orange dashed path and a ship already leaving Amoy on a blue one. Chips `CHA 0` `TE 0`. Two colours leave one cup: an instant "which way?" read.
- Foreground 1460-1920: a shelf of **ten cups/glasses**, each in its culture's typical vessel silhouette (glass, handled cup, handleless bowl), starting grey. Each fills with its route colour (a liquid rect rising over 12 f) when its word lands. At the end: 6 orange, 4 blue.
- **Turn:** camera pan + push onto Iberia (×1.25, 40 f). Portugal floods **orange** with a 2-frame flash, and the orange Macao→Lisbon ship route draws over the blue one in 40 f.
- Verdict: three lines with route-coloured keywords. The camera pulls back to the full map with both routes glowing.

### E1: Run or walk in the rain? (NIGHT RAIN)
- World: one night street. Building silhouettes with lit windows (y 300-880) behind the headline. Far sidewalk ground line y 880 (walker, H 250), road between, near sidewalk ground line y 1240 (runner, H 320, whose bigger scale makes the "obvious wetter" person dominant). Both start at x 120 and head for doors at x 860: a warm doorway rect (90×170 far, 115×220 near) with an awning and a `#FFD27A` light spill polygon on the pavement.
- Lamps: 2 streetlamps (x 330, 690) with a light cone polygon (alpha 0.10) in which the rain streaks brighten. Rain: about 260 streaks over the full frame, 2×22 px, `#AFC3E0` at 55%, 4° slant, 3 speeds (parallax). Hits on a figure spawn a blue B splash on the figure's front/head.
- Foreground 1260-1920: a wet road with **both figures reflected** (stripe-masked), ripple rings in 5 puddles (ellipses growing 0→40 px, fading over 20 f, seeded), and lamp reflections as long vertical glints. This is where v1 was empty. It now holds the most atmospheric part of the frame.
- Chips: `WALK 2` at y 548 and `RUN 2` at y 912, each with a door-progress bar (8 px) built into the chip's bottom edge.
- **Frame 0:** the runner mid-stride and airborne, leaning 14°, jacket spattered with blue splash flashes; the walker mid-step under the hood; heavy rain in lamp light, puddles rippling. It reads "running = soaked", which is wrong, and that is the bait.
- Build: the wetness shading darkens both outfits live (a second, wordless counter). The runner hits the door and steps inside, the door light swells (4 rings), and the RUN chip settles with `HOME` (settle spring). The walker keeps walking alone in the rain for about 10 s of screen time: the loneliness *is* the argument.
- HEAD/FRONT split: two small vertical gauges sit beside the walker (x 64-120, y 640-860): `HEAD` fills steadily, `FRONT` fills proportionally to distance.
- **Turn:** the WALK counter passes 83. Shake, plus the far ground tinted orange for 10 f; the walker's jacket is now visibly darker than the runner's was. Push ×1.18 onto the walker's soaked hood.
- Verdict over the dimmed street: `RUN: 27% FEWER DROPS`. The rain keeps falling behind the card.

### I1: More 1s or 9s? (CHART)
- World: a dark "sorting machine" room. The floor plane runs from y 1180 down, with a 2 px horizon highlight; faint giant numerals 1-9 (300 px, 4% white) sit behind the bars as a wall texture.
- Bars: 9 chutes, x 120-888 (64 wide, 21 gap), outlined 3 px `#2A3850`, open at the top. Each country is a **tile** (64 × bar-height/count) with a 1 px gap, alternating the lit and shade tones of blue B. The orange dashed `EQUAL? 11%` line spans the chutes with its label at the left end.
- Foreground 1460-1920: **the pile**, 237 tiles heaped at random in a mound (seeded positions, slight rotations), dull `#22304A`. Tiles leave the pile in parabolic arcs (apex y 560, 24 f flight, rotating 1-2 turns) and land with a 4 f squash into their chute. The mound shrinks as the bars grow. Data and foreground are one system.
- Named countries (first five): the tile is enlarged to 150×56, a plate carrying `CHINA 1.42 bn` with its first digit in `#F0E442` 44 px, and it flies slower (36 f).
- **Frame 0:** the empty chutes, the orange 11% line, the full pile below, and China's labelled tile at its arc apex, mid-flight toward chute 1. Motion plus the question: where does it land?
- Build: ▶▶ whip, and the tiles stream at 12/s in overlapping arcs (a fountain). Chute 1 overflows the orange line; chute 9 gets a lonely few. Growth arrows (`+100%` / `+11%`) slide in as two chips over chutes 2-3 and 8-9.
- **Turn:** the blue Benford curve draws across the bar tops (draw/30 f, 10 px with a 4-ring glow) and every bar top lights where the curve touches it. Shake.
- Verdict: `STARTS WITH 1: {p1}%` vs `WITH 9: {p9}%`. The pile is now empty; only floor remains.

### B1: Zipper merge or early merge? (DAY ROAD)
The only light-world Short, which keeps the five visually distinct. Top band 0-528 stays `#0E1420` (headline legibility, as c6 does). Below it the world is light concrete, joined by a 24 px soft-edged gradient band.
- World: two parallel two-lane roads (asphalt `#2B3445`), lanes 64 px wide, white 4 px dashes. The upper lane of each road ends in a cone taper at x 780-860 (6 cones: an orange body with a white band, plus a shadow). Verges with grass, trees (circles r 26-40, shade half, shadow offset (8,10)) and a `MERGE AHEAD` sign post at x 420. Road A: y 600-728 (scale 0.85). Road B: y 980-1108.
- Cars: 72×38 rounded rects in the road's option colour, with a darker roof rect, a pale windshield, a shadow offset (5,7) and **brake lights** (two 6×4 `#FF3B30` rects, lit when speed < 10%). They are visible at thumbnail size: a jam reads as a red-dotted line.
- Backup measure: a bracket line under each road from the cone to the last stopped car, end ticks, the chip value in the chip only.
- Foreground 1460-1920: the road B verge continues into a **long tail of road** curving off-screen bottom-left. As the backup grows past the stage, cars visibly queue into this foreground curve (an overflow view), so the jam physically eats the bottom of the frame.
- **Frame 0:** both roads with cones and short queues, brake lights on, a `CLOSED` X sign over each upper lane; in road B one blue car cruising up the empty lane toward the cone. Two identical-looking roads: the viewer has to pick.
- Build: the `RUDE?` tag pops over the cruising car. ▶▶ whip. In road A the upper lane drains empty (shaded `#F0E442` at 15% + `EMPTY LANE`) while the single line stretches left and spills into the foreground curve. In road B the cars alternate at the cone with a tiny zipper-teeth icon that "zips" (two interleaved tooth rows sliding 1 tooth per merge).
- **Turn:** the backup chips diverge. Camera pans down-left ×1.15 to show road A's tail reaching far into the foreground curve, then road B's short tail. Shake on B.
- Verdict: `ZIPPER: UP TO 40% SHORTER` (MnDOT), with `Light traffic? Merge early.` as small print.

## 10. Acceptance checks (add to lab/check_render.py)
1. Content coverage: each 120-px horizontal band of frame 0 has ≥ 25% pixels differing from the flat bg by ΔE > 6 (catches empty thirds).
2. Feet: every Figure's lowest shoe y equals groundY ± 2 and lies inside the frame.
3. Text: no overlaps, no text at x > 888, no figure/car/planet inside a text rect for > 6 f, no `\d\.\d{4,}` in any rendered string.
4. Loop: frame 0 vs the last frame, mean pixel diff < 2%.
5. Thumbnail test: downscale frame 0 to 108×192. The two option colours must each cover ≥ 1.5% of pixels, and the headline must survive as a ≥ 6-px-tall shape.
6. Render: ≤ 4 s per frame on a 2-vCPU runner (950-1000 frames, about 1 h). Otherwise drop halftone, then grain, in that order.

COMPLETE
