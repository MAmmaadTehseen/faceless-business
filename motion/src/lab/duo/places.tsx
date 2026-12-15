// duo/places.tsx: the two places of a Duo Short, drawn in code (own work). Each is 1600 wide (x -260..1340) so the camera
// can swing, tilt and zoom without showing an edge.
import React from "react";
import { mix, rand } from "../kit/core";

const X = -260, WD = 1600, FLOOR = 1470;
const INK = "#10162A";

const Plant: React.FC<{ x: number; y: number; s: number; t: number; pot: string }> = ({ x, y, s, t, pot }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    {[-60, -35, -10, 15, 40, 62].map((a, i) => (
      <path key={i} d="M0 0 Q -34 -110 0 -210 Q 34 -110 0 0 Z" fill={i % 2 ? "#2F9E62" : "#24814F"} transform={`translate(0 -70) rotate(${a + 2 * Math.sin(t * 1.5 + i)})`} />
    ))}
    <path d="M-62 -84 H62 L46 30 H-46 Z" fill={pot} /><rect x={-70} y={-96} width={140} height={28} rx={8} fill={mix(pot, "#000000", 0.2)} />
  </g>
);

export const Seat: React.FC<{ x: number; c: string; face: 1 | -1 }> = ({ x, c, face }) => {
  const d = mix(c, "#0B1220", 0.25), l = mix(c, "#FFFFFF", 0.16);
  return (
    <g transform={`translate(${x} 0) scale(${face} 1)`}>
      <ellipse cx={40} cy={1650} rx={420} ry={44} fill="#000" opacity={0.16} />
      {[-200, 210].map((q) => <rect key={q} x={q} y={1560} width={26} height={74} rx={8} fill="#5B3A22" />)}
      <rect x={-250} y={1030} width={510} height={470} rx={70} fill={c} stroke={INK} strokeWidth={9} />
      <rect x={-210} y={1070} width={430} height={330} rx={46} fill={l} opacity={0.5} />
      {[-90, 90].map((q) => <circle key={q} cx={q} cy={1190} r={11} fill={d} />)}
      <rect x={-262} y={1372} width={550} height={196} rx={46} fill={c} stroke={INK} strokeWidth={9} />
      <rect x={-250} y={1384} width={526} height={64} rx={30} fill={l} opacity={0.55} />
      <rect x={-312} y={1240} width={112} height={330} rx={52} fill={d} stroke={INK} strokeWidth={9} />
    </g>
  );
};

export const RoomA: React.FC<{ t: number; beat: number }> = ({ t, beat }) => (
  <g>
    <rect x={X} y={-200} width={WD} height={FLOOR + 200} fill="#34407A" />
    {Array.from({ length: 14 }, (_, i) => <rect key={i} x={X + i * 120} y={-200} width={56} height={FLOOR + 200} fill="#3B4988" />)}
    {/* window with a night city */}
    <g>
      <rect x={60} y={560} width={420} height={420} rx={24} fill="#F2EAD8" stroke={INK} strokeWidth={9} />
      <rect x={88} y={588} width={364} height={364} rx={10} fill="#101A44" />
      <circle cx={388} cy={656} r={34} fill="#FFE9A8" />
      {Array.from({ length: 16 }, (_, i) => <circle key={i} cx={100 + rand("sx", i) * 340} cy={600 + rand("sy", i) * 160} r={2.6 + 1.6 * Math.sin(t * 3 + i)} fill="#FFFFFF" />)}
      {[0, 1, 2, 3, 4, 5].map((i) => { const h = 110 + rand("b", i) * 130; return (
        <g key={i}><rect x={92 + i * 60} y={952 - h} width={54} height={h} fill={i % 2 ? "#24306B" : "#1B2555"} />
          {[0, 1, 2, 3].map((j) => <rect key={j} x={102 + i * 60 + (j % 2) * 20} y={966 - h + Math.floor(j / 2) * 34} width={12} height={16} fill={rand("w", i, j, Math.floor(t / 2)) > 0.4 ? "#FFD76A" : "#39467F"} />)}</g>); })}
      <rect x={262} y={588} width={16} height={364} fill="#F2EAD8" />
    </g>
    {/* lamp */}
    <g transform="translate(1190 0)"><rect x={-7} y={900} width={14} height={640} fill="#E8D9B5" /><path d="M-96 900 L-58 760 H58 L96 900 Z" fill="#FFCF5C" stroke={INK} strokeWidth={8} />
      <ellipse cx={0} cy={980} rx={260} ry={210} fill="#FFDE8A" opacity={0.13 + 0.04 * Math.max(0, Math.cos(beat * Math.PI * 2))} /></g>
    <rect x={X} y={FLOOR} width={WD} height={700} fill="#9A6A42" />
    {[0, 1, 2, 3, 4].map((i) => <rect key={i} x={X} y={FLOOR + 60 + i * 80} width={WD} height={5} fill="#855935" />)}
    <rect x={X} y={FLOOR - 24} width={WD} height={26} fill="#F2EAD8" />
    <ellipse cx={420} cy={1660} rx={560} ry={110} fill="#E5484D" /><ellipse cx={420} cy={1660} rx={480} ry={86} fill="#F7C948" /><ellipse cx={420} cy={1660} rx={420} ry={70} fill="#E5484D" />
    <Plant x={930} y={1540} s={1.25} t={t} pot="#F2EAD8" />
  </g>
);

const Garland: React.FC<{ y: number; t: number; c: string[]; n?: number }> = ({ y, t, c, n = 5 }) => (
  <g>{Array.from({ length: n }, (_, k) => Array.from({ length: 13 }, (_, i) => {
    const u = i / 12, w = WD / n;
    return <circle key={`${k}-${i}`} cx={X + (k + u) * w + 3 * Math.sin(t * 2 + k)} cy={y + 88 * 4 * u * (1 - u)} r={15} fill={c[(i + k) % c.length]} />;
  }))}</g>
);

const Courtyard: React.FC<{ t: number }> = ({ t }) => (
  <g>
    <rect x={X} y={-200} width={WD} height={1700} fill="#FFB26B" />
    <circle cx={980} cy={760} r={150} fill="#FFE08A" />
    {/* domes on the skyline */}
    {[[40, 1.0], [560, 1.35], [1180, 1.0]].map(([x, s], i) => (
      <g key={i} transform={`translate(${x} 1240) scale(${s})`} fill="#E07A4F"><path d="M-120 0 V-170 Q -130 -270 0 -360 Q 130 -270 120 -170 V0 Z" /><rect x={-5} y={-410} width={10} height={60} /><circle cx={0} cy={-410} r={12} /></g>
    ))}
    {/* courtyard wall with scalloped arches */}
    <rect x={X} y={1080} width={WD} height={420} fill="#D65F45" /><rect x={X} y={1064} width={WD} height={30} fill="#F6D9A8" />
    {Array.from({ length: 7 }, (_, i) => <path key={i} d={`M${X + 40 + i * 230} 1480 V1250 q 0 -46 36 -56 q 8 -44 44 -62 q 36 18 44 62 q 36 10 36 56 V1480 Z`} fill="#8E2F3C" stroke="#F6D9A8" strokeWidth={9} />)}
    <rect x={X} y={FLOOR} width={WD} height={700} fill="#F0C58A" />
    {Array.from({ length: 9 }, (_, i) => <path key={i} d={`M${X + i * 200} ${FLOOR} L${X - 260 + i * 270} 2100`} stroke="#DCA968" strokeWidth={6} />)}
    {[1540, 1640, 1780].map((y) => <rect key={y} x={X} y={y} width={WD} height={6} fill="#DCA968" />)}
    <ellipse cx={600} cy={1665} rx={540} ry={100} fill="#1E8A86" /><ellipse cx={600} cy={1665} rx={460} ry={78} fill="#F7C948" /><ellipse cx={600} cy={1665} rx={400} ry={64} fill="#1E8A86" />
    <Garland y={40} t={t} c={["#FF8A00", "#FFC400", "#FF8A00", "#FFD84D"]} />
    <Plant x={120} y={1540} s={1.1} t={t} pot="#B5482F" />
  </g>
);

const Terrace: React.FC<{ t: number }> = ({ t }) => (
  <g>
    <rect x={X} y={-200} width={WD} height={1700} fill="#79CDF2" />
    <circle cx={930} cy={700} r={110} fill="#FFE681" />
    {[0, 1, 2].map((i) => <g key={i} transform={`translate(${((i * 560 + t * 14) % 1700) - 300} ${640 + i * 110})`} fill="#FFFFFF" opacity={0.9}><ellipse rx={110} ry={34} /><circle cx={-36} cy={-24} r={42} /><circle cx={26} cy={-34} r={52} /></g>)}
    <rect x={X} y={1090} width={WD} height={400} fill="#2E8FD0" />
    {Array.from({ length: 12 }, (_, i) => <path key={i} d={`M${X + i * 140 + 20 * Math.sin(t + i)} ${1130 + (i % 4) * 46} q 26 -12 52 0 q 26 12 52 0`} stroke="#BFEAFF" strokeWidth={6} fill="none" strokeLinecap="round" />)}
    {/* white houses with blue shutters */}
    {[[X, 330, 760], [980, 400, 820]].map(([x, w, y], i) => (
      <g key={i}><rect x={x} y={y} width={w} height={760} fill="#FFF8EA" /><path d={`M${x - 24} ${y} H${x + w + 24} L${x + w - 8} ${y - 74} H${x + 8} Z`} fill="#D9683C" />
        {[0, 1].map((j) => <g key={j} transform={`translate(${x + 60 + j * 150} ${y + 110})`}><path d="M0 170 V40 Q 40 -14 80 40 V170 Z" fill="#274B77" /><rect x={-28} y={30} width={28} height={140} fill="#2F7FC1" /><rect x={80} y={30} width={28} height={140} fill="#2F7FC1" />
          {[0, 1, 2, 3, 4].map((k) => <circle key={k} cx={-10 + k * 25} cy={182 + (k % 2) * 8} r={18} fill={k % 2 ? "#E83E8C" : "#FF6FA8"} />)}</g>)}</g>
    ))}
    {/* terrace wall and tiles */}
    <rect x={X} y={1330} width={WD} height={150} fill="#FFF8EA" /><rect x={X} y={1312} width={WD} height={28} fill="#D9683C" />
    <rect x={X} y={FLOOR} width={WD} height={700} fill="#E39A62" />
    {Array.from({ length: 9 }, (_, i) => <path key={i} d={`M${X + i * 200} ${FLOOR} L${X - 260 + i * 270} 2100`} stroke="#C97F49" strokeWidth={6} />)}
    {[1540, 1640, 1780].map((y) => <rect key={y} x={X} y={y} width={WD} height={6} fill="#C97F49" />)}
    <ellipse cx={600} cy={1665} rx={540} ry={100} fill="#2F7FC1" /><ellipse cx={600} cy={1665} rx={460} ry={78} fill="#FFF8EA" /><ellipse cx={600} cy={1665} rx={400} ry={64} fill="#2F7FC1" />
    <Plant x={120} y={1540} s={1.1} t={t} pot="#2F7FC1" />
  </g>
);


// ---------------------------------------------------------------- round 2 places (2026-12-15): one per language
type Pal = { sky: string; far: string; walls: string[]; roofs: string; door: string; floor: string; line: string; rug: [string, string]; pot: string; awning?: string };
const STREET: Record<string, Pal> = {
  fr: { sky: "#9FD3F2", far: "#BFD9EA", walls: ["#F3E6CF", "#E9D7B9", "#F6EEDF"], roofs: "#5D6B86", door: "#2F4E8C", floor: "#B9B2A6", line: "#9C958A", rug: ["#2F4E8C", "#F3E6CF"], pot: "#C2453A", awning: "#C2453A" },
  it: { sky: "#8FD0F0", far: "#E9C89A", walls: ["#E7A55B", "#D9824A", "#F0C77A"], roofs: "#B5532F", door: "#2E7D4F", floor: "#D9B98C", line: "#BF9C6E", rug: ["#2E7D4F", "#F6EEDF"], pot: "#B5532F", awning: "#2E7D4F" },
  de: { sky: "#A9D8F5", far: "#9CC79B", walls: ["#F7F1E3", "#F2E8D2", "#F7F1E3"], roofs: "#A63D2F", door: "#6B4226", floor: "#A9A39A", line: "#8C867E", rug: ["#A63D2F", "#F2C94C"], pot: "#6B4226" },
  pt: { sky: "#86CDF2", far: "#F5D46E", walls: ["#F5D46E", "#F6F1E6", "#E9A1B0"], roofs: "#C9603A", door: "#2A6FB0", floor: "#EDE6D6", line: "#2A6FB0", rug: ["#2A6FB0", "#FFFFFF"], pot: "#2A6FB0", awning: "#2A6FB0" },
};

const Street: React.FC<{ t: number; v: string }> = ({ t, v }) => {
  const P = STREET[v] ?? STREET.fr;
  return (
    <g>
      <rect x={X} y={-200} width={WD} height={1700} fill={P.sky} />
      {[0, 1].map((i) => <g key={i} transform={`translate(${((i * 800 + t * 12) % 1800) - 300} ${520 + i * 140})`} fill="#FFFFFF" opacity={0.85}><ellipse rx={120} ry={34} /><circle cx={-34} cy={-24} r={44} /><circle cx={30} cy={-34} r={54} /></g>)}
      {[0, 1, 2, 3, 4].map((i) => (
        <g key={i}>
          <rect x={X + i * 340} y={700 + (i % 2) * 70} width={320} height={800} fill={P.walls[i % 3]} />
          {v === "de" ? <path d={`M${X + i * 340} ${700 + (i % 2) * 70} L${X + i * 340 + 160} ${540 + (i % 2) * 70} L${X + i * 340 + 320} ${700 + (i % 2) * 70} Z`} fill={P.roofs} />
            : <rect x={X + i * 340 - 10} y={676 + (i % 2) * 70} width={340} height={34} fill={P.roofs} />}
          {v === "de" ? [0, 1, 2].map((k) => <rect key={k} x={X + i * 340 + 20 + k * 100} y={760 + (i % 2) * 70} width={12} height={500} fill="#6B4226" />) : null}
          {[0, 1].map((r) => [0, 1].map((c) => (
            <g key={`${r}${c}`} transform={`translate(${X + i * 340 + 60 + c * 140} ${800 + (i % 2) * 70 + r * 230})`}>
              <rect width={90} height={140} rx={v === "pt" ? 6 : 44} fill="#2B3A55" stroke="#FFFFFF" strokeWidth={8} />
              {v === "fr" ? <rect x={-10} y={120} width={110} height={30} fill="none" stroke="#1B1B1B" strokeWidth={6} /> : null}
              {v === "it" || v === "de" ? [0, 1, 2, 3].map((k) => <circle key={k} cx={8 + k * 25} cy={150} r={16} fill={k % 2 ? "#E83E8C" : "#FF6FA8"} />) : null}
            </g>)))}
          {v === "pt" ? Array.from({ length: 8 }, (_, k) => <rect key={k} x={X + i * 340 + (k % 4) * 80} y={1300 + Math.floor(k / 4) * 80} width={74} height={74} fill="#FFFFFF" stroke={P.door} strokeWidth={10} />) : null}
        </g>
      ))}
      {P.awning ? [0, 1, 2, 3, 4, 5, 6, 7].map((k) => <path key={k} d={`M${120 + k * 90} 1180 h90 l-10 70 h-70 Z`} fill={k % 2 ? P.awning : "#FFFFFF"} />) : null}
      <rect x={X} y={1330} width={WD} height={150} fill={mix(P.walls[0], "#000000", 0.1)} />
      <rect x={X} y={FLOOR} width={WD} height={700} fill={P.floor} />
      {Array.from({ length: 9 }, (_, i) => <path key={i} d={`M${X + i * 200} ${FLOOR} L${X - 260 + i * 270} 2100`} stroke={P.line} strokeWidth={6} />)}
      {[1540, 1640, 1780].map((y) => <rect key={y} x={X} y={y} width={WD} height={6} fill={P.line} />)}
      <ellipse cx={600} cy={1665} rx={540} ry={100} fill={P.rug[0]} /><ellipse cx={600} cy={1665} rx={460} ry={78} fill={P.rug[1]} /><ellipse cx={600} cy={1665} rx={400} ry={64} fill={P.rug[0]} />
      <Plant x={120} y={1540} s={1.1} t={t} pot={P.pot} />
    </g>
  );
};

const Blossom: React.FC<{ t: number; v: string }> = ({ t, v }) => {
  const zh = v === "zh";
  return (
    <g>
      <rect x={X} y={-200} width={WD} height={1700} fill={zh ? "#FFD9A8" : "#FDE3EC"} />
      <circle cx={960} cy={720} r={140} fill={zh ? "#FF9F5A" : "#FF8FA8"} opacity={0.85} />
      <path d={`M${X} 1180 L 60 860 L 360 1180 L 640 760 L 1000 1180 L 1340 900 V1500 H${X} Z`} fill={zh ? "#C9A27A" : "#B8C7E0"} opacity={0.7} />
      {/* a low wall with a round moon gate */}
      <rect x={X} y={1060} width={WD} height={420} fill={zh ? "#B3261E" : "#F6F1E7"} />
      <rect x={X} y={1030} width={WD} height={40} fill={zh ? "#2F2A26" : "#4A4F5C"} />
      <circle cx={520} cy={1300} r={190} fill={zh ? "#FFD9A8" : "#FDE3EC"} />
      <circle cx={520} cy={1300} r={190} fill="none" stroke={zh ? "#2F2A26" : "#4A4F5C"} strokeWidth={16} />
      {/* blossom branches (pink) or lanterns (red) */}
      <path d="M -260 120 Q 200 260 560 180 Q 820 120 1340 260" stroke="#5B3A2A" strokeWidth={26} fill="none" />
      {zh
        ? [0, 1, 2, 3, 4].map((i) => (
          <g key={i} transform={`translate(${-80 + i * 300} ${250 + 60 * Math.sin(i)}) rotate(${4 * Math.sin(t * 1.6 + i)})`}>
            <line x1={0} y1={-60} x2={0} y2={0} stroke="#2F2A26" strokeWidth={6} /><ellipse cx={0} cy={70} rx={70} ry={80} fill="#E0301E" /><rect x={-40} y={-6} width={80} height={14} rx={5} fill="#F2C94C" /><rect x={-40} y={134} width={80} height={14} rx={5} fill="#F2C94C" />
            <line x1={0} y1={148} x2={0} y2={200} stroke="#F2C94C" strokeWidth={6} />
          </g>))
        : Array.from({ length: 40 }, (_, i) => <circle key={i} cx={-240 + rand("bx", i) * 1560} cy={140 + Math.sin(i) * 60 + rand("by", i) * 160} r={22 + 14 * rand("br", i)} fill={i % 3 ? "#FFB7CB" : "#FF8FB0"} />)}
      {!zh ? Array.from({ length: 14 }, (_, i) => { const y = ((rand("py", i) * 1400 + t * 60) % 1400) + 200; return <ellipse key={i} cx={-200 + rand("px", i) * 1500 + 40 * Math.sin(t + i)} cy={y} rx={10} ry={7} fill="#FFB7CB" transform={`rotate(${(t * 90 + i * 30) % 360} ${-200 + rand("px", i) * 1500} ${y})`} />; }) : null}
      <rect x={X} y={FLOOR} width={WD} height={700} fill={zh ? "#C9B48E" : "#D9CBB0"} />
      {Array.from({ length: 9 }, (_, i) => <path key={i} d={`M${X + i * 200} ${FLOOR} L${X - 260 + i * 270} 2100`} stroke={zh ? "#AE9870" : "#BFAF92"} strokeWidth={6} />)}
      <ellipse cx={600} cy={1665} rx={540} ry={100} fill={zh ? "#B3261E" : "#3D5A80"} /><ellipse cx={600} cy={1665} rx={460} ry={78} fill="#F2C94C" /><ellipse cx={600} cy={1665} rx={400} ry={64} fill={zh ? "#B3261E" : "#3D5A80"} />
      <Plant x={120} y={1540} s={1.1} t={t} pot={zh ? "#2F2A26" : "#3D5A80"} />
    </g>
  );
};

const Snow: React.FC<{ t: number }> = ({ t }) => (
  <g>
    <rect x={X} y={-200} width={WD} height={1700} fill="#B9D7EE" />
    <path d={`M${X} 1150 Q 200 980 600 1100 Q 1000 1000 1340 1120 V1500 H${X} Z`} fill="#FFFFFF" />
    {[[-120, 1.1], [1120, 0.9]].map(([x, s], i) => (
      <g key={i} transform={`translate(${x} 1160) scale(${s})`}><rect x={-14} y={-40} width={28} height={60} fill="#5B3A2A" />
        {[0, 1, 2].map((k) => <path key={k} d={`M0 ${-300 + k * 90} L${-110 - k * 30} ${-150 + k * 90} H${110 + k * 30} Z`} fill="#2E6B4F" stroke="#FFFFFF" strokeWidth={10} />)}</g>))}
    {/* a wooden house with carved window frames */}
    <g transform="translate(560 0)">
      <rect x={-340} y={760} width={680} height={720} fill="#8B4A2B" />
      {Array.from({ length: 12 }, (_, k) => <rect key={k} x={-340} y={790 + k * 58} width={680} height={8} fill="#6E3820" />)}
      <path d="M-400 780 L0 460 L400 780 Z" fill="#FFFFFF" /><path d="M-370 790 L0 500 L370 790 Z" fill="#3F6FA8" />
      {[-170, 170].map((x) => <g key={x} transform={`translate(${x} 900)`}><rect x={-80} y={0} width={160} height={190} fill="#FFE08A" /><path d="M-100 0 L0 -60 L100 0 Z" fill="#FFFFFF" /><rect x={-100} y={190} width={200} height={24} fill="#FFFFFF" /><rect x={-6} y={0} width={12} height={190} fill="#FFFFFF" /></g>)}
    </g>
    <rect x={X} y={1330} width={WD} height={150} fill="#E9F2FA" />
    <rect x={X} y={FLOOR} width={WD} height={700} fill="#F4F8FC" />
    {[1540, 1640, 1780].map((y) => <rect key={y} x={X} y={y} width={WD} height={6} fill="#D7E4F0" />)}
    <ellipse cx={600} cy={1665} rx={540} ry={100} fill="#C0392B" /><ellipse cx={600} cy={1665} rx={460} ry={78} fill="#F2C94C" /><ellipse cx={600} cy={1665} rx={400} ry={64} fill="#C0392B" />
    {Array.from({ length: 60 }, (_, i) => <circle key={i} cx={-240 + rand("sx", i) * 1560 + 30 * Math.sin(t * 1.3 + i)} cy={((rand("sy", i) * 1700 + t * (70 + 50 * rand("sv", i))) % 1700) - 100} r={5 + 6 * rand("sr", i)} fill="#FFFFFF" />)}
  </g>
);

const Desert: React.FC<{ t: number }> = ({ t }) => (
  <g>
    <rect x={X} y={-200} width={WD} height={1700} fill="#FFC27A" />
    <circle cx={980} cy={720} r={150} fill="#FFF1B8" />
    <path d={`M${X} 1120 Q 100 960 460 1090 Q 820 940 1340 1080 V1500 H${X} Z`} fill="#E9A55C" />
    <path d={`M${X} 1220 Q 300 1110 700 1200 Q 1000 1140 1340 1210 V1500 H${X} Z`} fill="#D98E45" />
    {[[60, 1.2], [1200, 1.0]].map(([x, s], i) => (
      <g key={i} transform={`translate(${x} 1300) scale(${s})`}><path d="M-12 0 Q -30 -200 10 -420 L 30 -420 Q 4 -200 14 0 Z" fill="#8A5A2B" />
        {[-70, -30, 10, 50, 90, 140].map((a, k) => <path key={k} d="M0 0 Q 90 -40 190 20 Q 90 -10 0 0 Z" fill={k % 2 ? "#2F8F57" : "#3BAA68"} transform={`translate(20 -420) rotate(${a + 3 * Math.sin(t * 1.4 + k)})`} />)}</g>))}
    {/* a tent canopy with a striped edge */}
    <path d="M -260 120 Q 540 380 1340 120 V -200 H -260 Z" fill="#8E2F3C" />
    {Array.from({ length: 16 }, (_, k) => <path key={k} d={`M${-260 + k * 100} ${120 + 260 * Math.sin(Math.PI * k / 16)} l50 70 l50 -70 Z`} fill={k % 2 ? "#F2C94C" : "#FFFFFF"} />)}
    <rect x={X} y={1330} width={WD} height={150} fill="#C77B3B" />
    <rect x={X} y={FLOOR} width={WD} height={700} fill="#E7C08A" />
    {Array.from({ length: 9 }, (_, i) => <path key={i} d={`M${X + i * 200} ${FLOOR} L${X - 260 + i * 270} 2100`} stroke="#CFA56C" strokeWidth={6} />)}
    <ellipse cx={600} cy={1665} rx={540} ry={100} fill="#8E2F3C" /><ellipse cx={600} cy={1665} rx={460} ry={78} fill="#F2C94C" /><ellipse cx={600} cy={1665} rx={400} ry={64} fill="#1E6F6A" />
    {[0, 1, 2].map((i) => <g key={i} transform={`translate(${220 + i * 380} 1080)`}><path d="M-40 0 h80 l-14 -90 h-52 Z" fill="#C9A227" /><ellipse cx={0} cy={-96} rx={34} ry={12} fill="#F2C94C" /><ellipse cx={0} cy={-80} rx={40 + 6 * Math.sin(t * 4 + i)} ry={60} fill="#FFDE8A" opacity={0.25} /></g>)}
  </g>
);

export const PlaceB: React.FC<{ kind: string; t: number; beat: number; party: boolean }> = ({ kind, t, beat, party }) => (
  <g>
    {kind === "terrace" ? <Terrace t={t} /> : kind.startsWith("street:") ? <Street t={t} v={kind.slice(7)} />
      : kind.startsWith("blossom:") ? <Blossom t={t} v={kind.slice(8)} /> : kind === "snow" ? <Snow t={t} /> : kind === "desert" ? <Desert t={t} /> : <Courtyard t={t} />}
    {party ? (
      <g>
        {Array.from({ length: 44 }, (_, i) => {   // confetti
          const y = ((rand("cy", i) * 1500 + t * (220 + 160 * rand("cv", i))) % 1500) + 60;
          return <rect key={i} x={-60 + rand("cx", i) * 1200 + 26 * Math.sin(t * 3 + i)} y={y} width={18} height={28} rx={4} fill={["#FF4D6D", "#FFD23F", "#3DDC84", "#4FD8FF", "#B48CFF"][i % 5]} transform={`rotate(${(t * 220 + i * 40) % 360} ${-60 + rand("cx", i) * 1200} ${y})`} />;
        })}
        {[0, 1, 2, 3, 4, 5].map((i) => { const u = (beat / 4 + i / 6) % 1; return (
          <g key={i} transform={`translate(${130 + i * 165 + 30 * Math.sin(beat + i)} ${1150 - 480 * u}) scale(1.3)`} opacity={Math.sin(Math.PI * u)} fill="#FFFFFF" stroke={INK} strokeWidth={4}><ellipse cx={0} cy={0} rx={17} ry={13} transform="rotate(-18)" /><path d="M12 -4 V-66 Q 30 -56 34 -34 Q 26 -46 18 -46 V-4 Z" /></g>); })}
      </g>
    ) : null}
  </g>
);
