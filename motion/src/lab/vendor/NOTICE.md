# Third-party code and rules used by the lab Shorts (all MIT)

- **Remocn** (https://github.com/Remocn/remocn, MIT, licence in `remocn/LICENSE`): `remocn/frame-rate.ts`,
  `remocn/glide.ts`, `remocn/drift.tsx` are copied from `registry/remocn/{frame-rate,glide,drift}` with only the import
  paths changed. `Drift` gives the explain stage its slow, never-frozen push.
- **claude-remotion-skill** (https://github.com/haidrrrry/claude-remotion-skill, MIT, Copyright (c) 2025 haidrrrry):
  no code copied; its motion rules are applied in `motion/src/lab/Explain.tsx` and `lab/explain/build.py`:
  easeOutExpo entrances (never linear), staggered entrances (4 frames apart), a graded frame (colour grade, vignette,
  grain on top), something moving in the first 15 frames.
- **instagram-agent-skill** (https://github.com/Jakeschincariol/instagram-agent-skill, MIT, Copyright (c) 2026 Jake
  Schincariol, licence in `lab/explain/vendor/ig/LICENSE`): `lab/explain/vendor/ig/hooks.json` (26 hook formulas) and
  `slop.json` (invisible characters, typography, stock words) are copied unchanged and read by `lab/explain/humanize.py`.
