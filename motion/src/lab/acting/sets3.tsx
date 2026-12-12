// acting/sets3.tsx (round 5): period and place sets. printshop (1800s newspaper print room), oldstreet (gas-lit brick
// street, optional election banner), diner (a burger restaurant, no brand), medina (old sandstone town), studyhall
// (arched study hall with lamps and rugs). Drawn in code only (own work, see acting/LICENSES.md).
import React from "react";
import { mix, rand, rgba } from "../kit/core";

const WALL_Y = 1150;
export const SETS3 = new Set(["printshop", "oldstreet", "diner", "medina", "studyhall"]);
type A = { w: number; u: number; t: number; seed: string; accent: string; text?: string; sky: React.ReactNode };
const FONT = { fontFamily: "Poppins ExtraBold", fontWeight: 800 } as const;

const PrintShop: React.FC<A> = ({ w, u, t, sky }) => {
  const k = Math.min(1, w / 1080 + 0.15), pull = 0.5 + 0.5 * Math.sin(t * 2.6);
  return (
    <g>
      <rect x={-200} y={0} width={w + 400} height={WALL_Y} fill="#A9825A" />
      {Array.from({ length: Math.ceil((w + 400) / 110) }).map((_, i) => <rect key={i} x={-200 + i * 110} y={0} width={6} height={WALL_Y} fill="#000" opacity={0.12} />)}
      <rect x={-200} y={470} width={w + 400} height={34} fill="#6B4423" />
      <svg x={w * 0.06} y={600} width={230} height={320} viewBox="0 560 1080 900" preserveAspectRatio="xMidYMid slice">{sky}</svg>
      <rect x={w * 0.06} y={600} width={230} height={320} fill="none" stroke="#5A3A22" strokeWidth={18} /><path d={`M${w * 0.06 + 115} 600 V920 M${w * 0.06} 706 H${w * 0.06 + 230} M${w * 0.06} 813 H${w * 0.06 + 230}`} stroke="#5A3A22" strokeWidth={9} />
      {/* printed sheets drying on a line */}
      <path d={`M-200 560 Q ${w / 2} 610 ${w + 200} 560`} stroke="#4A2E14" strokeWidth={5} fill="none" />
      {Array.from({ length: Math.ceil(w / 170) }).map((_, i) => (
        <g key={i} transform={`translate(${90 + i * 170} ${578 + 14 * Math.sin((i * 170 + 90) / w * Math.PI)}) rotate(${3 * Math.sin(t * 1.8 + i)})`}>
          <rect x={-50} y={0} width={100} height={128} fill="#F3E6C6" /><rect x={-40} y={12} width={80} height={16} fill="#4A3214" />{[0, 1, 2, 3, 4].map((j) => <rect key={j} x={-40} y={40 + j * 16} width={j % 2 ? 66 : 80} height={6} fill="#8C7B5C" />)}
        </g>
      ))}
      {/* hand press: frame, screw, platen that goes down when the lever swings */}
      <g transform={`translate(${w * 0.74} ${WALL_Y + 10}) scale(${k})`}>
        <rect x={-170} y={-520} width={44} height={520} fill="#4A2E14" /><rect x={126} y={-520} width={44} height={520} fill="#4A2E14" /><rect x={-190} y={-550} width={380} height={60} rx={8} fill="#5A3A22" />
        <rect x={-18} y={-490} width={36} height={150 + 60 * pull} fill="#7A8292" /><rect x={-120} y={-350 + 60 * pull} width={240} height={44} rx={6} fill="#3A2716" />
        <path d={`M0 -420 L${-170 + 70 * pull} ${-400 + 20 * pull}`} stroke="#8B5A2B" strokeWidth={18} strokeLinecap="round" />
        <rect x={-160} y={-230} width={320} height={40} fill="#6B4423" /><rect x={-110} y={-244} width={220} height={14} fill="#F3E6C6" /><rect x={-150} y={-190} width={30} height={190} fill="#4A2E14" /><rect x={120} y={-190} width={30} height={190} fill="#4A2E14" />
      </g>
      <rect x={-200} y={WALL_Y} width={w + 400} height={800} fill={mix("#7A5634", "#1A120A", 0.3 * u)} />
      {Array.from({ length: 8 }).map((_, i) => <rect key={i} x={-200} y={WALL_Y + 20 + i * i * 14 + i * 20} width={w + 400} height={5} fill="#000" opacity={0.16} />)}
      <g transform={`translate(${w * 0.1} 1800)`}><rect x={-60} y={-130} width={300} height={130} fill="#F3E6C6" />{[0, 1, 2, 3, 4].map((i) => <rect key={i} x={-60} y={-112 + i * 24} width={300} height={4} fill="#B89F6E" />)}<rect x={60} y={-134} width={18} height={136} fill="#8B5A2B" /></g>
      <g transform={`translate(${w * 0.84} 1780)`}><ellipse cx={0} cy={0} rx={86} ry={26} fill="#1B1410" /><rect x={-86} y={-96} width={172} height={96} fill="#3A2A1E" /><ellipse cx={0} cy={-96} rx={86} ry={26} fill="#0B0B10" /></g>
    </g>
  );
};

const OldStreet: React.FC<A> = ({ w, u, t, text, sky }) => {
  const n = Math.ceil((w + 400) / 250), lit = Math.max(0, Math.min(1, (u - 0.35) / 0.3));
  return (
    <g>
      {sky}
      {Array.from({ length: n }).map((_, i) => {
        const x = -200 + i * 250, h = 430 + (i % 3) * 60, c = mix(["#9C5040", "#B0694A", "#8A4638"][i % 3], "#1A1426", 0.5 * u);
        return (
          <g key={i}>
            <path d={`M${x - 6} ${1140 - h} L${x + 122} ${1140 - h - 100} L${x + 250} ${1140 - h} Z`} fill={mix("#4A4450", "#14121C", 0.5 * u)} /><rect x={x + 170} y={1140 - h - 130} width={34} height={90} fill={c} />
            <rect x={x} y={1140 - h} width={244} height={h} fill={c} />
            {[0, 1].map((r) => [0, 1].map((cc) => <g key={`${r}${cc}`}><rect x={x + 34 + cc * 106} y={1170 - h + r * 140} width={66} height={94} fill={mix("#DCE6F2", "#FFD98A", lit)} /><path d={`M${x + 67 + cc * 106} ${1170 - h + r * 140} v94 M${x + 34 + cc * 106} ${1217 - h + r * 140} h66`} stroke="#F3E6C6" strokeWidth={7} /><rect x={x + 18 + cc * 106} y={1170 - h + r * 140} width={14} height={94} fill="#2F4A3A" /><rect x={x + 102 + cc * 106} y={1170 - h + r * 140} width={14} height={94} fill="#2F4A3A" /></g>))}
            <rect x={x + 90} y={1012} width={64} height={128} rx={6} fill="#3D2416" /><circle cx={x + 144} cy={1080} r={5} fill="#D4AF37" />
          </g>
        );
      })}
      <rect x={-200} y={1136} width={w + 400} height={800} fill={mix("#8E8778", "#17151F", 0.5 * u)} />
      {Array.from({ length: 13 }).map((_, r) => Array.from({ length: Math.ceil((w + 400) / 104) }).map((__, c) => <rect key={`${r}-${c}`} x={-200 + c * 104 + (r % 2) * 52} y={1148 + r * 60} width={92} height={48} rx={18} fill={mix(rand("cob", r, c) > 0.5 ? "#9D9686" : "#837C6D", "#17151F", 0.5 * u)} />))}
      {[0.05, 0.95].map((k, i) => (
        <g key={i} transform={`translate(${w * k} 1190)`}><rect x={-8} y={-430} width={16} height={430} fill="#23262E" /><path d="M-30 -430 H30 L22 -510 H-22 Z" fill={mix("#E8EDF5", "#FFE08A", lit)} stroke="#23262E" strokeWidth={8} /><path d="M-34 -510 H34 L0 -548 Z" fill="#23262E" />{lit > 0 ? <circle cy={-470} r={90} fill={rgba("#FFE08A", 0.25 * lit)} /> : null}</g>
      ))}
      {text ? (
        <g transform={`translate(${w / 2} ${745 + 4 * Math.sin(t * 2)})`}>
          <path d={`M${-w * 0.5} -70 L${-w * 0.36} -50 M${w * 0.5} -70 L${w * 0.36} -50`} stroke="#4A2E14" strokeWidth={7} />
          <path d={`M${-w * 0.38} -62 Q 0 ${-34 + 8 * Math.sin(t * 2.4)} ${w * 0.38} -62 V 46 Q 0 ${74 + 8 * Math.sin(t * 2.4)} ${-w * 0.38} 46 Z`} fill="#F3E6C6" stroke="#B03A2E" strokeWidth={12} />
          <text y={30} textAnchor="middle" fontSize={Math.min(84, (w * 1.02) / Math.max(5, text.length))} fill="#23407A" {...FONT}>{text}</text>
        </g>
      ) : null}
    </g>
  );
};

const BurgerPic: React.FC<{ x: number; y: number; k: number }> = ({ x, y, k }) => (
  <g transform={`translate(${x} ${y}) scale(${k})`}>
    <path d="M-60 -10 Q -60 -66 0 -68 Q 60 -66 60 -10 Z" fill="#E0A04A" /><rect x={-66} y={-10} width={132} height={14} rx={7} fill="#5FB548" /><rect x={-62} y={4} width={124} height={20} rx={9} fill="#7A3F1D" /><rect x={-62} y={22} width={124} height={8} fill="#F4C430" /><path d="M-58 30 H58 Q 58 54 0 56 Q -58 54 -58 30 Z" fill="#D9913F" />
  </g>
);

const Diner: React.FC<A> = ({ w, u, t, accent }) => {
  const k = Math.min(1, w / 1080 + 0.1), n = Math.max(1, Math.round(w / 360));
  return (
    <g>
      <rect x={-200} y={0} width={w + 400} height={WALL_Y} fill="#F6E3C0" /><rect x={-200} y={470} width={w + 400} height={250} fill="#7A2E2A" />
      {Array.from({ length: n + 1 }).map((_, i) => { const cw = w / n; return <g key={i}><rect x={i * cw - cw * 0.45 + cw / 2} y={490} width={cw * 0.9} height={210} rx={12} fill="#2B1A18" stroke="#F2C14E" strokeWidth={7} /><BurgerPic x={i * cw + cw / 2 - cw * 0.18} y={600} k={0.95 * k} /><rect x={i * cw + cw / 2 + cw * 0.04} y={548} width={cw * 0.3} height={16} rx={8} fill="#F6E3C0" /><rect x={i * cw + cw / 2 + cw * 0.04} y={590} width={cw * 0.22} height={16} rx={8} fill="#F6E3C0" /><rect x={i * cw + cw / 2 + cw * 0.04} y={632} width={cw * 0.26} height={16} rx={8} fill={accent} /></g>; })}
      {Array.from({ length: Math.ceil((w + 400) / 60) }).map((_, i) => <rect key={i} x={-200 + i * 60} y={WALL_Y - 120} width={60} height={60} fill={i % 2 ? "#C0392B" : "#FFFFFF"} />)}
      {/* counter with trays and burgers sliding along */}
      <rect x={-200} y={WALL_Y - 190} width={w + 400} height={34} rx={8} fill="#E6EAF0" /><rect x={-200} y={WALL_Y - 156} width={w + 400} height={176} fill="#C0392B" /><rect x={-200} y={WALL_Y - 100} width={w + 400} height={12} fill="#F2C14E" />
      {Array.from({ length: Math.ceil((w + 400) / 220) }).map((_, i) => { const x = ((i * 220 + t * 70) % (w + 400)) - 200; return <g key={i}><rect x={x - 70} y={WALL_Y - 204} width={140} height={14} rx={6} fill="#8A5A34" /><BurgerPic x={x} y={WALL_Y - 250} k={0.72} /></g>; })}
      <rect x={-200} y={WALL_Y + 20} width={w + 400} height={800} fill="#E9DCC8" />
      {Array.from({ length: 6 }).map((_, r) => Array.from({ length: Math.ceil((w + 400) / 130) }).map((__, c) => (r + c) % 2 ? <rect key={`${r}${c}`} x={-200 + c * 130} y={WALL_Y + 20 + r * 130} width={130} height={130} fill="#D8B9A0" /> : null))}
      <g transform={`translate(${w * 0.5} 1800)`}><rect x={-w * 0.3} y={-40} width={w * 0.6} height={36} rx={14} fill="#C0392B" /><rect x={-12} y={-4} width={24} height={160} fill="#7A8292" /><BurgerPic x={-w * 0.14} y={-96} k={1.1 * k} /><path d={`M${w * 0.1} -150 h${80 * k} l-12 110 h${-56 * k} Z`} fill="#FFF" /><rect x={w * 0.1 + 34 * k} y={-200} width={10} height={60} fill={accent} /></g>
      <rect x={-200} y={0} width={w + 400} height={1920} fill={rgba("#0B1433", 0.2 * u)} />
    </g>
  );
};

const Medina: React.FC<A> = ({ w, u, t, sky }) => {
  const nt = (c: string) => mix(c, "#1A1730", 0.55 * u);
  return (
    <g>
      {sky}
      <path d={`M-200 900 Q ${w * 0.3} 760 ${w * 0.6} 880 T ${w + 200} 820 V 1200 H -200 Z`} fill={nt("#A9A46A")} />
      <g transform={`translate(${w * 0.8} 1120)`}><rect x={-52} y={-470} width={104} height={470} fill={nt("#E8D2A0")} /><rect x={-64} y={-480} width={128} height={26} fill={nt("#2E7D5A")} /><rect x={-30} y={-560} width={60} height={84} fill={nt("#E8D2A0")} /><path d="M-38 -560 L0 -612 L38 -560 Z" fill={nt("#2E7D5A")} />{[-390, -280, -170].map((y) => <path key={y} d={`M-18 ${y + 56} V${y + 16} Q 0 ${y - 10} 18 ${y + 16} V${y + 56} Z`} fill={nt("#7A5C3A")} />)}</g>
      {Array.from({ length: Math.ceil((w + 400) / 150) }).map((_, i) => { const h = 190 + rand("med", i) * 150, x = -200 + i * 150; return <g key={i}><rect x={x} y={1120 - h} width={158} height={h + 20} fill={nt(["#E3C48D", "#D6B27A", "#EAD3A6"][i % 3])} /><rect x={x - 4} y={1120 - h} width={166} height={14} fill={nt("#C49A5E")} /><path d={`M${x + 30} 1120 V1060 Q ${x + 56} 1016 ${x + 82} 1060 V1120 Z`} fill={nt("#2E6D7A")} /><rect x={x + 98} y={1150 - h} width={32} height={46} fill={mix("#7A5C3A", "#FFD98A", u)} /></g>; })}
      <rect x={-200} y={1120} width={w + 400} height={800} fill={nt("#DDBF8A")} />
      {Array.from({ length: 22 }).map((_, i) => <ellipse key={i} cx={rand("ms", i, 1) * w} cy={1170 + rand("ms", i, 2) * 720} rx={30 + 40 * rand("ms", i, 3)} ry={9} fill="#000" opacity={0.07} />)}
      {[0.08, 0.9].map((x, i) => <g key={i} transform={`translate(${w * x} ${1800 - i * 60})`}><path d="M-60 0 Q -86 -110 -30 -150 H30 Q 86 -110 60 0 Z" fill={nt("#B5653A")} /><rect x={-38} y={-166} width={76} height={20} rx={8} fill={nt("#8E4A28")} /><path d="M-66 -70 H66" stroke={nt("#E8D2A0")} strokeWidth={8} /></g>)}
      <g transform={`translate(${w * 0.06} 1150)`}><rect x={-12} y={-400} width={24} height={400} fill="#8B5A2B" />{[-70, -25, 20, 65, 110].map((a, i) => <path key={i} d="M0 -400 q 90 -30 170 40 q -86 -20 -170 -40 Z" fill={nt("#3E9A4C")} transform={`rotate(${a + 4 * Math.sin(t * 1.3 + i)} 0 -400)`} />)}</g>
    </g>
  );
};

const StudyHall: React.FC<A> = ({ w, u, t, accent }) => {
  const n = Math.max(2, Math.round(w / 300)), aw = w / n;
  return (
    <g>
      <rect x={-200} y={0} width={w + 400} height={WALL_Y} fill="#EFE2C4" /><rect x={-200} y={960} width={w + 400} height={190} fill="#2E7D7A" />
      {Array.from({ length: Math.ceil((w + 400) / 50) }).map((_, i) => [0, 1, 2].map((r) => <path key={`${i}${r}`} d={`M${-200 + i * 50 + 25} ${972 + r * 60} l 18 24 l -18 24 l -18 -24 Z`} fill={(i + r) % 2 ? "#F2C14E" : "#EFE2C4"} opacity={0.8} />))}
      {Array.from({ length: n }).map((_, i) => { const cx = i * aw + aw / 2; return <g key={i}><path d={`M${cx - aw * 0.38} 1150 V 800 Q ${cx - aw * 0.46} 640 ${cx} 590 Q ${cx + aw * 0.46} 640 ${cx + aw * 0.38} 800 V 1150 Z`} fill="#C9AE78" /><path d={`M${cx - aw * 0.32} 1150 V 806 Q ${cx - aw * 0.38} 670 ${cx} 630 Q ${cx + aw * 0.38} 670 ${cx + aw * 0.32} 806 V 1150 Z`} fill={mix("#8A6A45", "#2A1E30", 0.4 * u)} />
        {/* shelves of manuscripts inside each arch */}
        {[0, 1, 2].map((r) => <g key={r}><rect x={cx - aw * 0.3} y={880 + r * 90} width={aw * 0.6} height={10} fill="#4A2E14" />{Array.from({ length: Math.floor((aw * 0.56) / 26) }).map((__, j) => <rect key={j} x={cx - aw * 0.28 + j * 26} y={880 + r * 90 - 44 - ((j * 7 + r * 5) % 18)} width={20} height={44 + ((j * 7 + r * 5) % 18)} fill={["#8E2C3A", "#2E6D7A", "#B5853A", "#5A3A22"][(j + r + i) % 4]} />)}</g>)}</g>; })}
      {Array.from({ length: n + 1 }).map((_, i) => <g key={i}><rect x={i * aw - 22} y={700} width={44} height={450} fill="#F7EEDA" /><rect x={i * aw - 34} y={690} width={68} height={28} fill="#D4BE8E" /></g>)}
      {[0.25, 0.75].map((x, i) => <g key={i} transform={`translate(${w * x} 470) rotate(${2 * Math.sin(t * 1.4 + i)})`}><path d="M0 0 V150" stroke="#B8860B" strokeWidth={6} /><path d="M-34 150 H34 L46 210 Q 0 250 -46 210 Z" fill="#FFD98A" stroke="#B8860B" strokeWidth={7} /><circle cy={195} r={110} fill="#FFE8A6" opacity={0.16 + 0.04 * Math.sin(t * 5 + i)} /></g>)}
      <rect x={-200} y={WALL_Y} width={w + 400} height={800} fill="#B58A5A" />
      <rect x={-40} y={1240} width={w + 80} height={620} rx={14} fill="#8E2C3A" /><rect x={-10} y={1270} width={w + 20} height={560} rx={10} fill="none" stroke="#F2C14E" strokeWidth={12} />
      {Array.from({ length: Math.ceil(w / 150) }).map((_, i) => [1500, 1660].map((y) => <path key={`${i}${y}`} d={`M${75 + i * 150} ${y} l 44 56 l -44 56 l -44 -56 Z`} fill={i % 2 ? "#2E7D7A" : "#F2C14E"} opacity={0.85} />))}
      <rect x={0} y={0} width={1} height={1} fill={accent} opacity={0} />
    </g>
  );
};

export const Set3: React.FC<A & { kind: string }> = ({ kind, ...a }) =>
  kind === "printshop" ? <PrintShop {...a} /> : kind === "oldstreet" ? <OldStreet {...a} /> : kind === "diner" ? <Diner {...a} /> : kind === "medina" ? <Medina {...a} /> : <StudyHall {...a} />;
