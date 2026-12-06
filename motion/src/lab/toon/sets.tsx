// toon/sets.tsx: fixed backgrounds per series (3 sets each) + weather. Drawn in world space (1080x1920, with margin
// for camera shake). Back = behind everyone; Front = small foreground details drawn over the cast.
import React from "react";

type SP = { set: string; weather: string; frame: number; pal: Record<string, string> };
const OL = 6;

const wave = (y: number, amp: number, len: number, ph: number, x0 = -80, x1 = 1160): string => {
  let d = `M ${x0} ${y}`;
  for (let x = x0; x <= x1; x += 20) d += ` L ${x} ${(y + amp * Math.sin((x / len) * Math.PI * 2 + ph)).toFixed(1)}`;
  return d;
};

// ------------------------------------------------------------------ Crab Watch
const SeaSky: React.FC<SP & { horizon: number }> = ({ weather, frame, pal, horizon }) => {
  const rain = weather === "rain", sunset = weather === "sunset";
  const top = rain ? "#7E8C9A" : sunset ? "#F08A5D" : pal.sky_top;
  const bot = rain ? "#B5C0C9" : sunset ? "#FFD3A0" : pal.sky_bottom;
  const sea = rain ? "#4E7186" : sunset ? "#6A5A8E" : pal.sea;
  const seaDeep = rain ? "#3D5A6C" : sunset ? "#4E4272" : pal.sea_deep;
  const cloud = rain ? "#8D99A5" : sunset ? "#FFC6A0" : "#FFFFFF";
  const drift = (frame * 0.35) % 1400;
  return (
    <g>
      <defs>
        <linearGradient id="tsky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={top} />
          <stop offset="1" stopColor={bot} />
        </linearGradient>
        <linearGradient id="tsea" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={seaDeep} />
          <stop offset="1" stopColor={sea} />
        </linearGradient>
      </defs>
      <rect x={-100} y={-100} width={1280} height={horizon + 100} fill="url(#tsky)" />
      {!rain && (sunset
        ? <circle cx={300} cy={horizon - 30} r={110} fill="#FFE2A6" opacity={0.95} />
        : <><circle cx={230} cy={330} r={120} fill="#FFF3C4" opacity={0.5} /><circle cx={230} cy={330} r={84} fill="#FFF3C4" /></>)}
      {[[160, 520, 1.0], [700, 300, 1.3], [1100, 640, 0.8]].map(([x, y, s], i) => {
        const cx = ((x + drift * (0.6 + i * 0.2)) % 1400) - 160;
        return (
          <g key={i} transform={`translate(${cx},${y}) scale(${s})`} opacity={rain ? 0.95 : 0.9}>
            <ellipse cx={0} cy={0} rx={110} ry={34} fill={cloud} />
            <circle cx={-40} cy={-20} r={44} fill={cloud} />
            <circle cx={24} cy={-34} r={56} fill={cloud} />
          </g>
        );
      })}
      {rain && <rect x={-100} y={-100} width={1280} height={horizon + 100} fill="#6B7884" opacity={0.25} />}
      <rect x={-100} y={horizon} width={1280} height={2100 - horizon} fill="url(#tsea)" />
      {[0, 1, 2, 3].map((i) => (
        <path key={i} d={wave(horizon + 40 + i * 70, 5 + i * 2, 160 + i * 40, frame * (0.05 + i * 0.015) + i)} fill="none"
          stroke={pal.foam} strokeOpacity={0.35 + i * 0.1} strokeWidth={4 + i} />
      ))}
    </g>
  );
};

const Lighthouse: React.FC<{ x: number; base: number; s: number; frame: number; weather: string }> = ({ x, base, s, frame, weather }) => {
  const h = 560 * s, wb = 130 * s, wt = 84 * s;
  const bands = 5;
  const lit = weather !== "sun";
  return (
    <g>
      {lit && <path d={`M ${x} ${base - h - 30 * s} L ${x - 520} ${base - h - 120 * s + 60 * Math.sin(frame * 0.04)} L ${x - 520} ${base - h + 60 * s + 60 * Math.sin(frame * 0.04)} Z`} fill="#FFF3C4" opacity={0.28} />}
      {Array.from({ length: bands }).map((_, i) => {
        const y0 = base - (h * i) / bands, y1 = base - (h * (i + 1)) / bands;
        const w0 = wb + ((wt - wb) * i) / bands, w1 = wb + ((wt - wb) * (i + 1)) / bands;
        return <path key={i} d={`M ${x - w0 / 2} ${y0} L ${x - w1 / 2} ${y1} L ${x + w1 / 2} ${y1} L ${x + w0 / 2} ${y0} Z`} fill={i % 2 ? "#FFF6E8" : "#D9483B"} />;
      })}
      <path d={`M ${x - wb / 2} ${base} L ${x - wt / 2} ${base - h} L ${x + wt / 2} ${base - h} L ${x + wb / 2} ${base} Z`} fill="none" stroke="#2B1B17" strokeWidth={4} />
      <rect x={x - wt / 2 - 12 * s} y={base - h - 12 * s} width={wt + 24 * s} height={14 * s} fill="#2B1B17" />
      <rect x={x - wt / 2 + 6 * s} y={base - h - 70 * s} width={wt - 12 * s} height={58 * s} fill={lit ? "#FFE7A8" : "#BFE3F2"} stroke="#2B1B17" strokeWidth={4} />
      <path d={`M ${x - wt / 2} ${base - h - 70 * s} L ${x} ${base - h - 110 * s} L ${x + wt / 2} ${base - h - 70 * s} Z`} fill="#D9483B" stroke="#2B1B17" strokeWidth={4} />
      <rect x={x - 14 * s} y={base - 120 * s} width={28 * s} height={44 * s} rx={10 * s} fill="#2B1B17" opacity={0.8} />
    </g>
  );
};

const Sand: React.FC<SP & { y: number }> = ({ pal, frame, y, weather }) => (
  <g>
    <path d={wave(y - 14, 6, 220, frame * 0.06) + ` L 1160 2100 L -80 2100 Z`} fill={pal.foam} opacity={0.85} />
    <path d={wave(y, 5, 260, frame * 0.06 + 1) + ` L 1160 2100 L -80 2100 Z`} fill={pal.sand_dark} />
    <rect x={-100} y={y + 30} width={1280} height={2100 - y} fill={weather === "rain" ? "#D9BE8A" : pal.sand} />
    {[[90, 1640, 18], [330, 1760, 12], [760, 1690, 16], [960, 1820, 22], [600, 1860, 10], [180, 1880, 14]].map(([x, yy, r], i) => (
      <ellipse key={i} cx={x} cy={yy} rx={r} ry={r * 0.55} fill={pal.sand_dark} opacity={0.8} />
    ))}
  </g>
);

const CrabBack: React.FC<SP> = (p) => {
  if (p.set === "pier") {
    return (
      <g>
        <SeaSky {...p} horizon={1060} />
        <Lighthouse x={180} base={1062} s={0.45} frame={p.frame} weather={p.weather} />
        {[-40, 180, 420, 660, 900].map((x) => <rect key={x} x={x} y={1500} width={34} height={420} fill={p.pal.wood_dark} stroke={p.pal.ink} strokeWidth={OL} />)}
        <rect x={784} y={1240} width={44} height={260} fill={p.pal.wood_dark} stroke={p.pal.ink} strokeWidth={OL} />
        <ellipse cx={806} cy={1240} rx={30} ry={10} fill={p.pal.wood} stroke={p.pal.ink} strokeWidth={OL} />
        <path d={wave(1830, 10, 200, p.frame * 0.08)} fill="none" stroke={p.pal.foam} strokeWidth={8} strokeOpacity={0.6} />
      </g>
    );
  }
  if (p.set === "rocks") {
    return (
      <g>
        <SeaSky {...p} horizon={1000} />
        <Lighthouse x={250} base={1002} s={0.55} frame={p.frame} weather={p.weather} />
        <Sand {...p} y={1360} />
        <path d="M 640 1530 Q 620 1300 760 1250 Q 900 1230 960 1300 Q 1040 1420 1010 1530 Z" fill="#7A7F86" stroke={p.pal.ink} strokeWidth={OL} />
        <path d="M 700 1330 Q 770 1270 880 1262" fill="none" stroke="#A3A9B0" strokeWidth={14} strokeLinecap="round" />
        <ellipse cx={520} cy={1550} rx={170} ry={36} fill={p.pal.sea} stroke={p.pal.ink} strokeWidth={OL} />
        <path d={wave(1550, 3, 60, p.frame * 0.1, 380, 660)} fill="none" stroke={p.pal.foam} strokeWidth={4} strokeOpacity={0.7} />
        <ellipse cx={120} cy={1545} rx={90} ry={40} fill="#8A8F96" stroke={p.pal.ink} strokeWidth={OL} />
      </g>
    );
  }
  return (
    <g>
      <SeaSky {...p} horizon={990} />
      <Lighthouse x={900} base={1010} s={1} frame={p.frame} weather={p.weather} />
      <path d="M 820 1010 Q 900 980 1000 1010 Z" fill="#7A7F86" />
      <Sand {...p} y={1370} />
    </g>
  );
};

const CrabFront: React.FC<SP> = (p) => {
  if (p.set === "pier") {
    return (
      <g>
        <rect x={-100} y={1478} width={1110} height={30} fill={p.pal.wood} stroke={p.pal.ink} strokeWidth={OL} />
        <rect x={-100} y={1506} width={1110} height={50} fill={p.pal.wood_dark} stroke={p.pal.ink} strokeWidth={OL} />
        {[40, 200, 360, 520, 680, 840].map((x) => <line key={x} x1={x} y1={1480} x2={x} y2={1506} stroke={p.pal.ink} strokeWidth={3} />)}
      </g>
    );
  }
  return <g />;
};

// ------------------------------------------------------------------ Night Kettle
const NightWall: React.FC<SP> = ({ pal }) => (
  <g>
    <defs>
      <linearGradient id="twall" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor={pal.wall_dark} />
        <stop offset="1" stopColor={pal.wall} />
      </linearGradient>
    </defs>
    <rect x={-100} y={-100} width={1280} height={2200} fill="url(#twall)" />
  </g>
);

const Window: React.FC<{ x0: number; y0: number; x1: number; y1: number; frame: number; pal: Record<string, string>; moon: [number, number, number] }> = ({ x0, y0, x1, y1, frame, pal, moon }) => (
  <g>
    <rect x={x0} y={y0} width={x1 - x0} height={y1 - y0} fill="#141B33" />
    {[[0.15, 0.2], [0.8, 0.15], [0.6, 0.45], [0.25, 0.7], [0.9, 0.62], [0.45, 0.12]].map(([u, v], i) => (
      <circle key={i} cx={x0 + u * (x1 - x0)} cy={y0 + v * (y1 - y0)} r={3 + (i % 2)} fill="#FFFFFF" opacity={0.5 + 0.4 * Math.sin(frame * 0.07 + i * 1.7)} />
    ))}
    <circle cx={moon[0]} cy={moon[1]} r={moon[2] * 1.5} fill={pal.moon} opacity={0.12} />
    <circle cx={moon[0]} cy={moon[1]} r={moon[2]} fill={pal.moon} />
    <circle cx={moon[0] - moon[2] * 0.3} cy={moon[1] - moon[2] * 0.2} r={moon[2] * 0.16} fill="#E9D9A2" />
    <circle cx={moon[0] + moon[2] * 0.25} cy={moon[1] + moon[2] * 0.3} r={moon[2] * 0.1} fill="#E9D9A2" />
    <rect x={x0} y={y0} width={x1 - x0} height={y1 - y0} fill="none" stroke="#4A5578" strokeWidth={24} />
    <line x1={(x0 + x1) / 2} y1={y0} x2={(x0 + x1) / 2} y2={y1} stroke="#4A5578" strokeWidth={14} />
    <line x1={x0} y1={(y0 + y1) / 2} x2={x1} y2={(y0 + y1) / 2} stroke="#4A5578" strokeWidth={14} />
  </g>
);

const NightBack: React.FC<SP> = (p) => {
  const { pal, frame } = p;
  if (p.set === "window") {
    return (
      <g>
        <NightWall {...p} />
        <Window x0={150} y0={300} x1={930} y1={1300} frame={frame} pal={pal} moon={[700, 640, 120]} />
        <path d="M 150 1300 L 930 1300 L 1100 1920 L 0 1920 Z" fill={pal.moon} opacity={0.06} />
        <rect x={60} y={1360} width={960} height={50} fill={pal.counter} stroke={pal.ink} strokeWidth={OL} />
        <rect x={60} y={1410} width={960} height={30} fill={pal.counter_front} />
      </g>
    );
  }
  if (p.set === "table") {
    const a = (frame / 30) * 6;
    return (
      <g>
        <NightWall {...p} />
        <Window x0={760} y0={260} x1={1100} y1={900} frame={frame} pal={pal} moon={[930, 450, 70]} />
        <circle cx={540} cy={520} r={110} fill="#E9E2CF" stroke={pal.ink} strokeWidth={OL * 1.5} />
        {Array.from({ length: 12 }).map((_, i) => {
          const r = (i / 12) * Math.PI * 2;
          return <line key={i} x1={540 + Math.sin(r) * 86} y1={520 - Math.cos(r) * 86} x2={540 + Math.sin(r) * 98} y2={520 - Math.cos(r) * 98} stroke={pal.ink} strokeWidth={5} />;
        })}
        <line x1={540} y1={520} x2={540 + Math.sin(a * Math.PI / 180) * 80} y2={520 - Math.cos(a * Math.PI / 180) * 80} stroke="#D9483B" strokeWidth={4} />
        <line x1={540} y1={520} x2={540 + 50} y2={520 + 20} stroke={pal.ink} strokeWidth={8} strokeLinecap="round" />
        <rect x={-100} y={1700} width={1280} height={400} fill={pal.floor} />
        <rect x={40} y={1440} width={1000} height={40} rx={8} fill="#7A5236" stroke={pal.ink} strokeWidth={OL} />
        {[90, 960].map((x) => <rect key={x} x={x} y={1478} width={34} height={420} fill="#5E3E28" stroke={pal.ink} strokeWidth={OL} />)}
      </g>
    );
  }
  // counter
  const tiles = [];
  for (let y = 1080; y < 1360; y += 70) for (let x = -60; x < 1140; x += 90) tiles.push(<rect key={`${x},${y}`} x={x + ((y / 70) % 2) * 45} y={y} width={86} height={66} rx={6} fill={pal.tile} />);
  return (
    <g>
      <NightWall {...p} />
      {tiles}
      <Window x0={330} y0={420} x1={750} y1={860} frame={frame} pal={pal} moon={[620, 560, 60]} />
      <path d="M 330 860 L 750 860 L 980 1400 L 300 1400 Z" fill={pal.moon} opacity={0.07} />
      {/* shelf */}
      <rect x={660} y={990} width={440} height={22} fill="#7A5236" stroke={pal.ink} strokeWidth={OL} />
      {[[960, 990, 50, 90, "#6FA3C7"], [1030, 990, 40, 70, "#E9B949"]].map(([x, y, w, h, c], i) => (
        <rect key={i} x={(x as number) - (w as number) / 2} y={(y as number) - (h as number)} width={w as number} height={h as number} rx={10} fill={c as string} stroke={pal.ink} strokeWidth={5} />
      ))}
      {/* counter */}
      <rect x={-100} y={1360} width={1280} height={60} fill={pal.counter} stroke={pal.ink} strokeWidth={OL} />
      <ellipse cx={230} cy={1392} rx={130} ry={22} fill="#1E2A38" stroke={pal.ink} strokeWidth={4} />
      <ellipse cx={540} cy={1404} rx={96} ry={14} fill="#1D2330" />
      <ellipse cx={540} cy={1404} rx={66} ry={8} fill="none" stroke="#3A4456" strokeWidth={5} />
      <rect x={-100} y={1420} width={1280} height={700} fill={pal.counter_front} />
      {[[-40, 380], [380, 340], [760, 380]].map(([x, w]) => (
        <g key={x}>
          <rect x={x + 20} y={1460} width={w - 40} height={340} rx={12} fill="none" stroke={pal.ink} strokeOpacity={0.6} strokeWidth={5} />
          <rect x={x + w / 2 - 30} y={1490} width={60} height={14} rx={7} fill="#9AA8B3" />
        </g>
      ))}
      <rect x={-100} y={1820} width={1280} height={300} fill={pal.floor} />
    </g>
  );
};

export const SetBack: React.FC<SP & { series: string }> = (p) => (p.series === "crabwatch" ? <CrabBack {...p} /> : <NightBack {...p} />);
export const SetFront: React.FC<SP & { series: string }> = (p) => (p.series === "crabwatch" ? <CrabFront {...p} /> : <g />);

/** weather/lighting over everything (inside the camera) */
export const Weather: React.FC<SP & { series: string }> = ({ weather, frame, series }) => {
  if (series === "nightkettle") return <rect x={-100} y={-100} width={1280} height={2200} fill="#0B1030" opacity={0.12} />;
  if (weather === "rain") {
    const drops = [];
    for (let i = 0; i < 90; i++) {
      const x = ((i * 137.5) % 1200) - 60;
      const y = ((i * 211 + frame * 38) % 2100) - 100;
      drops.push(<line key={i} x1={x} y1={y} x2={x - 10} y2={y + 46} stroke="#E4EEF5" strokeWidth={3} opacity={0.5} />);
    }
    return <g><rect x={-100} y={-100} width={1280} height={2200} fill="#4D5C6B" opacity={0.15} />{drops}</g>;
  }
  if (weather === "sunset") return <rect x={-100} y={-100} width={1280} height={2200} fill="#FF8A4C" opacity={0.08} />;
  return <g />;
};
