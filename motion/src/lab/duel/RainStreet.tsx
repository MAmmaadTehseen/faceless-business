// duel/RainStreet.tsx: environment "rain-street" (night street, two sidewalks, a road, vertical rain, shelters).
// Layers are split so the Duel composition can put figures between them: <RainBack>, <RainFront>.
// Everything is periodic in `frames`, so frame 0 == frame N (seamless loop).
import React from "react";
import { W, H, mix, rand, rgba } from "../kit/core";

export type EnvProps = { f: number; N: number; seed: string; lanes: { A: { ground: number; h: number }; B: { ground: number; h: number } }; shelterX: number; tints?: [string, string] };

const SKY = ["#121A2E", "#24324F", "#3B4B6B"];

const Shelter: React.FC<{ x: number; ground: number; s: number; tint: string }> = ({ x, ground, s, tint }) => {
  const top = ground - 360 * s;
  return (
    <g>
      <rect x={x} y={top + 30 * s} width={W - x + 40} height={ground - top - 30 * s} fill={rgba("#9FC4E8", 0.12)} />
      <rect x={x + 16 * s} y={top + 50 * s} width={8 * s} height={ground - top - 50 * s} fill="#4A5874" />
      <rect x={W - 30} y={top + 50 * s} width={8 * s} height={ground - top - 50 * s} fill="#4A5874" />
      <path d={`M ${x - 40 * s} ${top + 56 * s} L ${x + 10 * s} ${top} L ${W + 20} ${top} L ${W + 20} ${top + 56 * s} Z`} fill={tint} />
      <rect x={x - 40 * s} y={top + 50 * s} width={W - x + 80} height={12 * s} fill={mix(tint, "#000", 0.35)} />
      <rect x={x + 30 * s} y={top + 70 * s} width={W - x} height={6 * s} fill={rgba("#FFE7A8", 0.85)} />
      <rect x={x + 30 * s} y={top + 76 * s} width={W - x} height={ground - top - 76 * s} fill={rgba("#FFD27A", 0.08)} />
    </g>
  );
};

export const RainBack: React.FC<EnvProps> = ({ f, N, seed, lanes, shelterX, tints }) => {
  const gA = lanes.A.ground, gB = lanes.B.ground;
  const far = Array.from({ length: 14 }, (_, i) => ({
    x: i * 84 - 20 + rand(seed, i, 1) * 20, w: 70 + rand(seed, i, 2) * 40, h: 140 + rand(seed, i, 3) * 200,
  }));
  const near = Array.from({ length: 6 }, (_, i) => ({ x: i * 190 - 30, w: 182, h: 300 + rand(seed, i, 9) * 160 }));
  const fl = 0.5 + 0.5 * Math.sin((2 * Math.PI * f * 3) / N);
  return (
    <g>
      <defs>
        <linearGradient id="dsky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={SKY[0]} /><stop offset="0.5" stopColor={SKY[1]} /><stop offset="1" stopColor={SKY[2]} />
        </linearGradient>
        <linearGradient id="droad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#1A2233" /><stop offset="1" stopColor="#252F44" />
        </linearGradient>
        <linearGradient id="dnear" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#2A3550" /><stop offset="1" stopColor="#1C2539" />
        </linearGradient>
      </defs>
      <rect x={0} y={0} width={W} height={gA} fill="url(#dsky)" />
      {/* clouds */}
      {[0, 1, 2, 3, 4].map((i) => (
        <ellipse key={i} cx={((i * 260 + (f / N) * 1080) % 1400) - 160} cy={110 + i * 46} rx={260} ry={46} fill={rgba("#0A1020", 0.35)} />
      ))}
      {/* far skyline */}
      {far.map((b, i) => (
        <g key={i}>
          <rect x={b.x} y={gA - 170 - b.h} width={b.w} height={b.h + 10} fill="#18223A" />
          {Array.from({ length: Math.floor(b.h / 34) }, (_, r) => [0, 1, 2].map((c) => rand(seed, i, r, c) > 0.62 && (
            <rect key={`${r}-${c}`} x={b.x + 10 + c * (b.w - 20) / 3} y={gA - 160 - b.h + 16 + r * 34} width={12} height={16}
              fill={rgba("#FFD58A", 0.35 + 0.3 * rand(seed, i, r, c, 7))} />
          )))}
        </g>
      ))}
      {/* near facades with lit shop windows */}
      {near.map((b, i) => (
        <g key={i}>
          <rect x={b.x} y={gA - 30 - b.h} width={b.w} height={b.h + 30} fill="url(#dnear)" stroke="#121827" strokeWidth={4} />
          {[0, 1, 2].map((r) => [0, 1].map((c) => (
            <rect key={`${r}${c}`} x={b.x + 24 + c * 76} y={gA - b.h + 10 + r * 70} width={54} height={44} rx={4}
              fill={rand(seed, i, r, c, 3) > 0.45 ? rgba("#FFCF7A", 0.55) : "#141B2B"} />
          )))}
          <rect x={b.x + 14} y={gA - 140} width={b.w - 28} height={110} rx={6} fill={rgba(i % 2 ? "#FF9F6B" : "#7FD3FF", 0.28 + 0.06 * fl)} />
          <rect x={b.x + 14} y={gA - 150} width={b.w - 28} height={12} fill={i % 2 ? "#B0503A" : "#2E6E9A"} />
        </g>
      ))}
      {/* far sidewalk (lane A) */}
      <rect x={0} y={gA - 30} width={W} height={70} fill="#4A556E" />
      <rect x={0} y={gA - 30} width={W} height={4} fill="#6B7894" />
      {Array.from({ length: 12 }, (_, i) => <rect key={i} x={i * 96} y={gA - 30} width={3} height={70} fill="#3C465C" />)}
      <rect x={0} y={gA + 40} width={W} height={14} fill="#7A86A0" />
      {/* road */}
      <rect x={0} y={gA + 54} width={W} height={gB - gA - 110} fill="url(#droad)" />
      {Array.from({ length: 6 }, (_, i) => <rect key={i} x={i * 200 + 30} y={(gA + gB) / 2 - 6} width={110} height={10} fill={rgba("#E8E2C0", 0.6)} />)}
      {/* wet reflections of the shop lights on the road */}
      {near.map((b, i) => (
        <rect key={i} x={b.x + 40} y={gA + 60} width={b.w - 80} height={(gB - gA - 120) * 0.8} fill={rgba(i % 2 ? "#FF9F6B" : "#7FD3FF", 0.08)} />
      ))}
      {/* near sidewalk (lane B) */}
      <rect x={0} y={gB - 56} width={W} height={14} fill="#7A86A0" />
      <rect x={0} y={gB - 42} width={W} height={100} fill="#56627C" />
      {Array.from({ length: 10 }, (_, i) => <rect key={i} x={i * 120} y={gB - 42} width={4} height={100} fill="#465169" />)}
      <Shelter x={shelterX} ground={gA + 10} s={lanes.A.h * 1.22 / 360} tint={tints ? tints[0] : "#3E5A86"} />
      <Shelter x={shelterX} ground={gB + 14} s={lanes.B.h * 1.22 / 360} tint={tints ? tints[1] : "#3E5A86"} />
    </g>
  );
};

/** Rain, splashes and the foreground (gutter, puddles, reflections). Drawn above the figures. */
export const RainFront: React.FC<EnvProps & { reflect?: React.ReactNode }> = ({ f, N, seed, lanes, shelterX, reflect }) => {
  const gA = lanes.A.ground, gB = lanes.B.ground;
  const drops = Array.from({ length: 170 }, (_, i) => {
    const layer = rand(seed, i, 4) < 0.55 ? 0 : 1;
    const cycles = layer ? 7 + Math.floor(rand(seed, i, 5) * 3) : 4 + Math.floor(rand(seed, i, 5) * 2);
    const y = ((rand(seed, i, 6) + (cycles * f) / N) % 1) * (H + 200) - 100;
    return { x: rand(seed, i, 7) * W, y, len: layer ? 64 : 38, w: layer ? 3 : 2, o: layer ? 0.5 : 0.28 };
  });
  const sA = lanes.A.h * 1.22 / 360, sB = lanes.B.h * 1.22 / 360;
  const roofA = gA + 10 - 360 * sA + 50 * sA, roofB = gB + 14 - 360 * sB + 50 * sB;
  const dry = (x: number, y: number) => x > shelterX - 30 && ((y > roofA && y < gA + 20) || (y > roofB && y < gB + 20));
  const splashes = Array.from({ length: 36 }, (_, i) => {
    const per = 12 + Math.floor(rand(seed, i, 11) * 10);
    const nPer = Math.max(1, Math.round(N / per));
    const a = (((f * nPer) / N + rand(seed, i, 12)) % 1);
    const lane = i % 3;
    const gy = lane === 0 ? gA + 6 : lane === 1 ? gB + 10 : gB + 90 + rand(seed, i, 14) * (H - gB - 110);
    return { x: rand(seed, i, 13) * (shelterX - 60), y: gy, a };
  });
  const rip = Array.from({ length: 10 }, (_, i) => ({
    x: 120 + rand(seed, i, 21) * 840, y: gB + 110 + rand(seed, i, 22) * (H - gB - 140), a: ((f * Math.max(1, Math.round(N / 24))) / N + rand(seed, i, 23)) % 1,
  }));
  return (
    <g>
      {/* foreground: gutter and a wide puddle that mirrors the near lane */}
      <rect x={0} y={gB + 58} width={W} height={H - gB - 58} fill="#1D2538" />
      <rect x={0} y={gB + 58} width={W} height={18} fill="#384360" />
      <g opacity={0.5} transform={`translate(0 ${2 * (gB + 70)}) scale(1 -1)`}>{reflect}</g>
      <rect x={0} y={gB + 76} width={W} height={H - gB - 76} fill="url(#dpud)" />
      <defs>
        <linearGradient id="dpud" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#1D2538" stopOpacity={0.2} /><stop offset="0.5" stopColor="#151C2C" stopOpacity={0.7} />
          <stop offset="1" stopColor="#0E1420" stopOpacity={0.95} />
        </linearGradient>
      </defs>
      {[0, 1, 2, 3].map((i) => <rect key={i} x={i * 300 - 40} y={gB + 100 + i * 80} width={420} height={8} rx={4} fill={rgba("#9FC4E8", 0.12)} />)}
      {rip.map((r, i) => (
        <ellipse key={i} cx={r.x} cy={r.y} rx={10 + 60 * r.a} ry={3 + 14 * r.a} fill="none" stroke={rgba("#BFE3FF", 0.4 * (1 - r.a))} strokeWidth={3} />
      ))}
      {drops.map((d, i) => !dry(d.x, d.y) && (
        <line key={i} x1={d.x} y1={d.y} x2={d.x} y2={d.y + d.len} stroke={rgba("#CFE6FF", d.o)} strokeWidth={d.w} strokeLinecap="round" />
      ))}
      {splashes.map((s, i) => s.a < 0.45 && (
        <g key={i} opacity={1 - s.a / 0.45}>
          <ellipse cx={s.x} cy={s.y} rx={6 + 30 * s.a} ry={2 + 6 * s.a} fill="none" stroke={rgba("#CFE6FF", 0.6)} strokeWidth={2.5} />
          <circle cx={s.x - 12 * s.a * 2} cy={s.y - 18 * Math.sin(Math.PI * s.a / 0.45)} r={2.5} fill={rgba("#CFE6FF", 0.7)} />
          <circle cx={s.x + 12 * s.a * 2} cy={s.y - 16 * Math.sin(Math.PI * s.a / 0.45)} r={2.5} fill={rgba("#CFE6FF", 0.7)} />
        </g>
      ))}
      <rect x={0} y={0} width={W} height={H} fill={rgba("#0A1224", 0.08)} />
    </g>
  );
};

export const ENVS: Record<string, { Back: React.FC<EnvProps>; Front: React.FC<EnvProps & { reflect?: React.ReactNode }> }> = {
  "rain-street": { Back: RainBack, Front: RainFront },
};
