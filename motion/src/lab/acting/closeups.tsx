// acting/closeups.tsx (round 5): full-panel close-ups for things a standing cast cannot show: an onion being cut with gas
// rising from it, the chemistry inside its cells, stinging eyes, a lander going down to the Moon, a computer alarm, a
// newspaper front page, a pocket that did not buzz. Each is a "set" without a cast; everything in it moves.
// Drawn in code only (own work, see acting/LICENSES.md). Pure functions of (t, dur).
//
// Art is drawn around (0, 0) in a 1000 x 800 box and fitted between the card's bottom (top) and the captions.
import React from "react";
import { clamp01, mix, rand, rgba } from "../kit/core";

export const CLOSEUPS = ["onion_closeup", "cells_closeup", "gas_closeup", "eye_closeup", "lander", "alarm_closeup",
  "newspaper_closeup", "pocket_closeup"] as const;
export type CloseP = { kind: string; id: string; w: number; t: number; dur: number; top: number; text?: string; seed: string; accent: string };

const BOT = 1300;
const FONT = { fontFamily: "Poppins ExtraBold", fontWeight: 800 } as const;
const ease = (u: number) => { const k = clamp01(u); return k * k * (3 - 2 * k); };
const GAS = "#B8E986";

/** text with a dark outline, readable on any art (never under 48 px on screen at k >= 0.8) */
const Tag: React.FC<{ x: number; y: number; s?: number; fill?: string; ink?: string; children: string }> = ({ x, y, s = 62, fill = "#FFFFFF", ink = "#0B1220", children }) => (
  <text x={x} y={y} textAnchor="middle" fontSize={s} fill={fill} stroke={ink} strokeWidth={s * 0.2} strokeLinejoin="round" paintOrder="stroke" {...FONT}>{children}</text>
);

/** wisps of gas rising from a spot */
const Gas: React.FC<{ x: number; y: number; t: number; n?: number; h?: number; spread?: number; drift?: number; o?: number }> = ({ x, y, t, n = 7, h = 420, spread = 130, drift = 0, o = 1 }) => (
  <g>
    {Array.from({ length: n }).map((_, i) => {
      const u = ((t * 0.42 + i / n) % 1);
      const cx = x + (rand("gas", i, 1) - 0.5) * spread + drift * u + 34 * Math.sin(t * 2 + i * 1.7) * u, cy = y - h * u;
      const r = 26 + 62 * u;
      return (
        <g key={i} opacity={o * Math.sin(Math.PI * clamp01(u * 1.05)) * 0.72}>
          <circle cx={cx} cy={cy} r={r} fill={GAS} /><circle cx={cx + r * 0.7} cy={cy + r * 0.25} r={r * 0.7} fill={GAS} /><circle cx={cx - r * 0.7} cy={cy + r * 0.2} r={r * 0.62} fill="#D6F5AE" />
        </g>
      );
    })}
  </g>
);

const Hand: React.FC<{ x: number; y: number; rot?: number; k?: number; skin: string; sleeve: string; flip?: boolean }> = ({ x, y, rot = 0, k = 1, skin, sleeve, flip = false }) => (
  <g transform={`translate(${x} ${y}) rotate(${rot}) scale(${flip ? -k : k} ${k})`}>
    <rect x={40} y={-62} width={620} height={124} rx={56} fill={skin} />
    <rect x={190} y={-78} width={620} height={156} rx={40} fill={sleeve} /><rect x={190} y={-78} width={44} height={156} rx={18} fill={mix(sleeve, "#000", 0.22)} />
    <rect x={-66} y={-78} width={160} height={156} rx={62} fill={skin} />
    {[0, 1, 2, 3].map((i) => <rect key={i} x={-92} y={-76 + i * 38} width={104} height={36} rx={18} fill={skin} stroke={mix(skin, "#3A1E10", 0.35)} strokeWidth={4} />)}
    <rect x={-40} y={-104} width={120} height={44} rx={22} fill={skin} stroke={mix(skin, "#3A1E10", 0.35)} strokeWidth={4} transform="rotate(14)" />
  </g>
);

/** the round end face of a cut onion: rings */
const Rings: React.FC<{ x: number; y: number; rx: number; ry: number }> = ({ x, y, rx, ry }) => (
  <g>
    {[1, 0.82, 0.64, 0.46, 0.28].map((k, i) => <ellipse key={i} cx={x} cy={y} rx={rx * k} ry={ry * k} fill={i % 2 ? "#EBD9F2" : "#FBF6FF"} stroke="#B98BC9" strokeWidth={7} />)}
    <ellipse cx={x} cy={y} rx={rx * 0.1} ry={ry * 0.1} fill="#B7D98A" />
  </g>
);

const Onion: React.FC<{ t: number; dur: number }> = ({ t }) => {
  const beat = (t * 1.5) % 1, chop = beat < 0.45 ? ease(beat / 0.45) : 1 - ease((beat - 0.45) / 0.55);
  const cut = Math.min(4, Math.floor(t * 1.5) + 1);
  return (
    <g>
      {/* board */}
      <rect x={-520} y={210} width={1040} height={110} rx={34} fill="#B57A45" /><rect x={-520} y={190} width={1040} height={76} rx={34} fill="#D79B62" />
      {[-380, -120, 160].map((x, i) => <path key={i} d={`M${x} 218 q 80 12 190 0`} stroke="#B57A45" strokeWidth={7} fill="none" strokeLinecap="round" />)}
      {/* slices that fell */}
      {Array.from({ length: cut }).map((_, i) => <g key={i} transform={`translate(${250 + i * 66} ${186 - (i % 2) * 8}) rotate(${-8 + i * 7})`}><Rings x={0} y={0} rx={106} ry={34} /></g>)}
      {/* the bulb on its side: papery golden skin, root tuft left, cut face right */}
      <path d="M150 -232 C -20 -290 -330 -230 -392 -20 C -330 190 -20 250 150 196 Z" fill="#C8772E" />
      <path d="M150 -232 C 20 -268 -180 -250 -300 -140 C -160 -190 20 -190 150 -150 Z" fill="#E39A4C" />
      {[-150, -60, 30, 110].map((y, i) => <path key={i} d={`M-372 ${-20 + (y + 20) * 0.12} Q -150 ${y * 1.15} 146 ${y}`} fill="none" stroke="#8F4E1B" strokeWidth={6} opacity={0.7} />)}
      {[-26, -8, 10, 28].map((a, i) => <path key={i} d={`M-386 -20 q -50 ${a * 0.8} -96 ${a * 2}`} stroke="#E8D6B0" strokeWidth={10} fill="none" strokeLinecap="round" />)}
      <Rings x={150} y={-18} rx={74} ry={214} />
      <Gas x={160} y={-170} t={t} h={330} spread={200} />
      {/* left hand holds it, right hand works the knife */}
      <Hand x={-300} y={-120} rot={168} k={0.95} skin="#8E5A3B" sleeve="#1F9E9E" flip />
      <g transform={`translate(0 ${-190 + 250 * chop}) rotate(${-5 + 5 * chop} 520 0)`}>
        <path d="M228 -60 L262 -60 L262 182 Q 226 120 228 -60 Z" fill="#AEB8C6" />
        <path d="M222 -150 H 640 V -26 Q 400 34 222 -20 Z" fill="#E3E9F1" stroke="#8C97A8" strokeWidth={6} transform="translate(-30 60)" />
        <rect x={590} y={-84} width={150} height={70} rx={26} fill="#3A2A1E" transform="translate(-30 60)" />
        <Hand x={640} y={10} rot={-12} k={0.95} skin="#8E5A3B" sleeve="#1F9E9E" />
      </g>
    </g>
  );
};

/** a little enzyme worker: round body, two claws, a face (its jaw works while it is busy) */
const Enzyme: React.FC<{ x: number; y: number; r: number; c: string; t: number; busy?: boolean }> = ({ x, y, r, c, t, busy = true }) => {
  const b = busy ? 8 * Math.sin(t * 9) : 3 * Math.sin(t * 3);
  return (
    <g transform={`translate(${x} ${y + b})`}>
      {[-1, 1].map((s) => <g key={s} transform={`rotate(${s * (26 + (busy ? 16 * Math.sin(t * 9) : 0))})`}>
        <path d={`M${s * r * 0.8} 0 q ${s * r * 0.7} ${-r * 0.1} ${s * r * 0.75} ${-r * 0.65}`} stroke={mix(c, "#000", 0.2)} strokeWidth={r * 0.22} fill="none" strokeLinecap="round" /></g>)}
      <circle r={r} fill={c} stroke={mix(c, "#000", 0.35)} strokeWidth={r * 0.08} />
      <circle cx={-r * 0.34} cy={-r * 0.36} r={r * 0.2} fill="#FFFFFF" opacity={0.35} />
      {[-0.32, 0.32].map((k, i) => <g key={i}><ellipse cx={r * k} cy={-r * 0.1} rx={r * 0.2} ry={r * 0.25} fill="#FFF" /><circle cx={r * k + r * 0.05} cy={-r * 0.04} r={r * 0.11} fill="#0B1220" /></g>)}
      <path d={`M${-r * 0.3} ${r * 0.32} Q 0 ${r * (0.5 + 0.22 * Math.abs(Math.sin(t * 9)))} ${r * 0.3} ${r * 0.32} Z`} fill="#5A1A22" />
    </g>
  );
};

const Cells: React.FC<{ t: number; dur: number }> = ({ t, dur }) => {
  const cut = ease((t - 0.35) / 0.9), out = ease((t - dur * 0.42) / 0.7);
  const cells: React.ReactNode[] = [];
  for (let r = 0; r < 5; r++) for (let c = 0; c < 6; c++) {
    const x = -470 + c * 188 + (r % 2) * 60, y = -330 + r * 168;
    const side = x < 0 ? -1 : 1, near = Math.abs(x) < 130;
    const open = near && -420 + 900 * cut > y ? 1 : 0;
    const dx = side * 46 * cut * (near ? 1.5 : 0.8);
    cells.push(
      <g key={`${r}-${c}`} transform={`translate(${x + dx} ${y + 4 * Math.sin(t * 2 + r + c)}) rotate(${open ? side * 10 : 0})`}>
        <rect x={-86} y={-76} width={172} height={152} rx={40} fill={open ? "#E4C6EE" : "#D9B3E6"} stroke="#9A5FB0" strokeWidth={10} strokeDasharray={open ? "60 46" : undefined} />
        <circle cx={20} cy={14} r={26} fill="#B57CC9" />
        <circle cx={-34} cy={-18} r={20} fill="#FF9F43" opacity={open ? 0 : 1} />
      </g>,
    );
  }
  return (
    <g>
      <defs><clipPath id="lens"><circle cx={0} cy={0} r={410} /></clipPath></defs>
      {/* the magnifying glass */}
      <rect x={270} y={330} width={96} height={330} rx={44} fill="#5A3A22" transform="rotate(-42 318 330)" />
      <circle r={436} fill="#C9D3E6" /><circle r={410} fill="#F3E5F8" />
      <g clipPath="url(#lens)">
        {cells}
        <g transform={`translate(0 ${-900 + 900 * cut})`}><path d="M-26 -600 H26 V190 L0 250 L-26 190 Z" fill="#E3E9F1" stroke="#8C97A8" strokeWidth={6} /></g>
        {out > 0 ? [[-210, 150], [225, 40], [-150, -180]].map(([x, y], i) => <Enzyme key={i} x={x * out} y={y * out} r={26 + 50 * out} c="#FF9F43" t={t + i} busy={false} />) : null}
      </g>
      <circle r={424} fill="none" stroke="#7A8699" strokeWidth={26} />
      {out > 0.5 ? <g opacity={clamp01((out - 0.5) * 3)}><Tag x={0} y={330} s={78} fill="#FFC078">ENZYME</Tag></g> : null}
    </g>
  );
};

const GasMaking: React.FC<{ t: number; dur: number }> = ({ t, dur }) => {
  const half = dur * 0.42, a = ease((t - 0.3) / Math.max(0.5, half * 0.6)), pass = ease((t - half) / 0.7), g = clamp01((t - half - 0.8) / 0.6);
  return (
    <g>
      <ellipse cx={0} cy={250} rx={560} ry={120} fill="#B57CC9" opacity={0.5} />
      <Enzyme x={-290} y={60} r={135} c="#FF9F43" t={t} busy={t < half} />
      <Enzyme x={290} y={60} r={135} c="#4DA3FF" t={t + 1} busy={t >= half} />
      <Tag x={-290} y={275} s={58} fill="#FFC078">ENZYME 1</Tag><Tag x={290} y={275} s={58} fill="#9CCBFF">ENZYME 2</Tag>
      {a > 0 && g < 1 ? (
        <g transform={`translate(${-130 + 260 * pass} ${-40 - 120 * Math.sin(Math.PI * pass)}) scale(${a * (1 - 0.6 * g)})`}>
          <circle r={92} fill="#FFE14D" stroke="#B8860B" strokeWidth={9} /><circle cx={-26} cy={-30} r={16} fill="#FFF" opacity={0.6} /><text y={20} textAnchor="middle" fontSize={58} fill="#3D2416" {...FONT}>ACID</text>
        </g>
      ) : null}
      {g > 0 ? <g opacity={g}><Gas x={260} y={-110} t={t} n={9} h={300} spread={220} drift={-120} /><Tag x={150} y={-250} s={92} fill="#E5FFC7">GAS</Tag></g> : null}
    </g>
  );
};

/** one big cartoon face (the cast's look), eyes stinging: red veins, squint, tears that well up and run */
const Eyes: React.FC<{ t: number; dur: number }> = ({ t, dur }) => {
  const sting = ease((t - 0.5) / 1.0), tear = clamp01((t - Math.min(1.1, dur * 0.35)) / 0.7);
  const skin = "#8E5A3B", dark = mix(skin, "#3A1E10", 0.25), shut = sting * (0.3 + 0.2 * Math.abs(Math.sin(t * 5)));
  return (
    <g transform={`translate(${5 * Math.sin(t * 21) * sting} 46) scale(0.9)`}>
      <circle cx={-250} cy={-330} r={120} fill="#1E1A18" />
      <rect x={-90} y={280} width={180} height={300} fill={dark} /><path d="M-330 620 Q -300 400 -90 400 H 90 Q 300 400 330 620 Z" fill="#1F9E9E" />
      <circle cx={-352} cy={10} r={64} fill={dark} /><circle cx={352} cy={10} r={64} fill={dark} />
      <circle r={360} fill={skin} />
      <path d="M-366 20 Q -390 -390 10 -384 Q 380 -380 364 10 Q 250 -190 20 -200 Q -220 -200 -300 -60 Z" fill="#1E1A18" />
      {[-150, 150].map((x, i) => (
        <g key={i}>
          <ellipse cx={x} cy={-10} rx={102} ry={112} fill={mix("#FFFFFF", "#FFC9C9", 0.8 * sting)} />
          {sting > 0 ? [0, 1, 2, 3, 4, 5].map((j) => <path key={j} d={`M${x + Math.cos(j * 1.05) * 98} ${-10 + Math.sin(j * 1.05) * 106} q ${-Math.cos(j * 1.05) * 22 + 8} ${-Math.sin(j * 1.05) * 22 - 8} ${-Math.cos(j * 1.05) * 46} ${-Math.sin(j * 1.05) * 46}`} stroke="#E03E3E" strokeWidth={6} fill="none" opacity={sting} strokeLinecap="round" />) : null}
          <circle cx={x + 8 * Math.sin(t * 2)} cy={0} r={52} fill="#5B3A1E" /><circle cx={x + 8 * Math.sin(t * 2)} cy={0} r={28} fill="#0B0B10" /><circle cx={x + 18} cy={-22} r={14} fill="#FFF" />
          {/* lids */}
          <clipPath id={`lid${i}`}><ellipse cx={x} cy={-10} rx={108} ry={118} /></clipPath>
          <g clipPath={`url(#lid${i})`}><rect x={x - 120} y={-140} width={240} height={30 + 190 * shut} fill={dark} /><rect x={x - 120} y={118 - 90 * shut} width={240} height={120} fill={dark} />
            {tear > 0 ? <rect x={x - 120} y={92 - 90 * shut} width={240} height={30 * tear} fill="#7FD3FF" opacity={0.9} /> : null}</g>
          <rect x={x - 100} y={-178 + 18 * sting} width={200} height={30} rx={15} fill="#1E1A18" transform={`rotate(${(i ? 1 : -1) * 13 * sting} ${x} -160)`} />
          {tear > 0.3 ? [0, 1, 2].map((j) => {
            const u = (t * 0.75 + j / 3 + i * 0.17) % 1;
            return <path key={j} d={`M${x + (i ? 40 : -40)} ${86 + u * 250} q 40 58 0 84 q -40 -26 0 -84 Z`} fill="#7FD3FF" stroke="#2E86DE" strokeWidth={5} opacity={Math.min(1, (1 - u) * 3)} />;
          }) : null}
        </g>
      ))}
      <ellipse cx={0} cy={110} rx={46} ry={34} fill={dark} />
      <path d={`M-84 ${216 + 8 * Math.sin(t * 6)} Q 0 ${216 - 64 * sting + 26} 84 ${216 - 8 * Math.sin(t * 6)}`} stroke="#5A1A22" strokeWidth={18} fill="none" strokeLinecap="round" />
      <Gas x={-330} y={420} t={t} n={7} h={420} spread={160} drift={170} o={0.95} /><Gas x={330} y={420} t={t + 0.6} n={7} h={420} spread={160} drift={-170} o={0.95} />
    </g>
  );
};

const LanderShip: React.FC<{ t: number; fire: number }> = ({ t, fire }) => (
  <g>
    {fire > 0 ? <g opacity={fire}><path d={`M-40 96 L40 96 L${18 + 8 * Math.sin(t * 31)} ${250 + 40 * Math.sin(t * 23)} L0 ${300 + 40 * Math.sin(t * 27)} L${-18 - 8 * Math.sin(t * 29)} ${250 + 40 * Math.sin(t * 19)} Z`} fill="#FFB347" /><path d={`M-22 96 L22 96 L0 ${210 + 26 * Math.sin(t * 33)} Z`} fill="#FFF3B0" /></g> : null}
    <path d="M-150 20 L-250 180 M150 20 L250 180 M-110 60 L-250 180 M110 60 L250 180" stroke="#C9A227" strokeWidth={15} strokeLinecap="round" />
    <rect x={-290} y={176} width={84} height={18} rx={9} fill="#B8BEC9" /><rect x={206} y={176} width={84} height={18} rx={9} fill="#B8BEC9" />
    <path d="M-36 70 H36 L52 104 H-52 Z" fill="#5A6478" />
    <path d="M-160 -40 H160 L176 20 L150 76 H-150 L-176 20 Z" fill="#D4AF37" stroke="#7A6A20" strokeWidth={8} />
    {[-110, -40, 40, 110].map((x) => <path key={x} d={`M${x} -36 l 10 108`} stroke="#A8871F" strokeWidth={6} />)}
    <path d="M-120 -44 L-140 -130 L-84 -226 H84 L140 -130 L120 -44 Z" fill="#D3D8E0" stroke="#7A8292" strokeWidth={8} />
    <path d="M-88 -186 L-26 -186 L-40 -128 L-100 -134 Z M88 -186 L26 -186 L40 -128 L100 -134 Z" fill="#14223D" stroke="#7A8292" strokeWidth={6} />
    <rect x={-40} y={-112} width={80} height={66} rx={8} fill="#8E98A8" /><rect x={-14} y={-262} width={28} height={40} fill="#8E98A8" />
    <path d="M60 -226 L104 -282" stroke="#B8BEC9" strokeWidth={8} /><ellipse cx={114} cy={-292} rx={40} ry={18} fill="#E6EAF0" transform="rotate(-32 114 -292)" />
  </g>
);

/** the lunar lander goes down towards the surface on its engine (full frame, not fitted) */
const Lander: React.FC<{ w: number; t: number; dur: number; top: number; seed: string }> = ({ w, t, dur, top, seed }) => {
  const u = clamp01(t / Math.max(1.5, dur)), k = Math.min(1, w / 1080) * 0.95;
  const y0 = top + 300 * k, y1 = 1010, y = y0 + (y1 - y0) * (0.12 + 0.88 * ease(u)), dust = clamp01((u - 0.5) / 0.4);
  return (
    <g>
      <rect x={-200} y={0} width={w + 400} height={1920} fill="#05070F" />
      {Array.from({ length: 90 }).map((_, i) => <circle key={i} cx={-100 + rand(seed, i, 1) * (w + 200)} cy={rand(seed, i, 2) * 1150} r={1.5 + rand(seed, i, 3) * 3} fill="#FFF" opacity={0.5 + 0.5 * Math.sin(t * 2 + i)} />)}
      <g transform={`translate(${w * 0.15} ${Math.max(620, top + 130)}) scale(${k})`}>
        <circle r={92} fill="#2E6FD8" /><path d="M-50 -60 q 40 10 24 48 q -24 24 -54 6 Z M10 10 q 44 -12 62 24 q -12 36 -50 30 Z" fill="#3FA34D" /><path d="M-70 -20 q 60 -24 130 6" stroke="#FFF" strokeWidth={10} opacity={0.7} fill="none" /><circle r={92} fill="none" stroke="#9CCBFF" strokeWidth={6} opacity={0.5} />
      </g>
      <path d={`M-200 1150 Q ${w * 0.25} 1070 ${w * 0.55} 1140 T ${w + 200} 1100 V 1920 H -200 Z`} fill="#8C8F98" />
      <rect x={-200} y={1200} width={w + 400} height={800} fill="#A3A6AE" /><path d={`M-200 1210 Q ${w * 0.4} 1170 ${w + 200} 1215 V 1260 H -200 Z`} fill="#A3A6AE" />
      {[[0.1, 1290, 90], [0.88, 1270, 110], [0.3, 1490, 150], [0.82, 1590, 130], [0.14, 1740, 140], [0.6, 1800, 170]].map(([x, yy, r], i) => <g key={i}><ellipse cx={w * x} cy={yy} rx={r} ry={r * 0.28} fill="#7E818A" /><ellipse cx={w * x} cy={yy - r * 0.05} rx={r * 0.8} ry={r * 0.2} fill="#90939B" /></g>)}
      <ellipse cx={w / 2} cy={1222} rx={120 + 160 * u} ry={26 + 12 * u} fill="#000" opacity={0.12 + 0.28 * u} />
      {dust > 0 ? Array.from({ length: 14 }).map((_, i) => { const s = i % 2 ? 1 : -1, v = (t * 0.9 + i / 14) % 1; return <ellipse key={i} cx={w / 2 + s * (60 + 420 * v)} cy={1216 - 50 * v * rand(seed, i, 5)} rx={40 + 60 * v} ry={18 + 24 * v} fill="#D3D5DB" opacity={dust * (1 - v) * 0.8} />; }) : null}
      <g transform={`translate(${w / 2 + 14 * Math.sin(t * 1.6)} ${y}) rotate(${2.5 * Math.sin(t * 1.3)}) scale(${k})`}><LanderShip t={t} fire={1} /></g>
    </g>
  );
};

/** the lander's own computer: keypad, green digits, a flashing alarm lamp and a gloved hand */
const Alarm: React.FC<{ t: number; text: string }> = ({ t, text }) => {
  const on = t > 0.5 && (t * 3) % 1 < 0.6, code = (text || "1202").slice(0, 5), press = ease((t - 1.4) / 0.5);
  return (
    <g>
      <rect x={-470} y={-390} width={940} height={800} rx={40} fill="#7C8798" stroke="#4A5366" strokeWidth={12} />
      {[[-430, -350], [430, -350], [-430, 370], [430, 370]].map(([x, y], i) => <circle key={i} cx={x} cy={y} r={14} fill="#4A5366" />)}
      <rect x={-420} y={-330} width={380} height={330} rx={20} fill="#2B3242" />
      {[0, 1].map((i) => <rect key={i} x={-396 + i * 172} y={-306} width={156} height={132} rx={12} fill="#3E485C" stroke="#1B2232" strokeWidth={5} />)}
      <rect x={-396} y={-152} width={328} height={132} rx={12} fill={on ? "#FFB020" : "#6B4E1C"} stroke="#1B2232" strokeWidth={5} />
      <text x={-232} y={-60} textAnchor="middle" fontSize={78} fill={on ? "#2B1A00" : "#C99A4A"} {...FONT}>ALARM</text>
      <rect x={0} y={-330} width={420} height={330} rx={20} fill="#0C1410" stroke="#2B3242" strokeWidth={10} />
      <text x={210} y={-244} textAnchor="middle" fontSize={50} fill="#3DDC84" opacity={0.8} {...FONT}>PROGRAM</text>
      <text x={210} y={-70} textAnchor="middle" fontSize={Math.min(168, 640 / code.length)} fill={on ? "#FF5A4E" : "#3DDC84"} {...FONT}>{t > 0.4 ? code : "00"}</text>
      {Array.from({ length: 18 }).map((_, i) => {
        const c = i % 6, r = Math.floor(i / 6), hit = i === 10 && press > 0.9;
        return <g key={i}><rect x={-420 + c * 142} y={40 + r * 118} width={126} height={102} rx={14} fill={hit ? "#F2C14E" : "#2B3242"} stroke="#1B2232" strokeWidth={5} /><text x={-357 + c * 142} y={110 + r * 118} textAnchor="middle" fontSize={50} fill="#E6EAF0" {...FONT}>{"+789VE-456NR0123CK"[i]}</text></g>;
      })}
      <rect x={-560} y={-470} width={1120} height={980} fill="#FF3B30" opacity={on ? 0.14 : 0} />
      <Hand x={330 - 60 * press} y={460 - 190 * press} rot={48} k={0.9} skin="#E6EAF0" sleeve="#C9CFD9" />
    </g>
  );
};

/** a front page held in two hands; a pencil rings the joke word. text = "MASTHEAD|date|word|what it stood for" */
const Newspaper: React.FC<{ t: number; text: string }> = ({ t, text }) => {
  const [mast = "THE NEWS", date = "", word = "", means = ""] = (text || "").split("|");
  const ring = clamp01((t - 0.9) / 0.7), m2 = clamp01((t - 1.7) / 0.4);
  const line = (x: number, y: number, w: number, i: number) => <rect key={`${x}-${y}`} x={x} y={y} width={w * (0.82 + 0.18 * rand("np", i, 2))} height={11} rx={5} fill="#8C7B5C" opacity={0.7} />;
  return (
    <g transform={`rotate(${-2 + 1.2 * Math.sin(t * 1.5)})`}>
      <rect x={-410} y={-396} width={840} height={850} rx={6} fill="#000" opacity={0.25} />
      <rect x={-420} y={-410} width={840} height={850} rx={6} fill="#F3E6C6" stroke="#C9B487" strokeWidth={6} />
      <text y={-318} textAnchor="middle" fontSize={Math.min(80, 1180 / Math.max(6, mast.length))} fill="#2B1A0B" {...FONT}>{mast}</text>
      <rect x={-390} y={-292} width={780} height={6} fill="#2B1A0B" /><rect x={-390} y={-220} width={780} height={4} fill="#2B1A0B" />
      <text y={-236} textAnchor="middle" fontSize={50} fill="#4A3214" {...FONT}>{date}</text>
      {[0, 1, 2].map((c) => Array.from({ length: 24 }).map((_, i) => { const y = -190 + i * 26; return c !== 0 && y > -170 && y < 150 ? null : line(-390 + c * 266, y, 240, c * 40 + i); }))}
      {word ? <text x={140} y={20} textAnchor="middle" fontSize={190} fill="#2B1A0B" {...FONT}>{word}</text> : null}
      {word ? <ellipse cx={140} cy={-46} rx={222} ry={124} fill="none" stroke="#D64545" strokeWidth={16} strokeLinecap="round" strokeDasharray={`${1110 * ring} 2000`} transform="rotate(-6 140 -46)" /> : null}
      {means && m2 > 0 ? <text x={140} y={134} textAnchor="middle" fontSize={62} fill="#D64545" opacity={m2} {...FONT}>{means}</text> : null}
      <Hand x={-424} y={250} rot={128} k={0.85} skin="#EFC29A" sleeve="#4A3A2A" flip={false} /><Hand x={424} y={250} rot={52} k={0.85} skin="#EFC29A" sleeve="#4A3A2A" />
    </g>
  );
};

/** a jeans pocket with a still, dark phone; the brain above pictures it buzzing */
const Pocket: React.FC<{ t: number; twitch: boolean }> = ({ t, twitch }) => {
  const buzz = !twitch && t > 0.5, sh = buzz ? 7 * Math.sin(t * 60) : 0, tw = Math.max(0, Math.sin(t * 7)), jump = twitch ? 7 * tw : 0;
  return (
    <g>
      {/* hip and leg: the pocket sits above the captions */}
      <path d={`M-620 60 H ${170 + jump} Q ${250 + jump * 2} 330 220 1100 H -620 Z`} fill="#3E6BA8" /><rect x={-620} y={-60} width={800} height={130} fill="#E8833A" /><rect x={-620} y={50} width={796} height={52} fill="#2F5488" />
      {[-470, -230, 60].map((x) => <rect key={x} x={x} y={42} width={28} height={68} rx={6} fill="#3E6BA8" />)}
      <path d="M-440 160 H -60 V 400 Q -60 450 -110 450 H -390 Q -440 450 -440 400 Z" fill="#4879BC" />
      <rect x={-344} y={96} width={188} height={260} rx={24} fill="#1B2232" /><rect x={-328} y={114} width={156} height={220} rx={10} fill="#4A5670" />
      <path d="M-440 206 H -60 V 400 Q -60 450 -110 450 H -390 Q -440 450 -440 400 Z" fill="#4879BC" stroke="#F2C14E" strokeWidth={7} strokeDasharray="22 14" />
      <Tag x={-250} y={352} s={66}>{twitch ? "PHONE" : "NO BUZZ"}</Tag>
      {twitch ? (
        <g>
          {[0, 1, 2].map((i) => <path key={i} d={`M${20 + i * 12} ${226 + i * 60 - 8 * tw} q 34 ${-26 - 30 * tw} 64 0 q 30 ${26 + 30 * tw} 64 0`} fill="none" stroke="#FFE66D" strokeWidth={18} strokeLinecap="round" opacity={0.45 + 0.55 * tw} />)}
          <Tag x={370} y={300} s={84} fill="#FFE66D">TWITCH!</Tag>
        </g>
      ) : <Hand x={130 - 50 * ease(t / 1.2)} y={250 - 20 * ease(t / 1.2)} rot={12} k={0.8} skin="#8E5A3B" sleeve="#E8833A" />}
      {/* the brain and its thought */}
      <g transform={`translate(-300 -230) scale(${1 + 0.02 * Math.sin(t * 5)})`}>
        <path d="M-150 40 Q -190 -40 -120 -90 Q -90 -160 -10 -140 Q 60 -180 110 -120 Q 180 -100 160 -20 Q 190 60 110 86 Q 60 140 0 104 Q -70 140 -110 90 Q -150 90 -150 40 Z" fill="#FF9EB5" stroke="#C8577A" strokeWidth={12} />
        <path d="M-10 -136 Q 14 -60 -10 0 M-110 -40 q 40 -20 60 16 M50 -90 q 50 4 50 48 M-80 60 q 40 10 60 -20" stroke="#C8577A" strokeWidth={10} fill="none" strokeLinecap="round" />
        {[-46, 46].map((x) => <g key={x}><ellipse cx={x} cy={-6} rx={25} ry={32} fill="#FFF" /><circle cx={x + 9} cy={twitch ? 8 : -2} r={14} fill="#0B1220" /></g>)}
        <ellipse cx={0} cy={56} rx={20} ry={buzz || twitch ? 24 : 8} fill="#5A1A22" />
      </g>
      {[[-96, -190, 16], [-50, -206, 24]].map(([x, y, r], i) => <circle key={i} cx={x} cy={y} r={r} fill="#FFF" />)}
      <g><ellipse cx={220} cy={-220} rx={250} ry={150} fill="#FFFFFF" /><g transform={`translate(${220 + sh} -220) rotate(${sh * 0.8})`}><rect x={-54} y={-98} width={108} height={196} rx={20} fill="#1B2232" /><rect x={-42} y={-80} width={84} height={152} rx={8} fill="#7FD3FF" /></g>
        {twitch ? <text x={360} y={-176} textAnchor="middle" fontSize={130} fill="#E879F9" {...FONT}>?</text> : null}
        {buzz ? [-1, 1].map((s) => [0, 1].map((i) => <path key={`${s}${i}`} d={`M${220 + s * (92 + i * 44)} -290 q ${s * 34} 70 0 140`} fill="none" stroke="#E879F9" strokeWidth={15} strokeLinecap="round" opacity={0.5 + 0.5 * Math.sin(t * 18 - i * 2)} />)) : null}</g>
    </g>
  );
};

const BG: Record<string, [string, string]> = {
  onion_closeup: ["#DDEAF2", "#6FA08C"], cells_closeup: ["#3B2350", "#24143A"], gas_closeup: ["#3B2350", "#24143A"], eye_closeup: ["#DDEAF2", "#8FB5A6"],
  alarm_closeup: ["#2A3045", "#141A28"], newspaper_closeup: ["#8A6A45", "#4A2E14"], pocket_closeup: ["#8FB8E8", "#5B7FB5"],
};

export const CloseupView: React.FC<CloseP> = ({ kind, id, w, t, dur, top, text = "", seed }) => {
  if (kind === "lander") return <Lander w={w} t={t} dur={dur} top={top} seed={seed} />;
  const k = Math.min(w / 1040, (BOT - top) / 840), cy = (top + BOT) / 2;
  const [a, b] = BG[kind] ?? ["#DDEAF2", "#8FB5A6"];
  return (
    <g>
      <defs><linearGradient id={`cb-${id}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0.2" stopColor={a} /><stop offset="1" stopColor={b} /></linearGradient></defs>
      <rect x={-200} y={-50} width={w + 400} height={2020} fill={`url(#cb-${id})`} />
      {kind === "onion_closeup" || kind === "eye_closeup" ? Array.from({ length: 70 }).map((_, i) => <rect key={i} x={-180 + (i % 10) * 150} y={Math.floor(i / 10) * 150 + 10} width={138} height={138} rx={8} fill="#FFFFFF" opacity={0.3} />) : null}
      {kind === "onion_closeup" ? <g><rect x={-200} y={cy + 250 * k} width={w + 400} height={1300} fill="#8A6A4A" /><rect x={-200} y={cy + 250 * k} width={w + 400} height={22} fill="#A58662" /></g> : null}
      {kind === "cells_closeup" || kind === "gas_closeup" ? Array.from({ length: 26 }).map((_, i) => <circle key={i} cx={rand(seed, i, 1) * w} cy={(rand(seed, i, 2) * 1920 + t * 30) % 1920} r={10 + 34 * rand(seed, i, 3)} fill="#B57CC9" opacity={0.16} />) : null}
      {kind === "newspaper_closeup" ? Array.from({ length: 9 }).map((_, i) => <rect key={i} x={-200} y={i * 220} width={w + 400} height={8} fill="#000" opacity={0.15} />) : null}
      <g transform={`translate(${w / 2} ${cy}) scale(${k})`}>
        {kind === "onion_closeup" ? <Onion t={t} dur={dur} /> : kind === "cells_closeup" ? <Cells t={t} dur={dur} /> : kind === "gas_closeup" ? <GasMaking t={t} dur={dur} />
          : kind === "eye_closeup" ? <Eyes t={t} dur={dur} /> : kind === "alarm_closeup" ? <Alarm t={t} text={text} /> : kind === "newspaper_closeup" ? <Newspaper t={t} text={text} />
            : <Pocket t={t} twitch={/twitch/i.test(text)} />}
      </g>
    </g>
  );
};
export const _c = rgba;
