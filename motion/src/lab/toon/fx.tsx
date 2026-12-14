// toon/fx.tsx: cartoon effects (dust, stars, speed lines, impact burst, sweat, steam, anger mark, Zs, !, ?, sparkles,
// crumbs, debris, drips). Symbols only, never words.
import React from "react";

export type FxItem = { k: string; f0: number; f1: number; x: number; y: number; a: string | null; y2?: number; p?: string; text?: string; env?: number[] };
export type ActorAt = (id: string, f: number) => { x: number; y: number; hx: number; hy: number; fc: number; h: number; rig: string };

const star = (cx: number, cy: number, r: number, n = 5, inner = 0.45): string => {
  let d = "";
  for (let i = 0; i < n * 2; i++) {
    const a = (i / (n * 2)) * Math.PI * 2 - Math.PI / 2;
    const rr = i % 2 ? r * inner : r;
    d += `${i ? "L" : "M"} ${(cx + Math.cos(a) * rr).toFixed(1)} ${(cy + Math.sin(a) * rr).toFixed(1)} `;
  }
  return d + "Z";
};

export const Fx: React.FC<{ fx: FxItem; f: number; at: ActorAt; ink: string; propAt?: (id: string) => { x: number; y: number } | null }> = ({ fx, f, at, ink, propAt }) => {
  if (f < fx.f0 || f > fx.f1) return null;
  const n = Math.max(1, fx.f1 - fx.f0);
  const u = (f - fx.f0) / n;
  const A = fx.a ? at(fx.a, f) : null;
  const fade = Math.min(1, (1 - u) * 4, u * 8 + 0.2);
  switch (fx.k) {
    case "dust": {
      return (
        <g opacity={(1 - u) * 0.9}>
          {[-1, 1].map((s) => [0, 1, 2].map((i) => (
            <circle key={`${s}${i}`} cx={fx.x + s * (30 + 120 * u * (1 + i * 0.4))} cy={fx.y - 14 - i * 10 - 30 * u} r={18 + 26 * u - i * 4} fill="#EFE6D6" />
          )))}
        </g>
      );
    }
    case "stars": {
      if (!A) return null;
      return (
        <g>
          {[0, 1, 2].map((i) => {
            const a = f * 0.22 + (i * Math.PI * 2) / 3;
            const x = A.hx + Math.cos(a) * A.h * 0.32, y = A.hy - A.h * 0.18 + Math.sin(a) * A.h * 0.08;
            return <path key={i} d={star(x, y, 22)} fill="#FFD84A" stroke={ink} strokeWidth={4} strokeLinejoin="round" opacity={fade} />;
          })}
        </g>
      );
    }
    case "lines": {
      if (!A) return null;
      return (
        <g opacity={0.75 * fade}>
          {[0, 1, 2, 3].map((i) => {
            const y = A.y - A.h * (0.2 + i * 0.2);
            const x = A.x - A.fc * (A.h * 0.55 + ((f * 9 + i * 37) % 60));
            return <line key={i} x1={x} y1={y} x2={x - A.fc * (90 + i * 20)} y2={y} stroke="#FFFFFF" strokeWidth={8} strokeLinecap="round" />;
          })}
        </g>
      );
    }
    case "bang": {
      const s = 0.4 + 1.1 * Math.sin(Math.min(1, u * 1.6) * Math.PI / 2);
      return (
        <g opacity={1 - u * u}>
          <path d={star(fx.x, fx.y, 90 * s, 10, 0.5)} fill="#FFFFFF" stroke={ink} strokeWidth={6} strokeLinejoin="round" />
          <path d={star(fx.x, fx.y, 55 * s, 10, 0.5)} fill="#FFD84A" />
        </g>
      );
    }
    case "sweat": {
      if (!A) return null;
      const x = A.hx - A.fc * A.h * 0.25, y = A.hy - A.h * 0.05 + ((f - fx.f0) % 24) * 2;
      return <path d={`M ${x} ${y - 26} Q ${x + 16} ${y} ${x} ${y + 10} Q ${x - 16} ${y} ${x} ${y - 26} Z`} fill="#8FD3F4" stroke={ink} strokeWidth={4} opacity={fade} />;
    }
    case "steam": {
      if (!A) return null;
      const sx = A.rig === "kettle" ? A.x + A.fc * 186 : A.hx, sy = A.rig === "kettle" ? A.y - 190 : A.hy - A.h * 0.3;
      return (
        <g>
          {[0, 1, 2, 3].map((i) => {
            const k = ((f - fx.f0) * 0.04 + i * 0.25) % 1;
            return <circle key={i} cx={sx + A.fc * 40 * k + 12 * Math.sin(k * 9 + i)} cy={sy - 140 * k} r={18 + 40 * k} fill="#FFFFFF" opacity={(1 - k) * 0.75 * fade} />;
          })}
        </g>
      );
    }
    case "anger": {
      if (!A) return null;
      const s = 1 + 0.15 * Math.sin(f * 0.9);
      const x = A.hx + A.fc * A.h * 0.18, y = A.hy - A.h * 0.22;
      return (
        <g transform={`translate(${x},${y}) scale(${s})`} opacity={fade}>
          {[0, 90, 180, 270].map((r) => <path key={r} d="M 6 -6 Q 22 -6 22 -22" fill="none" stroke="#E53935" strokeWidth={9} strokeLinecap="round" transform={`rotate(${r})`} />)}
        </g>
      );
    }
    case "zzz": {
      if (!A) return null;
      return (
        <g>
          {[0, 1, 2].map((i) => {
            const k = ((f - fx.f0) * 0.02 + i / 3) % 1;
            const s = 14 + 14 * k;
            const x = A.hx + A.fc * (30 + 50 * k), y = A.hy - A.h * 0.2 - 120 * k;
            return <path key={i} d={`M ${x - s} ${y - s} L ${x + s} ${y - s} L ${x - s} ${y + s} L ${x + s} ${y + s}`} fill="none" stroke="#DCE6FF" strokeWidth={7} strokeLinejoin="round" strokeLinecap="round" opacity={(1 - k) * fade} />;
          })}
        </g>
      );
    }
    case "excl": {
      if (!A) return null;
      const pop = Math.min(1, u * 6);
      const x = A.hx + A.fc * A.h * 0.1, y = A.hy - A.h * 0.42;
      return (
        <g transform={`translate(${x},${y}) scale(${0.5 + 0.5 * pop + 0.15 * Math.sin(pop * Math.PI)})`} opacity={fade}>
          <path d="M -12 -70 L 12 -70 L 7 0 L -7 0 Z" fill="#FFD84A" stroke={ink} strokeWidth={6} strokeLinejoin="round" />
          <circle cx={0} cy={22} r={11} fill="#FFD84A" stroke={ink} strokeWidth={6} />
        </g>
      );
    }
    case "quest": {
      if (!A) return null;
      const x = A.hx + A.fc * A.h * 0.12, y = A.hy - A.h * 0.42 + 4 * Math.sin(f * 0.2);
      return (
        <g transform={`translate(${x},${y})`} opacity={fade}>
          <path d="M -20 -40 Q -20 -70 4 -70 Q 26 -70 26 -48 Q 26 -30 6 -22 L 4 -2" fill="none" stroke={ink} strokeWidth={20} strokeLinecap="round" strokeLinejoin="round" />
          <path d="M -20 -40 Q -20 -70 4 -70 Q 26 -70 26 -48 Q 26 -30 6 -22 L 4 -2" fill="none" stroke="#FFFFFF" strokeWidth={10} strokeLinecap="round" strokeLinejoin="round" />
          <circle cx={4} cy={22} r={10} fill="#FFFFFF" stroke={ink} strokeWidth={5} />
        </g>
      );
    }
    case "sparkle": {
      if (!A) return null;
      return (
        <g>
          {[0, 1, 2, 3].map((i) => {
            const a = i * 1.7 + f * 0.05;
            const tw = Math.abs(Math.sin(f * 0.25 + i));
            return <path key={i} d={star(A.x + Math.cos(a) * A.h * 0.6, A.y - A.h * 0.6 + Math.sin(a) * A.h * 0.5, 16 * tw + 4, 4, 0.3)} fill="#FFF3C4" opacity={fade} />;
          })}
        </g>
      );
    }
    case "splinters": {
      if (!A) return null;
      return (
        <g>
          {[0, 1, 2, 3, 4, 5].map((i) => {
            const k = ((f - fx.f0) * 0.05 + i / 6) % 1;
            const x = A.hx + A.fc * 60 + (i - 2.5) * 40 * k, y = A.hy + 10 - 80 * k + 260 * k * k;
            return <rect key={i} x={x} y={y} width={26} height={7} rx={2} fill="#8A5A2E" stroke={ink} strokeWidth={2} transform={`rotate(${i * 60 + f * 20} ${x} ${y})`} opacity={1 - k * 0.5} />;
          })}
        </g>
      );
    }
    case "crumbs": {
      if (!A) return null;
      return (
        <g>
          {[0, 1, 2, 3, 4].map((i) => {
            const k = ((f - fx.f0) * 0.05 + i * 0.2) % 1;
            return <rect key={i} x={A.hx + A.fc * (20 + i * 9) + (i - 2) * 10 * k} y={A.hy + 20 + 160 * k * k} width={10} height={8} fill="#D9A05B" opacity={1 - k} />;
          })}
        </g>
      );
    }
    case "debris": {
      return (
        <g>
          {[0, 1, 2, 3, 4, 5, 6].map((i) => {
            const vx = (i - 3) * 90, vy = -260 - (i % 3) * 90;
            const t = u * 1.2;
            return <rect key={i} x={fx.x + vx * t} y={fx.y + vy * t + 900 * t * t} width={22} height={14} fill={i % 2 ? "#BFC8D0" : "#E5533D"} stroke={ink} strokeWidth={3}
              transform={`rotate(${i * 50 + f * 15} ${fx.x + vx * t} ${fx.y + vy * t + 900 * t * t})`} opacity={1 - u} />;
          })}
        </g>
      );
    }
    case "sandfall": {
      const P = fx.p && propAt ? propAt(fx.p) : null;
      if (!P) return null;
      return (
        <g opacity={1 - u * 0.6}>
          {Array.from({ length: 14 }).map((_, i) => {
            const k = ((f - fx.f0) * 0.06 + i / 14) % 1;
            const x = P.x - 150 + ((i * 97) % 300);
            return <circle key={i} cx={x} cy={P.y + 260 * k * k} r={7 - 4 * k} fill="#E2C285" />;
          })}
        </g>
      );
    }
    case "jet": {   // water from a hose (p) to the soaked character (a)
      const from = fx.p && propAt ? propAt(fx.p) : null;
      if (!A || !from) return null;
      const x0 = from.x + (A.x > from.x ? 50 : -50), y0 = from.y - 34;
      const x1 = A.x, y1 = A.y - A.h * 0.6;
      const mx = (x0 + x1) / 2, my = Math.min(y0, y1) - Math.abs(x1 - x0) * 0.16;
      const L = Math.abs(x1 - x0) * 1.3 + 200;
      const d = `M ${x0} ${y0} Q ${mx} ${my} ${x1} ${y1}`;
      const reach = Math.min(1, (f - fx.f0) / 5);
      return (
        <g opacity={fade}>
          <path d={d} fill="none" stroke={ink} strokeWidth={34} strokeLinecap="round" strokeDasharray={`${L * reach} ${L * 2}`} />
          <path d={d} fill="none" stroke="#7CCBEF" strokeWidth={26} strokeLinecap="round" strokeDasharray={`${L * reach} ${L * 2}`} />
          {reach >= 1 ? <path d={d} fill="none" stroke="#E6F7FF" strokeWidth={9} strokeLinecap="round" strokeDasharray="46 34" strokeDashoffset={-f * 26} /> : null}
          {reach >= 1 ? Array.from({ length: 12 }, (_, i) => {
            const a = (i / 12) * Math.PI * 2, q = ((f * 0.11 + i * 0.37) % 1);
            return <circle key={i} cx={x1 + Math.cos(a) * 150 * q} cy={y1 + Math.sin(a) * 110 * q + 70 * q * q} r={15 * (1 - q) + 4} fill="#A9E0F8" stroke={ink} strokeWidth={3} />;
          }) : null}
        </g>
      );
    }
    case "splash": {   // a bucketful lands on somebody: a crown of water
      const g = 1 - (1 - Math.min(1, u * 1.5)) ** 2;
      return (
        <g opacity={Math.min(1, (1 - u) * 3)}>
          <path d={star(fx.x, fx.y, 250 * g, 11, 0.62)} fill="#7CCBEF" stroke={ink} strokeWidth={7} strokeLinejoin="round" opacity={1 - u * 0.7} />
          <path d={star(fx.x, fx.y, 165 * g, 11, 0.6)} fill="#D9F3FF" opacity={1 - u} />
          {Array.from({ length: 14 }, (_, i) => {
            const a = (i / 14) * Math.PI * 2 + 0.2, d = (150 + (i % 4) * 55) * g;
            return <circle key={i} cx={fx.x + Math.cos(a) * d} cy={fx.y + Math.sin(a) * d * 0.8 + 230 * u * u} r={(10 + (i % 3) * 7) * (1 - u * 0.5)} fill="#A9E0F8" stroke={ink} strokeWidth={4} />;
          })}
        </g>
      );
    }
    case "wet": {   // dripping after a soaking
      if (!A) return null;
      return (
        <g opacity={fade}>
          {[-0.2, -0.07, 0.09, 0.22].map((k, i) => {
            const q = (f * 0.045 + i * 0.29) % 1;
            const x = A.x + k * A.h, y = A.y - A.h * 0.62 + q * A.h * 0.6;
            return <path key={i} d={`M ${x} ${y - 20} Q ${x + 12} ${y} ${x} ${y + 8} Q ${x - 12} ${y} ${x} ${y - 20} Z`} fill="#8FD3F4" stroke={ink} strokeWidth={3} opacity={1 - q * 0.6} />;
          })}
        </g>
      );
    }
    case "drip": {
      const y2 = fx.y2 ?? fx.y + 200;
      const fall = Math.max(0, (u - 0.45) / 0.45);
      if (u < 0.9) {
        const grow = Math.min(1, u / 0.45);
        const y = fx.y + (y2 - fx.y) * fall * fall;
        const r = 11 + 9 * grow;
        return <path d={`M ${fx.x} ${y - r * 2} Q ${fx.x + r} ${y} ${fx.x} ${y + r} Q ${fx.x - r} ${y} ${fx.x} ${y - r * 2} Z`} fill="#8FD3F4" stroke={ink} strokeWidth={3} />;
      }
      const k = (u - 0.9) / 0.1;
      return (
        <g opacity={1 - k}>
          <ellipse cx={fx.x} cy={y2} rx={18 + 50 * k} ry={6 + 10 * k} fill="none" stroke="#8FD3F4" strokeWidth={6} />
          {[-1, 1].map((sd) => <circle key={sd} cx={fx.x + sd * 30 * k} cy={y2 - 40 * Math.sin(k * Math.PI)} r={6} fill="#8FD3F4" />)}
        </g>
      );
    }
    case "puff":   // kicked up by running feet
      return (
        <g opacity={(1 - u) * 0.8}>
          {[0, 1, 2].map((i) => <circle key={i} cx={fx.x - 14 * i + 20 * u} cy={fx.y - 8 - 34 * u * (1 + i * 0.4)} r={9 + 16 * u + i * 4} fill="#F3EBDD" stroke={ink} strokeWidth={2.5} strokeOpacity={0.35} />)}
        </g>
      );
    case "tears": {   // two cartoon fountains
      if (!A) return null;
      return (
        <g opacity={fade}>
          {[-1, 1].map((s) => [0, 1, 2, 3, 4].map((i) => {
            const k = ((f - fx.f0) * 0.06 + i / 5) % 1, x = A.hx + s * A.h * (0.1 + 0.34 * k), y = A.hy + A.h * 0.02 - A.h * 0.16 * k + A.h * 0.6 * k * k;
            return <ellipse key={`${s}${i}`} cx={x} cy={y} rx={8 * (1 - k * 0.4)} ry={12 * (1 - k * 0.4)} fill="#8FD3F4" stroke={ink} strokeWidth={2.5} transform={`rotate(${s * 35 * (1 - k)} ${x} ${y})`} />;
          }))}
        </g>
      );
    }
    case "hearts": {
      if (!A) return null;
      return (
        <g>
          {[0, 1, 2, 3, 4].map((i) => {
            const k = ((f - fx.f0) * 0.025 + i / 5) % 1;
            return <path key={i} transform={`translate(${A.hx + Math.sin(i * 2.4 + k * 4) * A.h * 0.35} ${A.hy - A.h * (0.1 + 0.5 * k)}) scale(${0.7 + 0.6 * k})`} d="M 0 18 C -30 -4 -18 -26 0 -10 C 18 -26 30 -4 0 18 Z" fill="#FF4F79" stroke={ink} strokeWidth={3} opacity={(1 - k) * fade} />;
          })}
        </g>
      );
    }
    case "glint": {   // a smug eye catches the light
      if (!A) return null;
      const q = Math.sin(u * Math.PI), x = A.hx + A.fc * A.h * 0.12, y = A.hy - A.h * 0.07;
      return <path d={star(x, y, A.h * 0.16 * q + 1, 4, 0.16)} fill="#FFFFFF" stroke={ink} strokeWidth={2} transform={`rotate(${u * 70} ${x} ${y})`} />;
    }
    default:
      return null;
  }
};
