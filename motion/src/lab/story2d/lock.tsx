// story2d/lock.tsx: scenes for "How does a lock know your key?" (2026-12-14): a pin lock cut open, as described in Linus Yale
// Jr's patent US 48,475 (27 June 1865): two-part tumblers with springs; the cylinder turns only when every split is in line.
import React from "react";
import { A, Bang, Bg as Back, Box, Cam, Dot, Eye, INK, L, Line, P, Puff, R, Rays, SP, Scene, Word, back, io, out, ring, shade } from "./kit";

const PX = [330, 450, 570, 690, 810], TOP = 800, REST = 968;                      // pin columns, the shear line, where a pin rests without a key
const CUT = [892, 935, 868, 948, 905];                                            // the right key's height under each pin
const BAD = [892, 935, 832, 948, 905];                                            // the wrong key: the third bump is too high
/** Height of the key's top edge at lock position x when the key is pushed in by `k` (0 out, 1 home). */
const keyTop = (x: number, k: number, cut: number[]): number => {
  const u = x + (1 - k) * 900;                                                     // position on the key blade
  if (u > 930) return REST;
  if (u > 860) return L(cut[4], 985, (u - 860) / 70);
  if (u < 260) return 846;
  for (let i = 0; i < 5; i++) {
    if (Math.abs(u - PX[i]) < 17) return cut[i];
    const nx = PX[i + 1] ?? 920, peak = Math.min(cut[i], cut[i + 1] ?? cut[i]) - 34;
    if (u > PX[i] && u < nx) { const m = (PX[i] + nx) / 2; return u < m ? L(cut[i], peak, (u - PX[i] - 17) / (m - PX[i] - 17)) : L(peak, cut[i + 1] ?? cut[i], (u - m) / (nx - 17 - m)); }
  }
  return L(846, cut[0], (u - 260) / (PX[0] - 17 - 260));
};
const KeySide: React.FC<{ k: number; cut: number[]; c?: string; dy?: number }> = ({ k, cut, c = "#FFD23F", dy = 0 }) => {
  const ox = -(1 - k) * 900, pts: string[] = [];
  for (let u = 180; u <= 930; u += 8) pts.push(`${u + ox} ${keyTop(u + ox, k, cut).toFixed(1)}`);
  return (
    <g transform={`translate(0 ${dy})`}>
      <P d={`M ${pts.join(" L ")} L ${930 + ox} 996 L ${180 + ox} 996 Z`} c={c} w={10} />
      <path d={`M ${190 + ox} 972 L ${890 + ox} 972`} stroke={shade(c, 0.75)} strokeWidth={10} strokeLinecap="round" />
      <P d={`M ${190 + ox} 800 Q ${150 + ox} 780 ${120 + ox} 800 Q ${-30 + ox} 690 ${-150 + ox} 800 Q ${-240 + ox} 910 ${-150 + ox} 1030 Q ${-30 + ox} 1140 ${120 + ox} 1030 Q ${150 + ox} 1050 ${190 + ox} 1030 Z`} c={c} w={12} /><Dot x={-70 + ox} y={915} r={46} c="#2C4A6E" k={10} />
    </g>
  );
};
type LP = { f: number; k?: number; cut?: number[]; jolt?: number; line?: number; gap?: number; spring?: number; bad?: number; keyC?: string; noKey?: boolean };
/** The lock cut open from the side. line = how far the glowing split line has run, gap = splits pulled apart to show them. */
const LockCut: React.FC<LP> = ({ f, k = 0, cut = CUT, jolt = 0, line = 0, gap = 0, spring = 0, bad = -1, keyC, noKey }) => (
  <g>
    <Box x={170} y={420} w={800} h={700} r={46} c="#4E6E9E" k={14} /><Box x={200} y={448} w={740} h={644} r={30} c="#5F84B8" k={0} />
    {/* the cylinder that wants to turn */}
    <g transform={`translate(0 ${jolt})`}><Box x={150} y={TOP} w={840} h={214} r={20} c="#F2B84B" k={12} /><rect x={170} y={TOP + 14} width={800} height={26} rx={10} fill="#FFD98A" /><rect x={156} y={860} width={828} height={140} fill="#7A4E1E" /></g>
    {!noKey ? <KeySide k={k} cut={cut} c={keyC} dy={jolt} /> : null}
    {PX.map((x, i) => {
      const len = CUT[i] - TOP, b = noKey ? REST : Math.min(REST, keyTop(x, k, cut)), top = b - len, g = gap * 34, dTop = top - g - 92, bounce = spring * 16 * Math.sin(f * 0.9 + i);
      const s0 = 500, s1 = dTop + bounce, red = i === bad, cross = top < TOP - 4 || top > TOP + 4;
      let z = `M ${x} ${s0}`; for (let q = 1; q <= 9; q++) z += ` L ${x + (q % 2 ? 26 : -26)} ${s0 + ((s1 - s0) * q) / 10}`; z += ` L ${x} ${s1}`;
      return (
        <g key={i}>
          <rect x={x - 37} y={488} width={74} height={TOP - 488} fill="#22365A" stroke={INK} strokeWidth={8} /><rect x={x - 37} y={TOP} width={74} height={62} fill="#5A3712" />
          <Line d={z} w={17} /><Line d={z} w={8} c="#E9EEF5" />
          <g transform={`translate(${jolt ? (top > TOP ? jolt * 0.5 : 0) : 0} 0)`}>
            <Box x={x - 31} y={dTop + bounce} w={62} h={92 - bounce * 0.4} r={10} c={red ? "#FF4D4D" : "#58C4F6"} k={9} /><rect x={x - 20} y={dTop + bounce + 12} width={11} height={62} rx={5} fill="#fff" opacity={0.6} />
            <P d={`M ${x - 31} ${top} L ${x + 31} ${top} L ${x + 31} ${b - 24} L ${x + 8} ${b - 3} L ${x - 8} ${b - 3} L ${x - 31} ${b - 24} Z`} c={red ? "#FF4D4D" : "#FF8A3C"} w={9} /><rect x={x - 20} y={top + 10} width={11} height={Math.max(6, len - 46)} rx={5} fill="#fff" opacity={0.6} />
            {gap > 0.1 ? <path d={`M ${x - 56} ${top - g / 2} L ${x + 56} ${top - g / 2}`} stroke="#fff" strokeWidth={8} strokeDasharray="14 10" opacity={gap} /> : null}
            {line === 0 && cross && jolt ? <circle cx={x} cy={TOP} r={46 + 6 * Math.sin(f * 0.8)} fill="none" stroke="#FF4D4D" strokeWidth={10} /> : null}
          </g>
        </g>
      );
    })}
    {line > 0 ? <g><path d={`M 170 ${TOP} L ${L(170, 970, line)} ${TOP}`} stroke="#B8FF5E" strokeWidth={22} opacity={0.55} strokeLinecap="round" /><path d={`M 170 ${TOP} L ${L(170, 970, line)} ${TOP}`} stroke="#F4FFE0" strokeWidth={9} strokeLinecap="round" /></g> : null}
  </g>
);

const Door: React.FC<{ c?: string }> = ({ c = "#C8553D" }) => (
  <g><rect x={-900} y={-900} width={3000} height={3800} fill={c} />
    {[-460, 0, 1].map((k, i) => <g key={i}><rect x={i === 0 ? -380 : 640} y={i === 2 ? 1330 : -240} width={i === 0 ? 480 : 620} height={i === 2 ? 900 : 620} rx={20} fill={shade(c, 0.86)} stroke={INK} strokeWidth={10} /></g>)}
    {Array.from({ length: 12 }, (_, i) => <path key={i} d={`M ${-260 + i * 140} -300 q 24 500 0 1000 t 0 1200`} fill="none" stroke={shade(c, 0.9)} strokeWidth={7} opacity={0.7} />)}</g>
);
const KeyFlat: React.FC<{ x: number; y: number; s?: number; r?: number; c?: string }> = ({ x, y, s = 1, r = 0, c = "#FFD23F" }) => (
  <g transform={`translate(${x} ${y}) rotate(${r}) scale(${s})`}>
    <P d="M 60 -34 L 330 -34 L 372 0 L 340 34 L 300 34 L 284 12 L 262 34 L 236 34 L 218 8 L 196 34 L 168 34 L 150 16 L 132 34 L 60 34 Z" c={c} w={10} /><Dot x={-30} y={0} r={110} c={c} k={12} /><Dot x={-66} y={0} r={30} c="#5B2A1E" k={9} /><path d="M 80 -14 L 320 -14" stroke="#fff" strokeWidth={8} opacity={0.6} strokeLinecap="round" />
  </g>
);
/** 1 the lock peeks out of its own keyhole at the key that swings up. */
const Peek: Scene = ({ f, n }) => {
  const kx = L(-60, 120, back(f, -6, 20)), blink = f % 46 > 41 ? 0.05 : 1, w = 8 * Math.sin(f * 0.22), near = io(f, n * 0.55, n * 0.35);
  return (
    <Cam x={L(560, 600, near)} y={900} z={L(0.98, 1.2, io(f, 0, n))} sy={840}>
      <Door />
      <Dot x={690} y={900} r={252} c="#8C5A1E" k={14} /><Dot x={690} y={890} r={236} c="#F2B84B" k={12} /><circle cx={690} cy={890} r={186} fill="#FFD67A" stroke={INK} strokeWidth={9} />
      {[0, 1, 2, 3].map((i) => <Dot key={i} x={690 + 212 * Math.cos(i * 1.571 + 0.785)} y={890 + 212 * Math.sin(i * 1.571 + 0.785)} r={15} c="#A86F22" k={6} />)}
      <P d="M 690 760 Q 806 766 800 872 Q 794 930 748 950 L 776 1050 L 604 1050 L 632 950 Q 586 930 580 872 Q 574 766 690 760 Z" c="#2B1A12" w={12} />
      <Eye x={690} y={866} r={78} lx={L(-0.9, -0.75, near) + 0.12 * Math.sin(f * 0.5)} ly={0.1 + 0.2 * Math.sin(f * 0.2)} open={blink} pupil={L(0.42, 0.62, near)} lid="#2B1A12" />
      <KeyFlat x={kx + 60 * near} y={900 + w} s={0.95} r={w} />
      {[0, 1, 2].map((i) => <path key={i} d={`M ${400 - i * 4} ${660 - i * 46} q 40 -22 80 0`} fill="none" stroke="#FFF3DC" strokeWidth={10} strokeLinecap="round" opacity={0.4 + 0.6 * Math.max(0, Math.sin(f * 0.4 - i))} />)}
    </Cam>
  );
};
/** 2 the lock opens up: split pins under springs. */
const Pins: Scene = ({ f, n, cue }) => {
  const sp = cue("split", 0.35), sg = cue("springs", 0.75), gap = io(f, sp - 5, 9) * (1 - io(f, sg - 8, 8)), o = out(f, 0, 12);
  return (
    <Cam x={540} y={L(800, 740, io(f, sg - 12, 16))} z={L(1.0, 1.16, io(f, 0, n))} sy={790}>
      <Back id="lkA" a="#1D3557" b="#12233D" /><Rays x={540} y={780} c="#274A78" f={f} o={0.6} />
      <LockCut f={f} noKey gap={gap} spring={A(f, sg - 4, 4) * Math.max(0, 1 - (f - sg) / 40)} />
      <g transform={`translate(${o * 1300} 0)`} opacity={1 - o * 0.2}><Box x={150} y={400} w={840} h={740} r={46} c="#F2B84B" k={14} /><P d="M 570 640 Q 680 646 674 752 Q 668 810 622 830 L 650 930 L 478 930 L 506 830 Q 460 810 454 752 Q 448 646 570 640 Z" c="#2B1A12" w={12} /></g>
      {PX.map((x, i) => <Bang key={i} f={f} at={sg + i * 3} x={x} y={520} r={64} len={9} />)}
    </Cam>
  );
};
/** 3 no key: the cylinder strains, the upper pins hold it. */
const Jam: Scene = ({ f, n }) => {
  const j = 9 * Math.sin(f * 1.5) * Math.abs(Math.sin(f * 0.22 + 0.5));
  return (
    <Cam x={L(500, 620, io(f, 0, n))} y={820} z={L(1.35, 1.6, io(f, 0, n))} sy={790} shake={3} f={f}>
      <Back id="lkB" a="#5A1F33" b="#2E0F1D" />
      <LockCut f={f} noKey jolt={j || 0.01} />
      {[0, 1].map((i) => <path key={i} d={i ? "M 880 1050 q 60 40 0 80" : "M 250 1050 q -60 40 0 80"} fill="none" stroke="#FFD23F" strokeWidth={14} strokeLinecap="round" opacity={Math.abs(Math.sin(f * 0.5))} />)}
    </Cam>
  );
};
/** 4 the key slides in; every bump lifts its pin. */
const Lift: Scene = ({ f, n }) => {
  const k = L(0.28, 1, io(f, -4, n * 0.82));
  return (
    <Cam x={L(430, 560, io(f, 0, n))} y={850} z={L(1.1, 1.26, io(f, 0, n))} sy={800}>
      <Back id="lkC" a="#14746F" b="#0B4A47" /><Rays x={200} y={900} c="#1B8A84" f={f} o={0.5} />
      <LockCut f={f} k={k} />
    </Cam>
  );
};
/** 5 every split on one line. */
const LineUp: Scene = ({ f, n }) => {
  const u = io(f, 4, n * 0.55);
  return (
    <Cam x={560} y={810} z={L(1.24, 1.42, io(f, 0, n))} sy={790}>
      <Back id="lkD" a="#1F5D3A" b="#0E3521" /><Rays x={560} y={800} c="#2F7D50" f={f} o={0.7} />
      <LockCut f={f} k={1} line={Math.max(0.02, u)} />
      {PX.map((x, i) => <Bang key={i} f={f} at={4 + Math.round(n * 0.55 * (0.24 + i * 0.13))} x={x} y={TOP} r={74} len={10} c="#B8FF5E" />)}
    </Cam>
  );
};
/** 6 the key turns and the bolt slides back. */
const Turn: Scene = ({ f, n }) => {
  const u = io(f, 2, n * 0.55), b = io(f, 5, n * 0.6);
  return (
    <Cam x={620} y={880} z={L(1.0, 1.1, io(f, 0, n))} sy={800} shake={6 * ring(f, Math.round(n * 0.65), 12)} f={f}>
      <rect x={-900} y={-900} width={3400} height={3800} fill="#E9D8B4" /><rect x={860} y={-900} width={1500} height={3800} fill="#8A5A3C" stroke={INK} strokeWidth={14} />
      <rect x={-900} y={-900} width={1700} height={3800} fill="#C8553D" stroke={INK} strokeWidth={14} /><Box x={920} y={760} w={240} h={230} r={16} c="#3B2417" k={12} />
      <Box x={L(700, 480, b)} y={800} w={330} h={150} r={18} c="#C9D3DE" k={12} /><rect x={L(720, 500, b)} y={820} width={270} height={22} rx={10} fill="#fff" opacity={0.8} />
      <rect x={470} y={560} width={320} height={640} rx={26} fill="#C8553D" stroke="none" /><Box x={250} y={560} w={470} h={640} r={44} c="#F2B84B" k={14} />
      <g transform={`rotate(${90 * u} 485 880)`}><Dot x={485} y={880} r={150} c="#FFD67A" k={12} /><Box x={462} y={760} w={46} h={240} r={16} c="#2B1A12" k={0} /><Box x={450} y={640} w={70} h={480} r={34} c="#FFD23F" k={12} /><Box x={395} y={600} w={180} h={150} r={60} c="#FFD23F" k={12} /><Dot x={485} y={665} r={24} c="#C8553D" k={9} /></g>
      <path d={`M 300 ${700 - 30 * u} A 250 250 0 0 1 ${L(330, 700, u)} ${L(660, 720, u)}`} fill="none" stroke="#fff" strokeWidth={14} strokeLinecap="round" opacity={0.9 * (1 - A(f, n * 0.7, 8))} /><Bang f={f} at={Math.round(n * 0.6)} x={880} y={875} r={130} />
    </Cam>
  );
};
/** 7 the wrong key: one pin stands too high, nothing moves. */
const Wrong: Scene = ({ f, n, cue }) => {
  const at = cue("pin", 0.45), st = cue("Stuck", 0.8), k = L(0.55, 1, io(f, -4, Math.max(14, at * 0.8))), j = f > at ? 10 * Math.sin(f * 1.7) * (f > st ? 1 : 0.45) : 0, z = io(f, at - 6, 14);
  return (
    <Cam x={L(540, PX[2], z)} y={L(840, 830, z)} z={L(1.1, 1.62, z) - 0.35 * io(f, st - 6, 10)} sy={790} shake={f > st ? 5 : 0} f={f}>
      <Back id="lkE" a="#7B1E3A" b="#3D0E1E" />
      <LockCut f={f} k={k} cut={BAD} jolt={j} bad={f > at - 4 ? 2 : -1} keyC="#C9B6E8" />
      {f > st ? [0, 1, 2].map((i) => <Puff key={i} f={f} at={st + i * 8} x={160 + i * 60} y={760 + i * 70} r={60} len={18} seed={i + 2} />) : null}
      <Bang f={f} at={st} x={PX[2]} y={TOP} r={170} c="#FF4D4D" />
    </Cam>
  );
};
/** 8 the 1865 patent sheet unrolls and the lock draws itself. */
const Patent: Scene = ({ f, n, label, cue }) => {
  const u = out(f, -4, 16), dr = L(0.16, 1, io(f, -6, n * 0.7)), len = 2600, pen = { fill: "none", stroke: "#3B2A1C", strokeWidth: 9, strokeLinecap: "round" as const, strokeLinejoin: "round" as const, strokeDasharray: len, strokeDashoffset: len * (1 - dr) };
  const y1 = L(620, 1200, u);
  return (
    <Cam x={540} y={800} z={L(1.0, 1.08, io(f, 0, n))} r={L(-2, 1, io(f, 0, n))} sy={800}>
      <rect x={-900} y={-900} width={3000} height={3800} fill="#6B4226" />{Array.from({ length: 9 }, (_, i) => <rect key={i} x={-900} y={-300 + i * 260} width={3000} height={9} fill="#54321B" />)}
      <rect x={172} y={330} width={760} height={y1 - 300} fill={INK} opacity={0.3} /><Box x={150} y={300} w={760} h={y1 - 300} r={8} c="#F4E4BF" k={10} />
      <clipPath id="lkP"><rect x={155} y={305} width={750} height={y1 - 310} /></clipPath>
      <g clipPath="url(#lkP)">
        <path d="M 260 620 L 800 620 L 800 1060 L 260 1060 Z M 260 850 L 800 850 M 260 980 L 800 980" {...pen} />
        {[0, 1, 2, 3].map((i) => <path key={i} d={`M ${330 + i * 120} 850 l 0 ${40 + 22 * ((i * 7) % 4)} l 44 0 l 0 ${-40 - 22 * ((i * 7) % 4)} z M ${330 + i * 120} 850 l 0 -70 l 44 0 l 0 70 M ${352 + i * 120} 780 l 20 -18 l -40 -18 l 40 -18 l -40 -18 l 20 -18`} {...pen} />)}
        {[560, 1110].map((y) => [0, 1, 2].map((i) => <rect key={`${y}${i}`} x={300 + i * 30} y={y + 22 * i} width={(440 - i * 60) * A(f, 6 + i * 4, 14)} height={7} fill="#8A6A48" />))}
      </g>
      <Box x={130} y={y1 - 36} w={800} h={72} r={36} c="#E6CF9C" k={10} /><Box x={130} y={268} w={800} h={64} r={32} c="#E6CF9C" k={10} />
      {label ? <g transform={`translate(540 480) rotate(${-5 + 6 * ring(f, cue("year", 0.7), 24)}) scale(${back(f, cue("year", 0.7) - 3, 9)})`}><Box x={-260} y={-130} w={520} h={240} r={34} c="#FFD23F" k={12} /><Word t={label} x={0} y={60} s={185} /></g> : null}
    </Cam>
  );
};
/** 9 closing: the door swings open, the key dangles in the lock. */
const Home: Scene = ({ f, n }) => {
  const u = out(f, -2, 26), w = L(1000, 330, u), sw = 14 * Math.sin(f * 0.22) * Math.max(0.25, 1 - f / 90);
  return (
    <Cam x={540} y={820} z={L(1.0, 1.08, io(f, 0, Math.min(n, 110)))} sy={800}>
      <rect x={-900} y={-900} width={3000} height={3800} fill="#34506E" /><Box x={90} y={140} w={900} h={1500} r={10} c="#FFF1C4" k={16} /><Rays x={620} y={760} c="#FFE08A" f={f} o={0.8} />
      <rect x={-900} y={-900} width={982} height={3800} fill="#34506E" /><rect x={998} y={-900} width={1100} height={3800} fill="#34506E" /><rect x={-900} y={-900} width={3000} height={1032} fill="#34506E" />
      <Dot x={700} y={560} r={90} c="#FFD23F" k={10} /><P d="M 440 1240 L 960 1240 L 960 1330 L 440 1330 Z" c="#B5653A" w={9} />{[0, 1, 2].map((i) => <g key={i}><Dot x={560 + i * 130} y={1120 + 10 * Math.sin(f * 0.1 + i)} r={72} c={["#58B368", "#6CC47C", "#4AA05B"][i]} k={9} /></g>)}<P d="M 620 1180 L 780 1180 L 750 1290 L 650 1290 Z" c="#F2B84B" w={9} />
      <P d={`M 90 140 L ${90 + w} ${140 - 60 * u} L ${90 + w} ${1640 + 90 * u} L 90 1640 Z`} c="#C8553D" w={14} /><P d={`M ${90 + w * 0.2} 260 L ${90 + w * 0.8} ${260 - 30 * u} L ${90 + w * 0.8} 640 L ${90 + w * 0.2} 660 Z`} c="#A94432" w={9} />
      <g transform={`translate(${90 + w * 0.82} 900)`}><Dot x={0} y={0} r={52} c="#F2B84B" k={10} /><g transform={`rotate(${90 + sw})`}><KeyFlat x={96} y={0} s={0.55} r={180} /></g></g>
      {Array.from({ length: 12 }, (_, i) => { const k = (f * 0.015 + R(1, i)) % 1; return <circle key={i} cx={480 + 480 * R(2, i)} cy={1200 - 900 * k} r={6 + 6 * R(3, i)} fill="#fff" opacity={0.8 * Math.sin(k * Math.PI)} />; })}
    </Cam>
  );
};

export const LOCK: Record<string, React.FC<SP>> = { "lk.peek": Peek, "lk.pins": Pins, "lk.jam": Jam, "lk.lift": Lift, "lk.line": LineUp, "lk.turn": Turn, "lk.wrong": Wrong, "lk.patent": Patent, "lk.home": Home };
