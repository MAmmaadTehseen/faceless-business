// Planet.tsx: Short S1 "Which planet is closest to Earth?" (round 2 layout; lab/s_planet.py builds the props).
// Top to bottom: headline | race bars "AVERAGE DISTANCE FROM EARTH" + clock (they become the verdict) |
// captions | big orrery in Earth's rotating frame (Earth fixed at 6 o'clock, Sun above it).
// Every number and position comes from props (seeded Python sim); nothing here invents a value.
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { C, FONT, FPS, H, W, clamp01, easeOutBack, fmtInt, mix, numW, prog, quant, rgba, settle, textW } from "./kit/core";
import { CapEvent, FastIcon, HeadWord, Headline, Num, SeriesChip, T, useKitFont } from "./kit/text";
import { CamArrays, DustBand, FgDim, Glow, Grain, StarField, TopDim, Vignette, camFrom, camTransform, makeStars, toScreen } from "./kit/world";
import { Earth, OrbitRing, SpaceSky, Sun, Trail } from "./kit/space";

type Label = [number, number, number, number, string]; // x, y, w, visibility, text (screen space)
export type PlanetProps = {
  seed: string; frames: number; seconds: number; pre: number; seam: number; mode?: "video" | "thumb";
  sun: [number, number]; earth: [number, number]; S: number; rV: number; rM: number;
  rad: { Sun: number; Earth: number; Venus: number; Mercury: number };
  headline: { t: string; c?: string }[][];
  bars: { x: number; y: number; w: number; h: number; x0: number; x1: number; max: number };
  cap: { y: number; size: number; top: number; bottom: number; gap?: number; pad?: number };
  earthLabel: { x: number; y: number; w: number; h: number };
  ev: Record<string, number>;
  day: number[]; vx: number[]; vy: number[]; mx: number[]; my: number[];
  dv: number[]; dm: number[]; angV: number[]; angM: number[]; star: number[];
  avgV: number[]; avgM: number[]; nowV: number[]; nowM: number[];
  final: { V: number; M: number; closest: number };
  cam: CamArrays; labels: { V: Label[]; M: Label[] }; captions: CapEvent[]; thumbFrame: number;
  rings: { V: number; M: number };
  tags: Record<"V" | "M", { x: number; y: number; w: number; h: number; text: string; from: number; to: number }>;
  chart: { x0: number; x1: number; y0: number; y1: number; max: number; step: number; n: number; dV: number[]; dM: number[]; aV: number[]; aM: number[] };
};

/** Bottom-band strip (no text): each planet's true distance from Earth (thin) and its running average
 *  (thick) from day 0 to the current sim day; the x axis stretches as time runs. */
const DistStrip: React.FC<{ c: PlanetProps["chart"]; day: number; k: number }> = ({ c, day, k }) => {
  const n = Math.min(c.n, Math.floor(day / c.step) + 1);
  const xmax = Math.max(day, 180);
  const X = (j: number) => c.x0 + (c.x1 - c.x0) * (j * c.step) / xmax;
  const Y = (v: number) => c.y1 - (c.y1 - c.y0) * clamp01(v / c.max);
  const path = (arr: number[], j0 = 0, j1 = n) => {
    if (j1 - j0 < 2) return "";
    let d = `M${X(j0).toFixed(1)},${Y(arr[j0]).toFixed(1)}`;
    for (let j = j0 + 1; j < j1; j++) d += `L${X(j).toFixed(1)},${Y(arr[j]).toFixed(1)}`;
    return d;
  };
  return (
    <g opacity={k}>
      <rect x={c.x0 - 20} y={c.y0 - 16} width={c.x1 - c.x0 + 40} height={c.y1 - c.y0 + 30} rx={22} fill={rgba("#0A1124", 0.55)} stroke={rgba("#3A4E78", 0.5)} strokeWidth={2} />
      {[0.25, 0.5, 0.75].map((u) => <line key={u} x1={c.x0} x2={c.x1} y1={c.y1 - (c.y1 - c.y0) * u} y2={c.y1 - (c.y1 - c.y0) * u} stroke={rgba("#3A4E78", 0.45)} strokeWidth={2} strokeDasharray="6 10" />)}
      {/* ghost of the days still to come inside the current window (the sim is precomputed) */}
      <path d={path(c.dV, Math.max(0, n - 1), Math.min(c.n, Math.floor(xmax / c.step) + 1))} fill="none" stroke={rgba(C.A, 0.4)} strokeWidth={4} strokeDasharray="5 7" />
      <path d={path(c.dM, Math.max(0, n - 1), Math.min(c.n, Math.floor(xmax / c.step) + 1))} fill="none" stroke={rgba(C.B, 0.4)} strokeWidth={4} strokeDasharray="5 7" />
      <line x1={X(n - 1)} x2={X(n - 1)} y1={c.y0 - 6} y2={c.y1 + 6} stroke={rgba("#FFFFFF", 0.35)} strokeWidth={2} />
      <path d={path(c.dV)} fill="none" stroke={rgba(C.A, 0.6)} strokeWidth={3} strokeLinejoin="round" />
      <path d={path(c.dM)} fill="none" stroke={rgba(C.B, 0.6)} strokeWidth={3} strokeLinejoin="round" />
      <path d={path(c.aV)} fill="none" stroke={C.A} strokeWidth={8} strokeLinecap="round" strokeLinejoin="round" />
      <path d={path(c.aM)} fill="none" stroke={C.B} strokeWidth={8} strokeLinecap="round" strokeLinejoin="round" />
      {n >= 2 ? <circle cx={X(n - 1)} cy={Y(c.aV[n - 1])} r={9} fill={C.A} stroke={C.ink} strokeWidth={3} /> : null}
      {n >= 2 ? <circle cx={X(n - 1)} cy={Y(c.aM[n - 1])} r={9} fill={C.B} stroke={C.ink} strokeWidth={3} /> : null}
    </g>
  );
};

/** Verdict card over the headline plate: the two 8-year averages, huge (from props.final). */
const ResultCard: React.FC<{ V: number; M: number; k: number; bumpM: number; bumpV: number; showM: boolean; showV: boolean }> = ({ V, M, k, bumpM, bumpV, showM, showV }) => {
  const col = (cx: number, name: string, val: number, color: string, win: boolean, bump: number, show: boolean) => {
    const size = 124, txt = show ? String(val) : "?";
    const nw = show ? numW(txt, size) : textW("?", size), uw = textW("million km", 32);
    const sc = 1 + 0.08 * bump;
    return (
      <g opacity={win ? 1 : 0.62}>
        <rect x={cx - 214} y={234} width={428} height={222} rx={24} fill={win ? rgba(C.B, 0.2) : rgba(C.ink, 0.3)} stroke={win ? C.hi : rgba("#3A4E78", 0.9)} strokeWidth={win ? 6 : 3} />
        <rect x={cx - (textW(name, 36) + 32) / 2} y={244} width={textW(name, 36) + 32} height={48} rx={14} fill={color} />
        <T x={cx} y={281} size={36} fill={C.bg} anchor="middle">{name}</T>
        <g transform={`translate(${cx} 352) scale(${sc}) translate(${-cx} -352)`}>
          {show ? <Num x={cx - nw / 2} y={398} size={size} text={txt} fill={win ? C.hi : C.text} /> : <T x={cx} y={398} size={size} fill={win ? C.hi : C.text} anchor="middle">?</T>}
        </g>
        <T x={cx - uw / 2} y={444} size={32} fill={C.muted}>million km</T>
      </g>
    );
  };
  return (
    <g opacity={k}>
      <rect x={56} y={216} width={968} height={252} rx={28} fill={rgba(C.ink, 0.86)} />
      {col(300, "MERCURY", M, C.B, true, bumpM, showM)}
      {col(780, "VENUS", V, C.A, false, bumpV, showV)}
    </g>
  );
};

const STARS = makeStars("planet-stars", 2.4);
const LABEL_H = 44;
const colourOf = (c?: string) => (c === "A" ? C.A : c === "B" ? C.B : undefined);
const MERC = { lit: "#A9C3D6", mid: "#7F9CB4", deep: "#4E6478", crater: "#5F778B", rim: "#D4E4EF" };
const VEN = { lit: "#FFD682", mid: "#E8A31C", deep: "#A9660C", band: "#F4BC4E", band2: "#CF8A12" };

/** Terminator: night side away from the light at (lx, ly). */
const Terminator: React.FC<{ id: string; x: number; y: number; r: number; lx: number; ly: number }> = ({ id, x, y, r, lx, ly }) => {
  const d = Math.hypot(lx - x, ly - y) || 1;
  const ux = (lx - x) / d, uy = (ly - y) / d;
  return (
    <g>
      <defs>
        <linearGradient id={`term-${id}`} gradientUnits="userSpaceOnUse" x1={x + ux * r} y1={y + uy * r} x2={x - ux * r} y2={y - uy * r}>
          <stop offset="0.45" stopColor={C.night} stopOpacity={0} />
          <stop offset="0.62" stopColor={C.night} stopOpacity={0.5} />
          <stop offset="1" stopColor={C.night} stopOpacity={0.78} />
        </linearGradient>
      </defs>
      <circle cx={x} cy={y} r={r} fill={`url(#term-${id})`} />
    </g>
  );
};

/** Mercury: cool grey-blue rock with rimmed craters (flat shaded). */
const Mercury: React.FC<{ x: number; y: number; r: number; lx: number; ly: number; spin: number }> = ({ x, y, r, lx, ly, spin }) => {
  const craters: [number, number, number][] = [[-0.35, -0.3, 0.26], [0.32, 0.12, 0.2], [-0.05, 0.45, 0.17], [0.45, -0.42, 0.12],
    [-0.55, 0.25, 0.13], [0.05, -0.05, 0.1], [0.2, 0.62, 0.09], [-0.25, 0.05, 0.08]];
  return (
    <g>
      <Glow x={x} y={y} r={r * 1.25} color={C.B} k={0.75} />
      <defs>
        <clipPath id="mercclip"><circle cx={x} cy={y} r={r} /></clipPath>
        <radialGradient id="mercgrad" cx="38%" cy="35%" r="70%">
          <stop offset="0" stopColor={MERC.lit} /><stop offset="0.6" stopColor={MERC.mid} /><stop offset="1" stopColor={MERC.deep} />
        </radialGradient>
      </defs>
      <circle cx={x} cy={y} r={r} fill="url(#mercgrad)" />
      <g clipPath="url(#mercclip)">
        <g transform={`rotate(${spin} ${x} ${y})`}>
          {craters.map(([cx, cy, cr], k) => (
            <g key={k}>
              <circle cx={x + cx * r} cy={y + cy * r} r={cr * r} fill={MERC.crater} />
              <circle cx={x + cx * r - cr * r * 0.18} cy={y + cy * r - cr * r * 0.18} r={cr * r * 0.72} fill={mix(MERC.crater, MERC.deep, 0.35)} />
              <path d={`M${x + (cx - cr) * r},${y + cy * r} a${cr * r},${cr * r} 0 0 0 ${2 * cr * r},0`} fill="none" stroke={MERC.rim} strokeOpacity={0.55} strokeWidth={Math.max(1.5, r * 0.05)} />
            </g>
          ))}
        </g>
        <Terminator id="merc" x={x} y={y} r={r} lx={lx} ly={ly} />
      </g>
      <circle cx={x} cy={y} r={r} fill="none" stroke={rgba(C.B, 0.95)} strokeWidth={4} />
    </g>
  );
};

/** Venus: thick sulphur cloud deck in drifting bands. */
const Venus: React.FC<{ x: number; y: number; r: number; lx: number; ly: number; drift: number }> = ({ x, y, r, lx, ly, drift }) => {
  const bands = [-0.62, -0.3, 0.02, 0.34, 0.64];
  return (
    <g>
      <Glow x={x} y={y} r={r * 1.25} color={C.A} k={0.75} />
      <defs>
        <clipPath id="venclip"><circle cx={x} cy={y} r={r} /></clipPath>
        <radialGradient id="vengrad" cx="38%" cy="35%" r="70%">
          <stop offset="0" stopColor={VEN.lit} /><stop offset="0.55" stopColor={VEN.mid} /><stop offset="1" stopColor={VEN.deep} />
        </radialGradient>
      </defs>
      <circle cx={x} cy={y} r={r} fill="url(#vengrad)" />
      <g clipPath="url(#venclip)" transform={`rotate(-18 ${x} ${y})`}>
        {bands.map((b, k) => {
          const yy = y + b * r, w = r * (0.16 + 0.05 * (k % 2));
          const sh = ((drift * (k % 2 ? 1 : -0.7)) % 1) * r;
          return (
            <path key={k} d={`M${x - 1.6 * r + sh},${yy} q${0.4 * r},${-0.22 * r} ${0.8 * r},0 t${0.8 * r},0 t${0.8 * r},0 t${0.8 * r},0`}
              fill="none" stroke={k % 2 ? VEN.band2 : VEN.band} strokeOpacity={0.75} strokeWidth={w} strokeLinecap="round" />
          );
        })}
        <Terminator id="ven" x={x} y={y} r={r} lx={lx} ly={ly} />
      </g>
      <circle cx={x} cy={y} r={r} fill="none" stroke={rgba(C.A, 0.95)} strokeWidth={4} />
    </g>
  );
};

/** Whirl streak: a fading arc behind a planet along its orbit (fast-forward only). */
const Whirl: React.FC<{ cx: number; cy: number; R: number; ang: number; d: number; r: number; color: string; k: number }> = ({ cx, cy, R, ang, d, r, color, k }) => {
  if (k <= 0 || Math.abs(d) < 1e-3) return null;
  const L = Math.min(Math.abs(d) * 1.3, Math.PI * 2 * 0.94) * Math.sign(d);
  const n = 8;
  return (
    <g>
      {Array.from({ length: n }, (_, j) => {
        const a0 = ang - L * (j + 1) / n, a1 = ang - L * j / n;
        const p0 = [cx + R * Math.cos(a0), cy + R * Math.sin(a0)], p1 = [cx + R * Math.cos(a1), cy + R * Math.sin(a1)];
        const large = Math.abs(a1 - a0) > Math.PI ? 1 : 0, sweep = L > 0 ? 1 : 0;
        return (
          <path key={j} d={`M${p0[0]},${p0[1]} A${R},${R} 0 ${large} ${sweep} ${p1[0]},${p1[1]}`} fill="none"
            stroke={color} strokeOpacity={k * 0.85 * (1 - j / n)} strokeWidth={2 * r * (1 - 0.6 * j / n)} strokeLinecap="round" />
        );
      })}
    </g>
  );
};

/** Captions with a clear gap (>= 14 px) round the yellow box: words sit gap px apart, the box pads pad px. */
const Caps: React.FC<{ events: CapEvent[]; frame: number; y: number; size: number; gap: number; pad: number; cx: number }> = ({ events, frame, y, size, gap, pad, cx }) => {
  const t = frame / FPS;
  const ev = events.find((e) => t >= e.s && t < e.e);
  if (!ev) return null;
  const ws = ev.w.map((w) => textW(w.t, size));
  const total = ws.reduce((a, b) => a + b, 0) + gap * (ev.w.length - 1);
  const xs: number[] = [];
  let acc = cx - total / 2;
  ws.forEach((w) => { xs.push(acc); acc += w + gap; });
  let k = 0;
  ev.w.forEach((w, i) => { if (t >= w.s - 0.02) k = i; });
  const startF = Math.round(ev.w[k].s * FPS);
  const enter = easeOutBack(prog(frame, Math.round(ev.s * FPS), 6));
  const sc = 0.92 + 0.08 * enter;
  const pop = 1 + 0.05 * Math.sin(Math.PI * prog(frame, startF - 1, 5));
  const bx = xs[k], bw = ws[k], by = y - size * 0.78, bh = size * 1.1;
  return (
    <g transform={`translate(${cx} ${y}) scale(${sc}) translate(${-cx} ${-y})`}>
      <g transform={`translate(${bx + bw / 2} ${by + bh / 2}) scale(${pop}) translate(${-(bx + bw / 2)} ${-(by + bh / 2)})`}>
        <rect x={bx - pad} y={by} width={bw + 2 * pad} height={bh} rx={12} fill={C.hi} />
      </g>
      {ev.w.map((w, i) => (
        <text key={i} x={xs[i]} y={y} fontFamily={FONT} fontSize={size} fontWeight={800} fill={i === k ? C.bg : C.text}
          stroke={i === k ? undefined : C.ink} strokeWidth={i === k ? undefined : 9} strokeLinejoin="round" paintOrder="stroke">{w.t}</text>
      ))}
    </g>
  );
};

/** Two-row headline; option words sit on chips in their option colour (dark text), so the answer
 *  colours read in the feed thumbnail. Plate spans y 216-464 (headline text rect x 72-1008). */
const ChipHeadline: React.FC<{ rows: HeadWord[][]; size: number }> = ({ rows, size }) => {
  const pitch = 108, chipPad = 24, gapW = 20;
  const wOf = (w: HeadWord) => textW(w.t, size) + (w.c ? 2 * chipPad : 0);
  const widths = rows.map((r) => r.reduce((a, w, k) => a + wOf(w) + (k ? gapW : 0), 0));
  const maxW = Math.max(...widths);
  const top = 240;
  return (
    <g>
      <rect x={540 - maxW / 2 - 30} y={216} width={maxW + 60} height={248} rx={28} fill={rgba(C.ink, 0.66)} />
      {rows.map((r, ri) => {
        let x = 540 - widths[ri] / 2;
        const y = top + ri * pitch + size * 0.9;
        return r.map((w, k) => {
          const ww = wOf(w);
          const el = w.c ? (
            <g key={`${ri}-${k}`}>
              <rect x={x} y={y - size * 0.92} width={ww} height={size * 1.22} rx={20} fill={w.c} />
              <rect x={x + 10} y={y - size * 0.92 + 4} width={ww - 20} height={4} rx={2} fill={rgba("#FFFFFF", 0.45)} />
              <text x={x + chipPad} y={y} fontFamily={FONT} fontSize={size} fontWeight={800} fill={C.bg}>{w.t}</text>
            </g>
          ) : (
            <text key={`${ri}-${k}`} x={x} y={y} fontFamily={FONT} fontSize={size} fontWeight={800} fill={C.text}
              stroke={C.ink} strokeWidth={10} strokeLinejoin="round" paintOrder="stroke">{w.t}</text>
          );
          x += ww + gapW;
          return el;
        });
      })}
    </g>
  );
};

export const Planet: React.FC<PlanetProps> = (p) => {
  useKitFont();
  const frame = useCurrentFrame();
  const thumb = p.mode === "thumb";
  const i = frame + p.pre;
  const qi = quant(frame) + p.pre;
  const ev = p.ev;
  const cam = camFrom(p.cam, frame);
  const [sx, sy] = p.sun;
  const [ex, ey] = p.earth;
  const f = Math.min(frame, p.frames - 1);

  // phases
  const ffK = frame >= ev.ff - 3 && frame <= ev.ffEnd + 6
    ? Math.min(clamp01((frame - ev.ff + 3) / 6), clamp01((ev.ffEnd + 6 - frame) / 8)) : 0;
  const outK = 1 - clamp01((frame - ev.seam) / (p.seam - 4));             // verdict layers fade over the seam
  const win = thumb ? 0 : frame >= ev.verdict ? settle(frame, ev.verdict + 3) * outK : 0;
  const winOn = frame >= ev.verdict && frame < p.frames;
  const crossFlash = frame >= ev.cross && frame < ev.cross + 12 ? 1 - (frame - ev.cross) / 12 : 0;
  const goFlash = frame >= ev.go && frame < ev.go + 10 ? 1 - (frame - ev.go) / 10 : 0;
  const mostPulse = frame >= ev.most && frame < ev.most + 14 ? Math.sin(Math.PI * (frame - ev.most) / 14) : 0;
  const loopPulse = !thumb && frame >= ev.loop && frame < ev.seam ? clamp01((frame - ev.loop) / 6) * outK : 0;

  // ---------------------------------------------------------------- world (inside the camera)
  const venus = [p.vx[i], p.vy[i]], merc = [p.mx[i], p.my[i]];
  const distLine = (x: number, y: number, r: number, color: string, a: number, key: string) => {
    const d = Math.hypot(x - ex, y - ey) || 1;
    if (d < p.rad.Earth + r + 16) return null;
    const ux = (x - ex) / d, uy = (y - ey) / d;
    const a0 = [ex + ux * (p.rad.Earth + 8), ey + uy * (p.rad.Earth + 8)], a1 = [x - ux * (r + 8), y - uy * (r + 8)];
    return (
      <g key={key} opacity={a}>
        <line x1={a0[0]} y1={a0[1]} x2={a1[0]} y2={a1[1]} stroke={rgba(color, 0.18)} strokeWidth={18} strokeLinecap="round" />
        <line x1={a0[0]} y1={a0[1]} x2={a1[0]} y2={a1[1]} stroke={color} strokeWidth={5} strokeDasharray="14 12" strokeDashoffset={-frame * 2} strokeLinecap="round" />
      </g>
    );
  };
  const trail = (xs: number[], ys: number[]) =>
    Array.from({ length: 6 }, (_, k) => [xs[Math.max(0, i - 2 * (k + 1))], ys[Math.max(0, i - 2 * (k + 1))]] as [number, number]);
  const pa = (1 - 0.55 * ffK) * (1 - clamp01(win));
  const vDim = 1 - 0.55 * clamp01(win);
  const marsR = 1.524 * p.S;
  const MONTHS = 365.25 / 29.53;   // star turns once per year; the Moon's phase angle 12.4x as fast
  const moonA = (k: number) => Math.PI / 2 + MONTHS * (p.star[k] - p.star[p.pre]);
  const moonR = p.rad.Earth + 26;
  const moon = [ex + moonR * Math.cos(moonA(i)), ey + moonR * Math.sin(moonA(i))];
  const moonBlur = clamp01((Math.abs(moonA(i) - moonA(Math.max(0, i - 1))) - 0.35) / 0.6);
  const burst = (x: number, y: number, r: number, at: number, color: string) => {
    if (thumb || frame < at || frame > at + 40) return null;
    return (
      <g>
        {[0, 8, 16].map((o) => {
          const u = clamp01((frame - at - o) / 24);
          if (u <= 0 || u >= 1) return null;
          return <circle key={o} cx={x} cy={y} r={r + 10 + 150 * Math.pow(u, 0.7)} fill="none" stroke={color} strokeOpacity={0.9 * (1 - u)} strokeWidth={10 * (1 - u) + 2} />;
        })}
      </g>
    );
  };

  const world = (
    <g transform={camTransform(cam)}>
      <SpaceSky w={W} h={H} />
      <DustBand ox={sx} oy={sy} rot={p.star[i]} seed="planet-dust" />
      <StarField stars={STARS} frame={frame} ox={sx} oy={sy} rot={p.star[i]} />
      <Glow x={120} y={1780} r={330} color="#6B4BC7" k={0.7} />
      <Glow x={1000} y={1700} r={300} color="#2B7CC0" k={0.6} />
      <Glow x={560} y={1900} r={260} color="#3FA7D6" k={0.35} />
      {/* Mars' orbit (art only): frames the foreground */}
      <OrbitRing x={sx} y={sy} r={marsR} color="#B5523B" dash={10} offset={-p.star[i] * marsR * 0.47} width={4} opacity={0.5} />
      <OrbitRing x={sx} y={sy} r={marsR + 26} color="#B5523B" dash={4} width={2} opacity={0.18} />
      <OrbitRing x={sx} y={sy} r={p.S} color="#4A78B8" dash={18} offset={-p.star[i] * p.S} width={4} opacity={0.7} />
      <OrbitRing x={sx} y={sy} r={p.rV} color={ffK > 0 ? C.A : "#6A7DA8"} dash={20} width={4 + 6 * ffK} opacity={0.7 + 0.3 * ffK} />
      <OrbitRing x={sx} y={sy} r={p.rM} color={ffK > 0 ? C.B : "#6A7DA8"} dash={14} width={4 + 6 * ffK} opacity={0.7 + 0.3 * ffK} />
      {goFlash > 0 ? <circle cx={sx} cy={sy} r={p.S} fill="none" stroke={rgba("#FFFFFF", 0.5 * goFlash)} strokeWidth={10} /> : null}
      <Sun x={sx} y={sy} r={p.rad.Sun} frame={frame} />
      {distLine(merc[0], merc[1], p.rad.Mercury, C.B, pa * (1 - 0.6 * ffK), "lm")}
      {distLine(venus[0], venus[1], p.rad.Venus, C.A, pa * (1 - 0.6 * ffK), "lv")}
      <Whirl cx={sx} cy={sy} R={p.rV} ang={p.angV[i]} d={p.dv[i]} r={p.rad.Venus * 0.8} color={C.A} k={ffK} />
      <Whirl cx={sx} cy={sy} R={p.rM} ang={p.angM[i]} d={p.dm[i]} r={p.rad.Mercury * 0.8} color={C.B} k={ffK} />
      <g opacity={1 - ffK}>
        <Trail pts={trail(p.mx, p.my)} r={p.rad.Mercury} color={C.B} />
        <Trail pts={trail(p.vx, p.vy)} r={p.rad.Venus} color={C.A} />
      </g>
      <Earth x={ex} y={ey} r={p.rad.Earth} lx={sx} ly={sy} frame={frame} />
      {win > 0 ? (
        <g opacity={clamp01(win)}>
          <circle cx={ex} cy={ey} r={p.rings.V} fill="none" stroke={rgba(C.A, 0.8)} strokeWidth={5} strokeDasharray="18 12" />
          <circle cx={ex} cy={ey} r={(p.rings.V + p.rings.M) / 2} fill="none" stroke={rgba(C.B, 0.12)} strokeWidth={p.rings.V - p.rings.M} />
          <circle cx={ex} cy={ey} r={p.rings.M} fill="none" stroke={rgba(C.B, 0.3)} strokeWidth={26} />
          <circle cx={ex} cy={ey} r={p.rings.M} fill="none" stroke={C.B} strokeWidth={9} />
          <circle cx={ex} cy={ey} r={p.rings.M} fill="none" stroke={C.hi} strokeWidth={3} />
        </g>
      ) : null}
      <Mercury x={merc[0]} y={merc[1]} r={p.rad.Mercury} lx={sx} ly={sy} spin={f * 0.4} />
      <g opacity={vDim} transform={mostPulse > 0 ? `translate(${venus[0]} ${venus[1]}) scale(${1 + 0.18 * mostPulse}) translate(${-venus[0]} ${-venus[1]})` : undefined}>
        <Venus x={venus[0]} y={venus[1]} r={p.rad.Venus} lx={sx} ly={sy} drift={f / 240} />
      </g>
      {win > 0 ? <circle cx={merc[0]} cy={merc[1]} r={p.rad.Mercury + 12} fill="none" stroke={C.hi} strokeWidth={6} opacity={clamp01(win)} /> : null}
      {loopPulse > 0 ? <circle cx={venus[0]} cy={venus[1]} r={p.rad.Venus + 12} fill="none" stroke={C.A} strokeWidth={5} opacity={loopPulse} /> : null}
      {burst(merc[0], merc[1], p.rad.Mercury, ev.verdict + 3, C.hi)}
      {burst(merc[0], merc[1], p.rad.Mercury, ev.cross, C.B)}
      {/* the Moon (art): one synodic month per 29.5 sim days, full at day 0 so it never meets Venus' label */}
      <circle cx={ex} cy={ey} r={moonR} fill="none" stroke={rgba("#C9D6FF", 0.22 + 0.4 * moonBlur)} strokeWidth={2 + 10 * moonBlur} strokeDasharray={moonBlur > 0.5 ? undefined : "6 8"} />
      {moonBlur < 0.9 ? (
        <g opacity={1 - moonBlur}>
          <Glow x={moon[0]} y={moon[1]} r={15} color="#C9D6FF" k={0.5} />
          <circle cx={moon[0]} cy={moon[1]} r={14} fill="#D9DEE8" />
          <circle cx={moon[0] - 4} cy={moon[1] - 3} r={4} fill="#AEB6C6" />
          <circle cx={moon[0] + 5} cy={moon[1] + 4} r={3} fill="#AEB6C6" />
          <circle cx={moon[0]} cy={moon[1]} r={14} fill={`url(#term-moon)`} />
          <defs>
            <linearGradient id="term-moon" gradientUnits="userSpaceOnUse" x1={moon[0]} y1={moon[1] - 14} x2={moon[0]} y2={moon[1] + 14}>
              <stop offset="0.5" stopColor={C.night} stopOpacity={0} /><stop offset="1" stopColor={C.night} stopOpacity={0.6} />
            </linearGradient>
          </defs>
        </g>
      ) : null}
    </g>
  );

  // ---------------------------------------------------------------- bars block (becomes the verdict)
  const b = p.bars;
  const top = b.y + 6, bottom = b.y + b.h - 4;
  const rowY = { V: top + 84, M: top + 142 };
  const px = (v: number) => b.x0 + (b.x1 - b.x0) * clamp01(v / b.max);
  const vVal = p.avgV[qi], mVal = p.avgM[qi];
  const finalNow = frame > ev.ffEnd && frame < ev.seam;
  const shownV = finalNow ? p.final.V : Math.round(vVal);
  const shownM = finalNow ? p.final.M : Math.round(mVal);
  const numPop = (at: number) => (frame >= at && frame < at + 10 ? Math.sin(Math.PI * (frame - at) / 10) : 0);
  const mLead = frame >= ev.cross && frame < ev.seam;
  const years = frame >= ev.ff && frame < ev.seam;
  const yearsN = Math.round(p.day[p.pre + ev.ffEnd + 1] / 365.25);
  const clockLabel = years ? "YEAR" : "DAY";
  const clockNum = years ? String(Math.min(yearsN, Math.max(1, Math.ceil(p.day[i] / 365.25 - 1e-6)))) : fmtInt(p.day[qi]);
  const rewinding = frame >= ev.seam;
  const ffOn = frame >= ev.ff && frame <= ev.ffEnd;
  const clockNumW = numW("0000", 36);
  const clockRight = b.x + b.w - 20;
  const iconX = clockRight - 36;
  const numX = iconX - 12 - clockNumW;
  const note = "Model: circular orbits, 8 years";
  const noteA = thumb ? 0 : clamp01((frame - ev.verdict - 10) / 8) * outK;
  const passK = thumb ? 0 : clamp01((frame - ev.loop - 2) / 6);

  const barRow = (key: "V" | "M") => {
    const isV = key === "V";
    const color = isV ? C.A : C.B;
    const val = isV ? vVal : mVal;
    const cy = rowY[key];
    const end = px(finalNow ? (isV ? p.final.V : p.final.M) : val);
    const dimRow = isV ? 1 - 0.5 * clamp01(win) : 1;
    const hl = !isV ? clamp01(win) : 0;
    const pop = isV ? numPop(ev.sayV) : Math.max(numPop(ev.sayM), numPop(ev.verdict + 3));
    // the result stays hidden from the fast-forward until Michael says it
    const secret = !thumb && frame >= ev.ff && frame < (isV ? ev.sayV : ev.sayM);
    const shown = secret ? "?" : String(isV ? shownV : shownM);
    const numSize = 48;
    const nx = end + 16;
    const flashW = crossFlash + (isV ? 0 : numPop(ev.verdict + 3));
    return (
      <g key={key} opacity={dimRow}>
        {hl > 0 ? (
          <rect x={b.x + 8} y={cy - 27} width={b.w - 16} height={52} rx={16} fill={rgba(C.B, 0.22 * hl)} stroke={rgba(C.hi, hl)} strokeWidth={4} />
        ) : null}
        <rect x={b.x + 14} y={cy - 23} width={textW(isV ? "VENUS" : "MERCURY", 36) + 22} height={46} rx={12} fill={color} />
        <T x={b.x + 25} y={cy + 13} size={36} fill={C.bg}>{isV ? "VENUS" : "MERCURY"}</T>
        <rect x={b.x0} y={cy - 15} width={b.x1 - b.x0} height={30} rx={15} fill="#16203A" />
        <rect x={b.x0} y={cy - 15} width={Math.max(30, end - b.x0)} height={30} rx={15} fill={color} />
        <rect x={b.x0 + 8} y={cy - 11} width={Math.max(0, end - b.x0 - 16)} height={5} rx={2.5} fill={rgba("#FFFFFF", 0.35)} />
        {flashW > 0 ? <rect x={b.x0} y={cy - 15} width={Math.max(30, end - b.x0)} height={30} rx={15} fill={rgba("#FFFFFF", 0.7 * Math.min(1, flashW))} /> : null}
        {secret ? <T x={nx} y={cy + 17} size={numSize} fill={C.text}>?</T> : <Num x={nx} y={cy + 17} size={numSize} text={shown} fill={hl > 0.5 || (mLead && !isV && crossFlash > 0) ? C.hi : C.text} bump={pop} />}
        <T x={nx + (secret ? textW("?", numSize) : numW(shown, numSize)) + 10} y={cy + 13} size={32} fill={C.muted}>million km</T>
      </g>
    );
  };

  const headRows: HeadWord[][] = p.headline.map((r) => r.map((w) => ({ t: w.t, c: colourOf(w.c) })));
  const cap = p.cap;
  const labels = (["M", "V"] as const).map((k) => {
    const [lx, ly, lw, vis, text] = p.labels[k][Math.min(f, p.labels[k].length - 1)];
    if (vis < 0.05) return null;
    const color = k === "V" ? C.A : C.B;
    const sp = text.indexOf(" ");
    const name = sp > 0 ? text.slice(0, sp) : text, rest = sp > 0 ? text.slice(sp) : "";
    return (
      <g key={k} opacity={vis * (k === "V" ? vDim : 1)}>
        <rect x={lx} y={ly} width={lw} height={LABEL_H} rx={12} fill={color} stroke={rgba(C.ink, 0.8)} strokeWidth={3} />
        <T x={lx + 14} y={ly + 33} size={32} fill={C.bg}>{name}</T>
        {rest ? <T x={lx + 14 + textW(name, 32)} y={ly + 33} size={32} fill={C.text}>{rest}</T> : null}
      </g>
    );
  });
  const el = p.earthLabel;

  return (
    <AbsoluteFill style={{ backgroundColor: "#05070F" }}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        {world}
        <TopDim to={720} max={0.45} />
        <FgDim from={1720} max={0.3} />
        <DistStrip c={p.chart} day={p.day[i]} k={thumb ? 0 : 1} />
        <Vignette strength={0.3} />

        <SeriesChip text="SPACE · MODEL" color="#22D3EE" frame={frame} />
        <g opacity={1 - clamp01(win)}><ChipHeadline rows={headRows} size={84} /></g>
        {win > 0 ? <ResultCard V={p.final.V} M={p.final.M} k={clamp01(win)} bumpM={Math.max(numPop(ev.sayM), numPop(ev.verdict + 3))} bumpV={numPop(ev.sayV)} showM={frame >= ev.sayM} showV={frame >= ev.sayV} /> : null}

        {/* bars block */}
        <rect x={b.x} y={top} width={b.w} height={bottom - top} rx={22} fill={rgba("#0A1124", 0.86)} stroke={rgba("#3A4E78", 0.8)} strokeWidth={2} />
        <T x={b.x + 20} y={top + 40} size={32} fill={C.text}>AVERAGE DISTANCE FROM EARTH</T>
        <T x={numX - 10} y={top + 40} size={32} fill={C.muted} anchor="end">{clockLabel}</T>
        <Num x={numX + clockNumW} y={top + 41} size={36} text={clockNum} fill={ffOn ? C.hi : C.text} align="right" />
        {rewinding ? <FastIcon x={iconX} y={top + 14} h={28} fill={C.muted} dir={-1} />
          : <FastIcon x={iconX} y={top + 14} h={28} fill={ffOn ? C.hi : frame >= ev.go && !thumb ? C.text : C.muted} />}
        <rect x={b.x + 20} y={top + 54} width={b.w - 40} height={2} fill="#26355A" />
        {barRow("V")}
        {barRow("M")}
        {noteA > 0 ? <T x={b.x + 20} y={bottom - 12} size={32} fill={C.muted} opacity={noteA * (1 - passK)}>{note}</T> : null}
        {passK > 0 ? (
          <g opacity={passK * outK}>
            <T x={b.x + 20} y={bottom - 12} size={32} fill={C.muted}>Closest pass:</T>
            <T x={b.x + 30 + textW("Closest pass:", 32)} y={bottom - 12} size={32} fill={C.A}>Venus</T>
            <T x={b.x + 40 + textW("Closest pass: Venus", 32)} y={bottom - 12} size={32} fill={C.text}>{`${p.final.closest} million km`}</T>
          </g>
        ) : null}

        {/* verdict ring tags (screen space, placed in Python on the rings) */}
        {(["M", "V"] as const).map((k) => {
          const t = p.tags[k];
          if (thumb || frame < t.from || frame >= t.to) return null;
          const a = clamp01((frame - t.from) / 6) * outK;
          return (
            <g key={"tag" + k} opacity={a}>
              <rect x={t.x} y={t.y} width={t.w} height={t.h} rx={12} fill={k === "M" ? C.B : rgba(C.ink, 0.85)} stroke={k === "M" ? C.hi : C.A} strokeWidth={3} />
              <T x={t.x + t.w / 2} y={t.y + 33} size={32} fill={k === "M" ? C.bg : C.A} anchor="middle">{t.text}</T>
            </g>
          );
        })}
        {/* planet name labels (placed in Python, screen space) */}
        {labels}
        <g>
          <rect x={el.x} y={el.y} width={el.w} height={el.h} rx={12} fill={rgba(C.ink, 0.72)} stroke={rgba("#8FD3F0", 0.6)} strokeWidth={2} />
          <T x={el.x + el.w / 2} y={el.y + 33} size={32} fill="#8FD3F0" anchor="middle">EARTH</T>
        </g>

        {!thumb ? <Caps events={p.captions} frame={frame} y={cap.y} size={cap.size} gap={cap.gap ?? 36} pad={cap.pad ?? 14} cx={480} /> : null}
        {winOn && !thumb && frame < ev.verdict + 8 ? <rect x={0} y={0} width={W} height={H} fill={rgba("#FFFFFF", 0.18 * (1 - (frame - ev.verdict) / 8))} /> : null}
        <Grain frame={frame} seed={p.seed} opacity={0.05} />
      </svg>
    </AbsoluteFill>
  );
};

export const planetDuration = (p: { frames?: number }) => p.frames ?? FPS * 3;
