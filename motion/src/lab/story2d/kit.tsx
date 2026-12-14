// story2d/kit.tsx: the drawing kit of the storyboard cartoons (2026-12-14): flat colour, thick ink, everything moves.
// A scene is a React component that gets its shot clock (SP) and draws the thing the sentence names, acting.
// `spiky`, ray bursts and the whip streaks follow claude/toon-pilot's toon/direct.tsx and toon/fx.tsx (copied ideas, own file).
import React from "react";
import { FONT, clamp01, easeInOutCubic, easeOutBack, easeOutCubic, lerp, rand } from "../kit/core";

export const INK = "#231A2E";
export type SP = {
  f: number;                                   // frame inside the shot
  n: number;                                   // shot length in frames
  u: number;                                   // 0..1 through the shot
  mode: string;
  label: string;
  accent: string;
  vf: number;                                  // frame of the whole video (loops that never restart)
  cue: (name: string, d: number) => number;    // frame (inside the shot) a word is spoken; d = fallback as a share of the shot
};
export type Scene = React.FC<SP>;

export const A = (f: number, a: number, len: number) => clamp01((f - a) / Math.max(1, len));
export const io = (f: number, a: number, len: number) => easeInOutCubic(A(f, a, len));
export const out = (f: number, a: number, len: number) => easeOutCubic(A(f, a, len));
export const back = (f: number, a: number, len: number) => easeOutBack(A(f, a, len));
/** falls, lands at `len`, two small bounces: 0 -> 1 */
export const drop = (f: number, a: number, len: number) => {
  const t = (f - a) / len;
  if (t <= 0) return 0;
  if (t < 1) return t * t;
  const b = t - 1;
  if (b < 0.5) return 1 - 0.14 * (1 - Math.pow((b - 0.25) / 0.25, 2));
  if (b < 0.8) return 1 - 0.04 * (1 - Math.pow((b - 0.65) / 0.15, 2));
  return 1;
};
/** a push that rings out: value 1 at the hit, fading over `len` frames */
export const ring = (f: number, at: number, len: number, w = 1.1) => (f < at ? 0 : Math.cos((f - at) * w) * Math.exp(-(f - at) / (len / 3)));
export const L = lerp;
export const R = (...k: (number | string)[]) => rand(k[0], ...(k.slice(1) as number[]));

export const shade = (hex: string, k: number): string => {
  const n = parseInt(hex.slice(1), 16);
  const c = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => Math.max(0, Math.min(255, Math.round(k < 1 ? v * k : v + (255 - v) * (k - 1)))));
  return `rgb(${c.join(",")})`;
};

/** Camera: looks at (x,y) with zoom z; the looked-at point lands at screen (sx, sy). */
export const Cam: React.FC<{ x: number; y: number; z: number; r?: number; sx?: number; sy?: number; shake?: number; f?: number; children: React.ReactNode }> = ({
  x, y, z, r = 0, sx = 540, sy = 800, shake = 0, f = 0, children }) => (
  <g transform={`translate(${sx + shake * Math.sin(f * 2.3)} ${sy + shake * Math.cos(f * 2.9)}) rotate(${r}) scale(${z}) translate(${-x} ${-y})`}>{children}</g>
);

/** Filled shape with ink outline. */
export const P: React.FC<{ d: string; c: string; w?: number; o?: number; ink?: string; t?: string }> = ({ d, c, w = 8, o, ink = INK, t }) => (
  <path d={d} fill={c} stroke={w ? ink : "none"} strokeWidth={w} strokeLinejoin="round" strokeLinecap="round" opacity={o} transform={t} />
);
export const Line: React.FC<{ d: string; c?: string; w?: number; o?: number }> = ({ d, c = INK, w = 8, o }) => (
  <path d={d} fill="none" stroke={c} strokeWidth={w} strokeLinejoin="round" strokeLinecap="round" opacity={o} />
);
/** Inked tube (arm, cable, hose): an ink line under a coloured line. */
export const Tube: React.FC<{ d: string; c: string; w: number; k?: number }> = ({ d, c, w, k = 8 }) => (
  <g fill="none" strokeLinecap="round" strokeLinejoin="round"><path d={d} stroke={INK} strokeWidth={w + k * 2} /><path d={d} stroke={c} strokeWidth={w} /></g>
);
export const Box: React.FC<{ x: number; y: number; w: number; h: number; c: string; r?: number; k?: number; o?: number }> = ({ x, y, w, h, c, r = 0, k = 8, o }) => (
  <rect x={x} y={y} width={w} height={h} rx={r} fill={c} stroke={k ? INK : "none"} strokeWidth={k} strokeLinejoin="round" opacity={o} />
);
export const Dot: React.FC<{ x: number; y: number; r: number; c: string; k?: number; ry?: number; o?: number }> = ({ x, y, r, c, k = 8, ry, o }) => (
  <ellipse cx={x} cy={y} rx={r} ry={ry ?? r} fill={c} stroke={k ? INK : "none"} strokeWidth={k} opacity={o} />
);
export const Grad: React.FC<{ id: string; a: string; b: string; horiz?: boolean }> = ({ id, a, b, horiz }) => (
  <linearGradient id={id} x1="0" y1="0" x2={horiz ? 1 : 0} y2={horiz ? 0 : 1}><stop offset="0" stopColor={a} /><stop offset="1" stopColor={b} /></linearGradient>
);
export const Bg: React.FC<{ id: string; a: string; b: string }> = ({ id, a, b }) => (
  <g><defs><Grad id={id} a={a} b={b} /></defs><rect x={-2000} y={-2000} width={5080} height={5920} fill={`url(#${id})`} /></g>
);

/** Cartoon smoke / dust / steam: a cloud of balls that grows and fades from frame `at`. */
export const Puff: React.FC<{ f: number; at: number; x: number; y: number; r?: number; n?: number; len?: number; c?: string; up?: number; seed?: number; ink?: boolean }> = ({
  f, at, x, y, r = 60, n = 8, len = 22, c = "#FFFFFF", up = 0, seed = 1, ink = true }) => {
  const u = (f - at) / len;
  if (u <= 0 || u >= 1) return null;
  const e = easeOutCubic(u);
  return (
    <g opacity={Math.min(1, (1 - u) * 2.2)}>
      {Array.from({ length: n }, (_, i) => {
        const a = (i / n) * Math.PI * 2 + R(seed, i) * 0.8, d = r * (0.6 + 1.5 * R(seed, i, 2)) * e;
        const rr = r * (0.34 + 0.4 * R(seed, i, 3)) * (1 - 0.55 * u);
        return <circle key={i} cx={x + Math.cos(a) * d * 1.4} cy={y + Math.sin(a) * d * 0.75 - up * e} r={rr} fill={c} stroke={ink ? INK : "none"} strokeWidth={ink ? 5 : 0} />;
      })}
    </g>
  );
};
/** Endless steam from a point. */
export const Steam: React.FC<{ f: number; x: number; y: number; n?: number; r?: number; h?: number; dx?: number; c?: string; o?: number; per?: number }> = ({
  f, x, y, n = 6, r = 26, h = 220, dx = 0, c = "#FFFFFF", o = 0.85, per = 40 }) => (
  <g>{Array.from({ length: n }, (_, i) => {
    const k = ((f / per + i / n) % 1 + 1) % 1;
    return <circle key={i} cx={x + dx * k + 16 * Math.sin(k * 8 + i * 2)} cy={y - h * k} r={r * (0.5 + 1.1 * k)} fill={c} opacity={o * (1 - k) * Math.min(1, k * 6)} />;
  })}</g>
);
export const burst = (cx: number, cy: number, r: number, n = 11, inner = 0.55, seed = 3): string => {
  let d = "";
  for (let i = 0; i < n * 2; i++) {
    const a = (i / (n * 2)) * Math.PI * 2 - Math.PI / 2, k = i % 2 ? inner : 0.82 + 0.3 * R(seed, i);
    d += `${i ? "L" : "M"} ${(cx + Math.cos(a) * r * k).toFixed(1)} ${(cy + Math.sin(a) * r * k).toFixed(1)} `;
  }
  return d + "Z";
};
/** Impact star, popping from `at`. */
export const Bang: React.FC<{ f: number; at: number; x: number; y: number; r?: number; c?: string; len?: number }> = ({ f, at, x, y, r = 120, c = "#FFD23F", len = 12 }) => {
  const u = (f - at) / len;
  if (u < 0 || u >= 1) return null;
  const s = easeOutBack(clamp01(u * 2)), o = Math.min(1, (1 - u) * 3);
  return <g opacity={o}><path d={burst(x, y, r * s)} fill="#FFFFFF" stroke={INK} strokeWidth={8} strokeLinejoin="round" /><path d={burst(x, y, r * 0.66 * s, 11, 0.55, 5)} fill={c} /></g>;
};
/** Rays behind a hero object. */
export const Rays: React.FC<{ x: number; y: number; c: string; f: number; n?: number; o?: number }> = ({ x, y, c, f, n = 14, o = 1 }) => (
  <g opacity={o}>{Array.from({ length: n }, (_, i) => {
    const a = (i / n) * Math.PI * 2 + f * 0.008, w = Math.PI / n, D = 2600;
    return <path key={i} d={`M ${x} ${y} L ${x + Math.cos(a) * D} ${y + Math.sin(a) * D} L ${x + Math.cos(a + w) * D} ${y + Math.sin(a + w) * D} Z`} fill={c} />;
  })}</g>
);
/** Curved motion lines trailing a move. */
export const Speed: React.FC<{ f: number; x: number; y: number; dx: number; dy: number; n?: number; spread?: number; c?: string; w?: number; o?: number }> = ({
  f, x, y, dx, dy, n = 6, spread = 160, c = "#FFFFFF", w = 9, o = 0.8 }) => {
  const len = Math.hypot(dx, dy) || 1, px = -dy / len, py = dx / len;
  return <g opacity={o}>{Array.from({ length: n }, (_, i) => {
    const s = (i / (n - 1 || 1) - 0.5) * 2 * spread, k = ((f * 0.11 + R(7, i)) % 1), a = k * 0.6, b = a + 0.35 + 0.2 * R(8, i);
    return <line key={i} x1={x + px * s + dx * a} y1={y + py * s + dy * a} x2={x + px * s + dx * b} y2={y + py * s + dy * b} stroke={c} strokeWidth={w} strokeLinecap="round" opacity={1 - k} />;
  })}</g>;
};
export const Word: React.FC<{ t: string; x: number; y: number; s: number; c?: string; r?: number; k?: number; anchor?: "start" | "middle" | "end" }> = ({ t, x, y, s, c = "#FFFFFF", r = 0, k = 1, anchor = "middle" }) => (
  <text transform={`translate(${x} ${y}) rotate(${r}) scale(${Math.max(0.001, k)})`} textAnchor={anchor} fontFamily={FONT} fontWeight={800} fontSize={s} fill={c} stroke={INK} strokeWidth={s * 0.2}
    strokeLinejoin="round" paintOrder="stroke">{t}</text>
);
/** Cartoon eye: `look` -1..1 both ways, `open` 0..1. */
export const Eye: React.FC<{ x: number; y: number; r: number; lx?: number; ly?: number; open?: number; pupil?: number; c?: string; lid?: string }> = ({ x, y, r, lx = 0, ly = 0, open = 1, pupil = 0.5, c = "#FFFFFF", lid = "#7FB24A" }) => {
  if (open < 0.12) return <path d={`M ${x - r} ${y} Q ${x} ${y + r * 0.7} ${x + r} ${y}`} fill="none" stroke={INK} strokeWidth={9} strokeLinecap="round" />;
  return (
    <g>
      <circle cx={x} cy={y} r={r} fill={c} stroke={INK} strokeWidth={8} />
      <circle cx={x + lx * r * 0.42} cy={y + ly * r * 0.42} r={r * pupil} fill={INK} />
      <circle cx={x + lx * r * 0.42 - r * 0.16} cy={y + ly * r * 0.42 - r * 0.18} r={r * pupil * 0.34} fill="#FFFFFF" />
      {open < 0.95 ? <path d={`M ${x - r} ${y} A ${r} ${r} 0 0 1 ${x + r} ${y} L ${x + r} ${y - r * 2 * open + r} Q ${x} ${y - r * 2 * open + r * 1.25} ${x - r} ${y - r * 2 * open + r} Z`} fill={lid} stroke={INK} strokeWidth={7} strokeLinejoin="round" /> : null}
    </g>
  );
};
