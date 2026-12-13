// toon/face.tsx: the shared expression set (eyes, lids, pupils, brows, mouths) used by every rig.
// Local coordinates: the rig is already mirrored for facing, so +x is always "forward".
import React from "react";

export type Expr =
  | "neutral" | "happy" | "angry" | "shocked" | "smug" | "sleepy"
  | "scared" | "determined" | "sad" | "suspicious" | "dizzy";

type EyeSpec = { top: number; bot: number; scale: number; pupil: number };
// lid = fraction of the eye covered from the top / bottom; pupil = pupil radius as a fraction of the eye
const EYES: Record<Expr, EyeSpec> = {
  neutral: { top: 0.12, bot: 0, scale: 1, pupil: 0.46 },
  happy: { top: 0.0, bot: 0.38, scale: 1, pupil: 0.5 },
  angry: { top: 0.38, bot: 0.05, scale: 0.95, pupil: 0.42 },
  shocked: { top: 0, bot: 0, scale: 1.32, pupil: 0.22 },
  smug: { top: 0.52, bot: 0.08, scale: 1, pupil: 0.46 },
  sleepy: { top: 0.72, bot: 0.05, scale: 1, pupil: 0.46 },
  scared: { top: 0, bot: 0, scale: 1.2, pupil: 0.24 },
  determined: { top: 0.3, bot: 0.12, scale: 1, pupil: 0.48 },
  sad: { top: 0.28, bot: 0, scale: 1, pupil: 0.52 },
  suspicious: { top: 0.5, bot: 0.3, scale: 1, pupil: 0.46 },
  dizzy: { top: 0, bot: 0, scale: 1.05, pupil: 0 },
};
// brow: [lift (fraction of r, + = up), inner-end tilt (+ = inner end down, angry)]
const BROWS: Record<Expr, [number, number]> = {
  neutral: [0.15, 0], happy: [0.45, -0.1], angry: [-0.05, 0.75], shocked: [0.85, -0.15], smug: [0.15, 0.2],
  sleepy: [-0.05, -0.15], scared: [0.6, -0.6], determined: [0.0, 0.5], sad: [0.35, -0.65], suspicious: [0.05, 0.45],
  dizzy: [0.4, -0.2],
};

/** circle-segment path covering the eye from the top (or bottom) down to a chord at fraction f */
const lidPath = (cx: number, cy: number, r: number, f: number, fromTop: boolean): string => {
  if (f <= 0.001) return "";
  if (f >= 0.999) return `M ${cx - r} ${cy} A ${r} ${r} 0 1 1 ${cx + r} ${cy} A ${r} ${r} 0 1 1 ${cx - r} ${cy} Z`;
  const yc = fromTop ? cy - r + 2 * r * f : cy + r - 2 * r * f;
  const w = Math.sqrt(Math.max(0, r * r - (yc - cy) * (yc - cy)));
  const large = f > 0.5 ? 1 : 0;
  return fromTop
    ? `M ${cx - w} ${yc} A ${r} ${r} 0 ${large} 1 ${cx + w} ${yc} Z`
    : `M ${cx + w} ${yc} A ${r} ${r} 0 ${large} 1 ${cx - w} ${yc} Z`;
};

const spiral = (cx: number, cy: number, r: number, rot: number): string => {
  const pts: string[] = [];
  for (let i = 0; i <= 40; i++) {
    const a = rot + i * 0.42;
    const rr = (r * 0.85 * i) / 40;
    pts.push(`${(cx + Math.cos(a) * rr).toFixed(1)},${(cy + Math.sin(a) * rr).toFixed(1)}`);
  }
  return "M " + pts.join(" L ");
};

export const Eyes: React.FC<{
  expr: Expr; eyes: [number, number][]; r: number; look: [number, number]; blink: boolean; ink: string;
  lid: string; frame: number; white?: string; browColor?: string; browW?: number; noBrows?: boolean; wink?: boolean;
}> = ({ expr, eyes, r, look, blink, ink, lid, frame, white = "#FFFFFF", browColor, browW, noBrows, wink }) => {
  const sp = EYES[expr] ?? EYES.neutral;
  const [lift, tilt] = BROWS[expr] ?? BROWS.neutral;
  const R = r * sp.scale;
  const sw = Math.max(3, r * 0.2);
  const mid = (eyes[0][0] + eyes[eyes.length - 1][0]) / 2;
  return (
    <g>
      {eyes.map(([ex, ey], i) => {
        const inner = ex < mid ? 1 : -1; // direction towards the other eye
        let top = sp.top, bot = sp.bot;
        if (expr === "suspicious" && i === 0) { top = 0.15; bot = 0.0; }
        if (blink || (wink && i === 1)) { top = 1; bot = 0; }
        const px = ex + look[0] * R * 0.38;
        const py = ey + look[1] * R * 0.3;
        const pr = R * sp.pupil;
        return (
          <g key={i}>
            <circle cx={ex} cy={ey} r={R} fill={white} stroke={ink} strokeWidth={sw} />
            {expr === "dizzy" ? (
              <path d={spiral(ex, ey, R, frame * 0.35 + i)} fill="none" stroke={ink} strokeWidth={sw * 0.8} strokeLinecap="round" />
            ) : (
              <>
                <circle cx={px} cy={py} r={pr} fill={ink} />
                <circle cx={px + pr * 0.35} cy={py - pr * 0.4} r={pr * 0.32} fill="#FFFFFF" />
              </>
            )}
            {top > 0 && <path d={lidPath(ex, ey, R, top, true)} fill={lid} stroke={ink} strokeWidth={sw} strokeLinejoin="round" />}
            {top >= 0.999 && <path d={`M ${ex - R * 0.72} ${ey + R * 0.12} Q ${ex} ${ey + R * 0.62} ${ex + R * 0.72} ${ey + R * 0.12}`} fill="none" stroke={ink} strokeWidth={sw * 1.25} strokeLinecap="round" />}
            {bot > 0 && <path d={lidPath(ex, ey, R, bot, false)} fill={lid} stroke={ink} strokeWidth={sw} strokeLinejoin="round" />}
            {!noBrows && (() => {
              const by = ey - R * (1.25 + lift);
              const x0 = ex - R * 0.85, x1 = ex + R * 0.85;
              // the inner end moves down (angry) or up (sad)
              const yIn = by + tilt * R * 0.6, yOut = by - tilt * R * 0.25;
              const [ya, yb] = inner > 0 ? [yOut, yIn] : [yIn, yOut];
              return (
                <path d={`M ${x0} ${ya} Q ${ex} ${Math.min(ya, yb) - R * 0.25} ${x1} ${yb}`} fill="none"
                  stroke={browColor ?? ink} strokeWidth={browW ?? R * 0.32} strokeLinecap="round" />
              );
            })()}
          </g>
        );
      })}
    </g>
  );
};

/** mouth centred at (x, y), width w. Shapes per expression; `talk` 0..1 opens it a little (grunts). */
export const Mouth: React.FC<{ expr: Expr; x: number; y: number; w: number; ink: string; inside?: string; frame: number }> = ({
  expr, x, y, w, ink, inside = "#5A1F24", frame,
}) => {
  const sw = Math.max(3, w * 0.14);
  const h = w / 2;
  const common = { stroke: ink, strokeWidth: sw, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
  switch (expr) {
    case "happy":
      return (
        <g>
          <path d={`M ${x - h} ${y - h * 0.2} Q ${x} ${y + h * 1.4} ${x + h} ${y - h * 0.2} Z`} fill={inside} {...common} />
          <path d={`M ${x - h * 0.45} ${y + h * 0.55} Q ${x} ${y + h * 0.3} ${x + h * 0.45} ${y + h * 0.55}`} fill="#E5707A" stroke="none" />
        </g>
      );
    case "angry":
      return (
        <g>
          <rect x={x - h} y={y - h * 0.35} width={w} height={h * 0.8} rx={h * 0.2} fill="#FFFFFF" {...common} />
          <line x1={x - h} y1={y + h * 0.05} x2={x + h} y2={y + h * 0.05} stroke={ink} strokeWidth={sw * 0.6} />
          {[-0.5, 0, 0.5].map((k) => (
            <line key={k} x1={x + k * h} y1={y - h * 0.35} x2={x + k * h} y2={y + h * 0.45} stroke={ink} strokeWidth={sw * 0.5} />
          ))}
        </g>
      );
    case "shocked":
      return <ellipse cx={x} cy={y + h * 0.2} rx={h * 0.45} ry={h * 0.65} fill={inside} {...common} />;
    case "smug":
      return <path d={`M ${x - h * 0.8} ${y + h * 0.05} Q ${x + h * 0.1} ${y + h * 0.45} ${x + h * 0.85} ${y - h * 0.35}`} fill="none" {...common} />;
    case "sleepy":
      return <ellipse cx={x} cy={y + h * 0.1} rx={h * 0.2 + 0.05 * h * Math.sin(frame * 0.2)} ry={h * 0.25} fill={inside} {...common} />;
    case "scared": {
      const n = 5;
      let d = `M ${x - h} ${y}`;
      for (let i = 1; i <= n; i++) d += ` L ${x - h + (w * i) / n} ${y + (i % 2 ? -h * 0.22 : h * 0.22)}`;
      return <path d={d} fill="none" {...common} />;
    }
    case "determined":
      return <path d={`M ${x - h * 0.8} ${y} L ${x + h * 0.6} ${y} Q ${x + h * 0.85} ${y} ${x + h * 0.9} ${y + h * 0.2}`} fill="none" {...common} />;
    case "sad":
      return <path d={`M ${x - h * 0.75} ${y + h * 0.35} Q ${x} ${y - h * 0.45} ${x + h * 0.75} ${y + h * 0.35}`} fill="none" {...common} />;
    case "suspicious":
      return <path d={`M ${x - h * 0.3} ${y + h * 0.05} L ${x + h * 0.8} ${y - h * 0.08}`} fill="none" {...common} />;
    case "dizzy": {
      let d = `M ${x - h} ${y}`;
      for (let i = 1; i <= 4; i++) d += ` Q ${x - h + (w * (i - 0.5)) / 4} ${y + (i % 2 ? h * 0.4 : -h * 0.4)} ${x - h + (w * i) / 4} ${y}`;
      return <path d={d} fill="none" {...common} />;
    }
    default:
      return <path d={`M ${x - h * 0.6} ${y} Q ${x} ${y + h * 0.18} ${x + h * 0.6} ${y}`} fill="none" {...common} />;
  }
};
