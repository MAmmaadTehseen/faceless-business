// Toon: wordless cartoon Shorts (lab/toon). Python (lab/toon/engine.py) owns every number per frame: positions,
// squash/stretch, rotation, pose, expression, eye direction, props, camera and effects. This file only draws.
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { Expr } from "./toon/face";
import { Fx, FxItem, ActorAt } from "./toon/fx";
import { PROPS } from "./toon/props";
import { RIGS, RIG_BASE } from "./toon/rigs";
import { SetBack, SetFront, Weather } from "./toon/sets";
import { PROPS_FAMILY } from "./toon/props_family";
import { RIGS_FAMILY } from "./toon/rigs_family";
import { ensurePoppins, FONT } from "./kit";
import { Backdrop, Bg, Ov, Overlay, Pt } from "./toon/direct";
import { FamilySet2D } from "./toon/sets_family";

const FAMILY = new Set(["leomia", "pets"]);   // the 2D family cartoons (owner 2026-12-13: cartoons are 2D)

type Track = Record<string, number[]>;
type CastItem = { id: string; rig: string; h: number; colors: Record<string, string>; head: [number, number] };
export type ToonProps = {
  series: string; set: string; weather: string; palette: Record<string, string>; frames: number; seconds: number;
  width: number; height: number; vw?: number; vh?: number; cast: CastItem[]; propList: { id: string; kind: string; h: number; w: number }[];
  A: Record<string, Track>; P: Record<string, Track>; cam: Track; fx: FxItem[]; poses: string[]; exprs: string[];
  seed: number;
  tm?: number[]; ov?: Ov[]; bgs?: Bg[];   // the director: story frame per output frame, overlays, drawn backgrounds
};

export const TOON_DEFAULT: ToonProps = {
  series: "crabwatch", set: "kiosk", weather: "sun",
  palette: { ink: "#2B1B17", sky_top: "#7CC8EE", sky_bottom: "#DDF3F7", sea: "#2E8FB8", sea_deep: "#1F6E93", sand: "#F2D49B", sand_dark: "#DDB574", foam: "#F4FBFF", accent: "#E5533D", wood: "#A9744A", wood_dark: "#7C5233" },
  frames: 30, seconds: 1, width: 1080, height: 1920, cast: [], propList: [], A: {}, P: {},
  cam: { x: [540], y: [960], z: [1] }, fx: [], poses: ["idle"], exprs: ["neutral"], seed: 0,
};

export const Toon: React.FC<ToonProps> = (p) => {
  const now = useCurrentFrame();
  const f = Math.max(0, Math.min(now, p.frames - 1));
  const frame = p.tm ? p.tm[f] : now;   // a freeze frame freezes the idle movement too; effects keep running on f
  const VW = p.vw ?? p.width, VH = p.vh ?? p.height;   // output view (the portrait Short of a landscape stage: 1080x1920)
  const family = FAMILY.has(p.series);
  const pal = p.palette;
  const ink = pal.ink;
  const castBy: Record<string, CastItem> = {};
  p.cast.forEach((c) => (castBy[c.id] = c));
  const at: ActorAt = (id, ff) => {
    const t = p.A[id], c = castBy[id];
    const k = Math.max(0, Math.min(ff, (t?.x.length ?? 1) - 1));
    const fc = t.fc[k];
    // seated people: the head is lower than the standing head point of the series (z's and the last iris hung over Grandpa)
    const down = ["seat", "sit"].includes(p.poses[t.pose[k]]) ? (c.rig === "adult" ? 0.4 : c.rig === "kid" ? 0.25 : 0) * c.h : 0;
    return { x: t.x[k], y: t.y[k], hx: t.x[k] + fc * c.head[0] * t.sx[k], hy: t.y[k] + c.head[1] * t.sy[k] + down, fc, h: c.h, rig: c.rig };
  };
  const cx = p.cam.x[Math.min(f, p.cam.x.length - 1)], cy = p.cam.y[Math.min(f, p.cam.y.length - 1)], cz = p.cam.z[Math.min(f, p.cam.z.length - 1)], cr = p.cam.r?.[f] ?? 0;

  // spoken lines: the speaker's mouth follows the recording, the words show as a subtitle (most people watch muted)
  const says = p.fx.filter((x) => x.k === "say" && x.f0 <= f && f <= x.f1);
  if (p.fx.some((x) => x.k === "say")) ensurePoppins();
  const talkOf = (id: string) => {
    const s = says.find((x) => x.a === id);
    return s ? s.env?.[f - s.f0] ?? 0.5 + 0.5 * Math.sin((f - s.f0) * 1.1) : undefined;
  };
  const line = says[says.length - 1], said = line?.text;
  const shout = said?.includes("!") ? 1.16 : 1;
  const size = (VH > VW ? 72 : 60) * shout, perLine = VH > VW ? 18 : 40;
  const nowWord = line ? Math.floor(((f - line.f0) / Math.max(1, line.f1 - line.f0)) * (said ?? "").split(" ").length * 1.12) : 0;
  const lines = (said ?? "").split(" ").reduce<string[]>((ls, w) => {
    const l = ls[ls.length - 1];
    return l && (l + " " + w).length <= perLine ? [...ls.slice(0, -1), l + " " + w] : [...ls, w];
  }, []);

  // a head (or a prop) in view pixels, for backgrounds and overlays
  const pt: Pt = (id) => {
    const pr = p.propList.find((x) => x.id === id);
    let wx: number, wy: number, wr: number;
    if (pr) { wx = p.P[id].x[f]; wy = p.P[id].y[f] - pr.h / 2; wr = Math.max(pr.h, pr.w) * 0.5; } else if (castBy[id]) {
      const a = at(id, f), low = Math.abs(Math.sin((p.A[id].r[f] * Math.PI) / 180));   // lying down: the head is near the ground
      wx = a.hx; wy = a.hy + low * a.h * 0.6; wr = a.h * (a.rig === "adult" ? 0.14 : 0.2);
    } else return null;
    const dx = (wx - cx) * cz, dy = (wy - cy) * cz, q = (cr * Math.PI) / 180;
    return { x: VW / 2 + dx * Math.cos(q) - dy * Math.sin(q), y: VH / 2 + dx * Math.sin(q) + dy * Math.cos(q), r: wr * cz };
  };
  const bg = (p.bgs ?? []).filter((b) => b.f0 <= f && f < b.f1).slice(-1)[0];   // a solo cut-in: only this character is drawn
  const soloNear = (id: string) => {
    if (bg!.bare) return false;   // an eyes shot shows eyes
    const own = p.P[id].own?.[f] ?? -1;   // only what this character holds or wears (a rival's beanie floated beside name cards)
    return id === bg!.who || (own >= 0 && p.cast[own]?.id === bg!.who);
  };
  const spin = `translate(${VW / 2} ${VH / 2}) rotate(${cr}) scale(${cz}) translate(${-cx} ${-cy})`;

  const actor = (c: CastItem) => {
    const t = p.A[c.id];
    const Rig = RIGS_FAMILY[c.rig] ?? RIGS[c.rig];
    if (!t || !Rig) return null;
    const k = c.h / (RIG_BASE[c.rig] ?? c.h);   // rigs are drawn at a base height; the series sets the real size
    const r = t.r[f];
    const drop = Math.abs(Math.sin((r * Math.PI) / 180)) * c.h * (c.rig === "kid" || c.rig === "adult" ? 0.34 : 0.22);
    return (
      <g key={c.id} transform={`translate(${t.x[f]},${t.y[f] + drop}) rotate(${r}, 0, ${-c.h / 2}) scale(${t.fc[f] * t.sx[f] * k}, ${t.sy[f] * k})`}>
        <Rig col={c.colors} pose={p.poses[t.pose[f]]} expr={p.exprs[t.expr[f]] as Expr} ph={t.ph[f]} blink={t.blink[f] === 1}
          look={[t.lx[f], t.ly[f]]} frame={frame} ink={ink} h={c.h} carry={t.carry?.[f] === 1}
          {...(RIGS_FAMILY[c.rig] ? { carryN: t.carry?.[f] ?? 0, bald: t.bald?.[f] === 1, talk: talkOf(c.id) } : {})} />
      </g>
    );
  };
  const shadow = (c: CastItem) => {
    const t = p.A[c.id];
    if (!t || c.rig === "tap" || !t.gy || t.gy[f] < 0) return null;
    const lift = Math.max(0, t.gy[f] - t.y[f]);
    const k = Math.max(0.35, 1 - lift / 500);
    return <ellipse key={`s${c.id}`} cx={t.x[f]} cy={t.gy[f] + 2} rx={c.h * 0.42 * k} ry={c.h * 0.07 * k} fill="#000000" opacity={0.18 * k} />;
  };
  const prop = (pp: { id: string; kind: string; h: number; w: number }) => {
    const t = p.P[pp.id];
    const Comp = (family ? PROPS_FAMILY[pp.kind] : undefined) ?? PROPS[pp.kind];
    if (!t || !Comp || t.st[f] === 9) return null;
    return (
      <g key={pp.id} transform={`translate(${t.x[f]},${t.y[f]}) rotate(${t.r[f]}, 0, ${-pp.h / 2}) scale(${t.s[f]})`}>
        <Comp st={t.st[f]} ink={ink} frame={frame} pal={pal} {...(family ? { worn: t.front[f] === 2 } : {})} />
      </g>
    );
  };
  const hidden = p.cast.filter((c) => !bg && p.A[c.id]?.z[f] === -1);
  const pet = (c: CastItem) => (says.some((x) => x.a === c.id) ? 2 : c.rig === "dog" || c.rig === "cat" ? 1 : 0);   // small animals in front of people, never hidden behind legs; whoever speaks is on top
  const shown = p.cast.filter((c) => p.A[c.id] && (bg ? c.id === bg.who : p.A[c.id].z[f] !== -1))
    .sort((a, b) => (a.rig === "tap" ? -1 : b.rig === "tap" ? 1 : pet(a) - pet(b) || p.A[a.id].y[f] - p.A[b.id].y[f]));
  const COVERS = ["lid", "tea_towel"];
  const rank = (pp: { kind: string; h: number }) => (COVERS.includes(pp.kind) ? 2 : pp.h >= 400 ? 0 : 1);   // big set pieces first, covers last
  const back = p.propList.filter((pp) => (!bg || soloNear(pp.id)) && !p.P[pp.id]?.front[f]).sort((a, b) => rank(a) - rank(b));
  const front = p.propList.filter((pp) => (!bg || soloNear(pp.id)) && p.P[pp.id]?.front[f]);
  return (
    <AbsoluteFill style={{ backgroundColor: family ? pal.wall : p.series === "crabwatch" ? "#DDF3F7" : "#1B2340" }}>
      <svg width={VW} height={VH} viewBox={`0 0 ${VW} ${VH}`}>
        {!bg && <g transform={spin}>
          {family ? <FamilySet2D set={p.set} weather={p.weather} frame={frame} pal={pal} />
            : <SetBack series={p.series} set={p.set} weather={p.weather} frame={frame} pal={pal} />}
          {p.cast.map(shadow)}
        </g>}
        {bg && <Backdrop VW={VW} VH={VH} f={f} ink={ink} pt={pt} bg={bg} />}
        <g transform={spin}>
          {hidden.map(actor)}
          {back.map(prop)}
          {shown.map(actor)}
          {front.map(prop)}
          {p.fx.filter((x) => !bg || x.a === bg.who).map((fx, i) => <Fx key={i} fx={fx} f={f} at={at} ink={ink} propAt={(id) => (p.P[id] ? { x: p.P[id].x[f], y: p.P[id].y[f] } : null)} />)}
          {!family && <SetFront series={p.series} set={p.set} weather={p.weather} frame={frame} pal={pal} />}
          {!family && <Weather series={p.series} set={p.set} weather={p.weather} frame={frame} pal={pal} />}
        </g>
        <defs>
          <radialGradient id="tvig" cx="50%" cy="50%" r="75%">
            <stop offset="0.6" stopColor="#000000" stopOpacity={0} />
            <stop offset="1" stopColor="#000000" stopOpacity={family ? 0.16 : p.series === "crabwatch" ? 0.22 : 0.45} />
          </radialGradient>
        </defs>
        <rect x={0} y={0} width={VW} height={VH} fill="url(#tvig)" />
        {/* a shock: white speed lines shoot in from the edges for half a second */}
        {family && p.fx.filter((x) => x.k === "excl" && x.f0 <= f && f < x.f0 + 16).map((x, i) => {
          const u = (f - x.f0) / 16, R0 = Math.hypot(VW, VH) / 2;
          return (
            <g key={`b${i}`} transform={`translate(${VW / 2} ${VH / 2})`} opacity={0.75 * (1 - u)}>
              {Array.from({ length: 30 }, (_, k) => {
                const a = (k / 30) * Math.PI * 2 + 0.07 * Math.sin(k * 7.3 + Math.floor(f / 3)), r = R0 * (0.62 + 0.14 * Math.abs(Math.sin(k * 3.7))), w = 0.028;
                return <path key={k} d={`M ${Math.cos(a) * r} ${Math.sin(a) * r} L ${Math.cos(a - w) * R0 * 1.1} ${Math.sin(a - w) * R0 * 1.1} L ${Math.cos(a + w) * R0 * 1.1} ${Math.sin(a + w) * R0 * 1.1} Z`} fill="#FFFFFF" />;
              })}
            </g>
          );
        })}
        {(p.ov ?? []).filter((o) => o.k !== "iris").map((o, i) => <Overlay key={`o${i}`} VW={VW} VH={VH} f={f} ink={ink} pt={pt} ov={o}
          heads={o.k === "word" ? p.cast.map((c) => pt(c.id)).filter((q): q is { x: number; y: number; r: number } => !!q && q.x > -q.r && q.x < VW + q.r && q.y > -q.r && q.y < VH + q.r) : undefined} />)}
        {/* who is talking: a speech-bubble tail from the subtitle towards the speaker's head (sprint 2026-12-16: the judge
            often could not tell which of two characters standing together said a line) */}
        {said && line?.a && castBy[line.a] && (() => {
          const h = pt(line.a as string);
          if (!h || h.x < 0 || h.x > VW || h.y < 0 || h.y > VH) return null;
          const y0 = VH > VW ? VH * 0.17 : VH * 0.95 - (lines.length - 1) * size * 1.15;
          const top = y0 - size * 0.85, bot = y0 + (lines.length - 1) * size * 1.15 + size * 0.3;
          const down = h.y - h.r > bot, by = down ? bot + 6 : top - 6;
          // short and clear of the face: render 49759457005 showed a long spike cutting across heads
          const bx = Math.max(VW * 0.22, Math.min(VW * 0.78, h.x));
          const room = down ? h.y - h.r * 1.9 - by : by - (h.y + h.r * 1.9);
          if (room < 36) return null;
          const len = Math.min(80, room), ty = down ? by + len : by - len;
          const tx = bx + (h.x - bx) * Math.min(0.5, len / Math.max(1, Math.abs(h.y - by)));
          return <path d={`M ${bx - 34} ${by} L ${bx + 34} ${by} L ${tx} ${ty} Z`} fill="#FFFFFF" stroke={ink} strokeWidth={12} strokeLinejoin="round" paintOrder="stroke" />;
        })()}
        {said && lines.map((l, i) => (
          <text key={i} x={VW / 2} y={(VH > VW ? VH * 0.17 : VH * 0.95 - (lines.length - 1) * size * 1.15) + i * size * 1.15} textAnchor="middle" fontFamily={FONT}
            fontWeight={800} fontSize={size} fill="#FFFFFF" stroke={ink} strokeWidth={size * 0.24} strokeLinejoin="round" paintOrder="stroke">
            {l.split(" ").map((w, j) => {
              const n = lines.slice(0, i).reduce((s, q) => s + q.split(" ").length, 0) + j;
              return <tspan key={j} fill={n === nowWord ? "#FFD23F" : "#FFFFFF"} opacity={n <= nowWord ? 1 : 0}>{(j ? " " : "") + w}</tspan>;
            })}
          </text>
        ))}
        {(p.ov ?? []).filter((o) => o.k === "iris").map((o, i) => <Overlay key={`i${i}`} VW={VW} VH={VH} f={f} ink={ink} pt={pt} ov={o} />)}
      </svg>
    </AbsoluteFill>
  );
};
