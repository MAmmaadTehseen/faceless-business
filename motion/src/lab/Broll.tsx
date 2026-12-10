// Broll.tsx: explain Short cut from real moving footage (EV sprint 1, 2026-12-10).
// Every clip moves (push-in, pull-out, pans) and enters with a whip-blur + flash; numbers and names pop as big
// callouts on the word they are said; word-by-word captions; channel end card. Layout comes from lab/broll/make.py.
import React from "react";
import { AbsoluteFill, OffthreadVideo, Sequence, staticFile, useCurrentFrame } from "remotion";
import { C, FONT, W, H, clamp01, easeOutBack, easeOutCubic, prog, rgba, textW } from "./kit/core";
import { CapEvent, useKitFont } from "./kit/text";
import { Grain, Vignette } from "./kit/world";
import { EndCard, EndCardProps } from "./kit/endcard";

type Clip = { src: string; from: number; to: number; move: number };
export type Callout = { t: string; from: number; to: number };
export type BrollProps = {
  frames: number; seed: string; accent: string; clips: Clip[]; captions: CapEvent[]; callouts: Callout[];
  endcard?: EndCardProps; cap: { y: number; size: number };
};

const WHIP = 4;   // frames of whip-blur entrance on every cut after the first

const ClipView: React.FC<{ c: Clip; first: boolean }> = ({ c, first }) => {
  const f = useCurrentFrame();             // local to the Sequence
  const len = Math.max(1, c.to - c.from);
  const u = clamp01(f / len);
  const e = easeOutCubic(u);
  // four camera moves so consecutive clips never move the same way
  const moves = [
    { s: 1.04 + 0.14 * e, x: 0, y: 0, r: 0 },                       // push in
    { s: 1.2 - 0.12 * e, x: 0, y: -20 * e, r: 0 },                  // pull out, drift up
    { s: 1.16, x: 50 - 100 * u, y: 0, r: 0 },                        // pan right to left
    { s: 1.14 + 0.06 * e, x: -40 + 80 * u, y: 10 * u, r: -0.6 + 1.2 * u }, // pan left to right with a slight roll
  ][((c.move % 4) + 4) % 4];
  // move < 0: the clip already carries its own 2.5D camera move (animate.py); add nothing but the whip-in
  const m = c.move < 0 ? { s: 1.0, x: 0, y: 0, r: 0 } : moves;
  const w = first ? 1 : clamp01(f / WHIP);
  const blur = (1 - w) * 8;
  const whipX = (1 - easeOutCubic(w)) * (c.move % 2 ? -160 : 160);
  const punch = 1 + (1 - easeOutCubic(w)) * 0.08;
  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#000" }}>
      <OffthreadVideo src={staticFile(c.src)} muted
        style={{ width: W, height: H, objectFit: "cover", filter: blur > 0.3 ? `blur(${blur}px)` : undefined,
          transform: `translate(${m.x + whipX}px, ${m.y}px) scale(${m.s * punch}) rotate(${m.r}deg)` }} />
      {!first && f < 3 ? <AbsoluteFill style={{ backgroundColor: "#fff", opacity: 0.32 * (1 - f / 3) }} /> : null}
    </AbsoluteFill>
  );
};

export const Captions: React.FC<{ events: CapEvent[]; frame: number; y: number; size: number }> = ({ events, frame, y, size }) => {
  const t = frame / 30;
  const ev = events.find((e) => t >= e.s && t < e.e);
  if (!ev) return null;
  // shrink the whole line until it fits inside the safe width (words were cut at the frame edge)
  let gap = 34;
  const raw = ev.w.reduce((acc, w) => acc + textW(w.t.toUpperCase(), size), 0) + gap * (ev.w.length - 1);
  const fit = Math.min(1, (W - 160) / raw);
  size = size * fit; gap = gap * fit;
  const ws = ev.w.map((w) => textW(w.t.toUpperCase(), size));
  const total = ws.reduce((a, b) => a + b, 0) + gap * (ev.w.length - 1);
  const xs: number[] = [];
  let acc = W / 2 - total / 2;
  ws.forEach((w) => { xs.push(acc); acc += w + gap; });
  let k = 0;
  ev.w.forEach((w, i) => { if (t >= w.s - 0.02) k = i; });
  const sc = 0.88 + 0.12 * easeOutBack(prog(frame, Math.round(ev.s * 30), 5));
  return (
    <g transform={`translate(${W / 2} ${y}) scale(${sc}) translate(${-W / 2} ${-y})`}>
      {ev.w.map((w, i) => (
        <text key={i} x={xs[i]} y={y} fontFamily={FONT} fontWeight={800} fontSize={size} fill={i === k ? C.hi : C.text}
          stroke={C.ink} strokeWidth={14} strokeLinejoin="round" paintOrder="stroke">{w.t.toUpperCase()}</text>
      ))}
    </g>
  );
};

export const CalloutView: React.FC<{ c: Callout; f: number; accent: string }> = ({ c, f, accent }) => {
  if (f < c.from || f >= c.to) return null;
  let size = 132;
  while (size > 60 && textW(c.t, size) > W - 200) size -= 6;
  const a = easeOutBack(prog(f, c.from, 9));
  const out = clamp01((f - (c.to - 6)) / 6);
  const w = textW(c.t, size), y = 600;
  const cx = W / 2;
  return (
    <g opacity={1 - out} transform={`translate(${cx} ${y}) scale(${0.6 + 0.4 * a}) rotate(${-3 + 3 * a}) translate(${-cx} ${-y})`}>
      <rect x={cx - w / 2 - 36} y={y - size * 0.86} width={w + 72} height={size * 1.18} rx={22} fill={rgba(C.ink, 0.82)} />
      <rect x={cx - w / 2 - 36} y={y + size * 0.32 - 12} width={(w + 72) * clamp01(prog(f, c.from + 4, 10))} height={12} rx={6} fill={accent} />
      <text x={cx} y={y} fontFamily={FONT} fontWeight={800} fontSize={size} fill={accent} textAnchor="middle">{c.t}</text>
    </g>
  );
};

export const Broll: React.FC<BrollProps> = (p) => {
  useKitFont();
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      {p.clips.map((c, i) => (
        <Sequence key={i} from={c.from} durationInFrames={Math.max(1, c.to - c.from)}>
          <ClipView c={c} first={i === 0} />
        </Sequence>
      ))}
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
        <defs>
          <linearGradient id="topdim" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#000" stopOpacity={0.45} /><stop offset="1" stopColor="#000" stopOpacity={0} />
          </linearGradient>
          <linearGradient id="botdim" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#000" stopOpacity={0} /><stop offset="1" stopColor="#000" stopOpacity={0.55} />
          </linearGradient>
        </defs>
        <rect x={0} y={0} width={W} height={420} fill="url(#topdim)" />
        <rect x={0} y={1150} width={W} height={770} fill="url(#botdim)" />
        <Vignette strength={0.3} />
        <Grain frame={f} seed={p.seed} opacity={0.05} />
        {p.callouts.map((c, i) => <CalloutView key={i} c={c} f={f} accent={p.accent} />)}
        {!p.endcard || f < p.endcard.from ? <Captions events={p.captions} frame={f} y={p.cap.y} size={p.cap.size} /> : null}
        {p.endcard ? <EndCard e={p.endcard} f={f} fillOf={(c) => (c === "accent" ? p.accent : c === "muted" ? C.muted : C.text)} /> : null}
      </svg>
    </AbsoluteFill>
  );
};
