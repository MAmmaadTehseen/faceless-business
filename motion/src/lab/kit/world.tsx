// kit/world.tsx: environment pieces shared by every Short (kit-art s4, s6, s8).
// CPU-safe: no CSS blur or filters; glows are concentric alpha shapes.
import React from "react";
import { staticFile } from "remotion";
import { C, H, W, clamp01, rand, rgba } from "./core";

// ---------- camera (kit-art s6) ----------
// The rig is computed per frame in Python (lab/kit/camera.py) so the collision check sees
// exactly what renders. Text layers stay outside the camera group.
export type CamArrays = { zoom: number[]; cx: number[]; cy: number[]; dx: number[]; dy: number[] };
export type Cam = { zoom: number; cx: number; cy: number; dx: number; dy: number };
export const camFrom = (a: CamArrays, f: number): Cam => {
  const i = Math.max(0, Math.min(a.zoom.length - 1, f));
  return { zoom: a.zoom[i], cx: a.cx[i], cy: a.cy[i], dx: a.dx[i], dy: a.dy[i] };
};
export const camTransform = (c: Cam): string =>
  `translate(${540 + c.dx} ${960 + c.dy}) scale(${c.zoom}) translate(${-c.cx} ${-c.cy})`;
/** World point -> screen point under the camera (labels that track objects). */
export const toScreen = (c: Cam, x: number, y: number): [number, number] =>
  [540 + c.dx + (x - c.cx) * c.zoom, 960 + c.dy + (y - c.cy) * c.zoom];

// ---------- glow without blur ----------
export const Glow: React.FC<{ x: number; y: number; r: number; color: string; k?: number }> = ({ x, y, r, color, k = 1 }) => (
  <g>
    {[[2.8, 0.025], [2.4, 0.03], [2.0, 0.04], [1.7, 0.05], [1.4, 0.07], [1.2, 0.09], [1, 0.12]].map(([m, a], i) => (
      <circle key={i} cx={x} cy={y} r={r * m} fill={rgba(color, a * k)} />
    ))}
  </g>
);

// ---------- star field (3 parallax layers, 4 twinklers) ----------
export type Star = { x: number; y: number; r: number; layer: number; tw: number; ph: number };
export const makeStars = (seed: string, area = 1.6): Star[] => {
  const out: Star[] = [];
  const counts: [number, number][] = [[160, 1.1], [48, 1.9], [10, 2.8]];
  const ext = Math.max(W, H) * area;
  counts.forEach(([n, r], layer) => {
    for (let i = 0; i < n; i++) {
      out.push({
        x: (rand(seed, layer, i, 0) - 0.5) * ext, y: (rand(seed, layer, i, 1) - 0.5) * ext,
        r: r * (0.75 + 0.5 * rand(seed, layer, i, 2)), layer,
        tw: i < 2 || (layer === 1 && i < 4) ? 50 + 40 * rand(seed, layer, i, 3) : 0,
        ph: rand(seed, layer, i, 4) * 6.283,
      });
    }
  });
  return out;
};
/** Stars rotate about (ox, oy) by `rot` radians (a rotating frame), and parallax with layer. */
export const StarField: React.FC<{ stars: Star[]; frame: number; ox: number; oy: number; rot: number; color?: string }> = ({
  stars, frame, ox, oy, rot, color = "#C9D6FF",
}) => {
  const cs = Math.cos(rot), sn = Math.sin(rot);
  return (
    <g>
      {stars.map((s, i) => {
        const k = [0.85, 0.93, 1][s.layer];
        const x = ox + (s.x * cs - s.y * sn) * k, y = oy + (s.x * sn + s.y * cs) * k;
        if (x < -10 || x > W + 10 || y < -10 || y > H + 10) return null;
        const a = s.tw ? 0.4 + 0.6 * (0.5 + 0.5 * Math.sin((frame / s.tw) * 6.283 + s.ph)) : [0.45, 0.7, 0.95][s.layer];
        return <circle key={i} cx={x} cy={y} r={s.r} fill={color} opacity={a} />;
      })}
    </g>
  );
};

/** A soft diagonal band of faint dust (Milky Way feel), concentric alpha strips, rotates with the stars. */
export const DustBand: React.FC<{ ox: number; oy: number; rot: number; seed: string; color?: string }> = ({ ox, oy, rot, seed, color = "#6C7FD8" }) => {
  const blobs = Array.from({ length: 26 }, (_, i) => ({
    t: (i / 25 - 0.5) * 2600 + (rand(seed, i, 9) - 0.5) * 120,
    o: (rand(seed, i, 7) - 0.5) * 160,
    r: 90 + 140 * rand(seed, i, 8),
  }));
  const ang = rot - 0.62;
  const cs = Math.cos(ang), sn = Math.sin(ang);
  return (
    <g>
      {blobs.map((b, i) => {
        const x = ox + b.t * cs - b.o * sn, y = oy + b.t * sn + b.o * cs;
        return (
          <g key={i}>
            <circle cx={x} cy={y} r={b.r * 1.6} fill={rgba(color, 0.022)} />
            <circle cx={x} cy={y} r={b.r} fill={rgba(color, 0.03)} />
          </g>
        );
      })}
    </g>
  );
};

// ---------- texture ----------
/** Film grain: tiled noise at 6%, offset jumps every 2 frames (kit-art s8). */
export const Grain: React.FC<{ frame: number; seed: string; opacity?: number }> = ({ frame, seed, opacity = 0.06 }) => {
  const k = Math.floor(frame / 2);
  const ox = Math.floor(rand(seed, k, 0) * 512), oy = Math.floor(rand(seed, k, 1) * 512);
  return (
    <g opacity={opacity} style={{ mixBlendMode: "overlay" }}>
      <defs>
        <pattern id="grainpat" patternUnits="userSpaceOnUse" width={512} height={512} x={-ox} y={-oy}>
          <image href={staticFile("grain.png")} width={512} height={512} />
        </pattern>
      </defs>
      <rect x={0} y={0} width={W} height={H} fill="url(#grainpat)" />
    </g>
  );
};
export const Vignette: React.FC<{ strength?: number }> = ({ strength = 0.38 }) => (
  <g>
    <defs>
      <radialGradient id="vig" cx="50%" cy="50%" r="75%">
        <stop offset="55%" stopColor="#000" stopOpacity={0} />
        <stop offset="100%" stopColor="#000" stopOpacity={strength} />
      </radialGradient>
    </defs>
    <rect x={0} y={0} width={W} height={H} fill="url(#vig)" />
  </g>
);
/** Darken the foreground under the YouTube title/handle (y 1460-1920). */
export const FgDim: React.FC<{ from?: number; to?: number; max?: number }> = ({ from = 1460, to = 1920, max = 0.45 }) => (
  <g>
    <defs>
      <linearGradient id="fgdim" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor={C.ink} stopOpacity={0} />
        <stop offset="1" stopColor={C.ink} stopOpacity={max} />
      </linearGradient>
    </defs>
    <rect x={0} y={from} width={W} height={to - from} fill="url(#fgdim)" />
  </g>
);
/** Top band darken so the headline plate reads over the world. */
export const TopDim: React.FC<{ to?: number; max?: number }> = ({ to = 560, max = 0.5 }) => (
  <g>
    <defs>
      <linearGradient id="topdim" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor={C.ink} stopOpacity={max} />
        <stop offset="1" stopColor={C.ink} stopOpacity={0} />
      </linearGradient>
    </defs>
    <rect x={0} y={0} width={W} height={to} fill="url(#topdim)" />
  </g>
);

export const fadeIn = (frame: number, at: number, len = 6): number => clamp01((frame - at) / len);
