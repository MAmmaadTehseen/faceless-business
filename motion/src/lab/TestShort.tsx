// motion/src/lab/TestShort.tsx — 10-second kit proof (build plan step 1).
// One full-bleed night world (RAIN set): sky, skyline, two ground lanes,
// rain, an orange walker and a blue runner as bean Figures, live chips,
// ▶▶ badge, verdict card, burned captions, loop seam. No panel boxes.
// Every value is a pure function of useCurrentFrame(); the sim is a seeded
// dot-catch precomputed in props (or the built-in default).
import React, { useMemo } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import {
  C, W, H, SETS, SeriesChip, Headline, HeadWord, Chip, ChipBar, SpeedBadge,
  VerdictCard, Captions, CapEvent, ClockRow, KitDefs, Grain, Vignette, FgDim,
  Glow, Figure, rainField, RainStreaks, buildings, Skyline, Ground,
  clamp01, loopT, seamMix, seamT, quantFrame, rand,
  mulberry32, camAt, camTransform, ensurePoppins, fmtInt,
  TEXT_RECTS, TextRectProbe, clearTextRects, textRectsAt,
} from "./kit";

export type TestShortProps = {
  seed?: string;
  captions?: CapEvent[];
  fps?: number;
  probe?: boolean;
  probeOnly?: number;
};

const SET = SETS.RAIN;

/** Seeded dot-catch sim: each dot falls in lane 0 or 1 and lands at a
 *  deterministic time. Precomputed once; frames only index it. */
const dotTracks = (seed: string) => {
  const rng = mulberry32(seed);
  return Array.from({ length: 130 }, (_, i) => ({
    lane: rng() < 0.5 ? 0 : 1,
    x: 90 + rng() * 860,
    land: 0.4 + rng() * 8.8,  // seconds
    r: 7 + rng() * 6,
  }));
};

export const TestShort: React.FC<TestShortProps> = ({ seed = "kit-1", captions = [], probe = false, probeOnly }) => {
  ensurePoppins();
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();
  const total = durationInFrames;
  const t = frame / fps;
  clearTextRects();

  // ---- precomputed seeded state ----
  const dots = useMemo(() => dotTracks(seed), [seed]);
  const rain = useMemo(() => rainField(seed + "rain", 240), [seed]);
  const bs = useMemo(() => buildings(seed + "bld", 8), [seed]);

  // ---- beats (10 s proof; the real Short clock scales the Run beat) ----
  const TURN = 8.6 * fps, VERDICT = 9.0 * fps;
  const lp = loopT(frame, total, 24);

  // seam clock: world time rewinds across the last 24 frames so every
  // periodic value (rain, gaits, drift) lands exactly on its frame-0 state.
  const tWorld = seamT(frame, total, 24) / fps;

  // counters: dots landed per lane, quantised to 10 Hz
  const qf = quantFrame(frame);
  const landed = (lane: number): number =>
    dots.filter((d) => d.lane === lane && d.land <= qf / fps).length;
  const countA = landed(0);
  // blue's dots land faster after 6 s (kit proof of the turn)
  const countB = dots.filter(
    (d) => d.lane === 1 && (d.land - (d.land > 6 ? 1.6 : 0)) <= qf / fps).length;

  // camera: drift + hook punch + a focus push onto the runner at 5 s.
  // camAt takes the seam frame clock so drift rewinds exactly.
  const cam = camAt(seamT(frame, total, 24), total, fps, [
    { at: 5 * fps, tx: 640, ty: 1050, zoom: 1.18, len: 36, back: 30 },
  ]);
  // turn shake: 8 frames from TURN, amplitude 10 decaying
  const shakeOn = frame >= TURN && frame < TURN + 8;
  const shakeAmp = shakeOn ? 10 * Math.pow(0.7, frame - TURN) : 0;
  const shakeX = shakeOn ? Math.sin(frame * 2.1) * shakeAmp : 0;
  const shakeY = shakeOn ? Math.cos(frame * 2.7) * shakeAmp : 0;

  // figure phases (walk 32 f, run 20 f) with a pre-roll so frame 0 moves;
  // phases run on the seam clock so the final frame matches frame 0.
  const seamFrame = seamT(frame, total, 24);
  const walkPh = seamFrame + 12;
  const runPh = seamFrame + 5;
  const groundFar = 880, groundNear = 1240;
  // walker: near lane, H 320; runner: far lane, H 250 — walker dominates
  const walkerX = seamMix(140 + (tWorld * 34) % 160, 140, lp);
  const runnerX = seamMix(120 + (tWorld * 66) % 300, 120, lp);
  const wet = clamp01(seamMix(t / 9, 0, lp)); // outfits darken live (second counter)

  const headRows = (): HeadWord[][] => [
    [{ t: "Kit proof: catch" }],
    [{ t: "orange", c: C.optA }, { t: " or " }, { t: "blue", c: C.optB }, { t: "?" }],
  ];
  const rows = headRows();

  // ---- text layers (shared by the real render and the probe) ----
  const textLayers = (
    <g>
      <SeriesChip text="SCIENCE · MODEL" color={C.hi} frame={frame} />
      <Headline rows={rows} frame={frame} />
      {/* sim clock rewinds with the world across the seam (honest rewind) */}
      <ClockRow frame={frame} text={`SIM ${(Math.floor(tWorld * 10) / 10).toFixed(1)} s`}
        dots={[0, 1, 2, 3, 4].map((i) => ({ on: t > i * 2 }))} />
    </g>
  );
  const uiLayers = (
    <g>
      {/* chips docked at fixed rects, far + near lane */}
      <Chip x={64} y={548} color={C.optB} label="RUN" value={fmtInt(seamMix(countB, 2, lp))} frame={frame} />
      <Chip x={64} y={912} color={C.optA} label="WALK" value={fmtInt(seamMix(countA, 2, lp))} frame={frame} />
      <ChipBar x={64} y={912 + 62} w={300} frac={clamp01(seamMix(t / 10, 0, lp))} color={C.optA} />
      <SpeedBadge x={700} y={912} text="▶▶ ×4" frame={frame} at={6 * fps} goneAt={8.4 * fps} />
      {/* delta chip at the turn, in the winner's colour */}
      <Chip x={430} y={548} color={C.optB} label="Δ" value={`+${fmtInt(Math.max(0, countB - countA))}`} frame={frame} at={TURN} small />
      <Captions events={captions} frame={frame} fps={fps} />
      <VerdictCard frame={frame} at={VERDICT} total={total} color={C.optB}
        line1={<span>Blue caught <span style={{ color: C.hi }}>{fmtInt(countB)}</span> drops</span>}
        line2={"against orange's " + fmtInt(countA)}
        line3="MODEL · seeded test sim" />
    </g>
  );

  // probe mode: render the text layers invisibly first (they register their
  // rects during render, in tree order), then paint the rect blocks.
  if (probe) {
    return (
      <div style={{ position: "absolute", width: W, height: H, background: "#FFFFFF", overflow: "hidden" }}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}
          style={{ position: "absolute", left: 0, top: 0, opacity: 0.001 }}>
          <KitDefs />
          {textLayers}
          {uiLayers}
        </svg>
        <TextRectProbe frame={frame} rects={() => textRectsAt(frame)} only={probeOnly} />
      </div>
    );
  }

  return (
    <div style={{ position: "absolute", width: W, height: H, background: C.ink, overflow: "hidden" }}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", left: 0, top: 0 }}>
        <KitDefs />
        {/* ============ BG WORLD (inside camera) ============ */}
        <g transform={`${camTransform(cam)} translate(${shakeX} ${shakeY})`}>
          {/* sky gradient */}
          <rect x={-200} y={-200} width={W + 400} height={1100} fill="url(#lab-sky)" />
          {/* stars */}
          {starField(seed).map((s, i) => (
            <rect key={i} x={s.x} y={s.y} width={s.r} height={s.r} fill={SET.accents.rain} opacity={s.tw ? 0.4 + 0.6 * Math.abs(Math.sin(seamFrame / 26 + i)) : 0.8} />
          ))}
          {/* skyline behind headline */}
          <Skyline bs={bs} color="#111A2E" winColor={SET.accents.window} frame={seamFrame} />
          {/* far ground + walker */}
          <Ground y={groundFar} h={groundNear - groundFar} far={SET.groundFar} rim="#3C5274" />
          {/* road band between lanes */}
          <rect x={-80} y={groundFar + 200} width={W + 160} height={80} fill="#1A2334" />
          {/* near ground */}
          <Ground y={groundNear} h={H - groundNear + 200} far={SET.groundNear} rim="#3C5274" />
          {/* rain over the world */}
          <RainStreaks drops={rain} t={tWorld} />
          {/* lamp glow */}
          <Glow cx={330} cy={groundFar - 260} r={26} color={SET.accents.lamp} maxAlpha={0.16} />
          <Glow cx={690} cy={groundNear - 260} r={26} color={SET.accents.lamp} maxAlpha={0.16} />

          {/* ===== the two characters ===== */}
          {/* runner: far lane, blue, running */}
          <Figure x={runnerX} groundY={groundFar} H={250} facing={1} outfit={C.optB}
            accessory="scarf" gait="run" phase={runPh} wet={wet * 0.7} />
          {/* walker: near lane, orange, walking */}
          <Figure x={walkerX} groundY={groundNear} H={320} facing={1} outfit={C.optA}
            accessory="hood" gait="walk" phase={walkPh} wet={wet} />

          {/* falling dots (the sim itself): streaks + splash on landing */}
          {dots.map((d, i) => {
            const tLand = d.land - (d.lane === 1 && d.land > 6 ? 1.6 : 0);
            const fallT = tLand - tWorld;
            const color = d.lane === 0 ? C.optA : C.optB;
            if (fallT > 0 && fallT < 1.2) {
              const y = (d.lane === 0 ? groundNear : groundFar) - fallT * 900 - 60;
              return (
                <g key={i}>
                  <line x1={d.x} y1={y} x2={d.x} y2={y - 26} stroke={color} strokeWidth={5} opacity={0.75} />
                  <circle cx={d.x} cy={y} r={d.r} fill={color} />
                </g>
              );
            }
            if (fallT <= 0 && fallT > -0.27) {
              // splash: 3 particles, 8-frame life
              const u = -fallT / 0.27;
              const gy = d.lane === 0 ? groundNear : groundFar;
              return (
                <g key={i} opacity={1 - u}>
                  {[0, 1, 2].map((k) => {
                    const ang = 2.4 + k * 0.5 + rand(seed, i, k) * 0.4;
                    const vx = Math.cos(ang) * 30 * u, vy = Math.sin(ang) * 30 * u - 20 * u * (1 - u) * 4;
                    return <circle key={k} cx={d.x + vx} cy={gy - 4 - Math.abs(vy)} r={3} fill={color} />;
                  })}
                </g>
              );
            }
            return null;
          })}
        </g>

        {/* ============ TEXT LAYERS (outside the camera) ============ */}
        {textLayers}
        {uiLayers}

        {/* ============ FOREGROUND (art only) ============ */}
        <g>
          <FgDim />
          <Grain frame={frame} seed={seed} />
          <Vignette />
        </g>
      </svg>
    </div>
  );
};

/** star field: 3 parallax layers, 4 twinkling. */
const starField = (seed: string) => {
  const rng = mulberry32(seed + "stars");
  const out: { x: number; y: number; r: number; tw: boolean }[] = [];
  for (let i = 0; i < 140; i++) out.push({ x: rng() * W, y: rng() * 700, r: 1, tw: false });
  for (let i = 0; i < 40; i++) out.push({ x: rng() * W, y: rng() * 700, r: 2, tw: false });
  for (let i = 0; i < 8; i++) out.push({ x: rng() * W, y: rng() * 640, r: 3, tw: true });
  return out;
};
