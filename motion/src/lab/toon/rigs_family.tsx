// toon/rigs_family.tsx: the 2D cast of the two family cartoon series (Leo & Mia, Biscuit & Pepper), 2026-12-13.
// The owner moved the cartoons from 3D to 2D ("the objects are very distorted, shift to 2D"): a hand-drawn TV-cartoon
// look - thick ink outlines, flat colour with one cel-shade tone, big rubbery faces. Original designs, drawn in code.
// Same contract as rigs.tsx: origin = feet centre on the ground, +x = forward (the composition mirrors for facing),
// drawn at the real height h (RIG_BASE has no entry, so the composition scales by 1). Anchor points match the series
// JSON (head, hat, hand, overhead) so props and effects land on the right spot.
import React from "react";
import { Eyes, Expr, Mouth } from "./face";
import { poseArms, RigProps } from "./rigs";

export type FamilyRigProps = RigProps & { carryN?: number; bald?: boolean; talk?: number };   // talk: mouth opening 0..1 while speaking, undefined = silent

const D = Math.PI / 180;
const OL = 6;

/** a darker / lighter version of a #rrggbb colour (f < 1 darkens, f > 1 lightens towards white) */
export const tone = (hex: string, f: number): string => {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex ?? "");
  if (!m) return hex;
  const n = parseInt(m[1], 16);
  const ch = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((c) => (f <= 1 ? c * f : c + (255 - c) * (f - 1)));
  return "#" + ch.map((c) => Math.max(0, Math.min(255, Math.round(c))).toString(16).padStart(2, "0")).join("");
};

/** a stroke drawn twice (ink then colour) so limbs read as outlined tubes */
const Tube: React.FC<{ d: string; w: number; c: string; ink: string }> = ({ d, w, c, ink }) => (
  <g>
    <path d={d} fill="none" stroke={ink} strokeWidth={w + OL * 2} strokeLinecap="round" strokeLinejoin="round" />
    <path d={d} fill="none" stroke={c} strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" />
  </g>
);

/** point at angle a (deg, 0 = +x, 90 = up) and length L from (x, y) */
const at = (x: number, y: number, a: number, L: number): [number, number] => [x + Math.cos(a * D) * L, y - Math.sin(a * D) * L];

/** the expression's mouth, or an open one that follows the voice while the character speaks */
const Talk: React.FC<{ talk?: number; expr: Expr; x: number; y: number; w: number; ink: string; frame: number }> = ({ talk, ...m }) => {
  if (talk === undefined) return <Mouth {...m} />;
  const rx = m.w * (0.46 - 0.12 * talk), ry = m.w * (0.07 + 0.42 * talk), cy = m.y + ry * 0.35;
  return (
    <g>
      <ellipse cx={m.x} cy={cy} rx={rx} ry={ry} fill="#5A1F24" stroke={m.ink} strokeWidth={Math.max(4, m.w * 0.11)} />
      {talk > 0.3 && <ellipse cx={m.x} cy={cy + ry * 0.55} rx={rx * 0.6} ry={ry * 0.3} fill="#E5707A" />}
      {talk > 0.3 && <path d={`M ${m.x - rx * 0.66} ${cy - ry * 0.62} Q ${m.x} ${cy - ry * 1.05} ${m.x + rx * 0.66} ${cy - ry * 0.62} Z`} fill="#FFFFFF" />}
    </g>
  );
};

// big cartoon takes: [eye size, mouth size, head stretch x, head stretch y, flush colour] per expression
const TAKE: Partial<Record<Expr, [number, number, number, number, string?]>> = {
  shocked: [1.22, 1.7, 0.95, 1.14], scared: [1.16, 1.45, 0.96, 1.08, "#9CC4E8"], angry: [1.06, 1.6, 1.1, 0.96, "#E5483A"], happy: [1.04, 1.45, 1.04, 1.0],
  sad: [1.1, 1.2, 1.02, 0.96], smug: [1.0, 1.3, 1.03, 0.98],
};
const take = (expr: Expr) => TAKE[expr] ?? ([1, 1.1, 1, 1] as [number, number, number, number, string?]);

const MOVING = new Set(["walk", "run", "sneak"]);

// ------------------------------------------------------------------------------------------------ people
type Build = { hip: number; sh: number; headY: number; R: number; tw: number; limb: number; arm: number; eye: number };
const KID: Build = { hip: 0.3, sh: 0.6, headY: 0.79, R: 0.19, tw: 0.27, limb: 0.07, arm: 0.29, eye: 0.31 };
const ADULT: Build = { hip: 0.43, sh: 0.7, headY: 0.855, R: 0.128, tw: 0.27, limb: 0.055, arm: 0.31, eye: 0.29 };

/** leg angles (deg from straight down, + = forward) and knee bends for one leg; side 0 = front, 1 = back */
const legPose = (pose: string, ph: number, side: number, f: number) => {
  const s = Math.sin(ph + side * Math.PI);
  switch (pose) {
    case "walk": return { th: 24 * s, kn: Math.max(0, 34 * Math.sin(ph + side * Math.PI + 1.3)) };
    case "run": return { th: 48 * s, kn: 40 + 45 * Math.max(0, Math.sin(ph + side * Math.PI + 1.1)) };
    case "sneak": return { th: 28 + 18 * s, kn: 70 + 12 * s };
    case "jump": return { th: side ? 10 : 55, kn: side ? 80 : 85 };
    case "fall": return { th: 40 * Math.sin(f * 0.8 + side * 2), kn: 30 + 30 * Math.sin(f * 0.9 + side) };
    case "push": return { th: side ? -32 : 18, kn: side ? 0 : 20 };
    case "pull": return { th: side ? -8 : 30, kn: side ? 22 : 0 };
    case "celebrate": return { th: side ? -9 : 9, kn: 0 };
    case "point": return { th: side ? -7 : 7, kn: 0 };
    case "lie": return { th: side ? -6 : 10, kn: 8 };
    default: return { th: side ? -5 : 5, kn: 2 };
  }
};

const LEAN: Record<string, number> = { run: 12, push: 18, pull: -14, sneak: 16, walk: 3, fall: -6 };

const Hair: React.FC<{ style: string; c: string; R: number; ink: string; frame: number; back?: boolean }> = ({ style, c, R, ink, frame, back }) => {
  const sh = tone(c, 0.78);
  const st = { stroke: ink, strokeWidth: OL, strokeLinejoin: "round" as const };
  // the hair cap: over the top of the head from the back of the neck to the forehead, fringe at the front
  const cap = `M ${-R * 1.04} ${R * 0.25} C ${-R * 1.2} ${-R * 0.9} ${-R * 0.2} ${-R * 1.35} ${R * 0.55} ${-R * 1.0}
    C ${R * 0.95} ${-R * 0.8} ${R * 1.05} ${-R * 0.45} ${R * 0.98} ${-R * 0.3}
    L ${R * 0.74} ${-R * 0.62} L ${R * 0.56} ${-R * 0.4} L ${R * 0.34} ${-R * 0.68} L ${R * 0.1} ${-R * 0.42} L ${-R * 0.12} ${-R * 0.64}
    L ${-R * 0.4} ${-R * 0.22} L ${-R * 0.5} ${R * 0.12} L ${-R * 0.66} ${-R * 0.08} L ${-R * 0.78} ${R * 0.3} Z`;
  const tuft = <path d={`M ${-R * 0.2} ${-R * 1.04} Q ${-R * 0.3} ${-R * 1.42} ${-R * 0.62} ${-R * 1.4} Q ${-R * 0.4} ${-R * 1.2} ${-R * 0.5} ${-R * 0.95} Z M ${R * 0.1} ${-R * 1.08} Q ${R * 0.05} ${-R * 1.36} ${-R * 0.18} ${-R * 1.48} Q ${-R * 0.16} ${-R * 1.2} ${-R * 0.26} ${-R * 1.02} Z`} fill={c} {...st} />;
  const shine = <path d={`M ${-R * 0.55} ${-R * 0.75} Q ${-R * 0.1} ${-R * 1.08} ${R * 0.35} ${-R * 0.92}`} fill="none" stroke="#FFFFFF" strokeOpacity={0.3} strokeWidth={R * 0.1} strokeLinecap="round" />;
  if (back) {   // hair behind the head and neck
    if (style === "long") return <path d={`M ${-R * 1.05} ${-R * 0.4} C ${-R * 1.3} ${R * 0.6} ${-R * 1.25} ${R * 1.5} ${-R * 0.7} ${R * 1.55} L ${R * 0.2} ${R * 1.2} L ${R * 0.4} ${R * 0.2} Z`} fill={sh} {...st} />;
    if (style === "pony") {
      const sw = Math.sin(frame * 0.18) * 10;
      return <path d={`M ${-R * 0.85} ${-R * 0.45} C ${-R * 1.6} ${-R * 0.5} ${-R * 1.7 + sw * 0.3} ${R * 0.4} ${-R * 1.45 + sw} ${R * 1.05} C ${-R * 1.2 + sw} ${R * 0.5} ${-R * 1.05} ${-R * 0.1} ${-R * 0.7} ${-R * 0.1} Z`} fill={c} {...st} />;
    }
    if (style === "bun") return <circle cx={-R * 0.45} cy={-R * 1.05} r={R * 0.42} fill={c} {...st} />;
    return null;
  }
  switch (style) {
    case "bald":
      return <path d={`M ${-R * 0.5} ${-R * 0.7} Q ${-R * 0.1} ${-R * 0.98} ${R * 0.3} ${-R * 0.82}`} fill="none" stroke="#FFFFFF" strokeOpacity={0.55} strokeWidth={R * 0.12} strokeLinecap="round" />;
    case "spiky": {
      let d = `M ${-R * 1.04} ${R * 0.25} L ${-R * 1.15} ${-R * 0.5}`;
      const tips = [[-1.1, -1.05], [-0.6, -1.5], [-0.05, -1.55], [0.5, -1.35], [1.0, -0.75]];
      const vals = [[-0.85, -0.85], [-0.35, -1.1], [0.2, -1.05], [0.75, -0.65]];
      tips.forEach(([u, v], i) => {
        d += ` L ${u * R} ${v * R}`;
        if (vals[i]) d += ` L ${vals[i][0] * R} ${vals[i][1] * R}`;
      });
      d += ` L ${R * 0.98} ${-R * 0.35} Q ${R * 0.5} ${-R * 0.5} ${R * 0.1} ${-R * 0.45} Q ${-R * 0.5} ${-R * 0.35} ${-R * 0.7} ${R * 0.35} Z`;
      return <g><path d={d} fill={c} {...st} />{shine}</g>;
    }
    case "curly":
      return (
        <g>
          {[[-0.95, -0.1], [-0.85, -0.65], [-0.45, -1.0], [0.05, -1.08], [0.52, -0.92], [0.85, -0.55]].map(([u, v], i) => (
            <circle key={i} cx={u * R} cy={v * R} r={R * 0.4} fill={i % 2 ? c : sh} {...st} />
          ))}
        </g>
      );
    case "cap":
      return (
        <g>
          <path d={`M ${-R * 1.05} ${-R * 0.15} C ${-R * 1.05} ${-R * 1.25} ${R * 0.95} ${-R * 1.3} ${R * 1.0} ${-R * 0.35} Z`} fill={c} {...st} />
          <path d={`M ${R * 0.6} ${-R * 0.42} Q ${R * 1.4} ${-R * 0.5} ${R * 1.75} ${-R * 0.28} L ${R * 0.85} ${-R * 0.25} Z`} fill={sh} {...st} />
        </g>
      );
    default:   // short, long, pony and bun all share the cap at the front
      return <g>{style === "short" && tuft}<path d={cap} fill={c} {...st} />{shine}</g>;
  }
};

const human = (B: Build) => {
  const Rig: React.FC<FamilyRigProps> = ({ col, pose: pose0, expr, ph, blink, look, frame, ink, h, carryN = 0, bald, talk }) => {
    const pose = pose0 === "seat" ? "seat" : pose0;
    const seat = pose === "seat", sit = pose === "sit";
    const R = B.R * h, limbW = B.limb * h, tw = B.tw * h;
    const legL = B.hip * h, L1 = legL * 0.52, L2 = legL * 0.52;
    const skin = col.skin ?? "#F0C29E", shirt = col.shirt ?? col.dress ?? "#E0653F", pants = col.pants ?? "#4A5A70";
    const shoes = col.shoes ?? "#3A2A20", hairC = col.hair ?? "#3B2A20";
    const round = col.build === "round";
    const style = bald ? "bald" : col.hair_style ?? "short";
    // legs: two segments; the hips sit high enough that the lowest foot touches the ground
    const legs = [0, 1].map((side) => {
      if (seat) return { th: 88 - side * 6, kn: 88 - side * 6 };   // thighs forward along the seat, shins hanging down
      if (sit) return { th: 86 - side * 8, kn: 4 };   // legs stretched on the ground
      return legPose(pose, ph, side, frame);
    });
    const drop = (th: number, kn: number) => L1 * Math.cos(th * D) + L2 * Math.cos((th - kn) * D);
    let hipY = seat ? limbW * 0.75 : sit ? limbW * 0.9 : Math.max(drop(legs[0].th, legs[0].kn), drop(legs[1].th, legs[1].kn));
    const bob = pose === "walk" ? Math.abs(Math.sin(ph)) * h * 0.015 : pose === "idle" ? Math.sin(frame * 0.1) * h * 0.004 : 0;
    if (pose === "jump") hipY += h * 0.03;
    hipY += bob;
    const lean = LEAN[pose] ?? 0;
    // arms
    let ar = poseArms(pose === "seat" ? "sit" : pose, ph, frame);
    if (["idle", "lie"].includes(pose)) ar = { ...ar, fa: -80 + 3 * Math.sin(frame * 0.08), ba: -106 + 3 * Math.sin(frame * 0.08 + 1) };
    if (carryN === 1) ar = { ...ar, fa: -8, ba: -2 };
    else if (carryN === 2 && !["celebrate", "jump"].includes(pose)) ar = { ...ar, fa: B === KID ? -2 : -5 };   // a held thing is held out in front
    if (seat) ar = { ...ar, fa: carryN === 2 ? -14 : -55, ba: -70 };
    const torsoH = (B.sh - B.hip) * h;
    const shY = -torsoH;   // shoulders, relative to the hips
    const armL = B.arm * h;
    const backSh: [number, number] = [-tw * 0.18, shY + limbW * 0.6], frontSh: [number, number] = [tw * 0.16, shY + limbW * 0.6];
    const arm = (sh: [number, number], a: number, front: boolean) => {
      const [hx, hy] = at(sh[0], sh[1], a, armL);
      const mx = (sh[0] + hx) / 2, my = (sh[1] + hy) / 2;
      const bend = (pose === "run" ? 0.3 : 0.16) * (front ? 1 : -1);
      const px = -(hy - sh[1]) / armL, py = (hx - sh[0]) / armL;
      const d = `M ${sh[0]} ${sh[1]} Q ${mx + px * bend * armL} ${my + py * bend * armL} ${hx} ${hy}`;
      const sleeve = col.short_sleeves === "true" || (col.short_sleeves as unknown) === true;
      const c = front ? shirt : tone(shirt, 0.82);
      return (
        <g>
          <Tube d={d} w={limbW} c={sleeve ? (front ? skin : tone(skin, 0.86)) : c} ink={ink} />
          {sleeve && <circle cx={sh[0]} cy={sh[1]} r={limbW * 0.85} fill={c} stroke={ink} strokeWidth={OL} />}
          <circle cx={hx} cy={hy} r={limbW * 0.78} fill={front ? skin : tone(skin, 0.86)} stroke={ink} strokeWidth={OL} />
          {front && ar.open > 0.6 && <path d={`M ${hx} ${hy} l ${limbW * 0.6} ${-limbW * 0.7}`} stroke={ink} strokeWidth={OL * 0.8} strokeLinecap="round" />}
        </g>
      );
    };
    const leg = (side: number) => {
      const { th, kn } = legs[side];
      const hx = side ? -tw * 0.13 : tw * 0.13;
      const hy = 0;
      const [kx, ky] = [hx + Math.sin(th * D) * L1, hy + Math.cos(th * D) * L1];
      const [fx, fy] = [kx + Math.sin((th - kn) * D) * L2, ky + Math.cos((th - kn) * D) * L2];
      const c = side ? tone(pants, 0.82) : pants;
      const shoeA = sit ? -70 : seat ? 0 : (th - kn) * 0.5;
      return (
        <g key={side}>
          <Tube d={`M ${hx} ${hy} L ${kx} ${ky} L ${fx} ${fy}`} w={limbW * 1.12} c={c} ink={ink} />
          <g transform={`translate(${fx} ${fy}) rotate(${-shoeA})`}>
            <path d={`M ${-limbW * 0.75} ${limbW * 0.1} Q ${-limbW * 0.8} ${-limbW * 0.75} ${limbW * 0.2} ${-limbW * 0.7} Q ${limbW * 1.55} ${-limbW * 0.55} ${limbW * 1.5} ${limbW * 0.15} Z`}
              fill={side ? tone(shoes, 0.8) : shoes} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
          </g>
        </g>
      );
    };
    // torso shape: hips (wb) to shoulders (ws), a belly bulge for a round build, a flared dress
    const ws = tw * 0.5, wb = tw * (round ? 0.55 : 0.42);
    const belly = round ? tw * 0.22 : 0;
    const dress = !!col.dress;
    const hem = dress ? limbW * 2.2 : limbW * 0.4;
    const torso = `M ${-wb} ${hem} Q ${-ws * 1.08} ${shY * 0.45} ${-ws} ${shY + limbW * 0.4}
      Q ${-ws * 0.9} ${shY - limbW * 0.25} 0 ${shY - limbW * 0.25} Q ${ws * 0.9} ${shY - limbW * 0.25} ${ws} ${shY + limbW * 0.4}
      Q ${ws + belly * 1.2} ${shY * 0.4} ${wb + belly * 0.4 + (dress ? limbW * 0.6 : 0)} ${hem} Q 0 ${hem + limbW * 0.5} ${-wb - (dress ? limbW * 0.6 : 0)} ${hem} Z`;
    const headX = tw * 0.04, headY = -(B.headY - B.hip) * h;
    const ex = (k: number) => headX + R * k;
    const eyeY = headY - R * 0.08;
    const tk = take(expr as Expr);
    const er = R * B.eye * tk[0];
    return (
      <g transform={`translate(0 ${-hipY})`}>
        <g transform={`rotate(${lean} 0 0)`}>
          <g transform={`translate(${headX} ${headY})`}><Hair style={style} c={hairC} R={R} ink={ink} frame={frame} back /></g>
          {arm(backSh, ar.ba, false)}
        </g>
        {leg(1)}
        {leg(0)}
        <g transform={`rotate(${lean} 0 0)`}>
          <path d={torso} fill={shirt} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
          {/* cel shade on the back half, a highlight on the front */}
          <path d={`M ${-wb * 0.9} ${hem - 4} Q ${-ws * 0.98} ${shY * 0.45} ${-ws * 0.86} ${shY + limbW * 0.7} Q ${-ws * 0.45} ${shY * 0.5} ${-wb * 0.3} ${hem - 4} Z`}
            fill={tone(shirt, 0.82)} />
          {col.stripe && <path d={`M ${-ws * 0.98} ${shY * 0.5} L ${ws * 0.98 + belly * 0.8} ${shY * 0.5} L ${ws + belly * 0.7} ${shY * 0.5 + limbW * 0.7} L ${-ws * 1.02} ${shY * 0.5 + limbW * 0.7} Z`}
            fill={col.stripe} stroke={ink} strokeWidth={OL * 0.6} />}
          {dress && <path d={`M ${-wb * 0.9} ${hem - limbW * 0.5} Q 0 ${hem} ${wb * 0.9} ${hem - limbW * 0.5}`} fill="none" stroke="#FFFFFF" strokeOpacity={0.5} strokeWidth={limbW * 0.25} strokeDasharray={`${limbW * 0.3} ${limbW * 0.35}`} />}
          {/* neck + head */}
          <rect x={headX - R * 0.22} y={shY - R * 0.45} width={R * 0.44} height={R * 0.5} fill={tone(skin, 0.86)} stroke={ink} strokeWidth={OL} />
          {ar.fa > 40 && arm(frontSh, ar.fa, true)}{/* a raised arm goes behind the head: it never covers the face */}
          <g transform={`translate(${headX} ${headY + R}) scale(${tk[2]} ${tk[3]}) translate(${-headX} ${-(headY + R)})`}>
          <ellipse cx={headX - R * 0.62} cy={headY + R * 0.12} rx={R * 0.2} ry={R * 0.26} fill={tone(skin, 0.92)} stroke={ink} strokeWidth={OL} />
          <path d={`M ${headX - R} ${headY} C ${headX - R} ${headY - R * 1.38} ${headX + R * 1.02} ${headY - R * 1.38} ${headX + R * 1.02} ${headY - R * 0.05}
            C ${headX + R * 1.02} ${headY + R * 0.75} ${headX + R * 0.55} ${headY + R * 1.02} ${headX + R * 0.05} ${headY + R * 1.02}
            C ${headX - R * 0.6} ${headY + R * 1.02} ${headX - R} ${headY + R * 0.7} ${headX - R} ${headY} Z`} fill={skin} stroke={ink} strokeWidth={OL} />
          <path d={`M ${headX - R * 0.88} ${headY + R * 0.2} C ${headX - R * 0.8} ${headY + R * 0.85} ${headX - R * 0.1} ${headY + R * 1.0} ${headX + R * 0.2} ${headY + R * 0.96}
            C ${headX - R * 0.35} ${headY + R * 0.7} ${headX - R * 0.62} ${headY + R * 0.4} ${headX - R * 0.6} ${headY - R * 0.2} Z`} fill={tone(skin, 0.9)} />
          {tk[4] && <ellipse cx={headX + R * 0.1} cy={headY + R * 0.05} rx={R * 0.82} ry={R * 0.8} fill={tk[4]} opacity={0.3} />}
          <g transform={`translate(${headX} ${headY})`}>
            <Hair style={style} c={hairC} R={R} ink={ink} frame={frame} />
          </g>
          {(col.cheeks || true) && [ex(0.12), ex(0.82)].map((cx, i) => (
            <ellipse key={i} cx={cx} cy={headY + R * 0.38} rx={R * 0.16} ry={R * 0.09} fill={col.cheeks ?? "#F08E86"} opacity={col.cheeks ? 0.75 : 0.35} />
          ))}
          <Eyes expr={expr as Expr} eyes={[[ex(0.18), eyeY], [ex(0.66), eyeY]]} r={er} look={look} blink={blink} ink={ink}
            lid={skin} frame={frame} browColor={style === "bald" ? tone(skin, 0.62) : tone(hairC, 0.9)} browW={er * 0.34} />
          {col.glasses && (
            <g fill="none" stroke={col.glasses} strokeWidth={OL * 0.9}>
              <circle cx={ex(0.18)} cy={eyeY} r={er * 1.25} />
              <circle cx={ex(0.66)} cy={eyeY} r={er * 1.25} />
              <path d={`M ${ex(0.18) + er * 1.25} ${eyeY} Q ${ex(0.42)} ${eyeY - er * 0.4} ${ex(0.66) - er * 1.25} ${eyeY}`} />
              <path d={`M ${ex(0.18) - er * 1.25} ${eyeY} L ${headX - R * 0.6} ${eyeY - er * 0.2}`} />
            </g>
          )}
          {/* nose: a rounded bump past the eyes */}
          <path d={`M ${ex(0.74)} ${headY + R * 0.06} Q ${ex(1.12)} ${headY + R * 0.14} ${ex(0.98)} ${headY + R * 0.34} Q ${ex(0.86)} ${headY + R * 0.4} ${ex(0.76)} ${headY + R * 0.32}`}
            fill={tone(skin, 0.95)} stroke={ink} strokeWidth={OL * 0.8} strokeLinejoin="round" strokeLinecap="round" />
          {col.moustache && (
            <path d={`M ${ex(0.3)} ${headY + R * 0.5} Q ${ex(0.55)} ${headY + R * 0.32} ${ex(0.88)} ${headY + R * 0.46} Q ${ex(0.95)} ${headY + R * 0.62} ${ex(0.75)} ${headY + R * 0.58}
              Q ${ex(0.55)} ${headY + R * 0.5} ${ex(0.38)} ${headY + R * 0.62} Z`} fill={col.moustache} stroke={ink} strokeWidth={OL * 0.7} strokeLinejoin="round" />
          )}
          <Talk talk={talk} expr={expr as Expr} x={ex(0.5)} y={headY + R * (col.moustache ? 0.72 : 0.6)} w={R * 0.5 * tk[1]} ink={ink} frame={frame} />
          </g>
          {ar.fa <= 40 && arm(frontSh, ar.fa, true)}
        </g>
      </g>
    );
  };
  return Rig;
};

export const Kid = human(KID);
export const Adult = human(ADULT);

// ------------------------------------------------------------------------------------------------ dog + cat
type Quad = { by: number; bl: number; bh: number; hx: number; hy: number; R: number; leg: number; lw: number };
const DOG: Quad = { by: 0.4, bl: 0.38, bh: 0.17, hx: 0.37, hy: 0.53, R: 0.2, leg: 0.24, lw: 0.085 };
const CAT: Quad = { by: 0.34, bl: 0.35, bh: 0.14, hx: 0.35, hy: 0.52, R: 0.19, leg: 0.21, lw: 0.07 };

const quad = (cat: boolean) => {
  const Q = cat ? CAT : DOG;
  const Rig: React.FC<FamilyRigProps> = ({ col, pose: pose0, expr, ph, blink, look, frame, ink, h, talk }) => {
    const pose = pose0 === "seat" ? "lie" : pose0;
    const body = col.body ?? (cat ? "#9AA3AD" : "#E7A04B"), dark = col.dark ?? tone(body, 0.7), belly = col.belly ?? "#FFF4E0";
    const moving = MOVING.has(pose);
    const lie = pose === "lie", sit = pose === "sit", jump = pose === "jump", run = pose === "run";
    const hop = run ? Math.abs(Math.sin(ph)) * h * 0.05 : pose === "walk" ? Math.abs(Math.sin(ph * 2)) * h * 0.01 : 0;
    const crouch = pose === "sneak" ? h * 0.08 : pose === "push" ? h * 0.03 : 0;
    const by = -(lie ? h * 0.17 : Q.by * h - crouch) - hop - (jump ? h * 0.04 : 0);
    const bl = Q.bl * h * (run ? 1.08 : 1), bh = Q.bh * h;
    const tilt = sit ? -24 : jump ? -10 : 0;   // sitting: the front lifts, the rump stays down
    const R = Q.R * h;
    let hx = Q.hx * h, hy = -Q.hy * h - hop;
    if (lie) { hy += h * 0.2; hx += h * 0.04; }
    if (sit) { hy -= h * 0.1; hx -= h * 0.05; }
    if (pose === "sneak" || pose === "push") { hy += h * 0.08; hx += h * 0.04; }
    const legLen = Q.leg * h, lw = Q.lw * h;
    // four legs: front pair at +x, back pair at -x; diagonal pairs swing together when walking
    const legs = [
      { x: bl * 0.55, ph: 0, back: false, far: true }, { x: -bl * 0.62, ph: Math.PI, back: true, far: true },
      { x: bl * 0.62, ph: Math.PI, back: false, far: false }, { x: -bl * 0.55, ph: 0, back: true, far: false },
    ];
    const legEl = (L: (typeof legs)[0], i: number) => {
      let a = 0;   // deg from straight down, + = forward
      if (moving) a = (run ? 42 : 24) * Math.sin(ph + L.ph + (run && L.back ? 0.9 : 0));
      if (jump) a = L.back ? -50 : 55;
      if (pose === "fall") a = 50 * Math.sin(frame * 0.8 + i);
      const topY = by + bh * 0.45;
      let x0 = L.x, y0 = topY;
      let len = Math.max(legLen * 0.8, -topY - lw * 0.3 - hop - (jump ? h * 0.04 : 0));   // paws on the ground
      if (sit && L.back) {   // haunches: a folded back leg
        return (
          <g key={i}>
            <ellipse cx={-bl * 0.45} cy={-h * 0.12} rx={bl * 0.42} ry={h * 0.12} fill={L.far ? tone(body, 0.82) : body} stroke={ink} strokeWidth={OL} />
            <ellipse cx={-bl * 0.1} cy={-lw * 0.35} rx={lw * 0.95} ry={lw * 0.45} fill={L.far ? tone(belly, 0.85) : belly} stroke={ink} strokeWidth={OL} />
          </g>
        );
      }
      if (sit && !L.back) { x0 = bl * 0.35; y0 = -h * 0.36; len = h * 0.36; a = 4; }
      if (lie) { a = L.back ? -82 : 82; len = legLen * 0.75; y0 = -lw * 0.6; x0 = L.x * (L.back ? 0.7 : 0.9); }
      const fx = x0 + Math.sin(a * D) * len, fy = y0 + Math.cos(a * D) * len;
      const c = L.far ? tone(body, 0.8) : body;
      return (
        <g key={i}>
          <Tube d={`M ${x0} ${y0} L ${fx} ${fy}`} w={lw} c={c} ink={ink} />
          <ellipse cx={fx + lw * 0.3} cy={fy - lw * 0.15} rx={lw * 0.8} ry={lw * 0.45} fill={L.far ? tone(belly, 0.85) : belly} stroke={ink} strokeWidth={OL} />
        </g>
      );
    };
    // tail
    const wag = Math.sin(frame * (expr === "happy" ? 0.9 : 0.25)) * (expr === "happy" ? 22 : 9);
    const tx = -bl * 0.95, ty = by - bh * 0.3;
    const tail = cat
      ? `M ${tx + 8} ${ty} C ${tx - h * 0.25} ${ty - h * 0.05} ${tx - h * 0.28 + wag * 0.5} ${ty - h * 0.4} ${tx - h * 0.12 + wag} ${ty - h * 0.5}`
      : `M ${tx + 8} ${ty} Q ${tx - h * 0.18} ${ty - h * 0.12} ${tx - h * 0.14 + wag} ${ty - h * 0.3}`;
    const earL = cat
      ? <path d={`M ${hx - R * 0.75} ${hy - R * 0.45} L ${hx - R * 0.62} ${hy - R * 1.45} L ${hx + R * 0.05} ${hy - R * 0.85} Z`} fill={dark} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
      : <path d={`M ${hx - R * 0.55} ${hy - R * 0.7} C ${hx - R * 1.35} ${hy - R * 0.75} ${hx - R * 1.4} ${hy + R * 0.4} ${hx - R * 1.0} ${hy + R * 0.62} C ${hx - R * 0.75} ${hy + R * 0.5} ${hx - R * 0.6} ${hy - R * 0.1} ${hx - R * 0.3} ${hy - R * 0.6} Z`}
        fill={dark} stroke={ink} strokeWidth={OL} strokeLinejoin="round" transform={`rotate(${moving ? Math.sin(ph) * 8 : 0} ${hx - R * 0.5} ${hy - R * 0.6})`} />;
    const earR = cat
      ? <g><path d={`M ${hx + R * 0.05} ${hy - R * 0.8} L ${hx + R * 0.48} ${hy - R * 1.5} L ${hx + R * 0.85} ${hy - R * 0.5} Z`} fill={body} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
          <path d={`M ${hx + R * 0.25} ${hy - R * 0.82} L ${hx + R * 0.48} ${hy - R * 1.22} L ${hx + R * 0.66} ${hy - R * 0.68} Z`} fill={col.nose ?? "#F2A0A8"} /></g>
      : null;
    const eyes: [number, number][] = [[hx + R * 0.05, hy - R * 0.22], [hx + R * 0.52, hy - R * 0.24]];
    const muzzle = cat ? { x: hx + R * 0.62, y: hy + R * 0.3, rx: R * 0.42, ry: R * 0.3 } : { x: hx + R * 0.78, y: hy + R * 0.3, rx: R * 0.58, ry: R * 0.4 };
    return (
      <g>
        {legs.filter((l) => l.far).map((l, i) => legEl(l, i))}
        <Tube d={tail} w={cat ? lw * 0.7 : lw * 0.8} c={cat ? body : dark} ink={ink} />
        <g transform={`rotate(${tilt} ${-bl * 0.6} ${by + bh * 0.6})`}>
          <ellipse cx={0} cy={by} rx={bl} ry={bh} fill={body} stroke={ink} strokeWidth={OL} />
          <path d={`M ${-bl * 0.75} ${by + bh * 0.35} Q 0 ${by + bh * 1.15} ${bl * 0.78} ${by + bh * 0.3} Q 0 ${by + bh * 0.55} ${-bl * 0.75} ${by + bh * 0.35} Z`} fill={belly} />
          {!cat && <ellipse cx={-bl * 0.25} cy={by - bh * 0.45} rx={bl * 0.32} ry={bh * 0.42} fill={dark} />}
          {cat && [-0.5, -0.15, 0.2].map((k, i) => <path key={i} d={`M ${bl * k} ${by - bh * 0.95} q ${bl * 0.06} ${bh * 0.5} 0 ${bh * 0.8}`} fill="none" stroke={dark} strokeWidth={lw * 0.35} strokeLinecap="round" />)}
          <path d={`M ${-bl * 0.6} ${by - bh * 0.6} Q 0 ${by - bh * 1.05} ${bl * 0.55} ${by - bh * 0.7}`} fill="none" stroke="#FFFFFF" strokeOpacity={0.3} strokeWidth={lw * 0.4} strokeLinecap="round" />
        </g>
        {legs.filter((l) => !l.far).map((l, i) => legEl(l, i + 2))}
        {/* neck joins head and body */}
        <path d={`M ${bl * 0.45} ${by - bh * 0.4} Q ${hx - R * 0.3} ${hy + R * 0.2} ${hx} ${hy + R * 0.6} L ${bl * 0.8} ${by + bh * 0.4} Z`} fill={body} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
        {col.collar && <path d={`M ${hx - R * 0.98} ${hy + R * 0.62} Q ${hx - R * 0.5} ${hy + R * 1.38} ${hx + R * 0.36} ${hy + R * 1.12}`} fill="none" stroke={ink} strokeWidth={lw * 0.55 + OL * 2} strokeLinecap="round" />}
        {col.collar && <path d={`M ${hx - R * 0.98} ${hy + R * 0.62} Q ${hx - R * 0.5} ${hy + R * 1.38} ${hx + R * 0.36} ${hy + R * 1.12}`} fill="none" stroke={col.collar} strokeWidth={lw * 0.55} strokeLinecap="round" />}
        {col.collar && <circle cx={hx - R * 0.12} cy={hy + R * 1.34} r={lw * 0.36} fill="#F5C542" stroke={ink} strokeWidth={OL * 0.7} />}
        {earL}
        <circle cx={hx} cy={hy} r={R} fill={body} stroke={ink} strokeWidth={OL} />
        <path d={`M ${hx - R * 0.95} ${hy + R * 0.1} A ${R} ${R} 0 0 0 ${hx + R * 0.2} ${hy + R * 0.98} Q ${hx - R * 0.55} ${hy + R * 0.55} ${hx - R * 0.95} ${hy + R * 0.1} Z`} fill={tone(body, 0.85)} />
        {!cat && <ellipse cx={hx + R * 0.15} cy={hy - R * 0.5} rx={R * 0.35} ry={R * 0.22} fill={dark} opacity={0.9} />}
        {earR}
        <ellipse cx={muzzle.x} cy={muzzle.y} rx={muzzle.rx} ry={muzzle.ry} fill={belly} stroke={ink} strokeWidth={OL} />
        <Eyes expr={expr as Expr} eyes={eyes} r={R * (cat ? 0.3 : 0.28) * take(expr as Expr)[0]} look={look} blink={blink} ink={ink} lid={body} frame={frame}
          white={col.eye && col.eye !== "#FFFFFF" && cat ? col.eye : "#FFFFFF"} browW={R * 0.08} />
        <path d={cat ? `M ${muzzle.x + R * 0.2} ${muzzle.y - R * 0.2} l ${R * 0.16} 0 l ${-R * 0.08} ${R * 0.1} Z` : ""} fill={col.nose ?? "#F2A0A8"} stroke={ink} strokeWidth={OL * 0.6} strokeLinejoin="round" />
        {!cat && <ellipse cx={muzzle.x + muzzle.rx * 0.78} cy={muzzle.y - muzzle.ry * 0.55} rx={R * 0.17} ry={R * 0.12} fill={ink} />}
        {!cat && <ellipse cx={muzzle.x + muzzle.rx * 0.72} cy={muzzle.y - muzzle.ry * 0.68} rx={R * 0.06} ry={R * 0.035} fill="#FFFFFF" />}
        {cat && [-1, 0, 1].map((k) => (
          <g key={k} stroke={ink} strokeWidth={OL * 0.45} strokeLinecap="round">
            <path d={`M ${muzzle.x + R * 0.2} ${muzzle.y + k * R * 0.08} l ${R * 0.75} ${k * R * 0.14 - R * 0.04}`} />
            <path d={`M ${muzzle.x - R * 0.2} ${muzzle.y + k * R * 0.08} l ${-R * 0.55} ${k * R * 0.14 - R * 0.04}`} />
          </g>
        ))}
        <Talk talk={talk} expr={expr as Expr} x={muzzle.x + (cat ? R * 0.1 : R * 0.15)} y={muzzle.y + muzzle.ry * 0.45} w={R * (cat ? 0.38 : 0.5) * (1 + (take(expr as Expr)[1] - 1) * 0.6)} ink={ink} frame={frame} />
        {!cat && expr === "happy" && (
          <path d={`M ${muzzle.x + R * 0.05} ${muzzle.y + muzzle.ry * 0.8} q ${R * 0.12} ${R * (0.45 + 0.08 * Math.sin(frame * 0.7))} ${R * 0.26} 0 Z`} fill="#E5707A" stroke={ink} strokeWidth={OL * 0.6} />
        )}
      </g>
    );
  };
  return Rig;
};

export const Dog = quad(false);
export const Cat = quad(true);

export const RIGS_FAMILY: Record<string, React.FC<FamilyRigProps>> = { kid: Kid, adult: Adult, dog: Dog, cat: Cat };
