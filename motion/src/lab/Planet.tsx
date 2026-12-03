// Planet.tsx: Short S1 "Which planet is closest to Earth?" (lab/s_planet.py builds the props).
// Earth's rotating frame: Earth fixed at 6 o'clock under the Sun, Venus and Mercury on their
// circles, the star field turning once a year. Every number comes from props (Python sim).
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import {
  C, FPS, H, W, clamp01, fmtInt, moveEase, numW, prog, quant, rgba, settle, textW,
} from "./kit/core";
import { Captions, CapEvent, FastIcon, HeadWord, Headline, Num, Pointer, SeriesChip, Stamp, T, Tag, useKitFont } from "./kit/text";
import { CamArrays, DustBand, FgDim, Glow, Grain, StarField, TopDim, Vignette, camFrom, camTransform, makeStars, toScreen } from "./kit/world";
import { Earth, OrbitRing, Planet as Ball, SpaceSky, Sun, Trail } from "./kit/space";
import { Dots, RaceTrack, StatCard } from "./kit/data";

export type PlanetProps = {
  seed: string; frames: number; seconds: number; pre: number; seam: number; mode?: "video" | "thumb";
  sun: [number, number]; earth: [number, number]; S: number; rV: number; rM: number;
  rad: { Sun: number; Earth: number; Venus: number; Mercury: number };
  headline: { t: string; c?: string }[][];
  cols: { x: number; w: number }; slots: { legend: number; top: number; tag: number; bottom: number }; cardH: number;
  ev: Record<string, number>;
  day: number[]; vx: number[]; vy: number[]; mx: number[]; my: number[]; star: number[];
  nowV: number[]; nowM: number[]; avgV: number[]; avgM: number[];
  mnV: number[]; mxV: number[]; mnM: number[]; mxM: number[];
  final: { V: number; M: number; closest: number; cycleDays: number };
  cam: CamArrays; captions: CapEvent[]; thumbFrame: number;
};

const STARS = makeStars("planet-stars", 2.4);
const colourOf = (c?: string) => (c === "A" ? C.A : c === "B" ? C.B : undefined);

export const Planet: React.FC<PlanetProps> = (p) => {
  useKitFont();
  const frame = useCurrentFrame();
  const thumb = p.mode === "thumb";
  const N = p.frames;
  const i = frame + p.pre;             // index into per-frame arrays
  const qi = quant(frame) + p.pre;     // counters update every 3 frames
  const ev = p.ev;
  const cam = camFrom(p.cam, frame);
  const [sx, sy] = p.sun;
  const [ex, ey] = p.earth;
  const seamT = clamp01((frame - ev.seam) / (p.seam - 1));

  // whip: planets smear into glowing rings while the clock jumps 8 years
  const whip = frame >= ev.whip && frame <= ev.whipEnd + 6
    ? Math.sin(Math.PI * clamp01((frame - ev.whip) / (ev.whipEnd + 6 - ev.whip))) : 0;
  const turnFlash = frame >= ev.cross && frame < ev.cross + 10 ? 1 - (frame - ev.cross) / 10 : 0;
  // verdict card in/out
  const cardIn = frame >= ev.card ? settle(frame, ev.card) : 0;
  const cardOut = clamp01((frame - ev.seam) / 6);
  const chipsBack = frame >= ev.seam ? clamp01((frame - ev.seam - 6) / 8) : 1;
  const card = thumb ? 0 : Math.max(0, Math.min(1, cardIn) * (1 - cardOut));
  const dimA = 0.35 * card;
  const ui = card > 0 ? 0 : chipsBack;   // stage text is hidden while the card is up
  const reveal = (at: number) => moveEase(prog(frame, at, 8));

  // ---------------------------------------------------------------- world (inside the camera)
  const lineTo = (x: number, y: number, r: number, color: string, alpha: number, key: string) => {
    const d = Math.hypot(x - ex, y - ey) || 1;
    const ux = (x - ex) / d, uy = (y - ey) / d;
    const a0 = [ex + ux * (p.rad.Earth + 6), ey + uy * (p.rad.Earth + 6)];
    const a1 = [x - ux * (r + 6), y - uy * (r + 6)];
    if (d < p.rad.Earth + r + 14) return null;
    return (
      <g key={key} opacity={alpha}>
        <line x1={a0[0]} y1={a0[1]} x2={a1[0]} y2={a1[1]} stroke={rgba(color, 0.22)} strokeWidth={24} strokeLinecap="round" />
        <line x1={a0[0]} y1={a0[1]} x2={a1[0]} y2={a1[1]} stroke={color} strokeWidth={10} strokeLinecap="round" />
      </g>
    );
  };
  const trail = (xs: number[], ys: number[]) =>
    Array.from({ length: 6 }, (_, k) => [xs[Math.max(0, i - 3 * (k + 1))], ys[Math.max(0, i - 3 * (k + 1))]] as [number, number]);
  const pa = 1 - 0.85 * whip;
  const venus = [p.vx[i], p.vy[i]];
  const merc = [p.mx[i], p.my[i]];
  const earthOrbitOffset = -p.star[i] * p.S;

  const world = (
    <g transform={camTransform(cam)}>
      <SpaceSky w={W} h={H} />
      <DustBand ox={sx} oy={sy} rot={p.star[i]} seed="planet-dust" />
      <StarField stars={STARS} frame={frame} ox={sx} oy={sy} rot={p.star[i]} />
      {/* big faint nebula glows for depth, bottom-left and top-right */}
      <Glow x={150} y={1700} r={260} color="#5B4BB7" k={0.5} />
      <Glow x={980} y={300} r={200} color="#2B6CB0" k={0.45} />
      {/* Earth's own orbit: dashes march with the stars (Earth moves round the Sun; we ride with it) */}
      <g opacity={0.9}>
        <OrbitRing x={sx} y={sy} r={p.S} color="#3A5A8A" dash={18} offset={earthOrbitOffset} width={3} opacity={0.55} />
      </g>
      <OrbitRing x={sx} y={sy} r={p.rV} color={whip > 0 ? C.A : "#3A4A6A"} width={whip > 0 ? 3 + 14 * whip : 4} opacity={whip > 0 ? 0.35 + 0.5 * whip : 0.9} />
      <OrbitRing x={sx} y={sy} r={p.rM} color={whip > 0 ? C.B : "#3A4A6A"} width={whip > 0 ? 3 + 14 * whip : 4} opacity={whip > 0 ? 0.35 + 0.5 * whip : 0.9} />
      <Sun x={sx} y={sy} r={p.rad.Sun} frame={frame} />
      {lineTo(merc[0], merc[1], p.rad.Mercury, C.B, pa, "lm")}
      {lineTo(venus[0], venus[1], p.rad.Venus, C.A, pa, "lv")}
      <g opacity={pa}>
        <Trail pts={trail(p.mx, p.my)} r={p.rad.Mercury} color={C.B} />
        <Trail pts={trail(p.vx, p.vy)} r={p.rad.Venus} color={C.A} />
        <Ball id="m" x={merc[0]} y={merc[1]} r={p.rad.Mercury} color={C.B} lx={sx} ly={sy} />
        <Ball id="v" x={venus[0]} y={venus[1]} r={p.rad.Venus} color={C.A} lx={sx} ly={sy} />
      </g>
      <Earth x={ex} y={ey} r={p.rad.Earth} lx={sx} ly={sy} frame={frame} />
    </g>
  );

  // ---------------------------------------------------------------- text layers (outside the camera)
  const colX = p.cols.x, colW = p.cols.w;
  const swap = frame >= ev.seam ? 0 : moveEase(prog(frame, ev.cross + 3, 12));  // reset while hidden
  const yV = p.slots.top + (p.slots.bottom - p.slots.top) * swap;
  const yM = p.slots.bottom + (p.slots.top - p.slots.bottom) * swap;
  const avgShow = thumb ? 1 : prog(frame, ev.avg, 6) * (1 - clamp01((frame - ev.seam) / 10));
  const avgOn = thumb || (frame >= ev.avg && frame < ev.seam);
  const bumpOf = (arr: number[]) => {
    const a = Math.round(arr[qi]), b = Math.round(arr[Math.max(0, qi - 3)]);
    return a !== b ? clamp01((frame - quant(frame)) / 4) : 0;
  };
  const vRows = [
    { label: "NOW", value: fmtInt(p.nowV[qi]), show: 1, bump: bumpOf(p.nowV) },
    { label: "AVG", value: avgOn ? fmtInt(p.avgV[qi]) : "–", show: 1, bump: avgOn ? bumpOf(p.avgV) : 0 },
  ];
  const mRows = [
    { label: "NOW", value: fmtInt(p.nowM[qi]), show: 1, bump: bumpOf(p.nowM) },
    { label: "AVG", value: avgOn ? fmtInt(p.avgM[qi]) : "–", show: 1, bump: avgOn ? bumpOf(p.avgM) : 0 },
  ];
  const mercLead = frame >= ev.cross && frame < ev.seam;
  const tagT = thumb ? 1 : frame >= ev.tag && frame < ev.cross ? prog(frame, ev.tag, 6) : 0;
  const stampT = !thumb && frame >= ev.cross + 4 && frame < ev.seam + 8 ? prog(frame, ev.cross + 4, 8) * (1 - clamp01((frame - ev.seam) / 8)) : 0;

  // clock row
  const d = p.day[i];
  const years = frame >= ev.whip && frame < ev.seam;
  const running = !thumb && frame < ev.whipEnd;
  const rewinding = frame >= ev.seam;
  const clockLabel = years ? "YEAR" : "DAY";
  const clockNum = years ? String(Math.max(1, Math.ceil(d / 365.2 - 1e-6))) : fmtInt(p.day[qi]);
  const cyclesDone = Math.min(5, Math.floor((d + 0.01) / p.final.cycleDays));
  const cyclePop = Array.from({ length: 5 }, (_, k) => {
    // frame at which cycle k completed (search backwards cheaply via day array)
    let f0 = -1;
    for (let j = p.pre; j < p.day.length; j++) if (p.day[j] >= (k + 1) * p.final.cycleDays - 0.01) { f0 = j - p.pre; break; }
    return f0 < 0 ? 1 : clamp01((frame - f0) / 6);
  });
  const ffFast = frame >= ev.whip && frame <= ev.whipEnd;
  const clockY = 507;
  const xNum = 72 + textW("YEAR ", 32);
  const xFF = xNum + numW("0000", 36) + 10;
  const condX = xFF + 74;
  const cond = "circular orbits · Venus cycles";
  const dotsX = condX + textW(cond, 32) + 22;

  // Earth label tracks the Earth through the camera
  const [eSx, eSy] = toScreen(cam, ex, ey);

  // verdict card layout
  const vc = { x: 64, y: 596, w: 824, h: 640 };
  const cardScale = 0.92 + 0.08 * Math.min(1, cardIn);
  const deltaText = `${p.final.V - p.final.M} million km closer`;
  const deltaW = textW(deltaText, 34) + 40;

  const headRows: HeadWord[][] = p.headline.map((r) => r.map((w) => ({ t: w.t, c: colourOf(w.c) })));

  return (
    <AbsoluteFill style={{ backgroundColor: "#05070F" }}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        {world}
        <TopDim to={600} max={0.3} />
        <Glow x={180} y={110} r={240} color="#4B3FA8" k={0.55} />
        <Glow x={900} y={60} r={200} color="#1F5FA8" k={0.5} />
        <FgDim from={1440} max={0.5} />
        <Vignette strength={0.32} />
        {dimA > 0 ? <rect x={0} y={0} width={W} height={H} fill={rgba(C.ink, dimA)} /> : null}
        {/* foreground: running-average race tracks (art; the chips carry the numbers) */}
        <g>
          {/* the Sun's distance (1 AU) marked between the tracks: a tiny sun, no text */}
          <line x1={110 + 860 * 149.6 / 270} y1={1530} x2={110 + 860 * 149.6 / 270} y2={1700} stroke={rgba("#F0E442", 0.35)} strokeWidth={3} strokeDasharray="8 8" />
          <Glow x={110 + 860 * 149.6 / 270} y={1615} r={14} color="#FFB000" k={0.9} />
          <circle cx={110 + 860 * 149.6 / 270} cy={1615} r={12} fill="#F0E442" />
          <RaceTrack y={1555} x0={110} x1={970} max={270} color={C.A} value={p.avgV[qi]} now={p.nowV[i]}
            lo={p.mnV[i]} hi={p.mxV[i]} show={avgShow} flash={turnFlash} />
          <RaceTrack y={1675} x0={110} x1={970} max={270} color={C.B} value={p.avgM[qi]} now={p.nowM[i]}
            lo={p.mnM[i]} hi={p.mxM[i]} show={avgShow} flash={turnFlash} />
        </g>

        <SeriesChip text="SPACE · MODEL" color="#22D3EE" frame={frame} />
        <Headline rows={headRows} size={thumb ? 96 : 88} />

        {/* clock row: sim clock, fast-forward mark, model conditions, Venus cycle dots */}
        <g opacity={1 - 0.6 * card}>
          <rect x={56} y={474} width={dotsX + 5 * 24 - 40} height={44} rx={12} fill={rgba(C.ink, 0.55)} />
          <T x={72} y={clockY} size={32} fill={C.muted}>{clockLabel}</T>
          <Num x={xNum} y={clockY + 1} size={36} text={clockNum} fill={C.text} />
          {rewinding ? <FastIcon x={xFF} y={clockY - 26} h={28} fill={C.muted} dir={-1} />
            : <FastIcon x={xFF} y={clockY - 26} h={28} fill={ffFast ? C.hi : running ? C.text : C.muted} />}
          <T x={condX} y={clockY} size={32} fill={C.muted}>{cond}</T>
          <Dots x={dotsX} y={clockY - 11} n={5} filled={rewinding ? 0 : cyclesDone} color={C.A} pop={cyclePop} />
        </g>

        {/* chip column */}
        <g opacity={ui}>
          <T x={colX + 4} y={p.slots.legend + 30} size={32} fill={C.muted}>MILLION KM</T>
          <T x={colX + 4} y={p.slots.legend + 66} size={32} fill={C.muted}>FROM EARTH</T>
          <StatCard x={colX} y={yM} w={colW} h={p.cardH} color={C.B} name="MERCURY" rows={mRows}
            glow={mercLead ? 0.9 * (0.6 + 0.4 * Math.sin(frame / 6)) * clamp01((frame - ev.cross) / 6) : 0} />
          <StatCard x={colX} y={yV} w={colW} h={p.cardH} color={C.A} name="VENUS" rows={vRows} glow={0} />
          {tagT > 0 ? (
            <g>
              <Tag x={colX} y={p.slots.tag + 2} lines={["MOST PEOPLE", "PICK VENUS"]} size={32} t={tagT} />
              <Pointer x={colX + colW - 30} y={p.slots.tag + 2} s={12} fill={C.text} up />
            </g>
          ) : null}
          {stampT > 0 ? (
            <g>
              <Stamp x={colX + 6} y={p.slots.tag + 8} lines={["NOT ON", "AVERAGE"]} size={32} t={stampT} />
              <Pointer x={colX + colW - 26} y={p.slots.tag + 88} s={12} fill={C.danger} up={false} />
            </g>
          ) : null}
        </g>

        {/* Earth label */}
        <g opacity={ui}>
          <rect x={eSx + 50} y={eSy - 22} width={textW("EARTH", 32) + 24} height={44} rx={12} fill={rgba(C.ink, 0.6)} />
          <T x={eSx + 62} y={eSy + 11} size={32} fill="#8FD3F0">EARTH</T>
        </g>

        {/* verdict card (two-part verdict, refs-plan item 2) */}
        {card > 0 ? (
          <g opacity={clamp01(card * 1.5)} transform={`translate(${vc.x + vc.w / 2} ${vc.y + vc.h / 2}) scale(${cardScale}) translate(${-(vc.x + vc.w / 2)} ${-(vc.y + vc.h / 2)})`}>
            <rect x={vc.x} y={vc.y} width={vc.w} height={vc.h} rx={28} fill={rgba("#0A1020", 0.94)} stroke={rgba(C.B, 0.7)} strokeWidth={4} />
            <T x={vc.x + 44} y={vc.y + 84} size={52} fill={C.text}>On average, closest:</T>
            <T x={vc.x + 44} y={vc.y + 166} size={64} fill={C.B} ls={2}>MERCURY</T>
            <g opacity={reveal(ev.card + 6)} transform={`translate(0 ${18 * (1 - reveal(ev.card + 6))})`}><Num x={vc.x + 40} y={vc.y + 318} size={150} text={String(p.final.M)} fill={C.hi} /></g>
            <g opacity={reveal(ev.card + 6)} transform={`translate(0 ${18 * (1 - reveal(ev.card + 6))})`}><T x={vc.x + 52 + numW(String(p.final.M), 150)} y={vc.y + 318} size={46} fill={C.text}>million km</T></g>
            <g opacity={reveal(ev.num)} transform={`translate(0 ${18 * (1 - reveal(ev.num))})`}><T x={vc.x + 44} y={vc.y + 392} size={48} fill={C.muted}>Venus:</T></g>
            <g opacity={reveal(ev.num)} transform={`translate(0 ${18 * (1 - reveal(ev.num))})`}><Num x={vc.x + 54 + textW("Venus:", 48)} y={vc.y + 392} size={48} text={String(p.final.V)} fill={C.A} /></g>
            {/* delta chip (refs-plan item 7): the gap a muted viewer would otherwise subtract */}
            <g opacity={reveal(ev.v170 + 4)}>
              <rect x={vc.x + vc.w - 44 - deltaW} y={vc.y + 350} width={deltaW} height={56} rx={14} fill={C.good} />
              <T x={vc.x + vc.w - 44 - deltaW + 20} y={vc.y + 389} size={34} fill={C.text}>{deltaText}</T>
            </g>
            <rect x={vc.x + 44} y={vc.y + 424} width={vc.w - 88} height={3} fill="#2A3850" />
            <g opacity={reveal(ev.loop - 20)} transform={`translate(0 ${18 * (1 - reveal(ev.loop - 20))})`}><T x={vc.x + 44} y={vc.y + 486} size={40} fill={C.muted}>Closest pass:</T></g>
            <g opacity={reveal(ev.loop - 20)} transform={`translate(0 ${18 * (1 - reveal(ev.loop - 20))})`}><T x={vc.x + 54 + textW("Closest pass:", 40)} y={vc.y + 486} size={40} fill={C.A}>Venus</T></g>
            <g opacity={reveal(ev.loop - 20)} transform={`translate(0 ${18 * (1 - reveal(ev.loop - 20))})`}><Num x={vc.x + 66 + textW("Closest pass: Venus", 40)} y={vc.y + 486} size={40} text={String(p.final.closest)} fill={C.text} /></g>
            <g opacity={reveal(ev.loop + 4)} transform={`translate(0 ${18 * (1 - reveal(ev.loop + 4))})`}><T x={vc.x + 44} y={vc.y + 556} size={32} fill={C.muted}>MODEL: circular, flat orbits, 8 years</T></g>
            <g opacity={reveal(ev.loop + 4)} transform={`translate(0 ${18 * (1 - reveal(ev.loop + 4))})`}><T x={vc.x + 44} y={vc.y + 602} size={32} fill={C.muted}>Physics Today 2019 · NASA fact sheet</T></g>
          </g>
        ) : null}

        {!thumb ? <Captions events={p.captions} frame={frame} /> : null}
        <Grain frame={frame} seed={p.seed} opacity={0.05} />
      </svg>
    </AbsoluteFill>
  );
};

export const planetDuration = (p: { frames?: number }) => p.frames ?? FPS * 3;
