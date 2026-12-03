// kit/data.tsx: data widgets that are art, not text (foreground race tracks, cycle dots,
// stat cards). Values arrive precomputed from the Python sim; nothing here invents a number.
import React from "react";
import { C, clamp01, easeOutBack, numW, rgba, textW, tones } from "./core";
import { Num, T } from "./text";

/** Horizontal race track: range band (seen so far), running-value fill, icon at the tip, NOW marker.
 *  No text: it lives in the foreground (y > 1460) where nothing readable may sit. */
export const RaceTrack: React.FC<{
  y: number; x0: number; x1: number; max: number; color: string; tick?: number;
  value: number; now: number; lo: number; hi: number; show: number; flash: number; k?: number;
}> = ({ y, x0, x1, max, color, value, now, lo, hi, show, flash, tick = 50, k = 1.5 }) => {
  const px = (v: number) => x0 + (x1 - x0) * clamp01(v / max);
  const t = tones(color);
  const fillTo = x0 + (px(value) - x0) * clamp01(show);
  const th = 26 * k, bh = 46 * k, fh = 16 * k, ir = 20 * k;
  return (
    <g>
      <rect x={px(lo)} y={y - bh / 2} width={Math.max(0, px(hi) - px(lo))} height={bh} rx={12} fill={rgba(color, 0.16)} />
      <rect x={x0 - th / 2} y={y - th / 2} width={x1 - x0 + th} height={th} rx={th / 2} fill="#121A2E" stroke="#2A3850" strokeWidth={3} />
      {Array.from({ length: Math.floor(max / tick) + 1 }, (_, i) => (
        <rect key={i} x={px(i * tick) - 1.5} y={y + th / 2 + 4} width={3} height={i % 2 ? 8 : 14} fill="#2A3850" />
      ))}
      <rect x={px(lo) - 2.5} y={y - bh / 2} width={5} height={bh} rx={2} fill={rgba(color, 0.6)} />
      <rect x={px(hi) - 2.5} y={y - bh / 2} width={5} height={bh} rx={2} fill={rgba(color, 0.6)} />
      {show > 0 ? (
        <g>
          <rect x={x0 - fh / 2} y={y - fh / 2} width={Math.max(0, fillTo - x0 + fh / 2)} height={fh} rx={fh / 2} fill={t.lit} />
          <rect x={x0} y={y - fh / 2 + 2} width={Math.max(0, fillTo - x0)} height={4} rx={2} fill={rgba(t.rim, 0.7)} />
          <circle cx={fillTo} cy={y} r={ir * 1.6 * easeOutBack(show)} fill={rgba(color, 0.18)} />
          <circle cx={fillTo} cy={y} r={ir * easeOutBack(show)} fill={t.lit} stroke={C.ink} strokeWidth={4} />
          <circle cx={fillTo - ir * 0.3} cy={y - ir * 0.3} r={ir * 0.35 * clamp01(show)} fill={rgba(t.rim, 0.9)} />
        </g>
      ) : null}
      <path d={`M${px(now) - 13},${y - bh / 2 - 22} L${px(now) + 13},${y - bh / 2 - 22} L${px(now)},${y - bh / 2 - 4} Z`} fill={t.rim} />
      {flash > 0 ? <rect x={x0 - th / 2} y={y - th / 2} width={x1 - x0 + th} height={th} rx={th / 2} fill={rgba("#FFFFFF", 0.6 * flash)} /> : null}
    </g>
  );
};

/** A row of n progress dots (refs-plan item 3); dot k fills when done[k] is true. */
export const Dots: React.FC<{ x: number; y: number; n: number; filled: number; color: string; pop: number[] }> = ({ x, y, n, filled, color, pop }) => (
  <g>
    {Array.from({ length: n }, (_, i) => {
      const s = i < filled ? 1 + 0.35 * Math.sin(Math.PI * clamp01(pop[i] ?? 1)) : 1;
      return (
        <g key={i}>
          <circle cx={x + i * 24} cy={y} r={8 * s} fill={i < filled ? color : "none"} stroke={color} strokeWidth={3} />
        </g>
      );
    })}
  </g>
);

/** Stat card in an option colour: name row plus label/value rows (values in fixed cells). */
export const StatCard: React.FC<{
  x: number; y: number; w: number; h: number; color: string; name: string; icon?: React.ReactNode;
  rows: { label: string; value: string; show: number; bump: number }[]; glow: number;
}> = ({ x, y, w, h, color, name, rows, glow, icon }) => {
  const t = tones(color);
  const rowH = (h - 64) / rows.length;
  return (
    <g>
      {glow > 0 ? <rect x={x - 8} y={y - 8} width={w + 16} height={h + 16} rx={22} fill="none" stroke={rgba(C.hi, glow)} strokeWidth={6} /> : null}
      <rect x={x} y={y} width={w} height={h} rx={16} fill={t.lit} />
      <rect x={x} y={y + 60} width={w} height={h - 60} rx={16} fill={t.shade} />
      <rect x={x} y={y + 60} width={w} height={20} fill={t.shade} />
      <rect x={x + 10} y={y + 3} width={w - 20} height={3} rx={1.5} fill={rgba(t.rim, 0.8)} />
      <T x={x + 18} y={y + 44} size={36} fill={C.bg} ls={1}>{name}</T>
      {icon}
      {rows.map((r, i) => {
        const ry = y + 64 + rowH * i;
        const s = easeOutBack(r.show);
        if (r.show <= 0) return null;
        return (
          <g key={i} opacity={clamp01(r.show * 2)} transform={`translate(${x + w / 2} ${ry + rowH / 2}) scale(${0.7 + 0.3 * s}) translate(${-(x + w / 2)} ${-(ry + rowH / 2)})`}>
            {i > 0 ? <rect x={x + 16} y={ry} width={w - 32} height={2} fill={rgba(C.bg, 0.25)} /> : null}
            <T x={x + 18} y={ry + rowH / 2 + 12} size={32} fill={rgba(C.bg, 0.85)}>{r.label}</T>
            <Num x={x + w - 18} y={ry + rowH / 2 + 17} size={50} text={r.value} fill={C.bg} align="right" bump={r.bump} />
          </g>
        );
      })}
    </g>
  );
};

export const widthOf = (s: string, size: number) => textW(s, size);
export const numWidth = (s: string, size: number) => numW(s, size);
