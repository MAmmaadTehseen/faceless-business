// lab/TestShort.tsx — 10-second proof of the shared kit (build plan step 1).
// Exercises: canvas + zones, seeded precomputed sim values, chips, counters,
// pinned headline, sim clock + ▶▶ badge, MODEL tag, burned captions (word
// timings passed as props), stick figure, verdict card, loop seam.
// All motion values are pure functions of useCurrentFrame().
import React from "react";
import { useCurrentFrame, useVideoConfig, random } from "remotion";
import {
  C, FONT, Z, SeriesChip, Headline, HeadLine, OptionChip, SpeedBadge, ModelTag,
  SmallPrint, VerdictCard, Captions, CapEvent, ClockRow, Panel, StickFigure,
  clamp01, seg, easeOutCubic, popEase, moveEase, loopT, seamMix, quantFrame,
  mulberry32, ensurePoppins,
} from "./kit";

export type TestShortProps = {
  seed?: string;
  captions?: CapEvent[];
  /** hook sentence end seconds (audio arrives later from the build script) */
  fps?: number;
};

const DOTS = 120;

/** Precompute every dot's trajectory (seeded): falls in panel A or B, one per
 *  t offset. Deterministic from `seed`; frames only index it. */
const dotTracks = (seed: string) => {
  const rng = mulberry32(seed);
  return Array.from({ length: DOTS }, () => ({
    x0: rng() * 900,
    y0: rng() * 600,
    speed: 60 + rng() * 120, // px per second
    panel: rng() < 0.5 ? 0 : 1,
    wob: rng() * 2 * Math.PI,
  }));
};

export const TestShort: React.FC<TestShortProps> = ({
  seed = "kit-test-1",
  captions = [],
}) => {
  ensurePoppins();
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();
  const total = durationInFrames;
  const t = frame / fps;

  // ---- sim state (pure function of frame) ----
  const dots = dotTracks(seed);
  // counters: dots landed in each panel so far, quantised to 3-frame steps (10 Hz)
  const qf = quantFrame(frame);
  const landed = (panel: number): number => {
    let n = 0;
    for (const d of dots) {
      if (d.panel !== panel) continue;
      // each dot "lands" when its y crosses 600 px
      if (d.y0 + d.speed * (t - 0.2 * ((d.x0 * 7) % 5)) > 600) n++;
    }
    return n;
  };
  const countA = landed(0);
  const countB = landed(1);

  // ---- beats (10 s = 300 frames) ----
  // Hook 0-2.5, Commit 2.5-6 (A ahead), Run 6-17 (counters climb, ▶▶ at 6s),
  // Turn 17-21 (B passes A), Verdict 21-27, Loop 27-30 — scaled to 300 frames.
  const TURN = 17 * fps, VERDICT = 21 * fps;
  const lp = loopT(frame, total, 24); // loop-seam progress

  // B's counter is tuned (in the test props) to pass A's at the Turn; here the
  // fake sim makes B land faster after 6 s, purely as kit proof.
  const bBoost = t < 6 ? 0 : 1.0;
  const countBfast = Math.round(countB * (1 + 0.35 * bBoost * clamp01((t - 6) / 4)));

  // flash border on panel B for 10 frames from the Turn
  const flash = frame >= TURN && frame < TURN + 10 ? clamp01((frame - TURN + 2) / 4) : 0;

  const capEvents: CapEvent[] = captions;

  const lines: HeadLine[] = [
    { t: "Kit proof:", c: null },
    { t: "orange", c: C.optA },
    { t: " or ", c: null },
    { t: "blue", c: C.optB },
    { t: "?", c: null },
  ];
  // flatten to 2 rows: row 1 "Kit proof:", row 2 "orange or blue?"
  const rows: HeadLine[][] = [[{ t: "Kit proof:", c: null }], [
    { t: "orange", c: C.optA }, { t: " or ", c: null }, { t: "blue", c: C.optB }, { t: "?", c: null },
  ]];

  return (
    <div style={{ position: "absolute", width: 1080, height: 1920, background: C.bg, fontFamily: FONT }}>
      {/* series chip */}
      <SeriesChip text="SCIENCE · MODEL" color={C.hi} frame={frame} />

      {/* pinned headline (2 rows) */}
      <svg width={1080} height={240} viewBox="0 0 1080 240" style={{ position: "absolute", top: 276, left: 0 }}>
        {rows.map((row, i) => {
          const flat = row.map((w) => w.t).join("");
          return (
            <text key={i} x={540} y={120 + i * 100} textAnchor="middle" fontSize={92}
              fontFamily={FONT} fontWeight={800} fill={C.text}
              stroke="rgba(6,10,18,0.9)" strokeWidth={92 * 0.14} paintOrder="stroke" strokeLinejoin="round">
              {row.map((w, j) => (
                <tspan key={j} fill={w.c ?? C.text}>{w.t}</tspan>
              ))}
            </text>
          );
        })}
      </svg>

      {/* sim clock row + conditions */}
      <ClockRow frame={frame} text={`T+${(frame / fps).toFixed(1)} s`} color={C.muted} />

      {/* panels A (orange) and B (blue), stacked */}
      <Panel x={60} y={560} w={960} h={320} dim={0}>
        <svg width={960} height={320} viewBox="0 0 960 320">
          {dots.filter((d) => d.panel === 0).map((d, i) => {
            const fall = (t - 0.2 * ((d.x0 * 7) % 5)) * d.speed;
            const y = (d.y0 * 0.2 + fall) % 640;
            if (y > 300) return null;
            return <circle key={i} cx={30 + d.x0} cy={y} r={5} fill={C.optA} opacity={0.85} />;
          })}
          <StickFigure x={820} y={280} h={200}
            pose={{ lArm: [-30, 30], rArm: [30, -30], lLeg: [12, 18], rLeg: [-12, 18], lean: 2 }}
            color={C.text} />
        </svg>
      </Panel>
      <Panel x={60} y={920} w={960} h={320} flash={flash} flashColor={C.optB}>
        <svg width={960} height={320} viewBox="0 0 960 320">
          {dots.filter((d) => d.panel === 1).map((d, i) => {
            const fall = (t - 0.2 * ((d.x0 * 7) % 5)) * d.speed;
            const y = (d.y0 * 0.2 + fall) % 640;
            if (y > 300) return null;
            return <circle key={i} cx={30 + d.x0} cy={y} r={5} fill={C.optB} opacity={0.85} />;
          })}
          <StickFigure x={820} y={280} h={200}
            pose={{ lArm: [-60, 40], rArm: [60, -40], lLeg: [26, 30], rLeg: [-26, 30], lean: 14 }}
            color={C.text} />
        </svg>
      </Panel>

      {/* option chips with live counters (seam-mixed back to frame-0 values) */}
      <OptionChip x={76} y={576} color={C.optA} label="orange" frame={frame}
        value={String(seamMix(countA, 3, lp))} />
      <OptionChip x={76} y={936} color={C.optB} label="blue" frame={frame}
        value={String(seamMix(countBfast, 3, lp))} />

      {/* ▶▶ speed badge from 6 s */}
      <SpeedBadge x={64} y={1084} text="▶▶ ×4" frame={frame} atFrame={6 * fps} total={total} />

      {/* MODEL tag + conditions small print */}
      <ModelTag x={812} y={1146} />
      <SmallPrint x={76} y={1176} text="seeded test sim · dots land at random times" opacity={0.9} />

      {/* delta chip appears at the turn, in the winner's colour */}
      {frame >= TURN ? (
        <OptionChip x={420} y={936} color={C.optB} label="+" frame={frame} atFrame={TURN}
          value={String(Math.max(0, countBfast - countA))} small />
      ) : null}

      {/* burned captions from word timings (props) */}
      <Captions events={capEvents} frame={frame} fps={fps} />

      {/* verdict card */}
      <VerdictCard frame={frame} atFrame={VERDICT} total={total} color={C.optB}
        line1={<span>Blue: <span style={{ color: C.hi }}>{countBfast}</span> dots</span>}
        line2="MODEL: seeded test sim · kit proof 2026-12-03" />

      {/* conditions small print in the caption band when no caption is active */}
      {capEvents.length === 0 && frame < 60 ? (
        <SmallPrint x={90} y={1330} text="no captions supplied: pass captions props from word timings" />
      ) : null}

      {/* loop seam: nothing else needed — counters and chips seam-mix above */}
      <SmallPrint x={72} y={1500 + 0} text="" />
    </div>
  );
};
