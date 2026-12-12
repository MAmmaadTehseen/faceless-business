# Acting scenes: assets and licences

Everything in `motion/src/lab/acting/` (rig.tsx, sets.tsx, sets3.tsx, closeups.tsx, props.tsx, Scene.tsx, Gallery.tsx) is drawn in code for this
project (own work, same terms as the repository). No third-party images, sprites, fonts or animation data are used.

- Look: follows the Ten Tongues chant kids in `motion/src/lab/ChantR2.tsx` (round head, big eyes, blush, rounded limbs,
  far-side shade); no code was copied from third parties.
- Rendering: plain SVG inside Remotion (already a project dependency). PixiJS was considered and not needed.
- Font for panel labels: Poppins ExtraBold (SIL OFL, already in `assets/fonts/ofl/`).
- Planner model: LunaRoute `glm-5.3` (free gateway, step `acting` in `lab/kit/llm_config.json`).
