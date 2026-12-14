// Explain3D.tsx: 3D explain Shorts. Each beat of a checked script is one or two shots from the Explain3D library
// (sets + objects that ACT, lab/explain3d/plan.py) or the Launch3D NASA rocket shots. No human characters (round 4).
// Cinematic look: image-based light, one soft key, AO, depth of field, filmic tone map, grain. On top: the question hook
// title in the first seconds, small callouts on the spoken word, 2-3 word burned captions and the channel end card.
// The 3D picture is drawn at `rs` (2/3 = 720x1280) and scaled up; type, captions and the end card stay at 1080x1920.
import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { C, FONT, W, H, clamp01, easeOutBack, prog, rgba, textW } from "./kit/core";
import { CapEvent, useKitFont } from "./kit/text";
import { Vignette } from "./kit/world";
import { EndCard, EndCardProps } from "./kit/endcard";
import { Callout, CalloutView, Captions } from "./Broll";
import { SHOTS, Tex } from "./launch3d/shots";
import { Post } from "./launch3d/look";
import { CamOut, CamRig, CamSpec, Cine, Hdri, Key, V3, camAt } from "./explain3d/look";
import { MORE_CAM, MORE_SETS, MORE_THINGS } from "./explain3d/more";
import { Dance, Flight, MeadowSky, danceCam, flightCam, meadow } from "./explain3d/nature";
import { Trap, cutaway, trapCam } from "./explain3d/machine";
import { Water, waterCam, waterSet } from "./explain3d/water";
import { Noria, noriaCam, noriaRiver } from "./explain3d/noria";
import { Asbad, asbadCam, asbadHill } from "./explain3d/asbad";
import { Pen, penCam, penDesk } from "./explain3d/pen";
import { Clock, clockCam, clockWall } from "./explain3d/clock";
import { Giants, Saturn, deepSpace, giantsCam, saturnCam } from "./explain3d/worlds";
import { Depth, Gold, depthCam, goldCam, oceanCut, vault } from "./explain3d/amounts";
import { Firefly, Web, fireflyCam, gardenGap, nightWood, webCam } from "./explain3d/critters";
import { Qanat, qanatCam, qanatHill } from "./explain3d/qanat";
import { Lib, Needs, SETS, SetDef, ThingP, useLib } from "./explain3d/lib";

type Thing = { kind: string; mode?: string; text?: string };
export type E3Shot = {
  from: number; to: number; kind: "stage" | "rocket";
  set?: string; cam?: string; framing?: string; thing?: Thing; rocket?: string; flash?: number; cue?: number;
};
export type Explain3DProps = {
  frames: number; seed: string; accent: string; shots: E3Shot[]; captions: CapEvent[]; callouts: Callout[];
  hook?: { text: string; from: number; to: number }; endcard?: EndCardProps; cap: { y: number; size: number };
  needs: Needs; rs?: number;
};

const THINGS: Record<string, React.FC<ThingP>> = { dance: Dance, flight: Flight, trap: Trap, water: Water, noria: Noria, asbad: Asbad,
  pen: Pen, clock: Clock, saturn: Saturn, giants: Giants, depth: Depth, gold: Gold, firefly: Firefly, web: Web, qanat: Qanat, ...MORE_THINGS };
const ALL_SETS: Record<string, (L: Lib, mode: string) => SetDef> = { ...SETS, ...MORE_SETS, meadow, cutaway, waterworld: waterSet, noriaRiver, asbadHill,
  penDesk, clockWall, deepSpace, oceanCut, vault, nightWood, gardenGap, qanatHill };
// objects that direct their own camera (the picture is the explanation); every other object uses the planner's move
const THING_CAMFN: Record<string, (t: number, D: number, mode: string, seed: number) => CamOut> = {
  dance: danceCam, flight: flightCam, trap: trapCam, water: waterCam, noria: noriaCam, asbad: asbadCam,
  pen: penCam, clock: clockCam, saturn: saturnCam, giants: giantsCam, depth: depthCam, gold: goldCam, firefly: fireflyCam, web: webCam, qanat: qanatCam,
};

const Exposure: React.FC<{ v: number; tone: "agx" | "neutral" }> = ({ v, tone }) => {
  const gl = useThree((s) => s.gl);
  gl.toneMapping = tone === "neutral" ? THREE.NeutralToneMapping : THREE.AgXToneMapping;
  gl.toneMappingExposure = v;
  gl.localClippingEnabled = true;
  return null;
};
const Bg: React.FC<{ color: string; fog?: [string, number, number]; sky: boolean }> = ({ color, fog, sky }) => {
  const scene = useThree((s) => s.scene);
  if (!sky) scene.background = new THREE.Color(color);
  scene.fog = fog ? new THREE.Fog(fog[0], fog[1], fog[2]) : null;
  return null;
};

const StageShot: React.FC<{ L: Lib; s: E3Shot; f: number; accent: string }> = ({ L, s, f, accent }) => {
  const thing = s.thing;
  const mode = thing?.mode ?? "";
  const set = useMemo(() => (ALL_SETS[s.set ?? "studio"] ?? ALL_SETS.studio)(L, mode), [L, s.set, mode]);
  const t = (f - s.from) / 30;
  const D = Math.max(0.5, (s.to - s.from) / 30);
  const vt = f / 30;
  const at: V3 = set.slots.thing;
  const fn = thing ? THING_CAMFN[thing.kind] : undefined;
  let c: CamOut;
  if (fn) c = fn(t, D, mode, s.from);
  else {
    const tc = thing ? MORE_CAM[thing.kind] : undefined;
    const subj: V3 = tc ? [at[0] + tc.off[0], at[1] + tc.off[1], at[2] + tc.off[2]] : set.subject;
    const k = s.framing === "wide" ? 1.3 : s.framing === "close" ? 0.8 : 1.0;
    const spec: CamSpec = { move: s.cam ?? "dolly_in", at: subj, dist: Math.max(0.45, (tc?.dist ?? set.cam.dist) * k * 1.25), height: tc?.height ?? set.cam.height,
      az: set.cam.az, side: (s.from / 30) % 2 > 1 ? -1 : 1, fov: 38 };
    c = camAt(spec, t / D, vt, s.from);
  }
  const T = thing ? THINGS[thing.kind] : null;
  const noria = s.set === "noriaRiver", asbad = s.set === "asbadHill";
  const outdoor = s.set === "meadow" || noria || asbad;
  const span: Record<string, number> = { penDesk: Math.max(6, c.focus * 0.7), clockWall: 7, oceanCut: 14, vault: 8, nightWood: 10, gardenGap: 6, qanatHill: 14, deepSpace: 8 };
  return (
    <>
      <Exposure v={set.exposure} tone={set.tone ?? "agx"} />
      <Bg color={set.bg} fog={set.fog} sky={!!set.sky} />
      <Hdri tex={L.hdr[set.hdr] ?? null} intensity={set.env} background={!!set.sky} bgIntensity={set.bgIntensity ?? 0.9} blur={set.bgBlur ?? 0.02} />
      <hemisphereLight args={["#ffffff", "#40362c", 0.15]} />
      <Key dir={set.key.dir} target={[c.look.x, outdoor ? 1.8 : c.look.y, outdoor ? 0 : c.look.z]} intensity={set.key.int} color={set.key.color}
        span={outdoor ? 8 : s.set === "waterworld" ? 2.2 : span[s.set ?? ""] ??  Math.max(0.8, c.focus * 0.85)} />
      {(set.practicals ?? []).map((p, i) => <pointLight key={i} position={p.pos} color={p.color} intensity={p.int} distance={p.dist} decay={2} />)}
      <primitive object={set.group} />
      {outdoor ? <MeadowSky cam={c.pos} set={set} vt={vt} /> : null}
      {T ? <T L={L} t={t} D={D} mode={mode} at={at} accent={accent} vt={vt} reveal={0} text={thing?.text ?? ""} /> : null}
      <CamRig c={c} />
      <Cine frame={f} o={{ focus: c.focus, blur: (set.blur ?? 1) * (set.dof ? 1 / set.dof : 1), warm: set.warm ?? 1, ao: set.ao, sat: set.sat, con: set.con,
        aoRadius: s.set === "comb" ? 0.05 : s.set === "tabletop" ? 0.1 : 0.3 }} />
    </>
  );
};

// bloom per rocket shot: strong on engine fire, gentle in space so the Moon and Earth stay crisp
const BLOOM: Record<string, number> = { ignition: 0.22, tower: 0.4, ascent: 0.6, staging: 0.7, staging2: 0.5, orbit: 0.45, translunar: 0.35, lunarorbit: 0.3,
  lunarcircles: 0.35, earthrise: 0.35, splashdown: 0.45 };

/** A camera shutter: white flash and the photo's frame closing around the picture, on the spoken word. */
const Shutter: React.FC<{ f: number; at: number; to: number }> = ({ f, at, to }) => {
  if (f < at || f >= to) return null;
  const k = f - at, fl = Math.max(0, 1 - k / 7), e = easeOutBack(clamp01(k / 10));
  const m = 60 + (1 - e) * 200, y0 = 330 + (1 - e) * 160, y1 = 1250 - (1 - e) * 160;
  const L = 90, c = (x: number, y: number, sx: number, sy: number) => `M${x + sx * L} ${y} L${x} ${y} L${x} ${y + sy * L}`;
  return (
    <g>
      <path d={[c(m, y0, 1, 1), c(W - m, y0, -1, 1), c(m, y1, 1, -1), c(W - m, y1, -1, -1)].join(" ")} fill="none" stroke="#fff" strokeWidth={9} strokeLinecap="round" opacity={0.95} />
      <rect x={0} y={0} width={W} height={H} fill="#fff" opacity={0.85 * fl * fl} />
    </g>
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

const rocketTex = (L: Lib): Tex => ({
  earth: L.img["raw:launch3d/earth_day.jpg"] ?? null, clouds: L.img["raw:launch3d/earth_clouds.jpg"] ?? null,
  moon: L.img["raw:launch3d/moon_color.jpg"] ?? null, moonH: L.img["raw:launch3d/moon_height.jpg"] ?? null,
  patchC: L.img["raw:launch3d/moon_patch_color.jpg"] ?? null, patchH: L.img["raw:launch3d/moon_patch_height.jpg"] ?? null,
});

export const Explain3D: React.FC<Explain3DProps> = (p) => {
  useKitFont();
  const f = useCurrentFrame();
  const L = useLib(p.needs);
  const idx = Math.max(0, p.shots.findIndex((s) => f >= s.from && f < s.to));
  const s = p.shots[idx] ?? p.shots[p.shots.length - 1];
  const RocketShot = s.kind === "rocket" ? SHOTS[s.rocket ?? "orbit"] : null;
  const rs = p.rs ?? 2 / 3;
  const endOn = p.endcard && f >= p.endcard.from;
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      {/* a canvas mounts only when every asset is loaded, so the first paint of a shot is already complete */}
      {!L ? null : s.kind === "rocket" && RocketShot ? (
        <ThreeCanvas key={`r${idx}`} width={W} height={H} flat shadows="percentage" dpr={rs} gl={{ antialias: false, preserveDrawingBuffer: true }}
          camera={{ fov: 45, near: 0.3, far: 20000, position: [0, 0, 10] }}>
          <RocketShot f={f - s.from} len={s.to - s.from} tex={rocketTex(L)} cue={s.cue === undefined ? undefined : s.cue - s.from} />
          <Post frame={f} bloom={BLOOM[s.rocket ?? ""] ?? 0.5} />
        </ThreeCanvas>
      ) : (
        <ThreeCanvas key={`s${idx}`} width={W} height={H} shadows="soft" dpr={rs} gl={{ antialias: false, preserveDrawingBuffer: true }}
          camera={{ fov: 38, near: 0.05, far: 900, position: [0, 1.5, 5] }}>
          <StageShot L={L} s={s} f={f} accent={p.accent} />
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
        {s.flash != null && !endOn ? <Shutter f={f} at={s.flash} to={s.to} /> : null}
        {p.hook && !endOn ? <Hook h={p.hook} f={f} accent={p.accent} /> : null}
        {!endOn ? p.callouts.map((c, i) => <CalloutView key={i} c={c} f={f} accent={p.accent} />) : null}
        {!endOn ? <Captions events={p.captions} frame={f} y={p.cap.y} size={p.cap.size} /> : null}
        {p.endcard ? <EndCard e={p.endcard} f={f} fillOf={(c) => (c === "accent" ? p.accent : c === "muted" ? C.muted : C.text)} /> : null}
      </svg>
    </AbsoluteFill>
  );
};
