// Chant.tsx: "one word, five languages, one beat" Short. lab/chant/build.py computes every number
// (beat frames, card switches, mouth openings, text sizes, layout rects); this file only draws.
// Every frame is a pure function of (frame, props). Loops: the last frame returns to frame 0's state.
import { EndCard, EndCardProps } from "./kit/endcard";
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { useKitFont } from "./kit/text";
import { FONT, W, H, clamp01, easeOutBack, mix, rgba, rand } from "./kit/core";
import { Grain, Vignette } from "./kit/world";
import { Backdrop, Person, Look, Splash, Motif, lastHit, popAt, skyStops, Scene, Hit } from "./ChantR2";

type Shape = {
  t: "circle" | "ellipse" | "rect" | "path" | "polygon"; fill: string; stroke?: string; sw?: number; opacity?: number;
  cx?: number; cy?: number; r?: number; rx?: number; ry?: number; x?: number; y?: number; w?: number; h?: number;
  d?: string; points?: string; anim?: string;
};
type Lang = { code: string; name: string; native: string; guide: string; color: string; font: string;
  nativeSize: number; nativeBase: number; guideSize: number; nameSize: number; rowNativeSize: number; rowNameSize: number; scene: string; chipW?: number };
type Card = { f: number; kind: "intro" | "lang" | "round"; li: number; pop: boolean; showNative: number; echo: number;
  reveal?: number; text?: string; font?: string; size?: number; base?: number; sub?: string; subSize?: number };
type Rect = { x: number; y: number; w: number; h: number };
export type ChantProps = { endcard?: EndCardProps;
  frames: number; thumbFrame: number; mode?: string; word: string; hookA: string; hookB: string;
  hookSizeA: number; hookSizeB: number; chip: string; langs: Lang[]; beats: number[]; beatLen: number;
  cards: Card[]; scenes: Scene[]; hits: Hit[]; roundBeats: number[]; gestA: number[]; gestB: number[];
  guess?: boolean; rollBeat?: number;
  wordUpper: string; wordSize: number; mouthA: number[]; mouthB: number[]; speakA: number[]; speakB: number[];
  picture: { shapes: Shape[] }; fastFrom: number; fastTo: number;
  L: { card: Rect; chip: Rect; pips: Rect; pic: Rect; charA: { x: number; y: number; s: number }; charB: { x: number; y: number; s: number };
    horizon: number; ground: number };
};

const INK = "#0B1220";
const SANS = `'${FONT}', 'Noto Sans Devanagari', 'Noto Sans CJK JP', sans-serif`;

// ---------- timing helpers (beats come from props) ----------
const beatPhase = (f: number, beats: number[], len: number) => {
  let last = -1e9;
  for (const b of beats) { if (b <= f) last = b; else break; }
  const since = f - last;
  return since >= 0 && since < len ? since / len : 1;
};
const pulse = (f: number, p: ChantProps) => {
  // 1 on the beat frame, decays over ~6 frames; periodic over the whole loop
  const ph = beatPhase(((f % p.frames) + p.frames) % p.frames, p.beats, p.beatLen);
  const b0 = p.beats[0];
  if (f < b0) { const since = f + p.frames - p.beats[p.beats.length - 1]; return Math.exp(-since / 3.5); }
  return Math.exp(-(ph * p.beatLen) / 3.5);
};

// ---------- environment ----------
const Sky: React.FC<{ f: number; p: ChantProps }> = ({ f, p }) => {
  const N = p.frames;
  const k = pulse(f, p);
  const { horizon } = p.L;
  const sunX = 540, sunY = horizon - 40;
  const st = skyStops(f, p.scenes);
  const clouds = [0, 1, 2, 3].map((i) => {
    const base = rand("cloud", i) * W;
    // drift is periodic over the loop so the last frame matches frame 0
    const xx = base + Math.sin((2 * Math.PI * f) / N + i) * 60;
    const y = 760 + i * 95 + rand("cloud", i, 1) * 40;
    const s = 0.8 + rand("cloud", i, 2) * 0.7;
    return { x: xx, y, s };
  });
  return (
    <g>
      <defs>
        <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={st[0]} />
          <stop offset="0.45" stopColor={st[1]} />
          <stop offset="0.8" stopColor={st[2]} />
          <stop offset="1" stopColor={st[3]} />
        </linearGradient>
        <radialGradient id="sunglow" cx="50%" cy="50%" r="50%">
          <stop offset="0" stopColor="#FFF4C2" stopOpacity={0.95} />
          <stop offset="0.35" stopColor="#FFD36E" stopOpacity={0.55} />
          <stop offset="1" stopColor="#FF9F43" stopOpacity={0} />
        </radialGradient>
      </defs>
      <rect x={0} y={0} width={W} height={horizon + 60} fill="url(#sky)" />
      {/* sun rays, one full turn per loop */}
      <g transform={`translate(${sunX} ${sunY}) rotate(${(360 * f) / N / 4})`} opacity={0.22 + 0.12 * k}>
        {Array.from({ length: 16 }).map((_, i) => (
          <path key={i} d="M0 0 L-46 -900 L46 -900 Z" fill="#FFF1C9" transform={`rotate(${i * 22.5})`} />
        ))}
      </g>
      <circle cx={sunX} cy={sunY} r={430 + 30 * k} fill="url(#sunglow)" />
      <circle cx={sunX} cy={sunY} r={120} fill="#FFE7A3" />
      <circle cx={sunX} cy={sunY} r={98} fill="#FFF6D8" />
      {clouds.map((c, i) => (
        <g key={i} transform={`translate(${c.x} ${c.y}) scale(${c.s})`} opacity={0.9}>
          <ellipse cx={0} cy={18} rx={120} ry={28} fill="#E9A87C" opacity={0.6} />
          <circle cx={-60} cy={0} r={38} fill="#FFF3E6" />
          <circle cx={-10} cy={-22} r={52} fill="#FFF8F0" />
          <circle cx={48} cy={-4} r={40} fill="#FFF3E6" />
          <rect x={-100} y={0} width={190} height={34} rx={17} fill="#FFF3E6" />
        </g>
      ))}
    </g>
  );
};

const Land: React.FC<{ f: number; p: ChantProps }> = ({ f, p }) => {
  const { horizon, ground } = p.L;
  const trees = [70, 170, 930, 1010];
  return (
    <g>
      {/* far hills */}
      <g transform={`translate(0 ${horizon + 90}) scale(1 1.45) translate(0 ${-(horizon + 90)})`}><Backdrop f={f} N={p.frames} scenes={p.scenes} hz={horizon} /></g>
      <path d={`M0 ${horizon + 20} Q 260 ${horizon - 90} 520 ${horizon + 10} T 1080 ${horizon - 10} L1080 ${horizon + 140} L0 ${horizon + 140} Z`} fill="#5E9C6B" />
      {/* lake that mirrors the sun */}
      <ellipse cx={540} cy={horizon + 70} rx={420} ry={46} fill="#5FB4E8" />
      <ellipse cx={540} cy={horizon + 64} rx={150} ry={12} fill="#FFF0C4" opacity={0.75} />
      {[0, 1, 2].map((i) => (
        <rect key={i} x={430 + i * 60 + 18 * Math.sin((2 * Math.PI * f) / p.frames * 2 + i)} y={horizon + 80 + i * 8} width={70 - i * 12} height={5} rx={2.5} fill="#E4F6FF" opacity={0.7} />
      ))}
      {/* near ground */}
      <path d={`M0 ${ground - 60} Q 300 ${ground - 130} 560 ${ground - 70} T 1080 ${ground - 90} L1080 ${H} L0 ${H} Z`} fill="#4E9A4F" />
      <path d={`M0 ${ground + 40} Q 380 ${ground - 20} 1080 ${ground + 50} L1080 ${H} L0 ${H} Z`} fill="#3F8A44" />
      {/* path to the lake */}
      <path d={`M470 ${horizon + 112} L610 ${horizon + 112} L760 ${H} L320 ${H} Z`} fill="#D9B98A" />
      <path d={`M520 ${horizon + 112} L560 ${horizon + 112} L590 ${H} L480 ${H} Z`} fill="#E8CFA6" opacity={0.6} />
      {/* trees */}
      {trees.map((x, i) => {
        const y = horizon + 40 + (i % 2) * 30;
        const s = 0.9 + (i % 2) * 0.25;
        return (
          <g key={i} transform={`translate(${x} ${y}) scale(${s})`}>
            <rect x={-9} y={-30} width={18} height={70} fill="#6B4A2F" />
            <circle cx={0} cy={-70} r={56} fill="#2F7A3E" />
            <circle cx={-26} cy={-50} r={38} fill="#3C8F4A" />
            <circle cx={22} cy={-92} r={30} fill="#4FA65B" />
          </g>
        );
      })}
      {/* flowers + grass tufts across the foreground (deterministic) */}
      {Array.from({ length: 34 }).map((_, i) => {
        const x = rand("tuft", i) * W;
        const y = ground + 60 + rand("tuft", i, 1) * (H - ground - 60);
        const s = 0.6 + (y - ground) / 380;
        const col = ["#F7D046", "#F27B9B", "#FFFFFF", "#B48CF2"][i % 4];
        return (
          <g key={i} transform={`translate(${x} ${y}) scale(${s})`}>
            <path d="M-14 0 Q -10 -26 -4 -34 Q -4 -14 0 0 Q 4 -22 12 -30 Q 8 -10 14 0 Z" fill="#2E7A36" />
            {i % 3 === 0 ? <g><circle cx={0} cy={-38} r={9} fill={col} /><circle cx={0} cy={-38} r={4} fill="#F59E0B" /></g> : null}
          </g>
        );
      })}
    </g>
  );
};

// ---------- the picture (shape data from the content file) ----------
const PictureShapes: React.FC<{ shapes: Shape[]; f: number; N: number }> = ({ shapes, f, N }) => (
  <g>
    {shapes.map((s, i) => {
      let tr = "";
      let op = s.opacity ?? 1;
      const ph = (2 * Math.PI * f) / N;
      if (s.anim === "bob") tr = `translate(0 ${-6 * Math.sin(ph * 8 + i)})`;
      if (s.anim === "pulse") tr = `scale(${1 + 0.04 * Math.sin(ph * 8)})`;
      if (s.anim === "spin") tr = `rotate(${(360 * f) / N} ${s.cx ?? 100} ${s.cy ?? 100})`;
      if (s.anim === "drip") {
        // falls into the glass twice per loop (seamless)
        const u = ((f / N) * 2) % 1;
        const y = -10 + 90 * u * u;
        op *= u < 0.85 ? 1 : (1 - u) / 0.15;
        tr = `translate(0 ${y})`;
      }
      const common = { fill: s.fill, stroke: s.stroke, strokeWidth: s.sw, opacity: op, strokeLinejoin: "round" as const };
      let el: React.ReactNode = null;
      if (s.t === "circle") el = <circle cx={s.cx} cy={s.cy} r={s.r} {...common} />;
      if (s.t === "ellipse") el = <ellipse cx={s.cx} cy={s.cy} rx={s.rx} ry={s.ry} {...common} />;
      if (s.t === "rect") el = <rect x={s.x} y={s.y} width={s.w} height={s.h} rx={s.rx} {...common} />;
      if (s.t === "path") el = <path d={s.d} {...common} />;
      if (s.t === "polygon") el = <polygon points={s.points} {...common} />;
      return <g key={i} transform={tr}>{el}</g>;
    })}
  </g>
);

const Picture: React.FC<{ f: number; p: ChantProps }> = ({ f, p }) => {
  const { pic } = p.L;
  const k = pulse(f, p);
  const fast = f >= p.fastFrom && f < p.fastTo;
  const h = lastHit(f, p.hits);
  const hk = h ? Math.exp(-h.age / 5) * (h.age < 2 ? h.age / 2 : 1) : 0;
  const sc = (pic.w / 200) * (1 + (fast ? 0.05 : 0.03) * k + 0.14 * hk);
  const cx = pic.x + pic.w / 2, cy = pic.y + pic.h / 2;
  const bob = 10 * Math.sin((2 * Math.PI * f) / p.frames * 8);
  return (
    <g>
      <ellipse cx={cx} cy={p.L.horizon + 250} rx={150} ry={22} fill="#1E4D2B" opacity={0.35} />
      <circle cx={cx} cy={cy} r={pic.w * 0.62} fill="#FFF3C4" opacity={0.1 + 0.08 * k} />
      <circle cx={cx} cy={cy} r={pic.w * 0.5} fill="#FFFFFF" opacity={0.08 + 0.06 * k} />
      <g transform={`translate(${cx} ${cy + bob}) scale(${sc}) translate(-100 -100)`}>
        <PictureShapes shapes={p.picture.shapes} f={f} N={p.frames} />
      </g>
      {h ? <Splash cx={cx} cy={cy - 40} age={h.age} color={p.langs[h.li].color} seed={h.li + 1} /> : null}
    </g>
  );
};

// ---------- characters (original, flat-shaded; drawn in ChantR2.tsx) ----------
const LOOK_A: Look = { skin: "#F2C29B", skinD: "#D99F78", hair: "#3B2416", top: "#F0803C", topD: "#C9612A", legs: "#2D4A7A", shoe: "#F5F5F5" };
const LOOK_B: Look = { skin: "#8D5A3B", skinD: "#6E4129", hair: "#1A1210", top: "#14A3A3", topD: "#0E7C7C", legs: "#3A3350", shoe: "#FFCF3F", hat: "#FFCF3F" };

// ---------- the word card ----------
const CardView: React.FC<{ f: number; p: ChantProps }> = ({ f, p }) => {
  const { card } = p.L;
  let cur: Card = p.cards[0];
  for (const c of p.cards) if (c.f <= f) cur = c;
  const age = f - cur.f;
  const pop = cur.pop ? easeOutBack(clamp01(age / 8), 2.2) : 1;
  const accent = cur.kind === "intro" ? "#FFCF3F" : p.langs[cur.li].color;
  const cx = card.x + card.w / 2;
  const scale = 0.86 + 0.14 * pop;
  const kb = pulse(f, p);
  return (
    <g transform={`translate(${cx} ${card.y + card.h / 2}) scale(${scale + 0.012 * kb}) translate(${-cx} ${-(card.y + card.h / 2)})`}>
      <rect x={card.x + 10} y={card.y + 18} width={card.w} height={card.h} rx={46} fill="#0B1220" opacity={0.35} />
      <rect x={card.x} y={card.y} width={card.w} height={card.h} rx={46} fill="#FFFBF2" />
      <rect x={card.x} y={card.y} width={card.w} height={card.h} rx={46} fill="none" stroke={accent} strokeWidth={12} />
      {cur.kind === "intro" ? (
        <g>
          {/* guess3 opening card: the first native word in its own script instead of the English word; cur.base (build.py
              fit_intro) lifts a word with deep descenders so it clears the pill */}
          <text x={cx} y={card.y + (cur.base ?? 210)} fontFamily={cur.text ? cur.font : SANS} fontWeight={800} fontSize={cur.text ? cur.size : p.hookSizeA} fill={INK} textAnchor="middle">{cur.text ?? p.hookA}</text>
          {/* guess3 closing card: cur.sub asks for the viewer's score (growth round 2026-12-17) */}
          <rect x={card.x + 60} y={card.y + 262} width={card.w - 120} height={(cur.subSize ?? p.hookSizeB) + 40} rx={((cur.subSize ?? p.hookSizeB) + 40) / 2} fill="#FFCF3F" />
          <text x={cx} y={card.y + 262 + (cur.subSize ?? p.hookSizeB) + 6} fontFamily={SANS} fontWeight={800} fontSize={cur.subSize ?? p.hookSizeB} fill={INK} textAnchor="middle">{cur.sub ?? p.hookB}</text>
        </g>
      ) : cur.kind === "round" ? (
        <g>
          {p.langs.map((L, i) => {
            const rowH = 84, gap = 8, y = card.y + 24 + i * (rowH + gap);
            const on = f >= p.roundBeats[i];
            const rp = on ? popAt(f, p.roundBeats[i], 6, 2.4) : 1;
            const rx = card.x + 40, rw = card.w - 80;
            return (
              <g key={i} transform={`translate(${cx} ${y + rowH / 2}) scale(${on ? 0.9 + 0.1 * rp : 1}) translate(${-cx} ${-(y + rowH / 2)})`}>
                <rect x={rx} y={y} width={rw} height={rowH} rx={rowH / 2} fill={on ? L.color : "#EEF0F4"} stroke={on ? "none" : "#C9CED8"} strokeWidth={4} />
                <text x={rx + 40} y={y + rowH / 2 + L.rowNameSize * 0.36} fontFamily={SANS} fontWeight={800} fontSize={L.rowNameSize} fill={on ? INK : "#9AA3B2"}>{L.name.toUpperCase()}</text>
                {on ? <text x={rx + rw - 40} y={y + rowH / 2 + L.rowNativeSize * 0.36} fontFamily={L.font} fontWeight={800} fontSize={L.rowNativeSize} fill={INK} textAnchor="end">{L.native}</text>
                  : <text x={rx + rw - 40} y={y + rowH / 2 + 14} fontFamily={SANS} fontWeight={800} fontSize={40} fill="#B4BBC8" textAnchor="end">{L.guide}</text>}
              </g>
            );
          })}
        </g>
      ) : (
        (() => {
          const L = p.langs[cur.li];
          const show = f >= cur.showNative;
          const np = popAt(f, cur.showNative);
          const ep = cur.echo && f >= cur.echo ? Math.exp(-(f - cur.echo) / 5) : 0;
          const chipW = L.chipW ?? Math.min(480, L.nameSize * (L.name.length * 0.68) + 90);
          const hidden = cur.reveal !== undefined && f < cur.reveal;   // guess3: the name pill is a "?" until it is said
          const rp = cur.reveal !== undefined ? popAt(f, cur.reveal) : 1;
          const nb = card.y + L.nativeBase, nm = card.y + 242;
          return (
            <g>
              {hidden ? (
                <g>
                  <rect x={cx - 70} y={card.y + 28} width={140} height={L.nameSize + 30} rx={(L.nameSize + 30) / 2} fill="#FFCF3F" stroke={INK} strokeWidth={4} />
                  <text x={cx} y={card.y + 28 + L.nameSize + 2} fontFamily={SANS} fontWeight={800} fontSize={L.nameSize} fill={INK} textAnchor="middle"
                    transform={`rotate(${8 * Math.sin(f / 4)} ${cx} ${card.y + 28 + (L.nameSize + 30) / 2})`}>?</text>
                </g>
              ) : (
                <g transform={`translate(${cx} ${card.y + 28 + (L.nameSize + 30) / 2}) scale(${Math.min(1.1, rp)}) translate(${-cx} ${-(card.y + 28 + (L.nameSize + 30) / 2)})`}>
                  <rect x={cx - chipW / 2} y={card.y + 28} width={chipW} height={L.nameSize + 30} rx={(L.nameSize + 30) / 2} fill={L.color} />
                  <text x={cx} y={card.y + 28 + L.nameSize + 2} fontFamily={SANS} fontWeight={800} fontSize={L.nameSize} fill={INK} textAnchor="middle">{L.name.toUpperCase()}</text>
                </g>
              )}
              <text x={card.x + 48} y={card.y + 76} fontFamily={SANS} fontWeight={800} fontSize={p.wordSize} fill="#7A8496">{p.wordUpper}</text>
              <text x={card.x + card.w - 48} y={card.y + 76} fontFamily={SANS} fontWeight={800} fontSize={44} fill="#7A8496" textAnchor="end">{cur.li + 1}/{p.langs.length}</text>
              {show ? (
                <g transform={`translate(${cx} ${nm}) scale(${Math.min(1.1, np * (1 + 0.1 * ep))}) translate(${-cx} ${-nm})`}>
                  <text x={cx} y={nb} fontFamily={L.font} fontWeight={800} fontSize={L.nativeSize} fill={INK} textAnchor="middle">{L.native}</text>
                </g>
              ) : (
                <Motif cx={cx} cy={card.y + 240} color={L.color} f={f} beatLen={p.beatLen} />
              )}
              <rect x={card.x + 80} y={card.y + 372} width={card.w - 160} height={L.guideSize + 36} rx={(L.guideSize + 36) / 2}
                fill={show ? rgba(L.color, 0.22 + 0.3 * ep) : "#EEF0F4"} />
              <text x={cx} y={card.y + 372 + L.guideSize + 6} fontFamily={SANS} fontWeight={800} fontSize={L.guideSize}
                fill={show ? mix(L.color, INK, 0.55) : "#A9B0BD"} textAnchor="middle">{L.guide}</text>
            </g>
          );
        })()
      )}
    </g>
  );
};

const Pips: React.FC<{ f: number; p: ChantProps }> = ({ f, p }) => {
  const { pips } = p.L;
  let cur: Card = p.cards[0];
  for (const c of p.cards) if (c.f <= f) cur = c;
  const n = p.langs.length;
  const gap = 16, w = (pips.w - gap * (n - 1)) / n;
  return (
    <g>
      {p.langs.map((L, i) => {
        const reached = cur.kind === "round" || (cur.kind === "lang" && i <= cur.li) || cur.kind === "intro";
        // guess3: a language code stays "?" until its name has been said (else the pips give the answer away)
        const known = !p.guess || cur.kind === "round" || (cur.kind === "intro" && cur.f > 0) ||
          (cur.kind === "lang" && (i < cur.li || (i === cur.li && cur.reveal !== undefined && f >= cur.reveal)));
        const active = cur.kind !== "intro" && i === cur.li;
        const x = pips.x + i * (w + gap);
        return (
          <g key={i}>
            <rect x={x} y={pips.y} width={w} height={pips.h} rx={pips.h / 2} fill={reached ? L.color : "#0B1220"} opacity={reached ? 1 : 0.55}
              stroke={active ? "#FFFFFF" : "none"} strokeWidth={6} />
            <text x={x + w / 2} y={pips.y + pips.h / 2 + 13} fontFamily={SANS} fontWeight={800} fontSize={38} fill={reached ? INK : "#C9D3E6"} textAnchor="middle">{known ? L.code.toUpperCase() : "?"}</text>
          </g>
        );
      })}
    </g>
  );
};

export const Chant: React.FC<ChantProps> = (p) => {
  useKitFont();
  const frame = useCurrentFrame();
  const f = Math.min(frame, p.frames - 1);
  const k = pulse(f, p);
  const N = p.frames;
  const mA = p.mouthA[f] ?? 0, mB = p.mouthB[f] ?? 0;
  const sA = p.speakA[f] ?? 0, sB = p.speakB[f] ?? 0;
  // claps on beats 1 and 3 of each bar (not during the closing roll), by whoever is not speaking
  let clapK = 0;
  p.beats.forEach((bt, i) => { if (i % 4 % 2 === 1 && i < (p.rollBeat ?? 29)) clapK = Math.max(clapK, Math.exp(-((f - bt) ** 2) / (2 * 2.2 * 2.2))); });
  const sway = 2.5 * Math.sin((2 * Math.PI * f * 16) / N);
  const soft = (a: number[], v: number) => { let n = 0; for (let d = -3; d <= 3; d++) if ((a[Math.max(0, Math.min(N - 1, f + d))] ?? 0) === v) n++; return n / 7; };
  const pose = (m: number, s_: number, other: number, g: number, gs: number[], blink: boolean, side: number) => ({
    mouth: m, talk: s_, blink, beat: k, sway: side * sway, gest: g, g1: soft(gs, 1), g2: soft(gs, 2),
    clap: s_ > 0.4 ? 0 : clapK, nod: s_ > 0.4 ? 0 : other * Math.max(0, Math.sin((2 * Math.PI * f) / p.beatLen)),
    listen: s_ > 0.4 ? 0 : other });
  const poseA = pose(mA, sA, sB, p.gestA[f] ?? 0, p.gestA, (f + 7) % 83 < 4, 1);
  const poseB = pose(mB, sB, sA, p.gestB[f] ?? 0, p.gestB, (f + 41) % 97 < 4, -1);
  const fast = f >= p.fastFrom && f < p.fastTo;
  const sceneZoom = 1 + 0.01 * k + (fast ? 0.01 : 0);
  return (
    <AbsoluteFill style={{ backgroundColor: "#1C3F8C" }}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        <g transform={`translate(540 1300) scale(${sceneZoom}) translate(-540 -1300)`}>
          <Sky f={f} p={p} />
          <Land f={f} p={p} />
          <Picture f={f} p={p} />
          {fast ? Array.from({ length: 26 }).map((_, i) => {
            const u = ((f - p.fastFrom) / (p.fastTo - p.fastFrom) + rand("conf", i)) % 1;
            const x = rand("conf", i, 1) * W;
            const y = 700 + u * 1200;
            const col = p.langs[i % p.langs.length].color;
            return <rect key={i} x={x} y={y} width={18} height={10} rx={3} fill={col} transform={`rotate(${u * 720 + i * 40} ${x + 9} ${y + 5})`} />;
          }) : null}
          <Person x={p.L.charA.x} y={p.L.charA.y} s={p.L.charA.s} look={LOOK_A} face={1} isB={false} p={poseA} />
          <Person x={p.L.charB.x} y={p.L.charB.y} s={p.L.charB.s} look={LOOK_B} face={-1} isB p={poseB} />
        </g>
        <Vignette strength={0.3} />
        {/* series chip */}
        <rect x={p.L.chip.x} y={p.L.chip.y} width={p.L.chip.w} height={p.L.chip.h} rx={p.L.chip.h / 2} fill="#0B1220" opacity={0.78} />
        <text x={p.L.chip.x + p.L.chip.w / 2} y={p.L.chip.y + p.L.chip.h / 2 + 14} fontFamily={SANS} fontWeight={800} fontSize={40} fill="#FFFFFF" textAnchor="middle">{p.chip}</text>
        <CardView f={f} p={p} />
        <Pips f={f} p={p} />
        {p.endcard ? <EndCard e={p.endcard} f={f} fillOf={(c) => (c === "accent" ? p.endcard!.accent : c === "muted" ? "#AAB4C6" : "#FFFFFF")} /> : null}
        <Grain frame={f % N} seed="chant" opacity={0.05} />
      </svg>
    </AbsoluteFill>
  );
};
