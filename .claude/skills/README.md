# Project skills (installed 2026-12-06 by the research session)

Source: https://github.com/remotion-dev/skills at commit 10b5cd071dbddba63e0cf14f651a0dea529eae53 (skill version 4.0.548).
Licence: Remotion's own docs content, covered by the Remotion License (free for this one-person owner).
Copied: Markdown only from `remotion-markup/`, `remotion-multimedia/`, `remotion-render/`. Left out: `remotion-maps/` (code),
`agents/*.yaml`, and the other skills (best-practices, create, elements, upgrade, studio, saas, maps, interactivity, license).
Reviewed: every copied file read; no scripts, no install hooks, links only to remotion.dev / remotion.media / mediabunny.dev.

Notes for this repo:
- We pin Remotion 4.0.547 (motion/ and lab/explain). Never run `remotion upgrade`; `npx remotion add <pkg>` keeps the pin.
- Renders are headless (GitHub Actions). Studio advice in these skills is optional.
- WebGL effects (light leaks, motion blur, HtmlInCanvas) need `Config.setChromiumOpenGlRenderer('angle')` and a test on a
  runner first; WebGPU is not available on runners.
- `sfx.md` points at remote meme sounds on remotion.media: licence for monetised channels unclear. Keep `pipeline/sfx.py`.
- Evaluation of all other tools (HyperFrames, GSAP skills, Blender MCP, Manim, anidoodle, ...): docs/research/research-tools.md.
