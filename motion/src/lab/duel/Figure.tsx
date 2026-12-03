// duel/Figure.tsx: a whole, flat-shaded person with real walk and run cycles.
// x = body centre, ground = feet line, h = full height. Pose is a pure function of (phase, mv).
import React from "react";
import { mix, rgba } from "../kit/core";

type P = [number, number];
const rot = (a: number, l: number): P => [Math.sin(a) * l, Math.cos(a) * l];   // angle 0 = straight down

export const Figure: React.FC<{
  x: number; ground: number; h: number; colour: string; gait: "run" | "walk"; ph: number; mv: number;
  wetTop: number; wetFront: number; frame: number; seed: number; hair?: string; skin?: string;
}> = ({ x, ground, h, colour, gait, ph, mv, wetTop, wetFront, frame, seed, hair = "#2B1D16", skin = "#C98E6B" }) => {
  const u = h / 8;
  const run = gait === "run";
  const amp = (run ? 0.85 : 0.42) * mv;
  const lean = (run ? 0.2 : 0.04) * mv;
  const thighL = 2.05 * u, shinL = 2.0 * u, upperA = 1.45 * u, foreA = 1.35 * u;
  const leg = (p: number) => {
    const th = amp * Math.sin(p) + (run ? 0.12 * mv : 0);
    const knee = (run ? 0.25 + 1.5 * Math.max(0, Math.cos(p)) : 0.08 + 0.55 * Math.max(0, Math.cos(p))) * mv;
    const k = rot(th, thighL);
    const a = rot(th - knee, shinL);
    return { knee: k, foot: [k[0] + a[0], k[1] + a[1]] as P, footA: th - knee };
  };
  const arm = (p: number) => {
    const sh = -(run ? 0.75 : 0.38) * mv * Math.sin(p);
    const el = (run ? 1.5 : 0.25) * mv + 0.12;
    const e = rot(sh, upperA);
    const hnd = rot(sh + el, foreA);
    return { el: e, hand: [e[0] + hnd[0], e[1] + hnd[1]] as P };
  };
  const L1 = leg(ph), L2 = leg(ph + Math.PI);
  const A1 = arm(ph), A2 = arm(ph + Math.PI);
  // the lowest foot stands on the ground; a little bob comes for free from the leg geometry
  const low = Math.max(L1.foot[1], L2.foot[1]);
  const flight = run ? Math.max(0, Math.sin(2 * ph)) * 0.18 * u * mv : 0;
  const hip: P = [x, ground - low - 0.18 * u - flight];
  const torso = 2.55 * u;
  const sh: P = [hip[0] + Math.sin(lean) * torso, hip[1] - Math.cos(lean) * torso];
  const head: P = [sh[0] + Math.sin(lean) * 0.95 * u, sh[1] - Math.cos(lean) * 0.95 * u];
  const pt = (o: P, d: P): string => `${o[0] + d[0]},${o[1] + d[1]}`;
  const jacket = colour, jacketD = mix(colour, "#101826", 0.35), jacketL = mix(colour, "#FFFFFF", 0.22);
  const trous = "#2A3346", trousD = "#1B2232", shoe = "#151A24";
  const limbW = 0.62 * u, armW = 0.48 * u;
  const water = "#0B1E3A";
  const LegG: React.FC<{ L: ReturnType<typeof leg>; back: boolean }> = ({ L, back }) => {
    const k: P = [hip[0] + L.knee[0], hip[1] + L.knee[1]];
    const f: P = [hip[0] + L.foot[0], hip[1] + L.foot[1]];
    const c = back ? trousD : trous;
    const toe: P = [f[0] + Math.cos(L.footA) * 0.55 * u, f[1] - Math.sin(L.footA) * 0.55 * u * 0.4];
    return (
      <g>
        <polyline points={`${hip[0]},${hip[1]} ${k[0]},${k[1]} ${f[0]},${f[1]}`} fill="none" stroke={c} strokeWidth={limbW}
          strokeLinecap="round" strokeLinejoin="round" />
        {!back && <polyline points={`${hip[0]},${hip[1]} ${k[0]},${k[1]}`} stroke={rgba(water, 0.55 * wetFront)} strokeWidth={limbW}
          strokeLinecap="round" />}
        <line x1={f[0] - 0.12 * u} y1={f[1]} x2={toe[0]} y2={toe[1]} stroke={back ? "#0E121A" : shoe} strokeWidth={0.42 * u} strokeLinecap="round" />
      </g>
    );
  };
  const ArmG: React.FC<{ A: ReturnType<typeof arm>; back: boolean }> = ({ A, back }) => {
    const e: P = [sh[0] + A.el[0], sh[1] + A.el[1]];
    const hd: P = [sh[0] + A.hand[0], sh[1] + A.hand[1]];
    return (
      <g>
        <polyline points={`${sh[0]},${sh[1] + 0.1 * u} ${e[0]},${e[1]} ${hd[0]},${hd[1]}`} fill="none" stroke={back ? jacketD : jacket}
          strokeWidth={armW} strokeLinecap="round" strokeLinejoin="round" />
        {!back && <polyline points={`${sh[0]},${sh[1] + 0.1 * u} ${e[0]},${e[1]}`} fill="none" stroke={rgba(water, 0.5 * wetTop)}
          strokeWidth={armW} strokeLinecap="round" />}
        <circle cx={hd[0]} cy={hd[1]} r={0.24 * u} fill={back ? mix(skin, "#000", 0.25) : skin} />
      </g>
    );
  };
  // torso: a rounded jacket from hip to shoulder, leaning
  const tw = 0.95 * u;
  const ang = (lean * 180) / Math.PI;
  const drops = [0, 1, 2, 3, 4, 5].map((i) => {
    const per = 14 + i * 3;
    const a = ((frame + seed * 7 + i * 5) % per) / per;
    return { x: head[0] + ((i % 3) - 1) * 0.55 * u, y: head[1] + 0.4 * u + a * 1.6 * u, o: (1 - a) * Math.min(1, wetTop * 2) };
  });
  return (
    <g>
      <ellipse cx={x} cy={ground + 2} rx={1.15 * u} ry={0.18 * u} fill="rgba(0,0,0,0.35)" />
      <LegG L={L2} back />
      <ArmG A={A2} back />
      <g transform={`rotate(${ang} ${hip[0]} ${hip[1]})`}>
        <rect x={hip[0] - tw} y={hip[1] - torso - 0.15 * u} width={2 * tw} height={torso + 0.5 * u} rx={0.55 * u} fill={jacket} />
        <rect x={hip[0] + tw * 0.25} y={hip[1] - torso - 0.05 * u} width={tw * 0.7} height={torso + 0.3 * u} rx={0.4 * u} fill={jacketD} opacity={0.55} />
        <rect x={hip[0] - tw * 0.85} y={hip[1] - torso} width={tw * 0.35} height={torso * 0.8} rx={0.2 * u} fill={jacketL} opacity={0.5} />
        {/* front of the jacket darkens with the front water, shoulders with the top water */}
        <rect x={hip[0] + tw * 0.1} y={hip[1] - torso - 0.1 * u} width={tw * 0.9} height={torso + 0.4 * u} rx={0.5 * u} fill={rgba(water, 0.82 * wetFront)} />
        <rect x={hip[0] - tw} y={hip[1] - torso - 0.15 * u} width={2 * tw} height={0.75 * u} rx={0.4 * u} fill={rgba(water, 0.82 * wetTop)} />
        <line x1={hip[0] - 0.05 * u} y1={hip[1] - torso + 0.3 * u} x2={hip[0] - 0.05 * u} y2={hip[1] + 0.2 * u} stroke={jacketD} strokeWidth={0.08 * u} />
        {/* hood */}
        <path d={`M ${hip[0] - 0.75 * u} ${hip[1] - torso + 0.1 * u} q ${-0.1 * u} ${-0.8 * u} ${0.75 * u} ${-0.9 * u} q ${0.85 * u} ${0.1 * u} ${0.75 * u} ${0.9 * u} z`} fill={jacketD} />
      </g>
      {/* head */}
      <circle cx={head[0]} cy={head[1]} r={0.62 * u} fill={skin} />
      <path d={`M ${head[0] - 0.64 * u} ${head[1] - 0.05 * u} a ${0.64 * u} ${0.64 * u} 0 0 1 ${1.28 * u} 0 q ${-0.5 * u} ${-0.2 * u} ${-0.75 * u} ${0.05 * u} z`} fill={mix(hair, water, 0.5 * wetTop)} />
      <circle cx={head[0] + 0.34 * u} cy={head[1] + 0.06 * u} r={0.08 * u} fill="#111" />
      <path d={`M ${head[0] + 0.2 * u} ${head[1] + 0.32 * u} q ${0.15 * u} ${0.08 * u} ${0.3 * u} 0`} stroke="#5A2F22" strokeWidth={0.06 * u} fill="none" />
      <circle cx={head[0] + 0.62 * u} cy={head[1] + 0.12 * u} r={0.1 * u} fill={mix(skin, "#000", 0.1)} />
      <LegG L={L1} back={false} />
      <ArmG A={A1} back={false} />
      {drops.map((d, i) => d.o > 0.02 && <ellipse key={i} cx={d.x} cy={d.y} rx={0.1 * u} ry={0.2 * u} fill={rgba("#BFE3FF", 0.8 * d.o)} />)}
    </g>
  );
};
