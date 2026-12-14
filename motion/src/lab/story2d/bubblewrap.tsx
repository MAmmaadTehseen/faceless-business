// story2d/bubblewrap.tsx: "Was Bubble Wrap really invented as wallpaper?" Every line acted by the sheet itself. No people.
import React from "react";
import { A, Bang, Bg, Box, Bg as Back, Cam, Dot, INK, L, Line, P, Puff, R, Rays, SP, Scene, Speed, Steam, Tube, Word, back, drop, io, out, ring, shade } from "./kit";

const FILM = "#BFE9F5";
/** Sheet of bubbles seen from the front (pattern fill, so hundreds of bubbles cost nothing). */
const BubbleDefs: React.FC<{ id: string; s?: number; film?: string; o?: number }> = ({ id, s = 1, film = FILM, o = 0.82 }) => (
  <pattern id={id} width={84 * s} height={146 * s} patternUnits="userSpaceOnUse">
    <rect width={84 * s} height={146 * s} fill={film} opacity={o} />
    {[[42, 36], [0, 109], [84, 109]].map(([x, y], i) => (
      <g key={i} transform={`scale(${s})`}>
        <circle cx={x + 3} cy={y + 5} r={33} fill="#5FA9C4" opacity={0.55} />
        <circle cx={x} cy={y} r={32} fill="#E9FAFF" opacity={0.95} stroke="#4D8FAB" strokeWidth={4} />
        <path d={`M ${x - 19} ${y - 4} A 20 20 0 0 1 ${x + 2} ${y - 20}`} fill="none" stroke="#fff" strokeWidth={8} strokeLinecap="round" />
        <circle cx={x + 13} cy={y + 14} r={5} fill="#fff" opacity={0.8} />
      </g>
    ))}
  </pattern>
);

const Room: React.FC<{ children?: React.ReactNode; tilt?: number; f: number }> = ({ children, tilt = 0, f }) => (
  <g>
    <Bg id="bwRoom" a="#F7C873" b="#EFA95B" />
    {Array.from({ length: 16 }, (_, i) => <rect key={i} x={-400 + i * 130} y={-200} width={60} height={1660} fill="#FFDD9A" opacity={0.45} />)}
    {children}
    <rect x={-1000} y={1250} width={3200} height={1050} fill="#B8683F" />
    {Array.from({ length: 6 }, (_, i) => <line key={i} x1={-900} x2={2000} y1={1320 + i * i * 26} y2={1320 + i * i * 26} stroke="#8F4B2B" strokeWidth={6} />)}
    <Box x={-1000} y={1212} w={3200} h={52} c="#FFF3DC" />
    {/* armchair + lamp in front of the wall */}
    <g transform="translate(60 0)">
      <Line d="M 60 1370 L 60 750" w={26} /><Line d="M 60 1370 L 60 750" w={12} c="#D9A441" />
      <P d="M -70 750 L 190 750 L 130 590 L -10 590 Z" c="#FFF0B8" /><ellipse cx={60} cy={1380} rx={90} ry={22} fill={INK} />
      <path d="M -70 750 L 190 750 L 420 1350 L -300 1350 Z" fill="#FFF3C0" opacity={0.18 + 0.02 * Math.sin(f * 0.3)} />
    </g>
    <g transform={`translate(905 1030) rotate(${tilt})`}>
      <Box x={-150} y={-190} w={290} h={330} r={70} c="#2F8F8A" /><Box x={-175} y={20} w={340} h={210} r={44} c="#3BAAA3" />
      <Box x={-210} y={-40} w={90} h={270} r={42} c="#2F8F8A" /><Box x={112} y={-40} w={90} h={270} r={42} c="#2F8F8A" />
      <Box x={-150} y={228} w={32} h={50} c="#6B3B22" /><Box x={110} y={228} w={32} h={50} c="#6B3B22" />
    </g>
  </g>
);

/** 1 hook: the roll runs down the wall and papers it with bubbles; bubbles pop as it goes. */
const Wall: Scene = ({ f, n, u }) => {
  const y = L(560, 1150, io(f, -10, n * 0.92)), spin = y * 0.9;
  return (
    <Cam x={540} y={L(900, 860, u)} z={L(1.16, 1.02, io(f, 0, n))} sy={900}>
      <defs><BubbleDefs id="bwP1" s={1.25} /></defs>
      <Room f={f}>
        <path d={`M 190 -200 L 830 -200 L 830 ${y} L 190 ${y} Z`} fill={INK} opacity={0.25} transform="translate(18 16)" />
        <rect x={190} y={-300} width={640} height={y + 300} fill="url(#bwP1)" stroke={INK} strokeWidth={9} />
        {Array.from({ length: 7 }, (_, i) => {
          const at = 6 + i * 11, x = 260 + R(4, i) * 500, yy = Math.min(y - 130, 620 + R(5, i) * 480);
          return <Bang key={i} f={f} at={at} x={x} y={yy} r={74} len={9} />;
        })}
      </Room>
      <g>
        <ellipse cx={510} cy={y + 78} rx={380} ry={26} fill={INK} opacity={0.18} />
        <Box x={150} y={y - 62} w={720} h={124} r={62} c="#D7F3FB" k={10} />
        {Array.from({ length: 9 }, (_, i) => { const k = ((spin / 124 + i / 9) % 1); return <line key={i} x1={200} x2={820} y1={y - 58 + k * 116} y2={y - 58 + k * 116} stroke="#6FB7CF" strokeWidth={5} opacity={Math.sin(k * Math.PI) * 0.9} />; })}
        {Array.from({ length: 8 }, (_, i) => <circle key={i} cx={215 + i * 85} cy={y - 10 + 30 * Math.sin(spin / 40 + i)} r={22} fill="#EFFCFF" stroke="#4D8FAB" strokeWidth={4} />)}
        <Box x={104} y={y - 30} w={50} h={60} r={14} c="#C98B4A" /><Box x={866} y={y - 30} w={50} h={60} r={14} c="#C98B4A" />
      </g>
    </Cam>
  );
};

const curtain = (x: number, w: number, f: number, c: string, dot: string, dir: number, phase: number, vel: number) => {
  const folds = 6, top = 520, bot = 1310, sway = (i: number) => 14 * Math.sin(f * 0.2 + i * 1.3 + phase) + vel * 46 * (i % 2 ? 1 : 0.7);
  let d = `M ${x} ${top}`;
  for (let i = 1; i <= folds; i++) d += ` Q ${x + (i - 0.5) * (w / folds)} ${top + 26} ${x + i * (w / folds)} ${top}`;
  d += ` L ${x + w - sway(0)} ${bot}`;
  for (let i = folds; i >= 1; i--) d += ` Q ${x + (i - 0.5) * (w / folds) - sway(i)} ${bot + 50} ${x + (i - 1) * (w / folds) - sway(i)} ${bot}`;
  d += " Z";
  return (
    <g>
      <P d={d} c={c} w={10} />
      {Array.from({ length: folds - 1 }, (_, i) => <path key={i} d={`M ${x + (i + 1) * (w / folds)} ${top + 10} Q ${x + (i + 1) * (w / folds) + dir * 12} 900 ${x + (i + 1) * (w / folds) - sway(i)} ${bot - 10}`} fill="none" stroke={shade(c, 0.78)} strokeWidth={12} opacity={0.7} />)}
      {Array.from({ length: 18 }, (_, i) => {
        const gx = x + 50 + (i % 3) * (w / 3) + (Math.floor(i / 3) % 2) * 50, gy = 620 + Math.floor(i / 3) * 118;
        return gx < x + w - 20 ? <circle key={i} cx={gx - sway(i % 5) * ((gy - top) / 800)} cy={gy} r={25} fill={dot} /> : null;
      })}
      {Array.from({ length: folds + 1 }, (_, i) => <ellipse key={i} cx={x + i * (w / folds)} cy={492} rx={15} ry={30} fill="none" stroke="#F4F1EA" strokeWidth={9} />)}
    </g>
  );
};
/** 2 two shower curtains rattle along the rail and meet. */
const Curtains: Scene = ({ f, n, label, cue }) => {
  const hit = n * 0.62, k = L(0.5, 1, io(f, -6, hit + 4)), v = f < hit ? (1 - Math.abs(f / hit - 0.5) * 2) : ring(f, hit, 24) * 1.1;
  return (
    <Cam x={540} y={860} z={L(0.98, 1.16, io(f, 0, n))} sy={830} shake={5 * ring(f, hit, 10)} f={f}>
      <Back id="bwBath" a="#9FE0D6" b="#6FC7C1" />
      {Array.from({ length: 15 }, (_, i) => <line key={i} x1={-300 + i * 130} x2={-300 + i * 130} y1={-300} y2={2300} stroke="#5AB0AB" strokeWidth={6} />)}
      {Array.from({ length: 20 }, (_, i) => <line key={i} x1={-400} x2={1600} y1={-300 + i * 130} y2={-300 + i * 130} stroke="#5AB0AB" strokeWidth={6} />)}
      <P d="M -120 1340 L 1200 1340 L 1120 1640 Q 1100 1700 1040 1700 L 40 1700 Q -20 1700 -40 1640 Z" c="#FFFFFF" w={10} />
      <Tube d="M -400 470 L 1500 470" c="#D8DEE6" w={22} />
      {curtain(L(-560, 70, k), 560, f, "#5B8DEF", "#FFE27A", 1, 0, v)}
      {curtain(L(1080, 440, k), 560, f, "#FF7FA5", "#FFFFFF", -1, 2, -v)}
      <Bang f={f} at={hit} x={545} y={860} r={190} />
      {label ? <g transform={`translate(540 300) rotate(${-4 + 5 * ring(f, cue("year", 0.1), 26)}) scale(${0.9 * back(f, cue("year", 0.1) - 3, 9)})`}>
        <Box x={-270} y={-135} w={540} h={250} r={34} c="#FFD23F" k={12} /><Word t={label} x={0} y={62} s={190} /></g> : null}
      {f < hit ? <><Speed f={f} x={40} y={900} dx={-260} dy={0} /><Speed f={f} x={1040} y={900} dx={260} dy={0} /></> : null}
    </Cam>
  );
};

/** 3 the hot rollers seal the two sheets; a bumpy sheet comes out. */
const Roller: React.FC<{ x: number; y: number; r: number; a: number; hot: number }> = ({ x, y, r, a, hot }) => (
  <g>
    <circle cx={x} cy={y} r={r + 34} fill="#FF7A2E" opacity={0.28 * hot} />
    <Dot x={x} y={y} r={r} c="#E9573F" k={11} /><circle cx={x} cy={y} r={r * 0.78} fill="#FF8A5C" />
    {Array.from({ length: 6 }, (_, i) => { const b = a + (i * Math.PI) / 3; return <line key={i} x1={x + Math.cos(b) * 30} y1={y + Math.sin(b) * 30} x2={x + Math.cos(b) * r * 0.7} y2={y + Math.sin(b) * r * 0.7} stroke={INK} strokeWidth={14} strokeLinecap="round" />; })}
    <Dot x={x} y={y} r={34} c="#FFD9A8" />
  </g>
);
const Seal: Scene = ({ f, n }) => {
  const a = f * 0.13, go = io(f, 0, n * 0.35), run = f * 9, X = 560, Y = 830;
  const bumps = () => {
    let d = `M ${X} ${Y - 8}`;
    const end = X + 120 + 900 * go, step = 74, off = run % step;
    for (let x = X + off; x < end; x += step) d += ` L ${x} ${Y - 8} Q ${x + step * 0.46} ${Y - 78 * Math.min(1, (x - X) / 130)} ${x + step * 0.9} ${Y - 8}`;
    return d + ` L ${end} ${Y - 8} L ${end} ${Y + 14} L ${X} ${Y + 14} Z`;
  };
  return (
    <Cam x={L(480, 640, io(f, 0, n))} y={830} z={L(1.0, 1.18, io(f, 0, n))} sy={800} shake={2} f={f}>
      <Back id="bwFac" a="#5C6FA8" b="#36427A" />
      {Array.from({ length: 4 }, (_, i) => <g key={i}><Box x={-150 + i * 380} y={120} w={240} h={230} c="#8FB4E8" /><line x1={-30 + i * 380} x2={-30 + i * 380} y1={120} y2={350} stroke={INK} strokeWidth={8} /></g>)}
      <rect x={-900} y={1330} width={3000} height={900} fill="#2A3263" />
      <Box x={390} y={420} w={340} h={930} r={30} c="#F2B84B" k={11} /><Box x={420} y={450} w={280} h={870} r={20} c="#D99A2B" k={0} />
      {/* feed rolls */}
      <Line d={`M 90 560 Q 380 590 ${X} ${Y - 12}`} w={26} /><Line d={`M 90 560 Q 380 590 ${X} ${Y - 12}`} w={13} c="#5B8DEF" />
      <Line d={`M 90 1120 Q 380 1080 ${X} ${Y + 12}`} w={26} /><Line d={`M 90 1120 Q 380 1080 ${X} ${Y + 12}`} w={13} c="#FF7FA5" />
      {[[90, 480, "#5B8DEF", 1], [90, 1200, "#FF7FA5", -1]].map(([x, y, c, s], i) => (
        <g key={i}><Dot x={x as number} y={y as number} r={128} c={c as string} k={11} />
          {[0, 1, 2].map((k) => <circle key={k} cx={x as number} cy={y as number} r={100 - k * 26} fill="none" stroke={shade(c as string, 0.75)} strokeWidth={7} strokeDasharray="120 40" strokeDashoffset={(s as number) * run} />)}
          <Dot x={x as number} y={y as number} r={26} c="#FFF3DC" /></g>
      ))}
      <path d={bumps()} fill="#D7F3FB" stroke={INK} strokeWidth={9} strokeLinejoin="round" />
      <Roller x={X} y={Y - 142} r={130} a={a} hot={0.7 + 0.3 * Math.sin(f * 0.4)} /><Roller x={X} y={Y + 148} r={130} a={-a} hot={0.7 + 0.3 * Math.sin(f * 0.4)} />
      <Steam f={f} x={X + 70} y={Y - 40} n={9} r={38} h={420} dx={150} /><Steam f={f + 9} x={X - 70} y={Y - 60} n={6} r={30} h={340} dx={-90} />
      {/* gauge */}
      <Dot x={560} y={520} r={56} c="#FFFFFF" /><line x1={560} y1={520} x2={560 + 42 * Math.cos(-2.6 + 1.9 * go + 0.06 * Math.sin(f))} y2={520 + 42 * Math.sin(-2.6 + 1.9 * go + 0.06 * Math.sin(f))} stroke="#E53935" strokeWidth={9} strokeLinecap="round" />
    </Cam>
  );
};

/** 4 macro: the top film lifts into domes around trapped puffs of air. */
const Air: Scene = ({ f, n, cue }) => {
  const at = Math.min(cue("trapped", 0.35), n * 0.5), N = 5, w = 300, Y = 980;
  const h = (i: number) => { const a = L(0.22 + 0.06 * Math.sin(f * 0.6 + i), 1, back(f, at - 14 + i * 5, 12)); return 210 * a * (1 + 0.04 * Math.sin(f * 0.35 + i)); };
  let top = `M -420 ${Y}`;
  for (let i = 0; i < N; i++) { const x = -210 + i * w, hh = h(i); top += ` L ${x - 130} ${Y} C ${x - 130} ${Y - hh * 1.3} ${x + 130} ${Y - hh * 1.3} ${x + 130} ${Y}`; }
  top += ` L 1500 ${Y}`;
  return (
    <Cam x={L(440, 620, io(f, 0, n))} y={860} z={L(1.06, 1.22, io(f, 0, n))} sy={800}>
      <Back id="bwMac" a="#1E4B7A" b="#0F2C54" />
      <Rays x={540} y={980} c="#2A5F96" f={f} o={0.5} />
      {Array.from({ length: 22 }, (_, i) => {   // air rushing in, caught under the domes
        const k = (i % N), x0 = -300 + R(1, i) * 1700, x1 = -210 + k * w + (R(2, i) - 0.5) * 150, u = io(f, Math.min(at - 34, -8) + (i % 7) * 2, 26);
        const x = L(x0, x1, u), y = L(250 + R(3, i) * 300, Y - 60 - R(4, i) * 80, u) + 8 * Math.sin(f * 0.25 + i);
        return <g key={i} opacity={0.95}><circle cx={x} cy={y} r={20} fill="#9FE8FF" stroke={INK} strokeWidth={5} /><circle cx={x - 6} cy={y - 6} r={5} fill="#fff" /></g>;
      })}
      <path d={top + ` L 1500 ${Y + 10} L -420 ${Y + 10} Z`} fill="#BFF0FF" opacity={0.42} />
      <Line d={top} w={34} /><Line d={top} w={18} c="#EAFBFF" />
      {Array.from({ length: N }, (_, i) => <path key={i} d={`M ${-290 + i * w} ${Y - h(i) * 0.5} Q ${-280 + i * w} ${Y - h(i) * 0.86} ${-210 + i * w} ${Y - h(i) * 0.9}`} fill="none" stroke="#fff" strokeWidth={15} strokeLinecap="round" opacity={A(h(i), 120, 60)} />)}
      <Line d={`M -420 ${Y + 18} L 1500 ${Y + 18}`} w={46} /><Line d={`M -420 ${Y + 18} L 1500 ${Y + 18}`} w={28} c="#FF9DBB" />
      {Array.from({ length: N + 1 }, (_, i) => <g key={i} opacity={A(f, at - 10 + i * 5, 5)}><Box x={-400 + i * w} y={Y - 14} w={80} h={42} r={16} c="#FFB020" k={7} /></g>)}
      {Array.from({ length: N }, (_, i) => <Bang key={i} f={f} at={at - 4 + i * 5} x={-210 + i * w} y={Y - 230} r={60} len={8} />)}
    </Cam>
  );
};

/** 5 the bubble paper peels off the wall and crumples on the floor. */
const Flop: Scene = ({ f, n, cue }) => {
  const at = Math.min(Math.max(cue("flopped", 0.55) - 14, 8), n - 34), k = A(f, at, 20), land = at + 20;
  const sag = 24 * Math.sin(f * 0.3) * A(f, 0, 20), peel = k * k;
  const ty = L(250, 1100, peel), bend = 240 * Math.sin(Math.min(1, peel * 1.1) * Math.PI);
  return (
    <Cam x={540} y={L(800, 900, io(f, at, 18))} z={L(0.98, 1.14, io(f, at, 22))} sy={820} shake={14 * ring(f, land, 14)} f={f}>
      <defs><BubbleDefs id="bwP5" s={1.1} /></defs>
      <Room f={f} tilt={5 * ring(f, land, 18)}>
        {[[290, 430], [760, 640], [400, 980]].map(([x, y], i) => <g key={i} opacity={k}><Dot x={x} y={y} r={46} c="#E8B25C" k={0} /><Dot x={x + 60} y={y + 40} r={26} c="#E8B25C" k={0} /></g>)}
      </Room>
      {k < 1 ? (
        <g>
          <path d={`M 210 ${ty} Q 520 ${ty + sag + bend} 810 ${ty + 30 + sag * 0.6} L 830 ${L(1180, 1300, peel)} L 190 ${L(1180, 1300, peel)} Z`} fill="url(#bwP5)" stroke={INK} strokeWidth={10} strokeLinejoin="round" />
          <path d={`M 210 ${ty} Q 520 ${ty + sag + bend} 810 ${ty + 30 + sag * 0.6} L 790 ${ty + 110 + sag} Q 520 ${ty + 120 + sag + bend} 230 ${ty + 90} Z`} fill="#8CCBE0" stroke={INK} strokeWidth={9} strokeLinejoin="round" />
          {k > 0 ? <Speed f={f} x={520} y={ty - 60} dx={0} dy={-260} spread={280} /> : null}
        </g>
      ) : (
        <g transform={`translate(0 ${-40 * Math.max(0, ring(f, land, 16))})`}>
          <path d="M 120 1310 Q 150 1170 290 1200 Q 340 1050 480 1130 Q 560 1010 670 1130 Q 820 1100 850 1230 Q 950 1250 930 1330 Z" fill="url(#bwP5)" stroke={INK} strokeWidth={10} strokeLinejoin="round" />
          <path d="M 250 1290 Q 380 1190 470 1280 M 520 1270 Q 620 1170 740 1270" fill="none" stroke="#4D8FAB" strokeWidth={10} strokeLinecap="round" />
        </g>
      )}
      <Puff f={f} at={land} x={250} y={1300} r={120} c="#FFE9C9" /><Puff f={f} at={land} x={820} y={1300} r={120} c="#FFE9C9" seed={5} />
    </Cam>
  );
};

const Snow: React.FC<{ f: number; n?: number }> = ({ f, n = 46 }) => (
  <g>{Array.from({ length: n }, (_, i) => <circle key={i} cx={((R(1, i) * 1500 - f * (1.5 + 2 * R(2, i)) + 4000) % 1500) - 200} cy={((R(3, i) * 2100 + f * (6 + 7 * R(4, i))) % 2100) - 100} r={7 + 9 * R(5, i)} fill="#fff" opacity={0.95} />)}</g>
);
const Plant: React.FC<{ x: number; y: number; f: number; sad: number; s?: number }> = ({ x, y, f, sad, s = 1 }) => {
  const t = 5 * Math.sin(f * 0.16 + x) + sad * 3 * Math.sin(f * 1.7), g = sad > 0.5 ? "#7FA58E" : "#4FB04A";
  const hx = 18 * Math.sin(f * 0.12) + sad * 120, hy = -330 + sad * 130;
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <Tube d={`M 0 0 Q ${-20 + t} -180 ${hx} ${hy}`} c={g} w={18} />
      {[[-1, -110], [1, -170], [-1, -230]].map(([d, h], i) => <P key={i} d={`M 0 0 Q ${d * 70} ${-70 + sad * 90} ${d * 130} ${-10 + sad * 110} Q ${d * 70} ${20 + sad * 60} 0 0 Z`} c={g} w={8} t={`translate(${(hx * -h) / 330 * 0.6} ${h})`} />)}
      {[[-30, 40], [44, 70], [8, 104]].map(([dx, dy], i) => <g key={i}><Dot x={hx + dx} y={hy + dy + sad * 20} r={38} c={sad > 0.5 ? "#C77B6B" : "#F0452F"} /><circle cx={hx + dx - 12} cy={hy + dy - 12 + sad * 20} r={8} fill="#fff" opacity={0.8} /></g>)}
      <P d="M -88 0 L 88 0 L 66 120 L -66 120 Z" c="#C9693B" w={9} /><Box x={-100} y={-26} w={200} h={44} r={10} c="#DE7F4C" />
    </g>
  );
};
/** 6 the sheet drops over a greenhouse in the snow. */
const Greenhouse: Scene = ({ f, n, cue }) => {
  const at = Math.max(4, Math.min(cue("greenhouse", 0.45) - 8, n * 0.55)), k = drop(f, at, 13);
  const roof = "M 150 800 L 540 470 L 930 800", dy = L(-900, 0, k);
  const pl = "M 110 830 L 540 438 L 970 830 L 970 1120";
  return (
    <Cam x={540} y={870} z={L(0.94, 1.08, io(f, 0, n))} sy={830} shake={8 * ring(f, at + 13, 12)} f={f}>
      <defs><BubbleDefs id="bwP6" s={0.9} o={0.7} /></defs>
      <Back id="bwSnow" a="#7FA9D9" b="#C9DDF2" />
      <P d="M -400 1240 Q 100 1040 560 1200 Q 900 1080 1500 1230 L 1500 2300 L -400 2300 Z" c="#FFFFFF" w={8} />
      <P d="M 150 800 L 540 470 L 930 800 L 930 1290 L 150 1290 Z" c="#CFF3E4" w={11} />
      <Plant x={300} y={1180} f={f} sad={0} s={0.82} /><Plant x={540} y={1180} f={f + 20} sad={0} s={0.95} /><Plant x={785} y={1180} f={f + 40} sad={0} s={0.82} />
      <path d="M 150 800 L 930 800 M 345 636 L 345 1290 M 540 470 L 540 1290 M 735 636 L 735 1290 M 150 1290 L 930 1290" stroke="#2E7D6B" strokeWidth={16} fill="none" />
      <Line d={`${roof} L 930 1290 L 150 1290 Z`} w={22} c="#2E7D6B" />
      <g transform={`translate(0 ${dy})`}>
        <path d="M 90 850 L 540 430 L 990 850 L 1000 1130 Q 975 1165 950 1130 L 940 850 L 540 520 L 140 850 L 130 1130 Q 105 1165 80 1130 Z" fill="url(#bwP6)" stroke={INK} strokeWidth={10} strokeLinejoin="round" />
        <path d="M 140 850 L 540 520 L 940 850 L 940 1010 Q 840 1060 740 1010 Q 640 1060 540 1010 Q 440 1060 340 1010 Q 240 1060 140 1010 Z" fill="url(#bwP6)" opacity={0.75} stroke={INK} strokeWidth={8} strokeLinejoin="round" />
        {k < 0.98 && f > at ? <Speed f={f} x={540} y={420} dx={0} dy={-320} spread={400} /> : null}
      </g>
      <Puff f={f} at={at + 13} x={160} y={1200} r={100} /><Puff f={f} at={at + 13} x={930} y={1200} r={100} seed={4} />
      <Snow f={f} />
      <path d={pl} fill="none" />
    </Cam>
  );
};
/** 7 inside: cold gets in anyway, the thermometer drops and the plant sags. */
const Cold: Scene = ({ f, n, cue }) => {
  const at = Math.min(cue("failed", 0.4), n * 0.5), k = io(f, at - 8, 20);
  return (
    <Cam x={540} y={890} z={L(1.04, 1.14, io(f, 0, n))} sy={810} shake={3 * k} f={f}>
      <defs><BubbleDefs id="bwP7" s={1.3} o={0.6} /></defs>
      <Back id="bwIn" a="#9AD3C4" b="#CFEBDD" />
      <rect x={-400} y={-300} width={1900} height={1500} fill="url(#bwP7)" opacity={0.8} />
      <rect x={-900} y={-900} width={3000} height={3600} fill="#2F5FA8" opacity={0.55 * k} />
      {[120, 540, 960].map((x) => <rect key={x} x={x - 14} y={-300} width={28} height={1560} fill="#2E7D6B" stroke={INK} strokeWidth={7} />)}
      <Box x={-300} y={1240} w={1700} h={90} c="#B8763E" k={10} />
      <Plant x={400} y={1120} f={f} sad={k} s={1.55} />
      {/* thermometer */}
      <Box x={770} y={480} w={110} h={560} r={55} c="#FFFFFF" k={10} /><Dot x={825} y={1060} r={88} c="#FFFFFF" k={10} /><circle cx={825} cy={1060} r={62} fill={k > 0.5 ? "#3D8BFF" : "#E53935"} />
      <rect x={805} y={L(560, 940, k)} width={40} height={L(480, 100, k)} fill={k > 0.5 ? "#3D8BFF" : "#E53935"} />
      {Array.from({ length: 8 }, (_, i) => <line key={i} x1={850} x2={876} y1={560 + i * 56} y2={560 + i * 56} stroke={INK} strokeWidth={7} />)}
      {Array.from({ length: 5 }, (_, i) => {   // cold draughts pushing through the bubbles
        const u = ((f * 0.028 + i * 0.21) % 1), y = 470 + i * 150;
        return <path key={i} d={`M ${-200 + u * 900} ${y} q 70 -50 140 0 t 140 0 t 140 0`} fill="none" stroke="#EAF6FF" strokeWidth={16} strokeLinecap="round" opacity={k * Math.sin(u * Math.PI)} />;
      })}
      <g opacity={k}><Snow f={f} n={26} /></g>
    </Cam>
  );
};

const Computer: React.FC<{ f: number; s?: number; scared?: number; on?: boolean }> = ({ f, s = 1, scared = 0, on = true }) => (
  <g transform={`scale(${s})`}>
    <Box x={-270} y={-560} w={540} h={560} r={22} c="#3E7CB8" k={11} /><Box x={-240} y={-530} w={480} h={200} r={14} c="#DDE7EE" k={8} />
    {[-125, 125].map((x, i) => (
      <g key={i}><Dot x={x} y={-430} r={78} c="#F4F1EA" /><g transform={`rotate(${f * (i ? 7 : 7)} ${x} -430)`}>{[0, 1, 2].map((k) => <circle key={k} cx={x + 44 * Math.cos((k * Math.PI * 2) / 3)} cy={-430 + 44 * Math.sin((k * Math.PI * 2) / 3)} r={17} fill={INK} />)}</g><Dot x={x} y={-430} r={14} c="#E9573F" k={5} /></g>
    ))}
    <Box x={-240} y={-305} w={480} h={130} r={12} c="#24435F" k={8} />
    {Array.from({ length: 24 }, (_, i) => <circle key={i} cx={-210 + (i % 12) * 38} cy={-265 + Math.floor(i / 12) * 48} r={12} fill={on && R(i, Math.floor(f / 4)) > 0.45 ? ["#FFD23F", "#5CFF9D", "#FF6B5C"][i % 3] : "#14283A"} />)}
    <Box x={-240} y={-150} w={225} h={110} r={10} c="#5B97CF" k={7} /><Box x={15} y={-150} w={225} h={110} r={10} c="#5B97CF" k={7} />
    <Box x={-60} y={-100} w={34} h={14} r={7} c="#F4F1EA" k={4} /><Box x={26} y={-100} w={34} h={14} r={7} c="#F4F1EA" k={4} />
    {scared > 0 ? Array.from({ length: 3 }, (_, i) => { const u = (f * 0.05 + i / 3) % 1; return <g key={i} transform={`translate(${(i - 1) * 190} ${-620 - 150 * u + 260 * u * u}) rotate(${f * 14 + i * 70})`} opacity={scared}><Box x={-18} y={-7} w={36} h={14} c="#D5DCE3" k={5} /></g>; }) : null}
  </g>
);
/** 8 the delicate computer rattles along a bumpy road on an open cart. */
const Cart: Scene = ({ f, n, label }) => {
  const b = 22 * Math.abs(Math.sin(f * 0.42)) + 12 * Math.abs(Math.sin(f * 0.77)), r = 3.6 * Math.sin(f * 0.42);
  return (
    <Cam x={540} y={850} z={L(1.12, 1.0, io(f, 0, n))} sy={800} shake={4} f={f}>
      <Back id="bwRoad" a="#FFD9A0" b="#FF9E6D" />
      {Array.from({ length: 5 }, (_, i) => <P key={i} d={`M ${((i * 420 - f * 5) % 2100 + 2100) % 2100 - 500} 1180 q 130 -${240 + 80 * R(i, 1)} 270 0 Z`} c="#E07B54" w={8} />)}
      <rect x={-900} y={1180} width={3000} height={900} fill="#6B4A5E" /><line x1={-900} x2={2100} y1={1180} y2={1180} stroke={INK} strokeWidth={10} />
      {Array.from({ length: 9 }, (_, i) => <ellipse key={i} cx={((i * 260 - f * 22) % 2340 + 2340) % 2340 - 600} cy={1215 + 26 * (i % 3)} rx={60} ry={15} fill="#4A3145" />)}
      <g transform={`translate(540 ${1090 - b}) rotate(${r})`}>
        <Computer f={f} scared={1} />
        {label ? <g><Box x={-150} y={-660} w={300} h={84} r={18} c="#FFF3DC" k={8} /><text x={0} y={-598} textAnchor="middle" fontFamily="PoppinsEB, Poppins, sans-serif" fontWeight={800} fontSize={56} fill={INK}>{label}</text></g> : null}
        <Box x={-340} y={0} w={680} h={46} r={12} c="#A86A3C" k={10} />
      </g>
      {[300, 780].map((x, i) => <g key={i} transform={`translate(${x} 1160) rotate(${f * 22})`}><Dot x={0} y={0} r={64} c="#3A3350" k={10} /><Dot x={0} y={0} r={24} c="#F2B84B" k={7} /><line x1={-56} x2={56} y1={0} y2={0} stroke="#F2B84B" strokeWidth={9} /></g>)}
      <Puff f={f % 16} at={0} x={210} y={1200} r={60} len={16} c="#EBC9A6" /><Puff f={(f + 8) % 16} at={0} x={690} y={1200} r={60} len={16} c="#EBC9A6" seed={9} />
      <Speed f={f} x={170} y={780} dx={-260} dy={0} spread={240} />
    </Cam>
  );
};
/** 9 the sheet whips around the machine, band by band. */
const Wrap: Scene = ({ f, n }) => {
  const bands = 6;
  return (
    <Cam x={540} y={840} z={L(1.0, 1.1, io(f, 0, n))} sy={800}>
      <defs><BubbleDefs id="bwP9" s={0.8} o={0.74} /></defs>
      <Back id="bwWr" a="#36B5A2" b="#1C8577" /><Rays x={540} y={830} c="#4CC9B5" f={f} o={0.6} />
      <ellipse cx={540} cy={1200} rx={420} ry={50} fill={INK} opacity={0.3} />
      <g transform={`translate(540 1190) rotate(${2 * Math.sin(f * 0.5) * (1 - A(f, n * 0.7, 10))})`}>
        <Computer f={f} s={1.2} />
        {Array.from({ length: bands }, (_, i) => {
          const a = out(f, 2 + i * (n * 0.62 / bands), n * 0.2), y = -40 - i * 122, left = i % 2 === 0, w = 760 * a;
          return a > 0 ? (
            <g key={i}>
              <path d={left ? `M -380 ${y - 130} L ${-380 + w} ${y - 170} L ${-380 + w} ${y + 10} L -380 ${y + 40} Z` : `M 380 ${y - 130} L ${380 - w} ${y - 170} L ${380 - w} ${y + 10} L 380 ${y + 40} Z`} fill="url(#bwP9)" stroke={INK} strokeWidth={9} strokeLinejoin="round" />
              {a < 1 ? <Box x={(left ? -380 + w : 380 - w) - 46} y={y - 200} w={92} h={240} r={44} c="#EAFBFF" k={10} /> : null}
            </g>
          ) : null;
        })}
      </g>
      <Bang f={f} at={Math.round(n * 0.8)} x={540} y={640} r={230} len={14} />
    </Cam>
  );
};
/** 10 dropped off the truck, the wrapped machine just bounces. */
const Bounce: Scene = ({ f, n }) => {
  const k = drop(f, 0, 12), x = L(760, 520, out(f, 0, 26)), y = L(420, 1180, k), land = 12, q = ring(f, land, 14);
  return (
    <Cam x={560} y={860} z={L(0.96, 1.12, io(f, 6, n))} sy={810} shake={12 * ring(f, land, 10)} f={f}>
      <defs><BubbleDefs id="bwP10" s={0.8} o={0.62} /></defs>
      <Back id="bwSt" a="#8FD0F5" b="#D9F1FF" />
      <rect x={-900} y={1200} width={3000} height={900} fill="#7A8494" /><line x1={-900} x2={2100} y1={1200} y2={1200} stroke={INK} strokeWidth={10} />
      <Box x={820} y={240} w={700} h={800} r={20} c="#E9573F" k={12} /><Box x={850} y={280} w={300} h={700} c="#5A2A2A" k={9} /><P d="M 820 1040 L 420 1215 L 470 1235 L 860 1080 Z" c="#C9D1DA" w={9} />
      <Dot x={1010} y={1130} r={96} c="#2B2838" k={10} /><Dot x={1010} y={1130} r={38} c="#C9D1DA" />
      <ellipse cx={x} cy={1205} rx={320} ry={34} fill={INK} opacity={0.3 * k} />
      <g transform={`translate(${x} ${y}) rotate(${L(18, 0, k)}) scale(${1 + 0.12 * Math.max(0, q)} ${1 - 0.16 * Math.max(0, q)})`}>
        <Computer f={f} s={0.98} on={f > land + 4} />
        <rect x={-330} y={-610} width={660} height={640} rx={90} fill="url(#bwP10)" stroke={INK} strokeWidth={10} />
        <path d="M -330 -330 L 330 -330 M 0 -610 L 0 30" stroke="#E8B34A" strokeWidth={26} opacity={0.9} />
      </g>
      <Puff f={f} at={land} x={x - 280} y={1190} r={110} c="#DDE3EA" /><Puff f={f} at={land} x={x + 280} y={1190} r={110} c="#DDE3EA" seed={6} />
      {f > land + 6 ? Array.from({ length: 5 }, (_, i) => { const a = -2.6 + i * 0.55, o = out(f, land + 6, 12); return <line key={i} x1={x + Math.cos(a) * 420} y1={760 + Math.sin(a) * 420} x2={x + Math.cos(a) * (420 + 90 * o)} y2={760 + Math.sin(a) * (420 + 90 * o)} stroke="#FFD23F" strokeWidth={16} strokeLinecap="round" opacity={1 - A(f, n - 14, 12)} />; }) : null}
    </Cam>
  );
};
/** 11 wrapped parcels stream along belts by the thousand, around the planet. */
const Parcels: Scene = ({ f, n }) => (
  <Cam x={540} y={860} z={L(1.12, 0.94, io(f, 0, n))} sy={810}>
    <defs><BubbleDefs id="bwP11" s={0.5} o={0.7} /></defs>
    <Back id="bwW" a="#2B2160" b="#5C3FA0" />
    {Array.from({ length: 40 }, (_, i) => <circle key={i} cx={R(1, i) * 1500 - 200} cy={R(2, i) * 1900 - 100} r={3 + 4 * R(3, i)} fill="#fff" opacity={0.5 + 0.5 * Math.sin(f * 0.2 + i)} />)}
    <Dot x={540} y={860} r={300} c="#3FA7F0" k={12} />
    <clipPath id="bwG"><circle cx={540} cy={860} r={294} /></clipPath>
    <g clipPath="url(#bwG)">{[0, 1].map((k) => <g key={k} transform={`translate(${((f * 3.2) % 760) - k * 760} 0)`}>
      <P d="M 300 640 q 90 -60 160 10 q 70 70 -10 130 q -50 60 -20 130 q -60 40 -90 -60 q -90 -90 -40 -210 Z" c="#5DBB4A" w={8} /><P d="M 640 700 q 130 -70 220 20 q 30 90 -60 130 q 30 120 -60 190 q -70 -40 -60 -150 q -80 -80 -40 -190 Z" c="#5DBB4A" w={8} /></g>)}
      <circle cx={640} cy={780} r={300} fill="none" stroke="#fff" strokeWidth={60} opacity={0.12} /></g>
    {Array.from({ length: 26 }, (_, i) => {   // parcels orbiting on three tilted rings
      const ringI = i % 3, a = (i / 26) * Math.PI * 2 * 3 + f * (0.035 + 0.006 * ringI), rx = 470 + ringI * 60, ry = 150 + ringI * 90, tilt = [-0.35, 0.3, 0.05][ringI];
      const ex = Math.cos(a) * rx, ey = Math.sin(a) * ry, x = 540 + ex * Math.cos(tilt) - ey * Math.sin(tilt), y = 860 + ex * Math.sin(tilt) + ey * Math.cos(tilt), front = Math.sin(a) > -0.15, s = 0.8 + 0.45 * Math.sin(a);
      return front ? <g key={i} transform={`translate(${x} ${y}) rotate(${8 * Math.sin(f * 0.2 + i)}) scale(${s})`}><Box x={-58} y={-48} w={116} h={96} r={20} c="#D79A55" k={8} /><rect x={-58} y={-48} width={116} height={96} rx={20} fill="url(#bwP11)" opacity={0.35} stroke={INK} strokeWidth={8} /><rect x={-58} y={-48} width={116} height={96} rx={20} fill="none" stroke={INK} strokeWidth={8} /><rect x={-11} y={-44} width={22} height={88} fill="#F3D9A8" /><rect x={18} y={12} width={30} height={22} rx={3} fill="#FFFFFF" /></g> : null;
    })}
  </Cam>
);

/** 12 the old wallpaper roll now feeds a packing belt: bare things go in, wrapped things come out. */
const Belt: Scene = ({ f, n }) => {
  const X = 540, item = (i: number) => ((f * 11 + i * 330) % 1650) - 280;
  const things = [
    <g key="vase"><P d="M -50 0 Q -110 -110 -40 -190 L -50 -240 L 50 -240 L 40 -190 Q 110 -110 50 0 Z" c="#F0657A" w={9} /><path d="M -74 -110 L 74 -110" stroke="#FFE27A" strokeWidth={16} /></g>,
    <g key="radio"><Box x={-120} y={-170} w={240} h={170} r={24} c="#4FA3A0" k={9} /><Dot x={-50} y={-85} r={46} c="#E8F4F2" k={7} /><Dot x={65} y={-110} r={20} c="#FFD23F" k={6} /><Line d="M 70 -170 L 120 -270" w={9} /></g>,
    <g key="lamp"><Box x={-60} y={-24} w={120} h={24} r={10} c="#C98B4A" k={8} /><Line d="M 0 -24 L 0 -130" w={16} /><P d="M -90 -120 L 90 -120 L 50 -240 L -50 -240 Z" c="#FFE27A" w={9} /></g>,
    <g key="cup"><P d="M -80 -150 L 80 -150 L 60 0 L -60 0 Z" c="#FFFFFF" w={9} /><path d="M 76 -120 Q 140 -110 120 -60 Q 100 -30 66 -40" fill="none" stroke={INK} strokeWidth={14} /></g>,
    <g key="clock"><Dot x={0} y={-110} r={105} c="#FFF3DC" k={10} /><Line d="M 0 -110 L 0 -175 M 0 -110 L 46 -90" w={10} /></g>];
  return (
    <Cam x={540} y={840} z={L(1.0, 1.12, io(f, 0, n))} sy={800}>
      <defs><BubbleDefs id="bwPb" s={0.62} o={0.72} /></defs>
      <Back id="bwBelt" a="#F7C873" b="#EFA95B" />
      {Array.from({ length: 16 }, (_, i) => <rect key={i} x={-400 + i * 130} y={-200} width={60} height={2400} fill="#FFDD9A" opacity={0.45} />)}
      <Box x={-400} y={1120} w={1900} h={90} r={45} c="#4A4458" k={10} />
      {Array.from({ length: 12 }, (_, i) => <Dot key={i} x={((i * 160 + f * 11) % 1920) - 400} y={1165} r={22} c="#8B849C" k={6} />)}
      {Array.from({ length: 5 }, (_, i) => { const x = item(i); return x < X + 30 ? <g key={i} transform={`translate(${x} 1118)`}>{things[i]}</g> : null; })}
      {Array.from({ length: 5 }, (_, i) => { const x = item(i), q = ring(f, Math.round(f - (x - X) / 11), 12); return x >= X - 20 ? <g key={i} transform={`translate(${x} 1118) scale(${1 + 0.14 * q} ${1 - 0.12 * q})`}>{things[i]}<rect x={-150} y={-290} width={300} height={290} rx={70} fill="url(#bwPb)" stroke={INK} strokeWidth={9} /><path d="M -150 -140 L 150 -140" stroke="#E8B34A" strokeWidth={22} /></g> : null; })}
      <path d={`M ${X - 120} 560 L ${X + 120} 560 L ${X + 150} 1116 L ${X - 90} 1116 Z`} fill="url(#bwPb)" stroke={INK} strokeWidth={9} strokeLinejoin="round" />
      <Box x={X - 250} y={470} w={500} h={150} r={75} c="#D7F3FB" k={11} />
      {Array.from({ length: 9 }, (_, i) => { const k = (((f * 9) / 150 + i / 9) % 1); return <line key={i} x1={X - 200} x2={X + 200} y1={475 + k * 140} y2={475 + k * 140} stroke="#6FB7CF" strokeWidth={5} opacity={Math.sin(k * Math.PI)} />; })}
      <Box x={X - 300} y={508} w={54} h={74} r={14} c="#C98B4A" /><Box x={X + 246} y={508} w={54} h={74} r={14} c="#C98B4A" />
    </Cam>
  );
};

export const BUBBLEWRAP: Record<string, React.FC<SP>> = {
  "bw.wall": Wall, "bw.curtains": Curtains, "bw.seal": Seal, "bw.air": Air, "bw.flop": Flop, "bw.greenhouse": Greenhouse, "bw.cold": Cold,
  "bw.cart": Cart, "bw.wrap": Wrap, "bw.bounce": Bounce, "bw.parcels": Parcels, "bw.belt": Belt,
};
