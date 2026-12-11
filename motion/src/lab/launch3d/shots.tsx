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
import { Canopy, CMOnly, CSM, F1, J2_II, J2_IVB, R1, S, SIC, Upper, Y, shadowRef } from "./Saturn";
import { Env, ShadowSun } from "./look";
import { Truss, armBeams } from "./Truss";
import {
  V3, add, clamp, craterTex, easeIn, easeInOut, easeOut, glowTex, groundTex, h1, mixn, n1, norm, puffTex, sat, scl, shake, smooth, vlerp,
} from "./util";

export type Tex = { earth: THREE.Texture | null; clouds: THREE.Texture | null; moon: THREE.Texture | null; moonH: THREE.Texture | null;
  patchC: THREE.Texture | null; patchH: THREE.Texture | null };
export type SP = { f: number; len: number; tex: Tex };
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

// ================================================================== A. ignition
export const ShotIgnition: React.FC<SP> = ({ f, len }) => {
  const t = f / 30, u = f / len;
  const eC = smooth(0.1, 0.38, t), eA = smooth(0.3, 0.58, t), eB = smooth(0.48, 0.76, t);
  const pw = [eC, eA, eB, eA, eB];
  const total = (eC + 2 * eA + 2 * eB) / 5;
  const sh = shake(t, 0.04 + 0.32 * total, 3);
  const cam: Cam = { pos: [31 - 6 * easeInOut(u) + sh[0], -5.2 + 2.0 * u + sh[1], 2.5 + 1.2 * u], look: [0, -3.2 + 3 * u + sh[1] * 0.5, 0],
    fov: 44 - 3 * u, roll: sh[2], far: 6000 };
  const puff = puffTex(), glow = glowTex();
  const exits = F1.map((p) => [p[0] * S, p[1] * S, p[2] * S] as V3);
  const fire = gen(170, (i) => {
    const k = i % 5, j = Math.floor(i / 5);
    if (pw[k] < 0.04) return null;
    const per = 0.42, ph = (t / per + h1(j, k + 1)) % 1, age = ph * per;
    const a = h1(j, k + 9) * TAU, sp = 0.6 + age * 9;
    const e = exits[k];
    return { p: [e[0] + Math.cos(a) * sp, e[1] - 1 - age * 38, e[2] + Math.sin(a) * sp], s: 1.4 + age * 10, c: [1.0, 0.55 + 0.4 * (1 - ph), 0.22],
      a: pw[k] * 0.42 * (1 - ph), r: h1(j, k) * 6 };
  });
  const smoke = gen(380, (i) => {
    const b = 0.32 + (i / 380) * 2.4, age = t - b;
    if (age < 0) return null;
    const th = h1(i, 1) * TAU, r0 = 6.5 + h1(i, 2) * 3.5;
    const k = 1 - Math.exp(-1.1 * age);
    const out = (5 + h1(i, 4) * 9) * k * 1.7, up = (6 + h1(i, 5) * 10) * k * 1.25 + age * 1.6;
    const lit = Math.exp(-age * 2.2) * Math.min(1, total) * 0.55;
    const grey = 0.5 + h1(i, 8) * 0.12;
    return { p: [Math.cos(th) * (r0 + out), -9.5 + h1(i, 3) * 2 + up, Math.sin(th) * (r0 + out)], s: 1.7 + age * 4.6 + h1(i, 6) * 1.4,
      c: [mixn(grey + 0.25, 1.2, lit), mixn(grey * 0.98 + 0.25, 0.82, lit), mixn(grey * 0.96 + 0.24, 0.58, lit)], a: 0.82 * smooth(0, 0.12, age) * (1 - smooth(2.3, 3.1, age)),
      r: h1(i, 7) * 6 + age * 0.4 * (h1(i, 9) - 0.5) };
  });
  const ice = gen(46, (i) => {
    const b = 0.25 + h1(i, 1) * 1.8, age = t - b;
    if (age < 0 || age > 2) return null;
    const a = h1(i, 2) * TAU, y0 = 4 + h1(i, 3) * 16;
    const r = R1 * S + 0.3 + age * (1 + h1(i, 4) * 2);
    return { p: [Math.cos(a) * r, y0 - 4.9 * age * age, Math.sin(a) * r], s: 0.12 + h1(i, 5) * 0.3, c: [0.92, 0.96, 1.0], a: 0.9, r: age * 9 };
  });
  const trench = gen(240, (i) => {      // exhaust leaving the flame trench sideways, rolling toward the camera
    const b = 0.42 + (i / 240) * 2.2, age = t - b;
    if (age < 0) return null;
    const side = i % 3 === 0 ? -1 : 1;
    const k = 1 - Math.exp(-0.9 * age);
    const x = side * (9 + 30 * k * (0.7 + h1(i, 1) * 0.6));
    const lit = Math.exp(-age * 2.0) * Math.min(1, total) * 0.6;
    const g = 0.55 + h1(i, 2) * 0.15;
    return { p: [x, -15 + age * (2 + h1(i, 3) * 4) + h1(i, 4) * 3, (h1(i, 5) - 0.5) * 16 + side * age * 2], s: 2.8 + age * 5 + h1(i, 6) * 2,
      c: [mixn(g + 0.22, 1.2, lit), mixn(g * 0.98 + 0.22, 0.8, lit), mixn(g * 0.95 + 0.2, 0.55, lit)], a: 0.85 * smooth(0, 0.1, age), r: h1(i, 7) * 6 };
  });
  const flare = exits.map((e, k) => ({ p: [e[0], e[1] - 1.5, e[2]] as V3, s: 5 + 2 * pw[k], c: [1, 0.75, 0.45] as V3, a: pw[k] * 0.4 }));
  return (
    <>
      <Rig c={cam} />
      <SkyDome center={cam.pos} top={[0.24, 0.44, 0.78]} hor={[0.8, 0.86, 0.93]} low={[0.32, 0.3, 0.28]} sunDir={SUN_FL} />
      <Env {...ENV_DAY} sun={SUN_FL} intensity={0.55} />
      <hemisphereLight args={["#9DB8DA", "#4A3F35", 0.3]} />
      <ShadowSun dir={SUN_FL} target={[0, 2, 0]} intensity={2.8} size={30} />
      <pointLight position={[0, -9, 0]} intensity={5000 * total} color="#FFB27A" decay={2} distance={0} />
      <pointLight position={[0, -12, 6]} intensity={1800 * total} color="#FFC090" decay={2} distance={0} />
      <group ref={shadowRef} position={[0, n1(t * 30, 5) * 0.04 * total, 0]} scale={S}>
        <SIC />
        <Upper />
        {F1.map((p, k) => (
          <Plume key={k} pos={p} r0={1.75} r1={3.6} len={26} power={pw[k] * 0.6} t={t} core={flameCore} tail={flameTail} dark={1} tailFade={0.45} />
        ))}
      </group>
      {/* mobile launcher deck around the flame hole (the camera looks out of the opening on +x) */}
      <mesh position={[0, -4.75, 15.75]}><boxGeometry args={[48, 7.5, 16.5]} /><meshStandardMaterial color="#3B3D41" roughness={0.85} /></mesh>
      <mesh position={[0, -4.75, -15.75]}><boxGeometry args={[48, 7.5, 16.5]} /><meshStandardMaterial color="#3B3D41" roughness={0.85} /></mesh>
      <mesh position={[-15.75, -4.75, 0]}><boxGeometry args={[16.5, 7.5, 15]} /><meshStandardMaterial color="#34363A" roughness={0.85} /></mesh>
      {[0, 1, 2, 3].map((k) => {
        const a = k * Math.PI / 2;
        return <mesh key={k} position={[Math.cos(a) * 6.4, -0.3, Math.sin(a) * 6.4]}><boxGeometry args={[1.4, 1.6, 1.4]} /><meshStandardMaterial color="#2A2B2E" /></mesh>;
      })}
      <mesh position={[0, -24, 0]} rotation={[-Math.PI / 2, 0, 0]}><planeGeometry args={[400, 400]} /><meshStandardMaterial color="#6E6A63" roughness={1} /></mesh>
      <Billboards parts={[...smoke, ...trench, ...ice]} cap={680} map={puff} cam={cam.pos} order={6} light={SUN_FL} shade={1} />
      <Billboards parts={[...fire, ...flare]} cap={190} map={glow} additive order={7} />
    </>
  );
};

// ================================================================== B. clearing the tower
export const ShotTower: React.FC<SP> = ({ f, len }) => {
  const t = f / 30, u = f / len;
  const yb = 68 + 15 * t + 4.5 * t * t;
  const rz = -0.012 * t;
  const sh = shake(t, 0.18, 8);
  const pos: V3 = [0, yb, 0];
  const cam: Cam = { pos: [-22 + sh[0], 104 + sh[1], 50], look: [1.5, yb + 26 - 14 * easeInOut(u), 0], fov: 60, roll: sh[2] - 0.03, far: 9000 };
  const puff = puffTex(), glow = glowTex();
  const base = rocketPt(pos, rz, [0, -5.7, 0]);
  const fire = gen(150, (i) => {
    const per = 0.5, ph = (t / per + h1(i, 2)) % 1, age = ph * per;
    const a = h1(i, 3) * TAU, sp = 2 + age * 22;
    return { p: [base[0] + Math.cos(a) * sp * 0.8, base[1] - age * 70, base[2] + Math.sin(a) * sp * 0.8], s: 3 + age * 26,
      c: [1, 0.6 + 0.35 * (1 - ph), 0.25], a: 0.3 * (1 - ph) ** 1.5, r: h1(i, 4) * 6 };
  });
  const ground = gen(320, (i) => {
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
  const arm = useMemo(() => armBeams(17, 3, 3.2, 0.35), []);
  const swing = 0.35 + 0.75 * easeOut(u);
  return (
    <>
      <Rig c={cam} />
      <SkyDome center={cam.pos} top={[0.22, 0.42, 0.78]} hor={[0.78, 0.85, 0.93]} low={[0.4, 0.42, 0.36]} sunDir={SUN_FL} />
      <Env {...ENV_DAY} sun={SUN_FL} intensity={0.6} />
      <hemisphereLight args={["#A9C3E2", "#5A5245", 0.35]} />
      <ShadowSun dir={SUN_FL} target={[0, yb + 40, 0]} intensity={2.9} size={75} />
      <pointLight position={[base[0], base[1] - 12, base[2]]} intensity={10000} color="#FFB070" decay={2} distance={0} />
      <group ref={shadowRef} position={pos} rotation={[0, 0, rz]} scale={S}>
        <SIC />
        <Upper />
        {F1.map((p, k) => <Plume key={k} pos={p} r0={1.8} r1={5.5} len={58} power={1.1} t={t} core={flameCore} tail={flameTail} dark={0.8} tailFade={0.3} />)}
        <Plume pos={[0, -5.7, 0]} r0={5} r1={16} len={75} power={0.32} t={t * 0.7} core={[1, 0.85, 0.6]} tail={[1, 0.5, 0.2]} tailFade={0.2} seg={32} />
      </group>
      {/* swing arms pulling back, red like the real launch umbilical tower */}
      <Truss beams={arm} color="#B4401E" position={[-19, 100, 2]} rotationY={swing} />
      <Truss beams={arm} color="#B4401E" position={[-19, 81, 2]} rotationY={swing * 1.1} />
      <mesh position={[0, -2, 0]} rotation={[-Math.PI / 2, 0, 0]}><planeGeometry args={[6000, 6000]} /><meshStandardMaterial map={groundTexRep(60)} roughness={1} /></mesh>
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
  const trail = gen(460, (i) => {
    const hh = (i / 460) * 2100 + h1(i, 1) * 6;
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
      <Env {...ENV_DAY} sun={SUN_FL} intensity={0.6} />
      <hemisphereLight args={["#A9C3E2", "#5A5245", 0.4]} />
      <ShadowSun dir={SUN_FL} target={add(pos, [0, 50, 0])} intensity={3.0} size={70} />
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
export const ShotStaging: React.FC<SP> = ({ f, len, tex }) => {
  const t = f / 30, u = f / len;
  const pitch = 0.5;                                    // axis tilt from vertical, kept readable in a 9:16 frame
  const ax: V3 = [Math.sin(pitch), Math.cos(pitch), 0];
  const rz = -pitch;
  const tc = 0.42, tsep = 0.6, tign = 0.95;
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

// ================================================================== E. Earth orbit, translunar injection burn
export const ShotOrbit: React.FC<SP> = ({ f, len, tex }) => {
  const t = f / 30, u = f / len;
  const burn = smooth(0.35, 0.7, t);
  const yaw = -0.55 + 0.4 * easeInOut(u);
  const d = 50 - 9 * u;
  const camPos: V3 = [Math.sin(yaw) * d, 9 + 7 * u, Math.cos(yaw) * d];
  const cam: Cam = { pos: camPos, look: [0, -3, 0], fov: 46, roll: -0.12, near: 0.5, far: 20000 };
  const sun: V3 = norm([-0.75, 0.38, 0.55]);
  const er = bodyRot(1.95 + t * 0.012, -0.5 + t * 0.006);
  return (
    <>
      <Rig c={cam} />
      <SpaceBackdrop center={cam.pos} sun={sun} stars={0.5} starScale={260}
        A={{ c: [0, -(6371 + 190), 700], r: 6371, tex: tex.earth, clouds: tex.clouds, atmo: 1.2, rot: er }} />
      <Env top={[0, 0, 0.01]} hor={[0.2, 0.35, 0.6]} bottom={[0.25, 0.4, 0.7]} sun={sun} intensity={0.55} />
      <hemisphereLight args={["#0B0F1A", "#4C6FA8", 0.3]} />
      <ShadowSun dir={sun} target={[0, 0, 0]} intensity={3.4} size={30} />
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
  const dMoon = 16000 * Math.pow(0.27, easeIn(u));
  const sun: V3 = norm([0.9, 0.18, -0.4]);
  const camPos: V3 = [-4 + 1 * u, 3.6, 25 - 4 * u];
  const look: V3 = [0.5, 2.8, -20];
  const cam: Cam = { pos: camPos, look, fov: 46, roll: 0.04, near: 0.3, far: 20000 };
  const dir = norm(add(norm([look[0] - camPos[0], look[1] - camPos[1], look[2] - camPos[2]]), [0.03, 0.17, 0]));
  const moonRot = useMemo(() => bodyRot(Math.PI * 0.95, 0.05), []);
  const det = craterTex();
  return (
    <>
      <Rig c={cam} />
      <SpaceBackdrop center={cam.pos} sun={sun} stars={0.9} starScale={340} earthshine={0.35}
        B={{ c: scl(dir, dMoon), r: 1737, tex: tex.moon, hgt: tex.moonH, det, bump: 6, detScale: 40, detAmt: 0.8, rot: moonRot }} />
      <Env top={[0.01, 0.01, 0.02]} hor={[0.04, 0.05, 0.08]} bottom={[0.12, 0.18, 0.3]} sun={sun} intensity={0.6} />
      <hemisphereLight args={["#0A0D14", "#1A1E28", 0.2]} />
      <ShadowSun dir={sun} target={[0, 0, 2]} intensity={3.6} size={12} />
      {/* soft fill from behind the camera (earthlight) so the coasting spacecraft reads against black space */}
      <directionalLight position={[-60, 60, 300]} intensity={1.1} color="#A9C2FF" />
      <group ref={shadowRef} rotation={[-Math.PI / 2, 0, 0.04 * t]}>
        <CSM base={-6} engine />
      </group>
    </>
  );
};

// ================================================================== G. lunar orbit, 10 revolutions at ~110 km
export const ShotLunarOrbit: React.FC<SP> = ({ f, len, tex }) => {
  const t = f / 30, u = f / len;
  const sun: V3 = norm([0.7, 0.26, 0.66]);
  const camPos: V3 = [12 - 2 * u, 5, 27 - 3 * u];
  const cam: Cam = { pos: camPos, look: [-1, -11, -6], fov: 50, roll: 0.06, near: 0.3, far: 20000 };
  const rot = moonFrame(47 + 1.6 * t, -3);
  const det = craterTex();
  return (
    <>
      <Rig c={cam} />
      <SpaceBackdrop center={cam.pos} sun={sun} stars={0.35} starScale={300}
        B={{ c: [0, -(1737 + 110), 0], r: 1737, tex: tex.moon, hgt: tex.moonH, det, bump: 14, detScale: 420, detAmt: 1.6, rot, patch: patchOf(tex, 16) }} />
      <Env top={[0.0, 0.0, 0.01]} hor={[0.12, 0.12, 0.12]} bottom={[0.35, 0.34, 0.33]} sun={sun} intensity={0.6} />
      <hemisphereLight args={["#05070C", "#3A3A3C", 0.25]} />
      <ShadowSun dir={sun} target={[0, 0, 2]} intensity={3.6} size={12} />
      <group ref={shadowRef} rotation={[-Math.PI / 2, 0, 0.1 + 0.05 * t]}>
        <CSM base={-6} engine />
      </group>
    </>
  );
};

// ================================================================== H. Earthrise
export const ShotEarthrise: React.FC<SP> = ({ f, len, tex }) => {
  const t = f / 30, u = f / len;
  const R = 1737, alt = 110;
  const dip = Math.acos(R / (R + alt));            // horizon dip below horizontal
  const deg = Math.PI / 180;
  const camPitch = -dip + 0.75 * deg;
  const yaw = 0.25 * deg * u;
  const elev = -dip + (-0.6 + 2.6 * easeInOut(sat(u * 1.05))) * deg;   // Earth centre above the limb
  const dirE: V3 = [Math.sin(yaw + 0.7 * deg) * Math.cos(elev), Math.sin(elev), -Math.cos(yaw + 0.7 * deg) * Math.cos(elev)];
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
        B={{ c: [0, -(R + alt), 0], r: R, tex: tex.moon, hgt: tex.moonH, det, bump: 10, detScale: 420, detAmt: 1.0, rot: moonRot, patch: patchOf(tex, 16) }} />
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
  ignition: ShotIgnition, tower: ShotTower, ascent: ShotAscent, staging: ShotStaging, orbit: ShotOrbit,
  translunar: ShotTranslunar, lunarorbit: ShotLunarOrbit, earthrise: ShotEarthrise, splashdown: ShotSplashdown,
};
// keep tree-shaking honest for helpers used only in some shots
export const _unused = { vlerp, clamp, toV };
