// kit/space.tsx: SPACE set pieces (kit-art s2, S1): Sun, shaded planets, Earth, orbit rings.
// Flat 2D shading only: radial lit gradient plus a linear terminator; no textures, no 3D.
import React from "react";
import { C, mix, rgba, tones } from "./core";
import { Glow } from "./world";

export const SPACE = { skyTop: "#05070F", skyHorizon: "#0D1530", star: "#C9D6FF", sun: "#F0E442", sunDeep: "#FFB000", orbit: "#2A3850" };

/** Full-bleed space sky. */
export const SpaceSky: React.FC<{ w: number; h: number }> = ({ w, h }) => (
  <g>
    <defs>
      <linearGradient id="spacesky" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor="#0C1433" />
        <stop offset="0.55" stopColor={SPACE.skyHorizon} />
        <stop offset="1" stopColor="#070A16" />
      </linearGradient>
    </defs>
    <rect x={-200} y={-200} width={w + 400} height={h + 400} fill="url(#spacesky)" />
  </g>
);

/** The Sun: core, four glow rings, 12 slowly rotating corona spikes (0.2 deg/frame). */
export const Sun: React.FC<{ x: number; y: number; r: number; frame: number }> = ({ x, y, r, frame }) => {
  const rot = frame * 0.2;
  const spikes = Array.from({ length: 12 }, (_, i) => {
    const a = ((i * 30 + rot) * Math.PI) / 180;
    const len = r * (i % 2 ? 1.9 : 2.5);
    const wa = 0.12;
    return `M${x + Math.cos(a - wa) * r * 0.9},${y + Math.sin(a - wa) * r * 0.9} L${x + Math.cos(a) * len},${y + Math.sin(a) * len} L${x + Math.cos(a + wa) * r * 0.9},${y + Math.sin(a + wa) * r * 0.9} Z`;
  });
  const pulse = 1 + 0.03 * Math.sin((frame / 75) * 2 * Math.PI);
  return (
    <g>
      <Glow x={x} y={y} r={r * 1.5 * pulse} color={SPACE.sunDeep} k={1.1} />
      {spikes.map((d, i) => <path key={i} d={d} fill={rgba(SPACE.sun, 0.15)} />)}
      <defs>
        <radialGradient id="sungrad" cx="40%" cy="38%" r="65%">
          <stop offset="0" stopColor="#FFFBE0" />
          <stop offset="0.45" stopColor={SPACE.sun} />
          <stop offset="1" stopColor={SPACE.sunDeep} />
        </radialGradient>
      </defs>
      <circle cx={x} cy={y} r={r} fill="url(#sungrad)" />
      <circle cx={x} cy={y} r={r} fill="none" stroke={rgba("#FFFFFF", 0.35)} strokeWidth={3} />
    </g>
  );
};

/** Dashed orbit ring. */
export const OrbitRing: React.FC<{ x: number; y: number; r: number; color?: string; opacity?: number; dash?: number; offset?: number; width?: number }> = ({
  x, y, r, color = SPACE.orbit, opacity = 1, dash = 14, offset = 0, width = 3,
}) => (
  <circle cx={x} cy={y} r={r} fill="none" stroke={color} strokeWidth={width} strokeDasharray={`${dash} ${dash * 0.8}`}
    strokeDashoffset={offset} opacity={opacity} strokeLinecap="round" />
);

/** A shaded sphere lit from (lx, ly). */
export const Planet: React.FC<{
  id: string; x: number; y: number; r: number; color: string; lx: number; ly: number; ring?: boolean;
}> = ({ id, x, y, r, color, lx, ly, ring }) => {
  const t = tones(color);
  const d = Math.hypot(lx - x, ly - y) || 1;
  const ux = (lx - x) / d, uy = (ly - y) / d;
  return (
    <g>
      <defs>
        <radialGradient id={`pl-${id}`} gradientUnits="userSpaceOnUse" cx={x + ux * r * 0.35} cy={y + uy * r * 0.35} r={r * 1.35}>
          <stop offset="0" stopColor={t.rim} />
          <stop offset="0.45" stopColor={t.lit} />
          <stop offset="1" stopColor={t.shade} />
        </radialGradient>
        <linearGradient id={`tm-${id}`} gradientUnits="userSpaceOnUse" x1={x + ux * r} y1={y + uy * r} x2={x - ux * r} y2={y - uy * r}>
          <stop offset="0.5" stopColor={C.night} stopOpacity={0} />
          <stop offset="0.62" stopColor={C.night} stopOpacity={0.45} />
          <stop offset="1" stopColor={C.night} stopOpacity={0.7} />
        </linearGradient>
      </defs>
      <Glow x={x} y={y} r={r * 1.15} color={color} k={0.6} />
      <circle cx={x} cy={y} r={r} fill={`url(#pl-${id})`} />
      <circle cx={x} cy={y} r={r} fill={`url(#tm-${id})`} />
      {ring ? <circle cx={x} cy={y} r={r + 5} fill="none" stroke={rgba(t.rim, 0.9)} strokeWidth={3} /> : null}
    </g>
  );
};

/** Earth: ocean disc, two land masses, a cloud arc, terminator away from the light. */
export const Earth: React.FC<{ x: number; y: number; r: number; lx: number; ly: number; frame: number }> = ({ x, y, r, lx, ly, frame }) => {
  const d = Math.hypot(lx - x, ly - y) || 1;
  const ux = (lx - x) / d, uy = (ly - y) / d;
  const spin = (frame * 0.6) % 360;
  return (
    <g>
      <defs>
        <clipPath id="earthclip"><circle cx={x} cy={y} r={r} /></clipPath>
        <radialGradient id="earthsea" gradientUnits="userSpaceOnUse" cx={x + ux * r * 0.35} cy={y + uy * r * 0.35} r={r * 1.35}>
          <stop offset="0" stopColor="#8FD3F0" />
          <stop offset="0.45" stopColor="#3FA7D6" />
          <stop offset="1" stopColor="#1F5E8C" />
        </radialGradient>
        <linearGradient id="earthtm" gradientUnits="userSpaceOnUse" x1={x + ux * r} y1={y + uy * r} x2={x - ux * r} y2={y - uy * r}>
          <stop offset="0.5" stopColor={C.night} stopOpacity={0} />
          <stop offset="0.62" stopColor={C.night} stopOpacity={0.45} />
          <stop offset="1" stopColor={C.night} stopOpacity={0.72} />
        </linearGradient>
      </defs>
      <Glow x={x} y={y} r={r * 1.15} color="#3FA7D6" k={0.7} />
      <circle cx={x} cy={y} r={r} fill="url(#earthsea)" />
      <g clipPath="url(#earthclip)">
        <g transform={`translate(${x} ${y}) rotate(${spin * 0.15}) translate(${-x} ${-y})`}>
          <path d={`M${x - r * 0.7},${y - r * 0.2} q${r * 0.3},-${r * 0.6} ${r * 0.8},-${r * 0.35} q${r * 0.2},${r * 0.4} -${r * 0.1},${r * 0.75} q-${r * 0.4},${r * 0.2} -${r * 0.7},-${r * 0.4} Z`} fill="#2E8B57" />
          <path d={`M${x + r * 0.25},${y + r * 0.2} q${r * 0.45},-${r * 0.15} ${r * 0.6},${r * 0.3} q-${r * 0.1},${r * 0.45} -${r * 0.5},${r * 0.4} q-${r * 0.25},-${r * 0.3} -${r * 0.1},-${r * 0.7} Z`} fill="#3C9D63" />
        </g>
        <path d={`M${x - r * 0.9},${y + r * 0.05} q${r * 0.9},-${r * 0.5} ${r * 1.8},${r * 0.1}`} stroke="#FFFFFF" strokeOpacity={0.85} strokeWidth={r * 0.16} fill="none" strokeLinecap="round" />
        <circle cx={x} cy={y} r={r} fill="url(#earthtm)" />
      </g>
      <circle cx={x} cy={y} r={r} fill="none" stroke={rgba("#BFE8FF", 0.6)} strokeWidth={3} />
    </g>
  );
};

/** Fading dot trail from a list of past positions (newest first). */
export const Trail: React.FC<{ pts: [number, number][]; r: number; color: string }> = ({ pts, r, color }) => (
  <g>
    {pts.map(([x, y], i) => (
      <circle key={i} cx={x} cy={y} r={r * (1 - i / (pts.length + 1)) * 0.55} fill={rgba(color, 0.5 * (1 - i / pts.length))} />
    ))}
  </g>
);

export const lineTone = (c: string, k: number) => mix(c, "#FFFFFF", k);
