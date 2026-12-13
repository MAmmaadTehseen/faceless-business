// acting/sets2.tsx (round 4): four more sets (courtyard, mission control, library, kitchen) and the FOREGROUND of every
// set: the floor in front of the cast (below their feet, y >= 1450) always gets simple ground props that fit the place,
// so the lower third is never an empty grey floor. Drawn in code only (own work, see acting/LICENSES.md).
import React from "react";
import { mix, rand, rgba } from "../kit/core";

const WALL_Y = 1150;
const DAY = ["#4FA3E0", "#BFE6FF"], DUSK = ["#3B3F8C", "#FFAE6B"], NIGHT = ["#0A1230", "#25336A"];
const skyAt = (u: number): [string, string] => {
  if (u <= 0.5) { const k = u / 0.5; return [mix(DAY[0], DUSK[0], k), mix(DAY[1], DUSK[1], k)]; }
  const k = (u - 0.5) / 0.5;
  return [mix(DUSK[0], NIGHT[0], k), mix(DUSK[1], NIGHT[1], k)];
};
const lit = (u: number) => Math.max(0, Math.min(1, (u - 0.45) / 0.25));

const FloorBand: React.FC<{ w: number; y: number; c: string; u: number }> = ({ w, y, c, u }) => (
  <g>
    <rect x={-200} y={y} width={w + 400} height={1920 - y + 10} fill={mix(c, "#0A0E1A", 0.45 * u)} />
    <rect x={-200} y={y} width={w + 400} height={16} fill={rgba("#000000", 0.12)} />
  </g>
);

const Night: React.FC<{ w: number; u: number }> = ({ w, u }) => <rect x={-200} y={0} width={w + 400} height={1920} fill={rgba("#0B1433", 0.28 * lit(u))} />;

const SkyBand: React.FC<{ id: string; w: number; h: number; u: number; t: number; seed: string }> = ({ id, w, h, u, t, seed }) => {
  const [a, b] = skyAt(u);
  const night = Math.max(0, (u - 0.55) / 0.45);
  return (
    <g>
      <defs><linearGradient id={`sk2-${id}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={a} /><stop offset="1" stopColor={b} /></linearGradient></defs>
      <rect x={-200} y={0} width={w + 400} height={h} fill={`url(#sk2-${id})`} />
      {night > 0 ? Array.from({ length: 30 }).map((_, i) => <circle key={i} cx={rand(seed, i, 1) * w} cy={rand(seed, i, 2) * h * 0.8} r={2 + rand(seed, i, 3) * 2} fill="#FFF" opacity={night * (0.5 + 0.5 * Math.sin(t * 3 + i))} />) : null}
      {u < 0.9 ? <circle cx={w * 0.78} cy={h * (0.62 + 0.3 * u)} r={50} fill={mix("#FFE58A", "#FF8A4C", Math.min(1, u * 1.6))} opacity={1 - night} /> : null}
    </g>
  );
};

/** arches, a geometric tile band and a palm under an open sky (Islamic heritage: architecture only, no figures on the walls) */
export const Courtyard: React.FC<{ id: string; w: number; u: number; t: number; seed: string }> = ({ id, w, u, t, seed }) => {
  const n = Math.max(2, Math.round(w / 260));
  const aw = w / n;
  const stone = mix("#E3CFA2", "#3A3550", 0.5 * u);
  return (
    <g>
      <SkyBand id={id} w={w} h={WALL_Y} u={u} t={t} seed={seed} />
      <rect x={-200} y={640} width={w + 400} height={WALL_Y - 640} fill={stone} />
      {Array.from({ length: n + 1 }).map((_, i) => {
        const cx = i * aw;
        return <path key={i} d={`M${cx - aw * 0.36} ${WALL_Y - 40} V 840 Q ${cx - aw * 0.36} 720 ${cx} 690 Q ${cx + aw * 0.36} 720 ${cx + aw * 0.36} 840 V ${WALL_Y - 40} Z`}
          fill={mix("#7A5C3A", "#1A1A2E", 0.5 * u)} opacity={0.6} />;
      })}
      {Array.from({ length: n + 2 }).map((_, i) => <rect key={i} x={i * aw - aw * 0.5 - 14} y={700} width={28} height={WALL_Y - 740} fill={mix("#D4BE8E", "#2A2A40", 0.5 * u)} />)}
      <rect x={-200} y={610} width={w + 400} height={44} fill={mix("#C9B38A", "#2A2A40", 0.5 * u)} />
      {Array.from({ length: Math.ceil((w + 400) / 60) }).map((_, i) => <path key={i} d={`M${-200 + i * 60 + 30} 616 l 16 16 l -16 16 l -16 -16 Z`} fill={i % 2 ? "#2E7D9A" : "#D4AF37"} />)}
      <FloorBand w={w} y={WALL_Y - 40} c="#DCC9A0" u={u} />
      <g transform={`translate(${w * 0.07} ${WALL_Y - 40})`}>
        <rect x={-12} y={-430} width={24} height={430} fill="#8B5A2B" />
        {[-70, -25, 20, 65, 110].map((a, i) => <path key={i} d="M0 -430 q 90 -30 170 40 q -86 -20 -170 -40 Z" fill={mix("#3E9A4C", "#13241A", 0.6 * u)} transform={`rotate(${a + 4 * Math.sin(t * 1.3 + i)} 0 -430)`} />)}
      </g>
    </g>
  );
};

/** mission control: a dark room with rows of glowing consoles (the big wall screen is the "screen" prop) */
/** the lunar surface: black starry sky, Earth hanging low, grey regolith with craters, a small lander (Escape Velocity) */
export const Moon: React.FC<{ w: number; t: number; seed: string }> = ({ w, t, seed }) => (
  <g>
    <rect x={-200} y={0} width={w + 400} height={WALL_Y} fill="#05070F" />
    {Array.from({ length: 60 }).map((_, i) => <circle key={i} cx={-100 + rand(seed, i, 1) * (w + 200)} cy={rand(seed, i, 2) * (WALL_Y - 60)} r={1.5 + rand(seed, i, 3) * 2.5} fill="#FFF" opacity={0.5 + 0.5 * Math.sin(t * 2 + i)} />)}
    <g transform={`translate(${w * 0.22} ${WALL_Y - 330})`}>
      <circle r={78} fill="#2E6FD8" />
      <path d="M-40 -50 q 30 10 20 40 q -20 20 -45 5 Z M10 10 q 35 -10 50 20 q -10 30 -40 25 Z" fill="#3FA34D" />
      <path d="M-78 0 a 78 78 0 0 0 156 0 a 78 50 0 0 1 -156 0 Z" fill="#000" opacity={0.35} />
    </g>
    <path d={`M-200 ${WALL_Y - 20} Q ${w * 0.3} ${WALL_Y - 90} ${w * 0.6} ${WALL_Y - 30} T ${w + 200} ${WALL_Y - 50} V 1920 H -200 Z`} fill="#8C8F98" />
    <rect x={-200} y={WALL_Y + 40} width={w + 400} height={1920} fill="#A3A6AE" />
    {[[0.15, 1240, 90], [0.7, 1300, 120], [0.4, 1560, 150], [0.88, 1680, 110], [0.1, 1780, 130]].map(([x, y, r], i) => (
      <g key={i}><ellipse cx={w * x} cy={y} rx={r} ry={r * 0.28} fill="#7E818A" /><ellipse cx={w * x} cy={y - r * 0.05} rx={r * 0.8} ry={r * 0.2} fill="#90939B" /></g>
    ))}
    <g transform={`translate(${w * 0.8} ${WALL_Y + 20}) scale(${Math.min(1, w / 1080)})`}>
      <path d="M-90 0 L-60 -60 M90 0 L60 -60 M-40 0 L-30 -50 M40 0 L30 -50" stroke="#C9A227" strokeWidth={8} />
      <rect x={-70} y={-120} width={140} height={64} fill="#D4AF37" stroke="#7A6A20" strokeWidth={4} />
      <path d="M-50 -120 L-40 -190 H40 L50 -120 Z" fill="#C8CCD4" stroke="#6A707C" strokeWidth={4} />
      <rect x={-18} y={-176} width={36} height={26} fill="#1B2232" />
    </g>
  </g>
);

export const Control: React.FC<{ w: number; t: number }> = ({ w, t }) => (
  <g>
    <rect x={-200} y={0} width={w + 400} height={WALL_Y} fill="#222B42" />
    {Array.from({ length: Math.ceil((w + 400) / 120) }).map((_, i) => <rect key={i} x={-200 + i * 120} y={470} width={4} height={WALL_Y - 470} fill={rgba("#FFFFFF", 0.05)} />)}
    <FloorBand w={w} y={WALL_Y} c="#3A4252" u={0.2} />
    <rect x={-200} y={WALL_Y - 100} width={w + 400} height={70} rx={10} fill="#4A5568" />
    {Array.from({ length: Math.ceil((w + 400) / 150) }).map((_, i) => (
      <g key={i}>
        <rect x={-180 + i * 150} y={WALL_Y - 180} width={110} height={80} rx={6} fill="#1B2232" />
        <rect x={-172 + i * 150} y={WALL_Y - 172} width={94} height={64} rx={4} fill={mix("#1E5A3A", "#3DDC84", 0.3 + 0.3 * Math.sin(t * 2 + i))} />
      </g>
    ))}
  </g>
);

export const Library: React.FC<{ w: number; u: number; wall?: string }> = ({ w, u, wall }) => (
  <g>
    <rect x={-200} y={0} width={w + 400} height={WALL_Y} fill={wall ?? "#C9A77A"} />
    {Array.from({ length: Math.ceil(w / 360) + 1 }).map((_, i) => {
      const x = 180 + i * 360;
      return (
        <g key={i}>
          <rect x={x - 170} y={WALL_Y - 640} width={340} height={640} fill="#6B4423" />
          {[0, 1, 2, 3].map((r) => (
            <g key={r}>
              <rect x={x - 156} y={WALL_Y - 620 + r * 155} width={312} height={140} fill="#4A2E14" />
              {Array.from({ length: 9 }).map((_, j) => {
                const hh = 100 + ((j * 37 + r * 13 + i * 7) % 36);
                return <rect key={j} x={x - 150 + j * 34} y={WALL_Y - 480 + r * 155 - hh} width={28} height={hh} fill={["#C0392B", "#2E86DE", "#3E9A4C", "#F2C14E", "#7E57C2", "#E8833A"][(j + r + i) % 6]} />;
              })}
            </g>
          ))}
        </g>
      );
    })}
    <FloorBand w={w} y={WALL_Y} c="#8B5A2B" u={u} />
    <Night w={w} u={u} />
  </g>
);

export const Kitchen: React.FC<{ w: number; u: number; wall?: string }> = ({ w, u, wall }) => {
  const n = Math.ceil((w + 400) / 70);
  return (
    <g>
      <rect x={-200} y={0} width={w + 400} height={WALL_Y} fill={wall ?? "#F2E6CF"} />
      {Array.from({ length: n * 4 }).map((_, i) => {
        const c = i % n, r = Math.floor(i / n);
        return <rect key={i} x={-200 + c * 70 + 3} y={WALL_Y - 420 + r * 70 + 3} width={64} height={64} fill={(c + r) % 2 ? "#DDEAF2" : "#F5F7FA"} />;
      })}
      <rect x={-200} y={470} width={w + 400} height={190} fill="#5E8C7A" />
      {Array.from({ length: Math.ceil((w + 400) / 200) }).map((_, i) => <g key={i}><rect x={-190 + i * 200} y={480} width={180} height={170} rx={6} fill="#6FA08C" /><rect x={-110 + i * 200} y={560} width={20} height={30} rx={6} fill="#D4BE8E" /></g>)}
      <rect x={-200} y={WALL_Y - 140} width={w + 400} height={30} fill="#E6E9F0" /><rect x={-200} y={WALL_Y - 110} width={w + 400} height={110} fill="#6FA08C" />
      <rect x={w * 0.8} y={700} width={190} height={WALL_Y - 700} rx={14} fill="#E6E9F0" stroke="#B8C2D1" strokeWidth={6} /><rect x={w * 0.8 + 20} y={800} width={14} height={90} rx={6} fill="#9AA6BB" />
      <FloorBand w={w} y={WALL_Y} c="#C9CFD9" u={u} />
      <Night w={w} u={u} />
    </g>
  );
};

/** ground props in front of the cast, per set */
export const Foreground: React.FC<{ kind: string; w: number; u: number; t: number; seed: string; accent: string }> = ({ kind, w, u, t, seed, accent }) => {
  const dk = (c: string) => mix(c, "#0A0E1A", 0.4 * u);
  const k = Math.min(1, w / 1080);
  switch (kind) {
    case "office":
      return (
        <g>
          <rect x={-200} y={1700} width={w + 400} height={240} fill={dk("#8A6A4A")} /><rect x={-200} y={1690} width={w + 400} height={20} fill={dk("#A0805C")} />
          <rect x={w * 0.1} y={1650} width={300 * k} height={44} rx={8} fill="#3A4252" />
          {Array.from({ length: 10 }).map((_, i) => <rect key={i} x={w * 0.1 + 14 * k + i * 28 * k} y={1660} width={20 * k} height={10} rx={3} fill="#8E9AAF" />)}
          <path d={`M${w * 0.72} 1600 L${w * 0.72 + 90 * k} 1600 L${w * 0.72 + 80 * k} 1694 L${w * 0.72 + 10 * k} 1694 Z`} fill="#F5F7FA" /><rect x={w * 0.72} y={1625} width={90 * k} height={18} fill={accent} />
          <rect x={w * 0.46} y={1672} width={200 * k} height={18} rx={3} fill="#F5F7FA" transform={`rotate(-5 ${w * 0.46} 1680)`} />
        </g>
      );
    case "home":
      return (
        <g>
          <ellipse cx={w * 0.5} cy={1700} rx={w * 0.46} ry={110} fill={mix(accent, "#FFFFFF", 0.35)} opacity={0.4} />
          <rect x={w * 0.3} y={1720} width={w * 0.4} height={30} rx={10} fill={dk("#8B5A2B")} />
          <rect x={w * 0.32} y={1750} width={20} height={170} fill={dk("#6B4423")} /><rect x={w * 0.68 - 20} y={1750} width={20} height={170} fill={dk("#6B4423")} />
          <rect x={w * 0.36} y={1690} width={110 * k} height={30} rx={4} fill="#2E86DE" /><path d={`M${w * 0.58} 1660 h 60 l -6 60 h -48 Z`} fill="#F5F7FA" />
        </g>
      );
    case "classroom":
      return (
        <g>
          {[0.14, 0.58].map((x, i) => (
            <g key={i}>
              <rect x={w * x} y={1690} width={w * 0.3} height={34} rx={8} fill={dk("#C8915A")} />
              <rect x={w * x + 20} y={1724} width={18} height={200} fill={dk("#7A8699")} /><rect x={w * (x + 0.3) - 38} y={1724} width={18} height={200} fill={dk("#7A8699")} />
              <rect x={w * x + 30} y={1672} width={120 * k} height={18} rx={3} fill="#F5F7FA" /><rect x={w * x + 170 * k} y={1660} width={50 * k} height={30} rx={4} fill={accent} />
            </g>
          ))}
        </g>
      );
    case "factory":
      return (
        <g>
          {Array.from({ length: Math.ceil((w + 400) / 80) }).map((_, i) => <path key={i} d={`M${-200 + i * 80} 1560 l 40 0 l -40 40 l -40 0 Z`} fill={i % 2 ? "#FFC300" : "#1B2232"} />)}
          {[0, 1].map((i) => <g key={i}><rect x={w * 0.06 + i * 130 * k} y={1700} width={120 * k} height={120} rx={6} fill="#C8915A" stroke="#8B5A2B" strokeWidth={4} /><rect x={w * 0.06 + i * 130 * k + 48 * k} y={1700} width={24 * k} height={120} fill="#E6C08A" /></g>)}
          <rect x={w * 0.06} y={1820} width={260 * k} height={30} fill="#A0703F" />
          <rect x={w * 0.84 - 70 * k} y={1680} width={140 * k} height={140} fill="#5A6478" /><ellipse cx={w * 0.84} cy={1680} rx={70 * k} ry={20} fill="#6B7487" />
        </g>
      );
    case "street":
      return (
        <g>
          {[1480, 1640, 1820].map((y, i) => <line key={i} x1={-200} y1={y} x2={w + 200} y2={y} stroke={rgba("#000", 0.08)} strokeWidth={4} />)}
          {Array.from({ length: Math.ceil((w + 400) / 150) }).map((_, i) => <line key={i} x1={-200 + i * 150} y1={1440} x2={-260 + i * 180} y2={1920} stroke={rgba("#000", 0.07)} strokeWidth={4} />)}
          <ellipse cx={w * 0.55} cy={1760} rx={90 * k} ry={30} fill={dk("#5A6478")} /><ellipse cx={w * 0.55} cy={1760} rx={70 * k} ry={20} fill="none" stroke={dk("#3A4252")} strokeWidth={5} />
          <g transform={`translate(${w * 0.12} 1800)`}><rect x={-30} y={-120} width={60} height={120} rx={14} fill="#D64545" /><rect x={-44} y={-90} width={88} height={22} rx={8} fill="#B03030" /><circle cx={0} cy={-128} r={26} fill="#D64545" /></g>
          <g transform={`translate(${w * 0.84} 1700)`}><rect x={-120 * k} y={-60} width={240 * k} height={22} rx={6} fill="#8B5A2B" /><rect x={-120 * k} y={-110} width={240 * k} height={20} rx={6} fill="#8B5A2B" />
            <rect x={-110 * k} y={-38} width={14} height={80} fill="#3A4252" /><rect x={96 * k} y={-38} width={14} height={80} fill="#3A4252" /></g>
        </g>
      );
    case "station":
      return (
        <g>
          {Array.from({ length: Math.ceil((w + 400) / 30) }).map((_, i) => <circle key={i} cx={-200 + i * 30 + 15} cy={1530} r={6} fill="#E0A800" />)}
          <g transform={`translate(${w * 0.5} 1760)`}><rect x={-260 * k} y={-40} width={520 * k} height={26} rx={8} fill="#2E86DE" /><rect x={-260 * k} y={-100} width={520 * k} height={22} rx={8} fill="#2E86DE" />
            <rect x={-230 * k} y={-14} width={16} height={100} fill="#3A4252" /><rect x={214 * k} y={-14} width={16} height={100} fill="#3A4252" /></g>
        </g>
      );
    case "nature":
      return (
        <g>
          {Array.from({ length: 16 }).map((_, i) => {
            const x = rand(seed, i, 11) * w, y = 1460 + rand(seed, i, 12) * 440, sw = 3 * Math.sin(t * 2 + i);
            return <path key={i} d={`M${x - 24} ${y} q 6 -50 ${10 + sw} -70 q 4 40 6 70 q 8 -36 ${22 + sw} -48 q -6 30 -6 48 Z`} fill={dk(i % 2 ? "#4FAF5C" : "#3E9A4C")} />;
          })}
          {[0.2, 0.75].map((x, i) => <ellipse key={i} cx={w * x} cy={1850 - i * 60} rx={90 * k} ry={46} fill={dk("#8E9AAF")} />)}
        </g>
      );
    case "kitchen": {
      const n = Math.ceil((w + 400) / 120);
      return (
        <g>
          {Array.from({ length: n * 3 }).map((_, i) => {
            const c = i % n, r = Math.floor(i / n);
            return <rect key={i} x={-200 + c * 120} y={1450 + r * 120} width={120} height={120} fill={dk((c + r) % 2 ? "#E6E9F0" : "#C9CFD9")} />;
          })}
          <rect x={-200} y={1730} width={w + 400} height={210} fill={dk("#7C8BA6")} /><rect x={-200} y={1710} width={w + 400} height={28} fill={dk("#F5F7FA")} />
          <path d={`M${w * 0.2} 1710 a 60 60 0 0 1 120 0 Z`} fill="#C0392B" /><path d={`M${w * 0.7} 1710 a 46 46 0 0 1 92 0 Z`} fill="#F2C14E" />
        </g>
      );
    }
    case "control":
      return (
        <g>
          <rect x={-200} y={1640} width={w + 400} height={300} fill="#2A3045" /><rect x={-200} y={1600} width={w + 400} height={40} fill="#4A5568" />
          {Array.from({ length: Math.ceil(w / 60) }).map((_, i) => <rect key={i} x={20 + i * 60} y={1612} width={36} height={16} rx={4} fill={["#3DDC84", "#FF5A4E", "#F2C14E", "#7FD3FF"][(i + Math.floor(t * 2)) % 4]} opacity={0.85} />)}
          {[0.16, 0.6].map((x, i) => (
            <g key={i}>
              <rect x={w * x} y={1680} width={w * 0.24} height={110} rx={8} fill="#0A1A33" />
              <polyline points={Array.from({ length: 12 }).map((_, j) => `${w * x + 10 + j * w * 0.02},${1735 + 30 * Math.sin(j * 0.9 + t * 3 + i)}`).join(" ")} fill="none" stroke="#3DDC84" strokeWidth={4} />
            </g>
          ))}
        </g>
      );
    case "library":
      return (
        <g>
          <rect x={-200} y={1690} width={w + 400} height={36} rx={6} fill={dk("#8B5A2B")} /><rect x={-200} y={1726} width={w + 400} height={220} fill={dk("#6B4423")} />
          {[0.16, 0.54].map((x, i) => <g key={i}><rect x={w * x} y={1650} width={130 * k} height={40} rx={4} fill={["#C0392B", "#2E86DE"][i]} /><rect x={w * x + 10} y={1620} width={110 * k} height={30} rx={4} fill={["#3E9A4C", "#F2C14E"][i]} /></g>)}
        </g>
      );
    case "courtyard": {
      const n = Math.ceil((w + 400) / 140);
      return (
        <g>
          {Array.from({ length: n * 4 }).map((_, i) => {
            const c = i % n, r = Math.floor(i / n), cx = -200 + c * 140 + 70, cy = 1510 + r * 130;
            return (
              <g key={i}>
                <rect x={cx - 70} y={cy - 65} width={140} height={130} fill={dk((c + r) % 2 ? "#E8D9B5" : "#DCC9A0")} />
                <path d={`M${cx} ${cy - 40} L${cx + 12} ${cy - 12} L${cx + 40} ${cy} L${cx + 12} ${cy + 12} L${cx} ${cy + 40} L${cx - 12} ${cy + 12} L${cx - 40} ${cy} L${cx - 12} ${cy - 12} Z`} fill={dk("#2E7D9A")} opacity={0.75} />
              </g>
            );
          })}
        </g>
      );
    }
    default:
      return null;
  }
};
