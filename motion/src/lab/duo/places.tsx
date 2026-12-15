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

export const PlaceB: React.FC<{ kind: string; t: number; beat: number; party: boolean }> = ({ kind, t, beat, party }) => (
  <g>
    {kind === "terrace" ? <Terrace t={t} /> : <Courtyard t={t} />}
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
