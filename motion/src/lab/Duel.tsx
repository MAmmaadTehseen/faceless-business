// Duel.tsx: reusable "duel" Short (two options race through one environment, live wetness meters, verdict).
// Every frame is a pure function of (frame, props) computed in lab/duel/build.py; every text is measured there.
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { C, FONT, W, H, clamp01, easeOutBack, mix, prog, rgba } from "./kit/core";
import { Captions, CapEvent, FastIcon, useKitFont } from "./kit/text";
import { Grain, Vignette } from "./kit/world";
import { Figure } from "./duel/Figure";
import { ENVS } from "./duel/RainStreet";

type Box = { x: number; y: number; w: number; h: number };
type Txt = { id: string; t: string; x: number; y: number; size: number; fill: string; anchor: "start" | "middle" | "end"; box: string; from: number; to: number };
type Opt = { name: string; who: string; colour: string; gait: "run" | "walk" };
export type DuelProps = {
  frames: number; seed: string; env: string; seam: number; mode: string; maxG: number;
  options: { A: Opt; B: Opt }; lane: { A: { ground: number; h: number }; B: { ground: number; h: number } };
  x1: number; boxes: Record<string, Box>; texts: Txt[]; captions: CapEvent[]; cap: { y: number; size: number };
  ev: Record<string, number>; vals: Record<string, number>; sim: number[]; rate: number[];
  xA: number[]; xB: number[]; phA: number[]; phB: number[]; mvA: number[]; mvB: number[];
  topA: number[]; topB: number[]; frontA: number[]; frontB: number[];
  topATxt: string[]; topBTxt: string[]; frontATxt: string[]; frontBTxt: string[];
};

const col = (c: string, o: { A: Opt; B: Opt }) => (c === "A" ? o.A.colour : c === "B" ? o.B.colour : c === "muted" ? C.muted : c === "ink" ? "#0A0F1C" : C.text);
const txt = (t: Txt, o: { A: Opt; B: Opt }, frame: number, key?: string) => {
  const a = easeOutBack(prog(frame, t.from, 7));
  const sc = t.from > 0 ? 0.6 + 0.4 * a : 1;
  return (
    <text key={key ?? t.id} x={t.x} y={t.y} fontFamily={FONT} fontWeight={800} fontSize={t.size} fill={col(t.fill, o)}
      textAnchor={t.anchor} opacity={t.from > 0 ? clamp01(a * 1.5) : 1}
      transform={sc !== 1 ? `translate(${t.x} ${t.y}) scale(${sc}) translate(${-t.x} ${-t.y})` : undefined}>{t.t}</text>
  );
};

const Panel: React.FC<{ b: Box; rim?: string; glow?: number }> = ({ b, rim = "#33405C", glow = 0 }) => (
  <g>
    <rect x={b.x} y={b.y} width={b.w} height={b.h} rx={22} fill={rgba("#0A0F1C", 0.82)} stroke={rim} strokeWidth={3} />
    {glow > 0 && <rect x={b.x - 4} y={b.y - 4} width={b.w + 8} height={b.h + 8} rx={26} fill="none" stroke={rgba(C.hi, glow)} strokeWidth={6} />}
  </g>
);

const Meter: React.FC<{ p: DuelProps; k: "A" | "B"; f: number }> = ({ p, k, f }) => {
  const b = p.boxes["meter" + k];
  const o = p.options[k];
  const ev = p.ev;
  const sayTot = k === "A" ? ev.numA : ev.numB;
  const shown = f >= sayTot && f < ev.seam;
  const tot = `${p.vals[k + ".total"]} g`;
  const a = easeOutBack(prog(f, sayTot, 8));
  const rows: ["TOP" | "FRONT", number, string][] = [
    ["TOP", (k === "A" ? p.topA : p.topB)[f], (k === "A" ? p.topATxt : p.topBTxt)[f]],
    ["FRONT", (k === "A" ? p.frontA : p.frontB)[f], (k === "A" ? p.frontATxt : p.frontBTxt)[f]],
  ];
  const turnGlow = f >= ev.turn && f < ev.seam ? clamp01((f - ev.turn) / 6) * (0.65 + 0.35 * Math.sin((f - ev.turn) / 4)) : 0;
  const bx0 = b.x + 128, bx1 = b.x + b.w - 104;
  return (
    <g>
      <Panel b={b} rim={o.colour} />
      <path d={`M ${b.x} ${b.y + 58} V ${b.y + 22} a 22 22 0 0 1 22 -22 H ${b.x + b.w - 22} a 22 22 0 0 1 22 22 V ${b.y + 58} Z`} fill={o.colour} />
      {rows.map(([lab, v, s], i) => {
        const y = b.y + 92 + i * 40;
        const w = (bx1 - bx0) * clamp01(v / p.maxG);
        return (
          <g key={lab}>
            <rect x={bx0} y={y - 22} width={bx1 - bx0} height={24} rx={12} fill="#1E2840" />
            <rect x={bx0} y={y - 22} width={Math.max(0, w)} height={24} rx={12} fill={lab === "TOP" ? mix(o.colour, "#FFFFFF", 0.25) : o.colour} />
            {lab === "FRONT" && turnGlow > 0 && (
              <rect x={bx0 - 5} y={y - 27} width={bx1 - bx0 + 10} height={34} rx={17} fill="none" stroke={rgba(C.hi, turnGlow)} strokeWidth={4} />
            )}
            <text x={b.x + b.w - 18} y={y} fontFamily={FONT} fontWeight={800} fontSize={28} fill={C.text} textAnchor="end">{`${s} g`}</text>
          </g>
        );
      })}
      {shown ? (
        <text x={b.x + b.w - 18} y={b.y + 44} fontFamily={FONT} fontWeight={800} fontSize={40} fill="#0A0F1C" textAnchor="end"
          transform={`translate(${b.x + b.w - 18} ${b.y + 34}) scale(${0.6 + 0.4 * a}) translate(${-(b.x + b.w - 18)} ${-(b.y + 34)})`}>{tot}</text>
      ) : (
        <text x={b.x + b.w - 18} y={b.y + 44} fontFamily={FONT} fontWeight={800} fontSize={40} fill={rgba("#0A0F1C", 0.45)} textAnchor="end">? g</text>
      )}
    </g>
  );
};

export const Duel: React.FC<DuelProps> = (p) => {
  useKitFont();
  const f = Math.min(useCurrentFrame(), p.frames - 1);
  const env = ENVS[p.env];
  const ev = p.ev;
  const lanes = p.lane;
  const fig = (k: "A" | "B") => {
    const o = p.options[k];
    const top = (k === "A" ? p.topA : p.topB)[f], front = (k === "A" ? p.frontA : p.frontB)[f];
    return (
      <Figure x={(k === "A" ? p.xA : p.xB)[f]} ground={lanes[k].ground} h={lanes[k].h} colour={o.colour} gait={o.gait}
        ph={(k === "A" ? p.phA : p.phB)[f]} mv={(k === "A" ? p.mvA : p.mvB)[f]} wetTop={clamp01(top / 28)} wetFront={clamp01(front / 32)}
        frame={f} seed={k === "A" ? 1 : 2} hair={k === "A" ? "#2B1D16" : "#4A3020"} skin={k === "A" ? "#C98E6B" : "#E0B08C"} />
    );
  };
  const envP = { f, N: p.frames, seed: p.seed, lanes, shelterX: p.x1 - 70, tints: [p.options.A.colour, p.options.B.colour] as [string, string] };
  const sim = p.sim[f];
  const clock = `${Math.floor(sim / 60)}:${String(Math.floor(sim % 60)).padStart(2, "0")}`;
  const rate = p.rate[f];
  const cb = p.boxes.clock;
  const headGlow = f >= ev.verdict && f < ev.seam ? clamp01((f - ev.verdict) / 8) * 0.8 : 0;
  return (
    <AbsoluteFill style={{ backgroundColor: "#0E1420" }}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        <env.Back {...envP} />
        {fig("A")}
        {fig("B")}
        <env.Front {...envP} reflect={fig("B")} />
        <Vignette strength={0.3} />
        {/* headline plate: the question, then the verdict */}
        <Panel b={p.boxes.head} glow={headGlow} />
        <Panel b={p.boxes.note} />
        <Panel b={cb} />
        <text x={cb.x + cb.w / 2} y={cb.y + 46} fontFamily={FONT} fontWeight={800} fontSize={40} fill={C.text} textAnchor="middle">{clock}</text>
        {rate > 1.05 ? (
          <g>
            <FastIcon x={cb.x + cb.w / 2 - 62} y={cb.y + 52} h={20} fill={C.hi} />
            <text x={cb.x + cb.w / 2 + 14} y={cb.y + 72} fontFamily={FONT} fontWeight={800} fontSize={26} fill={C.hi} textAnchor="middle">{`×${rate.toFixed(1)}`}</text>
          </g>
        ) : (
          <text x={cb.x + cb.w / 2} y={cb.y + 72} fontFamily={FONT} fontWeight={800} fontSize={26} fill={C.muted} textAnchor="middle">SIM TIME</text>
        )}
        <Meter p={p} k="A" f={f} />
        <Meter p={p} k="B" f={f} />
        {p.texts.filter((t) => f >= t.from && f < t.to).map((t, i) => txt(t, p.options, f, `${t.id}-${i}`))}
        {p.mode !== "thumb" && <Captions events={p.captions} frame={f} y={p.cap.y} size={p.cap.size} />}
        <Grain frame={f} seed={p.seed} opacity={0.05} />
      </svg>
    </AbsoluteFill>
  );
};
