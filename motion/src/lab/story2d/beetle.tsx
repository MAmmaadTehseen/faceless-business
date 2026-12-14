// story2d/beetle.tsx: scenes for "What happens when a toad swallows this beetle?" (2026-12-14). Cartoon only, nothing gory.
import React from "react";
import { A, Bang, Bg as Back, Box, Cam, Dot, Eye, INK, L, Line, P, Puff, R, Rays, SP, Scene, Speed, Steam, Tube, Word, back, io, out, ring, shade } from "./kit";

type TP = { x: number; y: number; s?: number; f: number; c?: string; open?: number; lx?: number; ly?: number; lid?: number; bulge?: number; pupil?: number; sq?: number; r?: number; smile?: number; children?: React.ReactNode };
/** A round toad seen from the front; origin at its feet. `open` mouth 0..1, `bulge` belly, `sq` squash. */
const Toad: React.FC<TP> = ({ x, y, s = 1, f, c = "#8DB255", open = 0, lx = 0, ly = 0, lid = 1, bulge = 0, pupil = 0.5, sq = 0, r = 0, smile = 1, children }) => {
  const d = shade(c, 0.78), br = 0.015 * Math.sin(f * 0.14), b = 1 + bulge;
  return (
    <g transform={`translate(${x} ${y}) rotate(${r}) scale(${s * (1 + sq * 0.5 + br)} ${s * (1 - sq - br)})`}>
      {[-1, 1].map((k) => <g key={k}><Dot x={k * 350} y={-110} r={128} ry={120} c={d} k={11} /><P d={`M ${k * 250} 0 Q ${k * 260} -50 ${k * 340} -46 Q ${k * 470} -50 ${k * 500} 0 Z`} c={c} w={10} /></g>)}
      <P d={`M ${-350 * b} 0 Q ${-440 * b} -240 -310 -400 Q -260 -560 0 -560 Q 260 -560 310 -400 Q ${440 * b} -240 ${350 * b} 0 Z`} c={c} w={12} />
      {[[-240, -300, 20], [-290, -210, 26], [265, -260, 24], [300, -170, 18], [-90, -500, 16], [70, -512, 20], [0, -470, 12]].map(([a, e, q], i) => <circle key={i} cx={a} cy={e} r={q} fill={d} />)}
      <ellipse cx={0} cy={-135} rx={255 * b} ry={Math.min(150 * b, 195)} fill="#F4E9B8" stroke={INK} strokeWidth={8} />
      {children}
      {[-1, 1].map((k) => <g key={k}><Tube d={`M ${k * 215} -190 Q ${k * 265} -90 ${k * 205} -14`} c={c} w={62} /><P d={`M ${k * 130} 8 Q ${k * 140} -40 ${k * 205} -40 Q ${k * 280} -40 ${k * 290} 8 Z`} c={c} w={9} /></g>)}
      {open > 0.04 ? (
        <g><P d={`M -262 -385 Q 0 ${-430 - 60 * open} 262 -385 Q 250 ${-340 + 190 * open} 0 ${-330 + 215 * open} Q -250 ${-340 + 190 * open} -262 -385 Z`} c="#7A2436" w={12} />
          <path d={`M -150 ${-330 + 120 * open} Q 0 ${-390 + 110 * open} 150 ${-330 + 120 * open} Q 120 ${-338 + 196 * open} 0 ${-336 + 200 * open} Q -120 ${-338 + 196 * open} -150 ${-330 + 120 * open} Z`} fill="#FF8FA3" /></g>
      ) : <Line d={`M -262 -385 Q 0 ${-385 + 90 * smile} 262 -385`} w={14} />}
      {[-1, 1].map((k) => <g key={k}><Dot x={k * 185} y={-560} r={100} c={c} k={11} /><Eye x={k * 185} y={-568} r={72} lx={lx} ly={ly} open={lid} pupil={pupil} c="#FFF3B0" lid={d} /></g>)}
    </g>
  );
};
/** The bombardier beetle from the side, facing right; origin under its feet, about 330 long. `see` = cutaway of the two chambers. */
const Beetle: React.FC<{ x: number; y: number; s?: number; f: number; walk?: number; r?: number; flip?: boolean; lid?: number; look?: number; see?: number; pump?: number }> = ({ x, y, s = 1, f, walk = 1, r = 0, flip, lid = 1, look = 0.5, see = 0, pump = 0 }) => {
  const w = f * 0.75 * walk, o = "#F39A2E", hop = Math.abs(Math.sin(w)) * 7 * walk;
  return (
    <g transform={`translate(${x} ${y}) rotate(${r}) scale(${flip ? -s : s} ${s}) translate(0 ${-hop})`}>
      {[-95, -15, 60].map((a, i) => { const k = 24 * Math.sin(w + i * 2.1) * walk; return <g key={i}><Line d={`M ${a} -62 L ${a - 34 + k} -34 L ${a - 30 + k * 1.4} ${hop}`} w={20} /><Line d={`M ${a} -62 L ${a - 34 + k} -34 L ${a - 30 + k * 1.4} ${hop}`} w={9} c={o} /></g>; })}
      <path d={`M 150 -128 Q 196 -190 ${236 + 8 * Math.sin(f * 0.4)} -176 M 140 -132 Q 160 -208 ${196 + 8 * Math.sin(f * 0.4 + 1)} -216`} fill="none" stroke={INK} strokeWidth={9} strokeLinecap="round" />
      <P d={`M -172 -84 Q -196 ${-92 - 10 * pump} -190 -70 Q -184 -54 -160 -60 Z`} c="#F39A2E" w={8} />
      <Dot x={-58} y={-98} r={122 + 6 * pump} ry={68 + 5 * pump} c={see ? "#FCE7C3" : "#2E3150"} k={10} />
      {see ? null : <g><path d="M -120 -152 Q -100 -100 -126 -46 M -58 -164 Q -44 -100 -60 -34" fill="none" stroke="#F7B733" strokeWidth={24} /><path d="M -150 -122 Q -90 -150 10 -134" fill="none" stroke="#fff" strokeWidth={8} opacity={0.4} strokeLinecap="round" /></g>}
      <Dot x={78} y={-98} r={46} c={o} k={10} /><Dot x={132} y={-104} r={42} c={o} k={10} />
      <Eye x={146} y={-114} r={22} lx={look} open={lid} c="#fff" lid={o} pupil={0.55} />
      <path d={lid < 0.7 ? "M 140 -78 Q 154 -88 168 -80" : "M 140 -84 Q 156 -70 170 -86"} fill="none" stroke={INK} strokeWidth={7} strokeLinecap="round" />
    </g>
  );
};
/** A pulsing hot jet from (x, y) toward `a` degrees. */
const Jet: React.FC<{ f: number; x: number; y: number; a: number; len: number; on: number; w?: number }> = ({ f, x, y, a, len, on, w = 1 }) => on <= 0 ? null : (
  <g transform={`translate(${x} ${y}) rotate(${a})`}>
    {[-1, 0, 1].map((k) => <Line key={k} d={`M 10 ${k * 6} L ${len * (0.55 + 0.2 * on)} ${k * 62 * w}`} w={k ? 8 : 12} c="#FFF6DC" o={0.9 * on} />)}
    {Array.from({ length: 26 }, (_, i) => {   // hot droplets and steam that swell as they fly, oldest drawn first
      const u = ((f * 0.075 + (26 - i) / 26) % 1), yy = (R(2, i) - 0.5) * 250 * w * u, r = (10 + 62 * u * (0.6 + 0.6 * R(3, i))) * Math.min(1.25, w);
      return <circle key={i} cx={30 + len * 1.1 * u} cy={yy - 60 * u * u} r={r * (0.5 + 0.5 * on)} fill={["#FFFFFF", "#FFE9C9", "#FFB05C", "#FFFFFF"][i % 4]} stroke={INK} strokeWidth={5} opacity={on * (1 - u * u * 0.75)} />;
    })}
    {Array.from({ length: 12 }, (_, i) => { const u = ((f * 0.16 + R(1, i)) % 1); return <circle key={i} cx={len * 1.3 * u} cy={(R(4, i) - 0.5) * 330 * w * u} r={7 + 6 * R(5, i)} fill="#FF7A2E" stroke={INK} strokeWidth={4} opacity={on * (1 - u * 0.5)} />; })}
  </g>
);
const Grass: React.FC<{ y: number; f: number; c?: string }> = ({ y, f, c = "#5C9E3F" }) => (
  <g><rect x={-900} y={y} width={2900} height={1600} fill={c} /><Line d={`M -900 ${y} L 2000 ${y}`} w={10} />
    {Array.from({ length: 44 }, (_, i) => { const x = -500 + i * 48 + 30 * R(1, i), h = 40 + 60 * R(2, i), b = 10 * Math.sin(f * 0.1 + i); return <P key={i} d={`M ${x - 12} ${y + 4} Q ${x - 4 + b * 0.4} ${y - h * 0.6} ${x + b} ${y - h} Q ${x + 10 + b * 0.4} ${y - h * 0.5} ${x + 14} ${y + 4} Z`} c={i % 2 ? shade(c, 1.15) : shade(c, 0.86)} w={6} />; })}
    {Array.from({ length: 12 }, (_, i) => <ellipse key={i} cx={-300 + i * 160 + 70 * R(3, i)} cy={y + 130 + 260 * R(4, i)} rx={60} ry={12} fill={shade(c, 0.82)} />)}</g>
);
const Night: React.FC<{ id: string; f: number }> = ({ id, f }) => (
  <g><Back id={id} a="#2B3F7A" b="#7E8FCF" /><Dot x={900} y={560} r={92} c="#FFF2C4" k={9} /><circle cx={874} cy={536} r={16} fill="#E9D9A0" /><circle cx={926} cy={590} r={22} fill="#E9D9A0" />
    {Array.from({ length: 30 }, (_, i) => <circle key={i} cx={R(1, i) * 1400 - 160} cy={R(2, i) * 760} r={3 + 4 * R(3, i)} fill="#fff" opacity={0.5 + 0.5 * Math.sin(f * 0.12 + i)} />)}
    <P d="M -400 1010 Q 60 800 420 960 Q 760 820 1500 1000 L 1500 1500 L -400 1500 Z" c="#4A6C8F" w={9} /></g>
);

/** 1 the beetle strolls by; the tongue snaps it up; gulp. */
const Gulp: Scene = ({ f, n, cue }) => {
  const at = Math.max(16, Math.min(cue("swallows", 0.6) - 6, n - 34)), tx = 880, go = A(f, at, 4), bk = A(f, at + 5, 6), ext = go * (1 - bk), gone = f > at + 11;
  const bx = L(1010, tx, A(f, -6, at + 4)), by = 1150, mx = 360, my = 830, ex = L(mx, tx - 40, ext), ey = L(my, by - 90, ext), gulp = ring(f, at + 13, 18);
  return (
    <Cam x={L(520, 480, io(f, at, 16))} y={860} z={L(0.94, 1.04, io(f, at - 4, 22))} sy={890} shake={10 * ring(f, at + 11, 10)} f={f}>
      <Night id="beN1" f={f} /><Grass y={1150} f={f} />
      <Toad x={340} y={1170} f={f} s={0.96} open={f >= at - 2 && !gone ? 0.75 : 0} lx={gone ? 0 : 0.85} ly={gone ? 0 : 0.7} pupil={gone ? 0.36 : 0.56} bulge={gone ? 0.1 + 0.08 * gulp : 0} sq={0.08 * gulp} />
      {ext > 0 && !gone ? <g><Tube d={`M ${mx} ${my} Q ${(mx + ex) / 2} ${my - 50} ${ex} ${ey}`} c="#FF8FA3" w={46} k={9} /><Dot x={ex} y={ey} r={48} c="#FF8FA3" k={9} /></g> : null}
      {!gone ? <Beetle x={bk > 0 ? ex + 60 : bx} y={bk > 0 ? ey + 80 : by} f={f} s={0.82} walk={bk > 0 ? 0 : 1} r={bk * 40} flip look={0.7} /> : null}
      <Bang f={f} at={at + 4} x={tx} y={by - 80} r={150} /><Puff f={f} at={at + 12} x={340} y={1170} r={120} c="#CFE3A0" />
    </Cam>
  );
};
/** 2 hero walk: the beetle marches past, low camera. */
const Hero: Scene = ({ f, n }) => (
  <Cam x={540} y={900} z={L(1.06, 1.22, io(f, 0, n))} sy={790}>
    <Back id="beH" a="#FFC857" b="#FF9F45" /><Rays x={540} y={820} c="#FFD77F" f={f} o={0.7} />
    <g transform={`translate(${-(f * 9) % 160} 0)`}><Grass y={1120} f={f} c="#6DA544" /></g>
    <Beetle x={L(380, 560, io(f, 0, n))} y={1125} f={f} s={2.15} />
    {[0, 1, 2].map((i) => <Puff key={i} f={(f + i * 7) % 21} at={1} x={240 - i * 30} y={1120} r={46} len={20} c="#E8D6A0" seed={i + 2} />)}
  </Cam>
);
/** 3 cutaway: two liquids run into one chamber, fizz and heat up. */
const Mix: Scene = ({ f, n, cue }) => {
  const at = Math.min(cue("chemicals", 0.45), n * 0.55), k = io(f, at - 10, 22), hot = A(f, at + 4, 22), X = 560, Y = 830;
  const drops = (c: string, sy: number, seed: number) => Array.from({ length: 9 }, (_, i) => { const u = ((f * 0.035 + i / 9 + R(seed, i) * 0.05) % 1); return <circle key={i} cx={L(900, 470, u)} cy={Y + sy * (1 - u * u) + 8 * Math.sin(f * 0.3 + i)} r={22} fill={c} stroke={INK} strokeWidth={6} />; });
  return (
    <Cam x={L(600, 520, io(f, 0, n))} y={Y} z={L(0.98, 1.12, io(f, 0, n))} sy={800} shake={4 * hot} f={f}>
      <Back id="beM" a="#2E3150" b="#1B1D38" />
      <P d={`M -300 ${Y - 360} Q 500 ${Y - 560} 1500 ${Y - 300} L 1500 ${Y + 300} Q 500 ${Y + 520} -300 ${Y + 330} Z`} c="#FCE7C3" w={16} /><path d={`M -300 ${Y - 300} Q 500 ${Y - 490} 1500 ${Y - 240}`} fill="none" stroke="#F7B733" strokeWidth={36} opacity={0.8} />
      <P d={`M 1240 ${Y - 250} Q 860 ${Y - 290} 800 ${Y - 170} Q 760 ${Y - 90} 560 ${Y - 50} L 560 ${Y + 2} Q 800 ${Y - 10} 1240 ${Y - 20} Z`} c="#BFE6FF" w={11} />
      <P d={`M 1240 ${Y + 250} Q 860 ${Y + 290} 800 ${Y + 170} Q 760 ${Y + 90} 560 ${Y + 50} L 560 ${Y - 2} Q 800 ${Y + 10} 1240 ${Y + 20} Z`} c="#FFE27A" w={11} />
      {drops("#4FA9F5", -140, 1)}{drops("#F5A623", 140, 4)}
      <Dot x={360} y={Y} r={232 + 14 * hot * Math.sin(f * 0.9)} c={hot > 0.5 ? "#FF7A3C" : "#E9C5A0"} k={16} /><circle cx={360} cy={Y} r={180} fill={hot > 0.2 ? "#FFB347" : "#F3DFC0"} />
      {Array.from({ length: 26 }, (_, i) => { const u = ((f * (0.03 + 0.05 * hot) + R(1, i)) % 1), a = R(2, i) * 6.28, d = 165 * Math.sqrt(R(3, i)); return <circle key={i} cx={360 + Math.cos(a) * d} cy={Y + 120 - 270 * u * (0.5 + 0.5 * R(4, i))} r={(10 + 20 * R(5, i)) * (0.4 + 0.8 * k)} fill={i % 3 ? "#FFF3C4" : i % 2 ? "#4FA9F5" : "#FF6B35"} stroke={INK} strokeWidth={5} opacity={Math.sin(u * Math.PI)} />; })}
      <path d={`M 130 ${Y - 26} L -260 ${Y - 60} L -260 ${Y + 60} L 130 ${Y + 26} Z`} fill={hot > 0.5 ? "#FFB347" : "#EBD2AE"} stroke={INK} strokeWidth={12} />
      <Steam f={f} x={-60} y={Y} n={Math.round(8 * hot)} r={34} h={120} dx={-240} />
      {[0, 1].map((i) => <Bang key={i} f={f} at={at + 6 + i * 12} x={300 + i * 130} y={Y - 60 + i * 90} r={120} len={9} />)}
    </Cam>
  );
};
/** 4 outside: the rear end fires in pulses. */
const Spray: Scene = ({ f, n }) => {
  const p = Math.max(0, Math.sin(f * 0.95)), on = f > 3 ? 0.55 + 0.45 * p : f / 6;
  return (
    <Cam x={L(590, 560, io(f, 0, n))} y={860} z={L(0.94, 1.04, io(f, 0, n))} sy={810} shake={7 * p} f={f}>
      <Back id="beS" a="#C0392B" b="#7B1E3A" /><Rays x={420} y={900} c="#E35B45" f={f} o={0.7} /><Grass y={1150} f={f} c="#4F7F3A" />
      <Jet f={f} x={474} y={965} a={194 + 4 * Math.sin(f * 0.7)} len={420 + 110 * p} on={on} w={1.15} />
      <Beetle x={760} y={1155} f={f} s={1.75} walk={0} r={6 + 3 * p} pump={p} look={-0.6} />
      <Steam f={f} x={120} y={840} n={8} r={54} h={420} dx={-60} per={26} />
    </Cam>
  );
};
/** 5 cutaway of the belly: the blast goes off inside; the toad's eyes pop. */
const Belly: Scene = ({ f, n }) => {
  const p = Math.max(0, Math.sin(f * 0.8 - 0.6)), b = 0.22 + 0.1 * p;
  return (
    <Cam x={540} y={L(800, 850, io(f, 0, n))} z={L(1.12, 1.36, io(f, 0, n))} sy={790} shake={8 * p} f={f}>
      <Night id="beN2" f={f} /><Grass y={1180} f={f} />
      <Toad x={540} y={1190} f={f} s={1.06} bulge={b} pupil={0.26} lx={0.1 * Math.sin(f * 1.9)} ly={0.5} smile={-0.9} sq={-0.05 * p}>
        <clipPath id="beBC"><ellipse cx={0} cy={-158} rx={300} ry={186} /></clipPath>
        <ellipse cx={0} cy={-158} rx={300} ry={186} fill="#FFB7A8" stroke={INK} strokeWidth={11} />
        <g clipPath="url(#beBC)"><path d={`M -330 -70 q 60 ${-24 - 10 * p} 120 0 t 120 0 t 120 0 t 120 0 t 120 0 L 330 60 L -330 60 Z`} fill="#CFE07A" stroke={INK} strokeWidth={7} />
          <Jet f={f} x={-10} y={-150} a={196} len={180 + 60 * p} on={0.45 + p} w={0.9} /><Beetle x={110} y={-70} f={f} s={0.78} walk={0} r={-6 + 8 * p} pump={p} lid={0.9} look={-0.5} />
          {Array.from({ length: 9 }, (_, i) => { const u = (f * 0.04 + i / 9) % 1; return <circle key={i} cx={-200 + R(2, i) * 420} cy={-40 - 260 * u} r={9 + 8 * R(3, i)} fill="#fff" opacity={0.8 * (1 - u)} />; })}</g>
      </Toad>
      <Bang f={f % 16} at={2} x={360} y={1010} r={110} len={10} /><Steam f={f} x={430} y={560} n={5} r={30} h={260} dx={-60} /><Steam f={f + 8} x={650} y={560} n={5} r={30} h={260} dx={60} />
    </Cam>
  );
};
/** 6 the test: two kinds of toad in two tanks, a beetle lowered to each. */
const Lab: Scene = ({ f, n, label, cue }) => {
  const at = cue("two", 0.5), tank = (x: number, c: string, k: number) => {
    const a = k ? at + 5 : 2, u = out(f, a - 4, 16), g = f > a + 14;
    return (
      <g key={k}>
        <Box x={x - 225} y={700} w={450} h={470} r={24} c="#CDEFF5" k={12} o={1} /><rect x={x - 205} y={1070} width={410} height={88} fill="#C9A36B" />
        <Toad x={x} y={1150} f={f + k * 13} s={0.44} c={c} lx={0} ly={g ? 0 : -0.7} open={!g && u > 0.5 ? 0.6 : 0} bulge={g ? 0.12 : 0} />
        {!g ? <g><Line d={`M ${x} -300 L ${x} ${L(600, 800, u)}`} w={9} /><g transform={`translate(0 ${L(-200, 0, u)})`}><Beetle x={x} y={850} f={f} s={0.5} walk={0.4} /></g></g> : null}
        <path d={`M ${x - 190} 740 L ${x - 190} 980 M ${x - 160} 740 L ${x - 160} 860`} stroke="#fff" strokeWidth={14} strokeLinecap="round" opacity={0.8} /><Bang f={f} at={a + 13} x={x} y={960} r={90} />
      </g>
    );
  };
  return (
    <Cam x={540} y={860} z={L(0.98, 1.08, io(f, 0, n))} sy={830}>
      <Back id="beL" a="#E7F0F7" b="#B7CDE0" />{Array.from({ length: 10 }, (_, i) => <line key={i} x1={-200 + i * 170} x2={-200 + i * 170} y1={-400} y2={1170} stroke="#A3BDD4" strokeWidth={6} />)}
      <Box x={-400} y={1170} w={1900} h={70} c="#8A5A3C" k={11} /><rect x={-400} y={1240} width={1900} height={1200} fill="#6E4630" />
      {tank(290, "#A9814E", 0)}{tank(790, "#7FA65A", 1)}
      {label ? <g transform={`translate(540 400) rotate(${-4 + 5 * ring(f, cue("year", 0.1), 26)}) scale(${back(f, Math.max(0, cue("year", 0.08) - 3), 9)})`}><Box x={-250} y={-125} w={500} h={230} r={34} c="#FFD23F" k={12} /><Word t={label} x={0} y={56} s={170} /></g> : null}
    </Cam>
  );
};
/** 7 a hundred toads: 43 of them open wide, one wave after the other. */
const Grid: Scene = ({ f, n, label }) => {
  const order = Array.from({ length: 100 }, (_, i) => i).sort((a, b) => R(9, a) - R(9, b)), pos = new Map(order.map((v, i) => [v, i])), shown = Math.round(43 * out(f, 2, Math.min(26, n * 0.6)));
  return (
    <Cam x={540} y={780} z={L(1.0, 1.05, io(f, 0, n))} sy={780}>
      <Back id="beG" a="#1F2A55" b="#141A38" />
      {Array.from({ length: 100 }, (_, i) => {
        const on = (pos.get(i) as number) < shown, x = 112 + (i % 10) * 95, y = 480 + Math.floor(i / 10) * 78, j = on ? 5 * Math.sin(f * 0.9 + i) : 0;
        return (
          <g key={i} transform={`translate(${x} ${y + j}) scale(${on ? 1.06 : 0.92})`}>
            <Dot x={0} y={0} r={38} ry={30} c={on ? "#FFD23F" : "#55689A"} k={5} /><Dot x={-19} y={-27} r={13} c={on ? "#fff" : "#8795BF"} k={4} /><Dot x={19} y={-27} r={13} c={on ? "#fff" : "#8795BF"} k={4} /><circle cx={-19} cy={-27} r={5} fill={INK} /><circle cx={19} cy={-27} r={5} fill={INK} />
            {on ? <ellipse cx={0} cy={8} rx={17} ry={13} fill="#7A2436" stroke={INK} strokeWidth={4} /> : <path d="M -18 4 Q 0 14 18 4" fill="none" stroke={INK} strokeWidth={5} strokeLinecap="round" />}
          </g>
        );
      })}
      {label ? <Word t={label} x={540} y={370} s={230} c="#FFD23F" r={-3} k={back(f, 1, 10)} /> : null}
    </Cam>
  );
};
/** 8 out it comes: the mouth opens and the beetle flies at us. */
const OutShot: Scene = ({ f, n }) => {
  const at = Math.min(12, n * 0.3), u = A(f, at, Math.max(14, n - at - 4)), o = back(f, at - 4, 8), bx = L(540, 800, u), by = L(930, 700, u) - 300 * Math.sin(u * Math.PI * 0.8);
  return (
    <Cam x={540} y={840} z={L(1.0, 1.12, io(f, 0, n))} sy={820} shake={12 * ring(f, at, 14)} f={f}>
      <Night id="beN3" f={f} /><Grass y={1180} f={f} />
      <Toad x={470} y={1195} f={f} s={1.02} open={f < at - 4 ? 0 : Math.max(0.25, o)} bulge={L(0.24, 0, A(f, at - 4, 10))} lid={f > at ? 0.1 : 1} pupil={0.28} sq={f < at ? 0.08 * Math.sin(f * 1.4) : 0.1 * ring(f, at, 16)} />
      {u > 0 ? <g><Speed f={f} x={bx - 40} y={by} dx={-240} dy={170} n={7} spread={110} c="#EAF7B5" /><Beetle x={bx} y={by + 90} f={f} s={L(0.6, 1.5, u)} walk={1.4} r={u * 360} />
        {Array.from({ length: 12 }, (_, i) => { const a = R(1, i) * 6.28, d = 70 + 220 * u * R(2, i); return <circle key={i} cx={bx + Math.cos(a) * d - 60} cy={by + Math.sin(a) * d + 100 * u} r={9 + 13 * R(3, i)} fill="#DDF08A" stroke={INK} strokeWidth={5} />; })}</g> : null}
      <Bang f={f} at={at} x={480} y={880} r={240} len={10} c="#DDF08A" />
    </Cam>
  );
};
/** 9 alive: the beetles shake themselves dry and march off. */
const Alive: Scene = ({ f, n, cue }) => {
  const at = Math.min(cue("alive", 0.75), n - 12);
  return (
    <Cam x={540} y={930} z={L(1.02, 1.12, io(f, 0, n))} sy={800}>
      <Back id="beA" a="#8FD6F5" b="#D9F3C8" /><Rays x={540} y={760} c="#BDE9F7" f={f} o={0.8} /><Dot x={190} y={520} r={120} c="#FFD23F" k={10} /><P d="M -300 1180 Q 120 860 520 1060 Q 860 880 1400 1120 L 1400 1400 L -300 1400 Z" c="#A5D989" w={8} />
      {[[110, 250], [420, 330], [700, 230], [980, 320]].map(([x, h], i) => { const b = 12 * Math.sin(f * 0.1 + i); return <g key={i}><Tube d={`M ${x} 1150 Q ${x} ${1150 - h * 0.5} ${x + b} ${1150 - h}`} c="#4E9A3C" w={16} />{[0, 1, 2, 3, 4].map((k) => <Dot key={k} x={x + b + 46 * Math.cos(k * 1.257 + f * 0.02)} y={1150 - h + 46 * Math.sin(k * 1.257 + f * 0.02)} r={34} c={["#FF7FA5", "#FFFFFF", "#B98AF0", "#FF9F45"][i]} k={7} />)}<Dot x={x + b} y={1150 - h} r={28} c="#FFD23F" k={7} /></g>; })}
      <Grass y={1140} f={f} c="#74B84C" />
      {[0, 1, 2].map((i) => { const x = L(420 - i * 430, 1010 - i * 430, A(f, 0, n)), j = 60 * Math.abs(Math.sin(Math.max(0, f - at) * 0.35 + i * 0.6)) * (f > at ? 1 : 0); return (
        <g key={i}><Beetle x={x} y={1150 - j} f={f + i * 5} s={1.5 - i * 0.06} />
          {Array.from({ length: 7 }, (_, k) => { const u = ((f * 0.07 + k / 7 + i * 0.3) % 1), a = -0.3 - k * 0.42; return <circle key={k} cx={x - 40 + Math.cos(a) * (120 + 170 * u)} cy={990 - j + Math.sin(a) * (60 + 150 * u)} r={10 * (1 - u) + 4} fill="#DDF08A" stroke={INK} strokeWidth={4} opacity={(1 - u) * L(1, 0.3, A(f, 10, 30))} />; })}</g>); })}
    </Cam>
  );
};
/** 10 no spray left: only a puff. The toad keeps its lunch. */
const Empty: Scene = ({ f, n, cue }) => {
  const at = Math.min(cue("stayed", 0.7), n - 14), puff = f % 22;
  return (
    <Cam x={L(560, 480, io(f, at - 8, 14))} y={L(880, 850, io(f, at - 8, 14))} z={L(1.0, 1.14, io(f, at - 8, 14))} sy={810}>
      <Night id="beN4" f={f} /><Grass y={1180} f={f} />
      <Toad x={480} y={1195} f={f} s={1.06} bulge={0.16} c="#8DB255" lid={f > at ? 0.15 : 0.7} smile={1.5} lx={0} ly={0.3}>
        <clipPath id="beEC"><ellipse cx={0} cy={-150} rx={280} ry={170} /></clipPath>
        <ellipse cx={0} cy={-150} rx={280} ry={170} fill="#FFB7A8" stroke={INK} strokeWidth={11} />
        <g clipPath="url(#beEC)"><path d={`M -330 -62 q 60 -22 120 0 t 120 0 t 120 0 t 120 0 t 120 0 L 330 60 L -330 60 Z`} fill="#CFE07A" stroke={INK} strokeWidth={7} />
          <Beetle x={60} y={-58} f={f} s={0.82} walk={0} lid={0.45} look={-0.4} /><Puff f={puff} at={1} x={-110} y={-130} r={36} n={5} len={19} up={30} /></g>
      </Toad>
      {f > at ? <g><P d={`M ${420 + 120 * Math.sin((f - at) * 0.3)} 800 q 50 -70 110 -8 q 10 54 -52 60 q -50 0 -58 -52 Z`} c="#FF8FA3" w={9} /></g> : null}
    </Cam>
  );
};
/** 11 closing: the next time the beetle walks by, the toad keeps its mouth shut. */
const Truce: Scene = ({ f, n }) => {
  const bx = L(1120, 560, A(f, 0, 70)), no = Math.sin(f * 0.5) * A(f, 10, 8);
  return (
    <Cam x={540} y={880} z={L(1.02, 1.1, io(f, 0, Math.min(n, 110)))} sy={800}>
      <Night id="beN5" f={f} /><Grass y={1170} f={f} />
      <Toad x={360 + 10 * no} y={1180} f={f} s={0.98} r={2.5 * no} lx={f < 8 ? 0.8 : no * 0.8} ly={0.3} pupil={0.34} smile={-0.6}>
        {[-1, 1].map((k) => <g key={k}><Tube d={`M ${k * 250} -170 Q ${k * 330} -300 ${k * 120} -350`} c="#8DB255" w={58} /><Dot x={k * 105} y={-352} r={52} c="#8DB255" k={10} /></g>)}
      </Toad>
      <Beetle x={bx + 200} y={1200} f={f} s={0.9} flip walk={f < 70 ? 1 : 0.15} look={0.8} />
    </Cam>
  );
};

export const BEETLE: Record<string, React.FC<SP>> = {
  "be.gulp": Gulp, "be.hero": Hero, "be.mix": Mix, "be.spray": Spray, "be.belly": Belly, "be.lab": Lab, "be.grid": Grid, "be.out": OutShot, "be.alive": Alive, "be.empty": Empty, "be.truce": Truce,
};
