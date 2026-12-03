// lab/kit.tsx — shared kit for the master Short style (lab/rnd/animation.md).
// 1080x1920 canvas, fixed safe zones (covers.md s3), seeded sim values passed
// in as props (frames are pure functions), Poppins ExtraBold everywhere.
// CPU-runner rules: no blur, no glow, no stacked text shadows — captions and
// the headline draw as SVG text with a thick stroke instead.
import React from "react";
import { Easing, interpolate } from "remotion";

// ---------- canvas + zones (covers.md s3) ----------
export const W = 1080;
export const H = 1920;
export const Z = {
  topUI: [0, 200],
  headline: [288, 520],
  scene: [560, 1240],
  caption: [1260, 1460],
  bottomUI: [1460, 1920],
  maxTextX: 888, // nothing readable right of this
  headX: [72, 1008],
  sceneX: [48, 1032],
  capX: [90, 900],
};

// ---------- palette (Okabe-Ito pair) ----------
export const C = {
  bg: "#0E1420",
  panel: "#151E2E",
  border: "#2A3850",
  text: "#F5F7FA",
  muted: "#8A97AD",
  optA: "#E69F00", // orange — the "obvious" answer
  optB: "#56B4E9", // sky blue
  danger: "#D55E00",
  good: "#009E73",
  hi: "#F0E442", // spoken caption word + verdict number
};
export const VERTICALS: Record<string, string> = {
  space: "#22D3EE",
  languages: "#A78BFA",
  science: "#F0E442",
  ideas: "#CC79A7",
  behaviour: "#009E73",
};

export const FONT = "'Poppins ExtraBold','Poppins',sans-serif";
// load once per bundle page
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

// ---------- seeded random (frames are pure functions; no Math.random) ----------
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
/** Deterministic pseudo-random of a (string|number, index) pair, stable per seed. */
export const rand = (seed: string | number, ...idx: number[]): number => {
  let h = hashSeed(seed);
  for (const i of idx) h = (Math.imul(h ^ i, 2246822519) >>> 0);
  h ^= h >>> 13; h = Math.imul(h, 3266489917) >>> 0; h ^= h >>> 16;
  return (h >>> 8) / 16777216;
};

// ---------- motion tokens (animation.md s1) ----------
export const easeOutCubic = (t: number): number => 1 - Math.pow(1 - t, 3);
export const easeInOutCubic = (t: number): number =>
  t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
/** cubic-bezier(0.2, 0, 0, 1) solved by bisection — the `move` token. */
export const moveEase = (t: number): number => {
  if (t <= 0) return 0;
  if (t >= 1) return 1;
  let lo = 0, hi = 1;
  const bez = (u: number): number => {
    const v = 1 - u;
    return 3 * u * v * v * 0.2 + u * u * u; // control points (0.2,0)-(1,1)
  };
  for (let k = 0; k < 24; k++) {
    const mid = (lo + hi) / 2;
    if (bez(mid) < t) lo = mid; else hi = mid;
  }
  const u = (lo + hi) / 2;
  const v = 1 - u;
  return 3 * u * v * v * 0 + u * u * u * 1; // y control points (0),(1)
};
/** pop: 6 frames, one small overshoot (easeOutBack). */
export const popEase = (t: number): number => {
  const c1 = 1.70158, c3 = c1 + 1;
  const u = Math.min(1, Math.max(0, t));
  return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2);
};

export const TOKEN = {
  pop: 6,     // frames
  move: 10,
  scene: 15,
  countMin: 18, countMax: 36,
  hold: 15,
} as const;

// ---------- helpers ----------
export const clamp01 = (t: number): number => Math.min(1, Math.max(0, t));
/** progress 0->1 over [start, start+len) frames, eased with fn. */
export const seg = (frame: number, start: number, len: number, fn = clamp01): number =>
  fn(clamp01((frame - start) / Math.max(1, len)));
/** loop-seam progress: 1 at the final frame, 0 until the last `n` frames. */
export const loopT = (frame: number, total: number, n = 24): number =>
  frame >= total - n ? easeInOutCubic((frame - (total - n)) / n) : 0;
/** mix a final value back toward its frame-0 value across the loop seam. */
export const seamMix = (final: number, first: number, lp: number): number =>
  final + (first - final) * lp;
/** counter display updates at most 10x/s: quantise to 3-frame steps. */
export const quantFrame = (frame: number): number => Math.floor(frame / 3) * 3;

// ---------- text on SVG with a heavy dark stroke (no text-shadow: GPU rule) ----------
export const strokeProps = (fontSize: number, stroke = 0.16) => ({
  stroke: "rgba(6,10,18,0.9)",
  strokeWidth: fontSize * stroke,
  paintOrder: "stroke" as const,
  strokeLinejoin: "round" as const,
});

// ---------- shared components ----------
export const SeriesChip: React.FC<{
  text: string; color: string; frame: number;
}> = ({ text, color, frame }) => {
  const s = seg(frame, 2, TOKEN.pop, popEase); // present from (almost) frame 0
  const size = 32;
  const padX = 20, padY = 10;
  const wid = text.length * size * 0.62 + 2 * padX + 12; // +6% tracking estimate
  return (
    <div style={{
      position: "absolute", left: 72, top: 150,
      transform: `scale(${s})`, transformOrigin: "left center",
      opacity: clamp01(s * 3),
      background: color, color: C.bg,
      fontFamily: FONT, fontWeight: 800, fontSize: size,
      letterSpacing: `${size * 0.06}px`, textTransform: "uppercase",
      padding: `${padY}px ${padX}px`, borderRadius: 10,
      width: wid, textAlign: "center", lineHeight: 1.0,
    }}>{text}</div>
  );
};

/** Pinned question headline: lines = [{t: "Closest to Earth:", c: null}, {t: "Venus", c: optA}...] */
export type HeadLine = { t: string; c?: string | null };
export const Headline: React.FC<{
  lines: HeadLine[]; frame: number; total: number;
}> = ({ lines, frame, total }) => {
  const lp = loopT(frame, total, 24);
  const size = 96;
  const y = 288 + (520 - 288) / 2;
  return (
    <svg width={W} height={240} viewBox={`0 0 ${W} 240}`}
      style={{ position: "absolute", top: y - 120, left: 0 }}>
      {lines.map((ln, i) => (
        <text key={i} x={W / 2} y={120 + (i - (lines.length - 1) / 2) * size * 1.1 + size * 0.35}
          textAnchor="middle" fontSize={size} fontFamily={FONT} fontWeight={800}
          fill={ln.c ?? C.text} {...strokeProps(size)}
          opacity={1 - lp * 0.0}>{ln.t}</text>
      ))}
    </svg>
  );
};

export const Panel: React.FC<{
  x: number; y: number; w: number; h: number; flash?: number; flashColor?: string;
  dim?: number; children?: React.ReactNode;
}> = ({ x, y, w, h, flash = 0, flashColor = C.danger, dim = 0, children }) => (
  <div style={{
    position: "absolute", left: x, top: y, width: w, height: h,
    background: C.panel, borderRadius: 24, overflow: "hidden",
    border: `${flash > 0.02 ? 6 : 2}px solid ${flash > 0.02 ? flashColor : C.border}`,
    opacity: 1 - dim,
    boxSizing: "border-box",
  }}>{children}</div>
);

/** option chip: UPPERCASE label + tabular counter, chip fill = option colour at 85%. */
export const OptionChip: React.FC<{
  x: number; y: number; color: string; label: string; value: string;
  frame: number; atFrame?: number; small?: boolean;
}> = ({ x, y, color, label, value, frame, atFrame = 0, small = false }) => {
  const s = seg(frame, atFrame, TOKEN.pop, popEase);
  const labSize = small ? 32 : 40;
  const numSize = small ? 40 : 48;
  return (
    <div style={{
      position: "absolute", left: x, top: y,
      display: "flex", alignItems: "center", gap: 14,
      background: color, opacity: 0.9 * clamp01(s * 3) + 0.1 * clamp01(s),
      color: C.bg, fontFamily: FONT, fontWeight: 800,
      borderRadius: 12, padding: small ? "8px 14px" : "12px 18px",
      transform: `scale(${Math.max(0.01, s)})`, transformOrigin: "left center",
    }}>
      <span style={{ fontSize: labSize, letterSpacing: 2, textTransform: "uppercase", lineHeight: 1 }}>{label}</span>
      <span style={{
        fontSize: numSize, lineHeight: 1, fontVariantNumeric: "tabular-nums",
        minWidth: numSize * 0.62 * Math.max(2, value.length), textAlign: "right",
      }}>{value}</span>
    </div>
  );
};

/** SpeedBadge "▶▶ ×N": small print, muted, panel top-left. */
export const SpeedBadge: React.FC<{
  x: number; y: number; text: string; frame: number; atFrame: number; total: number; goneAt?: number;
}> = ({ x, y, text, frame, atFrame, total, goneAt }) => {
  const s = seg(frame, atFrame, TOKEN.pop, popEase);
  const g = goneAt === undefined ? 1 : 1 - seg(frame, goneAt, TOKEN.move, moveEase);
  if (s <= 0 || g <= 0) return null;
  return (
    <div style={{
      position: "absolute", left: x, top: y, opacity: Math.min(s, g),
      fontFamily: FONT, fontWeight: 800, fontSize: 32, color: C.muted,
      background: "rgba(21,30,46,0.9)", padding: "6px 12px", borderRadius: 8,
      transform: `translateY(${-8 * (1 - s)}px)`,
    }}>{text}</div>
  );
};

/** MODEL tag — shown whenever a simulated number is on screen. */
export const ModelTag: React.FC<{ x: number; y: number }> = ({ x, y }) => (
  <div style={{
    position: "absolute", left: x, top: y, fontFamily: FONT, fontWeight: 800,
    fontSize: 32, color: C.muted, border: `2px solid ${C.border}`,
    padding: "4px 10px", borderRadius: 8, letterSpacing: 2,
  }}>MODEL</div>
);

/** small-print line (units, conditions, sources) — never below 32 px. */
export const SmallPrint: React.FC<{
  x: number; y: number; text: string; color?: string; align?: "left" | "center"; opacity?: number;
}> = ({ x, y, text, color = C.muted, align = "left", opacity = 1 }) => (
  <div style={{
    position: "absolute", left: x, top: y, right: align === "center" ? x : undefined,
    width: align === "center" ? W - 2 * x : undefined,
    fontFamily: FONT, fontWeight: 800, fontSize: 32, color,
    textAlign: align, opacity, lineHeight: 1.25,
  }}>{text}</div>
);

export const VerdictCard: React.FC<{
  frame: number; atFrame: number; total: number; color: string;
  line1: React.ReactNode; line2?: string;
}> = ({ frame, atFrame, total, color, line1, line2 }) => {
  const s = seg(frame, atFrame, TOKEN.pop, popEase);
  const lp = loopT(frame, total, 24);
  const op = clamp01(s) * (1 - lp);
  if (op <= 0.01) return null;
  return (
    <div style={{
      position: "absolute", left: 120, top: 790, width: 840,
      background: "rgba(21,30,46,0.94)", border: `3px solid ${color}`,
      borderRadius: 20, padding: "34px 40px", opacity: op,
      transform: `scale(${0.9 + 0.1 * clamp01(s)}) `, transformOrigin: "center center",
      textAlign: "center", fontFamily: FONT,
    }}>
      <div style={{ fontSize: 64, color: C.text, fontWeight: 800, lineHeight: 1.15 }}>{line1}</div>
      {line2 ? <div style={{ fontSize: 36, color: C.muted, fontWeight: 800, marginTop: 14 }}>{line2}</div> : null}
    </div>
  );
};

// ---------- burned captions (2-3 words, spoken word in #F0E442) ----------
export type CapWord = { t: string; hi?: boolean };
export type CapEvent = { s: number; e: number; w: CapWord[] };
/** caption event active at time t (seconds). */
export const capAt = (evs: CapEvent[], t: number): CapEvent | null => {
  let cur: CapEvent | null = null;
  for (const ev of evs) {
    if (ev.s <= t && t < ev.e) cur = ev;
  }
  return cur;
};
export const Captions: React.FC<{ events: CapEvent[]; frame: number; fps: number }> = ({
  events, frame, fps,
}) => {
  const ev = capAt(events, frame / fps);
  if (!ev) return null;
  const size = 78;
  const text = ev.w.map((w) => w.t).join(" ");
  const estWidth = text.length * size * 0.56;
  return (
    <svg width={W} height={220} viewBox={`0 0 ${W} 220}`}
      style={{ position: "absolute", top: 1280, left: 0 }}>
      <text x={W / 2} y={110} textAnchor="middle" fontSize={size} fontFamily={FONT}
        fontWeight={800} fill={C.text} {...strokeProps(size, 0.18)}>
        {ev.w.map((w, i) => (
          <tspan key={i} fill={w.hi ? C.hi : C.text}>
            {w.t}{i < ev.w.length - 1 ? " " : ""}
          </tspan>
        ))}
      </text>
      {estWidth > (Z.capX[1] - Z.capX[0]) ? null : null}
    </svg>
  );
};

// ---------- sim-clock row (small print above the scene) ----------
export const ClockRow: React.FC<{
  frame: number; text: string; dots?: { done: (f: number) => boolean }[]; color?: string;
}> = ({ frame, text, dots = [], color = C.muted }) => (
  <div style={{ position: "absolute", left: 72, top: 522, display: "flex", alignItems: "center", gap: 18 }}>
    <span style={{ fontFamily: FONT, fontWeight: 800, fontSize: 32, color, letterSpacing: 1 }}>{text}</span>
    {dots.map((d, i) => {
      const on = d.done(frame);
      return (
        <span key={i} style={{
          width: 14, height: 14, borderRadius: 7, display: "inline-block",
          background: on ? C.hi : "transparent",
          border: `2px solid ${on ? C.hi : C.border}`,
        }} />
      );
    })}
  </div>
);

// ---------- stick figure (scene D, animation.md s6) ----------
export type Pose = { lArm?: [number, number]; rArm?: [number, number]; lLeg?: [number, number]; rLeg?: [number, number]; lean?: number; bob?: number };
/** Simple original stick figure, H px tall, one accent prop colour. */
export const StickFigure: React.FC<{
  x: number; y: number; h: number; pose: Pose; color: string; opacity?: number;
}> = ({ x, y, h, pose, color, opacity = 1 }) => {
  const sw = Math.max(4, h * 0.035);
  const hd = h * 0.22;                 // head diameter
  const torso = h * 0.32;
  const arm = h * 0.13;
  const leg = h * 0.18;
  const neck = y - torso - hd * 0.5;
  const lean = (pose.lean ?? 0) * Math.PI / 180;
  const bob = pose.bob ?? 0;
  const hipX = x + Math.sin(lean) * torso * 0 + 0;
  const shoulder = { x: x + Math.sin(lean) * torso, y: y - torso + bob };
  const hip = { x: x, y: y + bob };
  const seg2 = (from: { x: number; y: number }, a: [number, number], len: number) => {
    const r1 = Math.PI / 180;
    const mx = from.x + Math.sin(a[0] * r1) * len;
    const my = from.y + Math.cos(a[0] * r1) * len;
    return { mx, my, ex: mx + Math.sin((a[0] + a[1]) * r1) * len, ey: my + Math.cos((a[0] + a[1]) * r1) * len };
  };
  const la = seg2(shoulder, pose.lArm ?? [-20, 40], arm);
  const ra = seg2(shoulder, pose.rArm ?? [20, -40], arm);
  const ll = seg2(hip, pose.lLeg ?? [10, 20], leg);
  const rl = seg2(hip, pose.rLeg ?? [-10, 20], leg);
  return (
    <g opacity={opacity} stroke={color} strokeWidth={sw} strokeLinecap="round" fill="none">
      <circle cx={shoulder.x} cy={neck - hd * 0.15} r={hd / 2} fill={color} />
      <line x1={shoulder.x} y1={shoulder.y} x2={hip.x} y2={hip.y} />
      <polyline points={`${shoulder.x},${shoulder.y} ${la.mx},${la.my} ${la.ex},${la.ey}`} />
      <polyline points={`${shoulder.x},${shoulder.y} ${ra.mx},${ra.my} ${ra.ex},${ra.ey}`} />
      <polyline points={`${hip.x},${hip.y} ${ll.mx},${ll.my} ${ll.ex},${ll.ey}`} />
      <polyline points={`${hip.x},${hip.y} ${rl.mx},${rl.my} ${rl.ex},${rl.ey}`} />
    </g>
  );
};

// ---------- dot-grid world (scene A helper) ----------
/** Cell layout for a panel: cols x rows grid of cellSize px, inset px margin. */
export const gridCells = (
  pw: number, ph: number, cols: number, rows: number, inset: number,
): { x: number; y: number; w: number; h: number }[] => {
  const cells = [];
  const cw = (pw - 2 * inset) / cols;
  const ch = (ph - 2 * inset) / rows;
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      cells.push({ x: inset + c * cw, y: inset + r * ch, w: cw, h: ch });
    }
  }
  return cells;
};
