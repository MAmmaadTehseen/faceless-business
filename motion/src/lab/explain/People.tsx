// explain/People.tsx: two clean white-line people acting one everyday moment (pose presets).
// Pure function of (frame, props). x = body centre, ground = feet line, h = full height, dir = facing (+1 right).
import React from "react";
import { clamp01, easeInOutCubic, rgba } from "../kit/core";

export type Pose = "stand" | "wave" | "handshake" | "talk" | "listen" | "give" | "sit" | "walk";
type P = [number, number];
const seg = (o: P, a: number, l: number, dir: number): P => [o[0] + Math.sin(a) * l * dir, o[1] + Math.cos(a) * l];

/** arm reach (px) for a pose: used to bring two people together for a handshake / give */
export const reach = (pose: Pose, h: number): number =>
  pose === "handshake" ? 0.17 * h * Math.sin(1.15) + 0.16 * h * Math.sin(1.55) : pose === "give" ? 0.17 * h * Math.sin(1.25) + 0.16 * h * Math.sin(1.5) : 0;

export const Person: React.FC<{ x: number; ground: number; h: number; dir: 1 | -1; pose: Pose; t: number; color?: string; accent: string; lf: number }> = ({
  x, ground, h, dir, pose, t, color = "#F5F7FA", accent, lf,
}) => {
  const sw = Math.max(8, 0.03 * h);
  const breathe = 0.004 * h * Math.sin(t * 2.2);
  const sit = pose === "sit";
  const hipY = sit ? ground - 0.29 * h : ground - 0.47 * h;
  const walk = pose === "walk";
  const ph = t * 6.5;
  // legs: [upper, lower] angles from straight down, + = facing direction
  const legs: [number, number][] = sit
    ? [[Math.PI / 2, -Math.PI / 2 + 0.02], [Math.PI / 2 - 0.08, -Math.PI / 2 + 0.1]]
    : walk
      ? [[0.42 * Math.sin(ph), -0.5 * Math.max(0, -Math.sin(ph))], [-0.42 * Math.sin(ph), -0.5 * Math.max(0, Math.sin(ph))]]
      : [[0.09, -0.02], [-0.09, 0.02]];
  const hip: P = [x, hipY + (walk ? -0.01 * h * Math.abs(Math.cos(ph)) : 0)];
  const lean = pose === "listen" ? 0.05 : pose === "talk" ? 0.03 : pose === "handshake" || pose === "give" ? 0.06 : 0;
  const torso = 0.31 * h;
  const neck: P = [hip[0] + Math.sin(lean) * torso * dir, hip[1] - Math.cos(lean) * torso + breathe];
  const nod = pose === "listen" ? 0.012 * h * Math.max(0, Math.sin(t * 3.2)) : 0;
  const head: P = [neck[0] + 0.02 * h * dir, neck[1] - 0.1 * h + nod];
  // arms: [upper, fore] angles from straight down for (front arm, back arm)
  let front: [number, number] = [0.14, 0.22], back: [number, number] = [-0.12, -0.05];
  if (walk) { front = [-0.38 * Math.sin(ph), -0.2 + 0.2 * Math.sin(ph)]; back = [0.38 * Math.sin(ph), 0.2 * Math.sin(ph) + 0.1]; }
  if (pose === "wave") front = [2.55, 2.55 + 0.45 * Math.sin(t * 9)];
  if (pose === "handshake") front = [1.15, 1.55 + 0.1 * Math.sin(t * 10)];
  if (pose === "give") front = [1.25, 1.5];
  if (pose === "talk") front = [0.55 + 0.18 * Math.sin(t * 4), 1.35 + 0.3 * Math.sin(t * 5.3)];
  if (pose === "listen") { front = [0.25, 2.7]; }
  if (sit) { front = [0.5, 1.2]; back = [0.2, 1.0]; }
  const shoulder: P = [neck[0], neck[1] + 0.03 * h];
  const armPts = (a: [number, number]) => { const e = seg(shoulder, a[0], 0.17 * h, dir); const hd = seg(e, a[1], 0.16 * h, dir); return [e, hd] as [P, P]; };
  const legPts = (a: [number, number]) => { const k = seg(hip, a[0], 0.25 * h, dir); const f = seg(k, a[0] + a[1], 0.24 * h, dir); return [k, f] as [P, P]; };
  const [fe, fh] = armPts(front), [be, bh] = armPts(back);
  const [k1, f1] = legPts(legs[0]), [k2, f2] = legPts(legs[1]);
  const line = (pts: P[], c = color, o = 1) => (
    <polyline points={pts.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ")} fill="none" stroke={c} strokeOpacity={o}
      strokeWidth={sw} strokeLinecap="round" strokeLinejoin="round" />
  );
  const hr = 0.075 * h;
  return (
    <g>
      {sit && (
        <g stroke={rgba(color, 0.55)} strokeWidth={sw * 0.7} strokeLinecap="round" fill="none">
          <line x1={x - 0.12 * h * dir} y1={hipY + 0.01 * h} x2={x + 0.2 * h * dir} y2={hipY + 0.01 * h} />
          <line x1={x - 0.12 * h * dir} y1={hipY + 0.01 * h} x2={x - 0.12 * h * dir} y2={ground} />
          <line x1={x + 0.2 * h * dir} y1={hipY + 0.01 * h} x2={x + 0.2 * h * dir} y2={ground} />
          <line x1={x - 0.12 * h * dir} y1={hipY + 0.01 * h} x2={x - 0.15 * h * dir} y2={hipY - 0.3 * h} />
        </g>
      )}
      <ellipse cx={x} cy={ground + 6} rx={0.16 * h} ry={0.022 * h} fill={rgba(accent, 0.28)} />
      {line([bh, be, shoulder], color, 0.55)}
      {line([f2, k2, hip], color, 0.55)}
      {line([hip, neck])}
      {line([f1, k1, hip])}
      {line([shoulder, fe, fh])}
      <circle cx={head[0]} cy={head[1]} r={hr} fill="none" stroke={color} strokeWidth={sw} />
      {pose === "talk" && [0, 1, 2].map((i) => {
        const a = clamp01(((lf / 30) * 2.2 + i * 0.33) % 1);
        const r = hr * (1.5 + 0.7 * i);
        return (
          <path key={i} d={`M ${head[0] + dir * r * 0.55} ${head[1] - r * 0.5} A ${r} ${r} 0 0 ${dir > 0 ? 1 : 0} ${head[0] + dir * r * 0.55} ${head[1] + r * 0.5}`}
            fill="none" stroke={accent} strokeOpacity={0.9 * (1 - a)} strokeWidth={sw * 0.6} strokeLinecap="round" />
        );
      })}
      {pose === "give" && <rect x={fh[0] - 0.05 * h + dir * 0.02 * h} y={fh[1] - 0.09 * h} width={0.1 * h} height={0.08 * h} rx={0.012 * h}
        fill={accent} stroke={color} strokeWidth={sw * 0.5} />}
      {walk && [0, 1, 2].map((i) => {
        const u = ((lf / 30) * 1.6 + i / 3) % 1;
        return <line key={i} x1={x - dir * (0.1 * h + u * 0.4 * h)} y1={ground + 0.03 * h} x2={x - dir * (0.16 * h + u * 0.4 * h)} y2={ground + 0.03 * h}
          stroke={rgba(color, 0.35 * (1 - u))} strokeWidth={sw * 0.6} strokeLinecap="round" />;
      })}
    </g>
  );
};

/** Two people facing each other; a handshake/give brings them close enough for hands to meet. */
export const People: React.FC<{ left: Pose; right: Pose; xl: number; xr: number; ground: number; h: number; lf: number; accent: string }> = ({
  left, right, xl, xr, ground, h, lf, accent,
}) => {
  const t = lf / 30;
  const gap = xr - xl;
  const need = (left === "handshake" && right === "handshake") || left === "give" || right === "give"
    ? Math.max(0, gap / 2 - (reach(left, h) + reach(right, h)) / 2 - 0.02 * h) : 0;
  const k = easeInOutCubic(clamp01(lf / 14));
  return (
    <g>
      <line x1={xl - 0.3 * h} y1={ground + 0.03 * h} x2={xr + 0.3 * h} y2={ground + 0.03 * h} stroke={rgba("#F5F7FA", 0.18)} strokeWidth={4} strokeLinecap="round" />
      <Person x={xl + need * k} ground={ground} h={h} dir={1} pose={left} t={t} accent={accent} lf={lf} />
      <Person x={xr - need * k} ground={ground} h={h} dir={-1} pose={right} t={t + 0.7} accent={accent} lf={lf} />
    </g>
  );
};
