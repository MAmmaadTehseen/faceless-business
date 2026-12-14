// Story2D.tsx: storyboard cartoons (2026-12-14). Each Short brings its own drawn scenes (lab/story2d/*.tsx): the thing a
// sentence names is on screen and does what the sentence says. Title only in the first ~3 seconds, 2-3 word captions in
// their own band under the action, the source line under them, the channel end card. Timeline: lab/explain/styles/storyboard.py.
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { C, FONT, W, H, clamp01, easeOutBack, prog, rgba, textW } from "./kit/core";
import { CapEvent, useKitFont } from "./kit/text";
import { EndCard, EndCardProps } from "./kit/endcard";
import { Captions } from "./Broll";
import { INK, R, SP } from "./story2d/kit";
import { BUBBLEWRAP } from "./story2d/bubblewrap";
import { BEETLE } from "./story2d/beetle";
import { LOCK } from "./story2d/lock";
import { CLOUD } from "./story2d/cloud";
import { SKYCRANE } from "./story2d/skycrane";

export type S2Shot = { from: number; to: number; scene: string; mode?: string; label?: string; cut?: "whip" | "flash" | "none"; cues?: Record<string, number> };
export type Story2DProps = {
  frames: number; seed: string; accent: string; shots: S2Shot[]; captions: CapEvent[];
  hook: { text: string; from: number; to: number }; endcard?: EndCardProps; cap: { y: number; size: number };
  sources: { t: string; from: number; to: number }[];
};
export const SCENES: Record<string, React.FC<SP>> = { ...BUBBLEWRAP, ...BEETLE, ...LOCK, ...SKYCRANE, ...CLOUD };

const Title: React.FC<{ h: Story2DProps["hook"]; f: number; accent: string }> = ({ h, f, accent }) => {
  if (f < h.from || f >= h.to) return null;
  const size = 92, lines: string[] = [];
  let cur = "";
  for (const w of h.text.toUpperCase().split(" ")) {
    const n = cur ? `${cur} ${w}` : w;
    if (textW(n, size) > W - 190 && cur) { lines.push(cur); cur = w; } else cur = n;
  }
  if (cur) lines.push(cur);
  const a = 0.9 + 0.1 * easeOutBack(prog(f, h.from, 8)), o = clamp01((h.to - f) / 6), y0 = 190, lh = 112;
  return (
    <g opacity={o} transform={`translate(${W / 2} ${y0 + 60}) scale(${a}) rotate(-1.5) translate(${-W / 2} ${-y0 - 60})`}>
      {lines.map((l, i) => {
        const w = textW(l, size) + 64, y = y0 + i * lh;
        return (
          <g key={i}>
            <rect x={W / 2 - w / 2 + 9} y={y + 11} width={w} height={lh + 4} rx={16} fill={INK} />
            <rect x={W / 2 - w / 2} y={y} width={w} height={lh + 4} rx={16} fill={i === lines.length - 1 ? accent : "#FFFFFF"} stroke={INK} strokeWidth={8} />
            <text x={W / 2} y={y + 91} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={size} fill={INK}>{l}</text>
          </g>
        );
      })}
    </g>
  );
};

/** Two frames of streaks over a hard cut: the eye reads a camera whip, the picture itself is never empty. */
const CutFx: React.FC<{ k: string; t: number }> = ({ k, t }) => {
  if (k === "flash") return t < 3 ? <rect width={W} height={H} fill="#fff" opacity={[0.7, 0.4, 0.15][t]} /> : null;
  if (k !== "whip" || t >= 4) return null;
  return <g opacity={0.8 - t * 0.2}>{Array.from({ length: 16 }, (_, i) => <rect key={i} x={-200 + R(i, t) * 700} y={R(2, i) * H} width={500 + 600 * R(3, i)} height={8 + 24 * R(4, i)} rx={10} fill="#fff" opacity={0.7} />)}</g>;
};

export const Story2D: React.FC<Story2DProps> = (p) => {
  useKitFont();
  const f = useCurrentFrame();
  const s = p.shots.find((x) => f >= x.from && f < x.to) ?? p.shots[p.shots.length - 1];
  const S = SCENES[s.scene];
  if (!S) throw new Error(`Story2D: unknown scene ${s.scene}`);
  const n = s.to - s.from, t = f - s.from;
  const endOn = p.endcard && f >= p.endcard.from;
  const src = p.sources.find((x) => f >= x.from && f < x.to), ss = src ? [40, 36, 32].find((z) => textW(src.t, z) <= 860) ?? 30 : 30;   // readable on a phone
  return (
    <AbsoluteFill style={{ backgroundColor: "#111" }}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        <defs>
          <linearGradient id="s2bot" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={INK} stopOpacity={0} /><stop offset="1" stopColor={INK} stopOpacity={0.72} /></linearGradient>
        </defs>
        <S f={t} n={n} u={t / n} mode={s.mode ?? ""} label={s.label ?? ""} accent={p.accent} vf={f} cue={(k, d) => (s.cues && s.cues[k] != null ? s.cues[k] - s.from : d * n)} />
        {s.from > 0 ? <CutFx k={s.cut ?? "none"} t={t} /> : null}
        <rect x={0} y={1180} width={W} height={740} fill="url(#s2bot)" />
        {!endOn ? <Title h={p.hook} f={f} accent={p.accent} /> : null}
        {!endOn ? <Captions events={p.captions} frame={f} y={p.cap.y} size={p.cap.size} /> : null}
        {src && !endOn ? (
          <g><rect x={W / 2 - textW(src.t, ss) / 2 - 24} y={1444} width={textW(src.t, ss) + 48} height={62} rx={31} fill={rgba(C.ink, 0.8)} />
            <text x={W / 2} y={1475 + ss * 0.36} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={ss} fill="#F4F7FB">{src.t}</text></g>
        ) : null}
        {p.endcard ? <EndCard e={p.endcard} f={f} fillOf={(c) => (c === "accent" ? p.accent : c === "muted" ? C.muted : C.text)} /> : null}
      </svg>
    </AbsoluteFill>
  );
};
