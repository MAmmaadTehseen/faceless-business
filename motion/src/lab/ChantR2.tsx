// ChantR2.tsx: round-2 parts for Chant.tsx (per-language scenes, lively characters, cards, picture reaction).
// Every frame is a pure function of (frame, props) computed in lab/chant/build.py.
import React from "react";
import { W, H, clamp01, easeOutBack, mix, rgba, rand } from "./kit/core";

export type Scene = { f: number; scene: string };
const PAL: Record<string, [string, string, string, string]> = {
  base: ["#1C3F8C", "#3D7BD9", "#F7B267", "#FFD9A0"],
  hills: ["#2B5FB8", "#6FA8EC", "#FFD08A", "#FFE8B8"],
  coast: ["#155E9E", "#4FB0EA", "#A8E2F4", "#E6F8FF"],
  vineyard: ["#5B3A94", "#D9725A", "#F7B267", "#FFE0A8"],
  river: ["#0F5B78", "#3FA4BF", "#F4C27E", "#FFE6B8"],
  mountain: ["#363C8C", "#8C7AC4", "#F4A3B4", "#FFE2E8"],
};

export const sceneAt = (f: number, scenes: Scene[]) => {
  let j = 0;
  for (let i = 0; i < scenes.length; i++) if (scenes[i].f <= f) j = i;
  const t = j === 0 ? 1 : clamp01((f - scenes[j].f) / 12);
  const prev = scenes[Math.max(0, j - 1)].scene;
  return { cur: scenes[j].scene, prev, t: t * t * (3 - 2 * t) };
};

export const skyStops = (f: number, scenes: Scene[]) => {
  const { cur, prev, t } = sceneAt(f, scenes);
  return PAL[cur].map((c, i) => mix(PAL[prev][i], c, t));
};

// one silhouette band per language bar: drawn between the sky and the near ground
const Silhouette: React.FC<{ kind: string; hz: number; f: number; N: number }> = ({ kind, hz, f, N }) => {
  const ph = (2 * Math.PI * f) / N;
  if (kind === "hills" || kind === "base")
    return (
      <g>
        <path d={`M0 ${hz - 40} Q 180 ${hz - 190} 380 ${hz - 60} T 760 ${hz - 80} T 1080 ${hz - 140} L1080 ${hz + 90} L0 ${hz + 90} Z`} fill={kind === "base" ? "#7A9BC9" : "#8FB87A"} />
        {kind === "hills" ? [120, 300, 640, 820, 980].map((x, i) => (
          <g key={i} transform={`translate(${x} ${hz - 70 - (i % 2) * 40})`}>
            <rect x={-5} y={0} width={10} height={36} fill="#5B4632" />
            <circle cx={0} cy={-8} r={28} fill="#4F8F45" />
            <circle cx={-10} cy={2} r={18} fill="#5FA052" />
          </g>
        )) : null}
      </g>
    );
  if (kind === "coast")
    return (
      <g>
        <rect x={0} y={hz - 150} width={W} height={240} fill="#2F8ED8" />
        <rect x={0} y={hz - 150} width={W} height={8} fill="#BFE9FF" opacity={0.8} />
        {[0, 1, 2, 3, 4].map((i) => (
          <path key={i} d={`M${300 + i * 110 + 30 * Math.sin(ph * 2 + i)} ${hz - 100 + i * 30} q 30 -14 60 0 q 30 14 60 0`} stroke="#E6F7FF" strokeWidth={6} fill="none" opacity={0.7} strokeLinecap="round" />
        ))}
        <path d={`M0 ${hz - 220} L120 ${hz - 200} L200 ${hz - 120} L240 ${hz + 90} L0 ${hz + 90} Z`} fill="#C9A97A" />
        <path d={`M1080 ${hz - 250} L960 ${hz - 230} L880 ${hz - 140} L850 ${hz + 90} L1080 ${hz + 90} Z`} fill="#B89466" />
        <g transform={`translate(${700 + 30 * Math.sin(ph)} ${hz - 125})`}>
          <path d="M-46 0 L46 0 L34 18 L-34 18 Z" fill="#7A4B2A" />
          <path d="M0 -2 L0 -90 L44 -6 Z" fill="#FFFFFF" />
          <path d="M-4 -2 L-4 -70 L-38 -6 Z" fill="#FFE7A3" />
        </g>
      </g>
    );
  if (kind === "vineyard")
    return (
      <g>
        <path d={`M0 ${hz - 70} Q 300 ${hz - 200} 600 ${hz - 110} T 1080 ${hz - 150} L1080 ${hz + 90} L0 ${hz + 90} Z`} fill="#C99A5B" />
        {Array.from({ length: 7 }).map((_, r) => (
          <path key={r} d={`M0 ${hz - 40 + r * 18} Q 540 ${hz - 120 + r * 26} 1080 ${hz - 70 + r * 20}`} stroke="#5E8A3A" strokeWidth={9} strokeDasharray="16 10" fill="none" />
        ))}
        {[90, 170, 920, 1000].map((x, i) => (
          <path key={i} d={`M${x} ${hz - 40} C ${x - 26} ${hz - 120} ${x - 10} ${hz - 230} ${x} ${hz - 260} C ${x + 10} ${hz - 230} ${x + 26} ${hz - 120} ${x} ${hz - 40} Z`} fill="#2F5E34" />
        ))}
      </g>
    );
  if (kind === "river")
    return (
      <g>
        <path d={`M0 ${hz - 60} Q 270 ${hz - 130} 540 ${hz - 80} T 1080 ${hz - 70} L1080 ${hz + 90} L0 ${hz + 90} Z`} fill="#9CBF6A" />
        <path d={`M-20 ${hz - 30} Q 300 ${hz - 70} 520 ${hz - 20} T 1100 ${hz - 10} L1100 ${hz + 40} Q 700 ${hz + 20} 520 ${hz + 30} T -20 ${hz + 30} Z`} fill="#4FB6D8" />
        <path d={`M200 ${hz - 30} q 40 -8 80 0 M640 ${hz + 4} q 50 -8 100 0`} stroke="#E6F8FF" strokeWidth={5} fill="none" opacity={0.7} />
        {[100, 230, 860, 990].map((x, i) => {
          const sway = 3 * Math.sin(ph * 4 + i);
          return (
            <g key={i} transform={`translate(${x} ${hz - 30}) rotate(${sway})`}>
              <path d="M-6 0 Q 4 -90 -2 -190 L8 -190 Q 14 -90 8 0 Z" fill="#7A5634" />
              {[-60, -25, 15, 55, 95].map((a, k) => (
                <path key={k} d="M0 0 Q 50 -24 92 10 Q 50 -6 0 6 Z" fill={k % 2 ? "#2E7D3E" : "#3E9A4C"} transform={`translate(3 -190) rotate(${a - 20})`} />
              ))}
            </g>
          );
        })}
      </g>
    );
  // mountain with clouds
  return (
    <g>
      <path d={`M80 ${hz + 40} L540 ${hz - 330} L1000 ${hz + 40} Z`} fill="#6E79B8" />
      <path d={`M540 ${hz - 330} L470 ${hz - 270} L505 ${hz - 262} L540 ${hz - 290} L575 ${hz - 258} L612 ${hz - 272} Z`} fill="#FFFFFF" />
      <path d={`M-40 ${hz + 40} L220 ${hz - 120} L480 ${hz + 40} Z`} fill="#8C93C6" />
      <path d={`M600 ${hz + 40} L880 ${hz - 150} L1120 ${hz + 40} Z`} fill="#848CC2" />
      <rect x={0} y={hz + 20} width={W} height={70} fill="#848CC2" />
      {[0, 1, 2].map((i) => (
        <g key={i} transform={`translate(${(200 + i * 340 + 40 * Math.sin(ph + i * 2))} ${hz - 180 + i * 50})`} opacity={0.92}>
          <ellipse cx={0} cy={0} rx={110} ry={26} fill="#FFFFFF" />
          <ellipse cx={-30} cy={-16} rx={50} ry={26} fill="#FFFFFF" />
        </g>
      ))}
    </g>
  );
};

export const Backdrop: React.FC<{ f: number; N: number; scenes: Scene[]; hz: number }> = ({ f, N, scenes, hz }) => {
  const { cur, prev, t } = sceneAt(f, scenes);
  return (
    <g>
      {t < 1 ? <Silhouette kind={prev} hz={hz} f={f} N={N} /> : null}
      <g opacity={t}><Silhouette kind={cur} hz={hz} f={f} N={N} /></g>
    </g>
  );
};

// ---------- picture reaction: pop + splash on every spoken native word ----------
export type Hit = { f: number; li: number };
export const lastHit = (f: number, hits: Hit[]) => {
  let h: Hit | null = null;
  for (const x of hits) if (x.f <= f) h = x;
  return h && f - h.f < 24 ? { age: f - h.f, li: h.li } : null;
};
export const Splash: React.FC<{ cx: number; cy: number; age: number; color: string; seed: number }> = ({ cx, cy, age, color, seed }) => (
  <g>
    <circle cx={cx} cy={cy} r={60 + age * 14} fill="none" stroke={color} strokeWidth={Math.max(0, 14 - age * 0.6)} opacity={clamp01(1 - age / 22)} />
    {Array.from({ length: 12 }).map((_, i) => {
      const a = (i / 12) * 2 * Math.PI + rand("spl", seed, i) * 0.4;
      const v = 16 + rand("spl", seed, i + 50) * 10;
      const x = cx + Math.cos(a) * v * age;
      const y = cy + Math.sin(a) * v * age + 0.9 * age * age;
      return <circle key={i} cx={x} cy={y} r={Math.max(0, 14 - age * 0.5)} fill={i % 3 === 0 ? "#FFFFFF" : color} opacity={clamp01(1.2 - age / 22)} />;
    })}
  </g>
);

// ---------- character ----------
export type Look = { skin: string; skinD: string; hair: string; top: string; topD: string; legs: string; shoe: string; hat?: string };
export type Pose = { mouth: number; talk: number; blink: boolean; beat: number; sway: number; gest: number; g1: number; g2: number; clap: number;
  nod: number; listen: number };

export const Person: React.FC<{ x: number; y: number; s: number; look: Look; face: 1 | -1; isB: boolean; p: Pose }> = ({ x, y, s, look, face, isB, p }) => {
  const shade = face === 1 ? -1 : 1;
  const bounce = -22 * p.beat;
  const squash = 1 - 0.03 * p.beat;
  const torsoY = -560;
  const headY = -690 + 10 * p.nod;
  const g1 = p.g1, g2 = p.g2;
  // arm angles (deg); front arm outward = -face, back arm outward = +face
  const front = (-10 - 10 * g1 + -30 * g2 + 26 * p.clap * (1 - g1)) * face;
  const back = (6 - 190 * g1 - 34 * p.clap * (1 - g2) * (1 - g1)) * face;
  const happy = p.clap > 0.6 || p.beat > 0.85;
  const brow = 10 * p.beat + 14 * p.talk + 10 * p.listen;
  const sx = 100 * face, bx = -100 * face;
  const hand = (cx: number, ang: number) => {
    const r = (ang * Math.PI) / 180;
    return { x: cx - 250 * Math.sin(r), y: torsoY + 40 + 250 * Math.cos(r) };
  };
  const hb = hand(bx, back), hf = hand(sx, front);
  return (
    <g transform={`translate(${x} ${y}) rotate(${p.sway}) scale(${s})`}>
      <ellipse cx={0} cy={6} rx={150 - 12 * p.beat} ry={26} fill="#173D22" opacity={0.4} />
      <g transform={`translate(0 ${bounce}) scale(1 ${squash})`}>
        <rect x={-78} y={-300} width={66} height={300} rx={30} fill={look.legs} />
        <rect x={12} y={-300} width={66} height={300} rx={30} fill={look.legs} />
        <rect x={shade > 0 ? 40 : -78} y={-300} width={30} height={300} rx={15} fill="#000" opacity={0.15} />
      </g>
      <ellipse cx={-50 + 14 * face} cy={-6} rx={58} ry={26} fill={look.shoe} />
      <ellipse cx={46 + 14 * face} cy={-6} rx={58} ry={26} fill={look.shoe} />
      <rect x={-104 + 14 * face} y={-6} width={110} height={10} rx={5} fill="#000" opacity={0.25} />
      <rect x={-8 + 14 * face} y={-6} width={110} height={10} rx={5} fill="#000" opacity={0.25} />
      <g transform={`translate(0 ${bounce}) rotate(${p.talk * 3 * face} 0 -300)`}>
        <g transform={`translate(0 ${-60 * g1}) rotate(${back} ${bx} ${torsoY + 40})`}>
          <rect x={bx - 26} y={torsoY + 30} width={52} height={230} rx={26} fill={look.topD} />
          <circle cx={bx} cy={torsoY + 268} r={30} fill={look.skinD} />
          {g1 > 0.5 ? [-30, -10, 10, 30].map((a, i) => (
            <rect key={i} x={bx - 7} y={torsoY + 284} width={14} height={34} rx={7} fill={look.skinD} transform={`rotate(${a} ${bx} ${torsoY + 268})`} />
          )) : null}
        </g>
        <rect x={-120} y={torsoY} width={240} height={290} rx={70} fill={look.top} />
        <path d={`M${shade * 120} ${torsoY + 50} L${shade * 70} ${torsoY + 60} L${shade * 70} ${torsoY + 290} L${shade * 120} ${torsoY + 240} Z`} fill="#000" opacity={0.14} />
        {isB ? (
          <g>
            <rect x={-4} y={torsoY + 40} width={8} height={250} fill="#0B5E5E" />
            <circle cx={0} cy={torsoY + 70} r={9} fill="#E6F7F7" />
            <path d={`M-60 ${torsoY} L0 ${torsoY + 60} L60 ${torsoY} Z`} fill="#F2F2F2" />
          </g>
        ) : (
          <g>
            <rect x={-70} y={torsoY + 170} width={140} height={70} rx={20} fill={look.topD} />
            <rect x={-30} y={torsoY + 10} width={8} height={80} rx={4} fill="#FFF1E6" />
            <rect x={22} y={torsoY + 10} width={8} height={80} rx={4} fill="#FFF1E6" />
          </g>
        )}
        {p.clap > 0.3 ? <circle cx={hb.x} cy={hb.y} r={30} fill={look.skinD} /> : null}
        <g transform={`rotate(${front} ${sx} ${torsoY + 40})`}>
          <rect x={sx - 28} y={torsoY + 30} width={56} height={235} rx={28} fill={look.top} />
          <rect x={sx - 28} y={torsoY + 30} width={18} height={235} rx={9} fill="#000" opacity={0.12} />
          <circle cx={sx} cy={torsoY + 274} r={33} fill={look.skin} />
        </g>
        {p.clap > 0.85 ? [0, 1, 2, 3, 4].map((i) => (
          <path key={i} d={`M${hf.x} ${hf.y - 50} l 0 -36`} stroke="#FFF3B0" strokeWidth={10} strokeLinecap="round" transform={`rotate(${-60 + i * 30} ${hf.x} ${hf.y})`} />
        )) : null}
        <rect x={-30} y={headY + 90} width={60} height={60} fill={look.skinD} />
        <g transform={`rotate(${p.talk * 5 * face + 6 * p.nod * face} 0 ${headY + 100})`}>
          <circle cx={-118} cy={headY + 10} r={24} fill={look.skinD} />
          <circle cx={118} cy={headY + 10} r={24} fill={look.skinD} />
          <circle cx={0} cy={headY} r={120} fill={look.skin} />
          <path d={`M${shade * 120} ${headY} A120 120 0 0 ${shade > 0 ? 1 : 0} ${shade * 20} ${headY + 118} A140 140 0 0 ${shade > 0 ? 0 : 1} ${shade * 120} ${headY} Z`} fill={look.skinD} opacity={0.5} />
          {isB ? (
            <g>
              <path d={`M-124 ${headY - 20} Q -120 ${headY - 150} 0 ${headY - 150} Q 120 ${headY - 150} 124 ${headY - 20} L 124 ${headY - 50} L -124 ${headY - 50} Z`} fill={look.hat} />
              <rect x={-130} y={headY - 62} width={260} height={44} rx={20} fill="#E5A800" />
              <circle cx={0} cy={headY - 158} r={30} fill="#FFE27A" />
            </g>
          ) : (
            <path d={`M-122 ${headY + 10} Q -130 ${headY - 140} 10 ${headY - 132} Q 120 ${headY - 126} 124 ${headY} Q 90 ${headY - 70} 30 ${headY - 64} Q -40 ${headY - 90} -84 ${headY - 40} Q -100 ${headY - 20} -122 ${headY + 10} Z`} fill={look.hair} />
          )}
          {[-44, 44].map((ex, i) => (
            <g key={i}>
              {p.blink ? (
                <rect x={ex - 22} y={headY + 2} width={44} height={7} rx={3.5} fill="#0B1220" />
              ) : happy ? (
                <path d={`M${ex - 22} ${headY + 12} Q ${ex} ${headY - 18} ${ex + 22} ${headY + 12}`} stroke="#0B1220" strokeWidth={9} fill="none" strokeLinecap="round" />
              ) : (
                <g>
                  <ellipse cx={ex} cy={headY + 4} rx={24} ry={28} fill="#FFFFFF" />
                  <circle cx={ex + 9 * face} cy={headY + 8} r={13} fill="#0B1220" />
                  <circle cx={ex + 13 * face} cy={headY + 2} r={4.5} fill="#FFFFFF" />
                </g>
              )}
              <rect x={ex - 24} y={headY - 46 - brow} width={48} height={11} rx={5.5} fill={look.hair}
                transform={`rotate(${(i ? -1 : 1) * -8 * p.listen} ${ex} ${headY - 40 - brow})`} />
            </g>
          ))}
          <ellipse cx={-74} cy={headY + 50} rx={24} ry={16} fill="#F0647A" opacity={0.5} />
          <ellipse cx={74} cy={headY + 50} rx={24} ry={16} fill="#F0647A" opacity={0.5} />
          {p.mouth > 0.12 ? (
            <g>
              <path d={`M${8 * face - 34} ${headY + 56} L${8 * face + 34} ${headY + 56} Q ${8 * face + 32} ${headY + 70 + 44 * p.mouth} ${8 * face} ${headY + 72 + 44 * p.mouth} Q ${8 * face - 32} ${headY + 70 + 44 * p.mouth} ${8 * face - 34} ${headY + 56} Z`} fill="#5A1A22" />
              <rect x={8 * face - 26} y={headY + 56} width={52} height={10} rx={4} fill="#FFFFFF" />
              <ellipse cx={8 * face} cy={headY + 62 + 34 * p.mouth} rx={18} ry={7 + 6 * p.mouth} fill="#E86A7A" />
            </g>
          ) : (
            <path d={`M${8 * face - 38} ${headY + 54} Q ${8 * face} ${headY + 98} ${8 * face + 38} ${headY + 54} Q ${8 * face} ${headY + 74} ${8 * face - 38} ${headY + 54} Z`} fill="#5A1A22" stroke="#5A1A22" strokeWidth={4} strokeLinejoin="round" />
          )}
        </g>
      </g>
    </g>
  );
};

// ---------- motif shown before the native word: three bouncing dots + ring (no flags) ----------
export const Motif: React.FC<{ cx: number; cy: number; color: string; f: number; beatLen: number }> = ({ cx, cy, color, f, beatLen }) => (
  <g>
    <circle cx={cx} cy={cy} r={92} fill={rgba(color, 0.14)} stroke={rgba(color, 0.55)} strokeWidth={8} strokeDasharray="18 14" transform={`rotate(${f * 2} ${cx} ${cy})`} />
    {[-1, 0, 1].map((i) => {
      const ph = ((f / beatLen) * 2 - i * 0.25) * Math.PI;
      return <circle key={i} cx={cx + i * 52} cy={cy - 18 * Math.max(0, Math.sin(ph))} r={20} fill={mix(color, "#0B1220", 0.15)} />;
    })}
  </g>
);

export const popAt = (f: number, f0: number, len = 7, k = 2.6) => (f >= f0 ? easeOutBack(clamp01((f - f0) / len), k) : 0);
export const _unused = H;
