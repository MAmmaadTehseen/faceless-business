// toon/cutaway.tsx: B-roll (owner 2026-12-14: "how about b rolls"). Short drawn cutaways the director drops between two
// moments of the story, read out by the narrator: what the pets see, the inside of a dog's head, a thief's museum.
// Drawn in a 1000 x 1000 box centred in the view, so the same scene works in 16:9 and 9:16. t = frames since the cut.
import React from "react";
import { FONT } from "../kit";
import { Cat, Dog, RIGS_FAMILY, tone } from "./rigs_family";
import { Expr } from "./face";
import { PROPS_FAMILY } from "./props_family";

export type Star = { name: string; rig: string; col: Record<string, string>; h: number };
export type CutProp = { kind: string; h: number; w: number };
type SP = { t: number; n: number; ink: string; D: number; star?: Star; prop?: CutProp };
const rnd = (i: number) => { const v = Math.sin(i * 77.7 + 1.9) * 43758.5453; return v - Math.floor(v); };
const c01 = (u: number) => Math.max(0, Math.min(1, u));
const back = (u: number) => 1 + 2.7 * Math.pow(c01(u) - 1, 3) + 1.7 * Math.pow(c01(u) - 1, 2);
const S = (ink: string, w = 8) => ({ stroke: ink, strokeWidth: w, strokeLinejoin: "round" as const, strokeLinecap: "round" as const });
const Fill: React.FC<{ D: number; c: string }> = ({ D, c }) => <rect x={-D} y={-D} width={D * 2} height={D * 2} fill={c} />;
const T: React.FC<{ x: number; y: number; s: number; c?: string; ink: string; children: string }> = ({ x, y, s, c = "#FFFFFF", ink, children }) => (
  <text x={x} y={y} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={s} fill={c} stroke={ink} strokeWidth={s * 0.2} strokeLinejoin="round" paintOrder="stroke">{children}</text>
);
const PEPPER = { body: "#A9B4C2", dark: "#6E7A8A", belly: "#F4F6F8", nose: "#F2A0A8", eye: "#D8F25A" };
const BISCUIT = { body: "#E8AC55", dark: "#B97B2E", belly: "#FFF1DC", collar: "#3D7BD9", eye: "#FFFFFF" };
const rig = { ph: 0, blink: false, look: [0, 0] as [number, number] };

// ---- how the pets see the vacuum cleaner
const Monster: React.FC<SP> = ({ t, ink, D }) => {
  const sh = 5 * Math.sin(t * 2.3), bolt = t % 19 < 3, jaw = 46 + 34 * Math.abs(Math.sin(t * 0.35)), grow = 0.75 + 0.35 * c01(t / 30);
  const arm = (s: number) => {
    const w = 50 * Math.sin(t * 0.3 + s);
    const d = `M ${s * 170} -120 C ${s * 330} ${-240 + w} ${s * 280} ${40 - w} ${s * 420} ${-70 + w}`;
    return <g key={s}><path d={d} fill="none" stroke={ink} strokeWidth={62} strokeLinecap="round" /><path d={d} fill="none" stroke="#5C6680" strokeWidth={46} strokeLinecap="round" />
      <path d={d} fill="none" stroke="#3E465C" strokeWidth={46} strokeDasharray="8 22" /><circle cx={s * 420} cy={-70 + w} r={44} fill="#2B2B33" {...S(ink)} /></g>;
  };
  return (
    <g>
      <Fill D={D} c={bolt ? "#F7E9FF" : "#2A0F2E"} />
      <circle cy={-60} r={620} fill="#7A1233" opacity={0.7} /><circle cy={-60} r={420} fill="#C4231D" opacity={0.5} />
      {[-1, 1].map((s) => <path key={s} d={`M ${s * 330} ${-D} L ${s * 270} -330 L ${s * 340} -340 L ${s * 250} -120`} fill="none" stroke="#FFF3A0" strokeWidth={16} opacity={bolt ? 1 : 0.12} strokeLinejoin="round" />)}
      <g transform={`translate(${sh} ${40 + sh * 0.4}) scale(${grow})`}>
        {[-1, 1].map(arm)}
        <path d="M -210 220 C -250 -120 -170 -330 0 -350 C 170 -330 250 -120 210 220 Z" fill="#E5402F" {...S(ink, 12)} />
        <path d="M -210 220 C -250 -120 -170 -330 -60 -344 C -130 -200 -140 40 -110 220 Z" fill="#B5271B" />
        {[-1, 1].map((s) => (
          <g key={s}>
            <path d={`M ${s * 26} -170 Q ${s * 100} -250 ${s * 166} -190 Q ${s * 130} -90 ${s * 40} -110 Z`} fill="#FFE14A" {...S(ink, 10)} />
            <circle cx={s * 90 + 10 * Math.sin(t * 0.5)} cy={-158} r={17} fill={ink} />
            <path d={`M ${s * 14} -190 L ${s * 180} -262`} {...S(ink, 26)} />
          </g>
        ))}
        <path d={`M -190 10 Q 0 -60 190 10 Q 200 ${jaw + 90} 0 ${jaw + 130} Q -200 ${jaw + 90} -190 10 Z`} fill="#2A0612" {...S(ink, 12)} />
        {Array.from({ length: 8 }, (_, i) => { const x = -160 + i * 46; return <g key={i}><path d={`M ${x} ${-12 - 22 * (1 - Math.abs(x) / 180)} l 23 62 l 23 -62 Z`} fill="#FFFFFF" {...S(ink, 6)} /><path d={`M ${x} ${jaw + 104 - Math.abs(x) * 0.16} l 23 -54 l 23 54 Z`} fill="#FFFFFF" {...S(ink, 6)} /></g>; })}
        <rect x={-270} y={212} width={540} height={96} rx={30} fill="#3A3A44" {...S(ink, 12)} />
        {Array.from({ length: 9 }, (_, i) => <rect key={i} x={-246 + ((i * 60 + t * 14) % 520)} y={284} width={26} height={30} fill="#8C93A6" />)}
      </g>
      <g transform={`translate(${-250 + 3 * Math.sin(t * 2.9)} 440)`}><Dog {...rig} col={BISCUIT} pose="sit" expr="scared" frame={t} ink={ink} h={210} /></g>
      <g transform={`translate(${250 + 3 * Math.cos(t * 2.7)} 440) scale(-1 1)`}><Cat {...rig} col={PEPPER} pose="sit" expr="scared" frame={t} ink={ink} h={190} /></g>
    </g>
  );
};

// ---- inside the dog's head: one brain cell, asleep
const Brain: React.FC<SP> = ({ t, ink, D }) => {
  const br = 1 + 0.06 * Math.sin(t * 0.14), tw = ((t * 9) % 1500) - 750;
  return (
    <g>
      <Fill D={D} c="#8FD3F4" />
      <path d="M -300 -260 C -470 -290 -540 60 -420 210 C -350 250 -310 100 -280 -80 Z" fill={BISCUIT.dark} {...S(ink, 12)} />
      <path d="M 300 -260 C 470 -290 540 60 420 210 C 350 250 310 100 280 -80 Z" fill={BISCUIT.dark} {...S(ink, 12)} />
      <path d="M -330 -60 C -340 -420 340 -420 330 -60 C 340 260 200 400 0 400 C -200 400 -340 260 -330 -60 Z" fill={BISCUIT.body} {...S(ink, 12)} />
      <ellipse cy={300} rx={150} ry={94} fill={BISCUIT.belly} {...S(ink, 9)} /><ellipse cy={250} rx={48} ry={32} fill={ink} /><path d="M -46 330 Q 0 372 46 330" fill="none" {...S(ink, 9)} />
      <clipPath id="skull"><path d="M -268 -90 C -270 -340 270 -340 268 -90 C 270 90 160 180 0 180 C -160 180 -270 90 -268 -90 Z" /></clipPath>
      <g clipPath="url(#skull)">
        <rect x={-300} y={-360} width={600} height={560} fill="#2B2342" />
        <path d="M -60 -340 L 60 -340 L 190 190 L -190 190 Z" fill="#FFF3C4" opacity={0.22} />
        <rect x={-300} y={110} width={600} height={90} fill="#4A3D6B" />
        <path d="M -268 -220 L -150 -250 M -268 -220 L -190 -140 M -268 -220 L -258 -120 M -215 -234 Q -205 -205 -222 -178 Q -245 -165 -263 -168" fill="none" stroke="#B9B2D6" strokeWidth={4} />
        <g transform={`translate(${tw} ${88 - 26 * Math.abs(Math.sin(t * 0.25))}) rotate(${t * 13})`}><circle r={30} fill="none" stroke="#B98B4E" strokeWidth={6} /><path d="M -28 0 Q 0 30 28 -6 M -20 -20 Q 6 4 12 28 M -4 -30 Q -18 4 20 20" fill="none" stroke="#B98B4E" strokeWidth={5} /></g>
        <g transform={`translate(0 104) scale(${br} ${2 - br})`}>
          <path d="M -74 0 C -104 -30 -84 -74 -50 -72 C -40 -104 14 -108 24 -80 C 62 -92 94 -52 74 -26 C 86 -10 74 2 60 0 Z" fill="#FF9DB5" {...S(ink, 8)} />
          <path d="M -44 -50 q 18 14 34 -2 M 14 -58 q 12 16 30 6" fill="none" stroke="#E0708D" strokeWidth={7} strokeLinecap="round" />
          <path d="M -38 -24 q 11 12 22 0 M 14 -24 q 11 12 22 0" fill="none" {...S(ink, 6)} /><ellipse cx={-1} cy={-9} rx={8} ry={6 + 4 * Math.sin(t * 0.14)} fill={ink} />
          <path d="M -40 -84 Q -6 -156 62 -120 Q 100 -100 112 -60 Q 70 -104 34 -82 Z" fill="#4F8FD6" {...S(ink, 7)} /><circle cx={112} cy={-52} r={13} fill="#FFFFFF" {...S(ink, 6)} />
        </g>
        {[0, 1, 2].map((i) => { const k = (t * 0.018 + i / 3) % 1, s = 12 + 22 * k, x = 110 + 70 * k, y = -20 - 190 * k; return <path key={i} d={`M ${x - s} ${y - s} h ${2 * s} l ${-2 * s} ${2 * s} h ${2 * s}`} fill="none" stroke="#DCE6FF" strokeWidth={8} strokeLinejoin="round" strokeLinecap="round" opacity={1 - k} />; })}
      </g>
      <path d="M -268 -90 C -270 -340 270 -340 268 -90 C 270 90 160 180 0 180 C -160 180 -270 90 -268 -90 Z" fill="none" {...S(ink, 12)} />
    </g>
  );
};

// ---- Rex's museum of other people's hats
const HATS: [string, React.FC<{ ink: string }>][] = [
  ["DAD", ({ ink }) => <g><ellipse rx={74} ry={15} fill="#7A4A26" {...S(ink, 6)} /><path d="M -42 -6 Q -44 -70 0 -58 Q 44 -70 42 -6 Z" fill="#8F5A30" {...S(ink, 6)} /><path d="M -42 -18 H 42" stroke="#F5C542" strokeWidth={11} /></g>],
  ["CHEF", ({ ink }) => <g><path d="M -36 -40 C -80 -60 -50 -110 -16 -92 C 0 -122 40 -112 36 -84 C 76 -88 70 -42 36 -40 Z" fill="#FFFFFF" {...S(ink, 6)} /><rect x={-38} y={-42} width={76} height={42} fill="#F2F2F2" {...S(ink, 6)} /></g>],
  ["COWBOY", ({ ink }) => <g><path d="M -88 -22 Q -50 10 0 4 Q 50 10 88 -22 Q 50 -14 40 -16 Q 40 -84 0 -66 Q -40 -84 -40 -16 Q -50 -14 -88 -22 Z" fill="#C98F4E" {...S(ink, 6)} /></g>],
  ["PIRATE", ({ ink }) => <g><path d="M -84 0 Q -60 -90 0 -92 Q 60 -90 84 0 Q 0 -36 -84 0 Z" fill="#2B2B33" {...S(ink, 6)} /><circle cy={-52} r={14} fill="#FFFFFF" /><path d="M -22 -30 L 22 -46 M 22 -30 L -22 -46" stroke="#FFFFFF" strokeWidth={6} /></g>],
  ["PARTY", ({ ink }) => <g><path d="M -42 0 L 0 -108 L 42 0 Z" fill="#E36DB0" {...S(ink, 6)} /><path d="M -28 -36 L 30 -30 M -14 -72 L 18 -62" stroke="#FFE27A" strokeWidth={10} /><circle cy={-108} r={13} fill="#FFE27A" {...S(ink, 5)} /></g>],
];
const Hats: React.FC<SP> = ({ t, ink, D }) => {
  const Beanie = PROPS_FAMILY.beanie, drop = back((t - 22) / 12);
  return (
    <g>
      <Fill D={D} c="#4B2A3F" />
      {Array.from({ length: 24 }, (_, i) => <rect key={i} x={-D + i * (D / 12)} y={-D} width={D / 26} height={D * 2} fill="#5A3450" />)}
      <T x={0} y={-330} s={74} c="#FFE27A" ink={ink}>REX'S HAT MUSEUM</T>
      {[-60, 250].map((y, r) => (
        <g key={y}>
          <rect x={-440} y={y + 14} width={880} height={30} fill="#A9744A" {...S(ink, 8)} />
          {[0, 1, 2].map((c) => {
            const i = r * 3 + c, x = (c - 1) * 280, H = HATS[i], mia = i === 5, s = mia ? 1 : back((t - i * 3) / 9);
            return (
              <g key={c} transform={`translate(${x} ${y})`}>
                <path d="M -34 -250 L 34 -250 L 120 12 L -120 12 Z" fill="#FFF3C4" opacity={mia ? 0.34 : 0.16} />
                {mia ? <g transform={`translate(0 ${4 - 380 * (1 - Math.min(1.04, drop))}) scale(1.15)`}><Beanie st={0} ink={ink} frame={t} pal={{}} /></g> : <g transform={`scale(${Math.max(0.01, s) * 1.25})`}>{React.createElement(H[1], { ink })}</g>}
                <rect x={-72} y={52} width={144} height={42} rx={6} fill={mia ? "#FF5A4E" : "#F5C542"} {...S(ink, 6)} />
                <text y={84} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={28} fill={mia ? "#FFFFFF" : ink}>{mia ? "NEW: MIA" : H[0]}</text>
              </g>
            );
          })}
        </g>
      ))}
    </g>
  );
};

// ---- Grandpa's photo album: the cat, blamed since 2009
const Album: React.FC<SP> = ({ t, ink, D }) => {
  const Vase = PROPS_FAMILY.vase;
  const scenes: [string, React.ReactNode][] = [
    ["2009", <g key="a" transform="translate(64 78)"><Vase st={1} ink={ink} frame={0} pal={{}} /></g>],
    ["2015", <g key="b"><rect x={-118} y={30} width={236} height={62} fill="#5FB4E8" /><path d="M -118 34 q 20 -16 40 0 t 40 0 t 40 0 t 40 0 t 40 0 t 36 0" fill="none" stroke="#FFFFFF" strokeWidth={7} /></g>],
    ["2021", <g key="c"><path d="M 40 -104 L 96 -60 L 66 -20 L 24 -50 Z" fill="#7A6A5C" {...S(ink, 6)} /><path d="M 70 -110 L 118 -150 M 96 -84 L 130 -104" stroke="#FF8A2A" strokeWidth={14} strokeLinecap="round" /></g>],
  ];
  const pos = [[-262, -40, -8], [14, 150, 5], [276, -70, 9]];
  return (
    <g>
      <Fill D={D} c="#6B4A32" />
      <rect x={-470} y={-400} width={940} height={800} rx={26} fill="#EADCC0" {...S(ink, 12)} /><path d="M 0 -400 V 400" stroke="#CDB98F" strokeWidth={10} />
      <T x={0} y={-310} s={58} c="#FFFFFF" ink={ink}>EVERYTHING PEPPER DID</T>
      {scenes.map(([y, art], i) => {
        const u = c01((t - 4 - i * 14) / 7), st = c01((t - 12 - i * 14) / 4);
        if (u <= 0) return null;
        return (
          <g key={y} transform={`translate(${pos[i][0]} ${pos[i][1]}) rotate(${pos[i][2]}) scale(${1.9 - 0.75 * u})`} opacity={u}>
            <rect x={-140} y={-170} width={280} height={320} fill="#FFFFFF" {...S(ink, 8)} />
            <rect x={-118} y={-148} width={236} height={240} fill={["#F6D9B0", "#D9EEF8", "#F9C9B6"][i]} {...S(ink, 5)} />
            {art}
            <g transform="translate(-34 88)"><Cat {...rig} col={PEPPER} pose="sit" expr="suspicious" frame={0} ink={ink} h={150} /></g>
            <text y={134} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={34} fill={ink}>{y}</text>
            {st > 0 && <g transform={`rotate(-16) scale(${2.2 - 1.2 * st})`} opacity={st}><rect x={-122} y={-62} width={244} height={66} rx={8} fill="none" stroke="#D9261C" strokeWidth={10} /><text y={-12} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={50} fill="#D9261C">BLAMED</text></g>}
          </g>
        );
      })}
    </g>
  );
};

// ---- the sausage, filmed like a luxury advert
const Glory: React.FC<SP> = ({ t, ink, D, prop }) => {
  const pk = prop ?? { kind: "sausage", h: 40, w: 130 }, Thing = PROPS_FAMILY[pk.kind] ?? PROPS_FAMILY.sausage, fit = Math.min(530 / pk.w, 330 / pk.h);
  return (
    <g>
      <Fill D={D} c="#3B0F1E" />
      {Array.from({ length: 14 }, (_, i) => { const a = (i / 14) * Math.PI * 2 + t * 0.012; return <path key={i} d={`M 0 -20 L ${Math.cos(a) * D * 1.5} ${Math.sin(a) * D * 1.5} L ${Math.cos(a + 0.2) * D * 1.5} ${Math.sin(a + 0.2) * D * 1.5} Z`} fill="#F5C542" opacity={0.2} />; })}
      <circle cy={-20} r={360} fill="#FFE9A8" opacity={0.22} /><circle cy={-20} r={240} fill="#FFF6D8" opacity={0.25} />
      <path d="M -120 250 L 120 250 L 170 470 L -170 470 Z" fill="#8E1F3B" {...S(ink, 10)} />
      <ellipse cy={216} rx={360} ry={56} fill="#C9D3DB" {...S(ink, 10)} /><ellipse cy={204} rx={286} ry={36} fill="#EEF3F6" />
      {Array.from({ length: 9 }, (_, i) => <path key={i} d={`M ${-240 + i * 60} 206 q 12 -42 34 -30 q 22 -14 24 26 Z`} fill={i % 2 ? "#6CBF5A" : "#8AD672"} {...S(ink, 5)} />)}
      <g transform={`translate(0 ${176 + 10 * Math.sin(t * 0.09)}) rotate(${-8 + 3 * Math.sin(t * 0.07)}) scale(${fit})`}><Thing st={0} ink={ink} frame={t} pal={{}} /></g>
      {[0, 1, 2].map((i) => { const k = (t * 0.016 + i / 3) % 1; return <path key={i} d={`M ${-130 + i * 130} ${20 - 190 * k} q 34 -34 0 -70 q -34 -34 0 -70`} fill="none" stroke="#FFFFFF" strokeWidth={15} strokeLinecap="round" opacity={0.5 * (1 - k) * c01(k * 5)} />; })}
      {Array.from({ length: 10 }, (_, i) => { const s = 34 * Math.abs(Math.sin(t * 0.12 + i * 1.3)), x = (rnd(i) - 0.5) * 820, y = -360 + rnd(i + 9) * 520; return <path key={i} d={`M ${x} ${y - s} Q ${x} ${y} ${x + s} ${y} Q ${x} ${y} ${x} ${y + s} Q ${x} ${y} ${x - s} ${y} Q ${x} ${y} ${x} ${y - s} Z`} fill="#FFF3A0" />; })}
    </g>
  );
};

// ---- scenes about any character (`star`) or prop
const Actor: React.FC<{ star?: Star; x: number; y: number; H: number; pose: string; expr: Expr; t: number; ink: string; flip?: boolean }> = ({ star, x, y, H, pose, expr, t, ink, flip }) => {
  const Rig = star && RIGS_FAMILY[star.rig];
  if (!star || !Rig) return null;
  return <g transform={`translate(${x} ${y}) scale(${(H / star.h) * (flip ? -1 : 1)} ${H / star.h})`}><Rig {...rig} col={star.col} pose={pose} expr={expr} frame={t} ink={ink} h={star.h} /></g>;
};
const animal = (s?: Star) => s?.rig === "dog" || s?.rig === "cat";

const Mind: React.FC<SP> = ({ t, ink, D, star, prop }) => {   // nothing but that prop
  const pk = prop ?? { kind: "ball", h: 70, w: 70 }, Thing = PROPS_FAMILY[pk.kind] ?? PROPS_FAMILY.ball, k = 120 / Math.max(pk.h, pk.w);
  return (
    <g>
      <Fill D={D} c="#F7B2C9" />
      {Array.from({ length: 12 }, (_, i) => { const a = (i / 12) * Math.PI * 2 + t * 0.008; return <path key={i} d={`M 0 -120 L ${Math.cos(a) * D * 1.6} ${Math.sin(a) * D * 1.6} L ${Math.cos(a + 0.26) * D * 1.6} ${Math.sin(a + 0.26) * D * 1.6} Z`} fill="#FBC9DA" />; })}
      <circle cx={-150} cy={265} r={22} fill="#FFFFFF" {...S(ink, 8)} /><circle cx={-110} cy={215} r={34} fill="#FFFFFF" {...S(ink, 8)} />
      <path d="M -330 60 C -470 40 -470 -170 -330 -190 C -330 -360 -110 -410 -20 -320 C 70 -420 300 -380 310 -220 C 450 -200 450 40 310 60 C 260 190 60 200 0 120 C -70 200 -270 180 -330 60 Z" fill="#FFFFFF" {...S(ink, 12)} />
      {Array.from({ length: 15 }, (_, i) => {
        const r = i === 0 ? 0 : 130 + 105 * ((i - 1) % 2), a = i * 2.4 + t * 0.02, s = back((t - i * 2.2) / 8) * (i === 0 ? 1.7 : 1);
        return s > 0 ? <g key={i} transform={`translate(${Math.cos(a) * r * 1.25} ${-115 + Math.sin(a) * r * 0.8}) rotate(${Math.sin(t * 0.1 + i) * 14}) scale(${s * k})`}><g transform={`translate(0 ${pk.h / 2})`}><Thing st={0} ink={ink} frame={t} pal={{}} /></g></g> : null;
      })}
      <Actor star={star} x={animal(star) ? -300 : -270} y={animal(star) ? 470 : 640} H={animal(star) ? 330 : 520} pose="idle" expr="happy" t={t} ink={ink} />
    </g>
  );
};

const Wanted: React.FC<SP> = ({ t, ink, D, star }) => {
  const u = c01(t / 6);
  return (
    <g>
      <Fill D={D} c="#8A5A34" />
      {Array.from({ length: 12 }, (_, i) => <g key={i}><rect x={-D + i * (D / 6)} y={-D} width={D / 6 - 10} height={D * 2} fill={i % 2 ? "#99663C" : "#915F38"} /><path d={`M ${-D + i * (D / 6) + D / 12} ${-D} q 30 ${D} 0 ${D * 2}`} fill="none" stroke="#744A28" strokeWidth={6} /></g>)}
      <g transform={`rotate(${-4 + (1 - u) * 24}) scale(${2.2 - 1.2 * u})`} opacity={u}>
        <path d="M -290 -440 L -120 -428 L 60 -444 L 290 -432 L 280 -180 L 294 60 L 284 440 L 90 428 L -100 444 L -286 430 L -276 120 L -294 -120 Z" fill="#F0DCAE" {...S(ink, 10)} />
        <text y={-330} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={118} fill="#5A3418">WANTED</text>
        <clipPath id="wp"><rect x={-205} y={-296} width={410} height={420} /></clipPath>
        <rect x={-205} y={-296} width={410} height={420} fill="#E2C486" {...S("#5A3418", 9)} />
        <g clipPath="url(#wp)"><Actor star={star} x={animal(star) ? -40 : 0} y={animal(star) ? 112 : 340} H={animal(star) ? 340 : 600} pose="idle" expr="suspicious" t={0} ink={ink} /></g>
        <text y={205} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={Math.min(84, 520 / Math.max(4, (star?.name ?? "").length) * 1.3)} fill="#5A3418">{(star?.name ?? "").toUpperCase()}</text>
        <text y={290} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={50} fill="#A33222">REWARD</text>
        <text y={378} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={76} fill="#A33222">1 BISCUIT</text>
        <circle cy={-412} r={15} fill="#C9D3DB" {...S(ink, 6)} />
      </g>
    </g>
  );
};

const Hero: React.FC<SP> = ({ t, ink, D, star }) => {
  const an = animal(star), w = 24 * Math.sin(t * 0.22), y = an ? 285 : 300;
  return (
    <g>
      <Fill D={D} c="#2B2F77" />
      <circle cx={170} cy={-190} r={250} fill="#FFE27A" /><circle cx={170} cy={-190} r={330} fill="#FFE27A" opacity={0.2} />
      {Array.from({ length: 26 }, (_, i) => <circle key={i} cx={(rnd(i) - 0.5) * D * 2} cy={-D * rnd(i + 30) * 0.9} r={3 + 4 * rnd(i + 4)} fill="#FFFFFF" opacity={0.4 + 0.5 * Math.abs(Math.sin(t * 0.1 + i))} />)}
      {Array.from({ length: 16 }, (_, i) => { const bw = D / 7, x = -D + i * bw * 0.9, hh = 200 + 330 * rnd(i + 12); return <g key={i}><rect x={x} y={470 - hh} width={bw * 0.8} height={D} fill="#171A48" />{[0, 1, 2].map((j) => <rect key={j} x={x + bw * (0.14 + 0.22 * j)} y={500 - hh + 60 * (j % 2)} width={bw * 0.11} height={28} fill="#FFD23F" opacity={rnd(i * 3 + j) > 0.4 ? 0.9 : 0} />)}</g>; })}
      <rect x={-330} y={290} width={660} height={D} fill="#4A4F5C" {...S(ink, 10)} /><rect x={-360} y={268} width={720} height={44} rx={8} fill="#6B7280" {...S(ink, 10)} />
      <path d={an ? `M 60 ${y - 270} C -120 ${y - 330 + w} -300 ${y - 250 - w} -430 ${y - 190 + w} C -370 ${y - 150} -390 ${y - 90 + w} -340 ${y - 50} C -220 ${y - 130} -60 ${y - 130} 60 ${y - 190} Z`
        : `M 20 ${y - 400} C -130 ${y - 420 + w} -290 ${y - 340 - w} -400 ${y - 250 + w} C -340 ${y - 190} -370 ${y - 100 + w} -310 ${y - 40} C -190 ${y - 120} -70 ${y - 110} 30 ${y - 170} Z`} fill="#E5402F" {...S(ink, 10)} />
      <Actor star={star} x={0} y={y - 10} H={an ? 420 : 540} pose={an ? "idle" : "celebrate"} expr="determined" t={t} ink={ink} />
      {[0, 1, 2].map((i) => { const k = (t * 0.02 + i / 3) % 1, s = 46 * Math.sin(k * Math.PI), x = [-250, 250, 40][i], yy = [-240, 60, -420][i]; return <path key={i} d={`M ${x} ${yy - s} Q ${x} ${yy} ${x + s} ${yy} Q ${x} ${yy} ${x} ${yy + s} Q ${x} ${yy} ${x - s} ${yy} Q ${x} ${yy} ${x} ${yy - s} Z`} fill="#FFFFFF" />; })}
    </g>
  );
};

const News: React.FC<SP> = ({ t, ink, D, star }) => {
  const an = animal(star), run = (t * 7) % 1400;
  return (
    <g>
      <Fill D={D} c="#12305E" />
      {Array.from({ length: 10 }, (_, i) => <path key={i} d={`M ${-D} ${-D + i * (D / 5)} h ${D * 2}`} stroke="#1C4583" strokeWidth={8} />)}
      <circle cx={-250} cy={-180} r={230} fill="#1F58A8" opacity={0.6} /><path d="M -480 -180 H -20 M -250 -410 V 50 M -430 -300 Q -250 -230 -70 -300 M -430 -60 Q -250 -130 -70 -60" fill="none" stroke="#3D7BD9" strokeWidth={8} opacity={0.7} />
      <rect x={-400} y={-400} width={800} height={620} rx={18} fill="#CBE6EE" {...S(ink, 14)} />
      <clipPath id="nw"><rect x={-392} y={-392} width={784} height={604} rx={14} /></clipPath>
      <g clipPath="url(#nw)">
        <rect x={-400} y={40} width={800} height={200} fill="#7CC46A" /><path d="M -400 50 q 200 -120 400 -30 t 400 -10 V 60 H -400 Z" fill="#9AD78A" />
        <Actor star={star} x={an ? -30 : 0} y={an ? 170 : 400} H={an ? 420 : 720} pose="idle" expr="shocked" t={t} ink={ink} />
        {t % 22 < 3 && <rect x={-400} y={-400} width={800} height={620} fill="#FFFFFF" opacity={0.75} />}
        <g opacity={t % 30 < 18 ? 1 : 0.25}><circle cx={-330} cy={-338} r={20} fill="#E5281E" /><text x={-295} y={-320} fontFamily={FONT} fontWeight={800} fontSize={50} fill="#E5281E">LIVE</text></g>
      </g>
      <rect x={-470} y={170} width={940} height={104} fill="#E5281E" {...S(ink, 10)} />
      <text x={0} y={248} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={78} fill="#FFFFFF">BREAKING NEWS</text>
      <clipPath id="tk"><rect x={-470} y={280} width={940} height={58} /></clipPath>
      <rect x={-470} y={274} width={940} height={62} fill="#FFE27A" {...S(ink, 8)} />
      <g clipPath="url(#tk)"><text x={470 - run} y={320} fontFamily={FONT} fontWeight={800} fontSize={38} fill={ink}>{`${(star?.name ?? "").toUpperCase()} DENIES EVERYTHING  +++  NEIGHBOURS SHOCKED  +++  SOFA UNDER REVIEW`}</text></g>
    </g>
  );
};

export const SCENES: Record<string, React.FC<SP>> = {
  monster: Monster, brain: Brain, hats: Hats, album: Album, glory: Glory, mind: Mind, wanted: Wanted, hero: Hero, news: News,
};

/** the cutaway: pops in, drifts closer, caption in a band (the narrator reads it) */
export const Cutaway: React.FC<{ scene: string; caption: string; t: number; n: number; VW: number; VH: number; ink: string; star?: Star; prop?: CutProp }> = ({ scene, caption, t, n, VW, VH, ink, star, prop }) => {
  const Scene = SCENES[scene];
  if (!Scene) return null;
  const M = Math.min(VW, VH), k = (M / 1000) * (1 + 0.1 * (t / n)), D = (Math.max(VW, VH) / M) * 620, tall = VH > VW;
  const size = M * (tall ? 0.066 : 0.06), per = tall ? 22 : 44;
  const lines = caption.split(" ").reduce<string[]>((ls, w) => { const l = ls[ls.length - 1]; return l && (l + " " + w).length <= per ? [...ls.slice(0, -1), l + " " + w] : [...ls, w]; }, []);
  const R = Math.hypot(VW, VH) * 0.55 * c01(t / 5), y0 = tall ? VH * 0.14 : VH * 0.93 - (lines.length - 1) * size * 1.3;
  return (
    <g>
      <clipPath id="cut"><circle cx={VW / 2} cy={VH / 2} r={R} /></clipPath>
      <g clipPath="url(#cut)">
        <g transform={`translate(${VW / 2} ${VH * (tall ? 0.52 : 0.47)}) scale(${k * (tall ? 1 : 0.92)})`}><Scene t={t} n={n} ink={ink} D={D * 1.25} star={star} prop={prop} /></g>
        {lines.map((l, i) => (
          <g key={i} opacity={c01((t - 5) / 5)}>
            <rect x={VW / 2 - l.length * size * 0.31 - 26} y={y0 + i * size * 1.42 - size * 1.02} width={l.length * size * 0.62 + 52} height={size * 1.42} fill={ink} />
            <text x={VW / 2} y={y0 + i * size * 1.42} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={size} fill="#FFFFFF">{l}</text>
          </g>
        ))}
      </g>
    </g>
  );
};
export { tone };
