// story2d/cloud.tsx: scenes for "How much does one fluffy cloud weigh?" (2026-12-14): a typical cumulus, 500,000 kg of water
// (earthdate.org/episodes/puffy-clouds-weigh-in; livescience.com/how-much-does-a-cloud-weigh). Clouds, elephants and one sheep.
import React from "react";
import { FONT } from "../kit/core";
import { A, Bang, Bg as Back, Box, Cam, Dot, Eye, INK, L, Line, P, Puff, R, Rays, Scene, Speed, Tube, Word, back, drop, io, out, ring } from "./kit";

const BLOBS = [[-235, -62, 92], [-130, -130, 128], [20, -190, 160], [170, -120, 122], [262, -58, 84], [-40, -80, 130], [100, -70, 120]];
/** A cumulus with a flat base; origin in the middle of the base. sq > 0 squashes it. */
const Cloud: React.FC<{ x: number; y: number; s?: number; f: number; sq?: number; r?: number; c?: string; lo?: string }> = ({ x, y, s = 1, f, sq = 0, r = 0, c = "#FFFFFF", lo = "#BFD6F2" }) => {
  const b = BLOBS.map(([a, d, e], i) => [a, d, e + 5 * Math.sin(f * 0.12 + i * 1.7)]);
  return (
    <g transform={`translate(${x} ${y}) rotate(${r}) scale(${s * (1 + sq * 0.5)} ${s * (1 - sq)})`}>
      <rect x={-330} y={-100} width={680} height={110} rx={54} fill={INK} />{b.map(([a, d, e], i) => <circle key={i} cx={a} cy={d} r={e + 10} fill={INK} />)}
      <rect x={-320} y={-90} width={660} height={90} rx={44} fill={lo} />{b.map(([a, d, e], i) => <circle key={i} cx={a} cy={d} r={e} fill={lo} />)}
      {b.map(([a, d, e], i) => <circle key={i} cx={a - 8} cy={d - 26} r={e - 26} fill={c} />)}<rect x={-250} y={-104} width={500} height={50} rx={25} fill={c} />
      {[[-150, -160, 60], [10, -240, 82], [180, -150, 54]].map(([a, d, e], i) => <path key={i} d={`M ${a - e} ${d} Q ${a - e * 0.8} ${d - e * 0.8} ${a} ${d - e}`} fill="none" stroke="#DCE9F8" strokeWidth={13} strokeLinecap="round" />)}
    </g>
  );
};
/** Elephant from the side, facing right; origin on the ground between the feet. up: trunk raised 0..1. */
const Elephant: React.FC<{ x: number; y: number; s?: number; f?: number; up?: number; r?: number; flip?: boolean; c?: string; walk?: number; shut?: boolean }> = ({ x, y, s = 1, f = 0, up = 0, r = 0, flip, c = "#9AA7BD", walk = 0, shut }) => {
  const w = (k: number) => walk * 12 * Math.sin(f * 0.4 + k), ear = 6 * Math.sin(f * 0.25);
  return (
    <g transform={`translate(${x} ${y}) rotate(${r}) scale(${flip ? -s : s} ${s})`}>
      <Tube d={`M -150 -190 Q -190 -150 ${-180 + ear} -110`} c={c} w={9} />
      {[[-96, 0], [60, 2]].map(([a, k]) => <Box key={a} x={a - 26 + w(k)} y={-100} w={56} h={100} r={14} c="#7F8CA3" k={9} />)}
      <P d="M -160 -150 Q -160 -275 -10 -275 Q 130 -275 130 -150 Q 130 -72 -10 -72 Q -160 -72 -160 -150 Z" c={c} w={10} />
      {[[-128, 3], [30, 1]].map(([a, k]) => <g key={a}><Box x={a - 26 + w(k)} y={-112} w={60} h={112} r={14} c={c} k={9} /><path d={`M ${a - 14 + w(k)} -14 h 12 M ${a + 10 + w(k)} -14 h 12`} stroke="#F3E9D6" strokeWidth={9} strokeLinecap="round" /></g>)}
      <rect x={-124} y={-140} width={190} height={46} fill={c} />
      <Tube d={up > 0.05 ? `M 222 -190 Q 290 ${-160 - 40 * up} ${262 + 30 * up} ${-200 - 110 * up}` : `M 222 -190 Q 262 -140 238 ${-66 + ear} Q 234 -40 262 -38`} c={c} w={36} k={9} />
      <Dot x={160} y={-214} r={84} c={c} k={10} /><P d="M 196 -156 Q 240 -128 262 -146" c="none" w={0} /><Line d="M 200 -152 Q 236 -120 268 -142" w={26} /><Line d="M 200 -152 Q 236 -120 264 -140" w={12} c="#FFF6DC" />
      <rect x={190} y={-212} width={40} height={40} rx={18} fill={c} />
      {shut ? <path d="M 180 -232 Q 194 -220 208 -232" fill="none" stroke={INK} strokeWidth={8} strokeLinecap="round" /> : <g><circle cx={194} cy={-234} r={15} fill="#fff" stroke={INK} strokeWidth={6} /><circle cx={198} cy={-234} r={7} fill={INK} /></g>}
      <P d={`M 130 -286 Q ${36 + ear} -300 ${40 + ear} -200 Q 56 -128 112 -150 Q 152 -190 130 -286 Z`} c="#B6C1D3" w={9} /><path d={`M 112 -262 Q ${66 + ear} -256 ${68 + ear} -206`} fill="none" stroke="#E7B7BE" strokeWidth={13} strokeLinecap="round" />
    </g>
  );
};
const Sheep: React.FC<{ x: number; y: number; s?: number; f: number; scared?: number; ly?: number; umb?: number }> = ({ x, y, s = 1, f, scared = 0, ly = 0, umb = 0 }) => (
  <g transform={`translate(${x + scared * 7 * Math.sin(f * 2.4)} ${y}) scale(${s})`}>
    {[-60, -20, 30, 66].map((a) => <Box key={a} x={a - 11} y={-64} w={22} h={64} r={8} c="#3C3550" k={6} />)}
    {[[-80, -110, 52], [-30, -150, 60], [40, -146, 58], [78, -100, 48], [0, -90, 62], [-50, -80, 46], [46, -80, 46]].map(([a, b, r], i) => <circle key={i} cx={a} cy={b} r={r + 9} fill={INK} />)}
    {[[-80, -110, 52], [-30, -150, 60], [40, -146, 58], [78, -100, 48], [0, -90, 62], [-50, -80, 46], [46, -80, 46]].map(([a, b, r], i) => <circle key={i} cx={a} cy={b} r={r} fill="#FFF8EA" />)}
    <P d="M 96 -170 Q 150 -190 168 -130 Q 172 -84 134 -80 Q 92 -86 96 -170 Z" c="#3C3550" w={8} /><P d="M 98 -166 Q 62 -170 58 -142 Q 80 -132 102 -144 Z" c="#3C3550" w={7} />
    <Eye x={120} y={-140} r={19} lx={0.2} ly={ly} open={1} pupil={0.5 - 0.2 * scared} /><Eye x={154} y={-140} r={17} lx={0.2} ly={ly} open={1} pupil={0.5 - 0.2 * scared} />
    {umb > 0.02 ? <g transform={`translate(20 -190) scale(${umb})`}><Line d="M 0 40 L 0 -150" w={14} /><P d="M -170 -140 Q -150 -270 0 -280 Q 150 -270 170 -140 Q 130 -170 85 -140 Q 42 -170 0 -140 Q -42 -170 -85 -140 Q -130 -170 -170 -140 Z" c="#E5534B" w={10} /><path d="M -85 -140 Q -80 -240 0 -280 Q 80 -240 85 -140" fill="none" stroke={INK} strokeWidth={7} /></g> : null}
  </g>
);
const Fields: React.FC<{ y: number; id: string; px?: number; a?: string; b?: string; g?: string }> = ({ y, id, px = 0, a = "#5FB4EE", b = "#D9F1FF", g = "#6DBB5A" }) => (
  <g><Back id={id} a={a} b={b} /><P d={`M -900 ${y + 30} Q ${-400 - px * 0.3} ${y - 190} ${100 - px * 0.3} ${y - 10} Q ${500 - px * 0.3} ${y - 220} ${1000 - px * 0.3} ${y - 20} Q 1500 ${y - 170} 2100 ${y + 30} Z`} c="#8CCB74" w={8} />
    <rect x={-1500} y={y} width={4200} height={1800} fill={g} /><Line d={`M -1500 ${y} L 2700 ${y}`} w={9} />
    {Array.from({ length: 22 }, (_, i) => { const x = (((R(1, i) * 3000 - px) % 3000) + 3000) % 3000 - 900, d = R(2, i); return <path key={i} d={`M ${x} ${y + 50 + d * 560} l 10 -26 l 10 26 M ${x + 22} ${y + 50 + d * 560} l 8 -18 l 8 18`} fill="none" stroke="#4C9441" strokeWidth={7} strokeLinecap="round" />; })}</g>
);
const Barn: React.FC<{ x: number; y: number; s?: number }> = ({ x, y, s = 1 }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}><Box x={-80} y={-100} w={160} h={100} c="#D9534A" k={8} /><P d="M -96 -96 L -50 -160 L 50 -160 L 96 -96 Z" c="#5B4A66" w={8} /><Box x={-28} y={-62} w={56} h={62} c="#FFF3DC" k={7} /><path d="M -28 -62 L 28 0 M 28 -62 L -28 0" stroke={INK} strokeWidth={5} /></g>
);

/** 1 a cloud lands on a bathroom scale; the pointer runs round and round. */
const Scale: Scene = ({ f, n }) => {
  const at = 7, k = drop(f, -4, at + 4), h = f >= at, w = ring(f, at, 24), a = h ? Math.min(f - at, 26) * 19 + Math.max(0, f - at - 26) * 11 : 0;
  return (
    <Cam x={540} y={L(850, 880, io(f, 0, n))} z={L(0.98, 1.12, io(f, 0, n))} sy={840} shake={12 * w + (h ? 2.5 : 0)} f={f}>
      <Back id="clA" a="#2F7FC9" b="#A9DCF7" /><Rays x={540} y={760} c="#FFFFFF" f={f} o={0.13} /><rect x={-1200} y={1190} width={3600} height={1500} fill="#3C6E9E" /><Line d="M -1200 1190 L 2400 1190" w={9} />
      <ellipse cx={540} cy={1216} rx={390} ry={34} fill="#2A4F78" />
      <Box x={210} y={840 + 18 * w} w={660} h={50} r={22} c="#FF8A5C" k={12} /><Box x={480} y={890 + 18 * w} w={120} h={30} c="#8E97A8" k={9} />
      <P d="M 270 910 L 810 910 L 880 1210 L 200 1210 Z" c="#F5F1E6" w={12} /><Dot x={540} y={1062} r={126} c="#FFFFFF" k={11} />
      {Array.from({ length: 12 }, (_, i) => <line key={i} x1={540} x2={540} y1={956} y2={i % 3 ? 970 : 984} stroke={INK} strokeWidth={8} strokeLinecap="round" transform={`rotate(${i * 30} 540 1062)`} />)}
      <g transform={`rotate(${a} 540 1062)`}><P d="M 528 1076 L 540 966 L 552 1076 Z" c="#E5534B" w={7} /></g><Dot x={540} y={1062} r={18} c="#FFD23F" k={8} />
      <Cloud x={540} y={L(380, 842, k) + 18 * w} f={f} s={0.98} sq={0.24 * w} /><Puff f={f} at={at} x={540} y={860} r={210} n={12} c="#EAF5FF" />
      {h ? <g>{[-1, 1].map((d) => <Line key={d} d={`M ${540 + d * 400} ${850 - 6 * Math.sin(f)} l ${d * 60} -40 M ${540 + d * 410} 900 l ${d * 74} 0`} c="#fff" w={12} o={0.8} />)}</g> : null}
    </Cam>
  );
};
/** 2a a weather radar swings round and pings the cloud; the wind cups spin. */
const Station: Scene = ({ f, n, label, cue }) => {
  const at = cue("year", 0.3) - 4, sw = L(-62, -34, back(f, 2, 16)), hit = 14;
  return (
    <Cam x={L(500, 540, io(f, 0, n))} y={L(880, 840, io(f, 0, n))} z={L(1.0, 1.08, io(f, 0, n))} sy={830}>
      <Fields id="clS" y={1080} px={f * 2} a="#4C8FE0" b="#FFE3B8" /><Puff f={f} at={hit} x={800} y={560} r={120} c="#EAF5FF" />
      <Cloud x={800 + 8 * ring(f, hit, 20)} y={600} f={f} s={0.56 * back(f, -6, 16)} sq={0.12 * ring(f, hit, 18)} />
      {Array.from({ length: 4 }, (_, i) => { const u = ((f + i * 9) % 36) / 36, d = 130 + 330 * u; return <g key={i} transform={`translate(330 830) rotate(${sw + 4})`} opacity={f > 8 ? Math.sin(u * 3.14) : 0}><path d={`M ${d} ${-40 - 70 * u} Q ${d + 46} 0 ${d} ${40 + 70 * u}`} fill="none" stroke={INK} strokeWidth={26} strokeLinecap="round" /><path d={`M ${d} ${-40 - 70 * u} Q ${d + 46} 0 ${d} ${40 + 70 * u}`} fill="none" stroke="#FF8A5C" strokeWidth={13} strokeLinecap="round" /></g>; })}
      <Box x={190} y={1000} w={290} h={170} r={14} c="#F5F1E6" k={11} /><Box x={236} y={1060} w={76} h={110} c="#E5534B" k={9} /><Box x={362} y={1046} w={84} h={60} r={8} c="#7FD6FF" k={9} />
      <P d="M 290 1004 L 312 840 L 350 840 L 372 1004 Z" c="#8E97A8" w={11} />
      <g transform={`translate(330 830) rotate(${sw})`}><P d="M 20 -150 Q -110 0 20 150 Z" c="#FFFFFF" w={12} /><P d="M 20 -150 Q 62 0 20 150 Q -16 0 20 -150 Z" c="#C9D6E8" w={9} /><Line d="M 24 0 L 112 0" w={14} /><Dot x={118} y={0} r={18} c="#FFD23F" k={8} /></g>
      <Line d="M 780 1170 L 780 930" w={16} /><Dot x={780} y={930} r={13} c="#FFD23F" k={7} />
      {[0, 2.09, 4.19].map((k) => { const x = 780 + 92 * Math.cos(f * 0.42 + k), y = 930 + 18 * Math.sin(f * 0.42 + k); return <g key={k}><Line d={`M 780 930 L ${x} ${y}`} w={9} /><Dot x={x} y={y} r={27} c="#E5534B" k={8} /></g>; })}
      {label ? <g transform={`translate(270 400) rotate(${-6 + 5 * ring(f, at, 24)}) scale(${0.8 * back(f, at, 9)})`}><Box x={-230} y={-112} w={460} h={206} r={34} c="#FFD23F" k={12} /><Word t={label} x={0} y={50} s={152} /></g> : null}
    </Cam>
  );
};
/** 2 a cumulus grows over the fields, its shadow on the farm. */
const Grow: Scene = ({ f, n, label, cue }) => {
  const at = cue("year", 0.2) - 4, g = 0.3 + 0.95 * back(f, 0, 24), y = 760 - 30 * io(f, 0, n);
  return (
    <Cam x={540} y={L(860, 820, io(f, 0, n))} z={L(1.06, 1.0, io(f, 0, n))} sy={820}>
      <Fields id="clB" y={1010} px={f * 3} /><circle cx={930} cy={300} r={74} fill="#FFE27A" stroke={INK} strokeWidth={8} />
      <ellipse cx={540} cy={1130} rx={330 * g} ry={40} fill="#3F8238" opacity={0.75} /><Barn x={300} y={1080} s={0.62} /><Barn x={800} y={1120} s={0.5} />
      {Array.from({ length: 3 }, (_, i) => { const u = (f * 0.03 + i / 3) % 1; return <path key={i} d={`M ${420 + i * 120} ${1040 - 190 * u} q 24 -22 0 -46 q -24 -22 0 -46`} fill="none" stroke="#FFF3C4" strokeWidth={11} strokeLinecap="round" opacity={Math.sin(u * 3.14) * 0.9} />; })}
      <Cloud x={540} y={y} f={f} s={g} />
      {label ? <g transform={`translate(250 350) rotate(${-6 + 5 * ring(f, at, 24)}) scale(${0.8 * back(f, at, 9)})`}><Box x={-230} y={-112} w={460} h={206} r={34} c="#FFD23F" k={12} /><Word t={label} x={0} y={50} s={152} /></g> : null}
    </Cam>
  );
};
/** 3 an industrial scale counts up under the cloud and cracks the ground. */
const Count: Scene = ({ f, n, cue }) => {
  const at = Math.max(10, Math.min(cue("kilo", 0.6) - 8, n - 20)), done = f >= at + 1, w = ring(f, at, 18);
  return (
    <Cam x={540} y={860} z={L(1.0, 1.1, io(f, 0, n))} sy={830} shake={3 + 10 * w} f={f}>
      <Back id="clC" a="#3B2F6B" b="#8E6BC4" /><Rays x={540} y={800} c="#FFFFFF" f={f} o={0.1} /><rect x={-1200} y={1180} width={3600} height={1600} fill="#4C3B78" /><Line d="M -1200 1180 L 2400 1180" w={9} />
      <Line d={`M 250 1190 l ${-70 * A(f, 4, 12)} ${40 * A(f, 4, 12)} l ${-40 * A(f, 8, 12)} ${-14 * A(f, 8, 12)} M 830 1190 l ${70 * A(f, 4, 12)} ${46 * A(f, 4, 12)} l ${60 * A(f, 8, 12)} ${-18 * A(f, 8, 12)}`} w={10} />
      <Cloud x={540} y={850 + 10 * w} f={f} s={1.0} sq={0.1 * out(f, 0, at) + 0.1 * w} />
      <Box x={190} y={846 + 10 * w} w={700} h={46} r={18} c="#AEB6C4" k={11} /><P d="M 240 892 L 840 892 L 890 1180 L 190 1180 Z" c="#FFB347" w={12} />
      <Box x={236} y={946} w={608} h={170} r={22} c="#1C2A22" k={11} /><text x={540} y={1062} textAnchor="middle" fontSize={92} fontWeight={800} fontFamily={FONT} fill={done ? "#FFE27A" : "#7CF29A"}>{done ? "500,000 kg" : ".".repeat(1 + (Math.floor(f / 4) % 3))}</text>
      <Bang f={f} at={at} x={200} y={930} r={120} /><Bang f={f} at={at + 2} x={880} y={930} r={120} />
    </Cam>
  );
};
/** 4 seesaw: the cloud drops on one end and an elephant flies up. */
const Seesaw: Scene = ({ f, n }) => {
  const at = 9, u = out(f, at, 12), k = drop(f, -3, at + 3), tilt = L(11, -13, u) - 5 * ring(f, at + 6, 16), a = (tilt * Math.PI) / 180, e = A(f, at, n - at + 16), ex = 540 + 330 * Math.cos(a), ey = 1040 + 330 * Math.sin(a) - 22;
  const fy = f < at ? ey : ey - 520 * Math.sin(Math.min(1, e * 1.25) * Math.PI * 0.62);
  return (
    <Cam x={540} y={830} z={L(0.98, 1.06, io(f, 0, n))} sy={830} shake={10 * ring(f, at, 14)} f={f}>
      <Fields id="clD" y={1170} a="#FFC56B" b="#FFF0C8" g="#8FBF55" />
      <P d="M 540 1050 L 640 1180 L 440 1180 Z" c="#E5534B" w={12} />
      <g transform={`rotate(${tilt} 540 1040)`}><Box x={110} y={1018} w={860} h={42} r={18} c="#C98A4B" k={11} /></g>
      <Elephant x={f < at ? ex : ex + 30 * e} y={fy} f={f} s={0.82} flip r={f < at ? tilt : tilt + 26 * e} up={f < at ? 0 : 1} /><Speed f={f} x={ex} y={ey} dx={0} dy={f >= at ? -240 : 0} spread={130} o={f >= at ? 0.8 : 0} />
      <Cloud x={540 - 300 * Math.cos(a)} y={L(300, 1040 - 300 * Math.sin(a) - 18, k)} s={0.8} f={f} r={tilt * 0.6} sq={0.2 * ring(f, at, 18)} /><Puff f={f} at={at} x={240} y={1100} r={170} c="#FFF6DC" />
    </Cam>
  );
};
/** 5 one hundred elephants drop in on a balance until it is level with the cloud. */
const Herd: Scene = ({ f, n, label }) => {
  const m = Math.round(100 * A(f, 0, Math.min(26, n * 0.55))), lvl = out(f, 2, Math.min(28, n * 0.6)), t = L(15, 0, lvl) + 2 * Math.sin(f * 0.2), a = (t * Math.PI) / 180, lx = 540 - 296 * Math.cos(a), ly = 470 - 296 * Math.sin(a), rx = 540 + 296 * Math.cos(a), ry = 470 + 296 * Math.sin(a);
  // the cloud hangs on the right and starts low, the elephants go in on the left
  return (
    <Cam x={540} y={820} z={L(1.0, 1.05, io(f, 0, n))} sy={830}>
      <Back id="clE" a="#157A78" b="#7FD6C2" /><Rays x={540} y={470} c="#FFFFFF" f={f} o={0.12} /><rect x={-1200} y={1200} width={3600} height={1600} fill="#0F5A5A" /><Line d="M -1200 1200 L 2400 1200" w={9} />
      <Box x={516} y={470} w={48} h={730} c="#FFD23F" k={11} /><Box x={380} y={1160} w={320} h={44} r={16} c="#FFB347" k={11} />
      <Tube d={`M ${lx} ${ly} L ${rx} ${ry}`} c="#FFD23F" w={26} k={10} /><Dot x={540} y={470} r={36} c="#E5534B" k={10} />
      <Line d={`M ${lx} ${ly} L ${lx - 190} ${ly + 520} M ${lx} ${ly} L ${lx + 190} ${ly + 520} M ${rx} ${ry} L ${rx - 180} ${ry + 520} M ${rx} ${ry} L ${rx + 180} ${ry + 520}`} w={8} />
      {Array.from({ length: m }, (_, i) => { const r = Math.floor(i / 10), k = i % 10, y0 = ly + 512 - r * 36, d = out(f, (i / 100) * Math.min(26, n * 0.55), 5); return <Elephant key={i} x={lx - 170 + k * 36 + (r % 2 ? 7 : 0)} y={y0 - 160 * (1 - d)} s={0.115} c={["#9AA7BD", "#8796AF", "#AAB5C8"][(i * 7) % 3]} />; })}
      <Box x={lx - 205} y={ly + 512} w={410} h={34} r={17} c="#E9EDF3" k={10} />
      <Cloud x={rx} y={ry + 514} s={0.56} f={f} /><Box x={rx - 195} y={ry + 512} w={390} h={34} r={17} c="#E9EDF3" k={10} />
      {label && m === 100 ? <g transform={`translate(${lx} ${ly + 640}) scale(${back(f, Math.min(26, n * 0.55), 8) * (1 + 0.08 * ring(f, Math.min(26, n * 0.55), 14))})`}><Word t={label} x={0} y={30} s={120} c="#FFE27A" /></g> : null}
    </Cam>
  );
};
/** 6 the cloud plunges at a sheep and stops a hair above its umbrella. */
const Fall: Scene = ({ f, n }) => {
  const at = Math.round(n * 0.62), k = f < at ? A(f, -4, at + 4) ** 1.6 : 1, w = ring(f, at, 20), sx = 540, y = L(120, 800, k) - 26 * A(f, at, 6) - 10 * w;
  return (
    <Cam x={540} y={L(800, 880, io(f, 0, n))} z={L(1.0, 1.14, io(f, 0, n))} sy={830} shake={f < at ? 4 * k : 9 * w} f={f}>
      <Fields id="clF" y={1120} a="#E86F5C" b="#FFD9A8" g="#7DB357" /><Barn x={120} y={1130} s={0.7} /><ellipse cx={sx} cy={1204} rx={130 + 260 * k} ry={30} fill="#477A34" opacity={0.8} />
      <Sheep x={sx} y={1200} s={0.95} f={f} scared={1} ly={-0.9} umb={0.9 * back(f, Math.round(n * 0.3), 9)} />
      <Cloud x={540} y={y} s={1.15} f={f} sq={f < at ? -0.08 * k : 0.22 * w} /><Speed f={f} x={540} y={y - 330} dx={0} dy={-330} spread={330} n={9} o={f < at ? 0.9 : 0} />
      {f >= at ? <g>{[-1, 1].map((d) => <Line key={d} d={`M ${540 + d * 430} ${y - 60} l ${d * 60} -24 M ${540 + d * 430} ${y} l ${d * 66} 12`} c="#fff" w={12} o={1 - A(f, at, 20)} />)}</g> : null}
    </Cam>
  );
};
const dropPath = (r: number) => `M 0 ${-r * 1.5} Q ${r * 1.05} ${-r * 0.2} ${r * 0.9} ${r * 0.35} A ${r * 0.95} ${r * 0.95} 0 1 1 ${-r * 0.9} ${r * 0.35} Q ${-r * 1.05} ${-r * 0.2} 0 ${-r * 1.5} Z`;
/** 7 dive into the cloud: it is a crowd of tiny floating droplets. */
const Drops: Scene = ({ f, n }) => {
  const z = out(f, 0, 14), fly = L(0.35, 1, z);
  return (
    <Cam x={540} y={820} z={L(0.9, 1.1, io(f, 0, n))} sy={820}>
      <Back id="clG" a="#4E8FD6" b="#CDE8FB" />
      {Array.from({ length: 9 }, (_, i) => <circle key={i} cx={540 + (R(1, i) - 0.5) * 1500 * (0.6 + z)} cy={800 + (R(2, i) - 0.5) * 1500 * (0.6 + z)} r={190 + 150 * R(3, i)} fill="#FFFFFF" opacity={0.3} />)}
      {Array.from({ length: 54 }, (_, i) => { const d = 0.35 + 0.9 * R(5, i), x = 540 + (R(1, i, 2) - 0.5) * 1260 * fly * (0.7 + d * 0.5) + 22 * Math.sin(f * 0.07 + i), y = 800 + (R(2, i, 2) - 0.5) * 1180 * fly * (0.7 + d * 0.5) + 24 * Math.sin(f * 0.09 + i * 2.1); const r = 34 * d * fly; return <g key={i}><circle cx={x} cy={y} r={r} fill="#6FC3F5" stroke={INK} strokeWidth={7} /><circle cx={x - r * 0.3} cy={y - r * 0.34} r={r * 0.28} fill="#fff" /></g>; })}
    </Cam>
  );
};
/** 8 one cubic metre of cloud: half a gram is one small drop of water. */
const Cube: Scene = ({ f, n, label, cue }) => {
  const at = Math.max(5, Math.min(cue("half", 0.3), n * 0.5)), e = back(f, 0, 10), s = 300, dx = 120, dy = -90, x0 = 540 - s - dx / 2 + 20, y0 = 1080, g = out(f, at, 10);
  return (
    <Cam x={540} y={820} z={L(1.0, 1.1, io(f, 0, n))} r={1.5 * Math.sin(f * 0.06)} sy={830}>
      <Back id="clH" a="#1E3A66" b="#4F8FC9" /><Rays x={540} y={800} c="#FFFFFF" f={f} o={0.08} /><ellipse cx={560} cy={1100} rx={420} ry={40} fill="#16294A" />
      <g transform={`translate(540 820) scale(${e}) translate(-540 -820)`}>
        <path d={`M ${x0 + dx} ${y0 - 2 * s + dy} h ${2 * s} v ${2 * s} h ${-2 * s} Z`} fill="#CFE9FB" opacity={0.25} stroke={INK} strokeWidth={8} /><path d={`M ${x0} ${y0} l ${dx} ${dy}`} stroke={INK} strokeWidth={8} />
        {Array.from({ length: 40 }, (_, i) => { const px = x0 + 60 + R(1, i) * (2 * s - 40), py = y0 - 50 - R(2, i) * (2 * s - 60); return <circle key={i} cx={L(px, 560, g) + 10 * Math.sin(f * 0.12 + i) * (1 - g)} cy={L(py, 790, g) + 10 * Math.cos(f * 0.1 + i) * (1 - g)} r={9} fill="#9BDCFF" opacity={1 - A(g, 0.8, 0.2)} />; })}
        {g > 0.7 ? <g transform={`translate(560 800) scale(${back(f, at + 6, 8)})`}><P d={dropPath(46)} c="#6FC3F5" w={9} /><circle cx={-14} cy={6} r={11} fill="#fff" /></g> : null}
        <path d={`M ${x0} ${y0} v ${-2 * s} l ${dx} ${dy} h ${2 * s} l ${-dx} ${-dy} h ${-2 * s} M ${x0} ${y0} h ${2 * s} v ${-2 * s} M ${x0 + 2 * s} ${y0} l ${dx} ${dy} v ${-2 * s}`} fill="none" stroke={INK} strokeWidth={19} strokeLinejoin="round" /><path d={`M ${x0} ${y0} v ${-2 * s} l ${dx} ${dy} h ${2 * s} l ${-dx} ${-dy} h ${-2 * s} M ${x0} ${y0} h ${2 * s} v ${-2 * s} M ${x0 + 2 * s} ${y0} l ${dx} ${dy} v ${-2 * s}`} fill="none" stroke="#EAF7FF" strokeWidth={8} strokeLinejoin="round" />
        <path d={`M ${x0 + 40} ${y0 - 2 * s + 60} l 0 170`} stroke="#fff" strokeWidth={16} strokeLinecap="round" opacity={0.6} />
      </g>
      <Word t="1 m" x={x0 + s} y={y0 + 100} s={76} k={back(f, 5, 9)} />{label ? <Word t={label} x={560} y={1000} s={130} c="#FFE27A" k={back(f, at + 8, 9)} /> : null}
    </Cam>
  );
};
/** 9 warm air rises off the sunny field and holds the cloud up. */
const Rise: Scene = ({ f, n }) => {
  const y = 720 + 26 * Math.sin(f * 0.24);
  return (
    <Cam x={540} y={L(860, 830, io(f, 0, n))} z={L(1.0, 1.08, io(f, 0, n))} sy={830}>
      <Fields id="clI" y={1140} a="#4FA9E8" b="#FFE9B8" g="#E0B84C" /><circle cx={150} cy={330} r={88} fill="#FFD23F" stroke={INK} strokeWidth={9} />{Array.from({ length: 10 }, (_, i) => <line key={i} x1={150} x2={150} y1={212} y2={178} stroke="#FFD23F" strokeWidth={16} strokeLinecap="round" transform={`rotate(${i * 36 + f} 150 330)`} />)}
      {[210, 375, 540, 705, 870].map((x, i) => { const k = (f * 0.04 + R(1, i)) % 1, b = 1150 - 190 * k, o = Math.sin(k * Math.PI); return <g key={i} opacity={Math.min(1, o * 1.6)}><P d={`M ${x - 26} ${b} Q ${x - 48} ${b - 70} ${x - 22} ${b - 140} L ${x - 58} ${b - 140} L ${x} ${b - 226} L ${x + 58} ${b - 140} L ${x + 24} ${b - 140} Q ${x} ${b - 70} ${x + 26} ${b} Z`} c={i % 2 ? "#FF8A3C" : "#FFB347"} w={9} /></g>; })}
      <Cloud x={540} y={y} f={f} s={1.12} sq={0.05 * Math.sin(f * 0.24)} />
      {Array.from({ length: 14 }, (_, i) => { const k = Math.abs(Math.sin(f * 0.13 + i * 1.3)); return <circle key={i} cx={220 + i * 49} cy={y + 34 + 46 * k} r={11} fill="#6FC3F5" stroke={INK} strokeWidth={5} />; })}
    </Cam>
  );
};
/** 10 elephants asleep on the cloud, drifting over the farm. */
const Overhead: Scene = ({ f, n, mode }) => {
  const b = 10 * Math.sin(f * 0.12), end = mode === "end", cx = end ? 540 + 60 * Math.sin(f * 0.02) : L(470, 620, f / n), cy = end ? 720 : 830;
  return (
    <Cam x={540} y={end ? 850 : L(850, 820, io(f, 0, n))} z={end ? L(1.08, 0.94, io(f, 0, 50)) : L(1.02, 1.1, io(f, 0, n))} sy={830}>
      <Fields id={end ? "clK" : "clJ"} y={1120} px={f * 2} a={end ? "#3A3F8F" : "#5FB4EE"} b={end ? "#FF9E7A" : "#D9F1FF"} g={end ? "#4E8A5A" : "#6DBB5A"} />
      <ellipse cx={cx} cy={1190} rx={330} ry={34} fill={end ? "#36683F" : "#3F8238"} opacity={0.8} />
      <g transform={`translate(${cx} ${cy + b}) scale(${end ? 0.8 : 1})`}>
        {[[-150, -262, 0.5, 0], [40, -330, 0.6, 1], [215, -236, 0.46, 0]].map(([a, c, s, k], i) => <Elephant key={i} x={a} y={c + 34} s={s} f={f + i * 20} shut={!end} up={end ? 0.5 + 0.5 * Math.sin(f * 0.2 + i) : 0} flip={!!k} />)}
        <Cloud x={0} y={0} f={f} s={1.08} />
      </g>
      {end ? <Sheep x={760} y={1210} s={0.6} f={f} ly={-0.7} /> : <Barn x={820} y={1170} s={0.7} />}
    </Cam>
  );
};

export const CLOUD: Record<string, Scene> = {
  "cl.scale": Scale, "cl.station": Station, "cl.grow": Grow, "cl.count": Count, "cl.seesaw": Seesaw, "cl.herd": Herd, "cl.fall": Fall, "cl.drops": Drops,
  "cl.cube": Cube, "cl.rise": Rise, "cl.overhead": Overhead,
};
