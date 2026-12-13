// kit/endcard.tsx: the ~2 s end card every lab Short closes on: logo, FOLLOW • SUBSCRIBE • COMMENT, a comment
// question, the platform marks with handles and the hub link. Layout comes from lab/kit/endcard.py (measured there).
import React from "react";
import { staticFile } from "remotion";
import { C, FONT, clamp01, prog, rgba } from "./core";

type Box = { x: number; y: number; w: number; h: number };
type ETxt = { id: string; t: string; x: number; y: number; size: number; fill: string; anchor: "start" | "middle"; from: number };
type Mark = { kind: "youtube" | "instagram" | "facebook"; x: number; y: number; s: number; from: number };
export type EndCardProps = { from: number; to: number; box: Box; logo: { src: string; cx: number; cy: number; r: number } | null;
  texts: ETxt[]; marks: Mark[]; accent: string; compact?: boolean; full?: boolean };

const outExpo = (t: number): number => (t >= 1 ? 1 : 1 - Math.pow(2, -10 * clamp01(t)));

/** Platform marks drawn as simple shapes (no image files): YouTube play button, Instagram camera, Facebook "f". */
const PlatformMark: React.FC<{ m: Mark }> = ({ m }) => {
  const s = m.s;
  if (m.kind === "youtube") {
    return (
      <g>
        <rect x={m.x} y={m.y + s * 0.12} width={s * 1.3} height={s * 0.92} rx={s * 0.24} fill="#FF0033" />
        <path d={`M${m.x + s * 0.52} ${m.y + s * 0.34} L${m.x + s * 0.9} ${m.y + s * 0.58} L${m.x + s * 0.52} ${m.y + s * 0.82} Z`} fill="#FFFFFF" />
      </g>
    );
  }
  if (m.kind === "instagram") {
    const id = `igg${Math.round(m.y)}`;
    return (
      <g>
        <defs>
          <linearGradient id={id} x1="0" y1="1" x2="1" y2="0">
            <stop offset="0" stopColor="#FEDA75" /><stop offset="0.35" stopColor="#FA7E1E" />
            <stop offset="0.65" stopColor="#D62976" /><stop offset="1" stopColor="#4F5BD5" />
          </linearGradient>
        </defs>
        <rect x={m.x + s * 0.13} y={m.y} width={s * 1.04} height={s * 1.04} rx={s * 0.3} fill={`url(#${id})`} />
        <circle cx={m.x + s * 0.65} cy={m.y + s * 0.52} r={s * 0.22} fill="none" stroke="#FFFFFF" strokeWidth={s * 0.09} />
        <circle cx={m.x + s * 0.93} cy={m.y + s * 0.25} r={s * 0.06} fill="#FFFFFF" />
      </g>
    );
  }
  return (
    <g>
      <circle cx={m.x + s * 0.65} cy={m.y + s * 0.52} r={s * 0.52} fill="#1877F2" />
      <text x={m.x + s * 0.7} y={m.y + s * 0.9} fontFamily={FONT} fontWeight={800} fontSize={s * 0.95} fill="#FFFFFF" textAnchor="middle">f</text>
    </g>
  );
};

export const EndCard: React.FC<{ e: EndCardProps; f: number; fillOf: (c: string) => string }> = ({ e, f, fillOf }) => {
  if (f < e.from || f >= e.to) return null;
  // compact card (growth sprint A): on screen <= 0.5 s, so it pops in over 4 frames and its text is solid at once
  const a = outExpo(prog(f, e.from, e.compact ? 4 : 12));
  const b = e.box, cx = b.x + b.w / 2, cy = b.y + b.h / 2;
  const bob = 4 * Math.sin((f - e.from) / 9);
  const L = e.logo;
  return (
    <g transform={`translate(${cx} ${cy}) scale(${(0.92 + 0.08 * a) * (e.full ? 1.3 : 1)}) translate(${-cx} ${-cy})`}>{/* opaque from its first frame: never see-through over other text */}
      <rect x={b.x} y={b.y} width={b.w} height={b.h} rx={36} fill={C.ink} stroke={e.accent} strokeWidth={5} />
      {L ? (
        <g>
          <defs><clipPath id="eclogo"><circle cx={L.cx} cy={L.cy + bob} r={L.r} /></clipPath></defs>
          <circle cx={L.cx} cy={L.cy + bob} r={L.r + 8} fill={e.accent} opacity={0.9} />
          <image href={staticFile(L.src)} x={L.cx - L.r} y={L.cy + bob - L.r} width={L.r * 2} height={L.r * 2} clipPath="url(#eclogo)" />
        </g>
      ) : null}
      {e.marks.map((m, i) => {
        const u = outExpo(prog(f, m.from, 8));
        return <g key={i} opacity={clamp01(0.3 + u)} transform={`translate(${(1 - u) * -30} 0)`}><PlatformMark m={m} /></g>;
      })}
      {e.texts.map((t) => {
        const u = e.compact ? 1 : outExpo(prog(f, t.from, 8));
        return (
          <text key={t.id} x={t.x} y={t.y} fontFamily={FONT} fontWeight={800} fontSize={t.size} fill={fillOf(t.fill)} textAnchor={t.anchor}
            opacity={clamp01(0.3 + u)} stroke={C.ink} strokeWidth={4} paintOrder="stroke" strokeLinejoin="round">{t.t}</text>
        );
      })}
    </g>
  );
};
