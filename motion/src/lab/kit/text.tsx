// kit/text.tsx: every readable element of the master Short (kit-art s7).
// Rules: text sits on a plate or flat dark area, never on the moving sim; nothing past x 888;
// numbers in fixed digit cells; nothing below 32 px; option words keep their option colour.
import React, { useEffect, useState } from "react";
import { continueRender, delayRender, staticFile } from "remotion";
import {
  C, FONT, FPS, Z, clamp01, easeOutBack, moveEase, numW, prog, rgba, textW, tones, DIGIT_CELL,
} from "./core";

/** Load Poppins ExtraBold once before the first frame renders. */
export const useKitFont = (): void => {
  const [handle] = useState(() => delayRender("font"));
  useEffect(() => {
    const face = new FontFace(FONT, `url('${staticFile("fonts/Poppins-ExtraBold.ttf")}') format('truetype')`);
    face.load()
      .then((f) => { document.fonts.add(f); continueRender(handle); })
      .catch(() => continueRender(handle));
  }, [handle]);
};

const baseText = (size: number): React.SVGProps<SVGTextElement> => ({
  fontFamily: FONT, fontSize: size, fontWeight: 800,
});

/** Plain stroked text (stroke painted under the fill). */
export const T: React.FC<{
  x: number; y: number; size: number; children: string; fill?: string; anchor?: "start" | "middle" | "end";
  stroke?: number; opacity?: number; ls?: number;
}> = ({ x, y, size, children, fill = C.text, anchor = "start", stroke = 0, opacity = 1, ls = 0 }) => (
  <text x={x} y={y} {...baseText(size)} fill={fill} textAnchor={anchor} opacity={opacity}
    letterSpacing={ls || undefined}
    stroke={stroke ? C.ink : undefined} strokeWidth={stroke || undefined}
    strokeLinejoin="round" paintOrder="stroke">{children}</text>
);

/** A number drawn in fixed digit cells (no jitter). x is the left edge. */
export const Num: React.FC<{
  x: number; y: number; size: number; text: string; fill?: string; align?: "left" | "right";
  bump?: number;
}> = ({ x, y, size, text, fill = C.text, align = "left", bump = 0 }) => {
  const w = numW(text, size);
  let cx = align === "left" ? x : x - w;
  const parts: React.ReactNode[] = [];
  [...text].forEach((ch, i) => {
    const isD = /[0-9]/.test(ch);
    const adv = isD ? DIGIT_CELL * size : textW(ch, size);
    parts.push(
      <text key={i} x={cx + adv / 2} y={y} {...baseText(size)} fill={fill} textAnchor="middle">{ch}</text>,
    );
    cx += adv;
  });
  const s = 1 + 0.08 * Math.sin(Math.PI * clamp01(bump));
  const ox = align === "left" ? x : x - w;
  return <g transform={`translate(${ox + w / 2} ${y - size * 0.35}) scale(${s}) translate(${-(ox + w / 2)} ${-(y - size * 0.35)})`}>{parts}</g>;
};

/** Series chip, y 140-196, the only text allowed above y 200. */
export const SeriesChip: React.FC<{ text: string; color: string; frame: number }> = ({ text, color, frame }) => {
  const size = 32, padX = 22, w = textW(text, size, 2) + padX * 2 + 14;
  const breathe = 1 + 0.015 * Math.sin((frame / 90) * 2 * Math.PI);
  return (
    <g transform={`translate(${72} ${Z.series.y}) scale(${breathe}) `}>
      <rect x={0} y={0} width={w} height={Z.series.h} rx={14} fill={rgba(C.ink, 0.72)} />
      <rect x={0} y={0} width={8} height={Z.series.h} rx={4} fill={color} />
      <T x={padX + 8} y={Z.series.h / 2 + size * 0.36} size={size} fill={C.text} ls={2}>{text}</T>
    </g>
  );
};

export type HeadWord = { t: string; c?: string };
/** Pinned 2-line headline on a plate sized to the text; option words in colour. */
export const Headline: React.FC<{ rows: HeadWord[][]; size?: number }> = ({ rows, size = 88 }) => {
  const pitch = 104, space = textW(" ", size);
  const widths = rows.map((r) => r.reduce((a, w, i) => a + textW(w.t, size) + (i ? space : 0), 0));
  const maxW = Math.max(...widths);
  const padX = 36, padY = 24;
  const top = Z.head.y + (Z.head.h - (rows.length * pitch)) / 2;
  return (
    <g>
      <rect x={540 - maxW / 2 - padX} y={top - padY} width={maxW + padX * 2} height={rows.length * pitch + padY * 2 - 8}
        rx={28} fill={rgba(C.ink, 0.62)} />
      {rows.map((r, i) => {
        let x = 540 - widths[i] / 2;
        const y = top + i * pitch + size * 0.86;
        return r.map((w, j) => {
          const el = (
            <text key={`${i}-${j}`} x={x} y={y} {...baseText(size)} fill={w.c ?? C.text}
              stroke={C.ink} strokeWidth={10} strokeLinejoin="round" paintOrder="stroke">{w.t}</text>
          );
          x += textW(w.t, size) + space;
          return el;
        });
      })}
    </g>
  );
};

/** ▶▶ / ◀◀ drawn as triangles (the font has no play glyph). */
export const FastIcon: React.FC<{ x: number; y: number; h: number; fill: string; dir?: 1 | -1 }> = ({ x, y, h, fill, dir = 1 }) => {
  const w = h * 0.62;
  const tri = (ox: number) => dir === 1
    ? `M${ox},${y} L${ox + w},${y + h / 2} L${ox},${y + h} Z`
    : `M${ox + w},${y} L${ox},${y + h / 2} L${ox + w},${y + h} Z`;
  return <g fill={fill}><path d={tri(x)} /><path d={tri(x + w * 0.9)} /></g>;
};

/** Up / down pointer triangle. */
export const Pointer: React.FC<{ x: number; y: number; s: number; fill: string; up: boolean }> = ({ x, y, s, fill, up }) => (
  <path d={up ? `M${x - s},${y + s * 0.8} L${x},${y - s * 0.4} L${x + s},${y + s * 0.8} Z`
    : `M${x - s},${y - s * 0.8} L${x},${y + s * 0.4} L${x + s},${y - s * 0.8} Z`} fill={fill} />
);

export type CapWord = { t: string; s: number; e: number };
export type CapEvent = { s: number; e: number; w: CapWord[] };

/** 2-3 word captions, centred on x 495, spoken word on a sliding yellow box (kit-art s7). */
export const Captions: React.FC<{ events: CapEvent[]; frame: number; y?: number; size?: number }> = ({
  events, frame, y = 1352, size = 80,
}) => {
  const t = frame / FPS;
  const ev = events.find((e) => t >= e.s && t < e.e);
  if (!ev) return null;
  const space = textW(" ", size);
  const ws = ev.w.map((w) => textW(w.t, size));
  const total = ws.reduce((a, b) => a + b, 0) + space * (ev.w.length - 1);
  const x0 = 495 - total / 2;
  const xs: number[] = [];
  let acc = x0;
  ws.forEach((w) => { xs.push(acc); acc += w + space; });
  // index of the word being spoken (last word whose start <= t)
  let k = 0;
  ev.w.forEach((w, i) => { if (t >= w.s - 0.02) k = i; });
  const startF = Math.round(ev.w[k].s * FPS);
  const prevK = Math.max(0, k - 1);
  const m = 1;  // snap: a sliding box left long words half-covered (dark text on dark)
  const bx = xs[prevK] + (xs[k] - xs[prevK]) * m;
  const bw = ws[prevK] + (ws[k] - ws[prevK]) * m;
  const dark = m >= 0.5 ? k : prevK;
  const enter = easeOutBack(prog(frame, Math.round(ev.s * FPS), 6));
  const sc = 0.9 + 0.1 * enter;
  return (
    <g transform={`translate(495 ${y}) scale(${sc}) translate(-495 ${-y})`}>
      <g transform={`translate(${bx + bw / 2} ${y - size * 0.23}) scale(${1 + 0.06 * Math.sin(Math.PI * prog(frame, startF - 1, 5))}) translate(${-(bx + bw / 2)} ${-(y - size * 0.23)})`}>
        <rect x={bx - 14} y={y - size * 0.78} width={bw + 28} height={size * 1.1} rx={12} fill={C.hi} />
      </g>
      {ev.w.map((w, i) => (
        <text key={i} x={xs[i]} y={y} {...baseText(size)} fill={i === dark ? C.bg : C.text}
          stroke={i === dark ? undefined : C.ink} strokeWidth={i === dark ? undefined : 10}
          strokeLinejoin="round" paintOrder="stroke">{w.t}</text>
      ))}
    </g>
  );
};

/** A rounded plate with a 2 px top highlight in the rim tone. */
export const Plate: React.FC<{ x: number; y: number; w: number; h: number; fill: string; r?: number; opacity?: number; rim?: string }> = ({
  x, y, w, h, fill, r = 16, opacity = 1, rim,
}) => (
  <g opacity={opacity}>
    <rect x={x} y={y} width={w} height={h} rx={r} fill={fill} />
    {rim ? <rect x={x + r * 0.6} y={y + 2} width={w - r * 1.2} height={3} rx={1.5} fill={rgba(rim, 0.55)} /> : null}
  </g>
);

/** Rubber stamp (refs-plan item 1): outlined, rotated, vermillion, 2 lines max. */
export const Stamp: React.FC<{ x: number; y: number; lines: string[]; size: number; t: number; color?: string; rot?: number }> = ({
  x, y, lines, size, t, color = C.danger, rot = -3,
}) => {
  if (t <= 0) return null;
  const w = Math.max(...lines.map((l) => textW(l, size, 2))) + 40;
  const h = lines.length * size * 1.04 + 18;
  const s = 1.12 - 0.12 * easeOutBack(t, 2.2);   // a small slam: never grows into neighbours
  return (
    <g transform={`translate(${x + w / 2} ${y + h / 2}) rotate(${rot}) scale(${s}) translate(${-w / 2} ${-h / 2})`} opacity={clamp01(t * 3)}>
      <rect x={0} y={0} width={w} height={h} rx={10} fill={rgba(C.ink, 0.8)} stroke={color} strokeWidth={6} />
      {lines.map((l, i) => (
        <T key={i} x={w / 2} y={12 + size * 0.86 + i * size * 1.04} size={size} fill={color} anchor="middle" ls={2}>{l}</T>
      ))}
    </g>
  );
};

/** Tag with an outline (refs-plan item 1: "MOST PEOPLE PICK THIS"). */
export const Tag: React.FC<{ x: number; y: number; lines: string[]; size: number; t: number; color?: string }> = ({
  x, y, lines, size, t, color = C.text,
}) => {
  if (t <= 0) return null;
  const w = Math.max(...lines.map((l) => textW(l, size, 1))) + 32;
  const h = lines.length * size * 1.1 + 18;
  const s = 0.7 + 0.3 * easeOutBack(t);
  return (
    <g transform={`translate(${x} ${y}) scale(${s}) translate(${-x} ${-y})`}>
      <rect x={x} y={y} width={w} height={h} rx={12} fill={rgba(C.ink, 0.78)} stroke={color} strokeWidth={3} />
      {lines.map((l, i) => (
        <T key={i} x={x + 16} y={y + 10 + size * 0.88 + i * size * 1.1} size={size} fill={color} ls={1}>{l}</T>
      ))}
    </g>
  );
};

export const chipTones = (c: string) => tones(c);
