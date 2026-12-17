// acting/Scene.tsx: the "acting scenes" layer of the explain Short. Each beat (one narration sentence) gets one scene:
// a set (or two side by side for a comparison), a cast acting it out, props and a camera move. Positions, sizes and
// timings come from lab/explain/acting.py; this file only draws. Every frame is a pure function of (frame, props).
import React from "react";
import { W, clamp01, mix, rgba } from "../kit/core";
import { Character, Look, SEATED, joints, poseFor } from "./rig";
import { SetView } from "./sets";
import { Bed, Boxes, Bricks, Bulb, Calendar, Car, Chair, Chart, Coins, Desk, Door, Fire, Fountain, Rocket, Screen, Shelf, Table, Thermometer, Train, WallClock, Worktop } from "./props";

export type ActorP = { id: string; look: Look; action: string; x: number; x2?: number; face: 1 | -1; s: number; ground: number; delay?: number;
  seat?: "chair" | "sofa" | "none"; desk?: "computer" | "paper" | "none"; extra?: boolean;
  // round 4 lip sync: the narration word intervals (scene seconds) when this actor is the speaker
  talk?: [number, number][] };
export type PropP = { kind: string; x: number; y: number; mode?: string; k?: number; items?: string[]; col?: string; dir?: number; trend?: string; z?: "back" | "front"; from?: number; to?: number };
export type PanelP = { set: string; x: number; w: number; label?: string; labelX?: number; labelY?: number; actors: ActorP[]; props: PropP[]; wall?: string };
export type SceneP = { from: number; to: number; u0: number; u1: number; panels: PanelP[]; camera: string; focus: [number, number]; seed: string };
export type ActingP = { scenes: SceneP[]; fade?: number };

const FPS = 30;
const SPEED: Record<string, number> = { walk: 640, run: 1350, carry: 430 };   // units per second

const actorState = (a: ActorP, t: number) => {
  const t0 = Math.max(0, t - (a.delay ?? 0));
  const moving = a.x2 !== undefined && a.x2 !== a.x && SPEED[a.action] !== undefined;
  let x = a.x, travelled = 0, stillMoving = false;
  if (moving) {
    const dist = Math.abs((a.x2 as number) - a.x);
    const v = SPEED[a.action] * a.s;                 // px per second
    const d = Math.min(dist, v * t0);
    x = a.x + Math.sign((a.x2 as number) - a.x) * d;
    travelled = d / a.s;
    stillMoving = d < dist;
  }
  // a walker that has arrived stands and looks around instead of walking on the spot
  const action = moving && !stillMoving ? (a.action === "carry" ? "carry" : "idle") : a.action;
  return { x, pose: poseFor(action, t0, (a.id.charCodeAt(0) % 7) * 0.9, travelled, stillMoving), action };
};

const ActorView: React.FC<{ a: ActorP; t: number; accent: string; u: number }> = ({ a, t, accent, u }) => {
  if (t < (a.delay ?? 0) && a.x2 === undefined) return null;
  const { x, pose, action } = actorState(a, t);
  const ph = (a.id.charCodeAt(0) % 7) * 0.9;
  // everyone breathes (a slow rise and fall) and sways the head a little; blinks come from the rig
  if (!(a.x2 !== undefined && a.x2 !== a.x)) pose.bob += 4 * Math.sin(t * 2.3 + ph);
  pose.head += 1.5 * Math.sin(t * 1.1 + ph);
  if (a.talk) {   // the speaker's mouth opens and closes with the narration words (syllable-rate flaps inside a word)
    const w = a.talk.find(([s0, s1]) => t >= s0 && t < s1);
    pose.mouth = w ? 0.22 + 0.5 * Math.abs(Math.sin(((t - w[0]) / 0.17) * Math.PI)) : 0;
  } else if (["talk", "point", "call", "point_up"].includes(action)) {
    pose.mouth = 0;   // not the speaker: the mouth stays closed (nobody mouths words they are not saying)
  }
  const seated = SEATED.has(a.action);
  const cook = a.action === "chop" || a.action === "stir";
  const cref = cook ? joints(a.look, poseFor(a.action, 0, 0)) : null;
  const ref = seated ? joints(a.look, poseFor(a.action, 0, 0)) : null;
  const deskTop = ref ? Math.min(ref.hF[1], ref.hB[1]) + 24 : 0;
  const hx = ref ? Math.min(ref.hF[0], ref.hB[0]) - 20 : 0;
  const desk = a.desk && a.desk !== "none" && seated && a.action !== "sit" ? a.desk : a.action === "type" || a.action === "sleep" ? "computer" : a.action === "write" ? "paper" : null;
  const seatKind = seated ? a.seat ?? "chair" : "none";
  const tr = `translate(${x} ${a.ground}) scale(${a.s * a.face} ${a.s})`;
  return (
    <g opacity={a.extra ? 0.92 : 1}>
      {seated && seatKind !== "none" && ref ? <g transform={tr}><Chair seat={ref.hip[1] + 36} sofa={seatKind === "sofa"} accent={accent} /></g> : null}
      <Character look={a.look} pose={pose} x={x} y={a.ground} s={a.s} face={a.face} t={t} accent={accent} />
      {desk && ref ? <g transform={tr}><Desk top={deskTop} hx={hx} t={t} what={desk} night={clamp01((u - 0.4) / 0.4)} /></g> : null}
      {cook && cref ? <g transform={tr}><Worktop top={Math.max(cref.hF[1], cref.hB[1]) + 16} hx={Math.min(cref.hF[0], cref.hB[0]) - 10} t={t} what={a.action === "chop" ? "board" : "pot"} /></g> : null}
    </g>
  );
};

const PropView: React.FC<{ p: PropP; t: number; dur: number; w: number; accent: string; u: number; seed: number }> = ({ p, t, dur, w, accent, u, seed }) => {
  const k = p.k ?? 1;
  switch (p.kind) {
    case "clock": return <WallClock x={p.x} y={p.y} r={90 * k} mode={p.mode ?? "tick"} t={t} u={u} />;
    case "train": return <Train w={w} y={p.y} t={t} dur={dur} mode={p.mode ?? "pass"} accent={accent} u={u} seed={seed} />;
    case "door": {
      const open = p.mode === "opening" ? clamp01(t / 0.8) : p.mode === "closing" ? 1 - clamp01(t / 0.8) : p.mode === "open" ? 1 : 0;
      return <Door x={p.x} base={p.y} open={open} u={u} />;
    }
    case "calendar": return <g transform={`translate(${p.x} ${p.y}) scale(${k}) translate(${-p.x} ${-p.y})`}><Calendar x={p.x} y={p.y} t={t} accent={accent} /></g>;
    case "thermometer": {
      const lv = p.mode === "fall" ? [0.85, 0.2] : p.mode === "low" ? [0.15, 0.25] : p.mode === "high" ? [0.85, 0.95] : [0.15, 0.9];
      return <Thermometer x={p.x} y={p.y} t={t} dur={dur} from={lv[0]} to={lv[1]} />;
    }
    case "bulb": return <Bulb x={p.x} y={p.y} t={t} on={p.mode === "off" ? 0 : clamp01((t - 0.3) / 0.3)} />;
    case "coins": return <Coins x={p.x} base={p.y} t={t} dur={dur} />;
    case "car": return <Car w={w} y={p.y} t={t} dur={Math.max(1.6, dur)} col={p.col ?? accent} dir={p.dir ?? 1} />;
    case "bus": return <Car w={w} y={p.y} t={t} dur={Math.max(2, dur)} col={p.col ?? "#E0A800"} dir={p.dir ?? -1} bus />;
    case "boxes": return <Boxes x={p.x} base={p.y} />;
    case "chart": return <Chart x={p.x} base={p.y} t={t} accent={accent} trend={p.trend ?? "up"} />;
    case "bricks": return <Bricks x={p.x} base={p.y} />;
    case "bed": return <Bed x={p.x} base={p.y} accent={accent} />;
    case "fire": return <Fire x={p.x} base={p.y} t={t} />;
    case "table": return <Table x={p.x} base={p.y} items={p.items ?? ["computer"]} t={t} />;
    case "screen": return <Screen x={p.x} y={p.y} w={(p.k ?? 1) * 560} t={t} accent={accent} />;
    case "rocket": return <Rocket x={p.x} base={p.y} t={t} mode={p.mode ?? "stand"} k={p.k ?? 0.8} />;
    case "fountain": return <Fountain x={p.x} base={p.y} t={t} />;
    case "shelf": return <Shelf x={p.x} base={p.y} seed={seed} />;
    default: return null;
  }
};

const camera = (kind: string, u: number): { k: number; dx: number; dy: number } => {
  const e = u * u * (3 - 2 * u);
  switch (kind) {
    case "push_in": return { k: 1 + 0.1 * e, dx: 0, dy: 0 };
    case "pull_out": return { k: 1.12 - 0.12 * e, dx: 0, dy: 0 };
    case "pan_left": return { k: 1.08, dx: 50 - 100 * e, dy: 0 };
    case "pan_right": return { k: 1.08, dx: -50 + 100 * e, dy: 0 };
    case "tilt_down": return { k: 1.06, dx: 0, dy: 40 - 60 * e };
    default: return { k: 1.03 + 0.02 * Math.sin(u * Math.PI), dx: 0, dy: 0 };
  }
};

const PanelView: React.FC<{ pn: PanelP; sc: SceneP; f: number; accent: string; idx: number }> = ({ pn, sc, f, accent, idx }) => {
  const t = (f - sc.from) / FPS;
  const dur = (sc.to - sc.from) / FPS;
  const u = sc.u0 + (sc.u1 - sc.u0) * clamp01(t / Math.max(0.5, dur * 0.85));
  const back = pn.props.filter((p) => (p.z ?? "back") === "back"), front = pn.props.filter((p) => p.z === "front");
  const actors = [...pn.actors].sort((a, b) => a.ground - b.ground);
  const id = `${sc.from}-${idx}`;
  return (
    <g>
      <defs><clipPath id={`pc-${id}`}><rect x={pn.x} y={0} width={pn.w} height={1920} /></clipPath></defs>
      <g clipPath={`url(#pc-${id})`}>
        <g transform={`translate(${pn.x} 0)`}>
          <SetView kind={pn.set} id={id} w={pn.w} u={u} t={t} seed={`${sc.seed}-${idx}`} accent={accent} wallTint={pn.wall} />
          {back.map((p, i) => <PropView key={`b${i}`} p={p} t={t} dur={dur} w={pn.w} accent={accent} u={u} seed={i} />)}
          {actors.map((a) => <ActorView key={a.id} a={a} t={t} accent={accent} u={u} />)}
          {front.map((p, i) => <PropView key={`f${i}`} p={p} t={t} dur={dur} w={pn.w} accent={accent} u={u} seed={i} />)}
        </g>
      </g>
    </g>
  );
};

const SceneView: React.FC<{ sc: SceneP; f: number; accent: string }> = ({ sc, f, accent }) => {
  const u = clamp01((f - sc.from) / Math.max(1, sc.to - sc.from));
  const c = camera(sc.camera, u);
  const [fx, fy] = sc.focus;
  return (
    <g transform={`translate(${c.dx} ${c.dy}) translate(${fx} ${fy}) scale(${c.k}) translate(${-fx} ${-fy})`}>
      {sc.panels.map((pn, i) => <PanelView key={i} pn={pn} sc={sc} f={f} accent={accent} idx={i} />)}
    </g>
  );
};

/** labels and the divider of a split scene stay still (outside the camera move) */
const SplitChrome: React.FC<{ sc: SceneP; f: number; accent: string; accent2: string }> = ({ sc, f, accent, accent2 }) => {
  if (sc.panels.length < 2) return null;
  const a = clamp01((f - sc.from) / 8);
  return (
    <g>
      {sc.panels.slice(1).map((pn, i) => <g key={i}><rect x={pn.x - 9} y={452} width={18} height={846} fill="#0B1220" /><rect x={pn.x - 4} y={452} width={8} height={846} fill="#F5F7FA" /></g>)}
      {sc.panels.map((pn, i) => pn.label ? (() => {
        // the plate stays inside its own panel (so inside the frame, never over the other label) and a long label shrinks
        // instead of spilling (run 49293373053: '3RD PARTY' ran over 'NO TRACK', 'LOOK FIRST' past the right edge).
        // lab/aishift/daily.py label_plate() mirrors these numbers for the pre-render check.
        const m = 12, room = pn.w - 2 * m, size = Math.min(50, (room - 48) / Math.max(1, pn.label.length * 0.68));
        const w = pn.label.length * size * 0.68 + 48, y = pn.labelY ?? 900;
        const cx = Math.min(Math.max(pn.labelX ?? pn.x + pn.w / 2, pn.x + m + w / 2), pn.x + pn.w - m - w / 2), x = cx - w / 2;
        return (
          <g key={`l${i}`} opacity={a} transform={`translate(0 ${(1 - a) * 20})`}>
            <rect x={x} y={y - size} width={w} height={size * 1.4} rx={size * 0.7} fill={i === 0 ? accent : accent2} stroke="#0B1220" strokeWidth={6} />
            <text x={cx} y={y + size * 0.2} textAnchor="middle" fontFamily="Poppins ExtraBold" fontWeight={800} fontSize={size} fill="#0B1220">{pn.label}</text>
          </g>
        );
      })() : null)}
    </g>
  );
};

export const ActingLayer: React.FC<{ a: ActingP; f: number; accent: string; accent2: string }> = ({ a, f, accent, accent2 }) => {
  const fade = a.fade ?? 8;
  const i = Math.max(0, a.scenes.findIndex((s) => f >= s.from && f < s.to));
  const cur = a.scenes[i] ?? a.scenes[a.scenes.length - 1];
  if (!cur) return null;
  const prev = i > 0 && f < cur.from + fade ? a.scenes[i - 1] : undefined;
  const k = prev ? clamp01((f - cur.from) / fade) : 1;
  return (
    <g>
      {prev ? <g><SceneView sc={prev} f={f} accent={accent} /><SplitChrome sc={prev} f={f} accent={accent} accent2={accent2} /></g> : null}
      <g opacity={k}>
        <SceneView sc={cur} f={f} accent={accent} />
        <SplitChrome sc={cur} f={f} accent={accent} accent2={accent2} />
      </g>
    </g>
  );
};

/** a gallery for checking the library: every action on a grid of cast members (composition ActingGallery) */
export const GALLERY_ACTIONS = ["walk", "run", "type", "write", "point", "point_up", "wave", "carry", "lift", "sit", "cheer", "watch",
  "yawn", "sleep", "talk", "phone", "call", "drink", "think", "shrug", "strike", "strike_fail", "read", "work", "gasp", "stretch", "nod", "idle"];
export const _keep = [W, mix, rgba];
