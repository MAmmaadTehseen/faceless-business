// motion/src/lab/kit.tsx — shared kit for the master Short style.
// Direction: lab/judge/kit-art.md (overrides animation.md zones/palette).
// 1080x1920 full-bleed world; zones limit TEXT only. Art bleeds everywhere.
// CPU-runner rules: no blur, no glow, no text-shadow, no CSS filters.
// Frames are pure functions: all randomness is seeded, all sims precomputed
// by the caller and passed in as props.
import React from "react";
import { Easing, interpolate, spring } from "remotion";

// ---------- canvas ----------
export const W = 1080;
export const H = 1920;
export const Z = {
  series: [140, 196],     // series chip
  head: [224, 464],       // pinned headline (2 lines of 88px, pitch 104)
  clock: [476, 512],      // clock row (small print) when used
  stage: [528, 1250],     // all data + characters; readable labels x 64-888
  cap: [1266, 1440],      // burned captions
  fg: [1460, 1920],       // foreground art (never needed info)
  maxTextX: 888,
};

// ---------- palette (kit-art s2) ----------
export const C = {
  bg: "#0E1420",
  text: "#F5F7FA",
  muted: "#9AA6BB",
  optA: "#E69F00", // orange — the "obvious" answer
  optB: "#56B4E9", // sky blue
  danger: "#D55E00",
  good: "#009E73",
  hi: "#F0E442",
  ink: "#060A12", // darkest tone: strokes, plates, shadow mix
  panel: "#151E2E",
  border: "#2A3850",
};
export const VERTICALS: Record<string, string> = {
  space: "#22D3EE",
  languages: "#A78BFA",
  science: "#F0E442",
  ideas: "#CC79A7",
  behaviour: "#009E73",
};
/** Environment sets (kit-art s2) — one per Short. */
export const SETS: Record<string, {
  skyTop: string; skyHorizon: string;
  groundFar: string; groundNear: string; accents: Record<string, string>;
}> = {
  SPACE: { skyTop: "#05070F", skyHorizon: "#0D1530", groundFar: "#0D1530", groundNear: "#05070F", accents: { star: "#C9D6FF", sun: "#F0E442", orbit: "#2A3850" } },
  MAP: { skyTop: "#0B1A2C", skyHorizon: "#10243A", groundFar: "#25344D", groundNear: "#10243A", accents: { land: "#25344D", coast: "#3C5274", grid: "#163049" } },
  RAIN: { skyTop: "#0A1222", skyHorizon: "#1B2A44", groundFar: "#263650", groundNear: "#1D2A40", accents: { lamp: "#FFD27A", window: "#F6C46A", rain: "#AFC3E0" } },
  CHART: { skyTop: "#0E1420", skyHorizon: "#141E31", groundFar: "#1A2438", groundNear: "#141E31", accents: { tileAlt: "#22304A" } },
  ROAD: { skyTop: "#0E1420", skyHorizon: "#0E1420", groundFar: "#D6DADF", groundNear: "#D6DADF", accents: { asphalt: "#2B3445", verge: "#7DB46C", cone: "#FF7A1A", tree: "#4F9A58" } },
};

// ---------- colour utils ----------
const hex2 = (h: string): [number, number, number] => {
  const n = parseInt(h.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
};
export const mix = (a: string, b: string, t: number): string => {
  const [r1, g1, b1] = hex2(a); const [r2, g2, b2] = hex2(b);
  const r = Math.round(r1 + (r2 - r1) * t), g = Math.round(g1 + (g2 - g1) * t), bl = Math.round(b1 + (b2 - b1) * t);
  return `rgb(${r},${g},${bl})`;
};
export const rgba = (h: string, t: number): string => {
  const [r, g, b] = hex2(h);
  return `rgba(${r},${g},${b},${t})`;
};
/** lit / shade / rim tones of an option colour (kit-art s2). */
export const tones = (base: string) => ({
  lit: base,
  shade: mix(base, "#0B1020", 0.22), // base x 0.78
  rim: mix(base, "#FFFFFF", 0.35),
  deep: mix(base, "#0B1020", 0.45),
});

// ---------- seeded random (pure frames; no Math.random) ----------
export const hashSeed = (s: string | number): number => {
  const str = String(s);
  let h = 1779033703 ^ str.length;
  for (let i = 0; i < str.length; i++) {
    h = Math.imul(h ^ str.charCodeAt(i), 3432918353);
    h = (h << 13) | (h >>> 19);
  }
  return (h ^ (h >>> 16)) >>> 0;
};
export const mulberry32 = (seed: string | number) => {
  let a = hashSeed(seed);
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
};
/** Deterministic value in [0,1) for (seed, ...indices). */
export const rand = (seed: string | number, ...idx: number[]): number => {
  let h = hashSeed(seed);
  for (const i of idx) h = (Math.imul(h ^ i, 2246822519) >>> 0);
  h ^= h >>> 13; h = Math.imul(h, 3266489917) >>> 0; h ^= h >>> 16;
  return (h >>> 8) / 16777216;
};
/** Seeded int in [lo, hi]. */
export const randInt = (seed: string | number, lo: number, hi: number, ...idx: number[]): number =>
  lo + Math.floor(rand(seed, ...idx) * (hi - lo + 1));

// ---------- easing / motion tokens (kit-art s5) ----------
export const clamp01 = (t: number): number => Math.min(1, Math.max(0, t));
export const easeOutCubic = (t: number): number => 1 - Math.pow(1 - t, 3);
export const easeInOutCubic = (t: number): number =>
  t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
export const easeInOutSine = (t: number): number => -(Math.cos(Math.PI * clamp01(t)) - 1) / 2;
/** pop: easeOutBack, 6 frames, one small overshoot. */
export const popEase = (t: number): number => {
  const c1 = 1.70158, c3 = c1 + 1;
  const u = clamp01(t);
  return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2);
};
/** cubic-bezier(0.2,0,0,1) — the `move` token, solved by bisection. */
export const moveEase = (t: number): number => {
  if (t <= 0) return 0;
  if (t >= 1) return 1;
  let lo = 0, hi = 1;
  for (let k = 0; k < 24; k++) {
    const mid = (lo + hi) / 2;
    // x(u) with control points (0.2,0) and (1,1)
    const v = 1 - mid;
    const xu = 3 * mid * v * v * 0.2 + 3 * mid * mid * v * 1 + mid * mid * mid;
    if (xu < t) lo = mid; else hi = mid;
  }
  const u = (lo + hi) / 2, v = 1 - u;
  return 3 * u * v * v * 0 + 3 * u * u * v * 1 + u * u * u; // y with same controls
};
/** settle spring (damping 14, stiffness 180, mass 0.6), ~14 frames. */
export const settleSpring = (frame: number, start: number, fps: number): number =>
  spring({ frame: frame - start, fps, config: { damping: 14, stiffness: 180, mass: 0.6 } });

export const TOKEN = { pop: 6, move: 10, scene: 15, hold: 15 } as const;

// ---------- helpers ----------
/** progress 0->1 over [start, start+len), eased with fn. */
export const seg = (frame: number, start: number, len: number, fn = clamp01): number =>
  fn(clamp01((frame - start) / Math.max(1, len)));
/** loop-seam progress: 1 at the final frame, 0 before the last n frames. */
export const loopT = (frame: number, total: number, n = 24): number =>
  frame >= total - n ? easeInOutCubic((frame - (total - n)) / Math.max(1, n - 1)) : 0;
/** mix a final value back toward its frame-0 value across the loop seam. */
export const seamMix = (final: number, first: number, lp: number): number =>
  final + (first - final) * lp;
/** pick the final string or the frame-0 string across the loop seam. */
export const seamMixStr = (final: string, first: string, lp: number): string =>
  lp < 0.5 ? final : first;
/** World time for the loop seam: the frame number, rewound to 0 across the
 *  last n frames. Every periodic world value (rain phase, gait phase, drift)
 *  driven by this lands exactly on its frame-0 state at the final frame. */
export const seamT = (frame: number, total: number, n: number): number =>
  frame * (1 - loopT(frame, total, n));
/** counters update at most 10x/s: quantise to 3-frame steps. */
export const quantFrame = (frame: number): number => Math.floor(Math.max(0, frame) / 3) * 3;
export const fmtInt = (v: number): string => String(Math.round(v));
export const fmtFix = (v: number, d: number): string => Number(v.toFixed(d)).toFixed(d);
/** two whole numbers or one decimal — never raw floats (kit-art s0). */
export const fmtNum = (v: number): string =>
  Math.abs(v) >= 100 ? fmtInt(v) : fmtFix(v, Math.abs(v) >= 10 ? 0 : 1);

// ---------- fonts ----------
export const FONT = "'Poppins ExtraBold','Poppins',sans-serif";
let poppinsStarted = false;
export const ensurePoppins = (): void => {
  if (poppinsStarted) return;
  poppinsStarted = true;
  const { delayRender, continueRender, staticFile } = require("remotion");
  const handle = delayRender("Loading Poppins ExtraBold");
  const face = new FontFace(
    "Poppins ExtraBold",
    `url('${staticFile("fonts/Poppins-ExtraBold.ttf")}') format('truetype')`,
    { weight: "800" },
  );
  document.fonts.add(face);
  face.load().then(() => continueRender(handle)).catch(() => continueRender(handle));
};

// ---------- camera (kit-art s6) ----------
export type CamState = { cx: number; cy: number; zoom: number; rot: number };
export const CAM0: CamState = { cx: 540, cy: 960, zoom: 1, rot: 0 };
/**
 * Camera state at a frame. Drift is always on (zoom 1->1.04 + 6px sine pan);
 * `punches` are optional focus pushes: {at, tx, ty, zoom, len, back} in frames.
 * The last `n` frames seam-mix back to the frame-0 state (drift rewinds too).
 */
export const camAt = (
  frame: number, total: number, fps: number,
  punches: { at: number; tx: number; ty: number; zoom: number; len: number; back: number }[] = [],
): CamState => {
  const driftZoom = 1 + 0.04 * (frame / Math.max(1, total - 1));
  const driftX = Math.sin((2 * Math.PI * frame) / 240) * 6;
  const driftY = Math.cos((2 * Math.PI * frame) / 300) * 4;
  let cx = 540 + driftX, cy = 960 + driftY, zoom = driftZoom, rot = 0;
  // hook punch: frames 0-12 zoom 1.06 -> 1.00
  const hp = seg(frame, 0, 12, easeOutCubic);
  zoom = interpolate(hp, [0, 1], [1.06, 1]) * zoom;
  for (const p of punches) {
    if (frame < p.at) continue;
    if (frame < p.at + p.len) {
      const u = seg(frame, p.at, p.len, easeInOutSine);
      cx = cx + (p.tx - 540) * u; cy = cy + (p.ty - 960) * u;
      zoom = zoom * (1 + (p.zoom - 1) * u);
    } else if (frame < p.at + p.len + p.back) {
      const u = 1 - seg(frame, p.at + p.len, p.back, easeInOutSine);
      cx = cx + (p.tx - 540) * u; cy = cy + (p.ty - 960) * u;
      zoom = zoom * (1 + (p.zoom - 1) * u);
    }
  }
  const lp = loopT(frame, total, 24);
  const z0 = interpolate(seg(0, 0, 12), [0, 1], [1.06, 1]) * 1;
  zoom = seamMix(zoom, z0, lp);
  cx = seamMix(cx, 540, lp);
  cy = seamMix(cy, 960, lp);
  return { cx, cy, zoom, rot };
};
/** camera group transform: translate so (cx,cy) sits at the frame centre, zoomed. */
export const camTransform = (c: CamState): string =>
  `translate(${W / 2} ${H / 2}) scale(${c.zoom}) rotate(${c.rot}) translate(${-c.cx} ${-c.cy})`;
/** screen position of a world point under the camera (labels track objects). */
export const worldToScreen = (c: CamState, x: number, y: number): [number, number] => {
  const sx = W / 2 + (x - c.cx) * c.zoom;
  const sy = H / 2 + (y - c.cy) * c.zoom;
  return [sx, sy];
};

// ---------- texture (kit-art s8, CPU-safe) ----------
/** Grain tile: a 128x128 sigma-28 grey-noise PNG, base64 (no HTTP fetch:
 *  pattern <image> does not resolve staticFile at render time). */
const GRAIN_B64 =
  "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" +
  "AAAABJRU5ErkJggg==";

const GRAIN_HREF = `data:image/png;base64,${GRAIN_B64}`;
/** Grain: tiled pattern, seeded offset every 2 frames, opacity 0.06. */
export const Grain: React.FC<{ frame: number; seed?: string }> = ({ frame, seed = "grain" }) => {
  const gx = -rand(seed, 1, Math.floor(frame / 2)) * 512;
  const gy = -rand(seed, 2, Math.floor(frame / 2)) * 512;
  return (
    <rect x={0} y={0} width={W} height={H} fill="url(#lab-grain)" opacity={0.06}
      transform={`translate(${gx} ${gy})`} />
  );
};
/** Vignette: radial gradient overlay. */
export const Vignette: React.FC = () => (
  <rect x={0} y={0} width={W} height={H} fill="url(#lab-vignette)" />
);
/** Defs shared by every kit frame: grain pattern, vignette, halftone. */
export const KitDefs: React.FC = () => (
  <defs>
    <pattern id="lab-grain" width={512} height={512} patternUnits="userSpaceOnUse">
      <image href={GRAIN_HREF} x={0} y={0} width={512} height={512} />
    </pattern>
    <radialGradient id="lab-vignette" cx="0.5" cy="0.5" r="0.75">
      <stop offset="55%" stopColor="rgba(0,0,0,0)" />
      <stop offset="100%" stopColor="rgba(0,0,0,0.38)" />
    </radialGradient>
    <pattern id="lab-halftone" width={7} height={7} patternUnits="userSpaceOnUse">
      <circle cx={1.5} cy={1.5} r={1} fill="rgba(0,0,0,0.10)" />
    </pattern>
    <linearGradient id="lab-fgdim" x1="0" y1="1460" x2="0" y2="1920" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stopColor="rgba(6,10,18,0)" />
      <stop offset="100%" stopColor="rgba(6,10,18,0.45)" />
    </linearGradient>
    <linearGradient id="lab-fgdim-road" x1="0" y1="1460" x2="0" y2="1920" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stopColor="rgba(14,20,32,0)" />
      <stop offset="100%" stopColor="rgba(14,20,32,0.30)" />
    </linearGradient>
  </defs>
);

// ---------- text-rect probe (for check_render.py) ----------
/**
 * A composition rendered with props.probe=true paints ONLY the registered
 * text rects (black blocks on white). check_render.py extracts exact rects
 * from the still, so the zone and overlap checks see real text geometry
 * instead of guessing from pixels (kit-art s10 checks 3-5).
 */
export const TextRectProbe: React.FC<{ frame: number; rects: () => TextRect[]; only?: number }> = ({ frame, rects, only }) => {
  const all = rects();
  const rs = only === undefined ? all : all.length > only ? [all[only]] : [];
  // one solid colour per rect; `only` mode renders a single rect so overlaps
  // in the layout can never hide another rect's geometry from the checker.
  const colorOf = (i: number): string => {
    const idx = only === undefined ? i : only;
    const r = 30 + ((idx * 47) % 200);
    const g = 30 + ((idx * 89) % 200);
    const b = 30 + ((idx * 137) % 200);
    return `rgb(${r},${g},${b})`;
  };
  return (
  <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", left: 0, top: 0, background: "#FFFFFF" }}>
    <rect x={0} y={0} width={W} height={H} fill="#FFFFFF" />
    {/* frame readout: a black bar of width = frame index (diagnostic) */}
    <rect x={0} y={0} width={Math.min(W, frame)} height={6} fill="#000000" />
    {rs.map((r, i) => (
      <rect key={i} x={r.x} y={r.y} width={r.w} height={r.h} fill={colorOf(i)} />
    ))}
  </svg>
  );
};
/** Halftone overlay rect for large shapes. */
export const Halftone: React.FC<{ x: number; y: number; w: number; h: number }> = ({ x, y, w, h }) => (
  <rect x={x} y={y} width={w} height={h} fill="url(#lab-halftone)" />
);
/** Foreground dim gradient over y 1460-1920 (YouTube title legibility). */
export const FgDim: React.FC<{ light?: boolean }> = ({ light = false }) => (
  <rect x={0} y={1460} width={W} height={460} fill={light ? "url(#lab-fgdim-road)" : "url(#lab-fgdim)"} />
);

// ---------- glow without blur: 4 concentric shapes (kit-art s4) ----------
export const Glow: React.FC<{
  cx: number; cy: number; r: number; color: string; maxAlpha?: number;
}> = ({ cx, cy, r, color, maxAlpha = 0.2 }) => {
  const rings = [
    { k: 1.0, a: maxAlpha }, { k: 1.4, a: maxAlpha * 0.6 },
    { k: 1.9, a: maxAlpha * 0.35 }, { k: 2.6, a: maxAlpha * 0.2 },
  ];
  return (
    <g>
      {rings.map((g, i) => (
        <circle key={i} cx={cx} cy={cy} r={r * g.k} fill={rgba(color, 1)} opacity={g.a} />
      ))}
    </g>
  );
};

// ---------- text system (kit-art s7) ----------
/** SVG text stroke (thick, paintOrder stroke — no text-shadow). */
export const strokeProps = (fontSize: number, k = 0.14) => ({
  stroke: "rgba(6,10,18,0.9)",
  strokeWidth: fontSize * k,
  paintOrder: "stroke" as const,
  strokeLinejoin: "round" as const,
});

// ---------- text-rect registry (kit-art s7 collision rule) ----------
/** Every text element registers its rect here for the build's collision
 *  check (check_render.py). Rects are keyed by frame so out-of-order or
 *  repeated renders (Remotion renders frames in parallel tabs) can never
 *  leak a rect into the wrong frame's probe. */
export type TextRect = { id: string; x: number; y: number; w: number; h: number; frame: number };
const TEXT_RECTS_BY_FRAME: Map<number, TextRect[]> = new Map();
export const TEXT_RECTS: TextRect[] = []; // last frame's rects (debug only)
export const clearTextRects = (): void => {
  TEXT_RECTS.length = 0;
};
export const registerTextRect = (
  frame: number, id: string, x: number, y: number, w: number, h: number,
): void => {
  let arr = TEXT_RECTS_BY_FRAME.get(frame);
  if (!arr) {
    arr = [];
    TEXT_RECTS_BY_FRAME.set(frame, arr);
  }
  const prev = arr.find((r) => r.id === id);
  if (prev) {
    const x0 = Math.min(prev.x, x), y0 = Math.min(prev.y, y);
    const x1 = Math.max(prev.x + prev.w, x + w), y1 = Math.max(prev.y + prev.h, y + h);
    prev.x = x0; prev.y = y0; prev.w = x1 - x0; prev.h = y1 - y0;
    return;
  }
  arr.push({ id, x, y, w, h, frame });
};
/** All rects registered for one frame (in registration order). */
export const textRectsAt = (frame: number): TextRect[] =>
  TEXT_RECTS_BY_FRAME.get(frame) ?? [];
/** Width of a caps/ExtraBold string at a given size (Poppins ~0.66em average). */
export const textW = (s: string, size: number): number =>
  s.length * size * 0.66;

/** Series chip at x 72, y 150-196: vertical colour, caps, MODEL disclosure.
 * Frame 0 is the cover, so the chip is fully visible from frame 0 (no pop):
 * kit-art s1/s5 — "the world is already moving at frame 0". */
export const SeriesChip: React.FC<{ text: string; color: string; frame?: number }> = ({ text, color, frame = 0 }) => {
  const size = 32, padX = 20, padY = 9;
  const wid = text.length * size * 0.66 + 2 * padX + 10;
  registerTextRect(frame, "series", 72, 150, wid, size + 2 * padY);
  return (
    <g>
      <rect x={72} y={150} width={wid} height={size + 2 * padY} rx={10}
        fill={color} opacity={0.96} />
      <text x={72 + wid / 2} y={150 + padY + size * 0.82} textAnchor="middle"
        fontFamily={FONT} fontWeight={800} fontSize={size} fill={C.ink}
        letterSpacing={size * 0.06}>
        {text.toUpperCase()}
      </text>
    </g>
  );
};

export type HeadWord = { t: string; c?: string | null };
/** Pinned headline: white + option words coloured, on a dark plate (2 lines max). */
export const Headline: React.FC<{ rows: HeadWord[][]; plate?: number; frame?: number }> = ({ rows, plate = 0.55, frame = 0 }) => {
  const size = 88, pitch = 104;
  const top = 224;
  // plate sized to the widest line
  const widthOf = (r: HeadWord[]) => r.reduce((a, w) => a + w.t.length * size * 0.56, 0);
  const maxW = Math.max(...rows.map(widthOf), 200);
  const h = rows.length * pitch + 8;
  registerTextRect(frame, "headline", 540 - maxW / 2 - 36, top, maxW + 72, h);
  return (
    <g>
      <rect x={540 - maxW / 2 - 36} y={top} width={maxW + 72} height={h} rx={28}
        fill={`rgba(6,10,18,${plate})`} />
      {rows.map((row, i) => {
        const flat = row.map((w) => w.t).join("");
        const w = widthOf(row);
        let dx = 540 - w / 2;
        return (
          <text key={i} x={dx} y={top + 88 + i * pitch} fontFamily={FONT} fontWeight={800}
            fontSize={size} fill={C.text} {...strokeProps(size, 0.11)}>
            {row.map((word, j) => {
              const el = (
                <tspan key={j} fill={word.c ?? C.text}>{word.t}</tspan>
              );
              dx += word.t.length * size * 0.56;
              return el;
            })}
          </text>
        );
      })}
    </g>
  );
};

/** Chip docked at a fixed rect: [LABEL value] option fill, tabular value. */
export const Chip: React.FC<{
  x: number; y: number; color: string; label: string; value: string;
  at?: number; frame?: number; small?: boolean; extra?: string;
}> = ({ x, y, color, label, value, at = 0, frame = 0, small = false, extra }) => {
  const s = at === 0 ? 1 : seg(frame, at, TOKEN.pop, popEase);
  const lab = small ? 28 : 34;
  const num = small ? 36 : 46;
  const padY = small ? 7 : 9;
  const gap = 16;
  const labW = label.length * lab * 0.72 + 16;
  const numW = Math.max(num * 0.72 * Math.max(2, value.length), 44) + (extra ? extra.length * num * 0.6 + 10 : 0);
  const w = labW + gap + numW;
  const t = tones(color);
  // register the docked rect even when hidden: the registry describes the
  // layout (kit-art s7 collision rule), not the timing.
  registerTextRect(frame, label.toLowerCase() || "chip", x, y, w, lab + 2 * padY);
  if (s <= 0.01) return null;
  return (
    <g transform={`translate(${x} ${y}) scale(${Math.max(0.01, s)})`} opacity={clamp01(s * 2)}>
      <rect x={0} y={0} width={w} height={lab + 2 * padY} rx={14} fill={color} />
      <rect x={0} y={0} width={w} height={4} rx={2} fill={t.rim} opacity={0.7} />
      <text x={14} y={padY + lab * 0.8} fontFamily={FONT} fontWeight={800} fontSize={lab}
        fill={C.ink} letterSpacing={1.5}>{label.toUpperCase()}</text>
      <text x={14 + labW + gap} y={padY + num * 0.84} fontFamily={FONT} fontWeight={800} fontSize={num}
        fill={C.ink} style={{ fontVariantNumeric: "tabular-nums" }}>
        {value}{extra ? <tspan fontSize={num * 0.62}>{extra}</tspan> : null}
      </text>
    </g>
  );
};

/** Progress bar built into a chip's bottom edge (kit-art s7 / E1). */
export const ChipBar: React.FC<{ x: number; y: number; w: number; frac: number; color: string }> = ({ x, y, w, frac, color }) => {
  const f = clamp01(frac);
  return (
    <g>
      <rect x={x} y={y} width={w} height={8} rx={4} fill="rgba(6,10,18,0.45)" />
      <rect x={x} y={y} width={Math.max(6, w * f)} height={8} rx={4} fill={mix(color, "#FFFFFF", 0.3)} />
    </g>
  );
};

/** Speed badge "▶▶ ×N" (small print on a plate). */
export const SpeedBadge: React.FC<{ x: number; y: number; text: string; frame: number; at: number; goneAt?: number }> = ({ x, y, text, frame, at, goneAt }) => {
  const s = seg(frame, at, TOKEN.pop, popEase);
  const g = goneAt === undefined ? 1 : 1 - seg(frame, goneAt, TOKEN.move, moveEase);
  const w = text.length * 32 * 0.62 + 26;
  registerTextRect(frame, "speed", x, y, w, 44);
  if (s <= 0 || g <= 0) return null;
  return (
    <g opacity={Math.min(s, g)}>
      <rect x={x} y={y} width={w} height={44} rx={8} fill="rgba(21,30,46,0.92)" />
      <text x={x + 13} y={y + 33} fontFamily={FONT} fontWeight={800} fontSize={32} fill={C.muted}>{text}</text>
    </g>
  );
};

/** Small print: 32px minimum, muted; only in the verdict card or clock row. */
export const SmallPrint: React.FC<{
  x: number; y: number; text: string; color?: string; align?: "left" | "center"; opacity?: number; size?: number;
}> = ({ x, y, text, color = C.muted, align = "left", opacity = 1, size = 32 }) => (
  <text x={x} y={y} fontFamily={FONT} fontWeight={800} fontSize={size} fill={color}
    opacity={opacity} textAnchor={align === "center" ? "middle" : "start"}>{text}</text>
);

/** Verdict card: winner colour border, big number in #F0E442 (via node). */
export const VerdictCard: React.FC<{
  frame: number; at: number; total: number; color: string;
  line1: React.ReactNode; line2?: string; line3?: string;
}> = ({ frame, at, total, color, line1, line2, line3 }) => {
  const s = seg(frame, at, 14, popEase);
  const lp = loopT(frame, total, 24);
  const op = clamp01(s) * (1 - lp);
  registerTextRect(frame, "verdict", 60, 760, 960, 470);
  if (op <= 0.01) return null;
  return (
    <g opacity={op}>
      <rect x={60} y={760} width={960} height={470} rx={28} fill="rgba(10,15,26,0.96)" />
      <rect x={60} y={760} width={960} height={470} rx={28} fill="none" stroke={color} strokeWidth={5} />
      <g transform={`translate(${(1 - clamp01(s)) * 40} 0) scale(${0.92 + 0.08 * clamp01(s)})`} opacity={1}>
        <foreignObject x={60} y={780} width={960} height={410}>
          <div style={{
            fontFamily: FONT, fontWeight: 800, color: C.text, textAlign: "center",
            paddingLeft: 40, paddingRight: 40, paddingTop: 26,
          }}>
            <div style={{ fontSize: 60, lineHeight: 1.2, color: C.text }}>{line1}</div>
            {line2 ? <div style={{ fontSize: 40, lineHeight: 1.3, marginTop: 18 }}>{line2}</div> : null}
            {line3 ? <div style={{ fontSize: 32, color: C.muted, marginTop: 22, lineHeight: 1.35 }}>{line3}</div> : null}
          </div>
        </foreignObject>
      </g>
    </g>
  );
};

// ---------- burned captions (kit-art s7: spoken word on a yellow box) ----------
export type CapWord = { t: string; hi?: boolean };
export type CapEvent = { s: number; e: number; w: CapWord[] };
export const capAt = (evs: CapEvent[], t: number): CapEvent | null => {
  let cur: CapEvent | null = null;
  for (const ev of evs) if (ev.s <= t && t < ev.e) cur = ev;
  return cur;
};
/** Measure a caption line: Poppins ExtraBold is ~0.62em per char average. */
const capWidth = (ws: CapWord[]): number =>
  ws.reduce((a, w) => a + w.t.length * 80 * 0.62, 0) + Math.max(0, ws.length - 1) * 22;
/**
 * Captions: 2-3 words, 80 px, white with 10px dark stroke. The spoken word
 * sits on a #F0E442 rounded box with #0E1420 text (c3 karaoke style).
 */
export const Captions: React.FC<{ events: CapEvent[]; frame: number; fps: number }> = ({ events, frame, fps }) => {
  const ev = capAt(events, frame / fps);
  if (!ev) return null;
  const size = 80;
  const cy = 1352;
  const words = ev.w;
  const totalW = capWidth(words);
  let x = 540 - totalW / 2;
  registerTextRect(frame, "caption", x - 20, cy - size * 0.95, totalW + 40, size * 1.15);
  return (
    <g>
      {words.map((w, i) => {
        const ww = w.t.length * size * 0.62;
        const el = w.hi ? (
          <g key={i}>
            <rect x={x - 14} y={cy - size * 0.82} width={ww + 28} height={size * 1.06} rx={12} fill={C.hi} />
            <text x={x} y={cy} fontFamily={FONT} fontWeight={800} fontSize={size} fill={C.ink}>{w.t}</text>
          </g>
        ) : (
          <text key={i} x={x} y={cy} fontFamily={FONT} fontWeight={800} fontSize={size}
            fill={C.text} {...strokeProps(size, 0.13)}>{w.t}</text>
        );
        x += ww + 22;
        return el;
      })}
    </g>
  );
};

// ---------- clock row (kit-art s1: y 476-512, only when scripted) ----------
export const ClockRow: React.FC<{
  text: string; color?: string; dots?: { on: boolean }[]; frame?: number;
}> = ({ text, color = C.muted, dots = [], frame = 0 }) => {
  const w = text.length * 32 * 0.62 + (dots.length ? 40 + dots.length * 30 : 0);
  registerTextRect(frame, "clock", 72, 476, w, 40);
  return (
  <g>
    <text x={72} y={504} fontFamily={FONT} fontWeight={800} fontSize={32} fill={color} letterSpacing={1}>{text}</text>
    {dots.map((d, i) => (
      <circle key={i} cx={72 + text.length * 32 * 0.62 + 40 + i * 30} cy={494} r={8}
        fill={d.on ? C.hi : "transparent"} stroke={d.on ? C.hi : C.border} strokeWidth={2.5} />
    ))}
  </g>
  );
};

// ---------- Figure: the original bean person (kit-art s3) ----------
export type FigureProps = {
  x: number; groundY: number; H: number; facing?: number;
  outfit: string; skin?: string; accessory?: "hood" | "scarf" | "cap" | null;
  gait?: "walk" | "run" | "stand" | "cheer"; phase: number; wet?: number;
};
const SKINS = ["#F1C9A5", "#C68E63", "#8D5A3B"];
const RAIN_STROKE = "#AFC3E0";
/** Gait parameters (kit-art s3). */
const gaitOf = (g: FigureProps["gait"]) => {
  switch (g) {
    case "run": return { period: 20, stride: 0.62, lift: 0.17, armAmp: 38, armBend: 95, lean: 14, bobAmp: 0.04 };
    case "walk": return { period: 32, stride: 0.36, lift: 0.06, armAmp: 22, armBend: 12, lean: 3, bobAmp: 0.018 };
    default: return { period: 64, stride: 0.0, lift: 0.0, armAmp: 4, armBend: 8, lean: 0, bobAmp: 0.01 };
  }
};
/**
 * Original rounded "bean" person. groundY = FEET line (never the hip).
 * Legs are two-bone IK from hip to planted foot targets; feet never pass
 * below groundY. phase = frames into the gait.
 */
export const Figure: React.FC<FigureProps> = ({
  x, groundY, H, facing = 1, outfit, skin, accessory = null, gait = "walk", phase, wet = 0,
}) => {
  const g = gaitOf(gait);
  const ph = (2 * Math.PI * phase) / g.period;
  const t3 = tones(outfit);
  const sk = skin ?? SKINS[Math.floor(rand(x + ":" + Math.round(groundY), Math.round(H)) * SKINS.length)];
  const bob = -H * g.bobAmp * Math.abs(Math.cos(ph));
  const lean = (g.lean * Math.PI) / 180;
  const hipY = groundY - 0.46 * H + bob;
  const torsoH = 0.32 * H, torsoW = 0.25 * H;
  const thigh = 0.22 * H, shin = 0.22 * H;
  const upArm = 0.15 * H, foreArm = 0.14 * H;
  const headR = 0.13 * H;
  const airborne = gait === "run" && Math.sin(ph) > 0.55 && Math.sin(ph + Math.PI) > 0.55;
  // foot targets: legs pi apart
  const footA = {
    x: x + facing * (g.stride / 2) * H * Math.cos(ph) * (gait === "stand" ? 0 : 1),
    y: groundY - g.lift * H * Math.max(0, Math.sin(ph)),
  };
  const footB = {
    x: x + facing * (g.stride / 2) * H * Math.cos(ph + Math.PI) * (gait === "stand" ? 0 : 1),
    y: groundY - g.lift * H * Math.max(0, Math.sin(ph + Math.PI)),
  };
  const hip = { x: x + Math.sin(lean) * 0.04 * H, y: hipY };
  const shoulder = { x: hip.x + Math.sin(lean) * torsoH, y: hipY - torsoH };
  const headC = { x: shoulder.x + Math.sin(lean) * headR * 1.1, y: shoulder.y - headR * 1.15 };
  // two-bone IK: knee bends toward facing
  const ik = (foot: { x: number; y: number }) => {
    const dx = foot.x - hip.x, dy = foot.y - hip.y;
    const d = Math.min(Math.hypot(dx, dy), thigh + shin - 0.01 * H);
    const a = Math.atan2(dy, dx);
    const cosK = Math.min(1, Math.max(-1, (thigh * thigh + d * d - shin * shin) / (2 * thigh * d)));
    const k = Math.acos(cosK);
    const bend = facing > 0 ? -k : k;
    const knee = {
      x: hip.x + Math.cos(a + bend) * thigh,
      y: hip.y + Math.sin(a + bend) * thigh,
    };
    return { knee, foot: { x: hip.x + dx * (d / Math.max(0.01, Math.hypot(dx, dy))), y: hip.y + dy * (d / Math.max(0.01, Math.hypot(dx, dy))) } };
  };
  const legA = ik(footA), legB = ik(footB);
  // arms: swing from shoulder, back arm first
  const armAngle = (sign: number) => (g.armAmp * Math.PI / 180) * sign * Math.sin(ph + (sign > 0 ? 0 : Math.PI));
  const arm = (sign: number) => {
    const a0 = armAngle(sign) + (g.lean * Math.PI / 180) * 0.3;
    const elb = { x: shoulder.x + Math.sin(a0) * upArm, y: shoulder.y + Math.cos(a0) * upArm };
    const a1 = a0 + (g.armBend * Math.PI / 180) * (facing > 0 ? 1 : -1) * (sign > 0 ? 1 : -1);
    const hand = { x: elb.x + Math.sin(a1) * foreArm, y: elb.y + Math.cos(a1) * foreArm };
    return { elb, hand };
  };
  const armF = arm(1), armBk = arm(-1);
  const shadowRy = 0.035 * H * (airborne ? 0.7 : 1);
  const wetOutfit = (c: string) => mix(c, "#0B1020", 0.4 * clamp01(wet));
  const trouser = wetOutfit("#2C3A55");
  const skinC = wetOutfit(sk);
  return (
    <g>
      {/* ground shadow */}
      <ellipse cx={x} cy={groundY + 2} rx={0.26 * H} ry={shadowRy} fill="rgba(0,0,0,0.32)" />
      {/* back leg */}
      <path d={`M${hip.x},${hip.y} L${legB.knee.x},${legB.knee.y} L${legB.foot.x},${legB.foot.y}`}
        stroke={mix(trouser, "#0B1020", 0.25)} strokeWidth={0.085 * H} strokeLinecap="round" fill="none" />
      {/* back arm */}
      <path d={`M${shoulder.x},${shoulder.y} L${armBk.elb.x},${armBk.elb.y} L${armBk.hand.x},${armBk.hand.y}`}
        stroke={wetOutfit(t3.shade)} strokeWidth={0.075 * H} strokeLinecap="round" fill="none" />
      <circle cx={armBk.hand.x} cy={armBk.hand.y} r={0.04 * H} fill={mix(skinC, "#0B1020", 0.25)} />
      {/* front leg */}
      <path d={`M${hip.x},${hip.y} L${legA.knee.x},${legA.knee.y} L${legA.foot.x},${legA.foot.y}`}
        stroke={trouser} strokeWidth={0.085 * H} strokeLinecap="round" fill="none" />
      {/* shoes */}
      <ellipse cx={legB.foot.x + facing * 0.05 * H} cy={groundY - 0.025 * H} rx={0.11 * H} ry={0.05 * H} fill="#151A26" />
      <ellipse cx={legA.foot.x + facing * 0.05 * H} cy={groundY - 0.025 * H} rx={0.11 * H} ry={0.05 * H} fill="#151A26" />
      {/* torso: rounded rect, lean via rotate */}
      <g transform={`rotate(${(g.lean * 0.6).toFixed(2)} ${hip.x} ${hip.y})`}>
        <rect x={hip.x - torsoW / 2} y={hipY - torsoH - 0.02 * H} width={torsoW} height={torsoH + 0.02 * H}
          rx={0.11 * H} fill={wetOutfit(t3.lit)} />
        {/* shade half away from light (light top-left) */}
        <path d={`M${hip.x - torsoW / 2},${hipY - 0.02 * H} L${hip.x - torsoW / 2},${hipY - torsoH + 0.1 * H}
                  Q${hip.x - torsoW / 2},${hipY - torsoH - 0.02 * H} ${hip.x - torsoW / 2 + 0.11 * H},${hipY - torsoH - 0.02 * H}
                  L${hip.x - torsoW / 2 + 0.1 * H},${hipY - 0.02 * H} Z`}
          fill="rgba(6,10,18,0.28)" />
        {/* rim light on lit edge */}
        <path d={`M${hip.x + torsoW / 2 - 3},${hipY - torsoH + 0.06 * H} L${hip.x + torsoW / 2 - 3},${hipY - 0.1 * H}`}
          stroke={t3.rim} strokeWidth={3} opacity={0.8} strokeLinecap="round" />
        {accessory === "hood" ? (
          <path d={`M${hip.x - torsoW / 2 - 2},${hipY - torsoH + 0.05 * H} q${-0.06 * H},${-0.03 * H} ${-0.02 * H},${0.08 * H}`}
            stroke={t3.lit} strokeWidth={6} fill="none" strokeLinecap="round" opacity={0.9} />
        ) : null}
      </g>
      {/* front arm */}
      <path d={`M${shoulder.x},${shoulder.y} L${armF.elb.x},${armF.elb.y} L${armF.hand.x},${armF.hand.y}`}
        stroke={wetOutfit(t3.lit)} strokeWidth={0.075 * H} strokeLinecap="round" fill="none" />
      <circle cx={armF.hand.x} cy={armF.hand.y} r={0.04 * H} fill={skinC} />
      {/* head */}
      <circle cx={headC.x} cy={headC.y} r={headR} fill={skinC} />
      {/* hair cap: arc over top 45% */}
      <path d={`M${headC.x - headR},${headC.y - 0.12 * headR}
                a${headR},${headR} 0 0 1 ${2 * headR},0
                a${headR},${headR * 0.55} 0 0 1 ${-2 * headR},0 Z`}
        fill="#2A1E18" />
      {/* eye: dot toward facing */}
      <circle cx={headC.x + facing * 0.55 * headR} cy={headC.y - 0.05 * headR} r={0.014 * H} fill="#10141C" />
      {/* rim light on head */}
      <path d={`M${headC.x - headR * 0.7},${headC.y - headR * 0.72} A${headR} ${headR} 0 0 1 ${headC.x + headR * 0.4},${headC.y - headR}`}
        stroke={t3.rim} strokeWidth={3} fill="none" opacity={0.8} strokeLinecap="round" />
      {accessory === "scarf" ? (
        <path d={`M${headC.x - 0.1 * H},${headC.y + headR * 0.9}
                  q${-0.14 * H},${0.02 * H} ${-0.18 * H},${0.06 * H}`}
          stroke={t3.lit} strokeWidth={0.05 * H} fill="none" strokeLinecap="round" />
      ) : null}
    </g>
  );
};

// ---------- rain (E1): seeded streaks + splashes (kit-art s5, s9) ----------
export type RainDrop = { x0: number; speed: number; layer: number; off: number };
export const rainField = (seed: string, n = 260): RainDrop[] => {
  const rng = mulberry32(seed);
  return Array.from({ length: n }, () => ({
    x0: rng() * (W + 120) - 60,
    speed: 380 + rng() * 260, // px/s, 3 parallax speeds
    layer: Math.floor(rng() * 3),
    off: rng() * 4,
  }));
};
/** Rain streak positions at time t (s). Slant 4 degrees; wrap over the frame. */
export const rainAt = (drops: RainDrop[], t: number, yTop = -40, yBot = 1920) => {
  const out: { x: number; y: number; layer: number }[] = [];
  const span = yBot - yTop;
  for (const d of drops) {
    const y = yTop + ((d.off * span + d.speed * t) % span);
    out.push({ x: d.x0 + (y - yTop) * Math.tan((4 * Math.PI) / 180) * 0.35, y, layer: d.layer });
  }
  return out;
};
export const RainStreaks: React.FC<{ drops: RainDrop[]; t: number }> = ({ drops, t }) => {
  const pts = rainAt(drops, t);
  return (
    <g>
      {pts.map((p, i) => (
        <line key={i} x1={p.x} y1={p.y} x2={p.x + 1.5} y2={p.y - 22}
          stroke={RAIN_STROKE} strokeWidth={p.layer === 2 ? 3 : 2}
          opacity={p.layer === 0 ? 0.3 : p.layer === 1 ? 0.45 : 0.55} />
      ))}
    </g>
  );
};

// ---------- buildings (silhouettes with lit windows, kit-art s4) ----------
export type Building = { x: number; w: number; h: number; windows: { x: number; y: number; lit: boolean }[] };
export const buildings = (seed: string, n = 7, yGround = 880): Building[] => {
  const rng = mulberry32(seed);
  const out: Building[] = [];
  let x = -30;
  for (let i = 0; i < n; i++) {
    const w = 90 + rng() * 130;
    const h = 120 + rng() * 320;
    const windows: { x: number; y: number; lit: boolean }[] = [];
    const cols = Math.max(2, Math.floor(w / 34));
    const rows = Math.max(3, Math.floor(h / 52));
    for (let c = 0; c < cols; c++) {
      for (let r = 0; r < rows; r++) {
        windows.push({ x: 12 + c * (w - 24) / cols, y: 20 + r * (h - 40) / rows, lit: rng() < 0.18 });
      }
    }
    out.push({ x, w, h, windows });
    x += w + 14 + rng() * 26;
  }
  return out;
};
export const Skyline: React.FC<{ bs: Building[]; color?: string; winColor?: string; frame?: number }> = ({
  bs, color = "#111A2E", winColor = "#F6C46A", frame = 0,
}) => (
  <g>
    {bs.map((b, i) => (
      <g key={i}>
        <rect x={b.x} y={880 - b.h} width={b.w} height={b.h} fill={color} />
        {b.windows.map((wn, j) => wn.lit ? (
          <rect key={j} x={b.x + wn.x} y={880 - b.h + wn.y} width={9} height={14} fill={winColor} opacity={0.85} />
        ) : null)}
      </g>
    ))}
  </g>
);

// ---------- ground planes ----------
export const Ground: React.FC<{
  y: number; h: number; far?: string; rim?: string;
}> = ({ y, h, far = "#263650", rim = "#3C5274" }) => (
  <g>
    <rect x={-80} y={y} width={W + 160} height={h} fill={far} />
    <rect x={-80} y={y} width={W + 160} height={2} fill={rim} opacity={0.35} />
    <rect x={-80} y={y + 6} width={W + 160} height={4} fill="rgba(6,10,18,0.35)" />
  </g>
);

// ---------- linear streak "path draw" without @remotion/paths ----------
/** strokeDasharray trick: pass pathLength=1, dashoffset = 1-u. */
export const PathDraw: React.FC<{
  d: string; u: number; color: string; width?: number; dashed?: boolean; dash?: [number, number];
}> = ({ d, u, color, width = 6, dashed = false, dash = [18, 12] }) => {
  if (dashed) {
    return (
      <path d={d} stroke={color} strokeWidth={width} fill="none" strokeLinecap="round"
        strokeDasharray={`${dash[0]} ${dash[1]}`} />
    );
  }
  return (
    <path d={d} stroke={color} strokeWidth={width} fill="none" strokeLinecap="round"
      pathLength={1} strokeDasharray="1 1" strokeDashoffset={clamp01(1 - u)} />
  );
};
