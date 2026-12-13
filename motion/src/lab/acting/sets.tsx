// acting/sets.tsx: flat 2D sets (office, street, home, factory, classroom, nature, station) with a day-to-night sky.
// Drawn in code only (own work, see acting/LICENSES.md). A set is drawn into a panel x 0..w, y 0..1920 (the whole frame
// height; the head plate and captions sit on top). u = night amount 0 (day) .. 0.5 (sunset) .. 1 (night).
import React from "react";
import { mix, rand, rgba } from "../kit/core";
import { SETS3, Set3 } from "./sets3";
import { CLOSEUPS, CloseupView } from "./closeups";
import { Control, Courtyard, Foreground, Kitchen, Library, Moon } from "./sets2";

export const SETS = ["office", "street", "home", "factory", "classroom", "nature", "station", "kitchen", "control", "library", "courtyard"] as const;
export const WALL_Y = 1150;    // interiors: where the back wall meets the floor
export const HORIZON = 1120;   // exteriors: where the far ground starts

const DAY = ["#4FA3E0", "#BFE6FF"], DUSK = ["#3B3F8C", "#FFAE6B"], NIGHT = ["#0A1230", "#25336A"];
export const skyAt = (u: number): [string, string] => {
  if (u <= 0.5) { const k = u / 0.5; return [mix(DAY[0], DUSK[0], k), mix(DAY[1], DUSK[1], k)]; }
  const k = (u - 0.5) / 0.5;
  return [mix(DUSK[0], NIGHT[0], k), mix(DUSK[1], NIGHT[1], k)];
};
const lit = (u: number) => Math.max(0, Math.min(1, (u - 0.45) / 0.25));   // lights come on at dusk

export const Sky: React.FC<{ id: string; x: number; y: number; w: number; h: number; u: number; t: number; seed: string; sun?: boolean }> = ({ id, x, y, w, h, u, t, seed, sun = true }) => {
  const [a, b] = skyAt(u);
  const sy = y + h * (0.18 + 0.75 * Math.min(1, u * 1.4));   // the sun sets as u grows
  const sx = x + w * (0.72 - 0.15 * u);
  const night = Math.max(0, (u - 0.55) / 0.45);
  return (
    <g>
      <defs><linearGradient id={`sky-${id}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={a} /><stop offset="1" stopColor={b} /></linearGradient>
        <clipPath id={`skyc-${id}`}><rect x={x} y={y} width={w} height={h} /></clipPath></defs>
      <rect x={x} y={y} width={w} height={h} fill={`url(#sky-${id})`} />
      <g clipPath={`url(#skyc-${id})`}>
        {night > 0 ? Array.from({ length: Math.round(w * h / 9000) + 6 }).map((_, i) => (
          <circle key={i} cx={x + rand(seed, i, 1) * w} cy={y + rand(seed, i, 2) * h * 0.8} r={1.5 + rand(seed, i, 3) * 2.5}
            fill="#FFFFFF" opacity={night * (0.5 + 0.5 * Math.sin(t * 3 + i))} />)) : null}
        {sun && u < 0.95 ? <g opacity={1 - night}><circle cx={sx} cy={sy} r={Math.min(w, 600) * 0.12} fill={rgba(mix("#FFE58A", "#FF8A4C", Math.min(1, u * 1.6)), 0.3)} />
          <circle cx={sx} cy={sy} r={Math.min(w, 600) * 0.08} fill={mix("#FFE58A", "#FF8A4C", Math.min(1, u * 1.6))} /></g> : null}
        {night > 0 ? <g opacity={night}><circle cx={x + w * 0.25} cy={y + h * 0.22} r={Math.min(w, 600) * 0.06} fill="#F4F1DE" />
          <circle cx={x + w * 0.25 + 16} cy={y + h * 0.22 - 10} r={Math.min(w, 600) * 0.06} fill={a} /></g> : null}
        {[0, 1, 2].map((i) => {
          const cx = x + ((rand(seed, i, 7) * w + t * (12 + 6 * i)) % (w + 300)) - 150, cy = y + h * (0.15 + 0.2 * i);
          return <g key={i} opacity={0.85 - 0.5 * night}><ellipse cx={cx} cy={cy} rx={110} ry={30} fill={mix("#FFFFFF", b, 0.3 + 0.4 * u)} />
            <ellipse cx={cx - 34} cy={cy - 20} rx={56} ry={30} fill={mix("#FFFFFF", b, 0.3 + 0.4 * u)} /></g>;
        })}
      </g>
    </g>
  );
};

/** a row of flat buildings with windows that light up after dusk */
export const City: React.FC<{ x: number; w: number; base: number; u: number; seed: string; scale?: number; far?: boolean }> = ({ x, w, base, u, seed, scale = 1, far = false }) => {
  const L = lit(u);
  const out: React.ReactNode[] = [];
  let cx = x - 40, i = 0;
  while (cx < x + w + 40 && i < 40) {
    const bw = (110 + rand(seed, i, 1) * 120) * scale, bh = (220 + rand(seed, i, 2) * 380) * scale;
    const col = far ? mix("#5B6C9A", "#1A2244", u) : mix(["#6C7FA8", "#8A6F9E", "#5F8F9E", "#9E8A6F"][i % 4], "#141A33", 0.55 * u);
    out.push(<rect key={`b${i}`} x={cx} y={base - bh} width={bw} height={bh} fill={col} />);
    if (!far) {
      for (let r = 0; r < Math.floor(bh / (60 * scale)) - 1; r++) for (let c = 0; c < Math.floor(bw / (44 * scale)); c++) {
        const on = rand(seed, i * 100 + r, c) < 0.55;
        out.push(<rect key={`w${i}-${r}-${c}`} x={cx + 14 * scale + c * 44 * scale} y={base - bh + 24 * scale + r * 60 * scale} width={22 * scale} height={30 * scale}
          fill={on ? mix(rgba("#DCEBFF", 0.55), "#FFD66B", L) : rgba("#0B1220", 0.25 + 0.2 * u)} />);
      }
    }
    cx += bw + 8 * scale;
    i++;
  }
  return <g>{out}</g>;
};

const Floor: React.FC<{ w: number; y: number; c: string; u: number; lines?: boolean }> = ({ w, y, c, u, lines = true }) => (
  <g>
    <rect x={-200} y={y} width={w + 400} height={1920 - y + 10} fill={mix(c, "#0A0E1A", 0.45 * u)} />
    {lines ? Array.from({ length: 9 }).map((_, i) => <line key={i} x1={-200} y1={y + 30 + i * i * 10} x2={w + 200} y2={y + 30 + i * i * 10} stroke={rgba("#000000", 0.07)} strokeWidth={4} />) : null}
    <rect x={-200} y={y} width={w + 400} height={16} fill={rgba("#000000", 0.12)} />
  </g>
);

/** night tint for interiors: the room darkens a little and warm ceiling lights come on */
const RoomLight: React.FC<{ w: number; u: number }> = ({ w, u }) => (
  <g>
    <rect x={-200} y={0} width={w + 400} height={1920} fill={rgba("#0B1433", 0.28 * lit(u))} />
    {[0.3, 0.7].map((k, i) => (
      <g key={i}>
        <rect x={w * k - 90} y={430} width={180} height={18} rx={9} fill={mix("#C9D3E6", "#FFE8A6", lit(u))} />
        {lit(u) > 0 ? <path d={`M${w * k - 90} 448 L${w * k - 260} 1300 L${w * k + 260} 1300 L${w * k + 90} 448 Z`} fill={rgba("#FFE8A6", 0.07 * lit(u))} /> : null}
      </g>
    ))}
  </g>
);

const Window: React.FC<{ id: string; x: number; y: number; w: number; h: number; u: number; t: number; seed: string; city?: boolean; frame?: string }> = ({ id, x, y, w, h, u, t, seed, city = true, frame = "#F5F7FA" }) => (
  <g>
    <defs><clipPath id={`win-${id}`}><rect x={x} y={y} width={w} height={h} /></clipPath></defs>
    <Sky id={`w${id}`} x={x} y={y} w={w} h={h} u={u} t={t} seed={seed} />
    {city ? <g clipPath={`url(#win-${id})`}><City x={x} w={w} base={y + h} u={u} seed={seed + "c"} scale={0.6} /></g> : null}
    <rect x={x} y={y} width={w} height={h} fill="none" stroke={frame} strokeWidth={18} />
    <line x1={x + w / 2} y1={y} x2={x + w / 2} y2={y + h} stroke={frame} strokeWidth={12} />
    <line x1={x} y1={y + h / 2} x2={x + w} y2={y + h / 2} stroke={frame} strokeWidth={10} />
    <rect x={x - 20} y={y + h} width={w + 40} height={20} rx={6} fill={mix(frame, "#000", 0.1)} />
  </g>
);

const Plant: React.FC<{ x: number; y: number; t: number; k?: number }> = ({ x, y, t, k = 1 }) => (
  <g transform={`translate(${x} ${y}) scale(${k})`}>
    {[-40, -15, 10, 35].map((a, i) => <path key={i} d="M0 0 Q -20 -90 0 -170 Q 20 -90 0 0 Z" fill={i % 2 ? "#3E9A4C" : "#2E7D3E"} transform={`rotate(${a + 3 * Math.sin(t * 1.5 + i)})`} />)}
    <path d="M-50 0 L50 0 L38 90 L-38 90 Z" fill="#C0643A" />
  </g>
);

// -------------------------------------------------------------------------------------------- the sets
type SetArgs = { kind: string; id: string; w: number; u: number; t: number; seed: string; accent: string; wallTint?: string; text?: string; dur?: number; top?: number };

export const SetView: React.FC<SetArgs> = (a) => (CLOSEUPS as readonly string[]).includes(a.kind) ? (
  <CloseupView kind={a.kind} id={a.id} w={a.w} t={a.t} dur={a.dur ?? 3} top={a.top ?? 480} text={a.text} seed={a.seed} accent={a.accent} />
) : SETS3.has(a.kind) ? (
  <Set3 kind={a.kind} w={a.w} u={a.u} t={a.t} seed={a.seed} accent={a.accent} text={a.text}
    sky={<Sky id={`s3${a.id}`} x={-200} y={0} w={a.w + 400} h={1200} u={a.u} t={a.t} seed={a.seed} />} />
) : (
  <g>
    <SetBack {...a} />
    <Foreground kind={a.kind} w={a.w} u={a.u} t={a.t} seed={a.seed} accent={a.accent} />
  </g>
);

const SetBack: React.FC<SetArgs> = ({ kind, id, w, u, t, seed, accent, wallTint }) => {
  const W2 = w;
  switch (kind) {
    case "courtyard": return <Courtyard id={id} w={W2} u={u} t={t} seed={seed} />;
    case "control": return <Control w={W2} t={t} />;
    case "moon": return <Moon w={W2} t={t} seed={seed} />;
    case "library": return <Library w={W2} u={u} wall={wallTint} />;
    case "kitchen": return <Kitchen w={W2} u={u} wall={wallTint} />;
    case "street":
    case "nature":
    case "station": {
      const ground = kind === "nature" ? "#7FBF5A" : "#9AA3B5";
      return (
        <g>
          <Sky id={id} x={-200} y={0} w={W2 + 400} h={HORIZON + 10} u={u} t={t} seed={seed} />
          {kind === "nature" ? (
            <g>
              <path d={`M-200 ${HORIZON - 60} Q ${W2 * 0.25} ${HORIZON - 300} ${W2 * 0.55} ${HORIZON - 80} T ${W2 + 200} ${HORIZON - 160} V ${HORIZON + 40} H -200 Z`} fill={mix("#6FA86A", "#1C2C3A", u * 0.7)} />
              <path d={`M-200 ${HORIZON + 10} Q ${W2 * 0.4} ${HORIZON - 150} ${W2 + 200} ${HORIZON - 20} V ${HORIZON + 60} H -200 Z`} fill={mix("#8CC46A", "#1F3324", u * 0.7)} />
              {[0.12, 0.85, 0.5].map((k, i) => {
                const tx = W2 * k, ty = HORIZON + 20 - i * 30, sway = 2.5 * Math.sin(t * 1.4 + i);
                return (
                  <g key={i} transform={`translate(${tx} ${ty}) rotate(${sway}) scale(${0.9 - 0.2 * i})`}>
                    <rect x={-16} y={-200} width={32} height={210} fill="#7A5634" />
                    <circle cx={0} cy={-260} r={110} fill={mix("#3E9A4C", "#13241A", u * 0.7)} />
                    <circle cx={-60} cy={-210} r={70} fill={mix("#2E7D3E", "#13241A", u * 0.7)} />
                    <circle cx={60} cy={-220} r={75} fill={mix("#4FAF5C", "#13241A", u * 0.7)} />
                  </g>
                );
              })}
              <Floor w={W2} y={HORIZON + 40} c={ground} u={u} lines={false} />
              <path d={`M-200 1600 Q ${W2 * 0.3} 1520 ${W2 * 0.6} 1620 T ${W2 + 200} 1580 V 1700 Q ${W2 * 0.5} 1640 -200 1720 Z`} fill={mix("#4FB6D8", "#1A2E55", u * 0.6)} />
              {[0, 1, 2].map((i) => {
                const bx = ((t * 60 + i * 300) % (W2 + 200)) - 100, by = 640 + 40 * i + 10 * Math.sin(t * 6 + i);
                return <path key={i} d={`M ${bx - 22} ${by} q 11 -14 22 0 q 11 -14 22 0`} fill="none" stroke={u > 0.6 ? "#9AA6BB" : "#1B2232"} strokeWidth={5} strokeLinecap="round" />;
              })}
            </g>
          ) : (
            <g>
              <City x={-200} w={W2 + 400} base={HORIZON - 120} u={u} seed={seed + "f"} far />
              <City x={-200} w={W2 + 400} base={HORIZON} u={u} seed={seed} />
              {kind === "station" ? (
                <g>
                  <rect x={-200} y={HORIZON - 10} width={W2 + 400} height={50} fill={mix("#4A5568", "#141A33", u * 0.5)} />
                  <rect x={-200} y={HORIZON + 140} width={W2 + 400} height={16} fill="#5A4636" />
                  {Array.from({ length: Math.ceil((W2 + 400) / 60) }).map((_, i) => <rect key={i} x={-200 + i * 60} y={HORIZON + 132} width={30} height={34} fill="#6B5444" />)}
                  <rect x={-200} y={HORIZON + 124} width={W2 + 400} height={8} fill="#B0B8C8" />
                  <rect x={-200} y={HORIZON + 160} width={W2 + 400} height={8} fill="#B0B8C8" />
                  <rect x={-200} y={420} width={W2 + 400} height={60} fill={mix("#C0392B", "#3A1020", u * 0.5)} />
                  {[0.15, 0.5, 0.85].map((k, i) => <rect key={i} x={W2 * k - 12} y={480} width={24} height={HORIZON - 480} fill={mix("#7A8699", "#2A3045", u * 0.5)} />)}
                </g>
              ) : null}
              <Floor w={W2} y={kind === "station" ? HORIZON + 200 : HORIZON + 40} c={kind === "station" ? "#C9CFD9" : ground} u={u} lines={kind === "station"} />
              {kind === "station" ? <rect x={-200} y={HORIZON + 200} width={W2 + 400} height={22} fill="#FFC300" /> : null}
              {kind === "street" ? (
                <g>
                  <rect x={-200} y={HORIZON + 40} width={W2 + 400} height={120} fill={mix("#4A5060", "#1A1E2A", u * 0.5)} />
                  {Array.from({ length: Math.ceil((W2 + 400) / 160) }).map((_, i) => <rect key={i} x={-200 + i * 160 + ((t * 0) % 160)} y={HORIZON + 94} width={80} height={12} fill="#E6E9F0" opacity={0.7} />)}
                  {[0.08, 0.92].map((k, i) => (
                    <g key={i}>
                      <rect x={W2 * k - 9} y={HORIZON - 260} width={18} height={460} fill="#3A4252" />
                      <rect x={W2 * k - 9} y={HORIZON - 270} width={70 * (i ? -1 : 1)} height={14} fill="#3A4252" />
                      <circle cx={W2 * k + 60 * (i ? -1 : 1)} cy={HORIZON - 250} r={18} fill={mix("#C9D3E6", "#FFE08A", lit(u))} />
                      {lit(u) > 0 ? <circle cx={W2 * k + 60 * (i ? -1 : 1)} cy={HORIZON - 250} r={60} fill={rgba("#FFE08A", 0.25 * lit(u))} /> : null}
                    </g>
                  ))}
                </g>
              ) : null}
            </g>
          )}
        </g>
      );
    }
    case "factory": {
      const wall = wallTint ?? "#8E9AAF";
      return (
        <g>
          <rect x={-200} y={0} width={W2 + 400} height={WALL_Y} fill={mix(wall, "#1A2033", 0.25 + 0.3 * u)} />
          {[0.2, 0.5, 0.8].map((k, i) => <Window key={i} id={`${id}f${i}`} x={W2 * k - 110} y={480} w={220} h={170} u={u} t={t} seed={seed + i} city={false} frame="#5A6478" />)}
          <rect x={-200} y={700} width={W2 + 400} height={26} fill="#6B7487" />
          <rect x={-200} y={760} width={W2 + 400} height={18} fill="#B04A3A" />
          {[0.1, 0.9].map((k, i) => (
            <g key={i} transform={`translate(${W2 * k} 900) rotate(${(i ? -1 : 1) * t * 40})`}>
              {Array.from({ length: 8 }).map((_, j) => <rect key={j} x={-18} y={-110} width={36} height={40} fill="#5A6478" transform={`rotate(${j * 45})`} />)}
              <circle r={85} fill="#5A6478" /><circle r={30} fill="#8E9AAF" />
            </g>
          ))}
          <Floor w={W2} y={WALL_Y} c="#7A7F8C" u={u} />
          {/* conveyor belt behind the actors with boxes riding on it */}
          <rect x={-200} y={WALL_Y - 40} width={W2 + 400} height={44} rx={22} fill="#2F3545" />
          {Array.from({ length: Math.ceil((W2 + 400) / 50) }).map((_, i) => <circle key={i} cx={-200 + i * 50 + ((t * 120) % 50)} cy={WALL_Y - 18} r={12} fill="#596175" />)}
          {[0, 1, 2, 3].map((i) => {
            const bx = ((t * 120 + i * 330) % (W2 + 400)) - 200;
            return <g key={i}><rect x={bx} y={WALL_Y - 130} width={100} height={90} rx={6} fill="#C8915A" /><rect x={bx + 38} y={WALL_Y - 130} width={24} height={90} fill="#E6C08A" /></g>;
          })}
          <rect x={-200} y={WALL_Y + 6} width={W2 + 400} height={14} fill="#FFC300" />
          <RoomLight w={W2} u={u} />
        </g>
      );
    }
    default: {   // office, home, classroom
      const wall = wallTint ?? (kind === "home" ? "#E8C9A0" : kind === "classroom" ? "#A8D5BA" : "#B9C7DD");
      const floor = kind === "home" ? "#B07A50" : kind === "classroom" ? "#C49A6C" : "#7C8799";
      return (
        <g>
          <rect x={-200} y={0} width={W2 + 400} height={WALL_Y} fill={wall} />
          {kind === "home" ? Array.from({ length: Math.ceil((W2 + 400) / 80) }).map((_, i) => <rect key={i} x={-200 + i * 80} y={0} width={34} height={WALL_Y} fill={rgba("#FFFFFF", 0.12)} />) : null}
          <rect x={-200} y={WALL_Y - 60} width={W2 + 400} height={60} fill={mix(wall, "#000", 0.12)} />
          {kind === "classroom" ? (
            <g>
              <rect x={W2 * 0.5 - Math.min(380, W2 * 0.4)} y={560} width={Math.min(760, W2 * 0.8)} height={380} rx={10} fill="#2F5E46" stroke="#8B5A2B" strokeWidth={20} />
              {[0, 1, 2].map((i) => <path key={i} d={`M${W2 * 0.5 - Math.min(300, W2 * 0.3)} ${640 + i * 90} q 60 -30 120 0 t 120 0 t 120 0`} fill="none" stroke={rgba("#FFFFFF", 0.7)} strokeWidth={8} strokeLinecap="round"
                strokeDasharray={`${400 * Math.min(1, t / 2 + 0.3)} 999`} />)}
            </g>
          ) : (
            <Window id={id} x={kind === "home" ? W2 * 0.52 : W2 * 0.18} y={540} w={Math.min(420, W2 * 0.42)} h={420} u={u} t={t} seed={seed} city={kind === "office"} />
          )}
          {kind === "office" ? (
            <g>
              {/* back row of desks with monitors: an open-plan office */}
              {[0.72, 0.95].map((k, i) => (
                <g key={i}>
                  <rect x={W2 * k - 120} y={WALL_Y - 120} width={240} height={14} fill="#5A6478" />
                  <rect x={W2 * k - 60} y={WALL_Y - 220} width={120} height={90} rx={8} fill="#1B2232" />
                  <rect x={W2 * k - 50} y={WALL_Y - 210} width={100} height={70} rx={4} fill={mix("#7FD3FF", "#B8F0FF", 0.5 + 0.5 * Math.sin(t * 2 + i))} />
                </g>
              ))}
              <Plant x={W2 * 0.06} y={WALL_Y - 90} t={t} k={0.8} />
            </g>
          ) : null}
          {kind === "home" ? (
            <g>
              <rect x={W2 * 0.1} y={620} width={150} height={190} rx={8} fill="#F5F7FA" stroke="#8B5A2B" strokeWidth={12} />
              <path d={`M${W2 * 0.1 + 20} 790 L${W2 * 0.1 + 70} 700 L${W2 * 0.1 + 100} 750 L${W2 * 0.1 + 130} 710 L${W2 * 0.1 + 130} 790 Z`} fill="#6FA86A" />
              <Plant x={W2 * 0.95} y={WALL_Y - 90} t={t} k={0.8} />
            </g>
          ) : null}
          <Floor w={W2} y={WALL_Y} c={floor} u={u} />
          {kind === "home" ? <ellipse cx={W2 * 0.5} cy={1420} rx={W2 * 0.42} ry={90} fill={mix(accent, "#FFFFFF", 0.3)} opacity={0.35} /> : null}
          <RoomLight w={W2} u={u} />
        </g>
      );
    }
  }
};
