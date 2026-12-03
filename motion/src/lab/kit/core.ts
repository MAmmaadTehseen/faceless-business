// kit/core.ts: canvas, zones, palette, easing, seeded randomness, number formats.
// Art direction: lab/judge/kit-art.md. Zones limit TEXT only; art bleeds over 1080x1920.
// Every frame is a pure function of (frame, props): no Math.random, no Date.
import { POPPINS_EB } from "./metrics";

export const W = 1080;
export const H = 1920;
export const FPS = 30;

/** Text zones (y ranges, px). Art ignores them; text must stay inside. */
export const Z = {
  series: { y: 140, h: 56 },
  head: { y: 224, h: 240 },
  clock: { y: 476, h: 40 },
  stage: { y: 528, h: 722 },
  cap: { y: 1266, h: 174 },
  fg: { y: 1460 },
  textMaxX: 888,
  textMinX: 56,
};

export const C = {
  A: "#E69F00", // option A, the "obvious" answer
  B: "#56B4E9", // option B
  hi: "#F0E442",
  danger: "#D55E00",
  good: "#009E73",
  text: "#F5F7FA",
  muted: "#9AA6BB",
  ink: "#060A12",
  bg: "#0E1420",
  night: "#0B1020",
};

// ---------- colour ----------
const rgb = (h: string): [number, number, number] => {
  const n = parseInt(h.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
};
export const mix = (a: string, b: string, t: number): string => {
  const x = rgb(a), y = rgb(b);
  const c = x.map((v, i) => Math.round(v + (y[i] - v) * t));
  return "#" + c.map((v) => v.toString(16).padStart(2, "0")).join("");
};
export const rgba = (h: string, a: number): string => {
  const [r, g, b] = rgb(h);
  return `rgba(${r},${g},${b},${a})`;
};
/** lit / shade / rim / deep tones (kit-art s2). */
export const tones = (base: string) => ({
  lit: base,
  shade: mix(base, C.night, 0.22),
  deep: mix(base, C.night, 0.5),
  rim: mix(base, "#FFFFFF", 0.35),
});

// ---------- seeded randomness ----------
export const hash = (s: string | number): number => {
  let h = 2166136261 >>> 0;
  const str = String(s);
  for (let i = 0; i < str.length; i++) {
    h ^= str.charCodeAt(i);
    h = Math.imul(h, 16777619) >>> 0;
  }
  return h >>> 0;
};
/** Deterministic uniform [0,1) for (seed, ...indices). */
export const rand = (seed: string | number, ...idx: number[]): number => {
  let t = hash(`${seed}:${idx.join(",")}`) + 0x6d2b79f5;
  t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};

// ---------- easing (kit-art s5) ----------
export const clamp01 = (t: number): number => Math.min(1, Math.max(0, t));
export const lerp = (a: number, b: number, t: number): number => a + (b - a) * t;
/** progress of frame through [start, start+len), clamped 0..1 */
export const prog = (frame: number, start: number, len: number): number =>
  len <= 0 ? (frame >= start ? 1 : 0) : clamp01((frame - start) / len);
export const easeOutCubic = (t: number): number => 1 - Math.pow(1 - clamp01(t), 3);
export const easeInOutCubic = (t: number): number => {
  t = clamp01(t);
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
};
export const easeInOutSine = (t: number): number => -(Math.cos(Math.PI * clamp01(t)) - 1) / 2;
/** pop: easeOutBack, for chips and tags only (never body text). */
export const easeOutBack = (t: number, c1 = 1.70158): number => {
  t = clamp01(t);
  const c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
};
/** move: cubic-bezier(0.2, 0, 0, 1), solved numerically. */
export const moveEase = (t: number): number => {
  t = clamp01(t);
  const x1 = 0.2, y1 = 0, x2 = 0, y2 = 1;
  const bx = (u: number) => 3 * u * (1 - u) * (1 - u) * x1 + 3 * u * u * (1 - u) * x2 + u * u * u;
  const by = (u: number) => 3 * u * (1 - u) * (1 - u) * y1 + 3 * u * u * (1 - u) * y2 + u * u * u;
  let lo = 0, hi = 1;
  for (let i = 0; i < 24; i++) {
    const m = (lo + hi) / 2;
    if (bx(m) < t) lo = m; else hi = m;
  }
  return by((lo + hi) / 2);
};
/** settle: damped spring 0 -> 1 (damping 14, stiffness 180, mass 0.6), closed form. */
export const settle = (frame: number, start: number): number => {
  const t = Math.max(0, frame - start) / FPS;
  const k = 180, m = 0.6, c = 14;
  const w0 = Math.sqrt(k / m), z = c / (2 * Math.sqrt(k * m));
  if (t <= 0) return 0;
  if (z < 1) {
    const wd = w0 * Math.sqrt(1 - z * z);
    return 1 - Math.exp(-z * w0 * t) * (Math.cos(wd * t) + (z * w0 / wd) * Math.sin(wd * t));
  }
  return 1 - Math.exp(-w0 * t) * (1 + w0 * t);
};

// ---------- loop seam ----------
/** 0 before the seam, 0..1 (eased) across the last n frames. */
export const seamT = (frame: number, total: number, n: number): number =>
  easeInOutSine(prog(frame, total - n, n - 1));
export const seamMix = (v: number, first: number, s: number): number => lerp(v, first, s);

// ---------- numbers ----------
/** counters update every 3 frames (kit-art s5) */
export const quant = (frame: number, q = 3): number => Math.floor(Math.max(0, frame) / q) * q;
export const fmtInt = (v: number): string => String(Math.round(v));
export const fmt1 = (v: number): string => (Math.round(v * 10) / 10).toFixed(1);

// ---------- text measurement (Poppins ExtraBold) ----------
export const FONT = "Poppins ExtraBold";
export const textW = (s: string, size: number, letterSpacing = 0): number => {
  let w = 0;
  for (const ch of s) w += (POPPINS_EB[ch] ?? 0.62) * size + letterSpacing;
  return w;
};
/** fixed cell width for digits so counters never jitter (Poppins has no tnum). */
export const DIGIT_CELL = 0.66;
export const numW = (s: string, size: number): number => {
  let w = 0;
  for (const ch of s) w += /[0-9]/.test(ch) ? DIGIT_CELL * size : (POPPINS_EB[ch] ?? 0.62) * size;
  return w;
};

export type Rect = { x: number; y: number; w: number; h: number };
export const overlaps = (a: Rect, b: Rect, pad = 0): boolean =>
  a.x < b.x + b.w + pad && b.x < a.x + a.w + pad && a.y < b.y + b.h + pad && b.y < a.y + a.h + pad;
