# Chant Short report (2026-12-03)

Built per `lab/build/chant-brief.md`. Fixture `lab/chant/water.json`, written by hand. No model API was called.
Output: `lab/out/chant-water/` (final.mp4, frame0.png, cover.png 2160x3840, sheet.jpg, checks.json, audio_stats.json, meta.json, props.json, mix.wav).

## Files
- `lab/chant/schema.json`: the content contract (word, bpm 96-110, hook, title, description, hashtags, 5 languages, picture shapes).
- `lab/chant/build.py <id> audio|stills|video|all|check|layout`: tier A. Adding a word only needs a new JSON file.
- `motion/src/lab/Chant.tsx` (registered as `Chant` in `motion/src/Root.tsx`): draws only. Every number comes from props.
- `lab/kit/llm.py` + `lab/kit/llm_config.json`: the step client. Each step maps to provider:model, and `LAB_STEP_<NAME>` overrides one step. There is no fallback. It validates JSON against the schema locally, allows one repair, logs every call to costs.json and checks `--max-usd` before each call.
- `lab/chant/daily.py --word X`: tier B (words → verify → picture → hook → title → build → checks → judge → result.json).
- `lab/chant/test_offline.py`: offline tests with a fake transport (no network). They pass.
- `.github/workflows/lab-chant.yml`, plus the helpers `lab/chant/peek.py` and `durations.py`.

## Structure (32 beats at 96 bpm = 20.0 s, 600 frames, loops)
- Intro bar: "Water" (beat 0, at 0.10 s), "Five", "ways". The card shows "WATER / in 5 languages?" from frame 0.
- Five language bars: A says the language name (beat 0); beat 1 is a chime; B says the native word on beats 2 and 3. The card pops in the native script, guide and name.
- Fast round: the five native words on five beats in a row, then a 3-beat snare fill. The intro card returns on beat 30, so the last frame equals frame 0.

## Automated checks (checks.json, all pass)
| check | value |
|---|---|
| format | 1080x1920, 30/1, 20.0 s |
| loudness | -13.8 LUFS, TP -1.3 dBTP |
| first word | 0.10 s |
| beat alignment | max 5 ms (limit 40), measured on the summed voice stem (rising edge through 10% of each word's peak, nearest the beat) |
| stretch | max 1.13 (पानी only); all others 1.0 |
| glyphs | every character is in the font that draws it (Poppins / Noto Sans Devanagari / Noto Sans CJK JP cmaps) |
| layout | no text-art or text-text overlap; text inside the safe area; scene 57.3% of the height; native and guide text fit (PIL-measured) |
| loop seam | mean abs diff between frame 0 and frame 599 = 0.93/255 |

## What works
- I looked at the full 1 fps sheet and stills. The frame is full: sky, sun rays, clouds, lake, hills, trees, path and flowered grass, with nothing empty below the scene. Both characters are whole (head to shoes), flat-shaded, blink, bob on the beat, and open their mouths in time with their own voice (per-speaker RMS). The glass-of-water picture comes from the data file and has a falling drop and bubbles.
- Devanagari (पानी) and Japanese (水) render cleanly, with no missing-glyph boxes.
- The beat (kick, clap, hats, bass, plucked chords, chime, fill) is synthesised in code and wraps its tail into the start, so the audio loops without a seam.

## What fails or is not proven (honest)
- **Tier B has never run live.** No keys were used. Only the offline tests ran: schema, kana rule, repair path, cost maths, budget stop and route override. A live run also failed to start because it was not approved. The LunaRoute `thinking: {"type": "disabled"}` field and the model ids are untested against the live APIs.
- **Pronunciation has not been heard or ASR-checked.** Kokoro's Hindi (hf_alpha) and Japanese (jf_alpha, reading みず) are not verified by ear. Run faster-whisper (`lab/kit/asr.py` style) on `voice_stem.wav` before trusting new words.
- **Intro wording was changed.** "languages" (0.70 s) cannot fit one beat, so A says "Water. Five. Ways." while the card says "in 5 languages?".
- **96 bpm is not a style choice.** Hindi "paani" from hf_alpha is 0.72 s. It fits a one-beat slot only at 96 bpm, after cutting the decay below 8-15% of peak and stretching 1.13×. Words longer than about 0.7 s will make the build stop loudly rather than stretch more than 15%. That is correct behaviour, but some words will fail. The fallback would be a structure change (two-beat slots), which is not built.
- The one-beat "?" placeholder before each native word is a deliberate tease, but the sheet shows it as a near-empty card for about 0.6 s.
- When pointing, both characters' arms cross near the glass's base; they don't cover the picture. Neither character's arm moves much otherwise.
- **The cover is a rendered frame (Hindi card), not a model-made cover.** The `cover` step is mapped in the config but not used.
- The judge prompt sends sheet.jpg (1620x1920) plus frame0. That fits the $0.60 cap at the configured prices (opus $4/$20 per MTok), but the real cost is unmeasured.
- The CI workflow needs `ANTHROPIC_API_KEY`, `LUNAROUTE_API_KEY` and the `LUNAROUTE_BASE_URL` variable. It runs `npm ci` in motion (CI only; locally node_modules stays a symlink). It also installs `fonttools` and `libraqm0`, and assumes requirements.txt brings Pillow.
- I did not use `lab/look.py`. I checked stills and the sheet directly with image reads.
