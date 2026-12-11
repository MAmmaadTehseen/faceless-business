// Explain.tsx: reusable "explain" Short. One beat = one PART on the stage (hook, icon, bignum, compare, map,
// timeline, scale, people, quote, verdict, takeaway). Every text is measured and placed in lab/explain/build.py;
// this file only draws. Every frame is a pure function of (frame, props).
import React, { useEffect, useState } from "react";
import { AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame } from "remotion";
import { C, FONT, W, H, clamp01, easeOutBack, easeOutCubic, mix, prog, rgba, textW } from "./kit/core";
import { CapEvent, useKitFont } from "./kit/text";
import { Grain, Vignette } from "./kit/world";
import { Drift } from "./vendor/remocn/drift";
import { EndCard, EndCardProps } from "./kit/endcard";
import { People, Pose } from "./explain/People";
import { OrbitRing, Planet, SpaceSky } from "./kit/space";
import { StarField, makeStars } from "./kit/world";
import { ActingLayer, ActingP } from "./acting/Scene";
import { Card, CardP } from "./acting/Cards";

const AR_FONT = "Noto Naskh Arabic Bold";
type Box = { x: number; y: number; w: number; h: number };
type Txt = { id: string; t: string; x: number; y: number; size: number; fill: string; anchor: "start" | "middle" | "end"; box: string; from: number; to: number; ar?: boolean; dyn?: boolean; own?: boolean };
type Shape = { t: string; fill: string; stroke?: string; sw?: number; opacity?: number; cx?: number; cy?: number; r?: number; rx?: number; ry?: number; x?: number; y?: number; w?: number; h?: number; d?: string; points?: string; anim?: string };
type Part = Record<string, any> & { type: string; from: number; to: number };
type Theme = { name: string; outline: string | null; ow: number; lines: boolean; bg: string; plateA: number; blob: boolean; soft: boolean };
const FLAT: Theme = { name: "flat", outline: null, ow: 0, lines: false, bg: "planes", plateA: 0.55, blob: false, soft: false };
export type ExplainProps = {
  frames: number; seed: string; accent: string; accent2: string; bg: string; chip: Box & { from?: number }; head: Box; stage: Box;
  texts: Txt[]; parts: Part[]; icons: Record<string, { shapes: Shape[] }>; captions: CapEvent[]; cap: { y: number; size: number; gap?: number };
  mode: string; arabic: boolean; theme?: Theme; endcard?: EndCardProps; progress?: { y: number; starts: number[] };
  // acting scenes (lab/explain/acting.py): a cartoon cast acts every sentence; each part becomes a pop-up overlay (ovl)
  acting?: ActingP & { cards?: (CardP | null)[]; tint?: { fill: string; o: number; blend: string } };
};
type Ovl = { tx: number; ty: number; s: number; plate: Box; bare?: boolean };
const th = (p: ExplainProps): Theme => p.theme ?? FLAT;

/** easeOutExpo: entrances land fast and settle (claude-remotion-skill motion rules). */
const outExpo = (t: number): number => (t >= 1 ? 1 : 1 - Math.pow(2, -10 * clamp01(t)));

const useArabicFont = (on: boolean): void => {
  const [handle] = useState(() => (on ? delayRender("arabic font") : null));
  useEffect(() => {
    if (handle === null) return;
    const face = new FontFace(AR_FONT, `url('${staticFile("fonts/NotoNaskhArabic-Bold.ttf")}') format('truetype')`);
    face.load().then((f) => { document.fonts.add(f); continueRender(handle); }).catch(() => continueRender(handle));
  }, [handle]);
};

const fillOf = (c: string, p: ExplainProps) =>
  c === "accent" ? p.accent : c === "accent2" ? p.accent2 : c === "muted" ? C.muted : c === "myth" ? "#FF5A4E" : c === "fact" ? "#3DDC84" : C.text;

/** a number counting up to its final text (same characters, never wider than the final string) */
export const countText = (final: string, u: number): string => {
  const m = final.match(/^([^0-9]*)([0-9][0-9,]*)(\.[0-9]+)?(.*)$/);
  if (!m || u >= 1) return final;
  const n = parseInt(m[2].replace(/,/g, ""), 10);
  if (!isFinite(n) || n < 10) return final;
  const v = Math.round(n * easeOutCubic(u));
  const s = m[2].includes(",") ? v.toLocaleString("en-US") : String(v);
  return `${m[1]}${s}${m[3] ? m[3].replace(/[0-9]/g, "0") : ""}${m[4]}`;
};

const TextItem: React.FC<{ t: Txt; p: ExplainProps; f: number }> = ({ t, p, f }) => {
  const a = t.from > 0 ? easeOutBack(prog(f, t.from, 8)) : 1;
  const sc = 0.85 + 0.15 * a;   // a beat change never shows an empty picture zone: new text starts visible
  const txt = t.t;   // no count-up: a sampled frame must never show a number different from the one said
  return (
    <text x={t.x} y={t.y} fontFamily={t.ar ? AR_FONT : FONT} fontWeight={800} fontSize={t.size} fill={fillOf(t.fill, p)} textAnchor={t.anchor}
      direction={t.ar ? "rtl" : undefined} opacity={t.from > 0 ? clamp01(0.6 + a * 0.8) : 1} stroke={C.ink} strokeWidth={t.size >= 60 ? 8 : 5}
      strokeLinejoin="round" paintOrder="stroke"
      transform={sc !== 1 ? `translate(${t.x} ${t.y}) scale(${sc}) translate(${-t.x} ${-t.y})` : undefined}>{txt}</text>
  );
};

const Shapes: React.FC<{ shapes: Shape[]; f: number; t?: Theme; under?: boolean }> = ({ shapes, f, t = FLAT, under = false }) => (
  <g>
    {shapes.map((s, i) => {
      let tr = "";
      if (s.anim === "bob") tr = `translate(0 ${-5 * Math.sin(f / 9 + i)})`;
      if (s.anim === "pulse") tr = `translate(${s.cx ?? 100} ${s.cy ?? 100}) scale(${1 + 0.05 * Math.sin(f / 7)}) translate(${-(s.cx ?? 100)} ${-(s.cy ?? 100)})`;
      if (s.anim === "spin") tr = `rotate(${(f * 3) % 360} ${s.cx ?? 100} ${s.cy ?? 100})`;
      if (s.anim === "drip") tr = `translate(0 ${((f % 40) / 40) * 30})`;
      // under = the theme's outline pass: every shape drawn fat in the outline colour, painted first
      const c = under
        ? { fill: s.fill === "none" ? "none" : (t.outline as string), stroke: t.outline as string, strokeWidth: (s.sw ?? 0) + t.ow * 2 * (200 / 300), opacity: (s.opacity ?? 1) < 0.5 ? 0 : 1, strokeLinejoin: "round" as const }
        : t.lines
          ? { fill: s.fill, stroke: t.name === "storybook" && s.stroke ? (t.outline as string) : s.stroke, strokeWidth: s.sw, opacity: (s.opacity ?? 1) * (t.soft ? 0.9 : 1), strokeLinejoin: "round" as const }
          : { fill: s.fill, stroke: s.fill === "none" ? s.stroke : undefined, strokeWidth: s.fill === "none" ? s.sw : undefined, opacity: s.opacity ?? 1, strokeLinejoin: "round" as const };
      let el: React.ReactNode = null;
      if (s.t === "circle") el = <circle cx={s.cx} cy={s.cy} r={s.r} {...c} />;
      if (s.t === "ellipse") el = <ellipse cx={s.cx} cy={s.cy} rx={s.rx} ry={s.ry} {...c} />;
      if (s.t === "rect") el = <rect x={s.x} y={s.y} width={s.w} height={s.h} rx={s.rx} {...c} />;
      if (s.t === "path") el = <path d={s.d} {...c} />;
      if (s.t === "polygon") el = <polygon points={s.points} {...c} />;
      return <g key={i} transform={tr}>{el}</g>;
    })}
  </g>
);

const Icon: React.FC<{ p: ExplainProps; name: string; b: Box; f: number; glow?: boolean }> = ({ p, name, b, f, glow = true }) => {
  const ic = p.icons[name];
  if (!ic) return null;
  const cx = b.x + b.w / 2, cy = b.y + b.h / 2;
  const bob = 8 * Math.sin(f / 14);
  return (
    <g>
      {glow && th(p).name === "flat" ? <ellipse cx={cx + b.w * 0.12} cy={cy + b.h * 0.46} rx={b.w * 0.42} ry={b.h * 0.07} fill={rgba("#000000", 0.25)} /> : null}
      {glow && th(p).name !== "flat" && [0.62, 0.5, 0.4].map((k, i) => <circle key={i} cx={cx} cy={cy} r={b.w * k} fill={rgba(p.accent, 0.05 + 0.03 * i)} />)}
      <g transform={`translate(${b.x} ${b.y + bob}) scale(${b.w / 200})`}>
        {th(p).outline && th(p).ow >= 4 ? <Shapes shapes={ic.shapes} f={f} t={th(p)} under /> : null}
        <Shapes shapes={ic.shapes} f={f} t={th(p)} />
        {th(p).name === "blueprint" ? <rect x={6} y={6} width={188} height={188} fill="none" stroke={rgba("#DCEBFF", 0.35)} strokeWidth={1.5} strokeDasharray="6 6" /> : null}
      </g>
    </g>
  );
};

const Plate: React.FC<{ b: Box; rim?: string; r?: number; o?: number; t?: Theme }> = ({ b, rim, r = 28, o = 0.72, t = FLAT }) => (
  <g>
    {t.name === "flat" || t.name === "geometric" ? <rect x={b.x + 12} y={b.y + 12} width={b.w} height={b.h} rx={r} fill={rgba("#000000", 0.3)} /> : null}
    <rect x={b.x} y={b.y} width={b.w} height={b.h} rx={t.name === "cartoon" ? 36 : t.name === "blueprint" ? 6 : r}
      fill={t.name === "storybook" ? rgba("#F3E3C3", 0.1) : rgba(C.ink, o)}
      stroke={t.outline && t.name !== "blueprint" ? t.outline : rim} strokeWidth={t.name === "cartoon" ? 8 : rim || t.outline ? 4 : 0}
      strokeDasharray={t.name === "blueprint" ? "14 8" : undefined} />
    {t.name === "cartoon" && rim ? <rect x={b.x + 8} y={b.y + 8} width={b.w - 16} height={b.h - 16} rx={28} fill="none" stroke={rim} strokeWidth={4} /> : null}
  </g>
);

const PartView: React.FC<{ part: Part; p: ExplainProps; f: number }> = ({ part, p, f }) => {
  const lf = f - part.from;
  const S = p.stage;
  if (p.acting && part.type === "people") return null;   // the cast acts it instead
  switch (part.type) {
    case "hook":
    case "icon": {
      // growth sprint A: the hook subject moves from frame 0 (punch-in, sway and a pulsing ring), never a still card
      const hk = part.type === "hook" && !part.variant && !p.acting;
      const bx = part.box, hcx = bx.x + bx.w / 2, hcy = bx.y + bx.h / 2;
      const punch = hk ? 1.1 - 0.1 * outExpo(prog(lf, 0, 16)) : 1;
      const sway = hk ? 4 * Math.sin(f / 7) : 0;
      const ring = (lf % 24) / 24;
      return (
        <g>
          {hk ? <circle cx={hcx} cy={hcy} r={bx.w * (0.5 + 0.16 * ring)} fill="none" stroke={rgba(p.accent, 0.45 * (1 - ring))} strokeWidth={10} /> : null}
          <g transform={hk ? `translate(${hcx} ${hcy}) rotate(${sway}) scale(${punch}) translate(${-hcx} ${-hcy})` : undefined}>
            {part.namecard ? <Plate b={part.box} rim={p.accent} o={0.75} t={th(p)} /> : p.acting ? null : <Icon p={p} name={part.icon} b={part.box} f={f} />}
          </g>
          {part.badge ? (() => {
            const bd = part.badge, a = easeOutBack(prog(f, Math.max(part.from, 4), 10)), t = p.texts.find((x) => x.id.endsWith("badge") && x.from === part.from);
            const bcx = bd.x + bd.w / 2, bcy = bd.y + bd.h / 2;
            return (
              <g transform={`translate(${bcx} ${bcy}) rotate(${-6 + 1.5 * Math.sin(f / 9)}) scale(${0.6 + 0.4 * a}) translate(${-bcx} ${-bcy})`} opacity={clamp01(0.6 + a)}>
                <rect x={bd.x} y={bd.y} width={bd.w} height={bd.h} rx={bd.h / 2} fill={p.accent} stroke={C.ink} strokeWidth={6} />
                {t ? <text x={t.x} y={t.y} fontFamily={FONT} fontWeight={800} fontSize={t.size} fill={C.ink} textAnchor="middle">{t.t}</text> : null}
              </g>
            );
          })() : null}
        </g>
      );
    }
    case "bignum": {
      const u = easeOutCubic(prog(lf, 6, 18));
      const cx = p.stage.x + (p.stage.w - 136) / 2 + 52;
      const sweep = ((lf % 50) / 50) * 360 * u;   // a light runs along the underline: the card is never frozen
      return (
        <g>
          {[0, 1, 2].map((k) => <circle key={k} cx={cx} cy={part.y - part.size * 0.35} r={part.size * (0.9 + 0.25 * k) + 6 * Math.sin(lf / 12 + k)}
            fill="none" stroke={rgba(p.accent, 0.08 - 0.02 * k)} strokeWidth={10} />)}
          <rect x={cx - 180 * u} y={part.y + 34} width={360 * u} height={12} rx={6} fill={p.accent} />
          <rect x={cx - 180 + sweep} y={part.y + 34} width={36 * u} height={12} rx={6} fill={rgba("#FFFFFF", 0.55)} />
        </g>
      );
    }
    case "compare":
    case "scale": {
      return (
        <g>
          <line x1={S.x + 60} y1={part.cols[0].base} x2={S.x + S.w - 60} y2={part.cols[0].base} stroke={rgba("#F5F7FA", 0.35)} strokeWidth={4} strokeLinecap="round" />
          {part.cols.map((c: any, i: number) => {
            const u = outExpo(prog(lf, 2 + i * 8, 12));   // bars are up within half a second
            const h = c.h * u, col = i === 0 ? p.accent : p.accent2;
            // scale keeps an exact bar (the judge caught an icon whose drawn size misstated the ratio); the icon rides on top
            const ic = part.type === "scale" && c.icon && p.icons[c.icon] ? c.icon : null;
            return (
              <g key={i}>
                {th(p).name === "flat" ? <rect x={c.x - c.w / 2 + 14} y={c.base - h + 14} width={c.w} height={Math.max(0, h - 14)} fill={rgba("#000000", 0.28)} /> : null}
                <rect x={c.x - c.w / 2} y={c.base - h} width={c.w} height={Math.max(0, h)} rx={th(p).name === "flat" || th(p).name === "blueprint" ? 0 : Math.min(18, c.w / 4)} fill={th(p).name === "blueprint" ? rgba(col, 0.35) : col}
                  stroke={th(p).outline ?? undefined} strokeWidth={th(p).outline ? th(p).ow : 0} />
                <rect x={c.x - c.w / 2 + 12} y={c.base - h + 10} width={Math.max(0, c.w * 0.18)} height={Math.max(0, h - 20)} rx={6} fill={rgba("#FFFFFF", 0.18)} />
                {u >= 1 ? <rect x={c.x - c.w / 2} y={c.base - h + (h - 24) * (1 - ((lf + i * 25) % 60) / 60)} width={c.w} height={24} fill={rgba("#FFFFFF", 0.16)} /> : null}
                {ic && Math.min(90, h - 20, c.w - 20) >= 40 ? (() => { const z = Math.min(90, h - 20, c.w - 20); return <Icon p={p} name={ic} b={{ x: c.x - z / 2, y: c.base - h + 10, w: z, h: z }} f={f} glow={false} />; })() : null}
              </g>
            );
          })}
        </g>
      );
    }
    case "map": {
      const z = 1.1 - 0.1 * easeOutCubic(prog(lf, 0, 24));
      const b = part.clip;
      const cx = b.x + b.w / 2, cy = b.y + b.h / 2;
      const id = `clip${part.from}`;
      return (
        <g>
          <defs><clipPath id={id}><rect x={b.x} y={b.y} width={b.w} height={b.h} rx={26} /></clipPath></defs>
          <rect x={b.x} y={b.y} width={b.w} height={b.h} rx={26} fill={mix(p.bg, "#1B3A5C", 0.55)} />
          <g clipPath={`url(#${id})`}>
            <g transform={`translate(${cx} ${cy}) scale(${z}) translate(${-cx} ${-cy})`}>
              {part.land.map((l: any, i: number) => <path key={i} d={l.d} fill="#3A4558" stroke={rgba(C.ink, 0.6)} strokeWidth={2} />)}
              {part.high.map((l: any, i: number) => {
                const u = prog(lf, 6 + l.i * 14, 14);
                return <path key={`h${i}`} d={l.d} fill={mix("#3A4558", l.i % 2 === 0 ? p.accent : p.accent2, u)} stroke="#F5F7FA" strokeWidth={3 * u} />;
              })}
              {part.anchors.map((a: number[], i: number) => {
                const u = prog(lf, 10 + i * 14, 10);
                return <circle key={`a${i}`} cx={a[0]} cy={a[1]} r={(10 + 4 * Math.sin(lf / 5)) * u} fill="#F5F7FA" stroke={C.ink} strokeWidth={3} />;
              })}
            </g>
          </g>
          <rect x={b.x} y={b.y} width={b.w} height={b.h} rx={26} fill="none" stroke={rgba("#F5F7FA", 0.25)} strokeWidth={3} />
        </g>
      );
    }
    case "timeline": {
      const L = part.line;
      const u = 0.35 + 0.65 * outExpo(prog(lf, 0, 20));   // the line is already a third drawn on the first frame
      return (
        <g>
          <line x1={L.x} y1={L.y0} x2={L.x} y2={L.y0 + (L.y1 - L.y0) * u} stroke={rgba("#F5F7FA", 0.5)} strokeWidth={8} strokeLinecap="round" />
          {part.dots.map((d: any, i: number) => {
            const a = f >= d.from ? Math.max(0.6, easeOutBack(prog(f, d.from, 8))) : 0;
            const ring = ((f - d.from) % 40) / 40;
            return (
              <g key={i}>
                {f >= d.from ? <circle cx={L.x} cy={d.y} r={18 + 26 * ring} fill="none" stroke={rgba(p.accent, 0.5 * (1 - ring))} strokeWidth={4} /> : null}
                <circle cx={L.x} cy={d.y} r={18 * a} fill={p.accent} stroke={C.ink} strokeWidth={5} />
              </g>
            );
          })}
          <circle cx={L.x} cy={L.y0 + (L.y1 - L.y0) * u * (0.5 + 0.5 * Math.sin(lf / 18))} r={7} fill="#F5F7FA" opacity={0.8} />
        </g>
      );
    }
    case "people":
      return <People left={part.left as Pose} right={part.right as Pose} xl={part.xl} xr={part.xr} ground={part.ground} h={part.h} lf={lf} accent={p.accent} />;
    case "quote":
      return (
        <g>
          <Plate b={part.plate} rim={rgba(p.accent, 0.7)} t={th(p)} />
          <text x={part.plate.x + 40} y={part.plate.y + 120} fontFamily={FONT} fontWeight={800} fontSize={150} fill={rgba(p.accent, 0.22)}>“</text>
        </g>
      );
    case "verdict": {
      const b = part.stampBox;
      const a = easeOutBack(prog(lf, 0, 7), 2.2);
      const col = part.stamp === "MYTH" ? "#FF5A4E" : "#3DDC84";
      const s = 1.15 - 0.15 * a;
      return (
        <g opacity={clamp01(0.6 + a * 2)} transform={`translate(${b.x + b.w / 2} ${b.y + b.h / 2}) rotate(${-5 + 1.2 * Math.sin(lf / 10)}) scale(${s}) translate(${-(b.x + b.w / 2)} ${-(b.y + b.h / 2)})`}>
          <rect x={b.x} y={b.y} width={b.w} height={b.h} rx={18} fill={rgba(C.ink, 0.75)} stroke={col} strokeWidth={10} />
          <rect x={b.x + 16} y={b.y + 16} width={b.w - 32} height={b.h - 32} rx={10} fill="none" stroke={col} strokeWidth={3} />
          <text x={b.x + b.w / 2} y={b.y + 158} fontFamily={FONT} fontWeight={800} fontSize={150} fill={col} textAnchor="middle" letterSpacing={6}>{part.stamp}</text>
        </g>
      );
    }
    case "takeaway": {
      const g = 0.35 + 0.3 * (0.5 + 0.5 * Math.sin(lf / 14));
      const b = part.plate;
      return (
        <g>
          <rect x={b.x - 8} y={b.y - 8} width={b.w + 16} height={b.h + 16} rx={34} fill="none" stroke={rgba(p.accent, g)} strokeWidth={6} />
          <Plate b={b} rim={p.accent} o={0.8} t={th(p)} />
        </g>
      );
    }
    default:
      return null;
  }
};

/** Captions with a real gap between words (the highlight box is padded 14 px each side; gap 38 keeps neighbours clear). */
const ExplainCaptions: React.FC<{ events: CapEvent[]; frame: number; y: number; size: number; gap: number }> = ({ events, frame, y, size, gap }) => {
  const t = frame / 30;
  const ev = events.find((e) => t >= e.s && t < e.e);
  if (!ev) return null;
  const ws = ev.w.map((w) => textW(w.t, size));
  const total = ws.reduce((a, b) => a + b, 0) + gap * (ev.w.length - 1);
  const xs: number[] = [];
  let acc = 495 - total / 2;
  ws.forEach((w) => { xs.push(acc); acc += w + gap; });
  let k = 0;
  ev.w.forEach((w, i) => { if (t >= w.s - 0.02) k = i; });
  const sc = 0.9 + 0.1 * easeOutBack(prog(frame, Math.round(ev.s * 30), 6));
  return (
    <g transform={`translate(495 ${y}) scale(${sc}) translate(-495 ${-y})`}>
      <rect x={xs[k] - 14} y={y - size * 0.78} width={ws[k] + 28} height={size * 1.1} rx={12} fill={C.hi} />
      {ev.w.map((w, i) => (
        <text key={i} x={xs[i]} y={y} fontFamily={FONT} fontWeight={800} fontSize={size} fill={i === k ? C.bg : C.text}
          stroke={i === k ? undefined : C.ink} strokeWidth={i === k ? undefined : 10} strokeLinejoin="round" paintOrder="stroke">{w.t}</text>
      ))}
    </g>
  );
};

/** Lower third (under the captions, where the Shorts UI sits): a quiet animated scene per theme, never text. */
const LowerScene: React.FC<{ p: ExplainProps; f: number }> = ({ p, f }) => {
  const t = th(p), y0 = 1470, A = p.accent;
  if (t.bg === "space") return null;   // the planet already fills it
  if (t.bg === "planes") {   // a flat globe rising from the bottom, meridians turning
    const cx = 540, cy = 2380, r = 900;
    return (
      <g>
        <circle cx={cx} cy={cy} r={r} fill={mix(p.bg, A, 0.22)} />
        <circle cx={cx + 40} cy={cy + 30} r={r} fill={rgba("#000000", 0.18)} />
        {[0, 1, 2, 3, 4, 5].map((i) => {
          const ph = ((f / 240 + i / 6) % 1) * Math.PI;
          return <ellipse key={i} cx={cx} cy={cy} rx={Math.abs(Math.cos(ph)) * r} ry={r} fill="none" stroke={rgba(A, 0.25)} strokeWidth={3} />;
        })}
        {[0, 1].map((i) => <ellipse key={`c${i}`} cx={((f * (0.6 + 0.3 * i) + 300 * i) % 1300) - 110} cy={y0 + 120 + 90 * i} rx={90} ry={26} fill={rgba("#FFFFFF", 0.1)} />)}
      </g>
    );
  }
  if (t.bg === "grid") {   // two meshing gears and a ruler
    const gear = (cx: number, cy: number, r: number, n: number, a: number) => {
      const pts: string[] = [];
      for (let i = 0; i < n * 2; i++) { const ang = a + (Math.PI * i) / n; const rr = i % 2 ? r : r * 1.16; pts.push(`${cx + Math.cos(ang) * rr},${cy + Math.sin(ang) * rr}`); }
      return <g><polygon points={pts.join(" ")} fill="none" stroke={rgba("#DCEBFF", 0.35)} strokeWidth={3} /><circle cx={cx} cy={cy} r={r * 0.3} fill="none" stroke={rgba(A, 0.6)} strokeWidth={4} /></g>;
    };
    return (
      <g>
        {gear(250, 1720, 150, 12, f / 40)}
        {gear(250 + 150 * 2.05, 1720 + 30, 150, 12, -f / 40 + Math.PI / 12)}
        <line x1={60} y1={1540} x2={1020} y2={1540} stroke={rgba("#DCEBFF", 0.3)} strokeWidth={3} />
        {Array.from({ length: 25 }, (_, i) => <line key={i} x1={60 + i * 40} y1={1540} x2={60 + i * 40} y2={1540 + (i % 5 ? 14 : 28)} stroke={rgba("#DCEBFF", 0.3)} strokeWidth={2} />)}
      </g>
    );
  }
  if (t.bg === "dots") {   // cartoon hills with bold outlines and a bouncing ball
    const bx = ((f * 4) % 1300) - 110, by = 1640 - Math.abs(Math.sin(f / 9)) * 120;
    return (
      <g stroke="#0B0B10" strokeWidth={8} strokeLinejoin="round">
        <path d={`M -20 1700 Q 270 ${1560 + 10 * Math.sin(f / 30)} 560 1690 T 1100 1660 V 1940 H -20 Z`} fill={mix(p.bg, A, 0.45)} />
        <path d="M -20 1800 Q 360 1700 700 1800 T 1100 1780 V 1940 H -20 Z" fill={mix(p.bg, A, 0.25)} />
        <circle cx={bx} cy={by} r={34} fill={A} />
      </g>
    );
  }
  if (t.bg === "paper") {   // storybook hills, sun and birds in ink
    const ink = "#4A2E14";
    return (
      <g>
        <circle cx={820} cy={1640} r={110} fill={rgba("#F2C46B", 0.35)} stroke={rgba(ink, 0.5)} strokeWidth={4} />
        <path d="M -20 1720 Q 300 1600 620 1720 T 1100 1700 V 1940 H -20 Z" fill={rgba("#C9A56A", 0.35)} stroke={rgba(ink, 0.55)} strokeWidth={5} />
        <path d="M -20 1820 Q 420 1730 760 1830 T 1100 1810 V 1940 H -20 Z" fill={rgba("#8E6B3A", 0.35)} stroke={rgba(ink, 0.55)} strokeWidth={5} />
        {[0, 1, 2].map((i) => {
          const x = ((f * (1.1 + 0.2 * i) + 340 * i) % 1300) - 110, y = 1560 + 40 * i + 8 * Math.sin(f / 8 + i);
          return <path key={i} d={`M ${x - 22} ${y} q 11 -14 22 0 q 11 -14 22 0`} fill="none" stroke={rgba(ink, 0.7)} strokeWidth={4} strokeLinecap="round" />;
        })}
      </g>
    );
  }
  if (t.bg === "stars") {   // an arcade of plain arches with a slow light passing through them
    const n = 6, w = 1080 / n;
    return (
      <g>
        {Array.from({ length: n }, (_, i) => {
          const x = i * w, glow = 0.12 + 0.18 * Math.max(0, Math.cos((f / 50 - i * 0.6) % (2 * Math.PI)));
          return (
            <g key={i}>
              <path d={`M ${x + 14} 1940 V 1660 Q ${x + w / 2} 1500 ${x + w - 14} 1660 V 1940`} fill={rgba(A, glow)} stroke={rgba(A, 0.55)} strokeWidth={4} />
            </g>
          );
        })}
        <line x1={0} y1={1640} x2={1080} y2={1640} stroke={rgba(A, 0.25)} strokeWidth={3} />
      </g>
    );
  }
  if (t.bg === "circuit") {   // AI Shift Daily: a signal line with packets running along it, over a soft floor glow
    const pts: string[] = [];
    for (let x = 0; x <= 1080; x += 20) pts.push(`${x},${1700 + 46 * Math.sin(x / 90 + f / 14) * Math.sin(x / 420 + f / 70)}`);
    return (
      <g>
        <rect x={0} y={1560} width={1080} height={380} fill={rgba(A, 0.05)} />
        <polyline points={pts.join(" ")} fill="none" stroke={rgba(A, 0.55)} strokeWidth={4} strokeLinejoin="round" />
        {[0, 1, 2].map((i) => {
          const x = ((f * 7 + i * 360) % 1200) - 60;
          return <rect key={i} x={x - 14} y={1820} width={28} height={10} rx={5} fill={rgba(A, 0.7)} />;
        })}
        <line x1={0} y1={1825} x2={1080} y2={1825} stroke={rgba(A, 0.18)} strokeWidth={2} />
      </g>
    );
  }
  return null;
};

/** theme background: flat shadow planes, blueprint grid, cartoon dots, paper grain, geometric stars */
const Backdrop: React.FC<{ p: ExplainProps; f: number }> = ({ p, f }) => {
  const t = th(p);
  const drift = (f * 0.4) % 120;
  if (t.bg === "planes") {
    return (
      <g>
        <polygon points={`0,${1200 + 30 * Math.sin(f / 60)} 1080,${700 + 30 * Math.sin(f / 70)} 1080,1920 0,1920`} fill={mix(p.bg, "#000000", 0.25)} />
        <polygon points={`0,${1560 + 20 * Math.sin(f / 50)} 1080,${1260 + 20 * Math.sin(f / 80)} 1080,1920 0,1920`} fill={mix(p.bg, "#000000", 0.4)} />
        <circle cx={880 + 20 * Math.sin(f / 90)} cy={300} r={260} fill={mix(p.bg, p.accent, 0.1)} />
      </g>
    );
  }
  if (t.bg === "grid") {
    const lines = [];
    for (let x = -120; x <= 1080 + 120; x += 60) lines.push(<line key={`x${x}`} x1={x + drift / 2} y1={0} x2={x + drift / 2} y2={H} stroke={rgba("#DCEBFF", x % 240 === 0 ? 0.13 : 0.06)} strokeWidth={x % 240 === 0 ? 2 : 1} />);
    for (let y = -120; y <= 1920 + 120; y += 60) lines.push(<line key={`y${y}`} x1={0} y1={y + drift / 2} x2={W} y2={y + drift / 2} stroke={rgba("#DCEBFF", y % 240 === 0 ? 0.13 : 0.06)} strokeWidth={y % 240 === 0 ? 2 : 1} />);
    return (
      <g>
        <rect x={0} y={0} width={W} height={H} fill={mix(p.bg, "#0B2A55", 0.55)} />
        {lines}
        <circle cx={860} cy={1580} r={220} fill="none" stroke={rgba("#DCEBFF", 0.12)} strokeWidth={2} strokeDasharray="10 8" transform={`rotate(${f * 0.3} 860 1580)`} />
        <line x1={640} y1={1580} x2={1080} y2={1580} stroke={rgba("#DCEBFF", 0.1)} strokeWidth={2} />
      </g>
    );
  }
  if (t.bg === "dots") {
    const d = [];
    for (let y = 0; y < 26; y++) for (let x = 0; x < 15; x++) d.push(<circle key={`${x}-${y}`} cx={x * 76 + (y % 2) * 38} cy={y * 76 + drift * 0.3} r={7} fill={rgba(p.accent, 0.07)} />);
    return <g><rect x={0} y={0} width={W} height={H} fill={mix(p.bg, p.accent, 0.08)} />{d}</g>;
  }
  if (t.bg === "paper") {
    const g = [];
    for (let i = 0; i < 260; i++) {
      const x = (Math.sin(i * 12.9898) * 43758.5453) % 1, y = (Math.sin(i * 78.233) * 12345.6789) % 1;
      g.push(<circle key={i} cx={Math.abs(x) * W} cy={Math.abs(y) * H} r={1 + (i % 3)} fill={rgba("#F3E3C3", 0.05 + (i % 4) * 0.015)} />);
    }
    return (
      <g>
        <rect x={0} y={0} width={W} height={H} fill={mix(p.bg, "#6B4A22", 0.35)} />
        {g}
        <rect x={18} y={18} width={W - 36} height={H - 36} rx={20} fill="none" stroke={rgba("#F3E3C3", 0.14)} strokeWidth={3} />
      </g>
    );
  }
  if (t.bg === "space") {
    // deep navy sky, slow-turning star field, a lit planet with its terminator and an orbit ring (Escape Velocity)
    const stars = makeStars(p.seed, 1.4);
    return (
      <g>
        <SpaceSky w={W} h={H} />
        <StarField stars={stars} frame={f} ox={540} oy={960} rot={f * 0.0006} />
        <OrbitRing x={900} y={1640} r={520} color={p.accent} opacity={0.22} dash={14} offset={-f * 0.6} width={3} />
        <Planet id="bgplanet" x={900 + 6 * Math.sin(f / 200)} y={1640} r={300} color="#3A5BA0" lx={300} ly={900} />
      </g>
    );
  }
  if (t.bg === "stars") {
    const star = (cx: number, cy: number, r: number) => {
      const pts: string[] = [];
      for (let i = 0; i < 16; i++) { const a = (Math.PI * 2 * i) / 16 - Math.PI / 2; const rr = i % 2 === 0 ? r : r * 0.62; pts.push(`${cx + Math.cos(a) * rr},${cy + Math.sin(a) * rr}`); }
      return pts.join(" ");
    };
    const st = [];
    for (let y = 0; y < 13; y++) for (let x = 0; x < 8; x++) {
      const cx = x * 160 + (y % 2) * 80, cy = y * 160 + (drift * 0.25) % 160 - 80;
      st.push(<polygon key={`${x}-${y}`} points={star(cx, cy, 58)} fill="none" stroke={rgba(p.accent, 0.17)} strokeWidth={2.5} />);
      st.push(<rect key={`r${x}-${y}`} x={cx - 26} y={cy - 26} width={52} height={52} fill="none" stroke={rgba(p.accent, 0.1)} strokeWidth={2} transform={`rotate(45 ${cx} ${cy})`} />);
    }
    return <g>{st}</g>;
  }
  if (t.bg === "circuit") {   // AI Shift Daily: dark graphite, a circuit-trace grid with pulses travelling on it
    const tr = [];
    for (let i = 0; i < 9; i++) {
      const y = 140 + i * 210, x0 = (i * 173) % 400, x1 = 680 + ((i * 97) % 360), yy = y + (i % 2 ? 90 : -90);
      const d = `M ${x0} ${y} H ${x0 + 240} L ${x0 + 330} ${yy} H ${x1}`;
      const ph = ((f / 90 + i * 0.37) % 1);
      tr.push(<path key={`t${i}`} d={d} fill="none" stroke={rgba(p.accent, 0.1)} strokeWidth={3} />);
      tr.push(<circle key={`a${i}`} cx={x0} cy={y} r={7} fill="none" stroke={rgba(p.accent, 0.2)} strokeWidth={3} />);
      tr.push(<circle key={`b${i}`} cx={x1} cy={yy} r={7} fill={rgba(p.accent, 0.16)} />);
      tr.push(<path key={`p${i}`} d={d} fill="none" stroke={rgba(p.accent, 0.45)} strokeWidth={4} pathLength={1} strokeDasharray="0.06 0.94" strokeDashoffset={-ph} />);
    }
    return <g><rect x={0} y={0} width={W} height={H} fill={mix(p.bg, "#1B2230", 0.35)} />{tr}</g>;
  }
  return null;
};

export const Explain: React.FC<ExplainProps> = (p) => {
  useKitFont();
  useArabicFont(p.arabic);
  const f = Math.min(useCurrentFrame(), p.frames - 1);
  const cur = p.parts.filter((q) => f >= q.from && f < q.to);
  // the previous picture stays (fading) under the incoming one for its first 12 frames: never a near-empty frame
  const prevPart = cur.length && cur[0].from > 0 && f < cur[0].from + 12 ? p.parts.find((q) => q.to === cur[0].from) : undefined;
  const blobs = [0, 1, 2].map((i) => ({
    x: 540 + 380 * Math.sin(f / (110 + 30 * i) + i * 2.1), y: 900 + 520 * Math.cos(f / (140 + 20 * i) + i), r: 520 - 80 * i,
  }));
  return (
    <AbsoluteFill style={{ backgroundColor: p.bg }}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        <defs>
          <radialGradient id="blob"><stop offset="0" stopColor={p.accent} stopOpacity={0.16} /><stop offset="1" stopColor={p.accent} stopOpacity={0} /></radialGradient>
          <linearGradient id="shade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#000" stopOpacity={0} /><stop offset="1" stopColor="#000" stopOpacity={0.35} /></linearGradient>
          <linearGradient id="topdim" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#000" stopOpacity={0.45} /><stop offset="1" stopColor="#000" stopOpacity={0} /></linearGradient>
        </defs>
        {p.acting ? (
          <g>
            <ActingLayer a={p.acting} f={f} accent={p.accent} accent2={p.accent2} />
            {p.acting.tint ? <rect x={0} y={0} width={W} height={H} fill={p.acting.tint.fill} opacity={p.acting.tint.o}
              style={{ mixBlendMode: p.acting.tint.blend as React.CSSProperties["mixBlendMode"] }} /> : null}
            <rect x={0} y={0} width={W} height={470} fill="url(#topdim)" />
          </g>
        ) : (
          <g>
            <Backdrop p={p} f={f} />
            {th(p).blob ? blobs.map((b, i) => <circle key={i} cx={b.x} cy={b.y} r={b.r} fill="url(#blob)" />) : null}
            <rect x={0} y={0} width={W} height={H} fill="url(#shade)" />
            <LowerScene p={p} f={f} />
          </g>
        )}
        {/* channel chip: only after the hook beat (growth sprint A: no logo/title card in the first 1.5 s) */}
        {f >= (p.chip.from ?? 0) ? (
          <g>
            <rect x={p.chip.x} y={p.chip.y} width={p.chip.w} height={p.chip.h} rx={14} fill={rgba(C.ink, 0.7)} />
            <rect x={p.chip.x} y={p.chip.y} width={8} height={p.chip.h} rx={4} fill={p.accent} />
          </g>
        ) : null}
        {/* head plate */}
        <Plate b={p.head} rim={rgba(p.accent, 0.8)} o={th(p).plateA + 0.1} r={30} t={th(p)} />
        {p.texts.filter((t) => !t.own && t.box !== "stage" && f >= t.from && f < t.to).map((t, i) => <TextItem key={`${t.id}-${i}`} t={t} p={p} f={f} />)}
      </svg>
      {/* the stage (pictures and their text) drifts very slowly for the whole Short: vendored Remocn Drift */}
      {p.acting ? (
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
        {/* round 4: readable cards (>= 48 px text) revealed on the spoken word; a map card draws its map inside */}
        {(p.acting.cards ?? []).map((c, i) => {
          if (!c) return null;
          const mp = c.map !== undefined ? p.parts[c.map] : undefined;
          const o = mp ? (mp.ovl as Ovl | undefined) : undefined;
          return (
            <Card key={`c${i}`} c={c} f={f}>
              {mp && o ? <g transform={`translate(${o.tx} ${o.ty}) scale(${o.s})`}><PartView part={mp} p={p} f={f} /></g> : null}
            </Card>
          );
        })}
      </svg>
      ) : (
      <Drift grow={0.02}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        {prevPart ? (
          <g opacity={0.9 * (1 - prog(f, cur[0].from, 12))}>
            <PartView part={prevPart} p={p} f={f} />
          </g>
        ) : null}
        {cur.map((part, i) => {
          const a = outExpo(prog(f, part.from, 12));
          const dy = part.from > 0 ? (1 - a) * 50 : 0;
          // slow push-in on pictures (their labels sit clear of a 4 % grow), so long beats never look frozen
          const pu = prog(f, part.from, Math.max(1, part.to - part.from));
          // a held picture (variant: second half of a split beat) slowly pulls back instead, so it never looks frozen
          const push = ["hook", "icon", "map", "people"].includes(part.type) ? (part.variant ? 1.04 - 0.04 * pu : 1 + 0.04 * pu) : 1;
          const ox = p.stage.x + p.stage.w / 2 - 52, oy = p.stage.y + 330;
          return (
            <g key={`${part.from}-${i}`} opacity={part.from > 0 ? 0.6 + 0.4 * a : 1}
              transform={`translate(0 ${dy}) translate(${ox} ${oy}) scale(${push}) translate(${-ox} ${-oy})`}>
              <PartView part={part} p={p} f={f} />
            </g>
          );
        })}
        {p.texts.filter((t) => !t.own && t.box === "stage" && f >= t.from && f < t.to).map((t, i) => <TextItem key={`${t.id}-${i}`} t={t} p={p} f={f} />)}
      </svg>
      </Drift>
      )}
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
        {p.endcard ? <EndCard e={p.endcard} f={f} fillOf={(c) => fillOf(c, p)} /> : null}
        <ExplainCaptions events={p.captions} frame={f} y={p.cap.y} size={p.cap.size} gap={p.cap.gap ?? 38} />
        {p.progress ? (() => {
          // beat progress: one segment per beat, the current one filling (keeps the lower frame alive)
          const st = p.progress.starts, n = st.length, gap = 12, x0 = 140, w = (700 - gap * (n - 1)) / n;
          return (
            <g>
              {st.map((s0, i) => {
                const s1 = i + 1 < n ? st[i + 1] : p.frames;
                const u = clamp01((f - s0) / Math.max(1, s1 - s0));
                const x = x0 + i * (w + gap);
                return (
                  <g key={i}>
                    <rect x={x} y={p.progress!.y} width={w} height={10} rx={5} fill={rgba("#F5F7FA", 0.18)} />
                    <rect x={x} y={p.progress!.y} width={w * u} height={10} rx={5} fill={p.accent} />
                  </g>
                );
              })}
            </g>
          );
        })() : null}
        {/* grade + vignette + grain on top of everything (motion rules: never a flat, ungraded frame) */}
        <defs><linearGradient id="grade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={p.accent} stopOpacity={0.06} />
          <stop offset="0.5" stopColor={p.accent} stopOpacity={0} /><stop offset="1" stopColor="#000" stopOpacity={0.12} /></linearGradient></defs>
        <rect x={0} y={0} width={W} height={H} fill="url(#grade)" />
        <Vignette strength={0.22} />
        <Grain frame={f} seed={p.seed} opacity={0.05} />
      </svg>
    </AbsoluteFill>
  );
};
