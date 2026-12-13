// explain3d/nature.tsx: living things at macro scale (round 4, 2026-12-13).
//   set     meadow: 1 unit is about 6.5 cm, so a bee is a third of a unit and a daisy is almost one unit across. Dense
//           instanced grass, real petal geometry, a painted hive, rolling hills under a clean sky. No people.
//   things  flight (near | far | visit): a forager leaves the hive, flies to a flower and lands on it
//           dance (dance | angle | distance): the waggle dance on the comb, drawn with glowing lines a viewer can read
// Both things direct their own camera (flightCam, danceCam): the picture is the explanation.
import React, { useMemo } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { CamOut, V3 } from "./look";
import { Billboards, SkyDome } from "../launch3d/fx";
import { puffTex } from "../launch3d/util";
import { Lib, SetDef, ThingP, bx, flapBee, h1, makeBee, plane, sat, shadow, sm, std } from "./lib";

const v = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
const mix = (a: number, b: number, t: number) => a + (b - a) * t;

// ================================================================== petals, flowers, grass
/** One petal or leaf: along +x from the origin, normal +y, curved and cupped, vertex colours from base to tip. */
const petal = (len: number, wid: number, lift: number, droop: number, cup: number, c0: string, c1: string, pointed = 0.5): THREE.BufferGeometry => {
  const R = 5, K = 2;
  const pos: number[] = [], col: number[] = [], idx: number[] = [];
  const a = new THREE.Color(c0), b = new THREE.Color(c1), c = new THREE.Color();
  for (let i = 0; i <= R; i++) {
    const u = i / R;
    const w = wid * Math.pow(Math.sin(Math.PI * (0.1 + 0.9 * Math.pow(u, 0.75) * 0.97)), pointed);
    for (let j = 0; j <= K; j++) {
      const s = (j / K) * 2 - 1;
      pos.push(len * u, lift * Math.sin(u * Math.PI * 0.6) - droop * u * u + cup * s * s * w, (s * w) / 2);
      c.copy(a).lerp(b, Math.pow(u, 0.8));
      col.push(c.r, c.g, c.b);
    }
  }
  for (let i = 0; i < R; i++) for (let j = 0; j < K; j++) {
    const p = i * (K + 1) + j, q = p + K + 1;
    idx.push(p, p + 1, q, p + 1, q + 1, q);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
};
const tint = (g: THREE.BufferGeometry, c: string): THREE.BufferGeometry => {
  const k = new THREE.Color(c), n = g.getAttribute("position").count, a = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) a.set([k.r, k.g, k.b], i * 3);
  g.setAttribute("color", new THREE.BufferAttribute(a, 3));
  g.deleteAttribute("uv");
  return g;
};
/** The florets of a flower's eye: small cones on a Fibonacci dome. */
const eye = (r: number, h: number, n: number, c0: string, c1: string): THREE.BufferGeometry[] => {
  const out: THREE.BufferGeometry[] = [];
  const dome = new THREE.SphereGeometry(r, 18, 6, 0, Math.PI * 2, 0, Math.PI / 2);
  dome.scale(1, h / r, 1);
  out.push(tint(dome, c0));
  for (let i = 0; i < n; i++) {
    const q = Math.sqrt((i + 0.5) / n), a = i * 2.39996;
    const cone = new THREE.ConeGeometry(r * 0.085, r * 0.24, 4);
    cone.translate(Math.cos(a) * q * r * 0.95, h * Math.sqrt(Math.max(0, 1 - q * q * 0.95)) + r * 0.04, Math.sin(a) * q * r * 0.95);
    out.push(tint(cone, i % 3 ? c1 : c0));
  }
  return out;
};
type Kind = "daisy" | "aster" | "cosmos" | "poppy" | "butter";
const KINDS: Kind[] = ["daisy", "aster", "cosmos", "poppy", "butter"];
const headCache = new Map<Kind, THREE.BufferGeometry>();
/** A flower head facing +y, radius about 0.42 units. */
export const flowerHead = (k: Kind): THREE.BufferGeometry => {
  let g = headCache.get(k);
  if (g) return g;
  const parts: THREE.BufferGeometry[] = [];
  const ring = (n: number, off: number, mk: (i: number) => THREE.BufferGeometry) => {
    for (let i = 0; i < n; i++) { const p = mk(i); p.rotateY(((i + off) / n) * Math.PI * 2 + 0.06 * (h1(i, n) - 0.5)); parts.push(p); }
  };
  if (k === "daisy") {
    ring(17, 0, (i) => petal(0.42, 0.115, 0.03, 0.05 + 0.05 * h1(i, 3), 0.18, "#c9cdb4", "#eeebe0", 0.35));
    ring(15, 0.5, (i) => petal(0.36, 0.11, 0.06, 0.02 + 0.04 * h1(i, 4), 0.2, "#d2d5c0", "#f4f1e8", 0.35));
    parts.push(...eye(0.13, 0.06, 90, "#d58a08", "#ffc91f"));
  } else if (k === "aster") {
    ring(24, 0, (i) => petal(0.4, 0.07, 0.04, 0.06 + 0.04 * h1(i, 3), 0.2, "#5b2fb0", "#a98bf0", 0.4));
    ring(20, 0.5, (i) => petal(0.33, 0.065, 0.08, 0.02 * h1(i, 4), 0.2, "#6a3cc4", "#bda4f6", 0.4));
    parts.push(...eye(0.1, 0.05, 70, "#c07a0a", "#ffd23a"));
  } else if (k === "cosmos") {
    ring(8, 0, (i) => petal(0.46, 0.3, 0.07, 0.07 + 0.04 * h1(i, 3), 0.12, "#b51f63", "#f58bbb", 0.45));
    parts.push(...eye(0.09, 0.05, 60, "#b87408", "#ffcf3a"));
  } else if (k === "poppy") {
    ring(5, 0, (i) => petal(0.44, 0.5, 0.2, -0.03 + 0.04 * h1(i, 3), 0.18, "#7c0d08", "#e8381f", 0.5));
    parts.push(...eye(0.09, 0.07, 60, "#17120c", "#3d3a1a"));
  } else {
    ring(5, 0, (i) => petal(0.26, 0.26, 0.12, -0.02 + 0.02 * h1(i, 3), 0.2, "#e09a00", "#ffdc2e", 0.5));
    parts.push(...eye(0.06, 0.05, 40, "#b98a08", "#ffe560"));
  }
  g = mergeGeometries(parts.map((p) => { const q = p.index ? p.toNonIndexed() : p; q.deleteAttribute("uv"); return q; }), false) as THREE.BufferGeometry;
  headCache.set(k, g);
  return g;
};
let _pm: THREE.MeshPhysicalMaterial | null = null;
const petalMat = () => (_pm ??= new THREE.MeshPhysicalMaterial({ vertexColors: true, side: THREE.DoubleSide, roughness: 0.55, sheen: 0.15, sheenRoughness: 0.6,
  sheenColor: new THREE.Color("#ffffff") }));
/** A single flower mesh (hero flowers, icons on the comb). */
export const flower = (k: Kind, s = 1): THREE.Mesh => {
  const m = new THREE.Mesh(flowerHead(k), petalMat());
  m.scale.setScalar(s);
  m.castShadow = m.receiveShadow = true;
  return m;
};
/** Stem of unit height with two leaves (scaled in y per plant). */
const stemGeo = (): THREE.BufferGeometry => {
  const c = new THREE.CatmullRomCurve3([v(0, 0, 0), v(0.05, 0.3, 0.02), v(-0.04, 0.7, 0), v(0, 1, 0)]);
  const t = tint(new THREE.TubeGeometry(c, 10, 0.03, 6).toNonIndexed(), "#5f8f35");
  const l = [0.35, 0.58].map((y, i) => { const p = petal(0.75, 0.2, 0.18, 0.24, 0.25, "#3c6b22", "#86b447", 0.6).toNonIndexed(); p.scale(1, 0.4, 1); p.rotateY(i * 2.5 + 0.4); p.translate(0, y, 0); return p; });
  return mergeGeometries([t, ...l], false) as THREE.BufferGeometry;
};
const wind = { value: 0 };
const swayMat = (o: THREE.MeshStandardMaterialParameters, amp: number): THREE.MeshStandardMaterial => {
  const m = new THREE.MeshStandardMaterial({ vertexColors: true, side: THREE.DoubleSide, roughness: 0.75, ...o });
  m.onBeforeCompile = (s) => {
    s.uniforms.uWind = wind;
    s.vertexShader = "uniform float uWind;\n" + s.vertexShader.replace("#include <begin_vertex>", `#include <begin_vertex>
      { vec3 ip = vec3(instanceMatrix[3]); float w = sin(uWind * 1.7 + ip.x * 0.55 + ip.z * 0.4) + 0.4 * sin(uWind * 4.1 + ip.x * 2.3);
        transformed.x += w * ${amp.toFixed(3)} * position.y * position.y; }`);
  };
  return m;
};

export const HERO: V3 = [4.4, 3.05, 0.1];
export const HERO_FAR: V3 = [44.4, 3.05, 0.1];
const HERO_TILT = new THREE.Quaternion().setFromEuler(new THREE.Euler(0.62, 0.15, -0.12));
const GRASS_P = 26;                        // the grass strip repeats along x, so a long flight never runs out of meadow

/** A painted wooden hive at macro scale: the front board, the dark entrance slot and the landing board. */
const hiveFront = (): THREE.Group => {
  const g = new THREE.Group();
  const paint = std("#f3ead2", { roughness: 0.6 }), blue = std("#7fb0c4", { roughness: 0.6 }), wood = std("#8a6238", { roughness: 0.8 });
  for (let i = 0; i < 4; i++) g.add(bx(6.6, 0.92, 5, i % 2 ? paint : std("#eadfbf", { roughness: 0.65 }), 0, 3.55 + i * 0.95, -2.5));
  for (let i = 0; i < 4; i++) g.add(bx(6.6, 0.92, 5, i % 2 ? blue : std("#74a6bb", { roughness: 0.6 }), 0, 7.4 + i * 0.95, -2.5));
  g.add(bx(6.6, 0.5, 5, wood, 0, 2.35, -2.5), bx(4.6, 0.4, 0.05, std("#120a05", { roughness: 1 }), 0, 2.98, 0.01));
  g.add(bx(0.95, 0.5, 0.2, wood, -2.8, 2.95, 0), bx(0.95, 0.5, 0.2, wood, 2.8, 2.95, 0));
  g.add(bx(5.6, 0.14, 1.5, wood, 0, 2.72, 0.7));
  g.add(bx(0.5, 2.6, 0.5, wood, -2.4, 0, -0.6), bx(0.5, 2.6, 0.5, wood, 2.4, 0, -0.6));
  return shadow(g) as THREE.Group;
};

/** A leafy tree for the far tree line: a crown of soft lobes, lighter at the top. */
const roundTree = (seed: number, s: number): THREE.Group => {
  const g = new THREE.Group();
  const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.05 * s, 0.08 * s, 0.7 * s, 8), std("#5a4632", { roughness: 1 }));
  trunk.position.y = 0.35 * s; g.add(trunk);
  const lobes: THREE.BufferGeometry[] = [];
  for (let i = 0; i < 26; i++) {
    const a = i * 2.39996 + seed, q = Math.sqrt((i + 0.5) / 26), y = 1 - q * q * 1.25 + 0.2 * (h1(i, seed) - 0.5);
    const r = (0.2 + 0.1 * h1(i, seed + 7)) * s;
    const b = new THREE.IcosahedronGeometry(r, 3), bp = b.getAttribute("position") as THREE.BufferAttribute;
    for (let k = 0; k < bp.count; k++) { const x = bp.getX(k), yy = bp.getY(k), z = bp.getZ(k), n = 1 + 0.12 * Math.sin(x * 9 / s * 3 + i) * Math.sin(yy * 23 / s + z * 19 / s); bp.setXYZ(k, x * n, yy * n, z * n); }
    b.translate(Math.cos(a) * q * 0.42 * s, (0.95 + 0.42 * y) * s, Math.sin(a) * q * 0.42 * s);
    lobes.push(tint(b, new THREE.Color("#3f6b2a").lerp(new THREE.Color("#8fb457"), sat(0.45 + 0.5 * y + 0.2 * h1(i, 3))).getStyle()));
  }
  const crown = mergeGeometries(lobes, false) as THREE.BufferGeometry;
  crown.computeVertexNormals();
  g.add(new THREE.Mesh(crown, std("#ffffff", { vertexColors: true, roughness: 1 })));
  return g;
};

export const meadow = (_L: Lib, mode = "near"): SetDef => {
  const g = new THREE.Group();
  const far = mode === "far";
  g.add(plane(900, 900, std("#3d5c24", { roughness: 1 }), 0, 0, 0, -Math.PI / 2));
  // hills and a tree line far behind (always out of focus)
  const hill = (x: number, z: number, r: number, h: number, c: string) => {
    const m = new THREE.Mesh(new THREE.SphereGeometry(1, 40, 14), std(c, { roughness: 1 }));
    m.scale.set(r, h, r * 0.5); m.position.set(x, -h * 0.25, z); g.add(m);
  };
  for (let i = 0; i < 9; i++) hill(-150 + i * 44, -150 - 30 * h1(i, 2), 60 + 20 * h1(i, 3), 13 + 9 * h1(i, 4), ["#6d9a4c", "#7fa95a", "#5f8d48"][i % 3]);
  for (let i = 0; i < 16; i++) { const t = roundTree(i, 7 + 4 * h1(i, 5)); t.position.set(-95 + i * 13 + 6 * h1(i, 1), 0, -70 - 26 * h1(i, 6)); g.add(t); }
  // grass: curved blades, dark at the root, light at the tip
  const blade = petal(1, 0.06, 0.0, 0.0, 0.2, "#2c4f16", "#a3c655", 0.9);
  blade.rotateZ(Math.PI / 2);
  const bp = blade.getAttribute("position") as THREE.BufferAttribute;
  for (let i = 0; i < bp.count; i++) { const y = bp.getY(i); bp.setX(i, bp.getX(i) + 0.22 * y * y); }
  blade.computeVertexNormals();
  const grassM = swayMat({ color: "#ffffff" }, 0.05);
  const N = 5200;
  const proto = new THREE.InstancedMesh(blade, grassM, N);
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), col = new THREE.Color();
  for (let i = 0; i < N; i++) {
    const z = 2.6 - 15 * Math.pow(h1(i, 2), 1.25);
    const near = z > 0.6;
    const hh = near ? 0.9 + 0.9 * h1(i, 3) : 1.5 + 1.25 * h1(i, 3);
    q.setFromEuler(new THREE.Euler(0.25 * (h1(i, 5) - 0.5), h1(i, 4) * Math.PI * 2, 0.35 * (h1(i, 6) - 0.5)));
    m4.compose(v((h1(i, 1) - 0.5) * GRASS_P, 0, z), q, v(hh, hh, hh));
    proto.setMatrixAt(i, m4);
    col.setHSL(0.24 + 0.05 * (h1(i, 7) - 0.5), 0.5, 0.62 + 0.25 * h1(i, 8));
    proto.setColorAt(i, col);
  }
  proto.receiveShadow = true;
  proto.frustumCulled = false;
  proto.name = "GRASS0";
  const g2 = proto.clone(); g2.name = "GRASS1"; g2.position.x = GRASS_P;
  g.add(proto, g2);
  // flowers: around the hero flower (far: the patch is 44 units away)
  const cx = far ? HERO_FAR[0] : HERO[0];
  const per: Record<Kind, number> = { daisy: 46, aster: 30, cosmos: 22, poppy: 22, butter: 34 };
  const stems: [THREE.Vector3, number][] = [];
  KINDS.forEach((k, ki) => {
    const n = per[k];
    const im = new THREE.InstancedMesh(flowerHead(k), petalMat(), n);
    for (let i = 0; i < n; i++) {
      const s = ki * 1000 + i;
      const z = 1.9 - 11 * Math.pow(h1(s, 2), 1.1);
      const x = cx + (h1(s, 1) - 0.5) * (far ? 22 : 17) + (far ? 4 : 0);
      const lane = z > -1.0;                                        // keep the flight lane and the view of the hero clear
      const hh = lane ? 1.35 + 0.75 * h1(s, 3) : 2.2 + 1.2 * h1(s, 3);
      const sc = (k === "butter" ? 1 : 0.85) + 0.3 * h1(s, 4);
      q.setFromEuler(new THREE.Euler(0.35 + 0.6 * h1(s, 5), h1(s, 6) * 6, 0.5 * (h1(s, 7) - 0.5)));
      m4.compose(v(x, hh, z), q, v(sc, sc, sc));
      im.setMatrixAt(i, m4);
      stems.push([v(x, hh, z), s]);
    }
    im.castShadow = im.receiveShadow = true;
    im.frustumCulled = false;
    g.add(im);
  });
  const hero = flower("daisy", 1.25);
  const hp = far ? HERO_FAR : HERO;
  hero.position.set(...hp); hero.quaternion.copy(HERO_TILT);
  g.add(hero);
  stems.push([v(hp[0] - 0.02, hp[1] - 0.03, hp[2] - 0.06), 9999]);
  const st = new THREE.InstancedMesh(stemGeo(), std("#ffffff", { vertexColors: true, roughness: 0.7, side: THREE.DoubleSide }), stems.length);
  stems.forEach(([p, s], i) => { q.setFromEuler(new THREE.Euler(0, h1(s, 9) * 6.28, 0)); m4.compose(v(p.x, 0, p.z), q, v(1, p.y, 1)); st.setMatrixAt(i, m4); });
  st.castShadow = st.receiveShadow = true;
  st.frustumCulled = false;
  g.add(st);
  if (!far) { const hv = hiveFront(); hv.position.set(-7.6, 0, -1.6); hv.rotation.y = 0.75; hv.name = "HIVE"; g.add(hv); }
  return { group: g, hdr: "nature", bg: "#cfe4f2", fog: ["#c4dbe2", 30, 260], exposure: 0.82, env: 0.5, tone: "neutral", sat: 1.15, con: 0.25, blur: 0.8, ao: false, warm: 0.7,
    key: { dir: [-0.45, 0.75, 0.6], int: 2.2, color: "#fff1d6" },
    slots: { work: { x: 0, z: 0, ry: 0 }, stand: [], path: [], thing: [0, 0, 0] },
    subject: [4.4, 3, 0], cam: { dist: 4, height: 0.4, az: 0 } };
};
/** The meadow's sky (gradient + soft cumulus); the wind clock and the repeating grass are driven from here. */
export const MeadowSky: React.FC<{ cam: THREE.Vector3; set: SetDef; vt: number }> = ({ cam, set, vt }) => {
  wind.value = vt;
  const base = Math.floor(cam.x / GRASS_P);
  const a = set.group.getObjectByName("GRASS0"), b = set.group.getObjectByName("GRASS1");
  if (a) a.position.x = base * GRASS_P;
  if (b) b.position.x = (base + 1) * GRASS_P;
  const clouds = useMemo(() => Array.from({ length: 64 }, (_, i) => {
    const k = Math.floor(i / 8), j = i % 8;
    return { p: [-190 + k * 52 + (h1(i, 1) - 0.5) * 46, 62 + 26 * h1(k, 2) + (h1(i, 3) - 0.3) * 13, -320] as V3, s: 12 + 13 * h1(i, 4) * (1 - Math.abs(j - 3.5) / 6),
      c: [1.25, 1.27, 1.3] as V3, a: 0.6, r: h1(i, 5) * 6 };
  }), []);
  return (
    <>
      <SkyDome center={[cam.x, cam.y, cam.z]} top={[0.2, 0.45, 0.86]} hor={[0.8, 0.9, 0.98]} low={[0.55, 0.68, 0.5]} sunDir={[-0.5, 0.6, -0.5]} sunCol={[0.5, 0.45, 0.35]} radius={600} />
      <group position={[cam.x, 0, 0]}><Billboards parts={clouds} cap={64} map={puffTex()} order={-5} light={[-0.4, 0.8, 0.4]} shade={0.14} /></group>
    </>
  );
};

// ================================================================== the flight
const BEE = 2.5;
const up = new THREE.Vector3(0, 1, 0);
const heroN = v(0, 1, 0).applyQuaternion(HERO_TILT);
const path = (t: number, D: number, mode: string, i = 0): THREE.Vector3 => {
  const far = mode === "far";
  const tt = t - i * 0.42;
  const end = far ? HERO_FAR : HERO;
  const land = v(...end).addScaledVector(heroN, 0.1 + 0.028 * BEE).add(v(0.05, 0, 0));
  if (i > 0) land.add(v(1.5 * i - 2.6, 0.75 + 0.2 * i, -1.6 - 0.8 * i));
  const u = sat((tt - 0.2) / Math.max(0.6, D * 0.72 - 0.2));
  const e = far ? u * u * (3 - 2 * u) * 0.55 + u * 0.45 : u * u * (3 - 2 * u);
  const a = far ? v(2, 3.7, 0) : v(-6.35, 3.05, -0.55);
  const p = a.clone().lerp(land, e);
  const air = Math.sin(Math.PI * Math.min(1, e));
  p.y += air * (far ? 0.5 : 0.85) + 0.07 * Math.sin(tt * 6.1 + i) * air + (far ? 0.25 * Math.sin(tt * 2.1) * air : 0);
  p.z += air * (0.35 + 0.12 * Math.sin(tt * 3.4 + i * 2));
  return p;
};
const beeQuat = (fwd: THREE.Vector3, back: THREE.Vector3): THREE.Quaternion => {
  const y = fwd.clone().normalize();
  const z = back.clone().addScaledVector(y, -back.dot(y)).normalize();
  const x = new THREE.Vector3().crossVectors(y, z);
  return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, z));
};
const visitPos = (t: number, i: number): THREE.Vector3 => v(HERO[0] - 0.75 + 0.95 * i + 0.4 * Math.sin(t * 0.9 + i * 2), HERO[1] + 0.75 + 0.22 * Math.sin(t * 1.6 + i * 1.7) + 0.2 * (i % 2), -0.2 - 0.7 * i + 0.2 * Math.cos(t * 1.1 + i));
export const Flight: React.FC<ThingP> = ({ t, D, mode }) => {
  const bees = useMemo(() => Array.from({ length: 3 }, () => makeBee(BEE)), []);
  const board = useMemo(() => Array.from({ length: 6 }, () => makeBee(BEE * 0.95)), []);
  bees.forEach((b, i) => {
    if (mode === "visit") {
      const p = visitPos(t, i), q = visitPos(t + 0.08, i);
      b.position.copy(p);
      b.quaternion.copy(beeQuat(q.sub(p).add(v(0.02 * (i % 2 ? -1 : 1), 0, 0.004)), v(0, 1, 0.25)));
      flapBee(b, t + i, 1);
      return;
    }
    const tt = t - i * 0.42;
    const p = path(t, D, mode, i), q = path(t + 0.05, D, mode, i);
    const done = sm(0.9, 1, sat((tt - 0.2) / Math.max(0.6, D * 0.72 - 0.2)));
    const d = q.sub(p);
    const fwd = d.lengthSq() > 1e-7 ? d.normalize() : v(1, 0, 0);
    const fly = beeQuat(fwd.lerp(v(1, 0.1, 0), 0.25), up.clone().addScaledVector(fwd, 0.3));
    const tang = v(0.9, 0, 0.35).addScaledVector(heroN, -v(0.9, 0, 0.35).dot(heroN)).applyAxisAngle(heroN, 0.5 * Math.sin(t * 0.9));
    b.position.copy(p);
    b.quaternion.copy(i === 0 ? fly.slerp(beeQuat(tang, heroN), done) : fly);
    b.visible = tt > 0.02;
    if (i === 0 && done > 0.98) b.position.addScaledVector(tang, 0.05 * Math.sin(t * 1.4));
    flapBee(b, t + i, i === 0 && done > 0.9 ? 0.05 : 1);
  });
  // workers on the landing board, walking in and out of the entrance (hive frame: rotation 0.75 about y)
  const c = Math.cos(0.75), s = Math.sin(0.75);
  board.forEach((b, i) => {
    const x = -1.9 + 0.75 * i, z = 0.55 + 0.45 * Math.sin(t * 0.8 + i * 1.9);
    b.position.set(-7.6 + c * x + s * z, 2.86 + 0.03 * BEE, -1.6 - s * x + c * z);
    const dir = Math.cos(t * 0.8 + i * 1.9) >= 0 ? 1 : -1;
    b.quaternion.copy(beeQuat(v(s * dir + 0.3 * (h1(i, 2) - 0.5), 0, c * dir), up));
    b.visible = mode === "near";
    flapBee(b, t + i, 0.02);
  });
  return <>{bees.map((b, i) => <primitive key={i} object={b} />)}{board.map((b, i) => <primitive key={`b${i}`} object={b} />)}</>;
};
export const flightCam = (t: number, D: number, mode: string): CamOut => {
  const u = sat(t / D);
  if (mode === "visit") {
    const at = v(HERO[0] + 0.1, HERO[1] + 0.35, -0.1);
    const pos = v(HERO[0] - 0.9 + 1.2 * u, HERO[1] + 0.75, 4.1 - 0.5 * u);
    return { pos, look: at, fov: 40, focus: pos.distanceTo(at) };
  }
  const b = path(t, D, mode), w = sm(0.5, 0.95, u);
  if (mode === "far") {
    const lag = path(Math.max(0, t - 0.12), D, mode);
    const pos = lag.clone().add(v(mix(-3.1, -0.4, w), mix(0.5, 0.85, w), mix(2.1, 2.4, w)));
    const look = b.clone().add(v(mix(1.6, 0, w), mix(-0.1, -0.15, w), mix(-0.6, 0, w)));
    return { pos, look, fov: 42, focus: pos.distanceTo(b) };
  }
  const look = b.clone().add(v(mix(0.35, 0, w), mix(-0.05, -0.12, w), 0));
  const pos = v(mix(b.x + 1.0, b.x - 0.35, w), mix(3.75, b.y + 0.85, w), mix(4.3, 2.2, sm(0.15, 0.9, u)));
  return { pos, look, fov: 40, focus: pos.distanceTo(b) };
};

// ================================================================== the waggle dance, drawn so it reads
const WAG = 2 * Math.PI * 12;
/** A glowing line through points: bright core + soft halo, rebuilt per frame. */
class Glow {
  g = new THREE.Group(); core: THREE.Mesh; halo: THREE.Mesh;
  constructor(color: string, private r = 0.0042, bright = 1.15) {
    const c = new THREE.Color(color);
    this.core = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshBasicMaterial({ color: c.clone().lerp(new THREE.Color("#ffffff"), 0.12).multiplyScalar(bright) }));
    this.halo = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: 0.38, depthWrite: false }));
    this.g.add(this.halo, this.core);
  }
  set(pts: THREE.Vector3[]): void {
    this.g.visible = pts.length > 1 && pts[0].distanceTo(pts[pts.length - 1]) + (pts.length > 4 ? 1 : 0) > 0.004;
    if (!this.g.visible) return;
    const c = new THREE.CatmullRomCurve3(pts, false, "centripetal");
    const n = Math.min(120, Math.max(8, pts.length * 3));
    this.core.geometry.dispose(); this.halo.geometry.dispose();
    this.core.geometry = new THREE.TubeGeometry(c, n, this.r, 8);
    this.halo.geometry = new THREE.TubeGeometry(c, n, this.r * 2.4, 8);
  }
}
/** A dotted guide line (instanced beads). */
const beads = (n: number, r: number, color: string, opacity: number): THREE.InstancedMesh => {
  const m = new THREE.InstancedMesh(new THREE.SphereGeometry(r, 8, 6), new THREE.MeshBasicMaterial({ color, transparent: opacity < 1, opacity }), n);
  m.frustumCulled = false;
  return m;
};
const layBeads = (m: THREE.InstancedMesh, pts: THREE.Vector3[], upto = 1): void => {
  const M = new THREE.Matrix4();
  const n = Math.min(m.instanceMatrix.count, pts.length);
  for (let i = 0; i < n; i++) m.setMatrixAt(i, M.makeTranslation(pts[i].x, pts[i].y, pts[i].z));
  m.count = Math.max(0, Math.floor(n * upto));
  m.instanceMatrix.needsUpdate = true;
};
const RUN = 0.23, LOOP = 0.135;
/** Figure-eight position at phase p (0..1): waggle run up, loop right, waggle run up, loop left. */
const eight = (p: number): { x: number; y: number; wag: boolean } => {
  const q = ((p % 1) + 1) % 1, half = q < 0.5 ? q * 2 : q * 2 - 1, side = q < 0.5 ? 1 : -1;
  if (half < 0.5) return { x: 0, y: -RUN / 2 + (RUN * half) / 0.5, wag: true };
  const a = ((half - 0.5) / 0.5) * Math.PI;
  return { x: side * LOOP * Math.sin(a), y: (RUN / 2) * Math.cos(a), wag: false };
};
const Z = 0.02;
const turn = (x: number, y: number, th: number): [number, number] => [x * Math.cos(th) + y * Math.sin(th), -x * Math.sin(th) + y * Math.cos(th)];
const TH_DANCE = 0.3, TH_ANGLE = (42 * Math.PI) / 180;
const ORG: [number, number] = [-0.075, -0.115];          // angle mode: where the gravity line and the waggle line meet
const SHORT = { x: -0.125, y0: -0.12, len: 0.1 }, LONG = { x: 0.055, y0: -0.12, len: 0.36 };

export const Dance: React.FC<ThingP> = ({ t, D, mode, at, accent }) => {
  const m = useMemo(() => {
    const g = new THREE.Group();
    const dancer = makeBee(1.08);
    g.add(dancer);
    // spectators: a ring of workers around the dance floor, never on the drawing
    const keep = (x: number, y: number) => mode === "dance" || mode === "crowd" ? (x / 0.2) ** 2 + (y / 0.2) ** 2 > 1
      : mode === "angle" ? !(x > -0.15 && x < 0.27 && y > -0.2 && y < 0.36) : !(x > -0.2 && x < 0.15 && y > -0.2 && y < 0.38);
    const crowd: THREE.Group[] = [];
    for (let i = 0; crowd.length < (mode === "crowd" ? 34 : 20) && i < 700; i++) {
      const x = (h1(i, 1) - 0.5) * (mode === "crowd" ? 1.2 : 0.95), y = (h1(i, 2) - 0.5) * (mode === "crowd" ? 1.5 : 1.25);
      if (!keep(x, y) || crowd.some((b) => Math.hypot(b.position.x - x, b.position.y - y) < 0.115)) continue;
      const b = makeBee(0.95 + 0.1 * h1(i, 3));
      b.position.set(x, y, 0.036);
      const face = Math.atan2(-(0 - x), 0 - y) + (h1(i, 4) - 0.5) * 0.9;
      b.userData.base = { x, y, rz: face };
      crowd.push(b); g.add(b);
    }
    const trail = new Glow(accent, 0.0046), ref = new Glow("#ffffff", 0.0026, 1.2), arc = new Glow("#ffd166", 0.0032, 1.7);
    const dots = beads(64, 0.0033, "#fff4d8", 0.8);
    g.add(trail.g, ref.g, arc.g, dots);
    const sun = new THREE.Group();
    sun.add(new THREE.Mesh(new THREE.SphereGeometry(0.027, 24, 16), new THREE.MeshBasicMaterial({ color: new THREE.Color(2.6, 1.9, 0.6) })));
    for (let k = 0; k < 10; k++) {
      const r = new THREE.Mesh(new THREE.CapsuleGeometry(0.0028, 0.012, 3, 8), new THREE.MeshBasicMaterial({ color: new THREE.Color(2.2, 1.5, 0.4) }));
      const a = (k / 10) * Math.PI * 2; r.position.set(Math.cos(a) * 0.043, Math.sin(a) * 0.043, 0); r.rotation.z = a - Math.PI / 2; sun.add(r);
    }
    const fl = flower("cosmos", 0.13), fl2 = flower("cosmos", 0.1);
    for (const f of [fl, fl2]) f.rotation.x = Math.PI / 2;
    g.add(sun, fl, fl2);
    return { g, dancer, crowd, trail, ref, arc, dots, sun, fl, fl2 };
  }, [accent, mode]);
  m.g.position.set(...at);
  m.crowd.forEach((b, i) => {
    const s = b.userData.base as { x: number; y: number; rz: number };
    const w = 0.008 * Math.sin(t * 0.9 + i * 1.3);
    b.position.set(s.x - w * Math.sin(s.rz), s.y + w * Math.cos(s.rz), 0.036);
    b.rotation.z = s.rz + 0.1 * Math.sin(t * 1.2 + i * 2);
    flapBee(b, t + i, 0);
  });
  let x = 0, y = 0, head = 0, wag = false;
  const shake = Math.sin(t * WAG);
  m.sun.visible = m.fl.visible = m.fl2.visible = false;
  m.ref.g.visible = m.arc.g.visible = m.dots.visible = false;
  m.trail.g.visible = true;
  if (mode === "dance" || mode === "crowd") {
    const T = Math.min(3.2, Math.max(2.3, D * 0.95));
    const p = t / T + 0.02;
    const at2 = (k: number) => { const e = eight(k); return turn(e.x, e.y, TH_DANCE); };
    [x, y] = at2(p);
    const [xa, ya] = at2(p + 0.012);
    head = Math.atan2(-(xa - x), ya - y);
    wag = eight(p).wag;
    const pts: THREE.Vector3[] = [];
    const p0 = Math.max(0, p - 1);
    for (let k = 0; k <= 60; k++) { const [px, py] = at2(p0 + ((p - p0) * k) / 60); pts.push(v(px, py, Z)); }
    if (mode === "crowd") m.trail.g.visible = false;                // the first look: just a bee dancing in the crowd
    else m.trail.set(pts);
    const dp: THREE.Vector3[] = [];
    for (let k = 0; k < 64; k++) { const [px, py] = at2(k / 64); dp.push(v(px, py, Z - 0.002)); }
    m.dots.visible = mode === "dance";
    layBeads(m.dots, dp);
  } else if (mode === "angle") {
    const dir: [number, number] = [Math.sin(TH_ANGLE), Math.cos(TH_ANGLE)];
    const P = 1.35, q = (t % P) / P;                      // runs up the line again and again, walking back beside it
    const s = q < 0.62 ? mix(0.03, 0.2, q / 0.62) : mix(0.2, 0.03, (q - 0.62) / 0.38);
    const off = q < 0.62 ? 0 : 0.055 * Math.sin(((q - 0.62) / 0.38) * Math.PI);
    x = ORG[0] + dir[0] * s + dir[1] * off; y = ORG[1] + dir[1] * s - dir[0] * off;
    wag = q < 0.62;
    head = wag ? -TH_ANGLE : -TH_ANGLE - Math.PI * sm(0.62, 0.72, q) * (1 - sm(0.92, 1, q));
    const g1 = sm(0.05 * D, 0.3 * D, t), g2 = sm(0.44 * D, 0.58 * D, t), g3 = sm(0.58 * D, 0.74 * D, t);
    const Ln = 0.335 * g1;
    m.trail.set([v(ORG[0], ORG[1], Z), v(ORG[0] + dir[0] * Ln * 0.5, ORG[1] + dir[1] * Ln * 0.5, Z), v(ORG[0] + dir[0] * Ln, ORG[1] + dir[1] * Ln, Z)]);
    m.fl.visible = g1 > 0.6;
    m.fl.scale.setScalar(0.135 * sm(0.6, 1, g1) * (1 + 0.06 * Math.sin(t * 4)));
    m.fl.position.set(ORG[0] + dir[0] * 0.385, ORG[1] + dir[1] * 0.385, 0.06);
    m.dots.visible = true;
    layBeads(m.dots, Array.from({ length: 22 }, (_, i) => v(ORG[0], ORG[1] + (i / 21) * 0.35, Z)), g2);
    m.sun.visible = g2 > 0.4;
    m.sun.position.set(ORG[0], ORG[1] + 0.405, 0.06);
    m.sun.scale.setScalar(Math.max(0.01, sm(0.4, 1, g2)));
    m.sun.rotation.z = t * 0.3;
    if (g3 > 0.02) m.arc.set(Array.from({ length: 14 }, (_, i) => { const a = (i / 13) * TH_ANGLE * g3; return v(ORG[0] + Math.sin(a) * 0.16, ORG[1] + Math.cos(a) * 0.16, Z); }));
  } else {
    // a short waggle with a near flower, then a long waggle that carries its flower farther and farther
    const a = sm(0.03 * D, 0.22 * D, t), b = sat((t - 0.3 * D) / (0.5 * D));
    const onLong = t > 0.28 * D;
    const L = LONG.len * b;
    x = onLong ? mix(SHORT.x, LONG.x, sm(0.24 * D, 0.31 * D, t)) : SHORT.x;
    y = onLong ? LONG.y0 + L : SHORT.y0 + SHORT.len * a;
    wag = onLong ? b > 0.01 && b < 0.995 : a < 0.98;
    head = 0;
    m.ref.set([v(SHORT.x, SHORT.y0, Z), v(SHORT.x, SHORT.y0 + SHORT.len * a * 0.5, Z), v(SHORT.x, SHORT.y0 + SHORT.len * a, Z)]);
    m.fl2.visible = a > 0.3;
    m.fl2.position.set(SHORT.x, SHORT.y0 + SHORT.len * a + 0.06 + (onLong ? 0 : 0.03), 0.06);
    m.trail.set([v(LONG.x, LONG.y0, Z), v(LONG.x, LONG.y0 + L * 0.5, Z), v(LONG.x, LONG.y0 + L, Z)]);
    m.fl.visible = onLong;
    m.fl.scale.setScalar(0.14);
    m.fl.position.set(LONG.x, LONG.y0 + L + 0.115, 0.06);
    m.fl.rotation.y = t * 0.5;
  }
  m.dancer.position.set(x + (wag ? 0.006 * shake * Math.cos(head) : 0), y + (wag ? 0.006 * shake * Math.sin(head) : 0), 0.04);
  m.dancer.rotation.z = head + (wag ? 0.3 * shake : 0);
  flapBee(m.dancer, t, wag ? 0.4 : 0.1);
  return <primitive object={m.g} />;
};
export const danceCam = (t: number, D: number, mode: string, seed: number): CamOut => {
  const u = sat(t / D), side = seed % 2 ? 1 : -1;
  const s = mode === "crowd" ? { x: 0, y: 0, d0: 2.0, d1: 1.35 } : mode === "dance" ? { x: 0, y: -0.045, d0: 1.12, d1: 0.94 } : mode === "angle" ? { x: 0.045, y: -0.005, d0: 1.3, d1: 1.2 } : { x: -0.025, y: 0.03, d0: 1.36, d1: 1.26 };
  const e = sm(0, 1, u), az = side * mix(0.2, 0.05, e), d = mix(s.d0, s.d1, e);
  const look = v(s.x, 1.0 + s.y, 0);
  const pos = v(s.x + Math.sin(az) * d, 1.0 + s.y - mix(0.16, 0.06, e), Math.cos(az) * d);
  return { pos, look, fov: 34, focus: pos.distanceTo(look) };
};
