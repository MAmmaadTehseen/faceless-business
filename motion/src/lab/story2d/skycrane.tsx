// story2d/skycrane.tsx: scenes for "Why lower a Mars rover on ropes?" (2026-12-14): Curiosity's landing on 5 August 2012
// (jpl.nasa.gov/news/heres-how-curiositys-sky-crane-changed-the-way-nasa-explores-mars). Machines only.
import React from "react";
import { A, Bang, Bg as Back, Box, Cam, Dot, INK, L, Line, P, Puff, R, SP, Scene, Speed, Tube, Word, back, drop, io, out, ring, shade } from "./kit";

const RUST = "#C1562E", SKY: [string, string] = ["#F3B27A", "#FBE0B5"];
const Wheel: React.FC<{ x: number; y: number; a: number; r?: number }> = ({ x, y, a, r = 46 }) => (
  <g transform={`translate(${x} ${y}) rotate(${a})`}><circle r={r} fill="#3A3F4C" stroke={INK} strokeWidth={9} />
    {Array.from({ length: 10 }, (_, i) => <rect key={i} x={-5} y={-r - 5} width={10} height={14} fill="#6A7182" stroke={INK} strokeWidth={4} transform={`rotate(${i * 36})`} />)}
    <circle r={r * 0.56} fill="#AEB6C4" stroke={INK} strokeWidth={6} />{[0, 60, 120].map((k) => <line key={k} x1={-r * 0.5} x2={r * 0.5} y1={0} y2={0} stroke={INK} strokeWidth={6} transform={`rotate(${k})`} />)}<circle r={9} fill="#FFD23F" stroke={INK} strokeWidth={4} /></g>
);
/** Curiosity from the side, facing right; origin between the wheels on the ground. legs 0 = wheels tucked up, 1 = down. */
const Rover: React.FC<{ x: number; y: number; s?: number; f: number; roll?: number; legs?: number; look?: number; tilt?: number; r?: number; blink?: number; sq?: number }> = ({ x, y, s = 1, f, roll = 0, legs = 1, look = 0, tilt = 0, r = 0, blink, sq = 0 }) => {
  const up = (1 - legs) * 88, b = -150 + sq * 26, lid = blink ?? (f % 70 > 65 ? 0.1 : 1);
  return (
    <g transform={`translate(${x} ${y}) rotate(${r}) scale(${s})`}>
      <Tube d={`M -120 ${b} L -60 ${-104 - up * 0.5} L -165 ${-50 - up} M -60 ${-104 - up * 0.5} L 10 ${-50 - up}`} c="#D9DEE7" w={15} /><Tube d={`M -10 ${b} L 60 ${-112 - up * 0.5} L 165 ${-50 - up}`} c="#D9DEE7" w={15} />
      {[-165, 0, 165].map((w, i) => <Wheel key={i} x={w} y={-48 - up} a={roll + i * 13} />)}
      <P d={`M -208 ${b - 60} L -290 ${b - 120} L -262 ${b - 158} L -180 ${b - 96} Z`} c="#8E97A8" w={9} />{[0, 1, 2].map((i) => <path key={i} d={`M ${-222 - i * 22} ${b - 70 - i * 16} l 28 -38`} stroke={INK} strokeWidth={6} />)}
      <Box x={-200} y={b - 92} w={370} h={104} r={14} c="#F5F1E6" k={11} /><rect x={-186} y={b - 34} width={342} height={34} fill="#D8CFB8" /><Box x={-150} y={b - 66} w={74} h={40} r={6} c="#4E79C7" k={6} /><circle cx={60} cy={b - 46} r={17} fill="#FFD23F" stroke={INK} strokeWidth={6} />
      <Tube d={`M 168 ${b - 34} L 244 ${b - 4 + 8 * Math.sin(f * 0.1)} L 292 ${b - 62}`} c="#C9CFDA" w={18} /><Box x={268} y={b - 92} w={56} h={50} r={10} c="#E5534B" k={8} />
      <Tube d={`M 96 ${b - 88} L 96 ${b - 208}`} c="#E9EDF3" w={26} />
      <g transform={`translate(96 ${b - 236}) rotate(${tilt})`}><Box x={-64} y={-44} w={140} h={84} r={16} c="#F5F1E6" k={10} /><circle cx={30 + look * 8} cy={-2} r={30} fill="#233B66" stroke={INK} strokeWidth={8} />{lid > 0.5 ? <circle cx={40 + look * 16} cy={-12} r={9} fill="#fff" /> : <rect x={0} y={-34} width={66} height={44} fill="#F5F1E6" stroke={INK} strokeWidth={6} />}<circle cx={-32} cy={-4} r={11} fill="#233B66" /></g>
      <path d={`M -90 ${b - 92} L -90 ${b - 150}`} stroke={INK} strokeWidth={8} /><P d={`M -130 ${b - 168} L -50 ${b - 168} L -62 ${b - 144} L -118 ${b - 144} Z`} c="#AEB6C4" w={7} />
    </g>
  );
};
const Plume: React.FC<{ x: number; y: number; a: number; len: number; f: number; w?: number }> = ({ x, y, a, len, f, w = 1 }) => {
  const l = len * (0.86 + 0.14 * Math.sin(f * 2.1 + x));
  return <g transform={`translate(${x} ${y}) rotate(${a})`}><path d={`M ${-20 * w} 0 Q ${-46 * w} ${l * 0.45} 0 ${l} Q ${46 * w} ${l * 0.45} ${20 * w} 0 Z`} fill="#FF9A3C" opacity={0.85} stroke={INK} strokeWidth={6} /><path d={`M ${-12 * w} 0 Q ${-24 * w} ${l * 0.35} 0 ${l * 0.68} Q ${24 * w} ${l * 0.35} ${12 * w} 0 Z`} fill="#FFF3C4" /></g>;
};
/** The descent stage ("jetpack"): frame, fuel spheres and corner engines that point out and down. Origin at its middle. */
const Jetpack: React.FC<{ x: number; y: number; s?: number; f: number; fire?: number; r?: number }> = ({ x, y, s = 1, f, fire = 1, r = 0 }) => (
  <g transform={`translate(${x} ${y}) rotate(${r}) scale(${s})`}>
    {fire > 0.03 ? [[-238, 62, 20], [-168, 70, 12], [168, 70, -12], [238, 62, -20]].map(([a, b, k], i) => <Plume key={i} x={a} y={b} a={k} len={300 * fire} f={f + i * 3} w={1.1} />) : null}
    {[[-238, 20], [-168, 26], [168, 26], [238, 20]].map(([a, k], i) => <P key={i} d={`M ${a - 18} ${k} L ${a + 18} ${k} L ${a + 30} ${k + 46} L ${a - 30} ${k + 46} Z`} c="#6A7182" w={8} />)}
    <Tube d="M -262 10 L 262 10" c="#E9EDF3" w={30} /><Tube d="M -200 0 L -110 -78 L 110 -78 L 200 0" c="#C9CFDA" w={18} />
    {[-104, 0, 104].map((a, i) => <g key={i}><Dot x={a} y={-30} r={56} c={i === 1 ? "#FFB347" : "#E5534B"} k={9} /><path d={`M ${a - 30} -52 Q ${a - 18} -72 ${a + 2} -74`} fill="none" stroke="#fff" strokeWidth={9} strokeLinecap="round" opacity={0.8} /></g>)}
    <Box x={-70} y={14} w={140} h={44} r={12} c="#FFD23F" k={9} />
  </g>
);
const Hills: React.FC<{ y: number; f?: number; px?: number; id: string; ground?: string }> = ({ y, px = 0, id, ground = RUST }) => (
  <g><Back id={id} a={SKY[0]} b={SKY[1]} /><circle cx={860} cy={330} r={56} fill="#FFF6DF" opacity={0.9} /><circle cx={860} cy={330} r={110} fill="#FFF6DF" opacity={0.25} />
    <P d={`M ${-700 - px * 0.2} ${y} L ${-380 - px * 0.2} ${y - 190} L ${-120 - px * 0.2} ${y - 120} L ${160 - px * 0.2} ${y - 260} L ${470 - px * 0.2} ${y - 110} L ${760 - px * 0.2} ${y - 230} L ${1120 - px * 0.2} ${y - 90} L ${1900 - px * 0.2} ${y} Z`} c="#D98A56" w={8} />
    <rect x={-1200} y={y} width={3600} height={1800} fill={ground} /><Line d={`M -1200 ${y} L 2400 ${y}`} w={9} />
    {Array.from({ length: 26 }, (_, i) => { const x = ((i * 170 + 120 * R(1, i) - px) % 3000 + 3000) % 3000 - 900, d = R(2, i), s = 0.4 + d; return <P key={i} d={`M ${x - 46 * s} ${y + 40 + d * 330} q ${10 * s} ${-44 * s} ${44 * s} ${-40 * s} q ${44 * s} ${-2 * s} ${50 * s} ${40 * s} Z`} c={i % 3 ? "#A5431F" : "#DB7A4C"} w={6} />; })}</g>
);
const Dust: React.FC<{ f: number; x: number; y: number; k?: number; n?: number }> = ({ f, x, y, k = 1, n = 14 }) => (
  <g>{Array.from({ length: n }, (_, i) => { const u = ((f * 0.045 + i / n) % 1), d = i % 2 ? 1 : -1; return <circle key={i} cx={x + d * (40 + 430 * u * k)} cy={y - 30 * Math.sin(u * 3) * k - 14 * R(1, i)} r={(16 + 44 * u) * k} fill={i % 3 ? "#E9A877" : "#F3C79C"} stroke={INK} strokeWidth={5} opacity={(1 - u) * 0.95} />; })}</g>
);
const Ropes: React.FC<{ x0: number; y0: number; x1: number; y1: number; sag?: number }> = ({ x0, y0, x1, y1, sag = 0 }) => (
  <g>{[-1, 0, 1].map((k) => { const d = `M ${x0 + k * 44} ${y0} Q ${(x0 + x1) / 2 + k * 60 + sag} ${(y0 + y1) / 2} ${x1 + k * 130} ${y1}`; return <g key={k}><Line d={d} w={15} /><Line d={d} w={6} c="#FFF6DC" /></g>; })}</g>
);

/** 1 the rover swings on ropes under a flying jetpack. */
const Hang: Scene = ({ f, n }) => {
  const sw = Math.sin(f * 0.11), jx = 540 + 26 * Math.sin(f * 0.07), rx = jx + 70 * sw, ry = 1150 + 12 * Math.sin(f * 0.2);
  return (
    <Cam x={540} y={L(840, 880, io(f, 0, n))} z={L(0.96, 1.14, io(f, 0, n))} r={1.4 * sw} sy={850}>
      <Hills id="scA" y={1400} px={f * 5} />
      <Jetpack x={jx} y={640} f={f} s={0.98} r={-3 * sw} /><Ropes x0={jx} y0={694} x1={rx - 10} y1={ry - 246} sag={-20 * sw} />
      <Rover x={rx} y={ry} f={f} s={0.98} r={5 * sw} roll={f * 2} tilt={-8 + 14 * Math.sin(f * 0.16)} look={Math.sin(f * 0.16)} />
      {Array.from({ length: 10 }, (_, i) => { const u = (f * 0.05 + R(2, i)) % 1; return <line key={i} x1={R(1, i) * 1080} x2={R(1, i) * 1080} y1={1500 - 1300 * u} y2={1410 - 1300 * u} stroke="#fff" strokeWidth={8} strokeLinecap="round" opacity={0.45} />; })}
    </Cam>
  );
};
/** 2 airbags: the rover lands on them and they burst. */
const Airbags: Scene = ({ f, n, label, cue }) => {
  const at = Math.min(cue("heavy", 0.6), n - 24), k = drop(f, at - 9, 9), hit = f >= at, pop = cue("airbags", 0.85) - 4, cy = 1010, b = hit ? 0.3 * (1 - A(f, at + 4, 60)) + 0.1 * ring(f, at, 20) : 0.05 * Math.sin(f * 0.5), gone = f >= pop, y0 = hit ? 0 : -60 * Math.abs(Math.sin(f * 0.2));
  const bag = (i: number) => [[-190, 60], [0, 90], [190, 60], [-110, -60], [110, -60]][i];
  return (
    <Cam x={540} y={880} z={L(0.98, 1.1, io(f, 0, n))} sy={820} shake={12 * ring(f, at, 14) + 8 * ring(f, pop, 10)} f={f}>
      <Hills id="scB" y={1180} />
      {!gone ? <g transform={`translate(540 ${cy + y0}) scale(${1 + b} ${1 - b})`}>{[0, 1, 2, 3, 4].map((i) => { const [a, c] = bag(i); return <g key={i}><Dot x={a} y={c} r={138} c="#E9DFC8" k={11} /><path d={`M ${a - 90} ${c - 50} Q ${a} ${c - 110} ${a + 90} ${c - 50} M ${a - 110} ${c + 20} Q ${a} ${c - 30} ${a + 110} ${c + 20}`} fill="none" stroke="#B7A98A" strokeWidth={8} /></g>; })}</g>
        : <g>{Array.from({ length: 16 }, (_, i) => { const u = out(f, pop, 22), a = -0.2 - R(1, i) * 2.8, d = (160 + 460 * R(2, i)) * u; return <P key={i} d="M -50 -16 Q 0 -50 46 -14 Q 60 24 10 30 Q -40 34 -50 -16 Z" c="#E9DFC8" w={8} t={`translate(${540 + Math.cos(a) * d} ${1080 + Math.sin(a) * d * 0.8 + 260 * u * u}) rotate(${f * 14 * (i % 2 ? 1 : -1)})`} />; })}<P d="M 220 1180 Q 300 1120 420 1160 Q 560 1110 700 1160 Q 800 1120 880 1180 Z" c="#D9CDB0" w={9} /></g>}
      <Rover x={540} y={L(60, gone ? 1180 : 905 + b * 160, k)} f={f} s={1.05} tilt={hit ? 16 : 0} look={0} sq={ring(f, at, 12)} r={hit && !gone ? 4 * Math.sin(f * 0.8) : 0} />
      <Bang f={f} at={pop} x={540} y={1060} r={330} len={10} /><Puff f={f} at={pop + 1} x={540} y={1170} r={200} c="#F3C79C" n={10} />
      {label ? <g transform={`translate(250 420) rotate(${-6 + 5 * ring(f, cue("year", 0.1), 24)}) scale(${0.86 * back(f, cue("year", 0.08) - 3, 9)})`}><Box x={-240} y={-125} w={480} h={230} r={34} c="#FFD23F" k={12} /><Word t={label} x={0} y={56} s={168} /></g> : null}
    </Cam>
  );
};
/** 3 the capsule under its parachute. */
const Chute: Scene = ({ f, n, cue }) => {
  const at = Math.max(3, Math.min(cue("parachute", 0.35) - 6, n * 0.4)), o = back(f, at, 12), hot = 1 - A(f, at, 14), sw = 5 * Math.sin(f * 0.12);
  return (
    <Cam x={540} y={L(900, 800, io(f, 0, n))} z={L(1.02, 1.1, io(f, 0, n))} r={sw * 0.5} sy={800} shake={9 * ring(f, at + 4, 14)} f={f}>
      <Back id="scC" a="#3B2B52" b="#F0A66B" /><P d="M -600 1500 Q 540 1290 1700 1500 L 1700 2600 L -600 2600 Z" c={RUST} w={10} />
      {Array.from({ length: 16 }, (_, i) => { const u = (f * (0.05 + 0.04 * hot) + R(2, i)) % 1; return <line key={i} x1={R(1, i) * 1200 - 60} x2={R(1, i) * 1200 - 60} y1={1500 - 1500 * u} y2={1370 - 1500 * u} stroke="#fff" strokeWidth={9} strokeLinecap="round" opacity={0.5} />; })}
      <g transform={`rotate(${sw} 540 1050)`}>
        {f >= at ? <g>{[-1, -0.6, -0.2, 0.2, 0.6, 1].map((k) => <Line key={k} d={`M ${540 + k * 340 * o} ${470 + (1 - o) * 300} L ${540 + k * 50} 930`} w={7} />)}
          <g transform={`translate(540 ${L(800, 470, o)}) scale(${Math.max(0.1, o)})`}><P d="M -360 0 Q -340 -250 0 -260 Q 340 -250 360 0 Q 270 40 180 0 Q 90 44 0 0 Q -90 44 -180 0 Q -270 40 -360 0 Z" c="#FF7A3C" w={11} />{[[-180, -1], [0, 0], [180, 1]].map(([a, k]) => <path key={a} d={`M ${a} 0 Q ${a * 0.9} -190 ${k * 30} -258`} fill="none" stroke={INK} strokeWidth={7} />)}<P d="M -180 0 Q -170 -180 -30 -256 L 0 -260 L 0 0 Q -90 44 -180 0 Z" c="#FFF3DC" w={8} /><P d="M 180 0 Q 170 -180 30 -256 L 60 -257 Q 340 -240 360 0 Q 270 40 180 0 Z" c="#FFF3DC" w={8} /></g></g> : null}
        {hot > 0.05 ? <g opacity={hot}><P d={`M 280 1070 Q 300 1230 540 ${1250 + 20 * Math.sin(f)} Q 780 1230 800 1070 Q 850 ${900 + 30 * Math.sin(f * 1.7)} 790 ${760 + 40 * Math.sin(f * 1.1)} Q 770 900 730 1000 L 350 1000 Q 310 900 290 ${760 + 40 * Math.cos(f * 1.3)} Q 230 900 280 1070 Z`} c="#FF8A3C" w={9} /><path d={`M 330 1080 Q 360 1190 540 1205 Q 720 1190 750 1080 Q 770 990 750 900 L 330 900 Q 310 990 330 1080 Z`} fill="#FFE08A" /></g> : null}
        <P d="M 330 1080 L 450 920 L 630 920 L 750 1080 Z" c="#E9EDF3" w={11} /><P d="M 330 1080 Q 540 1200 750 1080 Z" c="#A8653C" w={11} /><path d="M 400 1030 L 680 1030" stroke={INK} strokeWidth={7} />
      </g>
    </Cam>
  );
};
/** 4 the jetpack drops out of its shell and lights its engines. */
const Ignite: Scene = ({ f, n }) => {
  const u = io(f, -3, 12), fire = A(f, 6, 8), up = A(f, 2, n);
  return (
    <Cam x={540} y={800} z={L(1.04, 1.24, io(f, 0, n))} sy={790} shake={7 * fire} f={f}>
      <Hills id="scD" y={1500} />
      <g transform={`translate(0 ${-760 * up * up - 80 * u}) rotate(${-8 * up} 540 400)`}><P d="M 280 520 L 430 300 L 650 300 L 800 520 Z" c="#E9EDF3" w={12} /><path d="M 350 450 L 730 450" stroke={INK} strokeWidth={7} /><Line d="M 480 300 L 420 -200 M 600 300 L 660 -200" w={8} /></g>
      <Rover x={540} y={1060} f={f} s={0.94} legs={0} tilt={-60 + 50 * fire} /><Jetpack x={540} y={L(680, 750, u)} f={f} s={1.18} fire={1.25 * fire} />
      {Array.from({ length: 12 }, (_, i) => { const k = (f * 0.09 + R(2, i)) % 1; return <line key={i} x1={R(1, i) * 1200 - 60} x2={R(1, i) * 1200 - 60} y1={1500 - 1500 * k} y2={1380 - 1500 * k} stroke="#fff" strokeWidth={9} strokeLinecap="round" opacity={0.5 * (1 - fire * 0.6)} />; })}
      <Bang f={f} at={6} x={290} y={880} r={150} /><Bang f={f} at={8} x={790} y={880} r={150} />
    </Cam>
  );
};
/** 5 the engines stay high over the ground: calm dust. */
const High: Scene = ({ f, n }) => (
  <Cam x={540} y={L(840, 880, io(f, 0, n))} z={L(1.0, 1.06, io(f, 0, n))} sy={820}>
    <Hills id="scE" y={1180} px={f * 2} />
    <Rover x={540} y={800 + 8 * Math.sin(f * 0.2)} f={f} s={0.62} legs={0} /><Jetpack x={540} y={590 + 8 * Math.sin(f * 0.2)} f={f} s={0.8} fire={0.75} />
    <g opacity={out(f, 2, 10)}><Line d={`M 900 660 L 900 ${L(660, 1160, out(f, 0, 14))}`} w={24} /><Line d={`M 900 660 L 900 ${L(660, 1160, out(f, 0, 14))}`} w={11} c="#FFD23F" /><P d="M 866 700 L 900 640 L 934 700 Z" c="#FFD23F" w={9} /><P d="M 866 1124 L 900 1178 L 934 1124 Z" c="#FFD23F" w={9} /></g>
    <Dust f={f} x={540} y={1190} k={0.35} n={10} />
  </Cam>
);
/** 6 what if: engines near the ground dig a pit and the rover sits in it. */
const Pit: Scene = ({ f, n, cue }) => {
  const d = io(f, -4, Math.max(20, Math.min(cue("hole", 0.8), n * 0.8))), y = 1030 + 150 * d;
  return (
    <Cam x={540} y={960} z={L(1.02, 1.14, io(f, 0, n))} sy={830} shake={8} f={f}>
      <Back id="scF" a="#8C2F39" b="#E07A5F" />
      <P d={`M -900 1060 L 130 1060 Q 200 1070 250 ${1070 + 110 * d} Q 320 ${1080 + 210 * d} 540 ${1080 + 215 * d} Q 760 ${1080 + 210 * d} 830 ${1070 + 110 * d} Q 880 1070 950 1060 L 2000 1060 L 2000 2400 L -900 2400 Z`} c={RUST} w={11} />
      <path d={`M -900 1180 L 170 1180 M 910 1180 L 2000 1180`} stroke="#A5431F" strokeWidth={16} />
      <Rover x={540} y={y + 46} f={f} s={0.8} tilt={10 + 6 * Math.sin(f * 0.7)} look={Math.sin(f * 0.5)} r={4 * Math.sin(f * 0.6)} /><Jetpack x={540} y={y - 350} f={f} s={0.98} fire={0.9} />
      {Array.from({ length: 26 }, (_, i) => { const u = (f * 0.055 + i / 26) % 1, s = i % 2 ? 1 : -1; return <P key={i} d="M -22 10 L -10 -18 L 18 -14 L 24 12 Z" c={i % 3 ? "#DB7A4C" : "#F3C79C"} w={6} t={`translate(${540 + s * (170 + 460 * u * (0.5 + R(1, i)))} ${1110 - 620 * u * (0.4 + 0.6 * R(2, i)) + 560 * u * u}) rotate(${f * 9 + i * 40}) scale(${0.7 + 0.9 * R(3, i)})`} />; })}
      <Dust f={f} x={540} y={1070} k={1.1} />
      <g transform={`translate(540 420) rotate(${6 * Math.sin(f * 0.4)}) scale(${back(f, 4, 10)})`}><circle r={104} fill="#fff" stroke={INK} strokeWidth={12} /><path d="M -50 -50 L 50 50 M 50 -50 L -50 50" stroke="#E5302E" strokeWidth={36} strokeLinecap="round" /></g>
    </Cam>
  );
};
/** 7 ropes spool out, the rover goes down, wheels drop into place. */
const Lower: Scene = ({ f, n }) => {
  const u = io(f, -6, n * 1.05), jy = 470 + 8 * Math.sin(f * 0.2), ry = L(770, 1120, u), sw = 22 * Math.sin(f * 0.13), legs = back(f, n * 0.3, 12);
  return (
    <Cam x={540} y={L(800, 860, u)} z={L(1.06, 1.02, u)} sy={810}>
      <Hills id="scG" y={1210} />
      <Jetpack x={540} y={jy} f={f} s={0.92} fire={0.7} /><Ropes x0={540} y0={jy + 50} x1={530 + sw} y1={ry - 222} sag={-sw * 0.5} />
      <Rover x={540 + sw} y={ry} f={f} s={0.9} legs={legs} tilt={18} r={sw * 0.12} look={0.4} />
      <Dust f={f} x={540} y={1216} k={0.3 + 0.35 * u} n={12} />
      {[-1, 1].map((k) => <path key={k} d={`M ${540 + k * 330} ${760 + 60 * ((f * 0.07) % 1)} l 0 120 m -34 -38 l 34 42 l 34 -42`} fill="none" stroke="#fff" strokeWidth={16} strokeLinecap="round" strokeLinejoin="round" opacity={0.8} />)}
    </Cam>
  );
};
/** 8 close on the wheels: contact. */
const Touch: Scene = ({ f, n }) => {
  const at = Math.round(Math.min(10, n * 0.35)), k = drop(f, 0, at), y = L(1020, 1160, Math.min(1, k)), b = ring(f, at, 16);
  return (
    <Cam x={L(470, 560, io(f, 0, n))} y={960} z={L(1.5, 1.7, io(f, 0, n))} sy={800} shake={9 * Math.abs(b)} f={f}>
      <Hills id="scH" y={1150} /><Ropes x0={540} y0={300} x1={540} y1={y - 258} sag={30 * A(f, at, 8)} />
      <Rover x={540} y={y} f={f} s={1.04} sq={0.8 * b} tilt={14} look={0.3} />
      {[-165, 0, 165].map((w, i) => <Puff key={i} f={f} at={at + i} x={540 + w} y={1165} r={80} len={26} c="#F3C79C" seed={i + 1} />)}{[-165, 165].map((w, i) => <Bang key={i} f={f} at={at} x={540 + w} y={1150} r={80} len={9} />)}
    </Cam>
  );
};
/** 9 the ropes are cut and the jetpack shoots away. */
const Cut: Scene = ({ f, n, cue }) => {
  const at = Math.max(6, Math.min(cue("cut", 0.45), n - 22)), u = A(f, at + 3, Math.max(14, n - at)), jx = 540 + 900 * u * u, jy = 500 - 420 * u * u, fall = A(f, at, 14);
  return (
    <Cam x={L(540, 580, u)} y={860} z={L(1.08, 0.98, io(f, at, 20))} sy={820} shake={7 * ring(f, at, 12)} f={f}>
      <Hills id="scI" y={1180} />
      <Jetpack x={jx} y={jy} f={f} s={0.92} r={26 * A(f, at + 2, 12)} fire={f > at ? 1.3 : 0.7} />
      {f < at ? <Ropes x0={540} y0={550} x1={530} y1={930} /> : <g>{[-1, 0, 1].map((k) => <g key={k}><Line d={`M ${jx + k * 44} ${jy + 50} q ${-20 * k - 40} ${60} ${-60 * u - 10} ${120}`} w={13} /><Line d={`M ${530 + k * 130} 930 Q ${530 + k * 150 + 40 * fall} ${L(740, 960, fall * fall)} ${530 + k * 190} ${L(700, 1120, fall * fall)}`} w={13} /><Line d={`M ${530 + k * 130} 930 Q ${530 + k * 150 + 40 * fall} ${L(740, 960, fall * fall)} ${530 + k * 190} ${L(700, 1120, fall * fall)}`} w={5} c="#FFF6DC" /></g>)}</g>}
      <Rover x={540} y={1190} f={f} s={1} tilt={f > at ? -22 : -30} look={f > at ? 1 : 0} />
      {[-1, 0, 1].map((k) => <Bang key={k} f={f} at={at + k + 1} x={540 + k * 66} y={735} r={90} len={9} />)}
      {f > at + 4 ? <Speed f={f} x={jx - 80} y={jy + 60} dx={-340} dy={160} n={7} spread={120} /> : null}
    </Cam>
  );
};
/** 10 a puff on the far horizon; the rover looks back. */
const Crash: Scene = ({ f, n }) => {
  const at = Math.round(Math.min(12, n * 0.35)), u = A(f, -4, at + 4);
  return (
    <Cam x={L(560, 600, io(f, 0, n))} y={900} z={L(1.02, 1.12, io(f, 0, n))} sy={830} shake={6 * ring(f, at + 3, 14)} f={f}>
      <Hills id="scJ" y={1060} />
      {f < at ? <g><Jetpack x={L(640, 880, u)} y={L(560, 1020, u * u)} f={f} s={L(0.34, 0.2, u)} r={60} fire={0.6} /></g> : <g>{[0, 1, 2, 3, 4].map((i) => { const u = out(f, at + i * 2, 26); return <circle key={i} cx={882 + 26 * Math.sin(i * 2 + f * 0.1) * (i + 1) * 0.4} cy={1040 - 250 * u * ((i + 1) / 5)} r={(30 + i * 13) * u} fill={i % 2 ? "#F3C79C" : "#E9A877"} stroke={INK} strokeWidth={6} />; })}<Puff f={f} at={at} x={882} y={1040} r={90} c="#FFE0B8" len={30} /></g>}
      <Bang f={f} at={at} x={882} y={1030} r={110} len={9} />
      <Rover x={370} y={1210} f={f} s={0.98} tilt={-12} look={1} blink={f > at && f < at + 5 ? 0.1 : 1} />
      <path d={`M 560 1170 L 800 1080`} stroke="#fff" strokeWidth={10} strokeDasharray="22 20" strokeDashoffset={-f * 3} opacity={0.7} />
    </Cam>
  );
};
/** 11 closing: the rover drives off and leaves its tracks. */
const Drive: Scene = ({ f, n }) => {
  const x = L(330, 640, A(f, 0, 100)), b = 4 * Math.abs(Math.sin(f * 0.35));
  return (
    <Cam x={540} y={880} z={L(1.06, 1.0, io(f, 0, Math.min(n, 110)))} sy={800}>
      <Hills id="scK" y={1110} px={f * 4} />
      {Array.from({ length: 30 }, (_, i) => { const tx = x - 190 - i * 44 - ((f * 4) % 44); return <path key={i} d={`M ${tx} 1216 l 20 -26`} stroke="#8A3417" strokeWidth={11} strokeLinecap="round" />; })}
      <Rover x={x} y={1210 - b} f={f} s={1.1} roll={f * 8} tilt={-6 + 8 * Math.sin(f * 0.09)} look={Math.sin(f * 0.09)} r={1.4 * Math.sin(f * 0.35)} />
      {[0, 1, 2].map((i) => <Puff key={i} f={(f + i * 8) % 24} at={1} x={x - 200 - i * 20} y={1206} r={44} len={22} c="#F3C79C" seed={i + 2} />)}
    </Cam>
  );
};

export const SKYCRANE: Record<string, React.FC<SP>> = { "sc.hang": Hang, "sc.airbags": Airbags, "sc.chute": Chute, "sc.ignite": Ignite, "sc.high": High, "sc.pit": Pit, "sc.lower": Lower, "sc.touch": Touch, "sc.cut": Cut, "sc.crash": Crash, "sc.drive": Drive };
