// toon/rigs.tsx: the cast as code-drawn SVG rigs. Origin = feet centre on the ground, +x = forward
// (the composition mirrors for facing). Parts: body, eyes/brows/mouth (face.tsx), arms/claws/wings, legs.
// Pose (idle, walk, run, jump, fall, push, pull, hold, point, sneak, sit, celebrate, fly, lie) sets limb angles;
// phase drives walk/flap cycles. Pure function of props: same input, same drawing, every episode.
import React from "react";
import { Eyes, Expr, Mouth } from "./face";

export type RigProps = {
  col: Record<string, string>; pose: string; expr: Expr; ph: number; blink: boolean;
  look: [number, number]; frame: number; ink: string; h: number; carry?: boolean;
};

const D = Math.PI / 180;
const OL = 7; // outline width

/** arm/limb angles in degrees (0 = forward, 90 = up, -90 = down, 180 = back) for each pose */
export const poseArms = (pose: string, ph: number, f: number) => {
  const s = Math.sin(ph);
  switch (pose) {
    case "walk": return { fa: -68 + 24 * s, ba: -72 - 24 * s, open: 0.2, crouch: 0 };
    case "run": return { fa: -35 + 50 * s, ba: -145 - 40 * s, open: 0.1, crouch: 4 };
    case "jump": return { fa: 72, ba: 105, open: 0.8, crouch: 0 };
    case "fall": return { fa: 60 + 45 * Math.sin(f * 0.9), ba: 120 + 40 * Math.sin(f * 0.8 + 1), open: 0.9, crouch: 0 };
    case "push": return { fa: 0, ba: 10, open: 0.15, crouch: 4 };
    case "pull": return { fa: -12, ba: -4, open: 0.1, crouch: 6 };
    case "hold": return { fa: 82, ba: 96, open: 0.35, crouch: 0 };
    case "point": return { fa: 22, ba: -78, open: 0.95, crouch: 0 };
    case "sneak": return { fa: 42, ba: 58, open: 0.3, crouch: 16 };
    case "sit": return { fa: -40, ba: -55, open: 0.2, crouch: 24 };
    case "celebrate": return { fa: 118 + 16 * Math.sin(f * 0.55), ba: 72 + 16 * Math.sin(f * 0.55 + 1.4), open: 0.5 + 0.5 * Math.sin(f * 0.7), crouch: 0 };
    case "lie": return { fa: 40, ba: 60, open: 0.6, crouch: 0 };
    case "fly": return { fa: 30 + 55 * s, ba: 40 + 55 * s, open: 0.4, crouch: 0 };
    default: return { fa: -66 + 3 * Math.sin(f * 0.08), ba: -76 + 3 * Math.sin(f * 0.08 + 1), open: 0.15, crouch: 0 };
  }
};

const end = (x: number, y: number, a: number, L: number): [number, number] => [x + Math.cos(a * D) * L, y - Math.sin(a * D) * L];

/** a bendy limb drawn as an outlined stroke; returns the hand point */
const Limb: React.FC<{ x: number; y: number; a: number; L: number; bend?: number; w: number; color: string; ink: string }> = ({
  x, y, a, L, bend = 0.25, w, color, ink,
}) => {
  const [hx, hy] = end(x, y, a, L);
  const mx = (x + hx) / 2, my = (y + hy) / 2;
  const px = -(hy - y) / L, py = (hx - x) / L;
  const d = `M ${x} ${y} Q ${mx + px * bend * L} ${my + py * bend * L} ${hx} ${hy}`;
  return (
    <g>
      <path d={d} fill="none" stroke={ink} strokeWidth={w + OL * 2} strokeLinecap="round" />
      <path d={d} fill="none" stroke={color} strokeWidth={w} strokeLinecap="round" />
    </g>
  );
};

/** pincer at (x, y) pointing along angle a; open 0..1 */
const Pincer: React.FC<{ x: number; y: number; a: number; s: number; open: number; col: string; dark: string; ink: string }> = ({
  x, y, a, s, open, col, dark, ink,
}) => (
  <g transform={`translate(${x},${y}) rotate(${-a}) scale(${s})`}>
    <g transform={`rotate(${open * 16})`}>
      <path d="M -6 4 C 8 30 56 30 66 6 C 50 12 24 12 10 2 Z" fill={dark} stroke={ink} strokeWidth={OL / s} strokeLinejoin="round" />
    </g>
    <g transform={`rotate(${-open * 34})`}>
      <path d="M -8 6 C -4 -40 60 -44 74 -4 C 52 -12 30 -8 12 6 Z" fill={col} stroke={ink} strokeWidth={OL / s} strokeLinejoin="round" />
      <path d="M 18 -14 Q 40 -26 58 -14" fill="none" stroke="#FFFFFF" strokeOpacity={0.45} strokeWidth={5 / s} strokeLinecap="round" />
    </g>
    <circle cx={0} cy={4} r={20} fill={col} stroke={ink} strokeWidth={OL / s} />
  </g>
);

// ------------------------------------------------------------------ Crab (hermit crab shopkeeper)
export const Crab: React.FC<RigProps> = ({ col, pose, expr, ph, blink, look, frame, ink }) => {
  const ar = poseArms(pose, ph, frame);
  const by = -82 + ar.crouch;
  const moving = pose === "walk" || pose === "run" || pose === "sneak";
  const legs = [-58, -26, 42, 70].map((lx, i) => {
    const lift = moving ? Math.max(0, Math.sin(ph * 1.3 + i * 1.9)) * 18 : pose === "jump" ? 14 : 0;
    const sw = moving ? 10 * Math.sin(ph * 1.3 + i * 1.9) : 0;
    const out = i < 2 ? -1 : 1;
    const d = `M ${lx} ${by + 30} Q ${lx + out * 34} ${by + 6 - lift} ${lx + out * 30 + sw} ${pose === "sit" ? -8 : -lift}`;
    return (
      <g key={i}>
        <path d={d} fill="none" stroke={ink} strokeWidth={13 + OL * 2} strokeLinecap="round" />
        <path d={d} fill="none" stroke={i % 2 ? col.body : col.body_dark} strokeWidth={13} strokeLinecap="round" />
      </g>
    );
  });
  const sway = Math.sin(frame * 0.09) * 4;
  const stalks: [number, number, number, number][] = [
    [22, by - 44, 4 + sway, by - 132], [58, by - 44, 66 + sway, by - 126],
  ];
  const shellC: [number, number, number][] = [[-120, by - 126, 26], [-94, by - 96, 48], [-40, by - 38, 90]];
  const back = end(4, by + 16, ar.ba, 44);
  const front = end(98, by + 24, ar.fa, 62);
  return (
    <g>
      {/* back claw */}
      <Limb x={4} y={by + 16} a={ar.ba} L={44} w={14} color={col.body_dark} ink={ink} />
      <Pincer x={back[0]} y={back[1]} a={ar.ba} s={0.62} open={ar.open} col={col.body_dark} dark={col.body_dark} ink={ink} />
      {legs}
      {/* shell: outline pass then fill pass so the whorls merge */}
      {shellC.map(([x, y, r], i) => <circle key={`o${i}`} cx={x} cy={y} r={r + OL} fill={ink} />)}
      {shellC.map(([x, y, r], i) => <circle key={`f${i}`} cx={x} cy={y} r={r} fill={i === 2 ? col.shell : col.shell_dark} />)}
      <path d={`M ${-40} ${by - 38} m -62 0 a 62 62 0 1 1 124 0 a 48 48 0 1 1 -96 0 a 34 34 0 1 1 68 0 a 20 20 0 1 1 -40 0`}
        fill="none" stroke={col.shell_line} strokeWidth={8} strokeLinecap="round" opacity={0.85} />
      <path d={`M -112 ${by - 60} Q -96 ${by - 120} -40 ${by - 128}`} fill="none" stroke="#FFFFFF" strokeOpacity={0.35} strokeWidth={10} strokeLinecap="round" />
      {/* body */}
      <ellipse cx={36} cy={by} rx={70} ry={58} fill={col.body} stroke={ink} strokeWidth={OL} />
      <path d={`M -10 ${by + 30} Q 36 ${by + 62} 92 ${by + 26}`} fill="none" stroke={col.body_dark} strokeWidth={10} strokeLinecap="round" opacity={0.7} />
      {/* eye stalks */}
      {stalks.map(([x0, y0, x1, y1], i) => (
        <g key={i}>
          <path d={`M ${x0} ${y0} L ${x1} ${y1}`} stroke={ink} strokeWidth={14 + OL * 2} strokeLinecap="round" />
          <path d={`M ${x0} ${y0} L ${x1} ${y1}`} stroke={col.body} strokeWidth={14} strokeLinecap="round" />
        </g>
      ))}
      {/* visor */}
      <path d={`M -2 ${by - 40} Q 40 ${by - 74} 84 ${by - 44} L 132 ${by - 36} Q 120 ${by - 22} 84 ${by - 26} Q 40 ${by - 34} -2 ${by - 30} Z`}
        fill={col.visor} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
      <Eyes expr={expr} eyes={[[stalks[0][2], stalks[0][3]], [stalks[1][2], stalks[1][3]]]} r={24} look={look} blink={blink}
        ink={ink} lid={col.body} frame={frame} />
      <Mouth expr={expr} x={84} y={by + 6} w={30} ink={ink} frame={frame} />
      {/* big front claw */}
      <Limb x={98} y={by + 24} a={ar.fa} L={62} w={18} color={col.body} ink={ink} />
      <Pincer x={front[0]} y={front[1]} a={ar.fa} s={1} open={ar.open} col={col.body} dark={col.body_dark} ink={ink} />
    </g>
  );
};

// ------------------------------------------------------------------ Gull (the thief)
const wingAngle = (pose: string, ph: number, f: number): number => {
  switch (pose) {
    case "fly": return 25 + 55 * Math.sin(ph);
    case "hold": return 125;
    case "point": return 165;
    case "celebrate": return 100 + 25 * Math.sin(f * 0.5);
    case "jump": return 70;
    case "fall": return 90 + 45 * Math.sin(f * 0.9);
    case "push": return 172;
    case "pull": return 160;
    case "sneak": return 24;
    case "run": return 30 + 25 * Math.sin(ph);
    case "lie": return 60;
    default: return 4 * Math.sin(f * 0.07);
  }
};

const Wing: React.FC<{ x: number; y: number; a: number; col: Record<string, string>; ink: string; far?: boolean }> = ({ x, y, a, col, ink, far }) => (
  <g transform={`translate(${x},${y}) rotate(${a})`} opacity={far ? 0.9 : 1}>
    <path d="M 0 -6 C -60 -34 -168 -22 -206 52 C -150 44 -70 52 4 30 Z" fill={far ? col.wing_dark : col.wing} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
    <path d="M -150 6 C -176 18 -196 36 -206 52 C -178 46 -160 40 -136 34 Z" fill="#2A2F36" stroke={ink} strokeWidth={OL * 0.6} strokeLinejoin="round" />
    {[-60, -100, -138].map((k) => (
      <path key={k} d={`M ${k} ${10 + (k + 60) * -0.12} q -20 14 -36 18`} fill="none" stroke={col.wing_dark} strokeWidth={5} strokeLinecap="round" />
    ))}
  </g>
);

export const Gull: React.FC<RigProps> = ({ col, pose, expr, ph, blink, look, frame, ink, carry }) => {
  const flying = pose === "fly";
  const grip = flying && carry;
  const crouch = pose === "sneak" ? 18 : pose === "sit" ? 40 : 0;
  const wob = pose === "walk" ? 5 * Math.sin(ph) : 0;
  const lift = (i: number) => (pose === "walk" || pose === "run" ? Math.max(0, Math.sin(ph + i * Math.PI)) * 24 : 0);
  const swing = (i: number) => (pose === "walk" || pose === "run" ? 16 * Math.cos(ph + i * Math.PI) : 0);
  const open = ({ shocked: 0.9, happy: 0.55, angry: 0.7, scared: 0.35, sleepy: 0.12, dizzy: 0.3 } as Record<string, number>)[expr] ?? 0;
  const wa = grip ? 75 + 65 * Math.sin(frame * 0.9) : wingAngle(pose, ph, frame);   // straining, fast big flaps
  const by = -195 + crouch;
  const tilt = flying ? (grip ? 14 : 30) : 0;   // a flying bird leans into the flight; it does not stand in the air
  return (
    <g transform={`rotate(${wob + tilt}, 0, -170)`}>
      {flying && <Wing x={-10} y={by - 50} a={wa - 18} col={col} ink={ink} far />}
      {/* legs */}
      {[-30, 30].map((lx, i) => {
        const fy = grip ? 78 : flying ? -60 : -lift(i), fx = lx + (grip ? -6 : flying ? -30 : swing(i));
        return (
          <g key={i}>
            <path d={`M ${lx} ${by + 100} L ${fx} ${fy}`} stroke={ink} strokeWidth={10 + OL * 2} strokeLinecap="round" />
            <path d={`M ${lx} ${by + 100} L ${fx} ${fy}`} stroke={col.leg} strokeWidth={10} strokeLinecap="round" />
            {grip
              ? <path d={`M ${fx - 16} ${fy - 8} q -6 22 10 26 M ${fx} ${fy - 6} q 0 24 14 24 M ${fx + 16} ${fy - 8} q 8 22 22 18`} fill="none"
                  stroke={ink} strokeWidth={9} strokeLinecap="round" />
              : <path d={`M ${fx - 14} ${fy} L ${fx + 40} ${fy - 6} L ${fx + 34} ${fy + 8} Z`} fill={col.leg} stroke={ink} strokeWidth={OL * 0.8} strokeLinejoin="round"
                  transform={flying ? `rotate(60 ${fx} ${fy})` : undefined} />}
          </g>
        );
      })}
      {/* tail */}
      <path d={`M -108 ${by - 4} L -196 ${by - 26} L -188 ${by + 22} L -106 ${by + 34} Z`} fill="#2A2F36" stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
      <path d={`M -108 ${by - 4} L -170 ${by - 16} L -166 ${by + 18} L -106 ${by + 30} Z`} fill={col.wing} />
      {/* body + head: outline pass then fill pass */}
      <ellipse cx={0} cy={by} rx={128 + OL} ry={122 + OL} fill={ink} />
      <circle cx={62} cy={by - 124} r={70 + OL} fill={ink} />
      <ellipse cx={0} cy={by} rx={128} ry={122} fill={col.body} />
      <circle cx={62} cy={by - 124} r={70} fill={col.body} />
      <ellipse cx={-6} cy={by + 54} rx={104} ry={58} fill={col.body_dark} opacity={0.45} />
      <path d={`M -112 ${by - 30} Q -60 ${by - 118} 30 ${by - 104}`} fill="none" stroke={col.wing} strokeWidth={20} strokeLinecap="round" opacity={0.6} />
      {/* beak */}
      <g transform={`rotate(${open * 22}, 112, ${by - 112})`}>
        <path d={`M 110 ${by - 110} L 188 ${by - 110} Q 198 ${by - 104} 186 ${by - 98} L 112 ${by - 96} Z`} fill={col.beak} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
        <circle cx={172} cy={by - 104} r={7} fill={col.beak_spot} />
      </g>
      <g transform={`rotate(${-open * 10}, 112, ${by - 120})`}>
        <path d={`M 108 ${by - 136} Q 160 ${by - 140} 206 ${by - 124} Q 214 ${by - 116} 204 ${by - 106} Q 196 ${by - 116} 186 ${by - 116} L 110 ${by - 112} Z`}
          fill={col.beak} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
      </g>
      {expr === "smug" && <path d={`M 118 ${by - 110} Q 140 ${by - 104} 158 ${by - 112}`} fill="none" stroke={ink} strokeWidth={4} strokeLinecap="round" />}
      <Eyes expr={expr} eyes={[[56, by - 146], [94, by - 144]]} r={19} look={look} blink={blink} ink={ink} lid={col.body}
        frame={frame} browColor={col.wing_dark} />
      <Wing x={-6} y={by - 46} a={wa} col={col} ink={ink} />
    </g>
  );
};

// ------------------------------------------------------------------ Kettle (old, dented, grumpy)
export const Kettle: React.FC<RigProps> = ({ col, pose, expr, ph, blink, look, frame, ink }) => {
  const ar = poseArms(pose, ph, frame);
  const c = ar.crouch * 0.6;
  const walk = pose === "walk" || pose === "run" || pose === "sneak";
  const foot = (i: number) => (walk ? Math.max(0, Math.sin(ph + i * Math.PI)) * 16 : 0);
  const body = `M -100 ${-14} Q -128 ${-120 + c} -82 ${-214 + c} L 82 ${-214 + c} Q 128 ${-120 + c} 100 ${-14} Q 0 ${8} -100 ${-14} Z`;
  const [bhx, bhy] = end(-98, -118 + c, 180 - ar.ba, 52);
  const [fhx, fhy] = end(98, -112 + c, ar.fa, 56);
  return (
    <g>
      {/* handle over the top */}
      <path d={`M -76 ${-206 + c} Q -60 ${-312 + c} 0 ${-312 + c} Q 60 ${-312 + c} 76 ${-206 + c}`} fill="none" stroke={ink} strokeWidth={30} strokeLinecap="round" />
      <path d={`M -76 ${-206 + c} Q -60 ${-312 + c} 0 ${-312 + c} Q 60 ${-312 + c} 76 ${-206 + c}`} fill="none" stroke={col.handle} strokeWidth={16} strokeLinecap="round" />
      {/* back arm */}
      <Limb x={-98} y={-118 + c} a={180 - ar.ba} L={52} w={14} color={col.body_dark} ink={ink} />
      <circle cx={bhx} cy={bhy} r={15} fill={col.body_dark} stroke={ink} strokeWidth={OL} />
      {/* feet */}
      {[-46, 46].map((x, i) => <ellipse key={i} cx={x + (walk ? 8 * Math.cos(ph + i * Math.PI) : 0)} cy={-8 - foot(i)} rx={30} ry={14} fill={col.knob} stroke={ink} strokeWidth={OL} />)}
      {/* spout */}
      <path d={`M 92 ${-70} Q 150 ${-90 + c} 176 ${-188 + c} L 196 ${-180 + c} Q 176 ${-80 + c} 100 ${-36} Z`} fill={col.body} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
      <path d={body} fill={col.body} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
      {/* dent + shine */}
      <path d={`M -84 ${-150 + c} Q -58 ${-128 + c} -76 ${-96 + c}`} fill="none" stroke={col.body_dark} strokeWidth={9} strokeLinecap="round" />
      <path d={`M -78 ${-148 + c} Q -66 ${-128 + c} -72 ${-102 + c}`} fill="none" stroke={col.rim} strokeWidth={4} strokeLinecap="round" />
      <path d={`M 60 ${-188 + c} Q 92 ${-130 + c} 84 ${-50}`} fill="none" stroke={col.rim} strokeWidth={10} strokeLinecap="round" opacity={0.7} />
      <path d={`M -96 ${-34} Q 0 ${-10} 96 ${-34}`} fill="none" stroke={col.body_dark} strokeWidth={10} strokeLinecap="round" opacity={0.6} />
      {/* lid */}
      <path d={`M -78 ${-212 + c} Q 0 ${-252 + c} 78 ${-212 + c} Z`} fill={col.lid} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
      <circle cx={0} cy={-246 + c} r={14} fill={col.knob} stroke={ink} strokeWidth={OL * 0.7} />
      {/* tired bags under the eyes */}
      {[-34, 34].map((x) => <path key={x} d={`M ${x - 22} ${-120 + c} Q ${x} ${-108 + c} ${x + 22} ${-120 + c}`} fill="none" stroke={col.body_dark} strokeWidth={5} strokeLinecap="round" />)}
      <Eyes expr={expr} eyes={[[-34, -150 + c], [34, -150 + c]]} r={27} look={look} blink={blink} ink={ink} lid={col.body} frame={frame} browW={12} />
      <Mouth expr={expr} x={0} y={-82 + c} w={44} ink={ink} frame={frame} />
      {/* front arm */}
      <Limb x={98} y={-112 + c} a={ar.fa} L={56} w={14} color={col.body} ink={ink} />
      <circle cx={fhx} cy={fhy} r={16} fill={col.body} stroke={ink} strokeWidth={OL} />
    </g>
  );
};

// ------------------------------------------------------------------ Toaster (jumpy)
export const Toaster: React.FC<RigProps> = ({ col, pose, expr, ph, blink, look, frame, ink }) => {
  const ar = poseArms(pose, ph, frame);
  const c = ar.crouch * 0.6;
  const walk = pose === "walk" || pose === "run" || pose === "sneak";
  const pop = pose === "jump" || expr === "shocked" ? 1 : pose === "celebrate" ? 0.7 : 0.12 + 0.04 * Math.sin(frame * 0.3);
  const [bhx, bhy] = end(-108, -110 + c, 180 - ar.ba, 50);
  const [fhx, fhy] = end(108, -110 + c, ar.fa, 54);
  const spring = (x: number, i: number) => {
    const lift = walk ? Math.max(0, Math.sin(ph + i * Math.PI)) * 18 : 0;
    const top = -26, bot = -lift;
    let d = `M ${x} ${top}`;
    for (let k = 1; k <= 6; k++) d += ` L ${x + (k % 2 ? 10 : -10)} ${top + ((bot - top) * k) / 6}`;
    return (
      <g key={i}>
        <path d={d} fill="none" stroke={ink} strokeWidth={6 + 6} strokeLinejoin="round" />
        <path d={d} fill="none" stroke={col.chrome} strokeWidth={6} strokeLinejoin="round" />
        <ellipse cx={x} cy={bot - 4} rx={22} ry={10} fill={col.body_dark} stroke={ink} strokeWidth={OL * 0.8} />
      </g>
    );
  };
  return (
    <g>
      {/* toast slices behind the body */}
      {[-38, 38].map((x, i) => {
        const y = -210 + c - pop * (90 + i * 22);
        return (
          <g key={i}>
            <rect x={x - 30} y={y - 40} width={60} height={70} rx={14} fill={col.toast} stroke={ink} strokeWidth={OL} />
            <rect x={x - 20} y={y - 30} width={40} height={50} rx={8} fill="#F1D19A" />
          </g>
        );
      })}
      <Limb x={-108} y={-110 + c} a={180 - ar.ba} L={50} w={10} color={col.chrome} ink={ink} />
      <circle cx={bhx} cy={bhy} r={13} fill={col.chrome} stroke={ink} strokeWidth={OL} />
      {spring(-52, 0)}
      {spring(52, 1)}
      <rect x={-112} y={-214 + c} width={224} height={192 - c} rx={44} fill={col.body} stroke={ink} strokeWidth={OL} />
      <path d={`M -106 ${-64} L 106 ${-64}`} stroke={col.chrome} strokeWidth={26} />
      <path d={`M -106 ${-64} L 106 ${-64}`} stroke={ink} strokeWidth={3} strokeDasharray="0" opacity={0.0} />
      <rect x={-112} y={-77} width={224} height={26} fill={col.chrome} opacity={0.9} />
      <rect x={-112} y={-214 + c} width={224} height={192 - c} rx={44} fill="none" stroke={ink} strokeWidth={OL} />
      <path d={`M -84 ${-196 + c} Q -94 ${-150 + c} -88 ${-110 + c}`} fill="none" stroke="#FFFFFF" strokeOpacity={0.35} strokeWidth={12} strokeLinecap="round" />
      {[-38, 38].map((x) => <rect key={x} x={x - 32} y={-222 + c} width={64} height={16} rx={8} fill={col.slot} stroke={ink} strokeWidth={4} />)}
      {/* lever */}
      <rect x={-128} y={-140 + c + pop * 30} width={22} height={34} rx={8} fill={col.chrome} stroke={ink} strokeWidth={5} />
      <Eyes expr={expr} eyes={[[-40, -150 + c], [40, -150 + c]]} r={28} look={look} blink={blink} ink={ink} lid={col.body} frame={frame} />
      <Mouth expr={expr} x={0} y={-100 + c} w={42} ink={ink} frame={frame} />
      <Limb x={108} y={-110 + c} a={ar.fa} L={54} w={10} color={col.chrome} ink={ink} />
      <circle cx={fhx} cy={fhy} r={14} fill={col.chrome} stroke={ink} strokeWidth={OL} />
    </g>
  );
};

// ------------------------------------------------------------------ Tap (fixed to the wall; spout tip at (95, 40))
export const Tap: React.FC<RigProps> = ({ col, expr, blink, look, frame, ink }) => {
  const wob = expr === "shocked" ? 4 * Math.sin(frame * 1.3) : expr === "happy" ? 3 * Math.sin(frame * 0.4) : 0;
  return (
    <g transform={`rotate(${wob}, 0, -40)`}>
      {/* pipe into the wall */}
      <rect x={-260} y={-70} width={230} height={40} fill={col.body_dark} stroke={ink} strokeWidth={OL} />
      <rect x={-70} y={-110} width={26} height={120} rx={8} fill={col.body_dark} stroke={ink} strokeWidth={OL} />
      {/* spout */}
      <path d="M 30 -66 Q 104 -78 104 -10 L 104 38 L 84 38 L 84 -10 Q 84 -48 30 -42 Z" fill={col.body} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
      {/* handle */}
      <rect x={-8} y={-196} width={16} height={40} fill={col.body_dark} stroke={ink} strokeWidth={5} />
      <rect x={-46} y={-214} width={92} height={22} rx={11} fill={col.handle} stroke={ink} strokeWidth={OL} />
      <circle cx={0} cy={-203} r={9} fill="#FFFFFF" stroke={ink} strokeWidth={4} />
      {/* body */}
      <rect x={-44} y={-162} width={88} height={162} rx={34} fill={col.body} stroke={ink} strokeWidth={OL} />
      <path d="M -28 -140 Q -34 -80 -28 -24" fill="none" stroke="#FFFFFF" strokeOpacity={0.6} strokeWidth={8} strokeLinecap="round" />
      <Eyes expr={expr} eyes={[[-16, -110], [18, -110]]} r={15} look={look} blink={blink} ink={ink} lid={col.body} frame={frame} />
      <Mouth expr={expr} x={2} y={-62} w={26} ink={ink} frame={frame} />
    </g>
  );
};

// ------------------------------------------------------------------ Moth (fluffy, loves light)
export const Moth: React.FC<RigProps> = ({ col, expr, ph, blink, look, frame, ink }) => {
  const flap = Math.abs(Math.sin(ph * 2.2));
  const fluff = (cx: number, cy: number, rx: number, ry: number, n: number, fill: string) => {
    const dots: React.ReactNode[] = [];
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2;
      dots.push(<circle key={i} cx={cx + Math.cos(a) * rx} cy={cy + Math.sin(a) * ry} r={Math.min(rx, ry) * 0.42} fill={fill} />);
    }
    return dots;
  };
  return (
    <g>
      {/* wings */}
      <g transform={`translate(-6,-78) scale(1, ${0.35 + 0.65 * flap})`}>
        <path d="M 0 0 C -40 -110 -120 -96 -104 -20 C -96 12 -40 16 0 0 Z" fill={col.wing_dark} stroke={ink} strokeWidth={5} />
        <path d="M 0 0 C 20 -110 100 -110 96 -30 C 92 0 40 12 0 0 Z" fill={col.wing} stroke={ink} strokeWidth={5} />
        <circle cx={52} cy={-58} r={14} fill={col.wing_dark} opacity={0.8} />
        <circle cx={-56} cy={-50} r={12} fill={col.wing} opacity={0.6} />
      </g>
      <g transform={`translate(-4,-56) scale(1, ${0.4 + 0.6 * flap})`}>
        <path d="M 0 0 C -50 40 -70 10 -46 -10 Z" fill={col.wing_dark} stroke={ink} strokeWidth={4} />
        <path d="M 0 0 C 50 40 70 10 46 -10 Z" fill={col.wing} stroke={ink} strokeWidth={4} />
      </g>
      {/* body */}
      {fluff(0, -54, 24, 34, 12, ink)}
      <ellipse cx={0} cy={-54} rx={27} ry={38} fill={ink} />
      {fluff(0, -54, 22, 32, 12, col.body)}
      <ellipse cx={0} cy={-54} rx={24} ry={34} fill={col.body} />
      {[-40, -54, -68].map((y) => <path key={y} d={`M -18 ${y} Q 0 ${y + 6} 18 ${y}`} fill="none" stroke={col.body_dark} strokeWidth={4} strokeLinecap="round" />)}
      {/* head + antennae */}
      {[-1, 1].map((s) => (
        <g key={s}>
          <path d={`M ${14 + s * 8} -112 Q ${20 + s * 30} -150 ${22 + s * 26} -160`} fill="none" stroke={col.antenna} strokeWidth={5} strokeLinecap="round" />
          {[0.3, 0.55, 0.8].map((k) => (
            <path key={k} d={`M ${14 + s * 8 + (8 + s * 18) * k} ${-112 - 44 * k} l ${s * 12} 2`} stroke={col.antenna} strokeWidth={3} strokeLinecap="round" />
          ))}
        </g>
      ))}
      {fluff(16, -100, 22, 20, 10, ink)}
      <circle cx={16} cy={-100} r={26} fill={ink} />
      {fluff(16, -100, 20, 18, 10, col.body)}
      <circle cx={16} cy={-100} r={23} fill={col.body} />
      <Eyes expr={expr} eyes={[[6, -104], [30, -104]]} r={10} look={look} blink={blink} ink={ink} lid={col.body} frame={frame} browW={4} />
      <Mouth expr={expr} x={20} y={-86} w={12} ink={ink} frame={frame} />
    </g>
  );
};

export const RIG_BASE: Record<string, number> = { crab: 230, gull: 400, kettle: 300, toaster: 230, tap: 260, moth: 130 };
export const RIGS: Record<string, React.FC<RigProps>> = { crab: Crab, gull: Gull, kettle: Kettle, toaster: Toaster, tap: Tap, moth: Moth };
