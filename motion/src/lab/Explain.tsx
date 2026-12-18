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
import { Manners } from "./explain/Manners";
import { OrbitRing, Planet, SpaceSky } from "./kit/space";
import { StarField, makeStars } from "./kit/world";

const AR_FONT = "Noto Naskh Arabic Bold";
type Box = { x: number; y: number; w: number; h: number };
type Txt = { id: string; t: string; x: number; y: number; size: number; fill: string; anchor: "start" | "middle" | "end"; box: string; from: number; to: number; ar?: boolean; dyn?: boolean; own?: boolean };
type Shape = { t: string; fill: string; stroke?: string; sw?: number; opacity?: number; cx?: number; cy?: number; r?: number; rx?: number; ry?: number; x?: number; y?: number; w?: number; h?: number; d?: string; points?: string; anim?: string };
type Part = Record<string, any> & { type: string; from: number; to: number };
type Theme = { name: string; outline: string | null; ow: number; lines: boolean; bg: string; plateA: number; blob: boolean; soft: boolean };
const FLAT: Theme = { name: "flat", outline: null, ow: 0, lines: false, bg: "planes", plateA: 0.55, blob: false, soft: false };
export type ExplainProps = {
  frames: number; seed: string; accent: string; accent2: string; bg: string; chip: Box; head: Box; stage: Box;
  texts: Txt[]; parts: Part[]; icons: Record<string, { shapes: Shape[] }>; captions: CapEvent[]; cap: { y: number; size: number; gap?: number };
  mode: string; arabic: boolean; theme?: Theme; endcard?: EndCardProps; progress?: { y: number; starts: number[] }; hookPop?: number | null;
  hookBadgeFrom?: number;
};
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

/** hook round 3 (2026-12-17): the hook picture moves like its real subject from frame 0 (build.py picks the kind). */
const hookMotion = (kind: string | undefined, f: number, b: Box): string => {
  const cx = b.x + b.w / 2, cy = b.y + b.h / 2, at = (r: number) => `rotate(${r} ${cx} ${cy})`;
  switch (kind) {
    case "roll": return `translate(${46 * Math.sin(f / 9)} ${4 * Math.sin(f * 1.9)}) ${at(2.5 * Math.sin(f / 9 + 1))}`;
    case "spin": return at(f * 4);
    case "shiver": return `translate(${9 * Math.sin(f * 2.3)} ${3 * Math.sin(f * 3.7)}) ${at(2 * Math.sin(f * 3.1))}`;
    case "bounce": {
      const u = Math.abs(Math.sin(f / 7)), sq = 1 + 0.08 * (1 - u);
      return `translate(0 ${-70 * u}) translate(${cx} ${b.y + b.h}) scale(${sq} ${2 - sq}) translate(${-cx} ${-(b.y + b.h)})`;
    }
    case "swing": return `rotate(${10 * Math.sin(f / 8)} ${cx} ${b.y + b.h * 0.1})`;
    default: { const k = 1 + 0.07 * Math.sin(f / 6); return `translate(${cx} ${cy}) scale(${k}) translate(${-cx} ${-cy})`; }
  }
};

const PartView: React.FC<{ part: Part; p: ExplainProps; f: number }> = ({ part, p, f }) => {
  const lf = f - part.from;
  const S = p.stage;
  switch (part.type) {
    case "hook":
    case "icon":
      return (
        <g>
          {part.type === "hook" && part.from === 0 && (p.hookPop ?? -1) >= 0 && f >= (p.hookPop as number) ? [0, 6].map((d) => {
            const u = clamp01((f - (p.hookPop as number) - d) / 22);
            return u > 0 && u < 1 ? <circle key={d} cx={part.box.x + part.box.w / 2} cy={part.box.y + part.box.h / 2}
              r={part.box.w * (0.3 + 0.45 * easeOutCubic(u))} fill="none" stroke={p.accent} strokeWidth={22 * (1 - u)} opacity={0.9 * (1 - u)} /> : null;
          }) : null}
          {part.namecard ? <Plate b={part.box} rim={p.accent} o={0.75} t={th(p)} /> : part.type === "hook" && part.motion
            ? <g transform={hookMotion(part.motion, f, part.box)}><Icon p={p} name={part.icon} b={part.box} f={f} /></g>
            : part.punch && f < part.punch   // round 8: a long-held picture starts smaller and cuts to the close-up halfway
              ? <g transform={`translate(${part.box.x + part.box.w / 2} ${part.box.y + part.box.h / 2}) scale(0.74) rotate(-4) translate(${-(part.box.x + part.box.w / 2)} ${-(part.box.y + part.box.h / 2)})`}><Icon p={p} name={part.icon} b={part.box} f={f} /></g>
              : part.closeup   // third use of one drawing: bigger, tilted and swinging, never the same picture again
                ? <g transform={`rotate(${-12 + 5 * Math.sin(f / 8)} ${part.box.x + part.box.w / 2} ${part.box.y + part.box.h / 2})`}><Icon p={p} name={part.icon} b={part.box} f={f} /></g>
                : <Icon p={p} name={part.icon} b={part.box} f={f} />}
          {part.punch && !part.namecard && f >= part.punch && f < part.punch + 20 ? <circle cx={part.box.x + part.box.w / 2} cy={part.box.y + part.box.h / 2}
            r={part.box.w * (0.3 + 0.4 * easeOutCubic((f - part.punch) / 20))} fill="none" stroke={p.accent} strokeWidth={20 * (1 - (f - part.punch) / 20)} /> : null}
          {part.badge ? (() => {
            // round 3: the frame-0 hook badge pops in big at hookBadgeFrom (0.3 s); later badges enter with their beat
            const bf = part.from === 0 ? (p.hookBadgeFrom ?? 0) : part.from;
            if (f < bf) return null;
            const bd = part.badge, a = bf === 0 ? 1 : easeOutBack(prog(f, bf, 10)), t = p.texts.find((x) => x.id.endsWith("badge") && x.from === part.from);
            const bcx = bd.x + bd.w / 2, bcy = bd.y + bd.h / 2;
            const hp = part.from === 0 ? (p.hookPop ?? -1) : -1;
            const pop = hp >= 0 ? 0.08 * Math.sin(Math.PI * clamp01((f - hp) / 8)) : 0;   // the badge pops with the zoom cut
            return (
              <g transform={`translate(${bcx} ${bcy}) rotate(${-6 + 1.5 * Math.sin(f / 9)}) scale(${(bf > 0 ? 0.2 + 0.8 * a : 0.6 + 0.4 * a) + pop}) translate(${-bcx} ${-bcy})`} opacity={bf > 0 ? clamp01(prog(f, bf, 3)) : clamp01(0.6 + a)}>
                <rect x={bd.x} y={bd.y} width={bd.w} height={bd.h} rx={bd.h / 2} fill={p.accent} stroke={C.ink} strokeWidth={6} />
                {t ? <text x={t.x} y={t.y} fontFamily={FONT} fontWeight={800} fontSize={t.size} fill={C.ink} textAnchor="middle">{t.t}</text> : null}
              </g>
            );
          })() : null}
        </g>
      );
    case "bignum": {
      const u = easeOutCubic(prog(lf, 6, 18));
      const cx = p.stage.x + (p.stage.w - 136) / 2 + 52;
      const sweep = ((lf % 50) / 50) * 360 * u;   // a light runs along the underline: the card is never frozen
      return (
        <g>
          {[0, 1, 2].map((k) => <circle key={k} cx={cx} cy={part.y - part.size * 0.35} r={part.size * (0.9 + 0.25 * k) + 6 * Math.sin(lf / 12 + k)}
            fill="none" stroke={rgba(p.accent, 0.08 - 0.02 * k)} strokeWidth={10} />)}
          {part.punch && f >= part.punch ? [0, 6, 12].map((d) => {   // round 8: a long-held number bursts again halfway
            const v = clamp01((f - part.punch - d) / 26);
            return v > 0 && v < 1 ? <circle key={`p${d}`} cx={cx} cy={part.y - part.size * 0.35} r={part.size * (0.5 + 1.6 * easeOutCubic(v))}
              fill="none" stroke={p.accent} strokeWidth={20 * (1 - v)} opacity={1 - v} /> : null;
          }) : null}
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
                const w = (lf % 40) / 40;   // a map pin with a ripple: a small dot was lost on a wide map
                return (
                  <g key={`a${i}`} transform={`translate(${a[0]} ${a[1]}) scale(${u})`}>
                    <circle r={14 + 60 * w} fill="none" stroke={p.accent} strokeWidth={6} opacity={1 - w} />
                    <path d="M0 0 C-10 -24 -34 -38 -34 -64 A34 34 0 1 1 34 -64 C34 -38 10 -24 0 0 Z" fill={p.accent} stroke="#F5F7FA" strokeWidth={5} />
                    <circle cy={-64} r={12} fill="#F5F7FA" />
                  </g>
                );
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
    case "scene":
      return <Manners kind={part.kind} phase={part.phase} variant={part.variant} watch={part.watch} hook={part.hook} xl={part.xl} xr={part.xr}
        ground={part.ground} h={part.h} lf={lf} dur={part.to - part.from} accent={p.accent} />;
    case "ref": {
      const b = part.plate;
      const dur = Math.max(1, part.to - part.from);
      const u = clamp01(lf / dur);
      const g = 0.45 + 0.25 * (0.5 + 0.5 * Math.sin(lf / 12));
      return (
        <g>
          <rect x={b.x - 8} y={b.y - 8} width={b.w + 16} height={b.h + 16} rx={34} fill="none" stroke={rgba(p.accent, g)} strokeWidth={5} />
          <Plate b={b} rim={rgba(p.accent, 0.8)} o={0.85} t={th(p)} />
          {/* reading progress along the card's lower edge: the card is read aloud, the bar fills with it */}
          <rect x={b.x + 30} y={b.y + b.h - 22} width={b.w - 60} height={8} rx={4} fill={rgba("#F5F7FA", 0.15)} />
          <rect x={b.x + 30} y={b.y + b.h - 22} width={(b.w - 60) * u} height={8} rx={4} fill={p.accent} />
          {part.mini ? <Manners kind="" phase="teach" xl={part.mini.xl} xr={part.mini.xr} ground={part.mini.ground} h={part.mini.h} lf={lf}
            dur={dur} accent={p.accent} small /> : null}
        </g>
      );
    }
    case "quote":
      return (
        <g>
          <Plate b={part.plate} rim={rgba(p.accent, 0.7)} t={th(p)} />
          <text x={part.plate.x + 40} y={part.plate.y + 120} fontFamily={FONT} fontWeight={800} fontSize={150} fill={rgba(p.accent, 0.22)}>“</text>
          {/* a light runs along the lower rim while the viewer reads: the card is never a still picture */}
          <rect x={part.plate.x + 30 + (part.plate.w - 220) * (0.5 - 0.5 * Math.cos(lf / 16))} y={part.plate.y + part.plate.h - 12} width={160} height={10} rx={5} fill={p.accent} />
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
          {part.mini ? <Manners kind="" phase="end" xl={part.mini.xl} xr={part.mini.xr} ground={part.mini.ground} h={part.mini.h} lf={lf}
            dur={Math.max(1, part.to - part.from)} accent={p.accent} small /> : null}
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
  return null;
};

export const Explain: React.FC<ExplainProps> = (p) => {
  useKitFont();
  useArabicFont(p.arabic);
  const f = Math.min(useCurrentFrame(), p.frames - 1);
  const cur = p.parts.filter((q) => f >= q.from && f < q.to);
  // the previous picture stays (fading) under the incoming one for its first 12 frames: never a near-empty frame
  // the big hook leaves in 5 frames and its badge at the cut itself: the old number never sits under the next beat's words
  const prev0 = cur.length && cur[0].from > 0 && f < cur[0].from + 12 ? p.parts.find((q) => q.to === cur[0].from) : undefined;
  const hookOut = prev0?.type === "hook" && prev0.from === 0;
  const prevFade = hookOut ? 5 : 12;
  const prevPart = prev0 && f < cur[0].from + prevFade ? (hookOut ? { ...prev0, badge: undefined } : prev0) : undefined;
  const blobs = [0, 1, 2].map((i) => ({
    x: 540 + 380 * Math.sin(f / (110 + 30 * i) + i * 2.1), y: 900 + 520 * Math.cos(f / (140 + 20 * i) + i), r: 520 - 80 * i,
  }));
  return (
    <AbsoluteFill style={{ backgroundColor: p.bg }}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        <defs>
          <radialGradient id="blob"><stop offset="0" stopColor={p.accent} stopOpacity={0.16} /><stop offset="1" stopColor={p.accent} stopOpacity={0} /></radialGradient>
          <linearGradient id="shade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#000" stopOpacity={0} /><stop offset="1" stopColor="#000" stopOpacity={0.35} /></linearGradient>
        </defs>
        <Backdrop p={p} f={f} />
        {th(p).blob ? blobs.map((b, i) => <circle key={i} cx={b.x} cy={b.y} r={b.r} fill="url(#blob)" />) : null}
        <rect x={0} y={0} width={W} height={H} fill="url(#shade)" />
        <LowerScene p={p} f={f} />
        {/* channel chip */}
        {/* hook sprint: the chip waits until ~2 s, so the first 1.5 s show only the subject and the hook question */}
        <g opacity={clamp01(prog(f, (p.chip as any).from ?? 0, 10))}>
        <rect x={p.chip.x} y={p.chip.y} width={p.chip.w} height={p.chip.h} rx={14} fill={rgba(C.ink, 0.7)} />
        <rect x={p.chip.x} y={p.chip.y} width={8} height={p.chip.h} rx={4} fill={p.accent} />
        </g>
        {/* head plate */}
        <Plate b={p.head} rim={rgba(p.accent, 0.8)} o={th(p).plateA + 0.1} r={30} t={th(p)} />
        {p.texts.filter((t) => !t.own && t.box !== "stage" && f >= t.from && f < t.to).map((t, i) => <TextItem key={`${t.id}-${i}`} t={t} p={p} f={f} />)}
      </svg>
      {/* the stage (pictures and their text) drifts very slowly for the whole Short: vendored Remocn Drift */}
      <Drift grow={0.02}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        <defs><clipPath id="hookclip"><rect x={-200} y={p.head.y + p.head.h + 6} width={W + 400} height={H} /></clipPath></defs>
        {prevPart ? (
          <g opacity={0.9 * (1 - prog(f, cur[0].from, prevFade))}>
            <PartView part={prevPart} p={p} f={f} />
          </g>
        ) : null}
        {cur.map((part, i) => {
          const a = outExpo(prog(f, part.from, 12));
          const dy = part.from > 0 ? (1 - a) * 50 : 0;
          // slow push-in on pictures (their labels sit clear of a 4 % grow), so long beats never look frozen
          const pu = prog(f, part.from, Math.max(1, part.to - part.from));
          // a held picture (variant: second half of a split beat) slowly pulls back instead, so it never looks frozen
          const push = ["hook", "icon", "map", "people", "scene"].includes(part.type) ? (part.variant ? 1.04 - 0.04 * pu : 1 + 0.04 * pu) : 1;
          // growth round 2026-12-17: frame 0 is already complete and already moving: the hook picture settles from
          // 1.04x over the first 0.6 s (inside the 4 % the labels keep clear) (a camera punch-in, nothing appears or fades in)
          const punch = part.from === 0 && part.type === "hook" ? 0.04 * (1 - easeOutCubic(prog(f, 0, 18))) : 0;
          // hook sprint 2026-12-17: at hookPop (0.8 s) the hook picture kicks forward 8 % with a short overshoot, so
          // the frame has visibly changed by 1.5 s (winners changed 30-39 % of the stage by then, our hooks 2-4 %)
          // round 3: at hookPop (1.1 s) a hard 4-frame zoom cut (+35 %) onto the badge and the detail behind it
          const hp = p.hookPop ?? -1;
          // a name-card hook skips the cut: its words are stage texts that would not zoom with the plate
          const isHook = part.from === 0 && part.type === "hook" && hp >= 0 && !part.namecard;
          const kick = isHook ? (part.badge ? 0.2 : 0.3) * easeOutCubic(prog(f, hp, 4)) : 0;
          const ox = isHook && part.badge ? part.badge.x + part.badge.w / 2 : p.stage.x + p.stage.w / 2 - 52;
          // between the drawing and the badge under it: both stay whole between the headline and the captions
          const oy = isHook && part.badge ? p.stage.y + 424 : p.stage.y + 330;
          const g = (
            <g key={`${part.from}-${i}`} opacity={part.from > 0 ? 0.6 + 0.4 * a : 1}
              transform={`translate(0 ${dy}) translate(${ox} ${oy}) scale(${push + punch + kick}) translate(${-ox} ${-oy})`}>
              <PartView part={part} p={p} f={f} />
            </g>
          );
          // the big hook picture never covers the head plate (it zooms under it)
          return part.type === "hook" ? <g key={`c${part.from}-${i}`} clipPath="url(#hookclip)">{g}</g> : g;
        })}
        {p.texts.filter((t) => !t.own && t.box === "stage" && f >= t.from && f < t.to).map((t, i) => <TextItem key={`${t.id}-${i}`} t={t} p={p} f={f} />)}
        {(p.hookPop ?? -1) >= 0 && f >= (p.hookPop as number) && f < (p.hookPop as number) + 4
          ? <rect x={0} y={p.head.y + p.head.h + 6} width={W} height={H} fill="#FFFFFF" opacity={0.4 * (1 - (f - (p.hookPop as number)) / 4)} /> : null}
      </svg>
      </Drift>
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
