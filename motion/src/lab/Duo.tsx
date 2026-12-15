// Duo.tsx: "Two Places" Ten Tongues Short. A asks from a living room, the camera swings to B in B's own place, B answers;
// at the end both sing and dance in B's place. Every frame is a pure function of (frame, props) from lab/duo/build.py.
import React from "react";
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from "remotion";
import { Character, Look, Pose } from "./acting/rig";
import { PlaceB, RoomA, Seat } from "./duo/places";
import { useKitFont } from "./kit/text";
import { clamp01, easeInOutCubic, easeOutBack, lerp, rand } from "./kit/core";

type Ev = { f: number; view: "A" | "B" | "both"; who: "A" | "B"; kind: string; small: string; big: string; bigSize: number; smallSize: number;
  native: string; nativeSize: number; pic: string; line: number; done: number };
export type DuoProps = { frames: number; title: string; titleSize: number; events: Ev[]; total: number; nativeFont: string; place: string; seatB: string;
  lookB: Look; mouthA: number[]; mouthB: number[]; beatLen: number; beat0: number; songFrom: number;
  song: { f: number; act: string; a: string; b: string }[]; pics: string[] };

const SANS = "'Poppins ExtraBold', sans-serif";
const INK = "#10162A";
const GAP = 1500;        // distance between the two places
const SWING = 8;         // frames of a camera swing
const COL = { A: "#4FD8FF", B: "#FFD23F" };
const LOOK_A: Look = { body: "regular", skin: "fair", hair: "short", hairColor: "#6B3E1E", outfit: "hoodie", top: "#F2A51E", bottom: "#33507F", shoe: "#FFFFFF", hat: "cap" };

const camPos = (f: number, evs: Ev[]) => {
  let pos = 0, from = 0, v = 0, dir = 1;
  for (const e of evs) {
    const to = e.view === "A" ? 0 : 1;
    const s = e.f - SWING + 3;                    // the swing lands just after the new speaker starts
    if (to !== from && f >= s) {
      const t = clamp01((f - s) / SWING);
      pos = lerp(from, to, easeInOutCubic(t));
      v = t < 1 ? Math.sin(Math.PI * t) : 0;
      dir = to > from ? 1 : -1;
    }
    from = to;
  }
  return { pos, v, dir };
};

const seated = (t: number, beat: number, mouth: number, who: "A" | "B", pop: number): Pose => {
  const nod = Math.sin(beat * Math.PI * 2);
  const up = who === "A" ? 66 + 5 * Math.sin(t * 3) : 70 + 5 * Math.sin(t * 2.6);
  return {
    bob: 4 * nod - 16 * pop, seat: 1, lean: (who === "A" ? 5 : -2) + 2.5 * nod, head: 5 * nod + (who === "A" ? 4 : 0),
    aF: [up, 148 + 7 * nod], aB: [18 + 4 * nod, 62], lF: [86, 2 + 7 * Math.max(0, nod)], lB: [80, -3],
    eyes: who === "B" && pop > 0.25 ? "happy" : who === "A" && mouth > 0.1 ? "wide" : "open", look: 0.5, lookY: -0.3,
    mouth: mouth < 0.12 ? 0 : 0.3 + 0.7 * mouth, smile: 0.9, brow: who === "A" ? 0.9 : 0.4,
  };
};

const dancing = (beat: number, mouth: number, side: number): Pose => {
  const s = Math.sin(beat * Math.PI + (side > 0 ? 0 : Math.PI)), hop = Math.abs(Math.sin(beat * Math.PI));
  return {
    bob: -34 * hop, seat: 0, lean: 7 * s, head: -9 * s, aF: [108 + 16 * s, 150 + 12 * s], aB: [-108 + 16 * s, -150 + 12 * s],
    lF: [10 + 16 * Math.max(0, s), 4 - 24 * Math.max(0, s)], lB: [-10 + 16 * Math.min(0, s), -4 + 8 * s], eyes: mouth > 0.5 ? "happy" : "open",
    look: 0.3, lookY: 0, mouth: mouth < 0.12 ? 0 : 0.35 + 0.65 * mouth, smile: 1, brow: 0.8,
  };
};

const Pic: React.FC<{ n: string; x: number; y: number; s: number; r?: number; o?: number }> = ({ n, x, y, s, r = 0, o = 1 }) =>
  n ? <image href={staticFile(`emoji/${n}.png`)} x={-s / 2} y={-s / 2} width={s} height={s} opacity={o} transform={`translate(${x} ${y}) rotate(${r})`} /> : null;

/** the word's picture in a frame on the wall, popping in with each new word */
const Frame: React.FC<{ n: string; x: number; since: number; beat: number }> = ({ n, x, since, beat }) => {
  if (!n) return null;
  const k = easeOutBack(clamp01((since + 4) / 9)) * (1 + 0.03 * Math.max(0, Math.cos(beat * Math.PI * 2)));
  return (
    <g transform={`translate(${x} 815) scale(${k}) rotate(${2.5 * Math.sin(beat * Math.PI)})`}>
      <rect x={-172} y={-162} width={344} height={344} rx={40} fill="#000" opacity={0.18} />
      <rect x={-172} y={-174} width={344} height={344} rx={40} fill="#FFFFFF" stroke={INK} strokeWidth={10} />
      <Pic n={n} x={0} y={-2} s={258} />
    </g>
  );
};

const Act: React.FC<{ act: string; a: string; b: string; t: number; beat: number }> = ({ act, a, b, t, beat }) => {
  const inn = easeOutBack(clamp01(t / 0.3)), hop = Math.abs(Math.sin(beat * Math.PI));
  if (act === "eat") {
    const go = easeInOutCubic(clamp01((t - 0.35) / 0.5)), bite = clamp01((t - 0.9) / 1.0);
    const chew = t > 0.9 ? Math.sin(t * 22) * 5 : 0;
    return (
      <g transform={`translate(540 1480) scale(${inn})`}>
        <Pic n={b} x={lerp(170, 108, go)} y={30} s={230 * (1 - 0.92 * (Math.floor(bite * 4) / 4))} r={-8 + chew} />
        <Pic n={a} x={lerp(-190, -40, go)} y={-14 * hop + chew * 0.6} s={340} r={8 * go + chew * 0.5} />
        {t > 0.9 ? [0, 1, 2, 3, 4, 5].map((i) => { const u = (t * 2.2 + i / 6) % 1; return <circle key={i} cx={115 + (rand("c", i) - 0.4) * 230 * u} cy={20 - 110 * u + 210 * u * u} r={9} fill={i % 2 ? "#FFD23F" : "#FFFFFF"} opacity={1 - u} />; }) : null}
      </g>
    );
  }
  if (act === "on")
    return (
      <g transform={`translate(540 1500) scale(${inn})`}>
        <Pic n={b} x={0} y={60} s={370} r={6 * Math.sin(beat * Math.PI)} />
        <Pic n={a} x={60 * Math.sin(beat * Math.PI / 2)} y={-165 - 70 * hop} s={230} r={14 * Math.sin(beat * Math.PI)} />
      </g>
    );
  return (
    <g transform={`translate(540 1490) scale(${inn})`}>
      <Pic n={a} x={-115} y={-34 * hop} s={270} r={-9 * Math.sin(beat * Math.PI)} />
      <Pic n={b} x={135} y={-34 * (1 - hop)} s={250 * (1 + 0.1 * hop)} r={11 * Math.sin(beat * Math.PI)} />
    </g>
  );
};

const Word: React.FC<{ s: string; y: number; size: number; fill: string; font?: string; w?: number }> = ({ s, y, size, fill, font = SANS, w = 22 }) => (
  <text x={540} y={y} textAnchor="middle" fontFamily={font} fontWeight={800} fontSize={size} fill={fill} stroke={INK} strokeWidth={w} strokeLinejoin="round" paintOrder="stroke">{s}</text>
);

export const Duo: React.FC<DuoProps> = (p) => {
  useKitFont();
  const f = useCurrentFrame();
  if (!p.events) return <AbsoluteFill style={{ background: INK }} />;
  const t = f / 30, beat = (f - p.beat0) / p.beatLen;
  const { pos, v, dir } = camPos(f, p.events);
  let i = 0;
  p.events.forEach((e, k) => { if (e.f <= f + 1) i = k; });
  const cur = p.events[i], since = f - cur.f;
  const last = (who: "A" | "B") => { let r: Ev | null = null; for (const e of p.events) if (e.view === who && e.f <= f + SWING) r = e; return r; };
  const eA = last("A") ?? p.events[0], eB = last("B");
  const song = f >= p.songFrom - SWING + 3;
  const popB = eB && f >= eB.f ? Math.max(0, 1 - (f - eB.f) / 9) : 0;
  const popA = Math.max(0, 1 - Math.abs(f - eA.f) / 9);
  const push = song ? 1.02 + 0.025 * Math.max(0, Math.cos(beat * Math.PI * 2)) : 1.03 + 0.0009 * Math.min(60, Math.max(0, since));
  const z = push + 0.1 * v;
  let li = 0;
  p.song.forEach((s, k) => { if (s.f <= f) li = k; });
  const ln = p.song[li];
  const wordPop = cur.kind === "sing" || cur.kind === "answer" || cur.kind === "repeat" ? 0.7 + 0.3 * easeOutBack(clamp01((since + 2) / 7)) : 0.85 + 0.15 * clamp01((since + 3) / 5);
  return (
    <AbsoluteFill style={{ background: INK }}>
      {/* decode every picture up front so none is missing on its first frame */}
      <div style={{ position: "absolute", opacity: 0 }}>{p.pics.map((n) => <Img key={n} src={staticFile(`emoji/${n}.png`)} width={8} height={8} />)}</div>
      <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute" }}>
        <defs><filter id="swing" x="-5%" y="0%" width="110%" height="100%"><feGaussianBlur stdDeviation={`${(34 * v).toFixed(1)} 0`} /></filter></defs>
        <g transform={`translate(540 960) rotate(${(dir * 6 * v).toFixed(2)}) scale(${z.toFixed(4)}) translate(${(-540 - pos * GAP).toFixed(1)} -960)`} filter={v > 0.02 ? "url(#swing)" : undefined}>
          {pos < 0.999 ? (
            <g>
              <RoomA t={t} beat={beat} />
              <Frame n={eA.pic} x={838} since={f - eA.f} beat={beat} />
              <Seat x={340} c="#2F6FB5" face={1} />
              <Character look={LOOK_A} pose={seated(t, beat, p.mouthA[f] ?? 0, "A", popA)} x={350} y={1640} s={1.32} face={1} t={t} accent="#E5484D" shadow={false} />
            </g>
          ) : null}
          {pos > 0.001 ? (
            <g transform={`translate(${GAP} 0)`}>
              <PlaceB kind={p.place} t={t} beat={beat} party={song} />
              {song ? (
                <g>
                  <Character look={LOOK_A} pose={dancing(beat, p.mouthA[f] ?? 0, -1)} x={265} y={1640} s={1.04} face={1} t={t} accent="#E5484D" />
                  <Character look={p.lookB} pose={dancing(beat, p.mouthB[f] ?? 0, 1)} x={815} y={1640} s={1.04} face={-1} t={t} accent="#FFD23F" />
                  <Act act={ln.act} a={ln.a} b={ln.b} t={(f - ln.f) / 30} beat={beat} />
                </g>
              ) : (
                <g>
                  <Frame n={eB?.pic ?? ""} x={242} since={eB?.kind === "repeat" ? 30 : 12} beat={beat} />
                  <Seat x={740} c={p.seatB} face={-1} />
                  <Character look={p.lookB} pose={seated(t, beat, p.mouthB[f] ?? 0, "B", popB)} x={730} y={1640} s={1.32} face={-1} t={t} accent="#FFD23F" shadow={false} />
                </g>
              )}
            </g>
          ) : null}
        </g>
        {/* title + progress */}
        <rect x={110} y={120} width={860} height={84} rx={42} fill={INK} opacity={0.88} />
        <text x={540} y={120 + 42 + p.titleSize * 0.35} textAnchor="middle" fontFamily={SANS} fontWeight={800} fontSize={p.titleSize} fill="#FFFFFF">{p.title}</text>
        {Array.from({ length: p.total }, (_, k) => (
          <rect key={k} x={540 - (p.total * 62) / 2 + k * 62 + 5} y={218} width={52} height={14} rx={7} fill={k < cur.done ? "#FFD23F" : "#FFFFFF"} stroke={INK} strokeWidth={4} opacity={k < cur.done ? 1 : 0.75} />
        ))}
        {/* the words */}
        <Word s={cur.small} y={326} size={cur.smallSize} fill="#FFFFFF" w={16} />
        <g transform={`translate(540 ${430}) scale(${wordPop.toFixed(3)}) translate(-540 -430)`}>
          <Word s={cur.big} y={430 + cur.bigSize * 0.36} size={cur.bigSize} fill={COL[cur.who]} w={26} />
        </g>
        {cur.native ? <Word s={cur.native} y={600} size={cur.nativeSize} fill="#FFFFFF" font={p.nativeFont} w={16} /> : null}
      </svg>
    </AbsoluteFill>
  );
};
