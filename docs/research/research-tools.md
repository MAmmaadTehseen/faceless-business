# Video tooling research for the Shorts engine (2026-12-06)

Stack assumed: Remotion 4.0.547 (motion/), Python pipeline, Kokoro TTS, ffmpeg, headless GitHub Actions, $0 tool budget, monetized channels (commercial use).
Nothing from these repos was installed or executed. Text files were downloaded with `gh api` / raw.githubusercontent at a pinned commit (each copy has a `.COMMIT` file) into
`<scratch>/repos/<owner>_<repo>/`.
Binary/media files and files over 400 KB were skipped. A few large repos (hyperframes, lemo-opuscar, anidoodle, video-shotcraft) were capped at 1,500 text files.

## Summary table

| Name asked | Real repo | What it is | Licence | Activity (stars / last push) | Safety notes | Fit | Verdict |
|---|---|---|---|---|---|---|---|
| Remotion agent skills | github.com/remotion-dev/skills (mirror of remotion monorepo `packages/skills`) | Official SKILL.md packs: markup, captions, render, multimedia, docs, upgrade, maps, studio, elements... | No LICENSE file in the mirror; part of the Remotion monorepo, so the Remotion License applies (free for individuals and companies of up to 3 people) | 8.9k / 2026-12-02, version 4.0.548 | Pure Markdown in the recommended set. Only first-party URLs (remotion.dev, remotion.media, mediabunny.dev, Remotion's public Algolia docs-search key). `remotion-maps` ships .tsx/.mjs assets; `remotion-elements` installs third-party component code; `remotion-upgrade` runs `npx remotion upgrade` | Best fit: written for exactly our renderer, one patch ahead of our pin | **Adopt (subset) as project skills** |
| HyperFrames | github.com/heygen-com/hyperframes | HeyGen's HTML+CSS+GSAP to MP4 framework, CLI, studio app, skills, block registry | Apache-2.0 | 96.6k / 2026-12-06 | CLI telemetry is ON by default; opt out with `HYPERFRAMES_NO_TELEMETRY=1` or `DO_NOT_TRACK=1`. Some skills download media and call HeyGen services. Its internal `motion-doctrine` skill is plain Markdown plus two node scripts | Works headless, but it is a second renderer next to Remotion; switching is a rewrite | **Reference** (read `.claude/skills/motion-doctrine/SKILL.md`); do not adopt the runtime |
| GSAP skills | github.com/greensock/gsap-skills | Official GSAP agent skills (core, timeline, ScrollTrigger, plugins, React, utils, performance) | MIT | 19.6k / 2026-07-29 | Clean Markdown, 8 SKILL.md, no scripts (examples need `npm install`) | Poor fit. GSAP runs on wall-clock time; in Remotion every animation must be a pure function of `useCurrentFrame()`. The skills never mention Remotion, and they tell the agent to "recommend GSAP" by default, which would push it away from `interpolate()`/springs | **Skip as a skill.** Reference only (easing names) |
| Blender MCP | github.com/ahujasid/blender-mcp (redirects to ahujasid/mcp-for-blender) | MCP server plus Blender add-on so an LLM drives a running Blender GUI | GPL-3.0 (MIT copy for parts) | 37.6k / 2026-12-04 | Installer is `curl ... \| sh`, which also pipes astral.sh's uv installer into sh. `execute_blender_code` runs arbitrary Python (optional "safe mode"). Anonymous telemetry, opt out via `DISABLE_TELEMETRY` / `BLENDER_MCP_DISABLE_TELEMETRY`. Has terms plus "premium" hints | Interactive tool for a desktop with Blender open. Useless on CI; headless Blender (`blender -b -P script.py`) needs no MCP | **Skip** |
| "video shotcraft" | github.com/Vincentwei1021/video-shotcraft | Claude/Codex skill for cinematic **product promo** videos in Remotion: 124 "shot recipe cards", Ink Press template, beat sync, SFX sourcing, frame QA | Apache-2.0 | 25.3k / 2026-12-05 | SKILL.md is long and mostly Chinese. Scripts call Freesound (`sfx-source.py`). `publish/upload_post.py` uploads videos to api.upload-post.com, a third-party posting service. Workbench uses vite plus a local server | Built for SaaS promos from your own web pages (screenshots, UI). The shot cards and `references/aesthetic-rules.md` / `sound-design.md` are useful motion vocabulary for Remotion | **Reference** (shot cards); do not install. Sibling `Vincentwei1021/video-talkcraft` (narration-locked motion, 2.7k stars, licence NOASSERTION) is closer to our use but was not audited |
| "arc lab series" | Product: Arc Lab (arclabstudios.com). Public copies: github.com/dieagent/arc-lab-series (8 stars, one push 2026-11-06), aviraorigins/arc-lab (marketing site), singhayushkumar960-cell/arclabseries (3-file imitation) | Paid Claude skill: idea to vote-driven chibi cartoon series in 9:16, characters drawn in code | **Proprietary, "All rights reserved", per-seat, no redistribution.** The dieagent repo looks like an unauthorised redistribution | Not run. Needs an ElevenLabs key; optional Pixabay downloads. The SKILL.md is well behaved (asks before downloads and spending) | We would need to buy seats. Episodic cartoons are a different format | **Skip.** Do not copy anything from the public copies (licence) |
| "desire hook skill" | `mkt-desire-hook-for-video` in github.com/hoanghd218/claude-ai-mastery | Hook writer: dream outcome + relatable character, 5 templates (About Me / If I / To You / Can You / He-She Just Did) | No licence (all rights reserved by default) | 3 stars / 2026-05-09 | Markdown only, read in full, nothing unsafe | Wrong goal: built for lead-gen/sales. Its examples ("make $1,000 in one day", "grew 11,000 followers doing nothing") are exactly the income claims our `BANNED_TITLE` regex blocks | **Skip.** Same repo's `mkt-hook-kallaway` (Vietnamese output) has one useful idea: "single subject, single question" plus spoken = visual = on-screen-text alignment. Reference only |
| "anidoodle" | github.com/alexgreensh/anidoodle | Code-drawn illustration and animation engine, 32 hand-drawn styles, code-written music, adapters for Remotion / HyperFrames / Playwright | Apache-2.0 | 2.8k / 2026-11-05 | Large executable JS engine (spawns ffmpeg). Fetches the CC0 VCSL sample library from raw.githubusercontent. Optional calls to OpenAI / ElevenLabs / Gemini / Figma | Interesting for a drawn-style channel (howitworksdrawn). Has a real Remotion adapter (canvas driven by `useCurrentFrame()`). Heavy to vet | **Reference / later pilot** in a sandbox branch; not a project skill |
| Manim | github.com/ManimCommunity/manim (and github.com/3b1b/manim) | Python maths-animation engine | MIT (both) | Community 43.6k, v0.22.1 2026-10-27, active. 3b1b 97k, last release v1.7.2 2024-12 | Normal PyPI package. Needs Cairo/Pango; LaTeX only for MathTex (large apt install on CI). 3b1b ManimGL needs OpenGL, poor headless fit | Community edition renders headless on Actions. Could make equation/graph inserts as mp4 clips for the explain channels; adds a second render stack | **Reference / optional later** (Community edition only) |
| "brag" | github.com/latent-spaces/brag | `/brag` and `/brag-slim`: turns a software project or URL into a ~20 s product launch video (HyperFrames, music, share copy) | MIT | 23.5k / 2026-11-15 | `/brag` runs `npx hyperframes ...` (telemetry as above) and `uv run` of a librosa cue script. `/brag-slim` asks before any install. Advertises letsbrag.app | Software launch videos; nothing for fact Shorts | **Skip** |
| "uashu art motion" | github.com/alchaincyf/huashu-art-motion (花叔 / Huashu) | Chinese art-animation skill: 36 art styles, 9 explainer grammars (3b1b, Kurzgesagt, Vox, whiteboard, finance chart, kinetic type), shot-list lint, QA, deliver gate | MIT | 8.3k / 2026-12-05 | Own Playwright/JS engine plus `uv run` Python scripts. Optional voice cloning through ByteDance openspeech. Fetches Wikimedia references | Not Remotion. Its director rules are directly transferable to Remotion: camera moves as punctuation, no all-zoom-in pacing, one style and palette per film, no blue-purple "AI slop" gradients, real footage first, ≤30% text-led shots, 2-6 s per shot | **Reference** (port its rules into `lab/explain` prompts) |
| "lemo opuscar" | github.com/lemomo-ai/lemo-opuscar | 99 code-made "film styles" (STYLE.md each) plus demos and a Claude Code plugin | Mixed: code MIT; **all Markdown, including the skill and STYLE.md files, CC BY-NC 4.0** plus an extra permission to use them for your own films; commercial licence needed to put them into a "product or service run for commercial advantage"; demo films CC BY 4.0 | 26.3k / 2026-11-26 | Tools download from hf-mirror.com (Chinese HF mirror) and johnvansickle.com ffmpeg builds. Excludes Anthropic's Clawd and third-party marks from the licence | Baking the style docs into an automated, monetized pipeline is a grey zone under the licence | **Reference only** (watch the gallery for look ideas; do not copy docs into the pipeline without a commercial licence) |
| Motion Canvas | github.com/motion-canvas/motion-canvas | TS generator-based animation with editor | MIT | 20.8k / last push 2026-07-02, last release 2024-12 | n/a | Slowing; overlaps Remotion | **Skip** |
| Revideo | github.com/redotvideo/revideo (now midrender/revideo) | Motion Canvas fork for headless rendering | MIT | 4.3k / 2026-07-15 | n/a | Slowing; overlaps Remotion | **Skip** |
| Remotion templates | github.com/remotion-dev/template-* | Official starters; relevant: `template-tiktok` (word-by-word captions), `template-audiogram`, `template-prompt-to-video`, `template-music-visualization` | Remotion License | tiktok 313 stars, updated 2026-12-05 | template-tiktok uses whisper.cpp; prompt-to-video calls OpenAI and ElevenLabs | Caption and page patterns worth reading; we already have exact Kokoro word timings | **Reference** (template-tiktok caption pages) |
| Similar: YouTube agent skills | github.com/Jakeschincariol/youtube-agent-skill | 11 small skills (yt-script with 21 hook formulas and `hookscore.py`, yt-shorts, yt-package, yt-retention...) | MIT | 9.0k stars, 2.4k forks, single commit 2026-09-16 | Python scripts are stdlib-only (json/re/csv); no network seen in a grep (not a full read). Markdown is short | Hook and retention heuristics overlap our `pipeline/hooks.py` and retention review | **Reference** (compare `skills/yt-script/hooks.json` with our hook angles) |
| Similar, not audited | haidrrrry/claude-remotion-skill (1.6k, MIT, 2026-08), social-media-skills/remotion-shorts-skill (30, MIT), alchaincyf/huashu-motion (3.5k, MIT) | Third-party Remotion skills | as listed | | Not read | The official Remotion skills already cover them | Not needed |

## Recommended adoption: Remotion official skills (exact files)

Source: `<scratch>/repos/remotion-dev_skills/skills/` at commit `10b5cd071dbddba63e0cf14f651a0dea529eae53` (skill version 4.0.548; our pin is 4.0.547).
Copy the top-level split skills, not the nested `remotion-best-practices/` copies (those differ only in link style).

Copy to `.claude/skills/` (or `motion/.claude/skills/`):

1. `remotion-markup/SKILL.md` plus these 33 files (every file read in full):
   `3d.md arabic-text.md audio-visualization.md audio.md calculate-metadata.md color-correction.md compositions.md connected-compositions.md cropping.md effects.md embedding-videos.md ffmpeg.md gifs.md google-fonts.md html-in-canvas.md images.md light-leaks.md local-fonts.md lottie.md measuring-dom-nodes.md measuring-text.md motion-blur.md multi-scene-video.md parameters.md sequencing.md sfx.md silence-detection.md text-highlights.md timing-props.md timing.md transitions.md video-editing.md video-matting.md`
   Leave out `remotion-markup/remotion-maps/` (contains .tsx/.mjs assets) and `agents/` (OpenAI display metadata; harmless but unused).
2. `remotion-multimedia/SKILL.md`, `get-audio-duration.md`, `get-video-dimensions.md`, `get-video-duration.md`.
3. `remotion-render/SKILL.md`, `transparent-videos.md` (leave out `opentimeline.md`, which I did not read and we do not need).
4. Optional: `remotion-captions/SKILL.md`, `display-captions.md`, `import-srt-captions.md`, `transcribe-captions.md`. Low value: transcription needs a GPU (whisper-webgpu), and display installs the "Basic Captions" Element through `npx remotion elements use` (remote code). We already have exact Kokoro word timings.
5. Optional: `remotion-docs/SKILL.md`. It searches Remotion's docs through Algolia with Remotion's public search-only key and fetches remotion.dev `.md` pages. Fine for a developer agent; never needed on CI.

Do not copy: `remotion-best-practices` (the router tells the agent to open Studio and links to skills we leave out), `remotion-create`, `remotion-elements` (installs third-party component code), `remotion-upgrade` (would move us off the 4.0.547 pin), `remotion-maps`, `remotion-saas`, `remotion-studio`, `remotion-interactivity`, `remotion-license`.

Safety check of the copied files: all Markdown, no scripts, no curl/wget, no install hooks, no telemetry, no instructions aimed at the agent beyond Remotion usage. Network references are only remotion.dev, remotion.media sample assets, mediabunny.dev and one lottiefiles example URL. Commands mentioned are `npx/bunx remotion add|render|ffmpeg`, plus `pip install OpenTimelineIO` in the uncopied opentimeline.md.

Project caveats to write next to the copied skills (for example in `motion/CLAUDE.md`):
- These docs favour Studio-editable `Interactive.*` markup and opening Studio. Our renders are headless and programmatic, so treat Studio guidance as optional.
- `@remotion/effects`, `lightLeak()`, `<HtmlInCanvas>` and motion blur need WebGL on render: `Config.setChromiumOpenGlRenderer('angle')` / `--gl=angle`. Test this on an Actions runner before relying on it. Some effects need WebGPU, which runners lack.
- `sfx.md` points at remotion.media meme sounds ("vine-boom", "spongebob-fail", "windows-xp-error"...) and a third-party soundcn repo. Their licensing for monetized channels is unclear, and fetching them at render time adds a network dependency. Keep using `pipeline/sfx.py`.
- `npx remotion add <pkg>` installs the version matching the project, so the 4.0.547 pin holds. Confirm each package exists at 4.0.547 (`@remotion/media` and `@remotion/effects` do).
- Licence: the mirror repo has no LICENSE. The content comes from the Remotion monorepo (Remotion License). A one-person owner qualifies for the free licence. Remotion's own docs ask companies that need a licence to pass `--license-key`.

## Details per tool

**HyperFrames (heygen-com/hyperframes).** HTML, CSS and seekable GSAP timelines rendered deterministically to MP4 through headless Chrome; Node ≥ 22.19. It has a `remotion-to-hyperframes` skill and a block registry. Telemetry is on by default. Its internal `.claude/skills/motion-doctrine/SKILL.md` (read in full, Markdown only; the referenced `scripts/seam-gate.mjs` / `seam-stamp.mjs` were not read and are HyperFrames-specific) states a strong, framework-neutral motion law:
- The vector law: exit and entry share the same axis and direction, matched speed, and the cut lands mid-motion on both sides.
- One dominant "current" direction per film.
- Never crossfade.
- No idle wobble or breathing loops.
- A 0.3-0.75 s pause before the climax.
- Single entry ≤ 800 ms, exit about 75% of entry, total stagger ≤ 500 ms.
- No bounce or elastic eases.
- Only 2-3 transition types per film.

These port directly to Remotion `interpolate()`/TransitionSeries code and would help our cut rhythm. Use them as a reference and rewrite them in our own words rather than copying (Apache-2.0 allows copying with attribution if preferred).

**GSAP skills.** These are well written but assume real-time playback. In Remotion you could drive a paused `gsap.timeline()` with `tl.seek(frame / fps)`, but nothing in these skills covers that, and Remotion's own `interpolate`/`Easing`/`spring` already give the same eases deterministically. Not worth adding: it would steer the agent toward a second animation system.

**Blender MCP.** This is a socket bridge from an MCP server to a Blender add-on inside a running Blender UI, which does not fit unattended CI. If we ever want 3D, Remotion's `@remotion/three` (covered in the copied `3d.md`) or a plain headless `blender -b` script is the route.

**video-shotcraft.** Strong craft content (shot cards with reference implementations, aesthetic rules, final-review checklist, beat sync), but aimed at product promos from real UI screenshots. Worth mining `references/shots/*` and `references/aesthetic-rules.md` for motion ideas on lab/explain cards. Do not run `publish/upload_post.py` (third-party upload service) or the Freesound fetcher.

**Arc Lab Series.** A commercial, per-seat skill; the GitHub copies appear unauthorised. Skip it on licence grounds. Its published rules (original characters only, no AI video, safe-zone checks under app buttons) match what we already do.

**Desire hook / Kallaway hook.** The desire framework targets lead-gen and conflicts with our no-income-claims rule. The single-subject-single-question idea and spoken/visual/text alignment are already covered by hooks.py plus the hook card. Nothing to add.

**anidoodle.** A serious, deterministic, code-drawn art engine with a Remotion adapter: a canvas keyed to `useCurrentFrame()`, audio from `film.audio()`. It is the most promising "new look" option for a drawn channel, but it is a large executable codebase with optional paid-API hooks and a sample-library download. If wanted, pilot it in a throwaway branch with network off except the CC0 VCSL fetch, and vet the engine first.

**Manim.** Community edition v0.22.1 is actively maintained, MIT, and renders headless. Cost on CI: Cairo/Pango plus optionally TeX Live (a large download per run unless cached). Only worth it for equation-heavy Shorts; Remotion SVG plus `@remotion/layout-utils` covers charts.

**brag.** Launch-video skill for software. Not relevant.

**huashu-art-motion.** Chinese-language and Playwright-based, but its director rules are the best plain-language pacing guidance found. Suggested port into `lab/explain` prompts:
- Camera moves are punctuation: slow push for transitions, fast push or slam only for reveals, numbers and punchlines.
- Never three push-ins in a row; vary push, pull and pan.
- Something must always be happening on screen, but not idle wobble.
- One style and one palette for the whole video.
- No blue-purple or neon gradients.
- Real footage or images fill the frame first; code annotates them.
- 2-6 s per shot; text-led shots ≤ 30%.

**lemo-opuscar.** Huge style library. The licence makes the docs non-commercial except for "your own films". An automated monetized pipeline that bakes the docs in is a grey zone, so ask LemoLab for a commercial licence before copying any STYLE.md into the repo. The gallery is fine to browse for ideas.

## What I did not do
- I did not read every file of the large repos (hyperframes, opuscar, anidoodle, shotcraft, huashu). Only the files named above were read in full; the rest were grep-scanned for network hosts, exec and telemetry.
- I did not audit video-talkcraft, claude-remotion-skill, remotion-shorts-skill or huashu-motion.
- No code from any repo was run.
