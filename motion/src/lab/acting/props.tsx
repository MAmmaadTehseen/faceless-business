// acting/props.tsx: scene props (wall clock, train, door, calendar, thermometer, bulb, coins, car, bus, boxes, table,
// chart board, brick wall, bed, campfire) and the furniture an action brings with it (desk + computer, chair, sofa).
// Drawn in code only (own work, see acting/LICENSES.md). Pure functions of (t, props).
import React from "react";
import { clamp01, mix, rgba } from "../kit/core";
import { WALL_Y } from "./sets";

export const PROPS = ["clock", "train", "door", "calendar", "thermometer", "bulb", "coins", "car", "bus", "boxes", "table", "chart",
  "bricks", "bed", "fire", "computer", "phone", "cup", "screen", "rocket", "fountain", "shelf", "newspaper"] as const;

export const WallClock: React.FC<{ x: number; y: number; r: number; mode: string; t: number; u: number }> = ({ x, y, r, mode, t, u }) => {
  // spin: hours fly by (the minute hand turns once a second); tick: a real clock with a ticking second hand
  const m = mode === "spin" ? t * 360 : 90 + t * 0.1;
  const h = mode === "spin" ? 120 + t * 30 : 300 + t * 0.01;
  const sec = Math.floor(t) * 6;
  return (
    <g>
      <circle cx={x + 8} cy={y + 10} r={r} fill={rgba("#000", 0.18)} />
      <circle cx={x} cy={y} r={r} fill="#F5F7FA" stroke="#1B2232" strokeWidth={r * 0.1} />
      {Array.from({ length: 12 }).map((_, i) => <line key={i} x1={x + Math.sin((i * Math.PI) / 6) * r * 0.78} y1={y - Math.cos((i * Math.PI) / 6) * r * 0.78}
        x2={x + Math.sin((i * Math.PI) / 6) * r * 0.88} y2={y - Math.cos((i * Math.PI) / 6) * r * 0.88} stroke="#1B2232" strokeWidth={r * 0.05} strokeLinecap="round" />)}
      <line x1={x} y1={y} x2={x + Math.sin((h * Math.PI) / 180) * r * 0.45} y2={y - Math.cos((h * Math.PI) / 180) * r * 0.45} stroke="#1B2232" strokeWidth={r * 0.09} strokeLinecap="round" />
      <line x1={x} y1={y} x2={x + Math.sin((m * Math.PI) / 180) * r * 0.7} y2={y - Math.cos((m * Math.PI) / 180) * r * 0.7} stroke="#1B2232" strokeWidth={r * 0.06} strokeLinecap="round" />
      {mode !== "spin" ? <line x1={x} y1={y} x2={x + Math.sin((sec * Math.PI) / 180) * r * 0.75} y2={y - Math.cos((sec * Math.PI) / 180) * r * 0.75} stroke="#E03E3E" strokeWidth={r * 0.03} /> : null}
      {mode === "spin" ? [0, 1, 2].map((i) => <path key={i} d={`M${x + r * 1.15} ${y - r * 0.4 + i * r * 0.4} l ${r * 0.25} 0`} stroke={rgba("#F5F7FA", 0.8)} strokeWidth={r * 0.06} strokeLinecap="round"
        transform={`rotate(${(t * 360 + i * 120) % 360} ${x} ${y})`} />) : null}
      <circle cx={x} cy={y} r={r * 0.07} fill="#E03E3E" />
      {u > 0.5 ? <circle cx={x} cy={y} r={r} fill={rgba("#0B1433", 0.15)} /> : null}
    </g>
  );
};

/** a commuter train: mode pass (drives through), arrive (slows to a stop), leave (pulls out), stopped */
export const Train: React.FC<{ w: number; y: number; t: number; dur: number; mode: string; accent: string; u: number; seed: number }> = ({ w, y, t, dur, mode, accent, u, seed }) => {
  const len = 1500, carW = 480;
  const k = clamp01(t / Math.max(0.5, dur));
  let x: number;
  if (mode === "arrive") x = w + 100 - (w + 100 - (w / 2 - len / 2)) * (1 - Math.pow(1 - clamp01(t / Math.min(dur, 2.2)), 2));
  else if (mode === "leave") x = (w / 2 - len / 2) - 1600 * Math.pow(clamp01(t / Math.max(1, dur)), 2);
  else if (mode === "stopped") x = w / 2 - len / 2;
  else x = w + 60 - (w + len + 200) * k;
  const L = clamp01((u - 0.45) / 0.25);
  return (
    <g transform={`translate(${x} ${y})`}>
      {[0, 1, 2].map((c) => (
        <g key={c} transform={`translate(${c * (carW + 10)} 0)`}>
          <rect x={0} y={-260} width={carW} height={250} rx={c === 0 ? 70 : 24} fill="#E9EDF4" />
          <rect x={0} y={-90} width={carW} height={34} fill={accent} />
          {[0, 1, 2, 3].map((i) => (
            <g key={i}>
              <rect x={40 + i * 108} y={-220} width={80} height={90} rx={14} fill={mix("#7FB8E6", "#FFE08A", L)} />
              <circle cx={80 + i * 108} cy={-160} r={18} fill={rgba("#1B2232", 0.55)} />
              <rect x={66 + i * 108} y={-144} width={28} height={14} rx={6} fill={rgba("#1B2232", 0.55)} />
            </g>
          ))}
          <circle cx={70} cy={-6} r={26} fill="#3A4252" /><circle cx={carW - 70} cy={-6} r={26} fill="#3A4252" />
        </g>
      ))}
      <circle cx={30} cy={-60} r={16} fill={mix("#F5F7FA", "#FFE08A", 0.5 + 0.5 * Math.sin(seed))} />
    </g>
  );
};

export const Door: React.FC<{ x: number; base: number; open: number; u: number }> = ({ x, base, open, u }) => (
  <g>
    <rect x={x - 110} y={base - 400} width={220} height={400} fill={mix("#FFE8A6", "#FFF6D6", 0.5)} />
    <rect x={x - 110} y={base - 400} width={220} height={400} fill={rgba("#0B1433", 0.5 * u)} />
    <path d={`M${x - 110} ${base - 400} L${x - 110 + 220 * (1 - 0.8 * open)} ${base - 400 - 30 * open} L${x - 110 + 220 * (1 - 0.8 * open)} ${base + 30 * open} L${x - 110} ${base} Z`} fill="#8B5A2B" />
    <circle cx={x - 110 + 190 * (1 - 0.8 * open)} cy={base - 200} r={10} fill="#FFC300" />
    <rect x={x - 124} y={base - 414} width={248} height={16} fill="#5A3A1A" />
  </g>
);

export const Calendar: React.FC<{ x: number; y: number; t: number; accent: string }> = ({ x, y, t, accent }) => {
  const k = (t * 2.5) % 1;
  return (
    <g>
      <rect x={x - 90} y={y - 100} width={180} height={200} rx={12} fill="#F5F7FA" stroke="#1B2232" strokeWidth={6} />
      <rect x={x - 90} y={y - 100} width={180} height={50} rx={12} fill={accent} />
      {Array.from({ length: 12 }).map((_, i) => <rect key={i} x={x - 70 + (i % 4) * 38} y={y - 30 + Math.floor(i / 4) * 38} width={24} height={24} rx={4} fill={rgba("#1B2232", 0.25)} />)}
      <path d={`M${x - 90} ${y - 50} L${x + 90} ${y - 50} L${x + 90} ${y + 100 - 260 * k} L${x - 90} ${y + 100 - 200 * k} Z`} fill="#FFFFFF" stroke="#C9D3E6" strokeWidth={3} opacity={1 - k * 0.6} />
    </g>
  );
};

export const Thermometer: React.FC<{ x: number; y: number; t: number; dur: number; from: number; to: number }> = ({ x, y, t, dur, from, to }) => {
  const lv = from + (to - from) * clamp01(t / Math.max(0.5, dur * 0.7));
  const hot = clamp01(lv);
  const col = mix("#4FA3E0", "#E03E3E", hot);
  return (
    <g>
      <rect x={x - 34} y={y - 300} width={68} height={320} rx={34} fill="#F5F7FA" stroke="#1B2232" strokeWidth={6} />
      <rect x={x - 16} y={y - 270 + 250 * (1 - lv)} width={32} height={250 * lv + 20} rx={16} fill={col} />
      <circle cx={x} cy={y + 40} r={52} fill={col} stroke="#1B2232" strokeWidth={6} />
      {Array.from({ length: 6 }).map((_, i) => <line key={i} x1={x + 34} y1={y - 260 + i * 46} x2={x + 56} y2={y - 260 + i * 46} stroke="#1B2232" strokeWidth={5} />)}
      {hot > 0.8 ? [0, 1, 2].map((i) => <path key={i} d={`M${x - 40 + i * 40} ${y - 330 - ((t * 60 + i * 20) % 50)} q 10 -16 0 -30`} stroke="#E03E3E" strokeWidth={6} fill="none" strokeLinecap="round" />) : null}
    </g>
  );
};

export const Bulb: React.FC<{ x: number; y: number; t: number; on: number }> = ({ x, y, t, on }) => (
  <g>
    <line x1={x} y1={y - 200} x2={x} y2={y - 70} stroke="#1B2232" strokeWidth={6} />
    {on > 0 ? <circle cx={x} cy={y} r={120 + 10 * Math.sin(t * 6)} fill={rgba("#FFE66D", 0.25 * on)} /> : null}
    <circle cx={x} cy={y} r={60} fill={mix("#DCE3EE", "#FFE66D", on)} stroke="#1B2232" strokeWidth={6} />
    <rect x={x - 26} y={y - 86} width={52} height={36} rx={6} fill="#7A8699" />
  </g>
);

export const Coins: React.FC<{ x: number; base: number; t: number; dur: number; n?: number }> = ({ x, base, t, dur, n = 8 }) => {
  const shown = Math.min(n, 1 + Math.floor((n - 1) * clamp01(t / Math.max(0.5, dur * 0.7))));
  return (
    <g>
      {Array.from({ length: shown }).map((_, i) => (
        <g key={i}><ellipse cx={x} cy={base - i * 22} rx={70} ry={22} fill="#E0A800" /><ellipse cx={x} cy={base - i * 22 - 8} rx={70} ry={22} fill="#FFC300" stroke="#B88A00" strokeWidth={4} /></g>
      ))}
    </g>
  );
};

export const Car: React.FC<{ w: number; y: number; t: number; dur: number; col: string; dir: number; bus?: boolean }> = ({ w, y, t, dur, col, dir, bus = false }) => {
  const len = bus ? 520 : 300;
  const k = clamp01(t / Math.max(0.5, dur));
  const x = dir > 0 ? -len - 50 + (w + len + 100) * k : w + 50 - (w + len + 100) * k;
  return (
    <g transform={`translate(${x} ${y})`}>
      <rect x={0} y={bus ? -230 : -100} width={len} height={bus ? 200 : 70} rx={bus ? 30 : 24} fill={col} />
      {!bus ? <path d={`M${len * 0.2} -100 L${len * 0.32} -160 L${len * 0.7} -160 L${len * 0.82} -100 Z`} fill={col} /> : null}
      {(bus ? [0, 1, 2, 3, 4] : [0, 1]).map((i) => <rect key={i} x={bus ? 30 + i * 96 : len * 0.34 + i * len * 0.18} y={bus ? -200 : -150} width={bus ? 70 : len * 0.15} height={bus ? 70 : 42} rx={8} fill="#BFE6FF" />)}
      <circle cx={len * 0.2} cy={-28} r={bus ? 34 : 30} fill="#1B2232" /><circle cx={len * 0.8} cy={-28} r={bus ? 34 : 30} fill="#1B2232" />
    </g>
  );
};

export const Boxes: React.FC<{ x: number; base: number }> = ({ x, base }) => (
  <g>
    {[[0, 0], [110, 0], [55, -100]].map(([dx, dy], i) => (
      <g key={i}><rect x={x - 100 + dx} y={base - 100 + dy} width={100} height={100} rx={6} fill="#C8915A" stroke="#8B5A2B" strokeWidth={4} /><rect x={x - 62 + dx} y={base - 100 + dy} width={24} height={100} fill="#E6C08A" /></g>
    ))}
  </g>
);

export const Chart: React.FC<{ x: number; base: number; t: number; accent: string; trend: string }> = ({ x, base, t, accent, trend }) => {
  const hs = trend === "down" ? [0.9, 0.7, 0.5, 0.3] : trend === "flat" ? [0.5, 0.55, 0.5, 0.55] : [0.3, 0.5, 0.7, 0.95];
  const g = clamp01(t / 1.2);
  return (
    <g>
      <rect x={x - 6} y={base - 420} width={12} height={420} fill="#5A6478" />
      <rect x={x - 150} y={base - 420} width={300} height={260} rx={10} fill="#F5F7FA" stroke="#1B2232" strokeWidth={6} />
      {hs.map((h, i) => <rect key={i} x={x - 120 + i * 62} y={base - 180 - 200 * h * g} width={44} height={200 * h * g} fill={i === 3 ? accent : "#7FA7D9"} />)}
      <line x1={x - 130} y1={base - 180} x2={x + 130} y2={base - 180} stroke="#1B2232" strokeWidth={5} />
    </g>
  );
};

export const Bricks: React.FC<{ x: number; base: number; w?: number; h?: number }> = ({ x, base, w = 380, h = 520 }) => (
  <g>
    <rect x={x - w / 2} y={base - h} width={w} height={h} fill="#B5543C" />
    {Array.from({ length: Math.floor(h / 40) }).map((_, r) => Array.from({ length: Math.ceil(w / 80) + 1 }).map((__, c) => (
      <rect key={`${r}-${c}`} x={x - w / 2 + c * 80 - (r % 2) * 40} y={base - h + r * 40} width={76} height={36} fill={(r + c) % 3 ? "#C4634A" : "#A94A33"} />
    )))}
    <rect x={x - w / 2 - 20} y={base - h} width={20} height={h} fill={rgba("#000", 0.1)} />
  </g>
);

export const Bed: React.FC<{ x: number; base: number; accent: string }> = ({ x, base, accent }) => (
  <g>
    <rect x={x - 260} y={base - 130} width={520} height={90} rx={20} fill="#F5F7FA" />
    <rect x={x - 60} y={base - 140} width={320} height={110} rx={30} fill={accent} />
    <rect x={x - 280} y={base - 260} width={40} height={260} rx={10} fill="#8B5A2B" />
    <rect x={x + 240} y={base - 160} width={40} height={160} rx={10} fill="#8B5A2B" />
    <ellipse cx={x - 170} cy={base - 140} rx={70} ry={30} fill="#FFFFFF" />
  </g>
);

export const Fire: React.FC<{ x: number; base: number; t: number }> = ({ x, base, t }) => (
  <g>
    {[-40, 0, 40].map((dx, i) => <rect key={i} x={x - 90} y={base - 30} width={180} height={26} rx={12} fill="#7A5634" transform={`rotate(${dx / 3} ${x} ${base})`} />)}
    <g transform={`translate(${x} ${base - 20}) scale(${1 + 0.08 * Math.sin(t * 17)} ${1 + 0.1 * Math.sin(t * 13)})`}>
      <path d="M0 -190 C 80 -110 70 -20 0 0 C -70 -20 -80 -110 0 -190 Z" fill="#FF7B1C" />
      <path d="M0 -110 C 40 -70 36 -10 0 0 C -36 -10 -40 -70 0 -110 Z" fill="#FFE66D" />
    </g>
  </g>
);

/** a small table with things on it (computer, phone, cup) for scenes where the object matters but nobody sits */
export const Table: React.FC<{ x: number; base: number; items: string[]; t: number }> = ({ x, base, items, t }) => (
  <g>
    <rect x={x - 170} y={base - 240} width={340} height={22} rx={8} fill="#8B5A2B" />
    <rect x={x - 150} y={base - 220} width={18} height={220} fill="#6B4423" /><rect x={x + 132} y={base - 220} width={18} height={220} fill="#6B4423" />
    {items.includes("computer") ? <g><rect x={x - 110} y={base - 420} width={220} height={160} rx={10} fill="#1B2232" /><rect x={x - 98} y={base - 408} width={196} height={136} rx={6} fill={mix("#7FD3FF", "#C8F2FF", 0.5 + 0.5 * Math.sin(t * 2))} />
      <rect x={x - 20} y={base - 262} width={40} height={24} fill="#3A4252" /></g> : null}
    {items.includes("phone") ? <g><rect x={x + 60} y={base - 262} width={70} height={20} rx={6} fill="#1B2232" /></g> : null}
    {items.includes("cup") ? <g><path d={`M${x - 150} ${base - 310} L${x - 90} ${base - 310} L${x - 96} ${base - 240} L${x - 144} ${base - 240} Z`} fill="#F5F7FA" />
      <path d={`M${x - 130} ${base - 330} q 10 -20 0 -40`} stroke={rgba("#FFFFFF", 0.6)} strokeWidth={6} fill="none" /></g> : null}
  </g>
);

// ------------------------------------------------------------------------ furniture an action brings (character units)
/** desk + computer (or paper) in front of a seated character; top = desk top y, hx = where the hands rest */
export const Desk: React.FC<{ top: number; hx: number; t: number; what: "computer" | "paper"; night: number }> = ({ top, hx, t, what, night }) => (
  <g>
    <rect x={hx - 90} y={top} width={420} height={30} rx={8} fill="#A0703F" />
    <rect x={hx + 280} y={top + 30} width={30} height={-top - 30} fill="#7A5230" />
    <rect x={hx - 70} y={top + 30} width={340} height={(-top - 30) * 0.45} fill="#8B5E34" />
    {what === "computer" ? (
      <g>
        <rect x={hx - 40} y={top - 16} width={170} height={16} rx={4} fill="#3A4252" />
        <rect x={hx + 150} y={top - 250} width={200} height={170} rx={12} fill="#1B2232" />
        <rect x={hx + 162} y={top - 238} width={176} height={146} rx={6} fill={mix("#BDE9FF", "#7FD3FF", night)} />
        {[0, 1, 2, 3].map((i) => <rect key={i} x={hx + 176} y={top - 222 + i * 30} width={Math.max(0, Math.min(140, ((t * 120 + i * 60) % 260) - i * 10))} height={12} rx={6} fill={rgba("#1B2232", 0.45)} />)}
        <rect x={hx + 236} y={top - 80} width={28} height={80} fill="#3A4252" />
        {night > 0.4 ? <path d={`M${hx + 162} ${top - 238} L${hx - 40} ${top - 420} L${hx - 40} ${top + 40} L${hx + 162} ${top - 92} Z`} fill={rgba("#BDE9FF", 0.12 * night)} /> : null}
      </g>
    ) : (
      <g>
        <rect x={hx - 30} y={top - 8} width={150} height={10} rx={2} fill="#F5F7FA" transform={`rotate(-4 ${hx} ${top})`} />
        <rect x={hx + 150} y={top - 120} width={90} height={110} rx={8} fill="#2E86DE" /><rect x={hx + 160} y={top - 110} width={70} height={90} rx={4} fill="#F5F7FA" />
      </g>
    )}
  </g>
);

export const Chair: React.FC<{ seat: number; sofa?: boolean; accent: string }> = ({ seat, sofa = false, accent }) =>
  sofa ? (
    <g>
      <rect x={-230} y={seat - 300} width={300} height={260} rx={50} fill={mix(accent, "#3A2A5A", 0.5)} />
      <rect x={-250} y={seat - 20} width={520} height={110} rx={40} fill={mix(accent, "#3A2A5A", 0.35)} />
      <rect x={-260} y={seat + 90} width={540} height={-seat - 90} rx={20} fill={mix(accent, "#1A1030", 0.55)} />
    </g>
  ) : (
    <g>
      <rect x={-150} y={seat - 300} width={40} height={300} rx={14} fill="#3A4252" />
      <rect x={-150} y={seat - 10} width={270} height={30} rx={12} fill="#4A5568" />
      <rect x={-20} y={seat + 20} width={20} height={-seat - 40} fill="#2A3040" />
      <rect x={-110} y={-22} width={200} height={14} rx={7} fill="#2A3040" />
    </g>
  );

// ------------------------------------------------------------------------ round 4 props
/** a big wall screen (mission control): a dotted path arcs from a planet towards a moon, a blinking dot travels along it */
export const Screen: React.FC<{ x: number; y: number; w: number; t: number; accent: string }> = ({ x, y, w, t, accent }) => {
  const h = w * 0.5, k = clamp01(t / 3);
  const P = (u: number): [number, number] => [x - w * 0.36 + w * 0.72 * u, y + h * 0.3 - Math.sin(u * Math.PI) * h * 0.5];
  const [dx, dy] = P(0.1 + 0.8 * k);
  return (
    <g>
      <rect x={x - w / 2 - 14} y={y - h / 2 - 14} width={w + 28} height={h + 28} rx={16} fill="#1B2232" />
      <rect x={x - w / 2} y={y - h / 2} width={w} height={h} rx={8} fill="#0A1A33" />
      {Array.from({ length: 7 }).map((_, i) => <line key={i} x1={x - w / 2 + (i + 1) * w / 8} y1={y - h / 2} x2={x - w / 2 + (i + 1) * w / 8} y2={y + h / 2} stroke={rgba("#3FA7FF", 0.15)} strokeWidth={2} />)}
      <circle cx={x - w * 0.36} cy={y + h * 0.3} r={h * 0.16} fill="#2E86DE" /><path d={`M${x - w * 0.42} ${y + h * 0.26} q 20 -14 40 0 q 10 20 -10 30 Z`} fill="#3E9A4C" />
      <circle cx={x + w * 0.36} cy={y + h * 0.3} r={h * 0.08} fill="#C9CFD9" />
      {Array.from({ length: 24 }).map((_, i) => { const [px, py] = P(0.1 + 0.8 * (i / 23)); return <circle key={i} cx={px} cy={py} r={3} fill={rgba("#F5F7FA", i / 23 <= k ? 0.9 : 0.25)} />; })}
      <circle cx={dx} cy={dy} r={9 + 3 * Math.sin(t * 8)} fill={accent} />
    </g>
  );
};

/** a rocket on a far launch pad; mode launch = it rises with a flame after 0.6 s, otherwise it stands */
export const Rocket: React.FC<{ x: number; base: number; t: number; mode: string; k?: number }> = ({ x, base, t, mode, k = 1 }) => {
  const up = mode === "launch" ? Math.pow(Math.max(0, t - 0.6), 2) * 160 : 0;
  return (
    <g>
      <rect x={x - 70 * k} y={base - 520 * k} width={18 * k} height={520 * k} fill="#5A6478" />
      {Array.from({ length: 10 }).map((_, i) => <line key={i} x1={x - 70 * k} y1={base - i * 52 * k} x2={x - 52 * k} y2={base - (i + 1) * 52 * k} stroke="#8E9AAF" strokeWidth={4} />)}
      <g transform={`translate(${x} ${base - up}) scale(${k})`}>
        {mode === "launch" && t > 0.6 ? <path d={`M-30 0 Q 0 ${120 + 30 * Math.sin(t * 30)} 30 0 Z`} fill="#FF9F1C" /> : null}
        {mode === "launch" && t > 0.6 ? Array.from({ length: 6 }).map((_, i) => <circle key={i} cx={(i - 2.5) * 40} cy={up + 10} r={40 + up * 0.08} fill={rgba("#E6E9F0", 0.8)} />) : null}
        <path d="M-36 0 L-36 -380 Q 0 -500 36 -380 L36 0 Z" fill="#F5F7FA" />
        <path d="M-36 -40 L-80 20 L-36 0 Z M36 -40 L80 20 L36 0 Z" fill="#C0392B" />
        <rect x={-36} y={-300} width={72} height={30} fill="#1B2232" /><circle cx={0} cy={-200} r={16} fill="#7FB8E6" />
      </g>
    </g>
  );
};

/** a courtyard fountain (stone basin, rising water) */
export const Fountain: React.FC<{ x: number; base: number; t: number }> = ({ x, base, t }) => (
  <g>
    <ellipse cx={x} cy={base - 20} rx={210} ry={40} fill="#B8A07A" />
    <rect x={x - 210} y={base - 90} width={420} height={70} fill="#C9B38A" /><ellipse cx={x} cy={base - 90} rx={210} ry={36} fill="#5FA8C8" />
    <rect x={x - 22} y={base - 230} width={44} height={140} fill="#C9B38A" /><ellipse cx={x} cy={base - 230} rx={80} ry={18} fill="#B8A07A" />
    {[-1, 1].map((d) => <path key={d} d={`M${x} ${base - 250} q ${d * 70} ${-60 - 6 * Math.sin(t * 9)} ${d * 120} 150`} fill="none" stroke={rgba("#BDE9FF", 0.85)} strokeWidth={8} strokeLinecap="round" />)}
  </g>
);

/** a tall bookshelf full of book spines */
export const Shelf: React.FC<{ x: number; base: number; seed?: number }> = ({ x, base, seed = 0 }) => (
  <g>
    <rect x={x - 170} y={base - 640} width={340} height={640} fill="#6B4423" />
    {[0, 1, 2, 3].map((r) => (
      <g key={r}>
        <rect x={x - 156} y={base - 620 + r * 155} width={312} height={140} fill="#4A2E14" />
        {Array.from({ length: 9 }).map((_, i) => {
          const hh = 100 + ((i * 37 + r * 13 + seed) % 36);
          return <rect key={i} x={x - 150 + i * 34} y={base - 480 + r * 155 - hh} width={28} height={hh} fill={["#C0392B", "#2E86DE", "#3E9A4C", "#F2C14E", "#7E57C2", "#E8833A"][(i + r + seed) % 6]} />;
        })}
      </g>
    ))}
  </g>
);

/** a worktop in front of a standing cook (character units, like Desk): cutting board + onion halves, or a pot on a hob */
export const Worktop: React.FC<{ top: number; hx: number; t: number; what: "board" | "pot" }> = ({ top, hx, t, what }) => (
  <g>
    <rect x={hx - 120} y={top} width={460} height={34} rx={8} fill="#E6E9F0" />
    <rect x={hx - 100} y={top + 34} width={420} height={-top - 34} fill="#7C8BA6" />
    <rect x={hx - 80} y={top + 70} width={170} height={-top - 120} rx={6} fill={rgba("#000", 0.08)} />
    <rect x={hx + 110} y={top + 70} width={170} height={-top - 120} rx={6} fill={rgba("#000", 0.08)} />
    {what === "board" ? (
      <g>
        <rect x={hx - 70} y={top - 18} width={260} height={18} rx={6} fill="#C8915A" />
        <path d={`M${hx + 40} ${top - 18} a 44 44 0 0 1 88 0 Z`} fill="#E8D3A8" stroke="#B98C4E" strokeWidth={5} />
        {[0, 1, 2].map((i) => <rect key={i} x={hx - 50 + i * 26 + ((t * 30) % 6)} y={top - 30} width={16} height={12} rx={4} fill="#F1E2C0" />)}
      </g>
    ) : (
      <g>
        <rect x={hx - 30} y={top - 120} width={200} height={120} rx={14} fill="#4A5568" />
        {[0, 1, 2].map((i) => <path key={i} d={`M${hx + 20 + i * 50} ${top - 130} q ${10 * Math.sin(t * 3 + i)} -30 0 -60`} stroke={rgba("#FFFFFF", 0.5)} strokeWidth={8} fill="none" strokeLinecap="round" />)}
      </g>
    )}
  </g>
);

export const _unused = WALL_Y;

/** simple national flags (stripes, discs, crosses): vertical/horizontal bands, drawn in code */
const BANDS: Record<string, { v?: string[]; h?: string[]; disc?: [string, string]; cross?: [string, string, string?] }> = {
  FRANCE: { v: ["#0055A4", "#FFFFFF", "#EF4135"] }, ITALY: { v: ["#009246", "#FFFFFF", "#CE2B37"] }, IRELAND: { v: ["#169B62", "#FFFFFF", "#FF883E"] }, BELGIUM: { v: ["#1A1A1A", "#FAE042", "#ED2939"] },
  NIGERIA: { v: ["#008751", "#FFFFFF", "#008751"] }, GERMANY: { h: ["#1A1A1A", "#DD0000", "#FFCE00"] }, NETHERLANDS: { h: ["#AE1C28", "#FFFFFF", "#21468B"] }, AUSTRIA: { h: ["#ED2939", "#FFFFFF", "#ED2939"] },
  POLAND: { h: ["#FFFFFF", "#DC143C"] }, INDONESIA: { h: ["#CE1126", "#FFFFFF"] }, UKRAINE: { h: ["#0057B7", "#FFD700"] }, JAPAN: { disc: ["#FFFFFF", "#BC002D"] }, BANGLADESH: { disc: ["#006A4E", "#F42A41"] },
  SWEDEN: { cross: ["#006AA7", "#FECC02"] }, FINLAND: { cross: ["#FFFFFF", "#003580"] }, DENMARK: { cross: ["#C60C30", "#FFFFFF"] },
};
const LEAF = "M0 -62 L12 -38 L30 -48 L24 -16 L44 -30 L48 -18 L66 -20 L56 2 L64 8 L34 32 L38 44 L6 38 L6 66 L-6 66 L-6 38 L-38 44 L-34 32 L-64 8 L-56 2 L-66 -20 L-48 -18 L-44 -30 L-24 -16 L-30 -48 L-12 -38 Z";
export const Flag: React.FC<{ x: number; base: number; top: number; t: number; dir: number; k: number; country: string }> = ({ x, base, top, t, dir, k, country }) => {
  const w = 250 * k, h = 156 * k, b = BANDS[country], sk = 3 * Math.sin(t * 2.6), x0 = dir > 0 ? 8 : -8 - w;
  const bands = b?.v ?? b?.h ?? [];
  return (
    <g transform={`translate(${x} 0)`}>
      <rect x={-7} y={top - 16} width={14} height={base - top + 16} rx={6} fill="#C9CFDA" stroke="#6C7484" strokeWidth={3} /><circle cy={top - 18} r={13} fill="#E0B040" />
      <g transform={`translate(0 ${top}) skewY(${dir * sk})`}>
        {country === "CANADA" ? (
          <g><rect x={x0} width={w} height={h} fill="#FFFFFF" /><rect x={x0} width={w * 0.25} height={h} fill="#D80621" /><rect x={x0 + w * 0.75} width={w * 0.25} height={h} fill="#D80621" /><path d={LEAF} transform={`translate(${x0 + w / 2} ${h / 2}) scale(${0.95 * k})`} fill="#D80621" /></g>
        ) : b?.disc ? <g><rect x={x0} width={w} height={h} fill={b.disc[0]} /><circle cx={x0 + w / 2} cy={h / 2} r={h * 0.3} fill={b.disc[1]} /></g>
          : b?.cross ? <g><rect x={x0} width={w} height={h} fill={b.cross[0]} /><rect x={x0 + w * 0.3} width={h * 0.2} height={h} fill={b.cross[1]} /><rect x={x0} y={h * 0.4} width={w} height={h * 0.2} fill={b.cross[1]} /></g>
            : bands.map((c, i) => b?.v ? <rect key={i} x={x0 + (w / bands.length) * i} width={w / bands.length + 1} height={h} fill={c} /> : <rect key={i} x={x0} y={(h / bands.length) * i} width={w} height={h / bands.length + 1} fill={c} />)}
        <rect x={x0} width={w} height={h} fill="none" stroke="#0B1220" strokeWidth={4} opacity={0.5} />
      </g>
    </g>
  );
};
