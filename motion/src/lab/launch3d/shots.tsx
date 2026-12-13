// launch3d/shots.tsx: the reusable shot library. Each shot is a pure function of (local frame, length):
// the vehicle really moves (translation, rotation, staging), particles are simulated analytically from their birth
// times, and the camera moves inside every shot. Hard cuts happen between shots (Launch3D.tsx).
//
//   ignition   close-up of the five F-1 engines lighting in sequence, smoke boiling out of the launcher, ice falling
//   tower      swing-arm level as the Saturn V climbs past, camera tilting up with it
//   ascent     long lens from the ground, exhaust trail and haze, the rocket pitching over and shrinking
//   staging    upper atmosphere: F-1 cutoff, retro-rockets, S-IC falls away, ullage motors, five J-2s light
//   orbit      S-IVB + spacecraft over the Earth's terminator; the J-2 relights (translunar injection)
//   translunar the command/service module coasting towards a growing crescent Moon
//   lunarorbit the CSM skimming the Moon at ~110 km, low sun
//   earthrise  long lens over the lunar limb while the Earth rises
//   splashdown command module under three main parachutes into a dawn Pacific, splash and beacon
import React, { useMemo } from "react";
import * as THREE from "three";
import { useThree } from "@react-three/fiber";
import { Billboards, Ocean, Part, Plume, SkyDome, SpaceBackdrop, bodyRot } from "./fx";
import { Canopy, CMOnly, CSM, F1, J2_II, J2_IVB, R1, S, SIC, SII, Upper, Y, shadowRef } from "./Saturn";
import { Env, ShadowSun } from "./look";
import { Truss, armBeams, towerBeams } from "./Truss";
import {
  V3, add, canvasTex, clamp, craterTex, easeIn, easeInOut, easeOut, glowTex, groundTex, h1, mixn, n1, norm, puffTex, sat, scl, shake, smooth, vlerp,
} from "./util";

export type Tex = { earth: THREE.Texture | null; clouds: THREE.Texture | null; moon: THREE.Texture | null; moonH: THREE.Texture | null;
  patchC: THREE.Texture | null; patchH: THREE.Texture | null };
export type SP = { f: number; len: number; tex: Tex; cue?: number };   // cue: the frame (in this shot) its key word is said
type Cam = { pos: V3; look: V3; fov: number; roll?: number; near?: number; far?: number };

const Rig: React.FC<{ c: Cam }> = ({ c }) => {
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  const scene = useThree((s) => s.scene);
  scene.fog = null;
  camera.up.set(0, 1, 0);
  camera.position.set(...c.pos);
  camera.lookAt(...c.look);
  if (c.roll) camera.rotateZ(c.roll);
  camera.fov = c.fov;
  camera.near = c.near ?? 0.3;
  camera.far = c.far ?? 20000;
  camera.aspect = 1080 / 1920;
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld(true);
  return null;
};

const Fog: React.FC<{ color: V3; near: number; far: number }> = ({ color, near, far }) => {
  const scene = useThree((s) => s.scene);
  scene.fog = new THREE.Fog(new THREE.Color(...color), near, far);
  return null;
};

const gen = (n: number, fn: (i: number) => Part | null): Part[] => {
  const out: Part[] = [];
  for (let i = 0; i < n; i++) {
    const p = fn(i);
    if (p && p.a > 0.003 && p.s > 0) out.push(p);
  }
  return out;
};
const TAU = Math.PI * 2;

/** Body frame for the Moon: world +y points at (lon, lat); looking along world -z is looking east along the equator. */
const moonFrame = (lonDeg: number, latDeg = 0): THREE.Matrix3 => {
  const lo = (lonDeg * Math.PI) / 180, la = (latDeg * Math.PI) / 180;
  const Yb = new THREE.Vector3(-Math.cos(la) * Math.cos(lo), Math.sin(la), Math.cos(la) * Math.sin(lo));
  const Zb = new THREE.Vector3(-Math.sin(lo), 0, -Math.cos(lo));
  const Xb = new THREE.Vector3().crossVectors(Yb, Zb);
  return new THREE.Matrix3().set(Xb.x, Yb.x, Zb.x, Xb.y, Yb.y, Zb.y, Xb.z, Yb.z, Zb.z);
};
/** High-resolution LRO patch (lon 30-90 E, lat 22 S-22 N): Mare Fecunditatis / Langrenus, near Apollo 8's ground track. */
const PATCH_RECT: [number, number, number, number] = [(30 + 180) / 360, (-22 + 90) / 180, (90 + 180) / 360, (22 + 90) / 180];
const patchOf = (tex: Tex, bump: number) => ({ c: tex.patchC, h: tex.patchH, rect: PATCH_RECT, bump, px: [1 / 960, 1 / 704] as [number, number] });
const ENV_DAY = { top: [0.35, 0.55, 0.95] as V3, hor: [0.9, 0.92, 0.95] as V3, bottom: [0.35, 0.33, 0.28] as V3 };
const SUN_FL: V3 = norm([-0.45, 0.42, 0.8]);    // Florida morning sun (launch 07:51 local), from the camera side
const toV = (a: V3) => new THREE.Vector3(...a);

/** Rocket-local point -> world, for a rocket at `pos` rotated `rz` about z (pitch-over) and scaled S. */
const rocketPt = (pos: V3, rz: number, p: V3): V3 => {
  const x = p[0] * S, y = p[1] * S, z = p[2] * S;
  const c = Math.cos(rz), s = Math.sin(rz);
  return [pos[0] + c * x - s * y, pos[1] + s * x + c * y, pos[2] + z];
};

const flameCore: V3 = [1.0, 0.9, 0.62];
const flameTail: V3 = [1.0, 0.42, 0.1];
const j2Core: V3 = [0.75, 0.82, 1.0];
const j2Tail: V3 = [0.3, 0.38, 0.95];

// ================================================================== the launch site (Kennedy Space Center, Pad 39A)
/** Ground of the Cape around the pad: concrete apron, crawlerway, service roads, scrub, lagoons and a beach line. */
const capeTex = () => canvasTex("cape", 2048, 2048, (g, w) => {
  const k = w / 2048;                                            // 1 px = 1.5 m: the picture covers 3 km, pad in the middle
  g.scale(k, k);
  g.fillStyle = "rgb(88,104,62)"; g.fillRect(0, 0, 2048, 2048);
  for (let i = 0; i < 5200; i++) {
    const x = h1(i, 1) * 2048, y = h1(i, 2) * 2048, r = 4 + 26 * h1(i, 3) ** 2;
    g.fillStyle = ["rgba(58,78,42,0.45)", "rgba(124,126,80,0.35)", "rgba(70,92,50,0.5)", "rgba(168,158,116,0.22)"][i % 4];
    g.beginPath(); g.ellipse(x, y, r * 1.5, r, h1(i, 4) * 3, 0, 7); g.fill();
  }
  const water = (x: number, y: number, rx: number, ry: number, a: number) => {
    g.fillStyle = "rgb(178,168,128)"; g.beginPath(); g.ellipse(x, y, rx + 7, ry + 7, a, 0, 7); g.fill();
    g.fillStyle = "rgb(70,108,128)"; g.beginPath(); g.ellipse(x, y, rx, ry, a, 0, 7); g.fill();
  };
  water(520, 640, 210, 90, 0.3); water(1560, 560, 260, 80, -0.2); water(1500, 1480, 190, 120, 0.5); water(380, 1500, 240, 100, -0.4); water(760, 300, 180, 50, 0.1); water(1240, 250, 150, 44, 0);
  g.strokeStyle = "rgb(176,164,132)"; g.lineWidth = 34; g.beginPath(); g.moveTo(1024, 1024); g.lineTo(1024, 2048); g.stroke();       // crawlerway
  g.strokeStyle = "rgb(120,136,84)"; g.lineWidth = 9; g.stroke();
  g.strokeStyle = "rgb(120,120,118)"; g.lineWidth = 8;
  g.beginPath(); g.moveTo(0, 980); g.lineTo(2048, 1060); g.stroke();
  g.beginPath(); g.ellipse(1024, 1024, 190, 160, 0, 0, 7); g.stroke();
  g.fillStyle = "rgb(158,154,146)"; g.beginPath(); g.ellipse(1024, 1024, 118, 100, 0, 0, 7); g.fill();                             // concrete apron
  g.fillStyle = "rgb(186,181,170)"; g.fillRect(964, 964, 120, 120);
  g.strokeStyle = "rgba(90,88,84,0.6)"; g.lineWidth = 1.5;
  for (let i = -4; i <= 4; i++) { g.beginPath(); g.moveTo(1024 + i * 24, 924); g.lineTo(1024 + i * 24, 1124); g.moveTo(906, 1024 + i * 24); g.lineTo(1142, 1024 + i * 24); g.stroke(); }
}, { srgb: true });
const Cape: React.FC<{ y: number; hor: V3 }> = ({ y, hor }) => (
  <group position={[0, y, 0]}>
    <mesh position={[0, -0.4, 0]} rotation={[-Math.PI / 2, 0, 0]}><planeGeometry args={[60000, 60000]} /><meshStandardMaterial color={new THREE.Color(hor[0] * 0.42, hor[1] * 0.5, hor[2] * 0.58)} roughness={0.6} /></mesh>
    <mesh rotation={[-Math.PI / 2, 0, 0]}><planeGeometry args={[3072, 3072]} /><meshStandardMaterial map={capeTex()} roughness={1} /></mesh>
  </group>
);
/** The launch umbilical tower: red lattice column with floors, beside the rocket. */
const TOWER_X = -23.5;
const Tower: React.FC<{ y0: number }> = ({ y0 }) => {
  const col = useMemo(() => towerBeams(0, 0, 5.6, 118, 8.4, 0.62), []);
  const inner = useMemo(() => towerBeams(0, 0, 2.2, 118, 8.4, 0.4), []);
  return (
    <group position={[TOWER_X, y0, 0]}>
      <Truss beams={col} color="#C23A1C" />
      <Truss beams={inner} color="#8F2A16" />
      {Array.from({ length: 14 }, (_, i) => <mesh key={i} position={[0, 8.4 * (i + 1), 0]}><boxGeometry args={[11.6, 0.45, 11.6]} /><meshStandardMaterial color="#9C341C" roughness={0.8} /></mesh>)}
      <mesh position={[0, 121, 0]}><boxGeometry args={[7, 5, 7]} /><meshStandardMaterial color="#B63A1E" roughness={0.8} /></mesh>
      <Truss beams={armBeams(19, 2.4, 2.6, 0.35)} color="#8F2A16" position={[-9, 124, 0]} />
    </group>
  );
};
const Arm: React.FC<{ y: number; swing: number; len?: number }> = ({ y, swing, len = 13 }) => {
  const b = useMemo(() => armBeams(len, 2.6, 2.6, 0.34), [len]);
  return <Truss beams={b} color="#C23A1C" position={[TOWER_X + 5.6, y, 0]} rotationY={swing} />;
};

// ================================================================== A. ignition
/** The whole vehicle on its pad: five engines light, fire bursts out under the launcher and white steam boils out to
 *  both sides while the rocket is still held down; the camera creeps in and tilts up. */
export const ShotIgnition: React.FC<SP> = ({ f, len }) => {
  const t = f / 30, u = f / len;
  const t0 = 0.12;
  const pw = smooth(t0, t0 + 0.4, t);
  const sh = shake(t, 0.05 + 0.25 * pw, 3);
  const GY = -19;                                                // ground level under the launcher platform
  const e = easeInOut(u);
  const cam: Cam = { pos: [34 - 8 * e + sh[0], -12 + 4 * e + sh[1], 118 - 14 * e], look: [-3, 25 + 9 * e + sh[1] * 0.5, 0], fov: 58, roll: sh[2], far: 40000 };
  const puff = puffTex(), glow = glowTex();
  const fire = gen(150, (i) => {                                  // flame jets leaving the trench on both sides
    const side = i % 2 ? 1 : -1, per = 0.62, ph = (t / per + h1(i, 2)) % 1, age = ph * per;
    const a = (h1(i, 3) - 0.5);
    return { p: [side * (4 + age * 62), GY + 4 + a * 5 - age * 2 + 9 * ph * ph, (h1(i, 5) - 0.5) * 12 + 3], s: 3.2 + ph * 8, c: [1, 0.72 - 0.34 * ph, 0.3 - 0.2 * ph], a: pw * 0.5 * (1 - ph) ** 1.6, r: h1(i, 4) * 6 };
  });
  const core = gen(50, (i) => {                                   // fire straight under the engines
    const per = 0.3, ph = (t / per + h1(i, 12)) % 1;
    return { p: [(h1(i, 13) - 0.5) * 9, -6 - ph * 11, (h1(i, 14) - 0.5) * 9 + 2], s: 2.6 + ph * 3.4, c: [1, 0.86 - 0.3 * ph, 0.5 - 0.3 * ph], a: pw * 0.55 * (1 - ph * 0.6) };
  });
  const steam = gen(420, (i) => {
    const b = t0 + 0.1 + (i / 420) * 3.2, age = t - b;
    if (age < 0) return null;
    const side = i % 2 ? 1 : -1;
    const k = 1 - Math.exp(-0.95 * age);
    const x = side * (9 + (26 + 34 * h1(i, 1)) * k);
    const lit = Math.exp(-age * 3.2) * pw * 0.7 * (1 - 0.6 * k);
    const g = 0.88 + h1(i, 2) * 0.1;
    return { p: [x, GY + 3 + age * (3 + h1(i, 3) * 7) + h1(i, 4) * 5 * k, (h1(i, 5) - 0.5) * 34 * (0.3 + k) + 4], s: 3.4 + age * 6.5 + h1(i, 6) * 3,
      c: [mixn(g, 1.1, lit), mixn(g, 0.74, lit), mixn(g * 1.02, 0.42, lit)], a: 0.88 * smooth(0, 0.14, age), r: h1(i, 7) * 6 + age * 0.3 * (h1(i, 9) - 0.5) };
  });
  const ice = gen(90, (i) => {
    const b = t0 + 0.1 + h1(i, 1) * 2, age = t - b;
    if (age < 0 || age > 2.6) return null;
    const a = h1(i, 2) * TAU, y0 = 12 + h1(i, 3) * 60, r = R1 * S + 0.3 + age * (1 + h1(i, 4) * 2);
    return { p: [Math.cos(a) * r, y0 - 4.9 * age * age - 2 * age, Math.sin(a) * r], s: 0.3 + h1(i, 5) * 0.5, c: [0.95, 0.98, 1], a: 0.9 };
  });
  const hor: V3 = [0.8, 0.86, 0.93];
  const exits = F1.map((p) => [p[0] * S, p[1] * S, p[2] * S] as V3);
  return (
    <>
      <Rig c={cam} />
      <Fog color={[0.6, 0.71, 0.84]} near={400} far={14000} />
      <SkyDome center={cam.pos} top={[0.2, 0.42, 0.8]} hor={hor} low={[0.5, 0.56, 0.55]} sunDir={SUN_FL} radius={15000} />
      <Env {...ENV_DAY} sun={SUN_FL} intensity={0.45} />
      <hemisphereLight args={["#9DB8DA", "#4A3F35", 0.35]} />
      <ShadowSun dir={SUN_FL} target={[0, 30, 0]} intensity={2.5} size={72} />
      <pointLight position={[0, -13, 8]} intensity={3600 * pw} color="#FFA860" decay={2} distance={0} />
      <group ref={shadowRef} position={[0, n1(t * 30, 5) * 0.05 * pw, 0]} scale={S}>
        <SIC />
        <Upper />
        {F1.map((p, k) => <Plume key={k} pos={p} r0={1.8} r1={3.0} len={14} power={pw * 0.9} t={t} core={flameCore} tail={flameTail} dark={0.6} tailFade={0.5} />)}
      </group>
      <Tower y0={-3.5} />
      {[[26, 0.02], [47, 0.03], [70, 0.02], [86, 0]].map(([y, sw], i) => <Arm key={i} y={y} swing={sw + (i === 3 ? 0.6 * easeInOut(u) : 0)} />)}
      {/* the launcher platform with the flame opening, on four legs */}
      <mesh position={[0, -6.5, 14]}><boxGeometry args={[70, 6, 12]} /><meshStandardMaterial color="#8B8F94" roughness={0.8} /></mesh>
      <mesh position={[0, -6.5, -14]}><boxGeometry args={[70, 6, 12]} /><meshStandardMaterial color="#7C8085" roughness={0.8} /></mesh>
      <mesh position={[-22, -6.5, 0]}><boxGeometry args={[26, 6, 17]} /><meshStandardMaterial color="#8B8F94" roughness={0.8} /></mesh>
      <mesh position={[22, -6.5, 0]}><boxGeometry args={[26, 6, 17]} /><meshStandardMaterial color="#8B8F94" roughness={0.8} /></mesh>
      {[[-29, 13], [29, 13], [-29, -13], [29, -13]].map(([x, z], k) => <mesh key={k} position={[x, -14, z]}><boxGeometry args={[5, 11, 5]} /><meshStandardMaterial color="#6B7076" roughness={0.8} /></mesh>)}
      <Cape y={GY} hor={hor} />
      <Billboards parts={[...steam, ...ice]} cap={520} map={puff} cam={cam.pos} order={6} light={SUN_FL} shade={0.55} />
      <Billboards parts={[...fire, ...core, ...exits.map((p, k) => ({ p: [p[0], p[1] - 2, p[2]] as V3, s: 4 + k * 0.1, c: [1, 0.8, 0.5] as V3, a: pw * 0.25 })), { p: [0, GY + 7, 2], s: 17, c: [1, 0.55, 0.22], a: 0.14 * pw }]} cap={220} map={glow} additive order={5} />
    </>
  );
};

// ================================================================== B. clearing the tower
export const ShotTower: React.FC<SP> = ({ f, len }) => {
  const t = f / 30, u = f / len;
  const yb = 42 + 15 * t + 4.5 * t * t;
  const rz = -0.012 * t;
  const sh = shake(t, 0.18, 8);
  const pos: V3 = [0, yb, 0];
  const cam: Cam = { pos: [46 + sh[0], 96 + 22 * easeInOut(u) + sh[1], 86], look: [-4, yb + 34 - 10 * easeInOut(u), 0], fov: 62, roll: sh[2] - 0.02, far: 40000 };
  const puff = puffTex(), glow = glowTex();
  const base = rocketPt(pos, rz, [0, -5.7, 0]);
  const fire = gen(150, (i) => {
    const per = 0.5, ph = (t / per + h1(i, 2)) % 1, age = ph * per;
    const a = h1(i, 3) * TAU, sp = 2 + age * 22;
    return { p: [base[0] + Math.cos(a) * sp * 0.8, base[1] - age * 70, base[2] + Math.sin(a) * sp * 0.8], s: 3 + age * 26,
      c: [1, 0.6 + 0.35 * (1 - ph), 0.25], a: 0.3 * (1 - ph) ** 1.5, r: h1(i, 4) * 6 };
  });
  const ground = gen(260, (i) => {
    const th = h1(i, 1) * TAU, r = 10 + Math.pow(h1(i, 2), 0.7) * 95 + t * 5;
    const y = h1(i, 3) * 34 * (1 - r / 140) + t * 3 + 2;
    const lit = Math.exp(-r / 28) * 0.9;
    const g = 0.72 + h1(i, 5) * 0.16;
    return { p: [Math.cos(th) * r, y, Math.sin(th) * r], s: 10 + h1(i, 4) * 14 + t * 2.5, c: [mixn(g, 1.15, lit * 0.7), mixn(g, 0.8, lit * 0.7), mixn(g * 0.97, 0.55, lit * 0.7)],
      a: 0.9, r: h1(i, 6) * 6 + t * 0.15 * (h1(i, 7) - 0.5) };
  });
  const column = gen(70, (i) => {
    const y = base[1] - 25 - (i / 70) * (base[1] - 10);
    if (y < 5) return null;
    const a = h1(i, 1) * TAU, r = 3 + h1(i, 2) * 8;
    return { p: [Math.cos(a) * r, y, Math.sin(a) * r], s: 10 + (base[1] - y) * 0.18, c: [1.15, 0.78, 0.5], a: 0.35, r: h1(i, 3) * 6 };
  });
  const swing = 0.35 + 0.75 * easeOut(u);
  return (
    <>
      <Rig c={cam} />
      <Fog color={[0.58, 0.7, 0.85]} near={600} far={16000} />
      <SkyDome center={cam.pos} top={[0.22, 0.42, 0.78]} hor={[0.78, 0.85, 0.93]} low={[0.5, 0.58, 0.6]} sunDir={SUN_FL} radius={15000} />
      <Env {...ENV_DAY} sun={SUN_FL} intensity={0.4} />
      <hemisphereLight args={["#A9C3E2", "#5A5245", 0.3]} />
      <ShadowSun dir={SUN_FL} target={[0, yb + 40, 0]} intensity={2.2} size={75} />
      <pointLight position={[base[0], base[1] - 12, base[2]]} intensity={10000} color="#FFB070" decay={2} distance={0} />
      <group ref={shadowRef} position={pos} rotation={[0, 0, rz]} scale={S}>
        <SIC />
        <Upper />
        {F1.map((p, k) => <Plume key={k} pos={p} r0={1.8} r1={5.5} len={58} power={1.1} t={t} core={flameCore} tail={flameTail} dark={0.8} tailFade={0.3} />)}
        <Plume pos={[0, -5.7, 0]} r0={5} r1={16} len={75} power={0.32} t={t * 0.7} core={[1, 0.85, 0.6]} tail={[1, 0.5, 0.2]} tailFade={0.2} seg={32} />
      </group>
      {/* the launch tower, its arms swung clear */}
      <Tower y0={-3.5} />
      {[47, 70, 86, 100].map((y, i) => <Arm key={i} y={y} swing={0.5 + swing * (0.9 + 0.1 * i)} />)}
      <Cape y={-19} hor={[0.78, 0.85, 0.93]} />
      <Billboards parts={[...ground, ...column]} cap={400} map={puff} cam={cam.pos} order={4} light={SUN_FL} shade={1} />
      <Billboards parts={[...fire, { p: add(base, [0, -6, 0]), s: 30, c: [1, 0.8, 0.5], a: 0.7 }]} cap={160} map={glow} additive order={7} />
    </>
  );
};

const groundTexRep = (n: number) => {
  const g = groundTex();
  g.repeat.set(n, n);
  return g;
};

// ================================================================== C. long-lens ascent
const ascentH = (s: number) => 380 + 470 * s + 70 * s * s;
const ascentX = (h: number) => (h * h) / 26000;
export const ShotAscent: React.FC<SP> = ({ f, len }) => {
  const t = f / 30, u = f / len;
  const h = ascentH(t), x = ascentX(h);
  const rz = -Math.atan((2 * h) / 26000);
  const pos: V3 = [x, h, 0];
  const camPos: V3 = [-1400, 28, 3700];
  const sh = shake(t, 0.6, 11);
  const look: V3 = [x - 6, h + 22, 0];
  const cam: Cam = { pos: add(camPos, [sh[0], sh[1], 0]), look, fov: mixn(5.2, 9.0, easeInOut(u)), roll: sh[2] * 0.2, near: 5, far: 40000 };
  const puff = puffTex(), glow = glowTex();
  const base = rocketPt(pos, rz, [0, -5.7, 0]);
  const hor: V3 = [0.78, 0.84, 0.9];
  // trail: fixed altitudes, age = time since the rocket passed that altitude (continuous back to liftoff)
  const ageAt = (hh: number) => {
    if (hh >= ascentH(0)) {
      const s = (-470 + Math.sqrt(470 * 470 + 4 * 70 * (hh - 380))) / (2 * 70);
      return t - s;
    }
    return t + (ascentH(0) - hh) / 260;
  };
  const trail = gen(380, (i) => {
    const hh = (i / 380) * 2100 + h1(i, 1) * 6;
    if (hh > base[1] - 30) return null;
    const age = ageAt(hh);
    const a = h1(i, 2) * TAU, spread = 6 + age * 9;
    const px = ascentX(hh) + Math.cos(a) * spread * h1(i, 3) + age * 3.5;
    const near = Math.exp(-(base[1] - hh) / 90);
    const g = 0.86 + h1(i, 4) * 0.1;
    return { p: [px, hh, Math.sin(a) * spread * h1(i, 3)], s: 16 + age * 10 + h1(i, 5) * 8,
      c: [mixn(g, 1.3, near), mixn(g, 0.95, near), mixn(g * 0.98, 0.7, near)], a: (0.75 - 0.25 * smooth(0, 1800, hh)) * smooth(0, 0.4, age + 0.1), r: h1(i, 6) * 6 };
  });
  const groundCloud = gen(40, (i) => {
    const a = h1(i, 1) * TAU, r = 40 + h1(i, 2) * 260;
    return { p: [Math.cos(a) * r, 25 + h1(i, 3) * 90, Math.sin(a) * r], s: 90 + h1(i, 4) * 120, c: [0.88, 0.88, 0.87], a: 0.8, r: h1(i, 5) * 6 };
  });
  const fire = gen(40, (i) => {
    const per = 0.4, ph = (t / per + h1(i, 2)) % 1;
    const a = h1(i, 3) * TAU, sp = 4 + ph * 18;
    return { p: [base[0] + Math.cos(a) * sp * 0.5 + ph * 4, base[1] - ph * 80, base[2] + Math.sin(a) * sp * 0.5], s: 10 + ph * 30, c: [1, 0.7, 0.35], a: 0.3 * (1 - ph) };
  });
  const haze = (p: Part): Part => {
    const d = Math.hypot(p.p[0] - camPos[0], p.p[1] - camPos[1], p.p[2] - camPos[2]);
    const k = smooth(1500, 9000, d) * 0.45;
    return { ...p, c: [mixn(p.c[0], hor[0], k), mixn(p.c[1], hor[1], k), mixn(p.c[2], hor[2], k)] };
  };
  return (
    <>
      <Rig c={cam} />
      <Fog color={hor} near={2500} far={26000} />
      <SkyDome center={cam.pos} top={[0.16, 0.36, 0.74]} hor={hor} low={[0.55, 0.56, 0.5]} sunDir={SUN_FL} radius={20000} />
      <Env {...ENV_DAY} sun={SUN_FL} intensity={0.4} />
      <hemisphereLight args={["#A9C3E2", "#5A5245", 0.3]} />
      <ShadowSun dir={SUN_FL} target={add(pos, [0, 50, 0])} intensity={2.4} size={70} />
      <group ref={shadowRef} position={pos} rotation={[0, 0, rz]} scale={S}>
        <SIC />
        <Upper />
        <Plume pos={[0, -5.7, 0]} r0={5.5} r1={13} len={95} power={1.3} t={t} core={[1, 0.93, 0.7]} tail={[1, 0.55, 0.2]} tailFade={0.25} seg={32} />
      </group>
      <mesh position={[0, 0, 0]} rotation={[-Math.PI / 2, 0, 0]}><planeGeometry args={[80000, 80000]} /><meshStandardMaterial map={groundTexRep(260)} roughness={1} /></mesh>
      <Billboards parts={[...trail, ...groundCloud].map(haze)} cap={500} map={puff} cam={cam.pos} order={4} light={SUN_FL} shade={0.9} />
      <Billboards parts={[...fire, { p: add(base, [0, -10, 0]), s: 42, c: [1, 0.85, 0.55], a: 0.6 }]} cap={50} map={glow} additive order={7} />
    </>
  );
};

// ================================================================== D. staging in the upper atmosphere
export const ShotStaging: React.FC<SP> = ({ f, len, tex, cue }) => {
  const t = f / 30, u = f / len;
  const pitch = 0.5;                                    // axis tilt from vertical, kept readable in a 9:16 frame
  const ax: V3 = [Math.sin(pitch), Math.cos(pitch), 0];
  const rz = -pitch;
  const tsep = cue !== undefined ? Math.max(0.6, cue / 30) : 0.6, tc = tsep - 0.18, tign = tsep + 0.35;   // the stage lets go on the word
  const f1 = 1 - smooth(tc, tc + 0.12, t);
  const ts = Math.max(0, t - tsep);
  const drop = 0.5 * 14 * ts * ts + 3 * ts;            // S-IC falls back relative to the upper stack
  const tumble = 0.12 * ts * ts;
  const sicPos: V3 = scl(ax, -drop);
  const j2 = smooth(tign, tign + 0.35, t);
  const ull = smooth(tsep - 0.05, tsep + 0.05, t) * (1 - smooth(tign + 0.3, tign + 0.6, t));
  const retro = smooth(tsep, tsep + 0.04, t) * (1 - smooth(tsep + 0.45, tsep + 0.7, t));
  const sepPt = scl(ax, Y.sicTop * S);
  const dist = 125 + 45 * easeInOut(u);
  const sh = shake(t, 0.25 * (f1 + retro), 14);
  const camPos: V3 = add(add(sepPt, [0, 6, dist]), scl(ax, -22 - 34 * u));
  const cam: Cam = { pos: add(camPos, [sh[0], sh[1], 0]), look: add(sepPt, scl(ax, -14 - 18 * u)), fov: 40, roll: 0.05 + sh[2], near: 0.5, far: 20000 };
  const glow = glowTex(), puff = puffTex();
  const sun: V3 = norm([0.55, 0.5, 0.7]);
  const sicBase = rocketPt(sicPos, rz, [0, -5.7, 0]);
  const halo = gen(60, (i) => {          // the F-1 plume balloons in thin air
    const per = 0.5, ph = (t / per + h1(i, 1)) % 1;
    const a = h1(i, 2) * TAU, r = 6 + ph * 40;
    const along = -(4 + ph * 70);
    const p = add(sicBase, add(scl(ax, along), [Math.cos(a) * r * 0.4 * Math.sin(pitch), Math.cos(a) * r * 0.4 * -Math.cos(pitch) * 0 + Math.sin(a) * r * 0.2, Math.sin(a) * r]));
    return { p, s: 8 + ph * 30, c: [1, 0.62 + 0.3 * (1 - ph), 0.3], a: 0.13 * (1 - ph) * f1 };
  });
  const sepPuff = gen(80, (i) => {        // separation debris cloud and retro exhaust smoke
    const b = tsep + h1(i, 1) * 0.5, age = t - b;
    if (age < 0) return null;
    const a = h1(i, 2) * TAU, sp = 6 + h1(i, 3) * 14;
    const p = add(add(sepPt, scl(ax, -drop * 0.5 - 2)), [Math.cos(a) * sp * age * 1.2, Math.sin(a) * sp * age * 0.6, Math.sin(a + 1) * sp * age]);
    return { p, s: 3 + age * 14, c: [0.95, 0.9, 0.85], a: 0.55 * (1 - smooth(0.4, 1.4, age)), r: h1(i, 4) * 6 };
  });
  const earthRot = useMemo(() => bodyRot(2.25, -0.45), []);
  return (
    <>
      <Rig c={cam} />
      <SpaceBackdrop center={cam.pos} sun={sun} exposure={1}
        A={{ c: [0, -(6371 + 67), -40], r: 6371, tex: tex.earth, clouds: tex.clouds, atmo: 1.25, rot: earthRot }} />
      <Env top={[0.0, 0.0, 0.02]} hor={[0.3, 0.5, 0.9]} bottom={[0.15, 0.3, 0.55]} sun={sun} intensity={0.5} />
      <hemisphereLight args={["#1A2440", "#6E8FC0", 0.25]} />
      <ShadowSun dir={sun} target={sepPt} intensity={3.3} size={90} />
      <pointLight position={add(sicBase, scl(ax, -8))} intensity={9000 * f1} color="#FFA060" decay={2} distance={0} />
      <pointLight position={add(sepPt, scl(ax, -4))} intensity={2500 * j2} color="#AFC3FF" decay={2} distance={0} />
      {/* S-IC: cut off, retro-rockets, falls away tumbling */}
      <group ref={shadowRef} position={sicPos} rotation={[0.03 * tumble, 0, rz + tumble]} scale={S}>
        <SIC />
        {F1.map((p, k) => <Plume key={k} pos={p} r0={1.8} r1={9} len={70} power={f1 * 0.85} t={t} core={flameCore} tail={flameTail} dark={0.5} tailFade={0.2} />)}
        {[0, 1, 2, 3].map((k) => {
          const a = Math.PI / 4 + k * Math.PI / 2;
          return (
            <group key={k} position={[Math.cos(a) * (R1 + 0.9), 4.2, Math.sin(a) * (R1 + 0.9)]} rotation={[Math.PI, 0, 0]}>
              <Plume pos={[0, 0, 0]} r0={0.35} r1={1.6} len={9} power={retro * 1.3} t={t} core={[1, 0.85, 0.6]} tail={[1, 0.5, 0.2]} tailFade={0.3} seg={12} />
            </group>
          );
        })}
      </group>
      {/* S-II and up: ullage motors, then five J-2s */}
      <group ref={shadowRef} rotation={[0, 0, rz]} scale={S}>
        <Upper />
        {J2_II.map((p, k) => <Plume key={k} pos={p} r0={0.95} r1={6} len={46} power={j2 * 0.6} t={t} core={j2Core} tail={j2Tail} tailFade={0.15} />)}
        {[0, 1, 2, 3].map((k) => {
          const a = k * Math.PI / 2;
          return <Plume key={`u${k}`} pos={[Math.cos(a) * (R1 + 0.25), Y.sicTop + 3, Math.sin(a) * (R1 + 0.25)]} r0={0.2} r1={1.4} len={14} power={ull * 0.9}
            t={t} core={[1, 0.92, 0.75]} tail={[1, 0.6, 0.3]} tailFade={0.2} seg={10} />;
        })}
      </group>
      <Billboards parts={sepPuff} cap={80} map={puff} cam={cam.pos} order={4} light={sun} shade={1} />
      <Billboards parts={[...halo, { p: sicBase, s: 24, c: [1, 0.8, 0.5], a: 0.55 * f1 }, { p: add(sepPt, scl(ax, -2)), s: 26, c: [1, 0.85, 0.6], a: retro * 0.9 },
        { p: add(sepPt, scl(ax, 1.5)), s: 22, c: [0.7, 0.8, 1], a: j2 * 0.6 }]} cap={70} map={glow} additive order={7} />
    </>
  );
};

// ================================================================== D2. the second stage drops, the third one lights (~187 km up)
export const ShotStaging2: React.FC<SP> = ({ f, len, tex, cue }) => {
  const t = f / 30, u = f / len;
  const tsep = cue !== undefined ? Math.max(0.5, cue / 30) : 0.7, tign = tsep + 0.4;
  const pitch = 0.62, rz = -pitch;
  const ax: V3 = [Math.sin(pitch), Math.cos(pitch), 0];
  const ts = Math.max(0, t - tsep);
  const drop = 0.5 * 9 * ts * ts + 4 * ts;              // the spent stage falls back, slowly enough to watch it go
  const tumble = 0.1 * ts * ts;
  const burn2 = 1 - smooth(tsep - 0.25, tsep - 0.08, t), j2 = smooth(tign, tign + 0.4, t);
  const puffK = smooth(tsep, tsep + 0.05, t) * (1 - smooth(tsep + 0.4, tsep + 0.8, t));
  const sepPt = scl(ax, Y.ivbBase * S);
  const dist = 98 + 16 * easeInOut(u);
  const cam: Cam = { pos: add(add(sepPt, [-6 + 12 * u, 5, dist]), scl(ax, -6 - 8 * u)), look: add(sepPt, scl(ax, -3 - 8 * u)), fov: 40, roll: -0.04, near: 0.5, far: 20000 };
  const sun: V3 = norm([-0.5, 0.45, 0.75]);
  const er = bodyRot(2.05 + t * 0.01, -0.5);
  const puff = gen(50, (i) => {
    const b = tsep + h1(i, 1) * 0.25, age = t - b;
    if (age < 0) return null;
    const a = h1(i, 2) * TAU, sp = 5 + h1(i, 3) * 11;
    return { p: add(add(sepPt, scl(ax, -drop * 0.5)), [Math.cos(a) * sp * age, Math.sin(a) * sp * age * 0.7, Math.sin(a + 1) * sp * age]), s: 2 + age * 8,
      c: [0.95, 0.93, 0.9], a: 0.4 * (1 - smooth(0.3, 1.1, age)), r: h1(i, 4) * 6 };
  });
  return (
    <>
      <Rig c={cam} />
      <SpaceBackdrop center={cam.pos} sun={sun} stars={0.5} starScale={260} exposure={1.2}
        A={{ c: [0, -(6371 + 187), -300], r: 6371, tex: tex.earth, clouds: tex.clouds, atmo: 1.2, rot: er }} />
      <Env top={[0, 0, 0.01]} hor={[0.22, 0.4, 0.75]} bottom={[0.2, 0.35, 0.6]} sun={sun} intensity={0.7} />
      <hemisphereLight args={["#10172A", "#7FA4DC", 0.5]} />
      <ShadowSun dir={sun} target={sepPt} intensity={3.6} size={70} />
      <group ref={shadowRef} position={scl(ax, -drop)} rotation={[0.04 * tumble, 0, rz]} scale={S}>
        {/* turns about its own middle once it is free */}
        <group position={[0, 60, 0]} rotation={[0, 0, tumble]}><group position={[0, -60, 0]}>
          <SII />
          {J2_II.map((p, k) => <Plume key={k} pos={p} r0={0.95} r1={6} len={40} power={burn2 * 0.55} t={t} core={j2Core} tail={j2Tail} tailFade={0.15} />)}
        </group></group>
      </group>
      <group ref={shadowRef} rotation={[0, 0, rz]} scale={S}>
        <Upper sii={false} les={false} />
        <Plume pos={J2_IVB} r0={0.95} r1={5} len={30} power={j2 * 0.6} t={t} core={j2Core} tail={j2Tail} tailFade={0.15} />
      </group>
      <Billboards parts={puff} cap={50} map={puffTex()} cam={cam.pos} order={4} light={sun} shade={1} />
      <Billboards parts={[{ p: sepPt, s: 16, c: [1, 0.9, 0.75], a: puffK * 0.7 }, { p: add(sepPt, scl(ax, -2)), s: 14, c: [0.7, 0.8, 1], a: j2 * 0.45 }]} cap={2} map={glowTex()} additive order={7} />
    </>
  );
};

// ================================================================== E. Earth orbit, translunar injection burn
export const ShotOrbit: React.FC<SP> = ({ f, len, tex }) => {
  const t = f / 30, u = f / len;
  const burn = smooth(0.35, 0.7, t);
  const yaw = -0.55 + 0.4 * easeInOut(u);
  const d = 50 - 9 * u;
  const camPos: V3 = [Math.sin(yaw) * d, 9 + 7 * u, Math.cos(yaw) * d];
  const cam: Cam = { pos: camPos, look: [0, -3, 0], fov: 46, roll: -0.12, near: 0.5, far: 20000 };
  const sun: V3 = norm([-0.45, 0.5, 0.75]);
  const er = bodyRot(1.95 + t * 0.012, -0.5 + t * 0.006);
  return (
    <>
      <Rig c={cam} />
      <SpaceBackdrop center={cam.pos} sun={sun} stars={0.6} starScale={260} exposure={1.35}
        A={{ c: [0, -(6371 + 190), 700], r: 6371, tex: tex.earth, clouds: tex.clouds, atmo: 1.2, rot: er }} />
      <Env top={[0, 0, 0.01]} hor={[0.2, 0.35, 0.6]} bottom={[0.25, 0.4, 0.7]} sun={sun} intensity={1.0} />
      <hemisphereLight args={["#0B0F1A", "#7FA4DC", 0.9]} />
      <ShadowSun dir={sun} target={[0, 0, 0]} intensity={4.2} size={30} />
      {/* S-IVB + IU + SLA + CSM lying nearly horizontal, nose ahead (-z) */}
      <group ref={shadowRef} rotation={[-Math.PI / 2 + 0.22, 0.4, 0]} scale={S}>
        <group position={[0, -92, 0]}>
          <Upper sii={false} les={false} />
          <Plume pos={J2_IVB} r0={0.95} r1={5} len={30} power={burn * 0.55} t={t} core={j2Core} tail={j2Tail} tailFade={0.15} />
        </group>
      </group>
    </>
  );
};

// ================================================================== F. coast to the Moon
export const ShotTranslunar: React.FC<SP> = ({ f, len, tex }) => {
  const t = f / 30, u = f / len;
  const dMoon = 16000 * Math.pow(0.5, easeInOut(u));
  const sun: V3 = norm([0.8, 0.42, 0.5]);
  const camPos: V3 = [13.5 - 2 * u, 6, 23 - 2.5 * u];
  const look: V3 = [-1.5, 0.8, 1.0];
  const cam: Cam = { pos: camPos, look, fov: 46, roll: 0.04, near: 0.3, far: 20000 };
  const dir = norm(add(norm([look[0] - camPos[0], look[1] - camPos[1], look[2] - camPos[2]]), [0.0, 0.2, 0]));
  const moonRot = useMemo(() => bodyRot(Math.PI * 0.95, 0.05), []);
  const det = craterTex();
  return (
    <>
      <Rig c={cam} />
      <SpaceBackdrop center={cam.pos} sun={sun} stars={0.9} starScale={340} exposure={1.3} earthshine={0.35}
        B={{ c: scl(dir, dMoon), r: 1737, tex: tex.moon, hgt: tex.moonH, det, bump: 6, detScale: 40, detAmt: 0.8, rot: moonRot }} />
      <Env top={[0.01, 0.01, 0.02]} hor={[0.04, 0.05, 0.08]} bottom={[0.2, 0.24, 0.32]} sun={sun} intensity={1.3} />
      <hemisphereLight args={["#0A0D14", "#1A1E28", 0.2]} />
      <ShadowSun dir={sun} target={[0, 0, 2]} intensity={3.6} size={12} />
      {/* soft fill from behind the camera (earthlight) so the coasting spacecraft reads against black space */}
      <directionalLight position={[-60, 60, 300]} intensity={0.9} color="#DCE6FF" />
      <group ref={shadowRef} rotation={[-Math.PI / 2, 0, 0.04 * t]}>
        <CSM base={-6} engine />
      </group>
    </>
  );
};

// ================================================================== G. lunar orbit, 10 revolutions at ~110 km
export const ShotLunarOrbit: React.FC<SP> = ({ f, len, tex }) => {
  const t = f / 30, u = f / len;
  const sun: V3 = norm([0.62, 0.45, 0.62]);
  const camPos: V3 = [12 - 2 * u, 5, 27 - 3 * u];
  const cam: Cam = { pos: camPos, look: [-1, -11, -6], fov: 50, roll: 0.06, near: 0.3, far: 20000 };
  const rot = moonFrame(47 + 1.6 * t, -3);
  const det = craterTex();
  return (
    <>
      <Rig c={cam} />
      <SpaceBackdrop center={cam.pos} sun={sun} stars={0.35} starScale={300} exposure={1.45}
        B={{ c: [0, -(1737 + 110), 0], r: 1737, tex: tex.moon, hgt: tex.moonH, det, bump: 14, detScale: 420, detAmt: 1.6, rot, patch: patchOf(tex, 16) }} />
      <Env top={[0.0, 0.0, 0.01]} hor={[0.12, 0.12, 0.12]} bottom={[0.35, 0.34, 0.33]} sun={sun} intensity={1.0} />
      <hemisphereLight args={["#05070C", "#8A8A8C", 0.9]} />
      <ShadowSun dir={sun} target={[0, 0, 2]} intensity={4.2} size={12} />
      <group ref={shadowRef} rotation={[-Math.PI / 2, 0, 0.1 + 0.05 * t]}>
        <CSM base={-6} engine />
      </group>
    </>
  );
};

// ================================================================== G2. the orbits add up
/** The whole Moon: the spacecraft circles it and leaves one glowing ring per revolution, `n` rings by the end (ten for
 *  Apollo 8). Ring spacing and spacecraft size are exaggerated so a viewer can count them. */
export const ShotLunarCircles: React.FC<SP> = ({ f, len, tex }) => {
  const t = f / 30, u = f / len, n = 10;
  const sun: V3 = norm([-0.55, 0.35, 0.8]);
  const e = easeInOut(u);
  const el = 0.42, az = 0.35 - 0.25 * e, d = 36 - 2 * e;
  const cam: Cam = { pos: [Math.sin(az) * Math.cos(el) * d, Math.sin(el) * d, Math.cos(az) * Math.cos(el) * d], look: [0, -0.6, 0], fov: 50, near: 0.3, far: 20000 };
  const R = 4.6;
  const rings = useMemo(() => Array.from({ length: n }, (_, i) => {
    const c = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshBasicMaterial({ color: new THREE.Color().setHSL(0.52 + 0.012 * i, 0.9, 0.62).multiplyScalar(1.5) }));
    c.frustumCulled = false;
    return c;
  }), []);
  const rev = Math.min(n - 0.001, n * Math.pow(sat((t + 0.1) / Math.max(0.5, len / 30 - 0.3)), 1.25));
  const at = (k: number, a: number): V3 => {
    const r = R + 0.75 + 0.26 * k, tilt = 0.16;
    return [Math.cos(a) * r, Math.sin(a) * r * Math.sin(tilt), -Math.sin(a) * r * Math.cos(tilt)];
  };
  rings.forEach((m, k) => {
    const g = sat(rev - k);
    m.visible = g > 0.005;
    if (!m.visible) return;
    const pts = Array.from({ length: Math.max(3, Math.ceil(72 * g)) + 1 }, (_, i) => new THREE.Vector3(...at(k, (i / Math.max(3, Math.ceil(72 * g))) * g * TAU + 0.9)));
    m.geometry.dispose();
    m.geometry = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), Math.max(8, Math.ceil(110 * g)), 0.045, 6);
  });
  const k = Math.floor(rev), a = (rev - k) * TAU + 0.9;
  const p = at(k, a), p2 = at(k, a + 0.05);
  const dir = new THREE.Vector3(p2[0] - p[0], p2[1] - p[1], p2[2] - p[2]).normalize();
  const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
  return (
    <>
      <Rig c={cam} />
      <SpaceBackdrop center={cam.pos} sun={sun} stars={0.8} starScale={300} exposure={1} />
      <Env top={[0.01, 0.01, 0.02]} hor={[0.1, 0.12, 0.16]} bottom={[0.1, 0.1, 0.12]} sun={sun} intensity={1} />
      <directionalLight position={scl(sun, 100)} intensity={3.4} color="#FFF6EA" />
      <hemisphereLight args={["#202838", "#20242C", 0.5]} />
      <MoonBall r={R} tex={tex} />
      {rings.map((m, i) => <primitive key={i} object={m} />)}
      <group position={p} quaternion={q} scale={0.13}><CSM base={-6} engine={false} /></group>
      <Billboards parts={[{ p, s: 1.1, c: [0.7, 0.9, 1], a: 0.5 }]} cap={2} map={glowTex()} additive order={7} />
    </>
  );
};
/** A solid Moon (depth-correct, so orbits pass behind it): the NASA colour map with relief from the height map. */
const MoonBall: React.FC<{ r: number; tex: Tex }> = ({ r, tex }) => {
  const m = useMemo(() => {
    const c = tex.moon?.clone() ?? null;
    if (c) { c.colorSpace = THREE.SRGBColorSpace; c.needsUpdate = true; }
    const ball = new THREE.Mesh(new THREE.SphereGeometry(r, 96, 64), new THREE.MeshStandardMaterial({ map: c, bumpMap: tex.moonH, bumpScale: 6, roughness: 1 }));
    ball.rotation.y = -Math.PI / 2;
    return ball;
  }, [r, tex.moon, tex.moonH]);
  return <primitive object={m} />;
};

// ================================================================== H. Earthrise
export const ShotEarthrise: React.FC<SP> = ({ f, len, tex }) => {
  const t = f / 30, u = f / len;
  const R = 1737, alt = 110;
  const dip = Math.acos(R / (R + alt));            // horizon dip below horizontal
  const deg = Math.PI / 180;
  const camPitch = -dip + 0.75 * deg;
  const yaw = 0.25 * deg * u;
  const elev = -dip + (-0.6 + 2.3 * easeInOut(sat(u * 1.05))) * deg;   // Earth centre above the limb
  const dirE: V3 = [Math.sin(yaw + 0.12 * deg) * Math.cos(elev), Math.sin(elev), -Math.cos(yaw + 0.12 * deg) * Math.cos(elev)];
  const look: V3 = [Math.sin(yaw), Math.tan(camPitch), -Math.cos(yaw)];
  const cam: Cam = { pos: [0, 0, 0], look, fov: mixn(6.6, 6.0, u), roll: 0, near: 0.3, far: 20000 };
  const sun: V3 = norm([0.78, 0.55, -0.08]);
  const moonRot = useMemo(() => moonFrame(42, -2), []);
  const earthRot = useMemo(() => bodyRot(-0.6, -0.35), []);
  const det = craterTex();
  return (
    <>
      <Rig c={cam} />
      <SpaceBackdrop center={[0, 0, 0]} sun={sun} stars={0} exposure={1.0}
        A={{ c: scl(dirE, 384400), r: 6371, tex: tex.earth, clouds: tex.clouds, atmo: 1.0, rot: earthRot }}
        B={{ c: [0, -(R + alt), 0], r: R, tex: tex.moon, hgt: tex.moonH, det, bump: 14, detScale: 110, detAmt: 2.2, rot: moonRot, patch: patchOf(tex, 16) }} />
    </>
  );
};

// ================================================================== I. splashdown
export const ShotSplashdown: React.FC<SP> = ({ f, len }) => {
  const t = f / 30, u = f / len;
  const tHit = Math.min(4.2, len / 30 * 0.7);
  const v = 10.5;
  const y = Math.max(0.6, v * (tHit - t) + 0.6);
  const hitAge = t - tHit;
  const bob = hitAge > 0 ? Math.sin(hitAge * 2.2) * 0.25 : 0;
  const sway = n1(t * 0.8, 4) * 0.05;
  const chuteDrop = hitAge > 0 ? 4 * hitAge * hitAge + 3 * hitAge : 0;
  const glowDir: V3 = norm([0.25, 0.04, -1]);
  const look: V3 = [0, Math.max(4, y * 0.6 + 13 - 8 * sat(hitAge)), 0];
  const cam: Cam = { pos: [62 - 8 * u, 9, 100 - 12 * u], look, fov: 34, roll: -0.02, near: 0.3, far: 9000 };
  const puff = puffTex(), glow = glowTex();
  const spray = gen(170, (i) => {
    if (hitAge < 0) return null;
    const age = hitAge - h1(i, 1) * 0.15;
    if (age < 0 || age > 2.2) return null;
    const a = h1(i, 2) * TAU, vh = 3 + h1(i, 3) * 9, vv = 5 + h1(i, 4) * 13;
    const yy = vv * age - 4.9 * age * age;
    if (yy < -0.5) return null;
    return { p: [Math.cos(a) * (2 + vh * age), Math.max(0, yy), Math.sin(a) * (2 + vh * age)], s: 0.6 + age * 2.2, c: [0.82, 0.86, 0.92], a: 0.85 * (1 - age / 2.2), r: a };
  });
  const chutes = [0, 1, 2].map((k) => {
    const a = k * TAU / 3 + 0.3;
    const off: V3 = [Math.cos(a) * 9.5, 0, Math.sin(a) * 9.5];
    const top: V3 = [off[0] + sway * 30, y + 34 - chuteDrop, off[2]];
    return { a, top, tilt: 0.33 + (hitAge > 0 ? Math.min(1.1, hitAge * 0.6) : 0) };
  });
  const lines = useMemo(() => new THREE.BufferGeometry(), []);
  const pts: number[] = [];
  const apex: V3 = [0, y + 3.7, 0];
  chutes.forEach((c) => {
    for (let k = 0; k < 10; k++) {
      const b = k * TAU / 10;
      const rimLocal = new THREE.Vector3(Math.cos(b) * 12 * Math.sin(1.15), 12 * Math.cos(1.15) - 12, Math.sin(b) * 12 * Math.sin(1.15));
      rimLocal.applyEuler(new THREE.Euler(Math.sin(c.a) * c.tilt, 0, -Math.cos(c.a) * c.tilt));
      pts.push(apex[0], apex[1], apex[2], c.top[0] + rimLocal.x, c.top[1] + rimLocal.y, c.top[2] + rimLocal.z);
    }
  });
  lines.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
  const beacon = hitAge > 0.6 && Math.floor((hitAge - 0.6) * 1.6) % 2 === 0 ? 1 : 0;
  return (
    <>
      <Rig c={cam} />
      <SkyDome center={cam.pos} top={[0.06, 0.1, 0.24]} hor={[0.72, 0.5, 0.5]} low={[0.05, 0.08, 0.14]} sunDir={glowDir} sunCol={[1, 0.5, 0.3]} sunSize={0} />
      <Env top={[0.08, 0.12, 0.3]} hor={[0.75, 0.52, 0.5]} bottom={[0.03, 0.06, 0.1]} sun={glowDir} sunCol={[3, 1.8, 1.2]} intensity={0.6} />
      <hemisphereLight args={["#8496C8", "#3A4660", 1.1]} />
      <directionalLight position={scl(glowDir, 300)} intensity={2.4} color="#FFC09A" />
      <directionalLight position={[60, 40, 100]} intensity={0.8} color="#B8C6E8" />
      <Ocean t={t} deep={[0.02, 0.05, 0.1]} skyHor={[0.66, 0.48, 0.48]} skyTop={[0.07, 0.11, 0.24]} glowDir={glowDir} glowCol={[1, 0.5, 0.28]} splash={[0, 0, 0]}
        splashT={hitAge > 0 ? hitAge : 0} />
      <group position={[0, y - 0.6 + bob, 0]} rotation={[sway, 0, sway * 0.6 + 0.15]}>
        <CMOnly />
      </group>
      {chutes.map((c, k) => (
        <group key={k} position={c.top} rotation={[Math.sin(c.a) * c.tilt, 0, -Math.cos(c.a) * c.tilt]}>
          <group position={[0, -12, 0]}><Canopy r={12} /></group>
        </group>
      ))}
      <lineSegments geometry={lines}><lineBasicMaterial color="#C9C3B8" transparent opacity={0.55} /></lineSegments>
      <Billboards parts={spray} cap={170} map={puff} cam={cam.pos} order={4} light={glowDir} shade={0.8} />
      <Billboards parts={[{ p: [0, y + 3.9 + bob, 0], s: 3.5, c: [1, 1, 1], a: beacon }]} cap={2} map={glow} additive order={7} />
    </>
  );
};

export const SHOTS: Record<string, React.FC<SP>> = {
  ignition: ShotIgnition, tower: ShotTower, ascent: ShotAscent, staging: ShotStaging, staging2: ShotStaging2, orbit: ShotOrbit,
  translunar: ShotTranslunar, lunarorbit: ShotLunarOrbit, lunarcircles: ShotLunarCircles, earthrise: ShotEarthrise, splashdown: ShotSplashdown,
};
// keep tree-shaking honest for helpers used only in some shots
export const _unused = { vlerp, clamp, toV };
