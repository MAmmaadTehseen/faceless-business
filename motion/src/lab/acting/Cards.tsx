// acting/Cards.tsx (round 4): the beat's number/chart/verdict as a SMALL readable card above the cast. Every element is
// laid out in screen pixels by lab/explain/acting.py (cards()): no text under 48 px, no card taller than the space
// above the actors' heads, and every number, bar and stamp appears only when the narration says it (`at` frames come
// from the word timings; never frame 0). This file only draws. Pure function of (frame, props).
import React from "react";
import { clamp01, easeOutBack, easeOutCubic, prog, rgba } from "../kit/core";

export type CardEl =
  | { k: "text"; t: string; x: number; y: number; size: number; fill: string; anchor: "start" | "middle" | "end"; at: number; count?: boolean; ar?: boolean }
  | { k: "bar"; x: number; y: number; w: number; h: number; fill: string; at: number }
  | { k: "stamp"; cx: number; cy: number; w: number; h: number; t: string; size: number; fill: string; at: number }
  | { k: "badge"; cx: number; cy: number; w: number; h: number; t: string; size: number; fill: string; ink: string; at: number }
  | { k: "dot"; x: number; y: number; r: number; fill: string; at: number };
export type CardP = { from: number; to: number; at: number; box: { x: number; y: number; w: number; h: number } | null; els: CardEl[]; map?: number;
  style: { fill: string; stroke: string; sw: number; rx: number; shadow: boolean } };

const countText = (final: string, u: number): string => {
  const m = final.match(/^([^0-9]*)([0-9][0-9,]*)(\.[0-9]+)?(.*)$/);
  if (!m || u >= 1) return final;
  const n = parseInt(m[2].replace(/,/g, ""), 10);
  if (!isFinite(n) || n < 10 || /^(1[0-9]|20)\d\d$/.test(m[2])) return final;   // years never count up
  const v = Math.round(n * easeOutCubic(u));
  return `${m[1]}${m[2].includes(",") ? v.toLocaleString("en-US") : String(v)}${m[3] ? m[3].replace(/[0-9]/g, "0") : ""}${m[4]}`;
};

const El: React.FC<{ e: CardEl; f: number }> = ({ e, f }) => {
  if (f < e.at) return null;
  const a = easeOutBack(prog(f, e.at, 9));
  switch (e.k) {
    case "text": {
      const txt = e.count ? countText(e.t, prog(f, e.at, 18)) : e.t;
      return (
        <text x={e.x} y={e.y} fontFamily={e.ar ? "Noto Naskh Arabic Bold" : "Poppins ExtraBold"} direction={e.ar ? "rtl" : undefined}
          fontWeight={800} fontSize={e.size} fill={e.fill} textAnchor={e.anchor}
          opacity={clamp01(0.3 + a)} transform={`translate(0 ${(1 - clamp01(a)) * 14})`}>{txt}</text>
      );
    }
    case "bar": {
      const g = easeOutCubic(prog(f, e.at, 16));
      return <rect x={e.x} y={e.y} width={Math.max(4, e.w * g)} height={e.h} rx={e.h / 2} fill={e.fill} />;
    }
    case "dot":
      return <circle cx={e.x} cy={e.y} r={e.r * clamp01(a)} fill={e.fill} />;
    case "stamp": {
      const s = 1.6 - 0.6 * clamp01(a);
      return (
        <g transform={`translate(${e.cx} ${e.cy}) rotate(-7) scale(${s})`} opacity={clamp01(prog(f, e.at, 5))}>
          <rect x={-e.w / 2} y={-e.h / 2} width={e.w} height={e.h} rx={18} fill="none" stroke={e.fill} strokeWidth={12} />
          <text x={0} y={e.size * 0.36} textAnchor="middle" fontFamily="Poppins ExtraBold" fontWeight={800} fontSize={e.size} fill={e.fill}>{e.t}</text>
        </g>
      );
    }
    case "badge":
      return (
        <g transform={`translate(${e.cx} ${e.cy}) rotate(-5) scale(${clamp01(a)})`}>
          <rect x={-e.w / 2} y={-e.h / 2} width={e.w} height={e.h} rx={e.h / 2} fill={e.fill} stroke="#0B1220" strokeWidth={7} />
          <text x={0} y={e.size * 0.36} textAnchor="middle" fontFamily="Poppins ExtraBold" fontWeight={800} fontSize={e.size} fill={e.ink}>{e.t}</text>
        </g>
      );
    default:
      return null;
  }
};

/** one card: plate (pops in at `at`), an optional map drawn by the caller, then its elements */
export const Card: React.FC<{ c: CardP; f: number; children?: React.ReactNode }> = ({ c, f, children }) => {
  if (f < c.at || f >= c.to + 8) return null;
  const out = f >= c.to ? 1 - clamp01((f - c.to) / 8) : 1;
  const a = easeOutBack(prog(f, c.at, 9));
  const b = c.box;
  const cx = b ? b.x + b.w / 2 : 540, cy = b ? b.y + b.h / 2 : 600;
  return (
    <g opacity={out} transform={`translate(${cx} ${cy}) scale(${0.8 + 0.2 * clamp01(a)}) translate(${-cx} ${-cy})`}>
      {b ? <g opacity={clamp01(0.2 + a)}>
        {c.style.shadow ? <rect x={b.x + 12} y={b.y + 14} width={b.w} height={b.h} rx={c.style.rx} fill={rgba("#000000", 0.35)} /> : null}
        <rect x={b.x} y={b.y} width={b.w} height={b.h} rx={c.style.rx} fill={c.style.fill} stroke={c.style.stroke} strokeWidth={c.style.sw} />
      </g> : null}
      {children}
      {c.els.map((e, i) => <El key={i} e={e} f={f} />)}
    </g>
  );
};
