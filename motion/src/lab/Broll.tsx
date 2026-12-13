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
type Hook = { t: string; to: number };
export type BrollProps = {
  frames: number; seed: string; accent: string; clips: Clip[]; captions: CapEvent[]; callouts: Callout[];
  endcard?: EndCardProps; cap: { y: number; size: number }; hook?: Hook;
};

const WHIP = 4;   // frames of punch-in entrance on every cut after the first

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
  // move < 0: the clip already carries its own 2.5D camera move (animate.py); add nothing but the punch-in
  const m = c.move < 0 ? { s: 1.0, x: 0, y: 0, r: 0 } : moves;
  // Sprint 4: the cut is a SHARP punch-in (small zoom settle + nudge). The old whip-blur (8 px) plus a 32% white
  // flash made the first frames of every clip a washed-out smear, which the sheets showed as blank frames
  // ("1970.", "follow"). No blur, no flash: every frame shows a clean picture.
  const w = first ? 1 : clamp01(f / WHIP);
  const k = 1 - easeOutCubic(w);
  const nudge = k * (c.move % 2 ? -36 : 36);
  const punch = 1 + k * 0.06;
  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#000" }}>
      <OffthreadVideo src={staticFile(c.src)} muted
        style={{ width: W, height: H, objectFit: "cover",
          transform: `translate(${m.x + nudge}px, ${m.y}px) scale(${m.s * punch}) rotate(${m.r}deg)` }} />
    </AbsoluteFill>
  );
};

// Big on-screen question from frame 0 (YouTube study: the question must be readable inside the first 1.5 s).
const HookView: React.FC<{ h: Hook; f: number; accent: string }> = ({ h, f, accent }) => {
  if (f >= h.to) return null;
  const words = h.t.split(/\s+/);
  let size = 104;
  let lines: string[] = [];
  for (; size >= 64; size -= 4) {
    lines = [];
    let cur = "";
    for (const wd of words) {
      const nx = cur ? cur + " " + wd : wd;
      if (textW(nx, size) > W - 170 && cur) { lines.push(cur); cur = wd; } else cur = nx;
    }
    if (cur) lines.push(cur);
    if (lines.length <= 3 && lines.every((l) => textW(l, size) <= W - 170)) break;
  }
  const a = easeOutBack(prog(f, 0, 6));
  const out = clamp01((f - (h.to - 6)) / 6);
  const lh = size * 1.12, y0 = 470, cx = W / 2;
  const bw = Math.max(...lines.map((l) => textW(l, size))) + 90;
  const bh = lh * lines.length + 50;
  return (
    <g opacity={1 - out} transform={`translate(${cx} ${y0 + bh / 2}) scale(${0.85 + 0.15 * a}) translate(${-cx} ${-(y0 + bh / 2)})`}>
      <rect x={cx - bw / 2} y={y0} width={bw} height={bh} rx={26} fill={rgba(C.ink, 0.86)} />
      <rect x={cx - bw / 2} y={y0 + bh - 12} width={bw} height={12} rx={6} fill={accent} />
      {lines.map((l, i) => (
        <text key={i} x={cx} y={y0 + 25 + lh * (i + 0.8)} fontFamily={FONT} fontWeight={800} fontSize={size}
          fill={C.text} textAnchor="middle">{l}</text>
      ))}
    </g>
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
        {p.hook ? <HookView h={p.hook} f={f} accent={p.accent} /> : null}
        {p.callouts.filter((c) => !p.endcard || !p.endcard.full || c.from < p.endcard.from).map((c, i) => <CalloutView key={i} c={c} f={f} accent={p.accent} />)}
        {!p.endcard || (p.endcard.compact && !p.endcard.full) || f < p.endcard.from ? <Captions events={p.captions} frame={f} y={p.cap.y} size={p.cap.size} /> : null}
        {p.endcard && p.endcard.full && f >= p.endcard.from ? (
          <g>{/* full-frame end screen: opaque backdrop over the whole picture, channel accent glow */}
            <rect x={0} y={0} width={W} height={H} fill={C.ink} opacity={Math.min(1, (f - p.endcard.from + 1) / 4)} />
            <rect x={0} y={H - 18} width={W} height={18} fill={p.accent} />
            <rect x={0} y={0} width={W} height={18} fill={p.accent} />
          </g>
        ) : null}
        {p.endcard ? <EndCard e={p.endcard} f={f} fillOf={(c) => (c === "accent" ? p.accent : c === "muted" ? C.muted : C.text)} /> : null}
      </svg>
    </AbsoluteFill>
  );
};
