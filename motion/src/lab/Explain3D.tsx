// Explain3D.tsx: 3D explain Shorts (3D sprint 1, 2026-12-11). Each beat of a checked script is one or two shots from
// the Explain3D library (sets + cast with actions + acting objects, lab/explain3d/plan.py), the Launch3D NASA shot
// library (rocket shots) or the People3D historic scenes. Cinematic look: HDRI light, soft key, AO, depth of field,
// filmic tone map, grain. On top: the question hook title in the first seconds, small callouts on the spoken word,
// 2-3 word burned captions and the channel end card.
import React, { useLayoutEffect, useMemo, useRef, useState } from "react";
import { AbsoluteFill, continueRender, delayRender, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { C, FONT, W, H, clamp01, easeOutBack, prog, rgba, textW } from "./kit/core";
import { CapEvent, useKitFont } from "./kit/text";
import { Vignette } from "./kit/world";
import { EndCard, EndCardProps } from "./kit/endcard";
import { Callout, CalloutView, Captions } from "./Broll";
import { Assets, useAssets } from "./people3d/stage";
import { SCENES } from "./People3D";
import { SHOTS, Tex } from "./launch3d/shots";
import { useTex } from "./launch3d/util";
import { Post } from "./launch3d/look";
import { CamRig, CamSpec, Cine, Hdri, Key, V3, camAt } from "./explain3d/look";
import { MORE_CAM, MORE_SETS, MORE_THINGS } from "./explain3d/more";
import {
  ActorSpec, Book, CastView, Clock, Dance, Flight, Lib, Needs, SETS, Screen, Tank, ThingP, Toilet, Trap, actCast, actCrowd, beeFlightPos,
  makeCast, useCrowd, useLib,
} from "./explain3d/lib";

type Thing = { kind: string; mode?: string; text?: string; reveal?: number };
export type E3Shot = {
  from: number; to: number; kind: "stage" | "rocket" | "p3d";
  set?: string; cam?: string; framing?: string; actors?: ActorSpec[]; thing?: Thing; crowd?: { n: number; grow?: boolean };
  rocket?: string; scene?: string; p3cam?: string; badge?: string;
};
export type Explain3DProps = {
  frames: number; seed: string; accent: string; shots: E3Shot[]; captions: CapEvent[]; callouts: Callout[];
  hook?: { text: string; from: number; to: number }; endcard?: EndCardProps; cap: { y: number; size: number };
  words: [number, number][]; needs: Needs; ao?: boolean; post?: number; debug?: string;
};

const THINGS: Record<string, React.FC<ThingP>> = { toilet: Toilet, trap: Trap, dance: Dance, flight: Flight, clock: Clock, tank: Tank, book: Book, screen: Screen,
  ...MORE_THINGS };
// the library's sets: lib.tsx + more.tsx (more.tsx's oldstreet replaces the game-asset one)
const ALL_SETS = { ...SETS, ...MORE_SETS };
// subject point (relative to the thing's position) and a comfortable camera distance per acting object
const THING_CAM: Record<string, { off: V3; dist: number; height: number }> = {
  toilet: { off: [0, 0.5, 0], dist: 2.2, height: 0.5 }, trap: { off: [0, 0.8, 0], dist: 3.2, height: 0.15 },
  dance: { off: [0, 0, 0], dist: 1.55, height: 0.05 }, clock: { off: [0, 1.15, 0], dist: 3.6, height: 0.2 },
  tank: { off: [0, 0.75, 0], dist: 2.6, height: 0.35 }, book: { off: [0, 0.85, 0], dist: 1.5, height: 0.75 },
  screen: { off: [0, 0, 0], dist: 4.5, height: -0.6 },
  ...MORE_CAM,
};
// where each acting object stands in each set (otherwise the set's thing slot)
const THING_AT: Record<string, V3> = { trap: [0, 0, 0], tank: [0, 0, 0] };

const Exposure: React.FC<{ v: number }> = ({ v }) => {
  const gl = useThree((s) => s.gl);
  gl.toneMapping = THREE.AgXToneMapping;
  gl.toneMappingExposure = v;
  return null;
};
const Bg: React.FC<{ color: string; fog?: [string, number, number]; sky: boolean }> = ({ color, fog, sky }) => {
  const scene = useThree((s) => s.scene);
  if (!sky) scene.background = new THREE.Color(color);
  scene.fog = fog ? new THREE.Fog(fog[0], fog[1], fog[2]) : null;
  return null;
};


// ThreeCanvas renders (advance) when the FRAME changes; assets that finish loading later only commit React, so a still
// (or the first frame after a canvas mounts) would keep the empty first paint. Advance after every commit of the shot
// and hold the frame (delayRender) until that first real paint has happened.
const Advance: React.FC = () => {
  const advance = useThree((s) => s.advance);
  const [h] = useState(() => delayRender("explain3d first paint", { timeoutInMilliseconds: 240000 }));
  const done = useRef(false);
  useLayoutEffect(() => {
    advance(performance.now());
    if (!done.current) { done.current = true; continueRender(h); }
  });
  return null;
};

// debug probe (black-frame hunt): after the frame's render, read back the centre pixel and report what the scene holds
const Probe: React.FC<{ tag: string }> = ({ tag }) => {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  const camera = useThree((s) => s.camera);
  useFrame(() => {
    const ctx = gl.getContext();
    const px = new Uint8Array(4);
    gl.setRenderTarget(null);
    ctx.readPixels(Math.floor(ctx.drawingBufferWidth / 2), Math.floor(ctx.drawingBufferHeight / 2), 1, 1, ctx.RGBA, ctx.UNSIGNED_BYTE, px);
    let meshes = 0;
    scene.traverse((o) => { if ((o as THREE.Mesh).isMesh) meshes++; });
    console.warn(`[probe ${tag}] px=${Array.from(px).join(",")} buf=${ctx.drawingBufferWidth}x${ctx.drawingBufferHeight} meshes=${meshes} ` +
      `children=${scene.children.length} cam=${camera.position.toArray().map((v) => v.toFixed(2)).join(",")} calls=${gl.info.render.calls} ` +
      `tris=${gl.info.render.triangles} env=${!!scene.environment} err=${ctx.getError()}`);
  }, 5);
  return null;
};
const Cube: React.FC = () => (
  <>
    <ambientLight intensity={1} />
    <mesh position={[0, 0, 0]}><boxGeometry args={[2, 2, 2]} /><meshBasicMaterial color="red" /></mesh>
  </>
);

const StageShot: React.FC<{ L: Lib; s: E3Shot; f: number; words: [number, number][]; accent: string; ao: boolean; post: number }> = ({ L, s, f, words, accent, ao, post }) => {
  const set = useMemo(() => (ALL_SETS[s.set ?? "studio"] ?? ALL_SETS.studio)(L), [L, s.set]);
  const cast = useMemo(() => makeCast(L, s.actors ?? []), [L, s.actors]);
  const crowd = useCrowd(L, s.crowd?.n ?? 0, s.from % 7);
  const t = (f - s.from) / 30;
  const D = Math.max(0.5, (s.to - s.from) / 30);
  const vt = f / 30;
  const thing = s.thing;
  const tAt: V3 = thing ? (THING_AT[thing.kind] ?? set.slots.thing) : set.slots.thing;
  // the lead actor's facing late in the shot (poses are pure functions of time): the camera looks at faces, not backs
  let leadRy: number | null = null;
  if (cast.length) {
    actCast(cast[0], set.slots, D * 0.75, D, words, vt, thing ? tAt : undefined);
    leadRy = (cast[0].A.group.rotation.y * 180) / Math.PI;
  }
  for (const m of cast) actCast(m, set.slots, t, D, words, vt, thing ? tAt : undefined);
  if (crowd.length) actCrowd(crowd, set.slots.path, t, D, !!s.crowd?.grow);
  // camera: subject = the acting object, else the first actor (chest height), else the set's subject
  let at: V3 = set.subject;
  let dist = set.cam.dist, height = set.cam.height;
  if (thing && THING_CAM[thing.kind]) {
    const tc = THING_CAM[thing.kind];
    at = [tAt[0] + tc.off[0], tAt[1] + tc.off[1], tAt[2] + tc.off[2]];
    dist = tc.dist; height = tc.height;
    if (cast.length) {   // keep the person in the frame too: aim between them
      const p = cast[0].A.group.position;
      at = [(at[0] + p.x) / 2, Math.max(1.0, (at[1] + 1.25) / 2), (at[2] + p.z) / 2];
      dist = Math.max(dist, 3.3);
      if (thing.kind === "screen") { at = [tAt[0], tAt[1] - 0.9, tAt[2]]; dist = 6.2; }
    }
  } else if (cast.length) {
    const p = cast[0].A.group.position;
    const walking = ["walk", "carry"].includes(cast[0].action);
    const close = s.framing === "close";
    at = walking ? [0, 1.15, p.z] : [p.x, close ? 1.45 : 1.25, p.z];
    if (cast[0].action === "sit") at = [p.x, 0.95, p.z];
    if (walking) dist = Math.max(dist, 4.5);
  }
  // camera azimuth: from the side the lead actor faces (3/4 front; profile for hands-on work at a fixture), kept
  // within the open side of indoor sets (rooms have no front wall) and within 90 degrees outdoors
  let az = set.cam.az;
  if (leadRy !== null && thing?.kind !== "flight") {
    const off: Record<string, number> = { work: 55, flush: 65, walk: 40, carry: 40, walk_in: 25, sit: 15, point: 30 };
    const side0 = (s.from / 30) % 2 > 1 ? -1 : 1;
    let want = leadRy + side0 * (off[cast[0].action] ?? 20);
    while (want - set.cam.az > 180) want -= 360;
    while (want - set.cam.az < -180) want += 360;
    const lim = set.sky ? 90 : 60;
    az = Math.max(set.cam.az - lim, Math.min(set.cam.az + lim, want));
  }
  if (thing?.kind === "flight") {
    const b = beeFlightPos(t, D, thing.mode === "far");
    at = [b.x, b.y, b.z];
    dist = 1.4; height = 0.15;
  }
  const k = s.framing === "wide" ? 1.45 : s.framing === "close" ? 0.62 : 1.0;
  const minPeople = cast.length && !thing ? 2.4 : 0;   // never a face close-up of the low-poly cast
  const minD = thing && MORE_CAM[thing.kind] ? 0.45 : thing?.kind === "dance" ? 0.75 : 1.7;
  const spec: CamSpec = { move: s.cam ?? "dolly_in", at, dist: Math.max(minD, minPeople, dist * k), height, az,
    side: (s.from / 30) % 2 > 1 ? -1 : 1, fov: thing?.kind === "dance" ? 34 : 38 };
  if (s.cam === "low") spec.height = -0.5;
  const c = camAt(spec, t / D, vt, s.from);
  if (cast.length) {
    const p = cast[0].A.group.position;
    c.focus = c.pos.distanceTo(new THREE.Vector3(p.x, 1.4, p.z));
  }
  const T = thing ? THINGS[thing.kind] : null;
  const reveal = thing?.reveal != null ? (thing.reveal - s.from) / 30 : 0;
  return (
    <>
      <Exposure v={set.exposure} />
      <Bg color={set.bg} fog={set.fog} sky={!!set.sky} />
      <Hdri tex={L.hdr[set.hdr] ?? null} intensity={set.env} background={!!set.sky} bgIntensity={set.bgIntensity ?? 0.9} blur={set.bgBlur ?? 0.02} />
      <hemisphereLight args={["#ffffff", "#40362c", 0.15]} />
      <Key dir={set.key.dir} target={[c.look.x, 0.8, c.look.z]} intensity={set.key.int} color={set.key.color} span={Math.max(4, c.focus * 1.4)} />
      {(set.practicals ?? []).map((p, i) => <pointLight key={i} position={p.pos} color={p.color} intensity={p.int} distance={p.dist} decay={2} />)}
      <primitive object={set.group} />
      <CastView cast={cast} />
      <CastView cast={crowd} />
      {T ? <T L={L} t={t} D={D} mode={thing?.mode ?? ""} at={tAt} accent={accent} vt={vt} reveal={reveal} text={thing?.text ?? ""} /> : null}
      <CamRig c={c} />
      <Cine frame={f} o={{ focus: c.focus, aperture: set.dof ? 0.0022 / set.dof : 0.0022, warm: set.warm ?? 1, ao, level: post }} />
 
      <Advance />
    </>
  );
};

const P3DShot: React.FC<{ A: Assets | null; s: E3Shot; f: number; post: number }> = ({ A, s, f, post }) => {
  const S = SCENES[s.scene ?? "cafe"];
  const t = (f - s.from) / 30;
  const D = (s.to - s.from) / 30;
  const u = clamp01((f - s.from) / Math.max(1, s.to - s.from - 1));
  return A && S ? (
    <>
      <Exposure v={1.0} />
      <S A={A} t={t} D={D} cam={s.p3cam ?? ""} u={u} />
      <Cine frame={f} o={{ focus: 3.0, aperture: 0.0016, warm: 1.2, ao: false, level: post }} />
 
      <Advance />
    </>
  ) : null;
};

const RocketCanvas: React.FC<{ Shot: React.FC<{ f: number; len: number; tex: Tex }>; f: number; s: E3Shot }> = ({ Shot, f, s }) => {
  const tex: Tex = {
    earth: useTex("launch3d/earth_day.jpg"), clouds: useTex("launch3d/earth_clouds.jpg"),
    moon: useTex("launch3d/moon_color.jpg"), moonH: useTex("launch3d/moon_height.jpg"),
    patchC: useTex("launch3d/moon_patch_color.jpg"), patchH: useTex("launch3d/moon_patch_height.jpg"),
  };
  return (
    <ThreeCanvas width={W} height={H} flat shadows="percentage" gl={{ antialias: true, preserveDrawingBuffer: true }}
      camera={{ fov: 45, near: 0.3, far: 20000, position: [0, 0, 10] }}>
      <Shot f={f - s.from} len={s.to - s.from} tex={tex} />
      <Post frame={f} bloom={0.5} />
    </ThreeCanvas>
  );
};

const Hook: React.FC<{ h: { text: string; from: number; to: number }; f: number; accent: string }> = ({ h, f, accent }) => {
  if (f < h.from || f >= h.to) return null;
  const size = 86;
  const words = h.text.toUpperCase().split(" ");
  const lines: string[] = [];
  let cur = "";
  for (const w of words) {
    const n = cur ? `${cur} ${w}` : w;
    if (textW(n, size) > W - 200 && cur) { lines.push(cur); cur = w; } else cur = n;
  }
  if (cur) lines.push(cur);
  const a = easeOutBack(prog(f, h.from, 9));
  const out = clamp01((h.to - f) / 6);
  const bw = Math.max(...lines.map((l) => textW(l, size))) + 90;
  const bh = lines.length * 104 + 50;
  const x = W / 2 - bw / 2, y = 250;
  return (
    <g opacity={out} transform={`translate(${W / 2} ${y + bh / 2}) scale(${0.85 + 0.15 * a}) translate(${-W / 2} ${-(y + bh / 2)})`}>
      <rect x={x} y={y} width={bw} height={bh} rx={30} fill={rgba(C.ink, 0.86)} stroke={accent} strokeWidth={6} />
      {lines.map((l, i) => (
        <text key={i} x={W / 2} y={y + 25 + 84 + i * 104} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={size}
          fill={i === lines.length - 1 ? accent : "#fff"}>{l}</text>
      ))}
    </g>
  );
};

export const Explain3D: React.FC<Explain3DProps> = (p) => {
  useKitFont();
  const f = useCurrentFrame();
  const p3 = useAssets();
  const L = useLib(p3, p.needs);
  const idx = Math.max(0, p.shots.findIndex((s) => f >= s.from && f < s.to));
  const s = p.shots[idx] ?? p.shots[p.shots.length - 1];
  const RocketShot = s.kind === "rocket" ? SHOTS[s.rocket ?? "orbit"] : null;
  const endOn = p.endcard && f >= p.endcard.from;
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      {s.kind === "rocket" && RocketShot ? (
        <RocketCanvas key={`r${idx}`} Shot={RocketShot} f={f} s={s} />
      ) : (
        <ThreeCanvas key={`s${idx}`} width={W} height={H} shadows="soft" dpr={1} gl={{ antialias: true, preserveDrawingBuffer: true }}
          camera={{ fov: 38, near: 0.05, far: 900, position: [0, 1.5, 5] }}>
          {p.debug === "cube" ? <Cube /> : s.kind === "p3d" ? <P3DShot A={p3} s={s} f={f} post={p.post ?? 2} /> : L ? <StageShot L={L} s={s} f={f} words={p.words} accent={p.accent} ao={p.ao !== false} post={p.post ?? 2} /> : null}
          {p.debug ? <Probe tag={`${p.debug} f${f} ${s.kind} L=${!!L} p3=${!!p3}`} /> : null}
        </ThreeCanvas>
      )}
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
        <defs>
          <linearGradient id="e3top" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#000" stopOpacity={0.4} /><stop offset="1" stopColor="#000" stopOpacity={0} />
          </linearGradient>
          <linearGradient id="e3bot" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#000" stopOpacity={0} /><stop offset="1" stopColor="#000" stopOpacity={0.55} />
          </linearGradient>
        </defs>
        <rect x={0} y={0} width={W} height={420} fill="url(#e3top)" />
        <rect x={0} y={1150} width={W} height={770} fill="url(#e3bot)" />
        <Vignette strength={0.18} />
        {p.hook && !endOn ? <Hook h={p.hook} f={f} accent={p.accent} /> : null}
        {!endOn ? p.callouts.map((c, i) => <CalloutView key={i} c={c} f={f} accent={p.accent} />) : null}
        {!endOn ? <Captions events={p.captions} frame={f} y={p.cap.y} size={p.cap.size} /> : null}
        {p.endcard ? <EndCard e={p.endcard} f={f} fillOf={(c) => (c === "accent" ? p.accent : c === "muted" ? C.muted : C.text)} /> : null}
      </svg>
    </AbsoluteFill>
  );
};
