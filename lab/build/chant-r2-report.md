# Chant round 2 report (water), 2026-12-03

Output: `lab/out/chant-water/final.mp4` (24.0 s, 1080x1920, 30 fps), `sheet.jpg`, `cover.png`, `frame0.png`,
`checks.json` (all 15 pass), `r2sheet.jpg` (6 stills at half scale). No model API was called.
Round 1 sources are kept for comparison in `lab/out/chant-water/r1_src/`.

## What changed
1. **Pace.** 80 bpm (the schema allows 76-110), 32 beats = 24.0 s. Same 32-beat plan. The roundup is one word per beat (beats 24-28).
   No word needed time-stretching (max stretch 1.00). Measured alignment error is 0 ms against the 40 ms limit.
   Both `daily.py --bpm` and `water.json` now default to 80. `test_offline.py` checks that 76, 80 and 110 are accepted and that 70 and 120 are rejected.
2. **No empty card.** From the first beat of each bar the card shows the language chip, the English word (top left), progress `n/5` (top right), the guide greyed in its pill, and a turning dashed ring with three bouncing dots in the language colour. On the spoken word the native word pops in and the guide pill turns the language colour. The pill flashes again on the echo.
3. **Characters.** Moved into `motion/src/lab/ChantR2.tsx`:
   - The speaker alternates B, A, B, A, B. The other character announces the language and then echoes the native word, which is the repeat-after-me beat.
   - Faces: a closed-mouth smile, an open D-shaped mouth with teeth and tongue, bigger blush, brows that rise on the beat, while talking and while listening, and happy squint eyes on claps and strong beats.
   - Movement: a whole-body bounce with leg squash plus a sway (16 cycles per loop, so it loops seamlessly).
   - Two gestures: the front arm goes up with open fingers on native words, and both arms open on other words.
   - The listener claps on beats 2 and 4 with a burst, and nods while the other one speaks.
4. **Variety.** Each language bar crossfades over 12 frames to its own sky palette and silhouette: es hills, fr coast with a sailboat, it vineyard rows with cypresses, hi river with palms, ja mountain with clouds. Intro and roundup use the base scene, so the loop still matches. There are no costumes. The picture pops (+14%) and splashes on every native, echo and roundup word. In the roundup the card becomes five stacked chips that fill in colour as each word is said.
5. **Music.** Rebuilt in `beat_track`:
   - Softer kick, a bass line (root, root, fifth, octave with an 8th pickup), plucked off-beat chords, 16th shaker and a soft pad.
   - A small tom fill every 2 bars.
   - A drop at beats 22-23 (drums and bass out under the Japanese native and echo), a riser into the roundup and a soft roll into the loop point.
   - Ducking is 8 dB (was 5) and the beat is 6 dB lower than in r1.
   - The tail wraps to the start for the loop.
6. **Bigger.** The picture is 460 px (was 360). The native word starts at 200 px (Latin) or 190 px (CJK/Devanagari) and is fitted to the card. The card is 940x500. Scene share is 0.573 and nothing overlaps the safe-area rects.

## Checks (`checks.json`)
All r1 checks are kept. Format now allows 20-26 s and bpm allows 76-110, as the brief allows. Added checks, measured on the outputs:
- `speakers`: native speakers B,A,B,A,B; echoes A,B,A,B,A; both characters speak in the roundup. Pass.
- `card_not_empty_before_word`: ink fraction in the card's lower band, measured on final.mp4 frames 3 frames after each bar starts, is 0.061 / 0.037 / 0.063 / 0.054 / 0.049 (minimum allowed 0.03). Pass. The French card is lowest because "oh" is short.
- `scene_variety`: 5 distinct scenes. Sky colour at the left edge, sampled when each native word is spoken, differs between every pair of bars by at least 10.1 per channel (minimum allowed 8). Pass.
- `voice_over_music`: voice RMS against the ducked beat inside every word window. Minimum 8.7 dB, median 12.8 dB (minimum allowed 8). This failed at 2.7 dB on the first build, so I lowered the beat 6 dB. Pass.
- `music_seam`: the level step at the loop point is 0.0001. Pass.
- Unchanged checks: loudness -13.7 LUFS / -1.4 dBTP, first word at 0.10 s, loop seam frame difference 2.94, no missing glyphs, no layout overlaps.

## Honest caveats
- I only looked at stills and the 1 fps contact sheet; I did not watch the video with sound, and the music quality is not judged by any check. The owner should listen.
- `look.py` (the vision judge) was not run because of my budget. I checked the stills myself.
- The per-language silhouettes are mostly hidden by the big picture glow and the two characters. What changes clearly is the sky colour, plus glimpses of the boat, vineyard, palms and mountain. A next round could lower the picture glow or raise the silhouettes so the landscapes read better.
- The echo uses the same TTS clip as the first saying (same voice, other character's mouth). It is not a second voice.
- The 0 ms alignment error is exact because clips are placed at their measured onset. The check measures the summed stem independently, as in r1.
- The clap pose is approximate: the back hand is redrawn in front of the torso while clapping.
- The language-to-landscape mapping (`SCENES` in build.py) is keyed by language code. It is code, not data, which is the same as the existing `COLORS` and `VOICES` mappings.
