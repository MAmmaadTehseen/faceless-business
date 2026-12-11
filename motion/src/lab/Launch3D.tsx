// Launch3D.tsx: real-motion 3D Short (Escape Velocity showcase, 2026-12-11). One three.js canvas renders the current
// shot from the launch3d shot library (vehicle, particles and camera all move); hard cuts with a short flash between
// shots; captions, number callouts and the channel end card on top (same look as Broll). Layout from
// lab/motion3d/make_launch.py.
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { C, W, H } from "./kit/core";
import { CapEvent, useKitFont } from "./kit/text";
import { Grain, Vignette } from "./kit/world";
import { EndCard, EndCardProps } from "./kit/endcard";
import { CalloutView, Captions } from "./Broll";
import { SHOTS, Tex } from "./launch3d/shots";
import { useTex } from "./launch3d/util";
import { Post } from "./launch3d/look";

type Shot = { kind: string; from: number; to: number };
// bloom per shot: strong on engine fire, gentle in space so the Moon and Earth stay crisp
const BLOOM: Record<string, number> = { ignition: 0.75, tower: 0.7, ascent: 0.65, staging: 0.7, orbit: 0.45, translunar: 0.35,
  lunarorbit: 0.3, earthrise: 0.35, splashdown: 0.45 };
type Callout = { t: string; from: number; to: number };
export type Launch3DProps = {
  frames: number; seed: string; accent: string; shots: Shot[]; captions: CapEvent[]; callouts: Callout[];
  endcard?: EndCardProps; cap: { y: number; size: number }; overlay?: boolean;
};

export const Launch3D: React.FC<Launch3DProps> = (p) => {
  useKitFont();
  const f = useCurrentFrame();
  const tex: Tex = {
    earth: useTex("launch3d/earth_day.jpg"), clouds: useTex("launch3d/earth_clouds.jpg"),
    moon: useTex("launch3d/moon_color.jpg"), moonH: useTex("launch3d/moon_height.jpg"),
    patchC: useTex("launch3d/moon_patch_color.jpg"), patchH: useTex("launch3d/moon_patch_height.jpg"),
  };
  const idx = Math.max(0, p.shots.findIndex((s) => f >= s.from && f < s.to));
  const s = p.shots[idx] ?? p.shots[p.shots.length - 1];
  const Shot = SHOTS[s.kind];
  const lf = f - s.from;
  const flash = idx > 0 && lf < 3 ? 0.35 * (1 - lf / 3) : 0;
  const overlay = p.overlay !== false;
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <ThreeCanvas width={W} height={H} flat shadows="percentage" gl={{ antialias: true, preserveDrawingBuffer: true, powerPreference: "high-performance" }}
        camera={{ fov: 45, near: 0.3, far: 20000, position: [0, 0, 10] }}>
        {Shot ? <Shot key={`${idx}`} f={lf} len={s.to - s.from} tex={tex} /> : null}
        <Post frame={f} bloom={BLOOM[s.kind] ?? 0.5} warm={s.kind === "splashdown" ? 0.6 : 1} />
      </ThreeCanvas>
      {flash > 0 ? <AbsoluteFill style={{ backgroundColor: "#fff", opacity: flash }} /> : null}
      {overlay ? (
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
          <defs>
            <linearGradient id="l3top" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#000" stopOpacity={0.35} /><stop offset="1" stopColor="#000" stopOpacity={0} />
            </linearGradient>
            <linearGradient id="l3bot" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#000" stopOpacity={0} /><stop offset="1" stopColor="#000" stopOpacity={0.5} />
            </linearGradient>
          </defs>
          <rect x={0} y={0} width={W} height={380} fill="url(#l3top)" />
          <rect x={0} y={1150} width={W} height={770} fill="url(#l3bot)" />
          <Vignette strength={0.28} />
          <Grain frame={f} seed={p.seed} opacity={0.015} />
          {p.callouts.map((c, i) => <CalloutView key={i} c={c} f={f} accent={p.accent} />)}
          {!p.endcard || f < p.endcard.from ? <Captions events={p.captions} frame={f} y={p.cap.y} size={p.cap.size} /> : null}
          {p.endcard ? <EndCard e={p.endcard} f={f} fillOf={(c) => (c === "accent" ? p.accent : c === "muted" ? C.muted : C.text)} /> : null}
        </svg>
      ) : null}
    </AbsoluteFill>
  );
};
