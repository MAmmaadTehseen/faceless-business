// explain3d/bits.tsx: small shared parts for the 2026-12-14 subjects (pen, clock, planets, depth, gold, firefly, web, qanat).
import React from "react";
import * as THREE from "three";
import { CamOut, V3 } from "./look";
import { SetDef, h1, plane, sat, std } from "./lib";

export const v = (x: number, y: number, z = 0) => new THREE.Vector3(x, y, z);
export const mix = (a: number, b: number, t: number) => a + (b - a) * t;
export const mesh = (g: THREE.BufferGeometry, m: THREE.Material, p: V3 = [0, 0, 0], r: V3 = [0, 0, 0], s = 1) => {
  const o = new THREE.Mesh(g, m); o.position.set(...p); o.rotation.set(...r); o.scale.setScalar(s); o.castShadow = !m.transparent; o.receiveShadow = true; return o;
};
export const ball = (r: number, m: THREE.Material, x = 0, y = 0, z = 0, seg = 24) => mesh(new THREE.SphereGeometry(r, seg, Math.round(seg * 0.7)), m, [x, y, z]);
/** Round bar from a to b. */
export const rod = (a: THREE.Vector3, b: THREE.Vector3, r: number, m: THREE.Material, r1 = r, seg = 12) => {
  const d = b.clone().sub(a), o = new THREE.Mesh(new THREE.CylinderGeometry(r1, r, 1, seg), m); aim(o, a, b); o.castShadow = !m.transparent; o.receiveShadow = true; void d; return o;
};
/** Put a unit-high bar (from rod) between two points. */
export const aim = (o: THREE.Object3D, a: THREE.Vector3, b: THREE.Vector3) => {
  const d = b.clone().sub(a), l = Math.max(1e-5, d.length()); o.position.copy(a).addScaledVector(d, 0.5); o.quaternion.setFromUnitVectors(v(0, 1, 0), d.multiplyScalar(1 / l)); o.scale.y = l;
};
export const tube = (pts: THREE.Vector3[], r: number, m: THREE.Material, seg = 80, closed = false) => {
  const o = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts, closed), seg, r, 10, closed), m); o.castShadow = !m.transparent; o.receiveShadow = true; return o;
};
/** Show only the first k (0..1) of a tube's length. */
export const reveal = (o: THREE.Mesh, k: number) => { const n = o.geometry.index ? o.geometry.index.count : 0; o.geometry.setDrawRange(0, Math.floor((n * sat(k)) / 60) * 60); o.visible = k > 0.002; };
export const inst = (g: THREE.BufferGeometry, m: THREE.Material, n: number) => { const o = new THREE.InstancedMesh(g, m, n); o.frustumCulled = false; o.castShadow = !m.transparent; o.receiveShadow = true; return o; };
const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), E = new THREE.Euler(), PV = new THREE.Vector3(), SV = new THREE.Vector3();
export const put = (o: THREE.InstancedMesh, i: number, x: number, y: number, z: number, s: number | V3, r?: V3) => {
  const k = typeof s === "number" ? [s, s, s] : s; if (r) Q.setFromEuler(E.set(...r)); else Q.identity();
  o.setMatrixAt(i, M.compose(PV.set(x, y, z), Q, SV.set(Math.max(1e-5, k[0]), Math.max(1e-5, k[1]), Math.max(1e-5, k[2]))));
};
export const done = (...o: THREE.InstancedMesh[]) => { for (const x of o) { x.instanceMatrix.needsUpdate = true; if (x.instanceColor) x.instanceColor.needsUpdate = true; } };
export const glow = (c: string, k = 1) => new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k), toneMapped: true });
export const clear = (c: string, o: number, p: Partial<THREE.MeshPhysicalMaterialParameters> = {}) => new THREE.MeshPhysicalMaterial({ color: c, roughness: 0.08, transparent: true, opacity: o, side: THREE.DoubleSide, depthWrite: false, clearcoat: 1, ...p });
export const metal = (c: string, r = 0.28) => std(c, { metalness: 0.85, roughness: r });
/** Camera on a sphere around `look`. */
export const orb = (look: THREE.Vector3, d: number, el: number, az: number, fov = 38, floor = 0.12): CamOut => {
  const pos = look.clone().add(v(Math.sin(az) * Math.cos(el) * d, Math.sin(el) * d, Math.cos(az) * Math.cos(el) * d)); pos.y = Math.max(floor, pos.y); return { pos, look, fov, focus: d };
};
/** A plain coloured studio: curved wall and floor. */
export const studio = (g: THREE.Group, wall: string, floor: string, o: Partial<SetDef> = {}, size = 30, fy = 0): SetDef => {
  const w = new THREE.Mesh(new THREE.CylinderGeometry(size, size, size * 2.4, 48, 1, true), std(wall, { roughness: 0.95, side: THREE.BackSide })); w.position.y = 0; g.add(w);
  g.add(plane(size * 2.4, size * 2.4, std(floor, { roughness: 0.8 }), 0, fy, 0, -Math.PI / 2));
  return { group: g, hdr: "lab", bg: wall, exposure: 0.98, env: 0.6, tone: "neutral", sat: 1.1, con: 0.2, blur: 0.35, warm: 0.4, ao: false, key: { dir: [-0.5, 1, 0.7], int: 2.5, color: "#fff4e2" },
    slots: { work: { x: 0, z: 0, ry: 0 }, stand: [], path: [], thing: [0, 0, 0] }, subject: [0, 1, 0], cam: { dist: 8, height: 1, az: 0 }, ...o };
};
/** A value that moves in `n` quick steps (0..n) with a small overshoot. */
export const step = (x: number, len = 0.22) => { const i = Math.floor(x), u = sat((x - i) / len); return i - 1 + (u < 1 ? 1 - Math.pow(1 - u, 3) : 1); };
export const rnd = h1;
export type Comp<P> = React.FC<P>;
