// explain/Manners.tsx: the "manners scene" of Islam Heritage Daily. Two plain white-line people ACT one everyday
// manner: A (Rayan) does it well, B (Sami) does the opposite, A kindly teaches B, B does it right.
// Every frame is a pure function of (lf, props). No prophet, companion or religious figure is ever drawn.
// kind: door | greet | smile | road | parent | voice | food | animal | yawn | tap
// phase: bad (B does the wrong thing; watch = A looks on) | good (A does it well) | teach (A talks, B listens) |
//        fixed (B does it right) | end (both together, smiling)
import React from "react";
import { clamp01, easeInOutCubic, rgba } from "../kit/core";

type P = [number, number];
const A_COL = "#F5F7FA";
const B_COL = "#FFD9A0";
const ELDER_COL = "#B9C7FF";   // the parent: neither Rayan's white nor Sami's sand
const OUTDOOR = ["road", "animal", "parent", "greet"];
const sg = (o: P, a: number, l: number, dir: number): P => [o[0] + Math.sin(a) * l * dir, o[1] + Math.cos(a) * l];
const pl = (pts: P[]) => pts.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
const seg01 = (u: number, a: number, b: number) => clamp01((u - a) / Math.max(1e-6, b - a));
const ease = (u: number, a: number, b: number) => easeInOutCubic(seg01(u, a, b));

export type Body = {
  x: number; dir: 1 | -1; color: string;
  armF?: [number, number]; armB?: [number, number];   // [upper, fore] angles from straight down (+ = facing side)
  walk?: number | null;          // walk phase (radians) or null when standing
  lean?: number; mouth?: number; // mouth: -1 frown .. 1 smile; 2 = wide open (yawn/shout)
  look?: 1 | -1;                 // face direction (turning away from the other person)
  sit?: boolean; bent?: number;  // bent: an elder's stoop (0..1)
  lift?: number;                 // a step over something: front foot lifted (0..1)
  shake?: number;                // angry shaking amplitude (px)
};

/** One white-line person; returns the drawing and where the front/back hands are. */
export const stick = (b: Body, ground: number, h: number, t: number) => {
  const sw = Math.max(8, 0.03 * h);
  const dir = b.dir;
  const sx = (b.shake ?? 0) * Math.sin(t * 40);
  const x = b.x + sx;
  const hipY = b.sit ? ground - 0.3 * h : ground - 0.47 * h;
  const ph = b.walk ?? 0;
  const walking = b.walk !== null && b.walk !== undefined;
  let legs: [number, number][] = b.sit
    ? [[Math.PI / 2, -Math.PI / 2 + 0.02], [Math.PI / 2 - 0.08, -Math.PI / 2 + 0.1]]
    : walking
      ? [[0.42 * Math.sin(ph), -0.5 * Math.max(0, -Math.sin(ph))], [-0.42 * Math.sin(ph), -0.5 * Math.max(0, Math.sin(ph))]]
      : [[0.09, -0.02], [-0.09, 0.02]];
  if (b.lift) legs = [[0.9 * b.lift + 0.09, -1.1 * b.lift], legs[1]];
  const hip: P = [x, hipY + (walking ? -0.01 * h * Math.abs(Math.cos(ph)) : 0)];
  const lean = (b.lean ?? 0) + (b.bent ?? 0) * 0.5;
  const torso = 0.31 * h;
  const breathe = 0.004 * h * Math.sin(t * 2.2);
  const neck: P = [hip[0] + Math.sin(lean) * torso * dir, hip[1] - Math.cos(lean) * torso + breathe];
  const look = b.look ?? dir;
  const head: P = [neck[0] + (0.02 * h + (b.bent ?? 0) * 0.04 * h) * look, neck[1] - 0.1 * h + (b.bent ?? 0) * 0.03 * h];
  const shoulder: P = [neck[0], neck[1] + 0.03 * h];
  const front = b.armF ?? [0.14, 0.22];
  const back = b.armB ?? [-0.12, -0.05];
  const armPts = (a: [number, number]) => { const e = sg(shoulder, a[0], 0.17 * h, dir); const hd = sg(e, a[1], 0.16 * h, dir); return [e, hd] as [P, P]; };
  const legPts = (a: [number, number]) => { const k = sg(hip, a[0], 0.25 * h, dir); const f = sg(k, a[0] + a[1], 0.24 * h, dir); return [k, f] as [P, P]; };
  const [fe, fh] = armPts(walking && !b.armF ? [-0.38 * Math.sin(ph), -0.2 + 0.2 * Math.sin(ph)] : front);
  const [be, bh] = armPts(walking && !b.armB ? [0.38 * Math.sin(ph), 0.2 * Math.sin(ph) + 0.1] : back);
  const [k1, f1] = legPts(legs[0]), [k2, f2] = legPts(legs[1]);
  const hr = 0.075 * h;
  const c = b.color;
  const line = (pts: P[], o = 1) => (
    <polyline points={pl(pts)} fill="none" stroke={c} strokeOpacity={o} strokeWidth={sw} strokeLinecap="round" strokeLinejoin="round" />
  );
  const m = b.mouth ?? 0.4;
  const mx = head[0] + look * hr * 0.32, my = head[1] + hr * 0.38;
  const face = (
    <g stroke={c} strokeWidth={sw * 0.55} strokeLinecap="round" fill="none">
      <circle cx={head[0] + look * hr * 0.42} cy={head[1] - hr * 0.18} r={sw * 0.28} fill={c} />
      {m >= 2
        ? <ellipse cx={mx} cy={my} rx={hr * 0.26} ry={hr * 0.32} fill={rgba("#000000", 0.35)} />
        : <path d={`M ${mx - hr * 0.3} ${my - m * hr * 0.12} Q ${mx} ${my + m * hr * 0.32} ${mx + hr * 0.3} ${my - m * hr * 0.12}`} />}
    </g>
  );
  const g = (
    <g>
      <ellipse cx={x} cy={ground + 6} rx={0.16 * h} ry={0.022 * h} fill={rgba(c, 0.18)} />
      {b.sit && (
        <g stroke={rgba(A_COL, 0.5)} strokeWidth={sw * 0.7} strokeLinecap="round" fill="none">
          <line x1={x - 0.16 * h} y1={hipY + 0.012 * h} x2={x + 0.22 * h} y2={hipY + 0.012 * h} />
          <line x1={x - 0.14 * h} y1={hipY + 0.012 * h} x2={x - 0.14 * h} y2={ground} />
          <line x1={x + 0.2 * h} y1={hipY + 0.012 * h} x2={x + 0.2 * h} y2={ground} />
        </g>
      )}
      {line([bh, be, shoulder], 0.55)}
      {line([f2, k2, hip], 0.55)}
      {line([hip, neck])}
      {line([f1, k1, hip])}
      {line([shoulder, fe, fh])}
      <circle cx={head[0]} cy={head[1]} r={hr} fill="none" stroke={c} strokeWidth={sw} />
      {face}
    </g>
  );
  return { g, fh, bh, head, hr, sw };
};

const Bubble: React.FC<{ x: number; y: number; text: string; col: string; a: number; angry?: boolean; t: number }> = ({ x, y, text, col, a, angry, t }) => {
  if (a <= 0.01) return null;
  const w = 26 + text.length * 26, hgt = 74;
  const s = 0.7 + 0.3 * a;
  const j = angry ? 4 * Math.sin(t * 50) : 0;
  return (
    <g opacity={clamp01(a * 1.5)} transform={`translate(${x + j} ${y}) scale(${s}) translate(${-x} ${-y})`}>
      {angry ? (
        <polygon points={pl([[x - w / 2 - 20, y - hgt / 2], [x - w / 4, y - hgt / 2 - 18], [x, y - hgt / 2 - 4], [x + w / 4, y - hgt / 2 - 20],
          [x + w / 2 + 20, y - hgt / 2], [x + w / 2 + 6, y + hgt / 2 + 12], [x, y + hgt / 2 + 2], [x - w / 2 + 4, y + hgt / 2 + 16]])}
          fill={rgba("#3A0E0E", 0.9)} stroke="#FF6B5E" strokeWidth={6} strokeLinejoin="round" />
      ) : (
        <g>
          <rect x={x - w / 2} y={y - hgt / 2} width={w} height={hgt} rx={hgt / 2} fill={rgba("#0B1F22", 0.92)} stroke={col} strokeWidth={5} />
          <polygon points={pl([[x - 14, y + hgt / 2 - 2], [x + 10, y + hgt / 2 - 2], [x - 18, y + hgt / 2 + 22]])} fill={col} />
        </g>
      )}
      <text x={x} y={y + 16} fontFamily="Poppins ExtraBold" fontWeight={800} fontSize={44} textAnchor="middle" fill={angry ? "#FF8A7E" : "#F5F7FA"}>{text}</text>
    </g>
  );
};

const Waves: React.FC<{ x: number; y: number; dir: number; col: string; lf: number; big?: boolean }> = ({ x, y, dir, col, lf, big }) => (
  <g>
    {[0, 1, 2].map((i) => {
      const a = clamp01(((lf / 30) * (big ? 3.2 : 1.8) + i * 0.33) % 1);
      const r = (big ? 40 : 26) * (1 + 0.8 * i);
      return <path key={i} d={`M ${x + dir * r * 0.5} ${y - r * 0.55} A ${r} ${r} 0 0 ${dir > 0 ? 1 : 0} ${x + dir * r * 0.5} ${y + r * 0.55}`}
        fill="none" stroke={col} strokeOpacity={0.9 * (1 - a)} strokeWidth={big ? 9 : 6} strokeLinecap="round" />;
    })}
  </g>
);

const Hearts: React.FC<{ x: number; y: number; lf: number; col: string }> = ({ x, y, lf, col }) => (
  <g>
    {[0, 1].map((i) => {
      const u = ((lf / 30) * 0.9 + i * 0.5) % 1;
      const hx = x + (i ? 30 : -24) + 10 * Math.sin(u * 6), hy = y - u * 90, s = 16 * (1 - 0.3 * u);
      return <path key={i} d={`M ${hx} ${hy + s} C ${hx - 2 * s} ${hy - 0.2 * s} ${hx - s} ${hy - 1.4 * s} ${hx} ${hy - 0.5 * s} C ${hx + s} ${hy - 1.4 * s} ${hx + 2 * s} ${hy - 0.2 * s} ${hx} ${hy + s} Z`}
        fill={col} opacity={0.9 * (1 - u)} />;
    })}
  </g>
);

export type MannersProps = { kind: string; phase: string; variant?: string; watch?: boolean; hook?: boolean; xl: number; xr: number; ground: number; h: number;
  lf: number; dur: number; accent: string; names?: [string, string]; small?: boolean };

/** The whole scene for one beat. */
export const Manners: React.FC<MannersProps> = (pr) => {
  const { kind, phase, xl, xr, ground, h, lf, accent } = pr;
  const t = lf / 30;
  const dur = Math.max(30, pr.dur);
  // the hook beat starts with the action already under way, so frame 0 shows the scene, not an empty stage
  const u = pr.hook ? 0.2 + 0.8 * clamp01(lf / dur) : clamp01(lf / dur);
  const actorIsA = phase === "good";
  const actCol = actorIsA ? A_COL : B_COL;
  const othCol = actorIsA ? B_COL : A_COL;
  const good = phase === "good" || phase === "fixed";
  const bad = phase === "bad";
  const W = xr - xl;
  const out: React.ReactNode[] = [];
  const tag = (x: number, name: string, col: string) => pr.small ? null : (
    <text key={`tag-${name}`} x={x} y={ground + 52} fontFamily="Poppins ExtraBold" fontWeight={800} fontSize={30} textAnchor="middle" fill={rgba(col, 0.8)}>{name}</text>
  );
  const [nA, nB] = pr.names ?? ["RAYAN", "SAMI"];
  const actName = actorIsA ? nA : nB, othName = actorIsA ? nB : nA;
  const floor = <line key="floor" x1={xl - 0.45 * h} y1={ground + 0.03 * h} x2={xr + 0.45 * h} y2={ground + 0.03 * h} stroke={rgba(A_COL, 0.18)} strokeWidth={4} strokeLinecap="round" />;
  out.push(floor);
  // the set behind the actors: soft hills outdoors, a window and a wall band indoors (frame 0 is a picture, not lines)
  if (!pr.small) {
    const cx = (xl + xr) / 2, x0 = xl - 0.45 * h, x1 = xr + 0.45 * h, fillA = rgba(accent, 0.17), lineA = rgba(accent, 0.4);
    if (OUTDOOR.includes(kind)) {
      const g0 = ground + 0.02 * h;
      out.push(<path key="hills" d={`M ${x0} ${g0} Q ${x0 + 0.18 * (x1 - x0)} ${ground - 0.46 * h} ${x0 + 0.42 * (x1 - x0)} ${ground - 0.2 * h}`
        + ` Q ${x0 + 0.62 * (x1 - x0)} ${ground - 0.05 * h} ${x0 + 0.8 * (x1 - x0)} ${ground - 0.34 * h} Q ${x0 + 0.92 * (x1 - x0)} ${ground - 0.44 * h} ${x1} ${ground - 0.24 * h} L ${x1} ${g0} Z`}
        fill={fillA} stroke={lineA} strokeWidth={4} />);
      out.push(<circle key="sun" cx={cx} cy={ground - 1.22 * h} r={0.1 * h} fill={rgba(accent, 0.22)} stroke={lineA} strokeWidth={4} />);
    } else {
      const ww = 0.4 * h, wh = 0.32 * h, wy = ground - 1.36 * h;   // above the heads, below the stage top
      out.push(<rect key="wall" x={x0} y={ground - 0.3 * h} width={x1 - x0} height={0.33 * h} fill={rgba(accent, 0.14)} />);
      out.push(<g key="win">
        <rect x={cx - ww / 2} y={wy} width={ww} height={wh} rx={10} fill={fillA} stroke={lineA} strokeWidth={6} />
        <line x1={cx} y1={wy} x2={cx} y2={wy + wh} stroke={lineA} strokeWidth={5} />
        <line x1={cx - ww / 2} y1={wy + wh / 2} x2={cx + ww / 2} y2={wy + wh / 2} stroke={lineA} strokeWidth={5} />
      </g>);
    }
  }

  // ---------------------------------------------------------------- shared phases
  if (phase === "teach" || phase === "end") {
    const meet = phase === "end" ? ease(u, 0, 0.3) : 0;
    const ax = xl + 0.16 * W * meet, bx = xr - 0.16 * W * meet;
    const shake = phase === "end" && u > 0.3;
    const a = stick({ x: ax, dir: 1, color: A_COL, mouth: 1,
      armF: shake ? [1.15, 1.55 + 0.12 * Math.sin(t * 10)] : phase === "teach" ? [0.55 + 0.18 * Math.sin(t * 4), 1.35 + 0.3 * Math.sin(t * 5.3)] : undefined,
      armB: phase === "teach" ? [0.9, 2.4] : undefined, lean: 0.03 }, ground, h, t);
    const b = stick({ x: bx, dir: -1, color: B_COL, mouth: phase === "end" ? 1 : 0.3,
      armF: shake ? [1.15, 1.55 + 0.12 * Math.sin(t * 10)] : [0.25, 2.7], lean: phase === "teach" ? 0.05 + 0.03 * Math.max(0, Math.sin(t * 3.2)) : 0.03 }, ground, h, t + 0.7);
    out.push(a.g, b.g);
    if (phase === "teach") out.push(<Waves key="w" x={a.head[0] + a.hr * 1.4} y={a.head[1]} dir={1} col={accent} lf={lf} />);
    if (phase === "end") out.push(<Hearts key="h" x={(ax + bx) / 2} y={a.head[1] - 40} lf={lf} col={accent} />);
    out.push(tag(ax, nA, A_COL), tag(bx, nB, B_COL));
    return <g>{out}</g>;
  }

  // ---------------------------------------------------------------- acted manners
  const watcher = (x: number, dir: 1 | -1, mouth = 0) => {
    const w = stick({ x, dir, color: othCol, mouth, armF: [0.25, 2.7], lean: 0.02 }, ground, h * 0.92, t + 1.3);
    out.push(<g key="watch" opacity={0.8}>{w.g}</g>, tag(x, othName, othCol));
  };

  switch (kind) {
    case "door": {
      const dx = xr + 0.02 * W, dw = 0.36 * h, dh = 0.66 * h, dy = ground - dh;
      const barge = bad && pr.variant === "barge";
      // the "greet before entering" topic ends with the door opening, not with the visitor going home
      const welcomed = good && pr.variant === "barge";
      const open = barge ? ease(u, 0.35, 0.55) : welcomed ? ease(u, 0.72, 0.9) : 0;
      const bang = bad && !barge;
      const doorShake = bang ? 5 * Math.sin(t * 38) : 0;
      // knocks: good = three calm knocks with a pause; bad = fast banging the whole beat
      const knocks = [0.22, 0.42, 0.62];
      let kn = 0;
      if (good) knocks.forEach((k) => { const q = seg01(u, k, k + 0.08); if (q > 0 && q < 1) kn = Math.sin(q * Math.PI); });
      if (bang) kn = Math.abs(Math.sin(t * 11));
      const leave = good && !welcomed ? ease(u, 0.74, 1) : 0;
      const arrive = barge ? 0 : 0;
      const ax0 = dx - 0.27 * h;
      let ax = ax0 - arrive - leave * 0.75 * W;
      if (barge) ax = ax0 + ease(u, 0.5, 0.9) * 0.3 * h;
      const dirA: 1 | -1 = leave > 0.05 ? -1 : 1;
      out.push(
        <g key="door" transform={`translate(${doorShake} 0)`}>
          <rect x={dx - 10} y={dy - 10} width={dw + 20} height={dh + 10} rx={8} fill="none" stroke={rgba(A_COL, 0.55)} strokeWidth={8} />
          <rect x={dx} y={dy} width={dw * (1 - 0.82 * open)} height={dh} rx={6} fill={rgba(accent, 0.16)} stroke={accent} strokeWidth={7} />
          <circle cx={dx + dw * (1 - 0.82 * open) - 26} cy={dy + dh * 0.55} r={10} fill={accent} />
          {(good || bang) && kn > 0.2 ? [0, 1].map((i) => <circle key={i} cx={dx + 10} cy={dy + dh * 0.42} r={20 + 26 * i + 20 * kn}
            fill="none" stroke={bang ? "#FF6B5E" : accent} strokeOpacity={0.7 * kn} strokeWidth={5} />) : null}
        </g>,
      );
      const actor = stick({ x: ax, dir: dirA, color: actCol, mouth: bang ? -0.8 : barge ? -0.4 : 0.8, shake: bang ? 2 : 0,
        walk: leave > 0.02 && leave < 0.98 ? t * 6.5 : barge && u > 0.5 && u < 0.9 ? t * 6.5 : null,
        armF: (good && leave < 0.05 && open < 0.05) || bang ? [1.45 + 0.25 * kn, 1.75 - 0.35 * kn] : undefined }, ground, h, t);
      out.push(actor.g, tag(ax, actName, actCol));
      if (good) {
        const n = knocks.filter((k) => u >= k).length;
        const bx = dx + 0.1 * h, by = dy - 70;   // over the door, clear of the face
        out.push(<Bubble key="salam" x={bx} y={by} text={`Salam ${"●".repeat(n)}${"○".repeat(3 - n)}`} col={accent} a={n > 0 && leave < 0.3 ? 1 : 0} t={t} />);
      }
      if (bang) out.push(<Bubble key="bang" x={dx + 0.13 * h} y={dy - 70} text="BANG! BANG!" col="#FF6B5E" a={1} angry t={t} />);
      if (bad && pr.watch) watcher(xl - 0.12 * W, 1, -0.3);
      break;
    }
    case "greet":
    case "smile": {
      const sit = pr.variant === "sit";
      const ox = xr + 0.02 * W;
      const walkIn = kind === "greet" ? ease(u, 0, bad ? 1 : 0.4) : 0;
      const ax = kind === "greet" ? (bad ? xl - 0.25 * W + walkIn * 1.35 * W : xl - 0.25 * W + walkIn * 0.5 * W) : xl + 0.05 * W;
      const walking = kind === "greet" && (bad ? true : u < 0.4);
      const shake = good && u > 0.72 && !sit && kind === "smile";
      const wave = good && u > (kind === "greet" ? 0.35 : 0.1) && !shake;
      // the other person: greets first in the bad phase (and gets no answer), answers in the good ones
      // (bench variant: the walker should greet first, so the one sitting only looks up and waits)
      const othGreets = bad ? u > 0.15 && !sit : good && u > 0.5;
      // greet, bad: Sami walks past; the greeter stands a step further back so the two never read as one figure
      const passBy = bad && kind === "greet";
      const othMood = bad ? (u > 0.6 ? -0.3 : 0.8) : good && u > 0.45 ? 1 : 0.3;
      const oth = stick({ x: ox, dir: -1, color: othCol, sit, mouth: othMood,
        armF: othGreets && !(shake) ? [2.55, 2.55 + 0.45 * Math.sin(t * 9)] : shake ? [1.15, 1.55 + 0.12 * Math.sin(t * 10)] : undefined },
        passBy ? ground - 0.07 * h : ground, passBy ? h * 0.92 : h, t + 0.9);
      const turnAway = bad && kind === "smile";
      const act = stick({ x: ax, dir: bad && kind === "greet" && ax > ox ? 1 : 1, color: actCol, look: turnAway ? -1 : undefined,
        walk: walking ? t * 6.5 : null, mouth: bad ? -0.9 : 1,
        armF: wave ? [2.55, 2.55 + 0.45 * Math.sin(t * 9)] : shake ? [1.15, 1.55 + 0.12 * Math.sin(t * 10)] : turnAway ? [1.0, 2.6] : undefined,
        armB: turnAway ? [1.0, 2.6] : undefined, lean: turnAway ? -0.06 : 0 }, ground, h, t);
      out.push(oth.g, act.g, tag(ox, othName, othCol), Math.abs(ax - ox) < 0.4 * h ? null : tag(ax, actName, actCol));
      if (bad) out.push(<Bubble key="b1" x={ox - 20} y={oth.head[1] - 120} text="Salam!" col={accent} a={othGreets ? 1 - seg01(u, 0.53, 0.6) : 0} t={t} />);
      if (bad && u > 0.55) out.push(<Bubble key="b2" x={ox + 10} y={oth.head[1] - 120 + (u > 0.6 ? 0 : 0)} text="…?" col={rgba(A_COL, 0.6)} a={seg01(u, 0.6, 0.7)} t={t} />);
      if (good) out.push(<Bubble key="g1" x={ax + 30} y={act.head[1] - 120} text={kind === "smile" ? "Salam!" : "As-salamu alaykum!"} col={accent} a={wave ? seg01(u, 0.35, 0.45) * (1 - seg01(u, 0.7, 0.8)) : 0} t={t} />);
      if (good && u > 0.6) out.push(<Hearts key="h" x={(ax + ox) / 2} y={act.head[1] - 30} lf={lf} col={accent} />);
      break;
    }
    case "road": {
      const px = (xl + xr) / 2 + 0.06 * W;
      const branch = pr.variant !== "stone";
      const ax = good ? xl - 0.2 * W + ease(u, 0, 0.3) * (px - 0.2 * h - (xl - 0.2 * W)) + ease(u, 0.62, 0.85) * 0.25 * W
        : xl - 0.25 * W + u * 1.5 * W;
      const pick = good ? ease(u, 0.32, 0.5) : 0;
      const carry = good ? ease(u, 0.62, 0.85) : 0;
      const dropped = good && u > 0.86;
      const walking = good ? (u < 0.3 || (u > 0.62 && u < 0.85)) : true;
      const near = Math.abs(ax - px) < 0.2 * h;
      const act = stick({ x: ax, dir: 1, color: actCol, walk: walking ? t * 6.5 : null, mouth: good ? 0.9 : -0.2,
        lean: good && u > 0.3 && u < 0.62 ? 0.5 * Math.sin(pick * Math.PI) + 0.1 : 0,
        lift: bad && near ? Math.sin(clamp01(1 - Math.abs(ax - px) / (0.2 * h)) * Math.PI / 2) : 0,
        armF: good && u > 0.32 && !dropped ? [0.9, 1.1] : undefined }, ground, h, t);
      // the harmful thing: on the path, then in the hand, then dropped at the side of the path
      let ox = px, oy = ground - 12;
      if (good && u > 0.42 && !dropped) { ox = act.fh[0]; oy = act.fh[1]; }
      if (dropped) { ox = xr + 0.42 * h; oy = ground - 12 + ease(u, 0.86, 0.95) * 0; }
      const warn = bad ? 0.5 + 0.5 * Math.sin(t * 8) : 0;
      out.push(
        <g key="thing">
          {dropped ? <ellipse cx={xr + 0.42 * h} cy={ground + 2} rx={70} ry={18} fill={rgba("#6BCB77", 0.35)} /> : null}
          {bad ? <circle cx={ox} cy={oy - 10} r={60 + 10 * warn} fill="none" stroke="#FF6B5E" strokeOpacity={0.6 * warn} strokeWidth={6} /> : null}
          {branch ? (
            <g stroke="#B98A5A" strokeWidth={10} strokeLinecap="round" fill="none" transform={`translate(${ox} ${oy})`}>
              <line x1={-60} y1={0} x2={60} y2={-8} />
              <line x1={-20} y1={-2} x2={-38} y2={-30} /><line x1={18} y1={-5} x2={34} y2={-34} /><line x1={40} y1={-7} x2={58} y2={18} />
              {[-48, -28, -6, 14, 30, 50].map((k, i) => <line key={i} x1={k} y1={-3} x2={k + 6} y2={i % 2 ? -18 : 12} strokeWidth={5} stroke="#E7C9A0" />)}
            </g>
          ) : (
            <polygon transform={`translate(${ox} ${oy})`} points="-42,10 -30,-26 4,-40 38,-22 46,10" fill="#8C939C" stroke={A_COL} strokeWidth={5} strokeLinejoin="round" />
          )}
        </g>,
      );
      out.push(act.g, tag(ax, actName, actCol));
      if (good && u > 0.88) out.push(<Hearts key="h" x={act.head[0]} y={act.head[1] - 40} lf={lf} col={accent} />);
      break;
    }
    case "parent": {
      // the elder (a parent): stooped, with a cane and two bags; never a religious figure
      const ex = xr + 0.05 * W;
      const run = good ? ease(u, 0, 0.35) : 0;
      const ahead = bad && pr.variant === "father";   // "Sami walks far ahead": he must walk away, not stand there
      const ax = ahead ? xl + (0.1 - 0.16 * ease(u, 0, 1)) * W : good ? xl - 0.2 * W + run * (ex - 0.56 * h - (xl - 0.2 * W)) : xl;   // stops beside her: figures and name tags never overlap
      const take = good && u > 0.38;
      const together = good ? ease(u, 0.5, 1) * 0.12 * W : 0;
      const wob = !take ? 0.06 * Math.sin(t * 5) : 0;
      const elder = stick({ x: ex + together, dir: -1, color: ELDER_COL, bent: 0.6, mouth: take ? 1 : -0.4, lean: wob,
        armF: [0.2, 0.1], armB: [-0.1, 0], walk: good && u > 0.5 ? t * 3 : null }, ground, h * 0.9, t + 2);
      const act = stick({ x: ax + together, dir: ahead ? -1 : 1, color: actCol, walk: ahead ? t * 5 : (good && (u < 0.35 || u > 0.5)) ? t * 6.5 : null, mouth: good ? 1 : 0,
        armF: bad ? [2.6, 2.75] : take ? [0.05, 0.05] : undefined, armB: take ? [-0.05, 0] : undefined, look: bad ? 1 : undefined }, ground, h, t);
      const bagAt = (hp: P, k: number) => <rect key={`bag${k}`} x={hp[0] - 30} y={hp[1] - 6} width={60} height={70} rx={10} fill={rgba(accent, 0.25)} stroke={accent} strokeWidth={6} />;
      out.push(elder.g, act.g);
      out.push(take ? [bagAt(act.fh, 1), bagAt(act.bh, 2)] : [bagAt(elder.fh, 1), bagAt(elder.bh, 2)]);
      // cane
      out.push(<line key="cane" x1={elder.fh[0] - 8} y1={elder.fh[1]} x2={elder.fh[0] - 14} y2={ground} stroke={rgba(A_COL, 0.7)} strokeWidth={7} strokeLinecap="round" />);
      if (bad) {
        out.push(<rect key="phone" x={act.fh[0] - 20} y={act.fh[1] - 40} width={40} height={64} rx={8} fill={rgba("#9AD8FF", 0.85)} stroke={A_COL} strokeWidth={4} />);
        out.push(<circle key="glow" cx={act.fh[0]} cy={act.fh[1] - 10} r={60} fill={rgba("#9AD8FF", 0.15 + 0.08 * Math.sin(t * 6))} />);
        [0, 1].map((i) => { const q = ((t * 0.8) + i * 0.5) % 1; out.push(<circle key={`sw${i}`} cx={elder.head[0] + 34 + 8 * i} cy={elder.head[1] - 10 + q * 60} r={7} fill="#9AD8FF" opacity={1 - q} />); return null; });
      }
      if (good && u > 0.6) out.push(<Hearts key="h" x={(ax + ex) / 2 + together} y={act.head[1] - 40} lf={lf} col={accent} />);
      out.push(tag(ax + together, actName, actCol), tag(ex + together, (pr.variant === "mother" ? "MOTHER" : pr.variant === "father" ? "FATHER" : "PARENT"), ELDER_COL));
      break;
    }
    case "voice": {
      const ox = xr;
      const shout = bad;
      const act = stick({ x: xl, dir: 1, color: actCol, mouth: shout ? 2 : 1, shake: shout ? 3 : 0,
        armF: shout ? [2.4 + 0.3 * Math.sin(t * 14), 2.9] : [0.55 + 0.18 * Math.sin(t * 4), 1.35 + 0.3 * Math.sin(t * 5.3)],
        armB: shout ? [2.2 + 0.3 * Math.sin(t * 13 + 1), 2.8] : undefined, lean: shout ? 0.12 : 0.03 }, ground, h, t);
      const back = shout ? ease(u, 0.1, 0.3) * 0.08 * W : 0;
      const shake = good && u > 0.7;
      const oth = stick({ x: ox + back, dir: -1, color: othCol, mouth: shout ? -0.6 : 1, lean: shout ? -0.08 : 0.04,
        armF: shake ? [1.15, 1.55 + 0.12 * Math.sin(t * 10)] : shout ? [1.6, 2.2] : [0.25, 2.7] }, ground, h, t + 0.7);
      out.push(act.g, oth.g, tag(xl, actName, actCol), tag(ox + back, othName, othCol));
      if (shout) {
        out.push(<Waves key="w" x={act.head[0] + act.hr * 1.4} y={act.head[1]} dir={1} col="#FF6B5E" lf={lf} big />);
        out.push(<Bubble key="b" x={act.head[0] + 40} y={act.head[1] - 130} text="!!!" col="#FF6B5E" a={1} angry t={t} />);
      } else {
        out.push(<Waves key="w" x={act.head[0] + act.hr * 1.4} y={act.head[1]} dir={1} col={accent} lf={lf} />);
        if (u > 0.4) out.push(<Hearts key="h" x={(xl + ox) / 2} y={act.head[1] - 30} lf={lf} col={accent} />);
      }
      break;
    }
    case "food": {
      const ox = xr;
      const reach = pr.variant === "reach";
      const give = good && !reach ? ease(u, 0.3, 0.6) : 0;
      const ax = xl + give * 0.18 * W;
      const eat = bad && !reach;
      const loop = Math.abs(Math.sin(t * 4));
      const act = stick({ x: ax, dir: eat ? -1 : 1, look: eat ? -1 : undefined, color: actCol, mouth: good ? 1 : 0.2,
        armF: eat ? [1.6 + 0.6 * loop, 2.6] : give > 0 ? [1.25, 1.5] : reach ? [1.1 + (bad ? 0.5 * Math.sin(t * 5) : 0.1 * Math.sin(t * 3)), 1.4] : [1.1, 1.6] }, ground, h, t);
      const got = give > 0.95;
      const oth = stick({ x: ox - give * 0.1 * W, dir: -1, color: othCol, mouth: bad && !reach ? -0.5 : good && u > 0.5 ? 1 : 0.3,
        armF: got ? [1.25, 1.5] : reach ? [1.1, 1.6] : [0.25, 2.7] }, ground, h, t + 0.8);
      out.push(act.g, oth.g, tag(ax, actName, actCol), tag(ox - give * 0.1 * W, othName, othCol));
      if (reach) {
        const tx = (xl + xr) / 2, ty = ground - 0.42 * h;
        out.push(<g key="table"><rect x={tx - 150} y={ty} width={300} height={14} rx={7} fill={rgba(A_COL, 0.6)} />
          <line x1={tx - 120} y1={ty + 14} x2={tx - 120} y2={ground} stroke={rgba(A_COL, 0.5)} strokeWidth={8} />
          <line x1={tx + 120} y1={ty + 14} x2={tx + 120} y2={ground} stroke={rgba(A_COL, 0.5)} strokeWidth={8} />
          <ellipse cx={tx} cy={ty - 14} rx={110} ry={26} fill={rgba(accent, 0.3)} stroke={accent} strokeWidth={6} /></g>);
        if (bad) out.push(<circle key="far" cx={tx + 70} cy={ty - 18} r={30 + 8 * Math.sin(t * 8)} fill="none" stroke="#FF6B5E" strokeWidth={5} />);
      } else {
        const hp = got ? oth.fh : act.fh;
        out.push(<g key="plate"><ellipse cx={hp[0]} cy={hp[1] - 8} rx={62} ry={16} fill={rgba(accent, 0.3)} stroke={accent} strokeWidth={6} />
          <path d={`M ${hp[0] - 34} ${hp[1] - 14} Q ${hp[0]} ${hp[1] - 58} ${hp[0] + 34} ${hp[1] - 14}`} fill={rgba("#F2B05E", 0.8)} />
          {[0, 1, 2].map((i) => { const q = ((t * 0.7) + i / 3) % 1; return <path key={i} d={`M ${hp[0] - 20 + 20 * i} ${hp[1] - 60 - q * 60} q 10 -14 0 -28`} stroke={rgba(A_COL, 0.6 * (1 - q))} strokeWidth={5} fill="none" />; })}</g>);
      }
      if (good && u > 0.62) out.push(<Hearts key="h" x={(ax + ox) / 2} y={act.head[1] - 30} lf={lf} col={accent} />);
      break;
    }
    case "animal": {
      const dx = xr + 0.06 * W, gy = ground;
      const arrive = good ? ease(u, 0, 0.3) : 0;
      const ax = good ? xl - 0.2 * W + arrive * (dx - 0.36 * h - (xl - 0.2 * W)) : xl - 0.3 * W + u * 1.6 * W;
      const pour = good ? seg01(u, 0.35, 0.65) : 0;
      const fill = good ? ease(u, 0.4, 0.7) : 0;
      const drink = good && u > 0.7;
      const act = stick({ x: ax, dir: 1, color: actCol, walk: (good ? u < 0.3 : true) ? t * 6.5 : null, mouth: good ? 1 : 0,
        armF: good && u > 0.32 ? [1.5, 2.2] : undefined }, ground, h, t);
      const wag = drink ? Math.sin(t * 16) * 0.5 : 0.1 * Math.sin(t * 2);
      const pant = drink ? 0 : 6 * Math.abs(Math.sin(t * 9));
      out.push(
        <g key="dog" stroke={A_COL} strokeWidth={8} strokeLinecap="round" strokeLinejoin="round" fill="none">
          <ellipse cx={dx + 40} cy={gy - 70} rx={70} ry={34} />
          <line x1={dx + 0} y1={gy - 44} x2={dx - 4} y2={gy} /><line x1={dx + 20} y1={gy - 42} x2={dx + 24} y2={gy} />
          <line x1={dx + 70} y1={gy - 44} x2={dx + 74} y2={gy} /><line x1={dx + 92} y1={gy - 48} x2={dx + 96} y2={gy} />
          <path d={`M ${dx + 108} ${gy - 82} q ${30 * Math.cos(wag)} ${-40 + 20 * Math.sin(wag)} ${44} ${-50}`} />
          <g transform={`translate(${dx - 30} ${gy - (drink ? 60 : 104)})`}>
            <circle cx={0} cy={0} r={34} /><path d="M -20 -26 l -14 -24 l 22 12" />
            <circle cx={-12} cy={-6} r={4} fill={A_COL} />
            {!drink ? <path d={`M -20 22 q -4 ${20 + pant} 8 ${18 + pant}`} stroke="#FF8FA3" strokeWidth={9} /> : null}
          </g>
          <path d={`M ${dx - 90} ${gy - 30} l 14 30 h 60 l 14 -30 z`} fill={rgba(accent, 0.18)} stroke={accent} />
          {fill > 0 ? <rect x={dx - 82} y={gy - 30 + 26 * (1 - fill)} width={88} height={26 * fill} fill={rgba("#6EC1FF", 0.8)} stroke="none" /> : null}
        </g>,
      );
      out.push(act.g, tag(ax, actName, actCol));
      if (good && u > 0.3 && u < 0.7) {
        const hp = act.fh;
        out.push(<g key="jug"><rect x={hp[0] - 22} y={hp[1] - 50} width={44} height={60} rx={10} fill={rgba("#6EC1FF", 0.35)} stroke={A_COL} strokeWidth={5} />
          {pour > 0 && pour < 1 ? <path d={`M ${hp[0] + 18} ${hp[1] - 6} Q ${hp[0] + 40} ${hp[1] + 40} ${dx - 40} ${gy - 34}`} stroke="#6EC1FF" strokeWidth={9} fill="none" strokeLinecap="round" /> : null}</g>);
      }
      if (bad) out.push(<Bubble key="thirst" x={dx - 20} y={gy - 230} text="…" col={rgba(A_COL, 0.7)} a={1} t={t} />);
      if (drink) out.push(<Hearts key="h" x={dx - 30} y={gy - 150} lf={lf} col={accent} />);
      break;
    }
    case "yawn": {
      const ox = xr;
      const y = seg01(u, 0.15, 0.75);
      const open = Math.sin(y * Math.PI);
      const cover = good && open > 0.15;
      const act = stick({ x: xl, dir: 1, color: actCol, mouth: open > 0.15 && !cover ? 2 : 0.4,
        armF: cover ? [2.1, 3.55] : undefined, armB: open > 0.1 ? [2.8 * open, 2.9] : undefined, lean: -0.08 * open }, ground, h, t);
      const oth = stick({ x: ox + (bad ? open * 0.05 * W : 0), dir: -1, color: othCol, mouth: bad && open > 0.3 ? -0.6 : 0.6,
        lean: bad ? -0.1 * open : 0 }, ground, h, t + 0.6);
      out.push(act.g, oth.g, tag(xl, actName, actCol), tag(ox, othName, othCol));
      if (bad && open > 0.2) out.push(<Bubble key="y" x={act.head[0] + 50} y={act.head[1] - 130} text="HAAAA!" col="#FF6B5E" a={open} angry t={t} />);
      break;
    }
    case "tap": {
      const sx = xr + 0.02 * W, sy = ground - 0.42 * h;
      const leave = bad ? ease(u, 0.35, 0.9) : 0;
      const ax = sx - 0.28 * h - leave * 0.9 * W;
      const off = good && u > 0.55;
      const flow = bad ? 1 : good ? (off ? 0 : 0.35) : 0;
      const puddle = bad ? 30 + 160 * u : 0;
      const act = stick({ x: ax, dir: leave > 0.02 ? -1 : 1, color: actCol, walk: leave > 0.02 && leave < 0.98 ? t * 6.5 : null, mouth: good ? 0.9 : 0,
        armF: leave < 0.02 ? (good && u > 0.48 && u < 0.6 ? [1.7, 1.2] : [1.2, 1.6]) : undefined }, ground, h, t);
      out.push(
        <g key="sink">
          <rect x={sx - 10} y={sy} width={170} height={20} rx={8} fill={rgba(A_COL, 0.65)} />
          <path d={`M ${sx + 10} ${sy + 20} q 65 70 130 0`} fill={rgba(A_COL, 0.15)} stroke={rgba(A_COL, 0.6)} strokeWidth={6} />
          <line x1={sx + 70} y1={sy + 80} x2={sx + 70} y2={ground} stroke={rgba(A_COL, 0.5)} strokeWidth={10} />
          <path d={`M ${sx + 120} ${sy} v -80 h -50 v 26`} fill="none" stroke={A_COL} strokeWidth={14} strokeLinecap="round" strokeLinejoin="round" />
          <circle cx={sx + 120} cy={sy - 92} r={16} fill={off ? "#6BCB77" : bad ? "#FF6B5E" : accent} />
          {flow > 0 ? <line x1={sx + 70} y1={sy - 50} x2={sx + 70} y2={sy + 30} stroke="#6EC1FF" strokeWidth={6 + 16 * flow} strokeLinecap="round"
            strokeDasharray="18 10" strokeDashoffset={-lf * 6} /> : null}
          {bad ? <ellipse cx={sx + 70} cy={ground + 8} rx={puddle} ry={puddle * 0.12} fill={rgba("#6EC1FF", 0.45)} /> : null}
          {bad ? [0, 1, 2].map((i) => { const q = ((t * 1.4) + i / 3) % 1; return <circle key={i} cx={sx + 70 + (i - 1) * 40} cy={sy + 40 + q * (ground - sy - 40)} r={7} fill="#6EC1FF" opacity={1 - q} />; }) : null}
        </g>,
      );
      out.push(act.g, tag(ax, actName, actCol));
      if (off) out.push(<Hearts key="h" x={sx + 70} y={sy - 120} lf={lf} col={accent} />);
      break;
    }
    default:
      break;
  }
  return <g>{out}</g>;
};
