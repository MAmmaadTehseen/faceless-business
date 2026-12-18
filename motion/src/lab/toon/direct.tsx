// toon/direct.tsx: what the director (lab/toon/director.py) puts on screen around the acting: drawn backgrounds behind
// solo close-ups (Backdrop, between the set and the cast) and the overlays in front of everything (Overlay): comic
// words, freeze-frame name cards, time cards, flashes, whip streaks, letterbox bars and the closing iris.
// Everything is in view pixels; `pt` gives a character's head on screen (x, y, head radius).
import React from "react";
import { FONT } from "../kit";
import { Cutaway, CutProp, Star } from "./cutaway";
import { tone } from "./rigs_family";

export type Bg = { f0: number; f1: number; k: string; c: string; who: string; bare?: boolean };
export type Ov = { low?: boolean; k: string; f0: number; f1: number; text?: string; tag?: string; who?: string; mate?: string; c?: string; star?: Star; prop?: CutProp };
export type Pt = (id: string) => { x: number; y: number; r: number } | null;
type VP = { VW: number; VH: number; f: number; ink: string; pt: Pt };

const rnd = (i: number) => { const v = Math.sin(i * 91.7 + 4.3) * 43758.5453; return v - Math.floor(v); };
const outBack = (u: number) => 1 + 2.7 * Math.pow(u - 1, 3) + 1.7 * Math.pow(u - 1, 2);
const c01 = (u: number) => Math.max(0, Math.min(1, u));

const spiky = (cx: number, cy: number, rx: number, ry: number, n: number, inner: number, seed: number) => {
  let d = "";
  for (let i = 0; i < n * 2; i++) {
    const a = (i / (n * 2)) * Math.PI * 2, k = i % 2 ? inner : 0.86 + 0.28 * rnd(seed + i);
    d += `${i ? "L" : "M"} ${(cx + Math.cos(a) * rx * k).toFixed(1)} ${(cy + Math.sin(a) * ry * k).toFixed(1)} `;
  }
  return d + "Z";
};

const Word: React.FC<{ text: string; x: number; y: number; size: number; fill: string; ink: string; anchor?: "start" | "middle" | "end"; stroke?: number }> = ({
  text, x, y, size, fill, ink, anchor = "middle", stroke = 0.22 }) => (
  <text x={x} y={y} textAnchor={anchor} fontFamily={FONT} fontWeight={800} fontSize={size} fill={fill} stroke={ink} strokeWidth={size * stroke} strokeLinejoin="round" paintOrder="stroke">{text}</text>
);

// ------------------------------------------------------------------------------------------------ behind the cast
export const Backdrop: React.FC<VP & { bg: Bg }> = ({ VW, VH, f, pt, bg }) => {
  const h = pt(bg.who) ?? { x: VW / 2, y: VH / 2, r: 200 };
  const D = Math.hypot(VW, VH) * 1.1, u = c01((f - bg.f0) / 6), t = f - bg.f0;
  const rays = (n: number, c: string, spin: number) => Array.from({ length: n }, (_, i) => {
    const a = (i / n) * Math.PI * 2 + spin, w = Math.PI / n / 1.02;
    return <path key={i} d={`M ${h.x} ${h.y} L ${h.x + Math.cos(a) * D} ${h.y + Math.sin(a) * D} L ${h.x + Math.cos(a + w) * D} ${h.y + Math.sin(a + w) * D} Z`} fill={c} />;
  });
  switch (bg.k) {
    case "red":
      return (
        <g>
          <rect width={VW} height={VH} fill="#C4231D" />
          {rays(14, "#E0392B", Math.floor(f / 3) * 0.37)}
          <circle cx={h.x} cy={h.y} r={h.r * 2.6} fill="#FF7A3D" opacity={0.5} />
          {Array.from({ length: 16 }, (_, i) => {   // flames licking up from the bottom
            const x = (i / 15) * VW, hh = VH * (0.16 + 0.12 * Math.abs(Math.sin(f * 0.35 + i * 1.7))), w = VW / 12;
            return <path key={i} d={`M ${x - w} ${VH} Q ${x - w * 0.5} ${VH - hh * 0.5} ${x + Math.sin(f * 0.4 + i) * 12} ${VH - hh} Q ${x + w * 0.6} ${VH - hh * 0.45} ${x + w} ${VH} Z`} fill={i % 2 ? "#FFB020" : "#FF7A1A"} />;
          })}
        </g>
      );
    case "chill":
      return (
        <g>
          <rect width={VW} height={VH} fill="#2B2F77" />
          <circle cx={h.x} cy={h.y} r={h.r * 3.4} fill="#5561C9" opacity={0.55} />
          {Array.from({ length: 34 }, (_, i) => {   // gloom: dark lines dripping from the top
            const x = (i + 0.5) * (VW / 34), L = VH * (0.12 + 0.3 * rnd(i)) * u + 10 * Math.sin(f * 0.15 + i);
            return <line key={i} x1={x} y1={-10} x2={x} y2={L} stroke="#12143F" strokeWidth={5 + 7 * rnd(i + 9)} strokeLinecap="round" opacity={0.75} />;
          })}
        </g>
      );
    case "spot":
      return (
        <g>
          <rect width={VW} height={VH} fill="#14121F" />
          <path d={`M ${h.x - h.r * 0.5} ${-20} L ${h.x + h.r * 0.5} ${-20} L ${h.x + h.r * 3} ${VH + 20} L ${h.x - h.r * 3} ${VH + 20} Z`} fill="#FFF3C4" opacity={0.22 + 0.02 * Math.sin(f * 0.6)} />
          <circle cx={h.x} cy={h.y} r={h.r * 2.1} fill="#FFF3C4" opacity={0.16} />
          {Array.from({ length: 14 }, (_, i) => <circle key={i} cx={h.x + (rnd(i) - 0.5) * h.r * 4} cy={(rnd(i + 40) * VH + t * (0.6 + rnd(i))) % VH} r={3 + 3 * rnd(i + 7)} fill="#FFF3C4" opacity={0.5} />)}
        </g>
      );
    case "dream":
      return (
        <g>
          <rect width={VW} height={VH} fill="#FFB7D2" />
          {rays(10, "#FFC9DE", f * 0.006)}
          {Array.from({ length: 22 }, (_, i) => {
            const y = VH + 60 - ((t * (2 + 3 * rnd(i)) + rnd(i + 3) * VH * 1.2) % (VH + 120)), x = rnd(i + 21) * VW + 20 * Math.sin(f * 0.07 + i), s = 0.5 + rnd(i + 60);
            return i % 3 ? <circle key={i} cx={x} cy={y} r={16 * s} fill="#FFFFFF" opacity={0.55} />
              : <path key={i} transform={`translate(${x} ${y}) scale(${s * 1.5})`} d="M 0 18 C -30 -4 -18 -26 0 -10 C 18 -26 30 -4 0 18 Z" fill="#FF6F9F" opacity={0.85} />;
          })}
        </g>
      );
    case "speed":
      return (
        <g>
          <rect width={VW} height={VH} fill="#3FA7F0" />
          {Array.from({ length: 40 }, (_, i) => {
            const L = VW * (0.2 + 0.5 * rnd(i)), x = VW - ((t * (60 + 60 * rnd(i + 5)) + rnd(i + 11) * VW * 2) % (VW + L * 2)) + L * 0.2;
            return <rect key={i} x={x} y={rnd(i + 31) * VH} width={L} height={4 + 16 * rnd(i + 2)} rx={8} fill={i % 3 ? "#8FD3FF" : "#FFFFFF"} opacity={0.8} />;
          })}
        </g>
      );
    default:   // burst
      return (
        <g>
          <rect width={VW} height={VH} fill={bg.c} />
          {rays(16, tone(bg.c, 1.32), f * 0.012)}
          {Array.from({ length: 60 }, (_, i) => {   // halftone dots fading in from the corner
            const gx = (i % 10) * 46 + 20, gy = Math.floor(i / 10) * 46 + 20, s = 15 - (gx + gy) * 0.018;
            return s > 2 ? <g key={i} fill={tone(bg.c, 0.78)} opacity={0.6}><circle cx={gx} cy={VH - gy} r={s} /><circle cx={VW - gx} cy={gy} r={s} /></g> : null;
          })}
          <circle cx={h.x} cy={h.y} r={h.r * 2.1 * outBack(c01(t / 9))} fill="#FFFFFF" opacity={0.35} />
        </g>
      );
  }
};

// ------------------------------------------------------------------------------------------------ in front of it all
export const Overlay: React.FC<VP & { ov: Ov; heads?: { x: number; y: number; r: number }[] }> = ({ VW, VH, f, ink, pt, ov, heads }) => {
  if (f < ov.f0 || f >= ov.f1) return null;
  const t = f - ov.f0, n = ov.f1 - ov.f0, tall = VH > VW, M = Math.min(VW, VH);
  const h = ov.who && ov.k !== "cut" ? pt(ov.who) : null;
  switch (ov.k) {
    case "flash":
      return <rect width={VW} height={VH} fill="#FFFFFF" opacity={[1, 0.75, 0.4, 0.15][t] ?? 0} />;
    case "whip":
      return (
        <g opacity={1 - t / n}>
          {Array.from({ length: 26 }, (_, i) => <rect key={i} x={-VW * 0.1 + rnd(i + t * 7) * VW * 0.5} y={rnd(i) * VH} width={VW * (0.5 + 0.5 * rnd(i + 3))} height={6 + 30 * rnd(i + 8)} fill={i % 2 ? "#FFFFFF" : "#E9E3D8"} opacity={0.55} />)}
        </g>
      );
    case "word": {
      const text = ov.text ?? "", s = t < 8 ? outBack(t / 7) : 1 + 0.02 * Math.sin(t * 0.9), fade = c01((n - t) / 5);
      const size = Math.min(M * 0.12, (VW * 0.62) / (text.length * 0.66)), w = text.length * size * 0.5 + size * 0.9, hh = size * 1.25;
      const x = Math.max(w, Math.min(VW - w, (h?.x ?? VW / 2) + (h && h.x > VW / 2 ? -1 : 1) * (h?.r ?? 0) * 1.3));
      const y0 = Math.max(hh * 1.1 + (tall ? VH * 0.12 : 0), Math.min(VH * 0.62, (h?.y ?? VH / 2) - (h?.r ?? 0) * 1.4 - hh));   // above the head: never over the gag
      // never over anybody's face (judge 2026-12-16: "the YOINK covers Rex's face, so who took the bucket is not visible"):
      // the first of a few heights whose box misses every head on screen, else the usual place
      // ... nor over the body of the one it happens to (judge 2026-12-16, toomature: "SPLAT: the action can't be read, the
      // cat is upside down under the burst"): the whole figure around its head, up and down, stays clear
      const hits = (yy: number) => (heads ?? []).some((q) => Math.abs(q.x - x) < w + q.r * 0.8 && Math.abs(q.y - yy) < hh + q.r * 0.8)
        || (!!h && Math.abs(h.x - x) < w + h.r * 2.6 && Math.abs(h.y - yy) < hh + h.r * 3.2);
      // low: a line is spoken while it is up and its caption is at the top; one fixed place, it must not jump as heads move
      const y = ov.low ? VH * (tall ? 0.82 : 0.85) : [y0, VH * (tall ? 0.3 : 0.2), VH * (tall ? 0.14 : 0.12), VH * (tall ? 0.82 : 0.85), VH * 0.5].find((yy) => !hits(yy)) ?? y0;
      return (
        <g transform={`translate(${x} ${y}) rotate(${-9 + (t < 10 ? Math.sin(t * 2.2) * 4 : 0)}) scale(${Math.max(0.01, s)})`} opacity={fade}>
          <path d={spiky(8, 12, w, hh, 13, 0.7, text.length)} fill={ink} />
          <path d={spiky(0, 0, w, hh, 13, 0.7, text.length)} fill={ov.c ?? "#FFD23F"} stroke={ink} strokeWidth={size * 0.07} strokeLinejoin="round" />
          <path d={spiky(0, 0, w * 0.82, hh * 0.8, 13, 0.72, text.length)} fill="#FFFFFF" opacity={0.35} />
          <Word text={text} x={0} y={size * 0.35} size={size} fill="#FFFFFF" ink={ink} />
        </g>
      );
    }
    case "name": {   // a freeze frame introduces the character
      const u = outBack(c01((t - 3) / 9)), name = ov.text ?? "", tag = ov.tag ?? "";
      const size = Math.min(M * 0.17, (VW * (tall ? 0.84 : 0.46)) / (name.length * 0.68));
      const words = tag.split(" ").reduce<string[]>((ls, w) => { const l = ls[ls.length - 1]; return l && (l + " " + w).length <= (tall ? 24 : 22) ? [...ls.slice(0, -1), l + " " + w] : [...ls, w]; }, []);
      const ts = M * 0.058, bx = tall ? VW / 2 : VW * 0.72, by = tall ? VH * 0.2 : VH * 0.42, bw = tall ? VW * 1.3 : VW * 0.62;
      const tagIn = c01((t - 12) / 5);
      return (
        <g transform={`translate(${(1 - u) * VW} 0)`}>
          <g transform={`rotate(-5 ${bx} ${by})`}>
            <rect x={bx - bw / 2 + 12} y={by - size * 0.95 + 14} width={bw} height={size * 1.35} fill={ink} />
            <rect x={bx - bw / 2} y={by - size * 0.95} width={bw} height={size * 1.35} fill="#FF5A4E" stroke={ink} strokeWidth={9} />
            <Word text={name} x={bx} y={by + size * 0.1} size={size} fill="#FFFFFF" ink={ink} />
            {tagIn > 0 && words.map((l, i) => (
              <g key={i} opacity={tagIn}>
                <rect x={bx - l.length * ts * 0.31 - 22} y={by + size * 0.52 + i * ts * 1.45} width={l.length * ts * 0.62 + 44} height={ts * 1.4} fill={ink} />
                <text x={bx} y={by + size * 0.52 + i * ts * 1.45 + ts * 1.02} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={ts} fill="#FFFFFF">{l}</text>
              </g>
            ))}
          </g>
        </g>
      );
    }
    case "card": {   // "3 SECONDS LATER"
      const text = ov.text ?? "", words = text.split(" ").reduce<string[]>((ls, w) => { const l = ls[ls.length - 1]; return l && (l + " " + w).length <= (tall ? 11 : 18) ? [...ls.slice(0, -1), l + " " + w] : [...ls, w]; }, []);
      const longest = Math.max(...words.map((w) => w.length)), size = Math.min(M * 0.17, (VW * 0.82) / (longest * 0.66));
      const open = c01(t / 5), close = c01((n - t) / 4), R = Math.hypot(VW, VH) * 0.55 * Math.min(open, close);
      return (
        <g>
          <clipPath id={`cd${ov.f0}`}><circle cx={VW / 2} cy={VH / 2} r={R} /></clipPath>
          <g clipPath={`url(#cd${ov.f0})`}>
            <rect width={VW} height={VH} fill="#1FA3A3" />
            {Array.from({ length: 22 }, (_, i) => {
              const a = (i / 22) * Math.PI * 2 + f * 0.02, D = Math.hypot(VW, VH);
              return <path key={i} d={`M ${VW / 2} ${VH / 2} L ${VW / 2 + Math.cos(a) * D} ${VH / 2 + Math.sin(a) * D} L ${VW / 2 + Math.cos(a + 0.14) * D} ${VH / 2 + Math.sin(a + 0.14) * D} Z`} fill="#27B8B4" />;
            })}
            {Array.from({ length: 9 }, (_, i) => <circle key={i} cx={rnd(i) * VW} cy={rnd(i + 20) * VH} r={14 + 30 * rnd(i + 5)} fill="none" stroke="#FFE08A" strokeWidth={7} opacity={0.6} />)}
            {words.map((w, i) => (
              <g key={i} transform={`translate(${VW / 2} ${VH / 2 + (i - (words.length - 1) / 2) * size * 1.15 + size * 0.35}) rotate(${Math.sin(f * 0.2 + i) * 2}) scale(${Math.max(0.01, outBack(c01((t - 3 - i * 3) / 7)))})`}>
                <Word text={w} x={0} y={0} size={size} fill="#FFE27A" ink={ink} />
              </g>
            ))}
          </g>
        </g>
      );
    }
    case "cut":
      return <Cutaway scene={ov.who ?? ""} caption={ov.text ?? ""} t={t} n={n} VW={VW} VH={VH} ink={ink} star={ov.star} prop={ov.prop} />;
    case "bars": {
      const u = Math.min(c01(t / 6), c01((n - t) / 5)), b = VH * (tall ? 0.13 : 0.115) * u;
      return <g fill="#0E0C12"><rect width={VW} height={b} /><rect y={VH - b} width={VW} height={b} /></g>;
    }
    case "iris": {   // closes on the last joke, waits, shuts
      const m = h && ov.mate ? pt(ov.mate) : null;   // the last joke is between two: the circle closes on both
      const p = h && m ? { x: (h.x + m.x) / 2, y: (h.y + m.y) / 2, r: Math.max(h.r, m.r, (Math.hypot(h.x - m.x, h.y - m.y) / 2 + Math.max(h.r, m.r) * 1.3) / 2.2) }
        : h ?? { x: VW / 2, y: VH / 2, r: 150 }, far = Math.hypot(VW, VH), hold = p.r * 2.2;
      const r = t < 14 ? hold + (far - hold) * Math.pow(1 - t / 14, 2) : t < 30 ? hold * (1 + 0.03 * Math.sin(t * 0.8)) : hold * c01(1 - (t - 30) / 6);
      return <path fillRule="evenodd" fill="#0E0C12" d={`M 0 0 H ${VW} V ${VH} H 0 Z M ${p.x - r} ${p.y} a ${r} ${r} 0 1 0 ${r * 2} 0 a ${r} ${r} 0 1 0 ${-r * 2} 0 Z`} />;
    }
    default:
      return null;
  }
};
