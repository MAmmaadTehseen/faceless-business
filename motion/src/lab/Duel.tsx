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
  glass: { A: Box; B: Box }; x1: number; boxes: Record<string, Box>; texts: Txt[]; captions: CapEvent[]; cap: { y: number; size: number };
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
    <rect x={b.x} y={b.y} width={b.w} height={b.h} rx={22} fill={rgba("#0A1226", 0.9)} stroke={rim} strokeWidth={4} />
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
  const bx0 = b.x + 168, bx1 = b.x + b.w - 128;
  return (
    <g>
      <Panel b={b} rim={o.colour} />
      <path d={`M ${b.x} ${b.y + 78} V ${b.y + 22} a 22 22 0 0 1 22 -22 H ${b.x + b.w - 22} a 22 22 0 0 1 22 22 V ${b.y + 78} Z`} fill={o.colour} />
      {rows.map(([lab, v, s], i) => {
        const y = b.y + 130 + i * 54;
        const w = (bx1 - bx0) * clamp01(v / p.maxG);
        return (
          <g key={lab}>
            <rect x={bx0} y={y - 30} width={bx1 - bx0} height={36} rx={18} fill="#1E2840" />
            <rect x={bx0} y={y - 30} width={Math.max(0, w)} height={36} rx={18} fill={lab === "TOP" ? mix(o.colour, "#FFFFFF", 0.25) : o.colour} />
            {lab === "FRONT" && turnGlow > 0 && (
              <rect x={bx0 - 5} y={y - 35} width={bx1 - bx0 + 10} height={46} rx={23} fill="none" stroke={rgba(C.hi, turnGlow)} strokeWidth={4} />
            )}
            <text x={b.x + b.w - 20} y={y + 4} fontFamily={FONT} fontWeight={800} fontSize={42} fill={C.text} textAnchor="end">{`${s} g`}</text>
          </g>
        );
      })}
      {shown ? (
        <text x={b.x + b.w - 20} y={b.y + 60} fontFamily={FONT} fontWeight={800} fontSize={58} fill="#0A0F1C" textAnchor="end"
          transform={`translate(${b.x + b.w - 20} ${b.y + 44}) scale(${Math.min(1, 0.6 + 0.4 * a)}) translate(${-(b.x + b.w - 20)} ${-(b.y + 44)})`}>{tot}</text>
      ) : (
        <text x={b.x + b.w - 20} y={b.y + 60} fontFamily={FONT} fontWeight={800} fontSize={58} fill={rgba("#0A0F1C", 0.45)} textAnchor="end">? g</text>
      )}
    </g>
  );
};

/** The ending: the water each person caught is poured into a glass. Front water first (equal), then the top water. */
const Glass: React.FC<{ p: DuelProps; k: "A" | "B"; f: number }> = ({ p, k, f }) => {
  const ev = p.ev, o = p.options[k], g = p.glass[k], S = 8;
  if (f < ev.turn - 8 || p.mode === "thumb") return null;
  const inn = easeOutBack(prog(f, ev.turn - 8, 12)), out = f >= ev.seam ? 0 : 1;  // glasses leave at the seam, so old and reset numbers never show together
  const tStart = k === "A" ? ev.numA2 - 6 : ev.numB - 6;
  const fr = p.vals[k + ".front"] * clamp01((f - ev.turn) / 26), tp = p.vals[k + ".top"] * clamp01((f - tStart) / 18);
  const bottom = g.y + g.h - 16, hF = fr * S, hT = tp * S, pour = (f >= ev.turn && f < ev.turn + 26) || (f >= tStart && f < tStart + 18);
  const lvl = bottom - hF - hT, wave = (a: number) => 5 * Math.sin(f / 4 + a);
  const tot = f >= (k === "A" ? ev.numA2 : ev.numB), frontSaid = f >= ev.front;
  const label = tot ? `${p.vals[k + ".total"]} g` : frontSaid ? `${p.vals[k + ".front"]} g` : "? g";
  const win = k === "A" && f >= ev.verdict;
  const cx = g.x + g.w / 2, x0 = g.x + 12, x1 = g.x + g.w - 12;
  const pop = 1 + 0.12 * Math.exp(-Math.max(0, f - (k === "A" ? ev.numA2 : ev.numB)) / 4) * (tot ? 1 : 0);
  return (
    <g opacity={clamp01(inn) * out} transform={`translate(0 ${(1 - Math.min(1, inn)) * 60})`}>
      <rect x={g.x - 18} y={g.y - 100} width={g.w + 36} height={g.h + 216} rx={30} fill={rgba("#0A1226", 0.86)} stroke={win ? C.hi : o.colour} strokeWidth={win ? 8 : 4} />
      <text x={cx} y={g.y - 30} fontFamily={FONT} fontWeight={800} fontSize={58} fill={o.colour} textAnchor="middle">{o.name}</text>
      {pour ? <path d={`M ${cx - 11} ${g.y - 8} L ${cx + 11} ${g.y - 8} L ${cx + 7 + wave(1) * 0.4} ${lvl} L ${cx - 7 + wave(2) * 0.4} ${lvl} Z`} fill="#BFE3FF" opacity={0.95} /> : null}
      {hF > 1 ? <path d={`M ${x0} ${bottom} L ${x0} ${bottom - hF + wave(0)} Q ${cx} ${bottom - hF - wave(0)} ${x1} ${bottom - hF + wave(0)} L ${x1} ${bottom} Z`} fill={o.colour} /> : null}
      {hT > 1 ? <path d={`M ${x0} ${bottom - hF + 4} L ${x0} ${lvl + wave(0)} Q ${cx} ${lvl - wave(0)} ${x1} ${lvl + wave(0)} L ${x1} ${bottom - hF + 4} Z`} fill={mix(o.colour, "#FFFFFF", 0.45)} /> : null}
      {hF > 90 ? <text x={cx} y={bottom - hF / 2 + 14} fontFamily={FONT} fontWeight={800} fontSize={40} fill="#0A0F1C" textAnchor="middle">FRONT</text> : null}
      {hT > 60 ? <text x={cx} y={bottom - hF - hT / 2 + 14} fontFamily={FONT} fontWeight={800} fontSize={40} fill="#0A0F1C" textAnchor="middle">TOP</text> : null}
      <path d={`M ${g.x} ${g.y} L ${g.x + 4} ${g.y + g.h} L ${g.x + g.w - 4} ${g.y + g.h} L ${g.x + g.w} ${g.y}`} fill="none" stroke="#E8F4FF" strokeWidth={9} strokeLinejoin="round" strokeLinecap="round" />
      <rect x={g.x + 26} y={g.y + 20} width={10} height={g.h - 80} rx={5} fill={rgba("#FFFFFF", 0.35)} />
      <text x={cx} y={g.y + g.h + 86} fontFamily={FONT} fontWeight={800} fontSize={78} fill={win && tot ? C.hi : C.text} textAnchor="middle" transform={`translate(${cx} ${g.y + g.h + 60}) scale(${pop}) translate(${-cx} ${-(g.y + g.h + 60)})`}>{label}</text>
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
        <Vignette strength={0.12} />
        <Glass p={p} k="A" f={f} />
        <Glass p={p} k="B" f={f} />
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
