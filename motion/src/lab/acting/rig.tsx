// acting/rig.tsx: a rigged flat-2D cartoon character (same look family as the Ten Tongues chant kids in ChantR2.tsx:
// round head, big eyes, blush, rounded limbs, soft shade) with upper/lower arms and legs, head, blink and mouth.
// Drawn in code only (own work, see acting/LICENSES.md). Every frame is a pure function of (t, props).
//
// Units: feet at (0, 0), up is negative y, an adult is ~900 units tall. The character is drawn facing right; facing left
// is the same drawing mirrored. Limb angles are ABSOLUTE degrees from straight down, positive = towards the facing side
// (0 = hanging, 90 = pointing forward, 180 = straight up).
import React from "react";
import { clamp01, mix, rgba } from "../kit/core";

export type BodyType = "slim" | "regular" | "broad" | "tall" | "kid";
export type Outfit = "shirt_tie" | "suit" | "tshirt" | "hoodie" | "overalls" | "labcoat" | "dress" | "jacket"
  // round 5 period and traditional clothes: frock (1800s tailcoat + cravat), gown (long dress with a collar), robe (long plain robe)
  | "frock" | "gown" | "robe";
export type Hair = "short" | "bob" | "long" | "bun" | "bald" | "curly" | "spiky" | "headscarf" | "ponytail";
export type Look = {
  body: BodyType; skin: string; hair: Hair; hairColor: string; outfit: Outfit; top: string; bottom: string;
  shoe?: string; tie?: string; glasses?: boolean; hat?: "none" | "cap" | "hardhat" | "tophat" | "bonnet" | "kufi";
  // faceless (Islam Heritage, round 4): a plain head with no eyes, nose or mouth, the convention for respectful
  // depictions; nobody shown can be taken for a real person
  faceless?: boolean;
  helmet?: boolean;   // round 4: a clear space helmet over the head (moon set)
};

export const SKIN: Record<string, string> = {
  light: "#F7D7BC", fair: "#EFC29A", medium: "#D9A27A", tan: "#C18256", brown: "#8E5A3B", dark: "#5E3B26",
};
export const skinOf = (s: string) => (s.startsWith("#") ? s : SKIN[s] ?? SKIN.medium);

type Dims = { sh: number; tw: number; belly: number; head: number; legU: number; legL: number; torso: number; armU: number; armL: number; limb: number; leg: number };
export const dims = (b: BodyType): Dims => {
  switch (b) {
    case "slim": return { sh: 72, tw: 178, belly: 0, head: 118, legU: 190, legL: 190, torso: 285, armU: 160, armL: 148, limb: 46, leg: 56 };
    case "broad": return { sh: 104, tw: 262, belly: 34, head: 124, legU: 180, legL: 180, torso: 290, armU: 160, armL: 146, limb: 58, leg: 70 };
    case "tall": return { sh: 80, tw: 196, belly: 0, head: 118, legU: 215, legL: 215, torso: 315, armU: 178, armL: 162, limb: 48, leg: 58 };
    case "kid": return { sh: 64, tw: 168, belly: 0, head: 132, legU: 118, legL: 118, torso: 205, armU: 112, armL: 104, limb: 42, leg: 50 };
    default: return { sh: 86, tw: 214, belly: 0, head: 120, legU: 188, legL: 188, torso: 290, armU: 162, armL: 148, limb: 52, leg: 62 };
  }
};

export type Eyes = "open" | "closed" | "happy" | "wide" | "sleepy";
export type Pose = {
  bob: number; seat: number; lean: number; head: number;
  aF: [number, number]; aB: [number, number]; lF: [number, number]; lB: [number, number];
  eyes: Eyes; look: number; lookY: number; mouth: number; smile: number; brow: number;
  holdF?: string; holdB?: string; fx?: string[]; flame?: number; page?: number; sign?: string;
};

const rad = (d: number) => (d * Math.PI) / 180;
type P = [number, number];
const seg = (o: P, a: number, l: number): P => [o[0] + Math.sin(rad(a)) * l, o[1] + Math.cos(rad(a)) * l];
const pts = (p: P[]) => p.map((q) => `${q[0].toFixed(1)},${q[1].toFixed(1)}`).join(" ");

/** where the joints are for a pose (exported so attached props line up with hands and seats) */
export const joints = (look: Look, p: Pose) => {
  const D = dims(look.body);
  const standHip = -(D.legU + D.legL);
  const seatHip = -(D.legL + 12);
  const hip: P = [0, standHip + (seatHip - standHip) * p.seat + p.bob];
  const lean = rad(p.lean);
  const neck: P = [hip[0] + Math.sin(lean) * D.torso, hip[1] - Math.cos(lean) * D.torso];
  const shoulder: P = [neck[0] - 6, neck[1] + 34];
  const ha = lean + rad(p.head) * 0.5;
  const head: P = [neck[0] + Math.sin(ha) * D.head * 0.95, neck[1] - Math.cos(ha) * D.head * 0.95];
  const eF = seg(shoulder, p.aF[0], D.armU), hF = seg(eF, p.aF[1], D.armL);
  const eB = seg([shoulder[0] - 10, shoulder[1]], p.aB[0], D.armU), hB = seg(eB, p.aB[1], D.armL);
  const kF = seg(hip, p.lF[0], D.legU), fF = seg(kF, p.lF[1], D.legL);
  const kB = seg([hip[0] - 8, hip[1]], p.lB[0], D.legU), fB = seg(kB, p.lB[1], D.legL);
  return { D, hip, neck, shoulder, head, eF, hF, eB, hB, kF, fF, kB, fB };
};

// ---------------------------------------------------------------- held items (drawn at a hand, along the forearm)
export const Held: React.FC<{ item: string; at: P; ang: number; k: number; flame?: number; page?: number; t: number; text?: string }> = ({ item, at, ang, k, flame = 0, page = 0, t, text }) => {
  const tr = `translate(${at[0]} ${at[1]}) rotate(${-ang + 90}) scale(${k})`;
  switch (item) {
    case "phone":
      return (
        <g transform={`translate(${at[0]} ${at[1]}) rotate(${-ang + 180}) scale(${k})`}>
          <rect x={-26} y={-10} width={52} height={92} rx={10} fill="#1B2232" />
          <rect x={-20} y={-2} width={40} height={72} rx={5} fill={mix("#7FD3FF", "#FFFFFF", 0.3 + 0.2 * Math.sin(t * 3))} />
          <rect x={-14} y={8 + ((t * 40) % 40)} width={28} height={6} rx={3} fill={rgba("#1B2232", 0.35)} />
        </g>
      );
    case "cup":
      return (
        <g transform={`translate(${at[0]} ${at[1]}) scale(${k})`}>
          <path d="M-30 -50 L30 -50 L24 20 L-24 20 Z" fill="#F5F7FA" />
          <path d="M28 -36 q 26 4 20 26 q -6 14 -24 10" fill="none" stroke="#F5F7FA" strokeWidth={9} />
          <rect x={-30} y={-26} width={60} height={14} fill="#C0392B" />
          {[0, 1].map((i) => <path key={i} d={`M${-10 + i * 18} -62 q ${8 * Math.sin(t * 4 + i)} -18 0 -36 q ${-8 * Math.sin(t * 4 + i)} -18 0 -36`}
            fill="none" stroke={rgba("#FFFFFF", 0.55)} strokeWidth={6} strokeLinecap="round" />)}
        </g>
      );
    case "burger":
      return (
        <g transform={`translate(${at[0]} ${at[1] - 20}) scale(${k})`}>
          <path d="M-46 -8 Q -46 -52 0 -54 Q 46 -52 46 -8 Z" fill="#E0A04A" />
          {[-24, -4, 18].map((x) => <ellipse key={x} cx={x} cy={-34} rx={4} ry={2.5} fill="#FFF1C9" />)}
          <rect x={-50} y={-8} width={100} height={10} rx={5} fill="#5FB548" />
          <rect x={-48} y={2} width={96} height={16} rx={7} fill="#7A3F1D" />
          <rect x={-48} y={18} width={96} height={6} fill="#F4C430" />
          <path d="M-44 24 L44 24 Q 44 42 0 44 Q -44 42 -44 24 Z" fill="#D9913F" />
        </g>
      );
    case "book":
      return (
        <g transform={`translate(${at[0]} ${at[1]}) scale(${k})`}>
          <path d="M0 -10 L-90 -30 L-90 40 L0 60 Z" fill="#F5F7FA" stroke="#2E86DE" strokeWidth={8} />
          <path d="M0 -10 L90 -30 L90 40 L0 60 Z" fill="#FFFFFF" stroke="#2E86DE" strokeWidth={8} />
          {[0, 1, 2].map((i) => <line key={i} x1={14} y1={-4 + i * 18} x2={74} y2={-16 + i * 18} stroke="#9AA6BB" strokeWidth={5} />)}
          {page > 0 ? <path d={`M0 -10 L${90 - 180 * page} -30 L${90 - 180 * page} 40 L0 60 Z`} fill="#EEF3FA" stroke="#2E86DE" strokeWidth={5} /> : null}
        </g>
      );
    case "newspaper":   // a broadsheet held open in both hands
      return (
        <g transform={`translate(${at[0] + 10} ${at[1] + 70}) scale(${k}) rotate(${2 * Math.sin(t * 2)})`}>
          <path d="M0 -130 L-120 -150 L-120 60 L0 80 Z" fill="#E6D5AC" stroke="#8C7B5C" strokeWidth={5} /><path d="M0 -130 L120 -150 L120 60 L0 80 Z" fill="#F3E6C6" stroke="#8C7B5C" strokeWidth={5} />
          <path d="M14 -104 L106 -120 L106 -90 L14 -74 Z M-14 -104 L-106 -120 L-106 -90 L-14 -74 Z" fill="#4A3214" />
          {[0, 1, 2, 3, 4].map((i) => <path key={i} d={`M14 ${-52 + i * 22} L106 ${-68 + i * 22} M-14 ${-52 + i * 22} L-106 ${-68 + i * 22}`} stroke="#8C7B5C" strokeWidth={6} />)}
        </g>
      );
    case "sign":   // a placard on a pole; the character may be mirrored, so the text is drawn by Character
      return (
        <g transform={`translate(${at[0]} ${at[1]})`}>
          <rect x={-8} y={-260} width={16} height={330} fill="#8B5A2B" />
          <rect x={-150} y={-420} width={300} height={170} rx={10} fill="#F3E6C6" stroke="#B03A2E" strokeWidth={12} />
        </g>
      );
    case "box":
      return (
        <g transform={`translate(${at[0]} ${at[1]}) scale(${k})`}>
          <rect x={-90} y={-150} width={180} height={150} rx={8} fill="#C8915A" />
          <rect x={-90} y={-150} width={180} height={30} fill="#B07A45" />
          <rect x={-14} y={-150} width={28} height={150} fill="#E6C08A" />
        </g>
      );
    case "pen":
      return <g transform={tr}><rect x={-6} y={-70} width={12} height={80} rx={5} fill="#2E86DE" /><path d="M-6 10 L0 26 L6 10 Z" fill="#1B2232" /></g>;
    case "match":
      return (
        <g transform={tr}>
          <rect x={-5} y={-80} width={10} height={86} rx={3} fill="#E8C48A" />
          <ellipse cx={0} cy={-84} rx={11} ry={15} fill="#C0392B" />
          {flame > 0 ? (
            <g transform={`translate(0 -96) scale(${flame * (1 + 0.12 * Math.sin(t * 23))})`}>
              <path d="M0 -70 C 28 -40 26 -6 0 4 C -26 -6 -28 -40 0 -70 Z" fill="#FF9F1C" />
              <path d="M0 -40 C 14 -24 12 -4 0 2 C -12 -4 -14 -24 0 -40 Z" fill="#FFE66D" />
            </g>
          ) : null}
        </g>
      );
    case "matchbox":
      return (
        <g transform={`translate(${at[0]} ${at[1]}) scale(${k})`}>
          <rect x={-70} y={-40} width={140} height={80} rx={8} fill="#2E86DE" />
          <rect x={-70} y={-40} width={140} height={22} fill="#6B3E26" />
          {[-50, -30, -10, 10, 30, 50].map((x) => <circle key={x} cx={x} cy={-29} r={3} fill="#3D2416" />)}
          <circle cx={0} cy={10} r={16} fill="#FFD166" />
        </g>
      );
    case "flask":
      return (
        <g transform={`translate(${at[0]} ${at[1]}) scale(${k})`}>
          <path d="M-16 -110 L16 -110 L16 -60 L56 20 Q 60 34 46 34 L-46 34 Q -60 34 -56 20 L-16 -60 Z" fill={rgba("#DCEBFF", 0.85)} stroke="#F5F7FA" strokeWidth={6} />
          <path d={`M-44 ${4 + 3 * Math.sin(t * 5)} L44 ${4 - 3 * Math.sin(t * 5)} L52 26 L-52 26 Z`} fill="#3DDC84" />
          {[0, 1, 2].map((i) => <circle key={i} cx={-20 + i * 20} cy={-10 - ((t * 60 + i * 20) % 60)} r={6} fill={rgba("#FFFFFF", 0.7)} />)}
        </g>
      );
    case "knife":
      return <g transform={tr}><rect x={-7} y={-40} width={14} height={46} rx={5} fill="#3A2A1E" /><path d="M-6 -40 L6 -40 L4 -130 Q 0 -140 -6 -128 Z" fill="#D8DEE8" stroke="#9AA6BB" strokeWidth={3} /></g>;
    case "spoon":
      return <g transform={tr}><rect x={-6} y={-120} width={12} height={130} rx={5} fill="#A0703F" /><ellipse cx={0} cy={-130} rx={18} ry={26} fill="#A0703F" /></g>;
    case "tool":
      return <g transform={tr}><rect x={-8} y={-90} width={16} height={90} rx={6} fill="#7A8699" /><rect x={-34} y={-120} width={68} height={36} rx={8} fill="#4A5568" /></g>;
    case "watch":
      return <g transform={`translate(${at[0]} ${at[1]})`}><circle cx={0} cy={0} r={22 * k} fill="#F5F7FA" stroke="#1B2232" strokeWidth={7 * k} />
        <line x1={0} y1={0} x2={Math.sin(t * 6) * 14 * k} y2={-Math.cos(t * 6) * 14 * k} stroke="#E03E3E" strokeWidth={4 * k} strokeLinecap="round" /></g>;
    case "briefcase":
      return (
        <g transform={`translate(${at[0]} ${at[1]}) scale(${k})`}>
          <path d="M-24 0 v-14 h48 v14" fill="none" stroke="#3D2416" strokeWidth={8} />
          <rect x={-70} y={0} width={140} height={96} rx={12} fill="#6B3E26" />
          <rect x={-70} y={34} width={140} height={8} fill="#3D2416" />
        </g>
      );
    default:
      return null;
  }
};

// ---------------------------------------------------------------- the character
export const Character: React.FC<{ look: Look; pose: Pose; x: number; y: number; s: number; face: 1 | -1; t: number; accent: string; shadow?: boolean }> = ({
  look, pose: p, x, y, s, face, t, accent, shadow = true,
}) => {
  const J = joints(look, p);
  const D = J.D;
  const skin = skinOf(look.skin), skinD = mix(skin, "#3A1E10", 0.22);
  const top = look.top, topD = mix(top, "#0B1220", 0.25);
  const bot = look.bottom, botD = mix(bot, "#0B1220", 0.25);
  const shoe = look.shoe ?? "#2B2B33";
  const shortSleeve = look.outfit === "tshirt" || look.outfit === "overalls";
  const kidShorts = look.body === "kid" && look.outfit !== "dress" && look.outfit !== "robe" && look.outfit !== "gown" && look.outfit !== "frock";
  const longWear = look.outfit === "robe" || look.outfit === "gown";
  const dress = look.outfit === "dress" || (longWear && p.seat < 0.5);
  const frock = look.outfit === "frock";
  const R = D.head;
  const hd = J.head;
  const headRot = p.head * 0.6 + p.lean * 0.3;
  const limb = (a: P, b: P, c: P, col1: string, col2: string, w: number) => (
    <g>
      <polyline points={pts([a, b])} fill="none" stroke={col1} strokeWidth={w} strokeLinecap="round" />
      <polyline points={pts([b, c])} fill="none" stroke={col2} strokeWidth={w * 0.94} strokeLinecap="round" />
      <circle cx={b[0]} cy={b[1]} r={w * 0.47} fill={col1} />
    </g>
  );
  const foot = (k: P, f: P, lowA: number, col: string) => {
    const r = rad(lowA);
    const fx = f[0] + Math.cos(r) * 24, fy = f[1] - Math.sin(r) * 24 + 4;
    return <ellipse cx={fx} cy={fy} rx={D.leg * 0.95} ry={D.leg * 0.42} fill={col} transform={`rotate(${-lowA} ${fx} ${fy})`} />;
  };
  const blinkNow = p.eyes === "open" && ((Math.floor(t * 30) + Math.round(x)) % 113) < 4;
  const eyes: Eyes = blinkNow ? "closed" : p.eyes;
  const ex = [-R * 0.08, R * 0.46], ey = -R * 0.02;
  const hair = look.hairColor;
  const hand = (h: P, c = skin) => <circle cx={h[0]} cy={h[1]} r={D.limb * 0.62} fill={c} />;
  const holdAng = (e: P, h: P) => (Math.atan2(h[0] - e[0], h[1] - e[1]) * 180) / Math.PI;
  const torsoTop = J.neck[1] - 6, torsoBot = J.hip[1] + 24;
  const tw = D.tw;
  const leanDeg = p.lean;
  return (
    <g transform={`translate(${x} ${y}) scale(${s * face} ${s})`}>
      {shadow ? <ellipse cx={0} cy={4} rx={150 + D.belly} ry={24} fill="#000" opacity={0.22} /> : null}
      {/* back hair (long styles hang behind the body) */}
      {look.hair === "long" || look.hair === "headscarf" ? (
        <g transform={`rotate(${headRot} ${hd[0]} ${hd[1]})`}>
          <path d={`M${hd[0] - R * 1.02} ${hd[1]} Q ${hd[0] - R * 1.15} ${hd[1] + R * 1.5} ${hd[0] - R * 0.5} ${hd[1] + R * 1.75} L ${hd[0] + R * 0.2} ${hd[1] + R * 1.5} L ${hd[0] + R * 0.3} ${hd[1]} Z`}
            fill={look.hair === "headscarf" ? hair : mix(hair, "#000", 0.12)} />
        </g>
      ) : null}
      {/* back arm + back leg (darker: they are further away) */}
      {limb([J.shoulder[0] - 10, J.shoulder[1]], J.eB, J.hB, topD, shortSleeve ? skinD : topD, D.limb)}
      {hand(J.hB, skinD)}
      {p.holdB ? <Held item={p.holdB} at={J.hB} ang={holdAng(J.eB, J.hB)} k={look.body === "kid" ? 0.75 : 1} t={t} flame={p.flame} page={p.page} /> : null}
      {limb([J.hip[0] - 8, J.hip[1]], J.kB, J.fB, dress ? skinD : botD, kidShorts || dress ? skinD : botD, D.leg)}
      {foot(J.kB, J.fB, p.lB[1], mix(shoe, "#000", 0.25))}
      {limb(J.hip, J.kF, J.fF, dress ? skin : bot, kidShorts || dress ? skin : bot, D.leg)}
      {foot(J.kF, J.fF, p.lF[1], shoe)}
      {/* torso */}
      <g transform={`rotate(${leanDeg} ${J.hip[0]} ${J.hip[1]})`}>
        {(() => {
          const L = D.torso;   // unrotated torso length (the group is rotated by the lean)
          const yt = J.hip[1] - L - 6, yb = J.hip[1] + 24;
          const x0 = J.hip[0] - tw / 2;
          const coatLen = look.outfit === "labcoat" ? 150 : longWear && dress ? D.legU + D.legL - 70 : dress ? 170 : 0, flare = look.outfit === "gown" ? 70 : 30;
          const sway = longWear ? 14 * Math.sin(rad(p.lF[0]) * 3) : 0;
          return (
            <g>
              {dress ? <path d={`M${x0 + 10} ${yb - 60} L${x0 - flare + sway} ${yb + coatLen} Q ${x0 + tw / 2 + sway} ${yb + coatLen + 18} ${x0 + tw + flare + sway} ${yb + coatLen} L${x0 + tw - 10} ${yb - 60} Z`} fill={top} /> : null}
              {look.outfit === "labcoat" ? <path d={`M${x0} ${yb - 40} L${x0 - 10} ${yb + coatLen} L${x0 + tw + 10} ${yb + coatLen} L${x0 + tw} ${yb - 40} Z`} fill="#F5F7FA" /> : null}
              <rect x={x0} y={yt} width={tw} height={yb - yt} rx={tw * 0.36} fill={look.outfit === "labcoat" ? "#F5F7FA" : look.outfit === "overalls" ? top : look.outfit === "suit" || look.outfit === "jacket" ? top : top} />
              {D.belly ? <ellipse cx={J.hip[0] + tw * 0.28} cy={yb - (yb - yt) * 0.38} rx={D.belly * 2.2} ry={(yb - yt) * 0.33} fill={look.outfit === "labcoat" ? "#F5F7FA" : top} /> : null}
              {frock ? <path d={`M${x0} ${yb - 60} L${x0 - 26} ${yb + 190} L${x0 + tw * 0.42} ${yb + 170} L${x0 + tw * 0.5} ${yb - 60} Z`} fill={topD} /> : null}
              {/* shade on the far side */}
              <rect x={x0} y={yt + 20} width={tw * 0.22} height={yb - yt - 40} rx={tw * 0.11} fill="#000" opacity={0.12} />
              {look.outfit === "shirt_tie" || look.outfit === "suit" || look.outfit === "labcoat" ? (
                <g>
                  {look.outfit !== "shirt_tie" ? <path d={`M${J.hip[0] + 10} ${yt + 4} L${J.hip[0] + 62} ${yt + 4} L${J.hip[0] + 36} ${yt + 120} Z`} fill={look.outfit === "labcoat" ? "#DCE6F2" : "#F5F7FA"} /> : null}
                  <path d={`M${J.hip[0] + 26} ${yt + 12} L${J.hip[0] + 46} ${yt + 12} L${J.hip[0] + 52} ${yt + 150} L${J.hip[0] + 36} ${yt + 172} L${J.hip[0] + 20} ${yt + 150} Z`}
                    fill={look.tie ?? accent} />
                  <path d={`M${J.hip[0] + 4} ${yt - 4} L${J.hip[0] + 36} ${yt + 26} L${J.hip[0] + 68} ${yt - 4}`} fill="none" stroke={look.outfit === "shirt_tie" ? mix(top, "#FFFFFF", 0.6) : "#F5F7FA"} strokeWidth={12} strokeLinejoin="round" />
                  {look.outfit === "suit" ? <rect x={x0} y={yb - 40} width={tw} height={40} rx={18} fill={topD} /> : null}
                </g>
              ) : null}
              {frock ? (   // waistcoat, two rows of buttons, white cravat
                <g>
                  <path d={`M${J.hip[0] + 4} ${yt + 6} L${J.hip[0] + tw * 0.46} ${yt + 40} L${J.hip[0] + tw * 0.42} ${yb - 14} L${J.hip[0] + 10} ${yb - 14} Z`} fill="#D9C3A0" />
                  {[0, 1, 2, 3].map((i) => <circle key={i} cx={J.hip[0] + tw * 0.2} cy={yt + 110 + i * 44} r={7} fill="#5A3A22" />)}
                  <path d={`M${J.hip[0] + 2} ${yt - 8} L${J.hip[0] + 74} ${yt - 8} L${J.hip[0] + 66} ${yt + 36} L${J.hip[0] + 40} ${yt + 84} L${J.hip[0] + 14} ${yt + 36} Z`} fill="#FFFFFF" stroke="#C9CFD9" strokeWidth={4} />
                </g>
              ) : null}
              {look.outfit === "gown" ? <path d={`M${x0 + 8} ${yt + 20} Q ${J.hip[0] + 20} ${yt + 90} ${x0 + tw - 4} ${yt + 18} L${J.hip[0] + 50} ${yt - 8} H${J.hip[0] - 30} Z`} fill="#FFFFFF" opacity={0.92} /> : null}
              {look.outfit === "gown" ? <rect x={x0 + 4} y={yb - 74} width={tw - 8} height={26} rx={12} fill={topD} /> : null}
              {look.outfit === "robe" ? <path d={`M${J.hip[0] + 34} ${yt + 6} V ${yb + (dress ? coatLen - 30 : 0)}`} stroke={mix(top, "#FFFFFF", 0.45)} strokeWidth={12} strokeLinecap="round" /> : null}
              {look.outfit === "overalls" ? (
                <g>
                  <rect x={x0 + 26} y={yt + (yb - yt) * 0.42} width={tw - 52} height={(yb - yt) * 0.58} rx={20} fill={bot} />
                  <rect x={x0 + 40} y={yt + 10} width={22} height={(yb - yt) * 0.45} fill={bot} />
                  <rect x={x0 + tw - 62} y={yt + 10} width={22} height={(yb - yt) * 0.45} fill={bot} />
                  <rect x={J.hip[0] - 30} y={yt + (yb - yt) * 0.5} width={60} height={44} rx={8} fill={botD} />
                </g>
              ) : null}
              {look.outfit === "hoodie" ? <rect x={J.hip[0] - 50} y={yb - 110} width={120} height={60} rx={20} fill={topD} /> : null}
              {look.outfit === "jacket" ? <rect x={J.hip[0] + 30} y={yt + 10} width={10} height={yb - yt - 20} fill={topD} /> : null}
              {!dress && look.outfit !== "overalls" && look.outfit !== "labcoat" && !frock && !longWear ? <rect x={x0 + 6} y={yb - 26} width={tw - 12} height={26} rx={10} fill={bot} /> : null}
            </g>
          );
        })()}
      </g>
      {/* neck + head */}
      <rect x={J.neck[0] - 26} y={J.neck[1] - 30} width={52} height={60} rx={20} fill={skinD} />
      <g transform={`rotate(${headRot} ${hd[0]} ${hd[1]})`}>
        {look.outfit === "hoodie" ? <path d={`M${hd[0] - R * 1.05} ${hd[1] + R * 0.6} Q ${hd[0] - R * 1.2} ${hd[1] - R * 1.0} ${hd[0]} ${hd[1] - R * 1.15} L ${hd[0] - R * 0.2} ${hd[1] + R * 0.9} Z`} fill={topD} /> : null}
        <circle cx={hd[0] - R * 0.72} cy={hd[1] + R * 0.1} r={R * 0.2} fill={skinD} />
        <circle cx={hd[0]} cy={hd[1]} r={R} fill={skin} />
        <path d={`M${hd[0] - R} ${hd[1]} A ${R} ${R} 0 0 0 ${hd[0] - R * 0.1} ${hd[1] + R} A ${R * 1.2} ${R * 1.2} 0 0 1 ${hd[0] - R} ${hd[1]} Z`} fill={skinD} opacity={0.45} />
        {/* nose */}
        {look.faceless ? null : <ellipse cx={hd[0] + R * 0.86} cy={hd[1] + R * 0.18} rx={R * 0.16} ry={R * 0.13} fill={skinD} />}
        {/* hair */}
        <HairShape style={look.hair} c={hair} cx={hd[0]} cy={hd[1]} R={R} />
        {look.hat === "cap" ? (
          <g><path d={`M${hd[0] - R * 0.98} ${hd[1] - R * 0.3} Q ${hd[0] - R} ${hd[1] - R * 1.2} ${hd[0] + R * 0.1} ${hd[1] - R * 1.08} Q ${hd[0] + R * 0.9} ${hd[1] - R} ${hd[0] + R * 0.98} ${hd[1] - R * 0.36} Z`} fill={accent} />
            <rect x={hd[0] + R * 0.3} y={hd[1] - R * 0.46} width={R * 1.05} height={R * 0.2} rx={R * 0.1} fill={mix(accent, "#000", 0.25)} /></g>
        ) : look.hat === "hardhat" ? (
          <g><path d={`M${hd[0] - R * 1.02} ${hd[1] - R * 0.28} Q ${hd[0] - R} ${hd[1] - R * 1.3} ${hd[0]} ${hd[1] - R * 1.24} Q ${hd[0] + R} ${hd[1] - R * 1.3} ${hd[0] + R * 1.02} ${hd[1] - R * 0.28} Z`} fill="#FFC300" />
            <rect x={hd[0] - R * 1.2} y={hd[1] - R * 0.4} width={R * 2.4} height={R * 0.2} rx={R * 0.1} fill="#E0A800" /></g>
        ) : look.hat === "tophat" ? (
          <g><path d={`M${hd[0] - R * 0.78} ${hd[1] - R * 0.62} L${hd[0] - R * 0.84} ${hd[1] - R * 1.72} Q ${hd[0]} ${hd[1] - R * 1.86} ${hd[0] + R * 0.84} ${hd[1] - R * 1.72} L${hd[0] + R * 0.78} ${hd[1] - R * 0.62} Z`} fill="#22232B" />
            <rect x={hd[0] - R * 0.8} y={hd[1] - R * 0.92} width={R * 1.6} height={R * 0.22} fill="#8E2C3A" /><rect x={hd[0] - R * 1.2} y={hd[1] - R * 0.74} width={R * 2.4} height={R * 0.18} rx={R * 0.09} fill="#22232B" /></g>
        ) : look.hat === "bonnet" ? (
          <path d={`M${hd[0] + R * 0.5} ${hd[1] - R * 1.18} Q ${hd[0] - R * 1.3} ${hd[1] - R * 1.5} ${hd[0] - R * 1.16} ${hd[1] + R * 0.5} Q ${hd[0] - R * 0.5} ${hd[1] + R * 0.9} ${hd[0] - R * 0.2} ${hd[1] + R * 1.04} Q ${hd[0] - R * 0.75} ${hd[1] + R * 0.1} ${hd[0] - R * 0.35} ${hd[1] - R * 0.5} Q ${hd[0]} ${hd[1] - R * 0.86} ${hd[0] + R * 0.86} ${hd[1] - R * 0.76} Z`} fill="#F3E6C6" stroke="#D3BE8E" strokeWidth={R * 0.05} />
        ) : look.hat === "kufi" ? (
          <g><path d={`M${hd[0] - R * 0.98} ${hd[1] - R * 0.4} Q ${hd[0] - R * 0.95} ${hd[1] - R * 1.2} ${hd[0]} ${hd[1] - R * 1.22} Q ${hd[0] + R * 0.95} ${hd[1] - R * 1.2} ${hd[0] + R * 0.98} ${hd[1] - R * 0.4} Q ${hd[0]} ${hd[1] - R * 0.62} ${hd[0] - R * 0.98} ${hd[1] - R * 0.4} Z`} fill="#F7F3E8" />
            <path d={`M${hd[0] - R * 0.97} ${hd[1] - R * 0.5} Q ${hd[0]} ${hd[1] - R * 0.74} ${hd[0] + R * 0.97} ${hd[1] - R * 0.5}`} stroke="#CDBE98" strokeWidth={R * 0.07} fill="none" /></g>
        ) : null}
        {/* eyes */}
        {look.faceless ? null : ex.map((xx, i) => {
          const cx = hd[0] + xx, cy = hd[1] + ey;
          const browY = cy - R * 0.34 - 10 * p.brow;
          return (
            <g key={i}>
              {eyes === "closed" ? <path d={`M${cx - R * 0.16} ${cy + 4} Q ${cx} ${cy + R * 0.1} ${cx + R * 0.16} ${cy + 4}`} stroke="#0B1220" strokeWidth={R * 0.07} fill="none" strokeLinecap="round" />
                : eyes === "happy" ? <path d={`M${cx - R * 0.17} ${cy + 8} Q ${cx} ${cy - R * 0.2} ${cx + R * 0.17} ${cy + 8}`} stroke="#0B1220" strokeWidth={R * 0.075} fill="none" strokeLinecap="round" />
                  : (
                    <g>
                      <ellipse cx={cx} cy={cy} rx={R * (eyes === "wide" ? 0.2 : 0.17)} ry={R * (eyes === "wide" ? 0.25 : eyes === "sleepy" ? 0.11 : 0.21)} fill="#FFFFFF" />
                      <circle cx={cx + R * 0.06 * (1 + p.look)} cy={cy + R * 0.05 * (1 + p.lookY) - (eyes === "sleepy" ? -2 : 0)} r={R * (eyes === "wide" ? 0.09 : 0.105)} fill="#0B1220" />
                      <circle cx={cx + R * 0.09 * (1 + p.look)} cy={cy - R * 0.02 + R * 0.05 * p.lookY} r={R * 0.035} fill="#FFFFFF" />
                      {eyes === "sleepy" ? <rect x={cx - R * 0.2} y={cy - R * 0.24} width={R * 0.4} height={R * 0.16} fill={skin} /> : null}
                    </g>
                  )}
              <rect x={cx - R * 0.16} y={browY - R * 0.05} width={R * 0.32} height={R * 0.085} rx={R * 0.04} fill={look.hair === "bald" ? skinD : hair}
                transform={`rotate(${(i ? 1 : -1) * 10 * Math.min(0, p.brow)} ${cx} ${browY})`} />
              {look.glasses ? <circle cx={cx} cy={cy} r={R * 0.25} fill="none" stroke="#1B2232" strokeWidth={R * 0.05} /> : null}
            </g>
          );
        })}
        {look.glasses && !look.faceless ? <line x1={hd[0] + ex[0] + R * 0.25} y1={hd[1] + ey} x2={hd[0] + ex[1] - R * 0.25} y2={hd[1] + ey} stroke="#1B2232" strokeWidth={R * 0.05} /> : null}
        {look.faceless ? null : <ellipse cx={hd[0] + R * 0.62} cy={hd[1] + R * 0.36} rx={R * 0.16} ry={R * 0.1} fill="#F0647A" opacity={0.45} />}
        {/* mouth: open amount + smile */}
        {look.faceless ? null : (() => {
          const mx = hd[0] + R * 0.3, my = hd[1] + R * 0.5;
          const w = R * 0.24;
          if (p.mouth > 0.1) {
            const o = R * 0.32 * p.mouth;
            return (
              <g>
                <path d={`M${mx - w} ${my} Q ${mx} ${my - 4 - 6 * p.smile} ${mx + w} ${my} Q ${mx + w * 0.9} ${my + o} ${mx} ${my + o + 4} Q ${mx - w * 0.9} ${my + o} ${mx - w} ${my} Z`} fill="#5A1A22" />
                <ellipse cx={mx} cy={my + o * 0.65} rx={w * 0.5} ry={Math.max(2, o * 0.28)} fill="#E86A7A" />
              </g>
            );
          }
          return <path d={`M${mx - w} ${my - 4 * p.smile} Q ${mx} ${my + R * 0.2 * p.smile} ${mx + w} ${my - 4 * p.smile}`} stroke="#5A1A22" strokeWidth={R * 0.07} fill="none" strokeLinecap="round" />;
        })()}
        {look.helmet ? <g><circle cx={hd[0]} cy={hd[1]} r={R * 1.32} fill="#BFE6FF" opacity={0.22} stroke="#E8F1FA" strokeWidth={R * 0.09} />
          <path d={`M${hd[0] - R * 0.8} ${hd[1] - R * 0.7} Q ${hd[0] - R * 0.2} ${hd[1] - R * 1.2} ${hd[0] + R * 0.5} ${hd[1] - R * 1.0}`} stroke="#FFFFFF" strokeWidth={R * 0.1} fill="none" opacity={0.7} strokeLinecap="round" /></g> : null}
      </g>
      {/* front arm (and what it holds) */}
      {p.holdF === "box" ? <Held item="box" at={[(J.hF[0] + J.hB[0]) / 2 + 20, (J.hF[1] + J.hB[1]) / 2 + 40]} ang={0} k={look.body === "kid" ? 0.7 : 1} t={t} /> : null}
      {limb(J.shoulder, J.eF, J.hF, top === "#F5F7FA" && look.outfit === "labcoat" ? "#F5F7FA" : look.outfit === "labcoat" ? "#F5F7FA" : top, shortSleeve ? skin : look.outfit === "labcoat" ? "#F5F7FA" : top, D.limb)}
      {p.holdF && p.holdF !== "box" && p.holdF !== "watch" ? <Held item={p.holdF} at={J.hF} ang={holdAng(J.eF, J.hF)} k={look.body === "kid" ? 0.75 : 1} t={t} flame={p.flame} page={p.page} /> : null}
      {hand(J.hF)}
      {p.holdF === "sign" && p.sign ? <text transform={`translate(${J.hF[0]} ${J.hF[1] - 312}) scale(${face} 1)`} textAnchor="middle" fontFamily="Poppins ExtraBold" fontWeight={800} fontSize={Math.min(110, 400 / Math.max(2, p.sign.length))} fill="#23407A">{p.sign}</text> : null}
      {p.holdF === "watch" ? <Held item="watch" at={[J.hF[0] - (J.hF[0] - J.eF[0]) * 0.22, J.hF[1] - (J.hF[1] - J.eF[1]) * 0.22]} ang={0} k={1.3} t={t} /> : null}
      {(p.fx ?? []).map((k) => <Fx key={k} kind={k} at={[hd[0], hd[1]]} R={R} t={t} accent={accent} />)}
    </g>
  );
};

const HairShape: React.FC<{ style: Hair; c: string; cx: number; cy: number; R: number }> = ({ style, c, cx, cy, R }) => {
  const cap = `M${cx - R * 1.02} ${cy + R * 0.1} Q ${cx - R * 1.1} ${cy - R * 1.15} ${cx + R * 0.05} ${cy - R * 1.08} Q ${cx + R * 0.95} ${cy - R * 1.02} ${cx + R * 1.0} ${cy - R * 0.25} Q ${cx + R * 0.55} ${cy - R * 0.62} ${cx + R * 0.05} ${cy - R * 0.55} Q ${cx - R * 0.45} ${cy - R * 0.5} ${cx - R * 0.6} ${cy - R * 0.05} Z`;
  switch (style) {
    case "bald":
      return <path d={`M${cx - R * 0.98} ${cy - R * 0.05} Q ${cx - R * 1.02} ${cy - R * 0.45} ${cx - R * 0.8} ${cy - R * 0.55} L ${cx - R * 0.62} ${cy - R * 0.1} Z`} fill={c} />;
    case "spiky":
      return <path d={`M${cx - R * 1.02} ${cy + R * 0.05} L ${cx - R * 1.15} ${cy - R * 0.8} L ${cx - R * 0.6} ${cy - R * 0.95} L ${cx - R * 0.5} ${cy - R * 1.35} L ${cx - R * 0.05} ${cy - R * 1.05} L ${cx + R * 0.25} ${cy - R * 1.4} L ${cx + R * 0.5} ${cy - R * 1.0} L ${cx + R * 1.05} ${cy - R * 1.05} L ${cx + R * 1.0} ${cy - R * 0.3} Q ${cx + R * 0.4} ${cy - R * 0.6} ${cx - R * 0.55} ${cy - R * 0.05} Z`} fill={c} />;
    case "curly":
      return (
        <g fill={c}>
          {[[-0.85, -0.3], [-0.75, -0.75], [-0.35, -1.0], [0.1, -1.05], [0.55, -0.9], [0.88, -0.5], [-0.95, 0.15]].map(([a, b], i) => <circle key={i} cx={cx + R * a} cy={cy + R * b} r={R * 0.38} />)}
        </g>
      );
    case "bob":
      return <path d={`M${cx - R * 1.08} ${cy + R * 0.65} Q ${cx - R * 1.2} ${cy - R * 1.2} ${cx + R * 0.05} ${cy - R * 1.1} Q ${cx + R * 1.05} ${cy - R * 1.05} ${cx + R * 1.04} ${cy - R * 0.1} Q ${cx + R * 0.5} ${cy - R * 0.6} ${cx - R * 0.1} ${cy - R * 0.62} Q ${cx - R * 0.5} ${cy - R * 0.2} ${cx - R * 0.5} ${cy + R * 0.65} Z`} fill={c} />;
    case "bun":
      return <g fill={c}><circle cx={cx - R * 0.55} cy={cy - R * 0.95} r={R * 0.38} /><path d={cap} /></g>;
    case "ponytail":
      return <g fill={c}><path d={`M${cx - R * 0.9} ${cy - R * 0.5} Q ${cx - R * 1.7} ${cy - R * 0.2} ${cx - R * 1.35} ${cy + R * 0.9} Q ${cx - R * 1.1} ${cy + R * 0.1} ${cx - R * 0.8} ${cy - R * 0.1} Z`} /><path d={cap} /></g>;
    case "long":
      return <path d={`M${cx - R * 1.05} ${cy + R * 0.4} Q ${cx - R * 1.15} ${cy - R * 1.2} ${cx + R * 0.05} ${cy - R * 1.1} Q ${cx + R * 1.0} ${cy - R * 1.05} ${cx + R * 1.02} ${cy - R * 0.15} Q ${cx + R * 0.5} ${cy - R * 0.62} ${cx - R * 0.05} ${cy - R * 0.6} Q ${cx - R * 0.45} ${cy - R * 0.3} ${cx - R * 0.55} ${cy + R * 0.4} Z`} fill={c} />;
    case "headscarf":
      return <path d={`M${cx - R * 1.12} ${cy + R * 0.9} Q ${cx - R * 1.3} ${cy - R * 1.3} ${cx + R * 0.1} ${cy - R * 1.18} Q ${cx + R * 1.15} ${cy - R * 1.1} ${cx + R * 1.1} ${cy - R * 0.1} Q ${cx + R * 1.05} ${cy + R * 0.8} ${cx + R * 0.7} ${cy + R * 1.0} Q ${cx + R * 1.0} ${cy + R * 0.3} ${cx + R * 0.9} ${cy - R * 0.4} Q ${cx + R * 0.3} ${cy - R * 0.85} ${cx - R * 0.4} ${cy - R * 0.6} Q ${cx - R * 0.7} ${cy + R * 0.2} ${cx - R * 0.6} ${cy + R * 0.9} Z`} fill={c} />;
    default:
      return <path d={cap} fill={c} />;
  }
};

// ---------------------------------------------------------------- small effects drawn near the head
const Fx: React.FC<{ kind: string; at: P; R: number; t: number; accent: string }> = ({ kind, at, R, t, accent }) => {
  const [x, y] = at;
  if (kind === "zzz")
    return (
      <g fontFamily="Poppins ExtraBold" fontWeight={800} fill="#F5F7FA" stroke="#0B1220" strokeWidth={8} paintOrder="stroke">
        {[0, 1, 2].map((i) => {
          const u = ((t * 0.6 + i / 3) % 1);
          return <text key={i} x={x + R * (0.8 + u * 1.2)} y={y - R * (0.9 + u * 1.6)} fontSize={R * (0.4 + 0.3 * u)} opacity={clamp01(1.4 - u * 1.4)}>Z</text>;
        })}
      </g>
    );
  if (kind === "sweat") {
    const u = (t * 0.9) % 1;
    return <path d={`M${x - R * 0.9} ${y - R * 0.6 + u * R * 0.8} q 14 22 0 32 q -14 -10 0 -32 Z`} fill="#7FD3FF" opacity={1 - u} />;
  }
  if (kind === "tears") {
    return (
      <g>
        {[-0.1, 0.5].map((ex) => <path key={ex} d={`M${x + R * ex} ${y + R * 0.16} q ${R * 0.05} ${R * 0.35} 0 ${R * 0.75}`} stroke="#7FD3FF" strokeWidth={R * 0.1} fill="none" opacity={0.75} strokeLinecap="round" />)}
        {[0, 1, 2, 3].map((i) => {   // round 5: tears from both eyes, big enough to read on a phone
          const u = ((t * 0.9 + i * 0.27) % 1);
          return <path key={i} d={`M${x + R * (i % 2 ? 0.5 : -0.1)} ${y + R * (0.14 + u * 1.15)} q ${R * 0.17} ${R * 0.24} 0 ${R * 0.34} q ${-R * 0.17} ${-R * 0.1} 0 ${-R * 0.34} Z`} fill="#7FD3FF" stroke="#2E86DE" strokeWidth={4} opacity={1 - u * 0.7} />;
        })}
      </g>
    );
  }
  if (kind === "buzz")
    return <g>{[-1, 1].map((s) => [0, 1].map((i) => <path key={`${s}${i}`} d={`M${x + s * (R * 1.2 + i * 34)} ${y + R * 3.2} q ${s * 22} 40 0 80`} fill="none" stroke={accent} strokeWidth={14} strokeLinecap="round" opacity={0.5 + 0.5 * Math.sin(t * 20 - i * 2)} />))}</g>;
  if (kind === "question")
    return <text x={x + R * 0.7} y={y - R * 1.3 - 10 * Math.sin(t * 4)} fontFamily="Poppins ExtraBold" fontWeight={800} fontSize={R * 0.9} fill={accent} stroke="#0B1220" strokeWidth={10} paintOrder="stroke">?</text>;
  if (kind === "exclaim")
    return <text x={x + R * 0.8} y={y - R * 1.25} fontFamily="Poppins ExtraBold" fontWeight={800} fontSize={R * (0.9 + 0.1 * Math.sin(t * 12))} fill={accent} stroke="#0B1220" strokeWidth={10} paintOrder="stroke">!</text>;
  if (kind === "sparkle")
    return (
      <g>
        {[0, 1, 2, 3, 4].map((i) => {
          const a = (i / 5) * Math.PI * 2 + t * 1.5, r = R * (1.5 + 0.25 * Math.sin(t * 6 + i));
          return <path key={i} d="M0 -18 L5 -5 L18 0 L5 5 L0 18 L-5 5 L-18 0 L-5 -5 Z" fill={i % 2 ? accent : "#FFE66D"} transform={`translate(${x + Math.cos(a) * r} ${y - R * 0.6 + Math.sin(a) * r * 0.7}) scale(${1.2 + 0.4 * Math.sin(t * 8 + i)})`} />;
        })}
      </g>
    );
  if (kind === "idea")
    return (
      <g transform={`translate(${x + R * 0.2} ${y - R * 1.9}) scale(${1 + 0.06 * Math.sin(t * 6)})`}>
        <circle cx={0} cy={0} r={R * 0.75} fill={rgba("#FFE66D", 0.25)} />
        <circle cx={0} cy={0} r={R * 0.42} fill="#FFE66D" />
        <rect x={-R * 0.2} y={R * 0.36} width={R * 0.4} height={R * 0.26} rx={6} fill="#9AA6BB" />
      </g>
    );
  return null;
};

// ---------------------------------------------------------------- actions
export const ACTIONS = ["idle", "walk", "run", "type", "write", "point", "point_up", "wave", "carry", "lift", "sit", "cheer", "watch",
  "yawn", "sleep", "talk", "phone", "call", "drink", "think", "shrug", "strike", "strike_fail", "read", "work", "gasp", "stretch", "nod",
  "chop", "stir", "cry", "look_up", "clap", "listen", "eat",
  "rub_eyes", "pocket", "hold_sign", "laugh", "read_paper"] as const;
export type Action = (typeof ACTIONS)[number];
export const SEATED = new Set<string>(["type", "write", "sleep", "sit"]);

const base = (): Pose => ({
  bob: 0, seat: 0, lean: 0, head: 0, aF: [10, 14], aB: [-8, -4], lF: [4, 4], lB: [-4, -4],
  eyes: "open", look: 0, lookY: 0, mouth: 0, smile: 0.4, brow: 0,
});

/** walking legs/arms for a phase (radians) and amplitude (deg) */
const gait = (p: Pose, ph: number, amp: number, armAmp: number, bend: number) => {
  const s = Math.sin(ph), c = Math.cos(ph);
  const uF = amp * s, uB = -amp * s;
  p.lF = [uF, uF - bend * Math.max(0, c)];
  p.lB = [uB, uB - bend * Math.max(0, -c)];
  p.aF = [-armAmp * s, -armAmp * s + 18];
  p.aB = [armAmp * s, armAmp * s + 18];
  p.bob = -10 * Math.abs(c) + 6;
};

/** pose for an action at time t (s) since the scene began. `moving` = the character is travelling (walk/run/carry). */
export const poseFor = (action: string, t: number, seed: number, travelled = 0, moving = false): Pose => {
  const p = base();
  const sw = Math.sin(t * 1.7 + seed);
  p.aF = [10 + 3 * sw, 14 + 3 * sw];
  p.bob = 3 * Math.sin(t * 2.2 + seed);
  p.look = 0.3 * Math.sin(t * 0.7 + seed);
  const stride = 520;
  const ph = (travelled / stride) * 2 * Math.PI;
  switch (action) {
    case "walk":
      gait(p, ph, 22, 20, 36);
      if (!moving) gait(p, t * 7, 22, 20, 36);
      break;
    case "run":
      gait(p, moving ? ph : t * 11, 34, 0, 60);
      p.lean = 14; p.aF = [-35 * Math.sin(moving ? ph : t * 11), 75 - 35 * Math.sin(moving ? ph : t * 11)]; p.aB = [35 * Math.sin(moving ? ph : t * 11), 75 + 35 * Math.sin(moving ? ph : t * 11)];
      p.mouth = 0.35; p.brow = 0.3;
      break;
    case "carry":
      if (moving) gait(p, ph, 18, 0, 30); else gait(p, t * 6, 14, 0, 26);
      p.aF = [38, 102]; p.aB = [30, 96]; p.holdF = "box"; p.brow = -0.6; p.smile = -0.2; p.fx = ["sweat"]; p.lean = -4;
      break;
    case "type": {
      p.seat = 1; p.lean = 10; p.head = 10; p.lookY = 0.3; p.look = 0.6; p.smile = 0;
      p.lF = [86, 2]; p.lB = [82, -2];
      p.aF = [30 + 3 * Math.sin(t * 13 + seed), 94 + 7 * Math.sin(t * 17 + seed)];
      p.aB = [26 + 3 * Math.sin(t * 11 + 1 + seed), 90 + 7 * Math.sin(t * 19 + 2 + seed)];
      break;
    }
    case "write":
      p.seat = 1; p.lean = 14; p.head = 22; p.lookY = 0.6; p.look = 0.5; p.smile = 0.1;
      p.lF = [86, 2]; p.lB = [82, -2];
      p.aF = [34 + 3 * Math.sin(t * 9), 100 + 5 * Math.cos(t * 9)]; p.aB = [26, 92]; p.holdF = "pen";
      break;
    case "sleep":
      p.seat = 1; p.lean = 34; p.head = 30; p.eyes = "closed"; p.smile = 0; p.mouth = 0.15 + 0.1 * Math.sin(t * 1.6);
      p.lF = [86, 2]; p.lB = [82, -2]; p.aF = [62, 100]; p.aB = [58, 98]; p.bob = 4 * Math.sin(t * 1.6); p.fx = ["zzz"];
      break;
    case "sit":
      p.seat = 1; p.lF = [86, 2]; p.lB = [82, -2]; p.aF = [16, 74]; p.aB = [12, 70]; p.look = 0.4 * Math.sin(t * 0.8 + seed);
      p.head = 4 * Math.sin(t * 0.9);
      break;
    case "point":
      p.aF = [96 + 4 * Math.sin(t * 3), 92 + 6 * Math.sin(t * 3)]; p.mouth = 0.3 + 0.3 * Math.abs(Math.sin(t * 9)); p.look = 1; p.brow = 0.5; p.lean = 4;
      break;
    case "point_up":
      p.aF = [112 + 4 * Math.sin(t * 3), 172 + 6 * Math.sin(t * 3)]; p.lookY = -1; p.look = 0.8; p.head = -14; p.mouth = 0.25; p.brow = 0.6;
      break;
    case "wave":
      p.aF = [108, 172 + 22 * Math.sin(t * 9)]; p.eyes = "happy"; p.smile = 1; p.mouth = 0.35; p.head = 4 * Math.sin(t * 4);
      break;
    case "lift": {
      const u = (t % 2.6) / 2.6;
      const up = u < 0.4 ? 0 : u < 0.65 ? (u - 0.4) / 0.25 : u < 0.92 ? 1 : 1 - (u - 0.92) / 0.08;
      const e = up * up * (3 - 2 * up);
      p.bob = 70 * (1 - e); p.lean = 22 * (1 - e);
      p.lF = [30 * (1 - e), -20 * (1 - e)]; p.lB = [-10 * (1 - e) - 4, -40 * (1 - e) - 4];
      p.aF = [40 + 70 * e, 40 + 135 * e]; p.aB = [34 + 70 * e, 36 + 135 * e];
      p.holdF = "box"; p.brow = -0.7 * (1 - e) + 0.5 * e; p.mouth = 0.3 * e; p.fx = e > 0.9 ? ["sparkle"] : ["sweat"];
      break;
    }
    case "cheer": {
      const j = Math.abs(Math.sin(t * Math.PI * 1.8));
      p.bob = -70 * j; p.aF = [128 + 8 * Math.sin(t * 8), 168]; p.aB = [-128 - 8 * Math.sin(t * 8), -168]; p.eyes = "happy"; p.mouth = 0.8; p.smile = 1;
      p.lF = [12 * j, -10 * j]; p.lB = [-12 * j, -30 * j]; p.fx = ["sparkle"];
      break;
    }
    case "watch": {
      const glance = Math.sin(t * 1.4) > 0.2;
      p.aF = [42, 152]; p.holdF = "watch"; p.head = glance ? 14 : -2; p.lookY = glance ? 0.8 : 0; p.look = glance ? 0.8 : -0.4;
      p.brow = -0.7; p.smile = -0.5; p.fx = ["sweat"]; p.lF = [4 + 10 * Math.max(0, Math.sin(t * 9)), 4];
      break;
    }
    case "yawn": {
      const u = (t % 3.2) / 3.2;
      const k = u < 0.6 ? Math.sin((u / 0.6) * Math.PI) : 0;
      p.aF = [10 + 100 * k, 14 + 160 * k]; p.aB = [-8 - 104 * k, -4 - 170 * k]; p.mouth = 0.15 + 0.85 * k; p.eyes = k > 0.2 ? "closed" : "sleepy";
      p.head = -10 * k + 8 * (1 - k); p.smile = 0; p.bob = -10 * k;
      break;
    }
    case "stretch":
      p.aF = [110, 176]; p.aB = [-112, -176]; p.bob = -12 + 6 * Math.sin(t * 2); p.eyes = "closed"; p.smile = 0.8; p.lean = -6 + 4 * Math.sin(t * 1.4);
      break;
    case "talk":
      p.aF = [28 + 16 * Math.sin(t * 3.7 + seed), 62 + 30 * Math.sin(t * 4.9 + seed)]; p.mouth = 0.15 + 0.5 * Math.abs(Math.sin(t * 11 + seed)); p.brow = 0.3 * Math.sin(t * 2.3);
      p.head = 4 * Math.sin(t * 3);
      break;
    case "nod":
      p.head = 10 * Math.max(0, Math.sin(t * 5)); p.smile = 0.8; p.aF = [14, 20];
      break;
    case "phone":
      p.aF = [32, 118 + 3 * Math.sin(t * 2)]; p.holdF = "phone"; p.head = 16; p.lookY = 0.7; p.look = 0.6; p.smile = 0.2 + 0.3 * Math.sin(t * 1.3);
      break;
    case "call":
      p.aF = [24, 168]; p.holdF = "phone"; p.mouth = 0.15 + 0.45 * Math.abs(Math.sin(t * 10)); p.aB = [20 + 10 * Math.sin(t * 2.5), 70 + 25 * Math.sin(t * 2.5)];
      break;
    case "drink": {
      const u = (t % 3) / 3;
      const k = u > 0.45 && u < 0.85 ? Math.sin(((u - 0.45) / 0.4) * Math.PI) : 0;
      p.aF = [24 + 30 * k, 96 + 70 * k]; p.holdF = "cup"; p.head = -12 * k; p.eyes = k > 0.4 ? "closed" : "open"; p.smile = 0.6;
      break;
    }
    case "eat": {   // round 4d: a burger raised to the mouth, chewing between bites
      const u = (t % 2.4) / 2.4;
      const k = u > 0.3 && u < 0.75 ? Math.sin(((u - 0.3) / 0.45) * Math.PI) : 0;
      p.aF = [24 + 34 * k, 100 + 66 * k]; p.holdF = "burger"; p.head = -8 * k; p.smile = 0.7;
      p.mouth = k > 0.5 ? 0.55 : 0.12 * Math.abs(Math.sin(t * 9)); p.eyes = k > 0.6 ? "happy" : "open";
      break;
    }
    case "think":
      p.aF = [30, 162]; p.aB = [36, 100]; p.look = 0.6; p.lookY = -0.8; p.head = -8; p.smile = -0.2; p.fx = ["question"]; p.brow = 0.4 + 0.3 * Math.sin(t * 2);
      break;
    case "shrug": {
      const k = 0.5 + 0.5 * Math.sin(t * 3);
      p.aF = [30, 100 + 20 * k]; p.aB = [28, 96 + 20 * k]; p.bob = -10 * k; p.head = 8 * Math.sin(t * 3); p.smile = -0.3; p.brow = 0.6; p.mouth = 0.12;
      break;
    }
    case "strike":
    case "strike_fail": {
      const u = (t % 1.6) / 1.6;
      const stroke = u < 0.35 ? u / 0.35 : 1;
      p.aB = [30, 98]; p.holdB = "matchbox";
      p.aF = [70 - 40 * stroke, 132 - 32 * stroke]; p.holdF = "match"; p.lean = 6; p.look = 0.7; p.lookY = 0.4; p.head = 8;
      const lit = action === "strike" && t > 0.55;
      p.flame = lit ? clamp01((t - 0.55) / 0.2) : 0;
      if (lit) { p.eyes = "wide"; p.mouth = 0.3; p.smile = 0.8; p.fx = ["sparkle"]; p.aF = [52, 120]; }
      else if (action === "strike_fail") { p.brow = -0.8; p.smile = -0.6; p.fx = t > 1.6 ? ["question"] : []; }
      break;
    }
    case "read": {
      p.aF = [32, 118]; p.aB = [26, 112]; p.holdF = "book"; p.head = 16; p.lookY = 0.8; p.look = 0.7;
      p.page = ((t % 2.4) / 2.4) > 0.8 ? (((t % 2.4) / 2.4) - 0.8) / 0.2 : 0;
      break;
    }
    case "work": {
      const k = Math.abs(Math.sin(t * 5));
      p.aF = [48 + 26 * k, 92 + 40 * k]; p.aB = [36, 96]; p.holdF = "tool"; p.lean = 10; p.head = 12; p.lookY = 0.6; p.look = 0.7; p.brow = -0.4;
      break;
    }
    case "gasp": {
      const k = clamp01(t / 0.3);
      p.eyes = "wide"; p.mouth = 0.7 * k; p.smile = 0; p.aF = [30 * k, 120 * k + 10]; p.aB = [24 * k, 110 * k]; p.bob = -24 * Math.max(0, Math.sin(Math.min(t, 0.5) * Math.PI * 2)); p.brow = 1; p.fx = ["exclaim"];
      break;
    }
    case "chop": {   // cutting food on a counter in front: the knife hand goes up and down, eyes on the board
      const k = Math.abs(Math.sin(t * 7 + seed));
      p.aF = [56 + 10 * k, 96 + 34 * k]; p.aB = [44, 92]; p.holdF = "knife"; p.lean = 8; p.head = 14; p.lookY = 0.8; p.look = 0.7; p.brow = -0.2;
      break;
    }
    case "stir":
      p.aF = [50 + 6 * Math.sin(t * 5), 96 + 10 * Math.cos(t * 5)]; p.aB = [36, 90]; p.holdF = "spoon"; p.lean = 6; p.head = 12; p.lookY = 0.7; p.look = 0.6;
      break;
    case "cry":   // watery eyes and tears; the hands stay low so the face is never covered
      p.eyes = "sleepy"; p.brow = -0.9; p.smile = -0.7; p.aF = [18, 40 + 6 * Math.sin(t * 2)]; p.aB = [14, 36]; p.head = 6 + 3 * Math.sin(t * 5); p.fx = ["tears"];
      break;
    case "rub_eyes": {   // a hand wipes the streaming eyes, then drops so the wet face is seen
      const u = (t % 2.2) / 2.2, k = u < 0.55 ? Math.sin((u / 0.55) * Math.PI) : 0;
      p.eyes = k > 0.25 ? "closed" : "sleepy"; p.brow = -0.9; p.smile = -0.7; p.head = 10 + 4 * Math.sin(t * 6); p.fx = ["tears"];
      p.aF = [24 + 30 * k, 60 + 108 * k + 8 * Math.sin(t * 14) * k]; p.aB = [14, 36];
      break;
    }
    case "pocket": {   // feels a buzz: the hand goes to the pocket, then the phone comes out and shows nothing
      const out = clamp01((t - 1.0) / 0.4);
      p.aF = [-6 + 38 * out, 10 + 108 * out]; p.holdF = out > 0.3 ? "phone" : undefined; p.look = 0.6; p.lookY = out > 0.3 ? 0.7 : 1; p.head = 12; p.brow = 0.8;
      p.smile = -0.3; p.fx = t < 1.0 ? ["buzz"] : ["question"]; p.bob = t < 1.0 ? 3 * Math.sin(t * 50) : 0;
      break;
    }
    case "hold_sign":
      p.aF = [72 + 4 * Math.sin(t * 5 + seed), 120 + 5 * Math.sin(t * 5 + seed)]; p.holdF = "sign"; p.mouth = 0.2 + 0.5 * Math.abs(Math.sin(t * 6 + seed)); p.smile = 1; p.brow = 0.5;
      p.bob = -16 * Math.abs(Math.sin(t * 5 + seed));
      break;
    case "laugh":
      p.eyes = "happy"; p.smile = 1; p.mouth = 0.45 + 0.35 * Math.abs(Math.sin(t * 10 + seed)); p.head = -10 + 5 * Math.sin(t * 10 + seed); p.bob = -9 * Math.abs(Math.sin(t * 10 + seed)); p.lean = -4;
      p.aF = [26, 96 + 5 * Math.sin(t * 10)]; p.aB = [-8, 20];
      break;
    case "read_paper":
      p.aF = [38, 112]; p.aB = [32, 108]; p.holdF = "newspaper"; p.head = 10; p.smile = 1; p.mouth = 0.25 + 0.3 * Math.abs(Math.sin(t * 8 + seed)); p.lookY = 0.7; p.look = 0.7 + 0.4 * Math.sin(t * 2.5);
      break;
    case "look_up":
      p.head = -18; p.lookY = -1; p.look = 0.6 + 0.2 * Math.sin(t * 0.9); p.aF = [14, 22]; p.smile = 0.5; p.brow = 0.6;
      break;
    case "clap": {   // hands meet in front of the chest, well below the face
      const k = Math.abs(Math.sin(t * 8));
      p.aF = [40, 70 + 22 * k]; p.aB = [44, 74 + 22 * k]; p.eyes = "happy"; p.smile = 1; p.bob = -4 * k;
      break;
    }
    case "listen":
      p.head = 6 * Math.max(0, Math.sin(t * 2.2)); p.look = 0.9; p.smile = 0.5; p.aF = [10, 16]; p.aB = [-6, -2];
      break;
    default:
      break;
  }
  return p;
};
