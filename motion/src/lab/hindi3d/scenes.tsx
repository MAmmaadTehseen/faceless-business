// hindi3d/scenes.tsx: the shots of "why a house gecko does not fall off the wall" (2026-12-22), written by hand.
// Each shot builds its own small world once (build) and is then a pure function of time (frame).
//   dash    a tube-lit wall at night; the gecko runs up to the light and stops
//   belly   the gecko seen through a window pane from below: dry feet, no glue
//   foot    the camera dives onto one foot: striped toe pads
//   hairs   the forest of hairs under a pad      glow: one hair lit, then all of them
//   tips    one hair splitting into hundreds of flat tips
//   atoms   a tip closing on the wall until the wall's molecules pull it in
//   hang    upside down on the ceiling with weights hanging from it
//   peel    a toe curling up from its tip: grip gone
//   ask     the ceiling again; the gecko looks at us, slips and drops
import * as THREE from "three";
import { CamOut, V3 } from "../explain3d/look";
import { Lib, bx, canvasTex, h1, pbr, plane, sat, sm, std } from "../explain3d/lib";
import { ball, clear, done, glow, inst, metal, mix, put, rod, tube, v } from "../explain3d/bits";
import { Gecko, makeGecko, restAt, stickTo, toWorld } from "./gecko";

export type Frame = { cam: CamOut; key: { dir: V3; target: V3; int: number; color: string; span: number } };
export type ShotDef = {
  hdr: string; env: number; exposure: number; bg: string; fog?: [string, number, number];
  post: { blur?: number; bloom?: number; threshold?: number; warm?: number; ao?: boolean; aoRadius?: number; sat?: number; con?: number };
  build: (L: Lib, accent: string) => { g: THREE.Group } & Record<string, unknown>;
  frame: (m: never, t: number, D: number, vt: number) => Frame;
};
const cam = (pos: THREE.Vector3, look: THREE.Vector3, fov = 38): CamOut => ({ pos, look, fov, focus: pos.distanceTo(look) });
const drift = (p: THREE.Vector3, vt: number, k = 0.03) => p.add(v(Math.sin(vt * 0.7) * k, Math.sin(vt * 0.9 + 1) * k, Math.sin(vt * 0.5 + 2) * k));
const arr = (p: THREE.Vector3): V3 => [p.x, p.y, p.z];
const outQ = (u: number, p = 2.4) => 1 - Math.pow(1 - sat(u), p);
const back = (u: number) => { const x = sat(u), c = 1.70158; return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); };

// ------------------------------------------------------------------ the room: wall, ceiling, tube light, moths
const CEIL = 50, TUBE = v(2.5, 46.2, 1.15);
const mkMoth = (i: number) => {
  const m = new THREE.Group(), body = ball(1, std("#a8957c"), 0, 0, 0, 10); body.scale.set(0.17, 0.06, 0.06);
  const wm = std(i % 2 ? "#d9ccb6" : "#c9b89c", { side: THREE.DoubleSide, roughness: 0.9 });
  const wings = [-1, 1].map((s) => { const w = new THREE.Mesh(new THREE.CircleGeometry(0.24, 3), wm), p = new THREE.Group(); w.rotation.x = -Math.PI / 2; w.position.z = s * 0.14; p.add(w); m.add(p); return { p, s }; });
  m.add(body); return { m, wings };
};
const room = (L: Lib) => {
  const g = new THREE.Group();
  g.add(plane(90, 70, pbr(L, "wall_beige", 11, 9, { color: "#dbe6d6" }), 0, 26, 0));
  g.add(plane(90, 70, std("#e6e6de", { roughness: 0.95 }), 0, CEIL, 35, Math.PI / 2));
  g.add(plane(70, 70, pbr(L, "wall_beige", 9, 9, { color: "#cfdccc" }), -32, 26, 35, 0, Math.PI / 2));
  const white = std("#f1f1ea", { roughness: 0.5 }), grey = std("#cfcfc6", { roughness: 0.6 });
  g.add(bx(16.4, 1.0, 0.7, white, TUBE.x, TUBE.y - 0.5, 0.35), bx(0.5, 1.3, 1.6, white, TUBE.x - 7.8, TUBE.y - 0.65, 0.8), bx(0.5, 1.3, 1.6, white, TUBE.x + 7.8, TUBE.y - 0.65, 0.8));
  const tb = new THREE.Mesh(new THREE.CylinderGeometry(0.4, 0.4, 15.2, 20), glow("#f3f8ff", 3.2)); tb.rotation.z = Math.PI / 2; tb.position.copy(TUBE); g.add(tb);
  for (const dx of [-5, 0, 5]) { const l = new THREE.PointLight("#e6f0ff", 30, 90, 2); l.position.set(TUBE.x + dx, TUBE.y, 3.2); g.add(l); }
  g.add(bx(0.2, 12, 0.14, grey, TUBE.x + 8.4, TUBE.y - 12.5, 0.07));                                   // conduit down to the switches
  g.add(bx(2.8, 3.6, 0.3, white, TUBE.x + 8.4, TUBE.y - 16, 0.15));
  for (let i = 0; i < 4; i++) g.add(bx(0.36, 0.6, 0.12, grey, TUBE.x + 7.5 + i * 0.6, TUBE.y - 14.4, 0.36));
  const moths = Array.from({ length: 7 }, (_, i) => { const m = mkMoth(i); g.add(m.m); return m; });
  const fly = (vt: number) => moths.forEach(({ m, wings }, i) => {
    const a = vt * (0.9 + 0.35 * h1(i, 1)) + i * 1.7;
    m.position.set(TUBE.x + (3.2 + 2.6 * h1(i, 2)) * Math.cos(a), TUBE.y + 0.3 + 1.2 * Math.sin(a * 2.1 + i), 1.5 + 0.9 * Math.sin(a * 1.3 + i * 2));
    m.rotation.set(0.4 * Math.sin(a * 3), -a, 0.3);
    wings.forEach(({ p, s }) => { p.rotation.x = s * (0.15 + 0.95 * Math.abs(Math.sin(vt * 34 + i * 2))); });
  });
  return { g, fly };
};

// ------------------------------------------------------------------ dash: the hook
const dash: ShotDef = {
  hdr: "night", env: 0.22, exposure: 0.85, bg: "#1c2224", post: { blur: 0.5, bloom: 0.5, threshold: 1.0, warm: 0.2, ao: true, aoRadius: 0.25, sat: 1.05, con: 0.1 },
  build: (L) => {
    const r = room(L), gk = makeGecko(), O = v(0.2, 43.0, 0), F = v(0.3, 1, 0).normalize(), N = v(0, 0, 1);
    stickTo(gk.g, O, F, N); r.g.add(gk.g);
    return { g: r.g, fly: r.fly, gk, O, F, N };
  },
  frame: ((m: { fly: (t: number) => void; gk: Gecko; O: THREE.Vector3; F: THREE.Vector3; N: THREE.Vector3 }, t: number, _D: number, vt: number): Frame => {
    const run = outQ(t / 1.0), d = mix(-3.6, restAt(0), run), still = sm(0.85, 1.15, t);
    m.gk.set({ d, vt, wave: 1 - 0.85 * still, headYaw: 0.38 * sm(1.3, 1.8, t) - 0.2 * sm(2.6, 3.0, t), headPitch: 0.1 * still, tailSway: still, tailCurl: 0.25 * still });
    m.fly(vt);
    const look = m.O.clone().addScaledVector(m.F, 0.95), e = sm(0, 3, t);
    const pos = m.O.clone().addScaledVector(m.N, mix(4.7, 3.9, e)).add(v(mix(-1.7, -1.2, e), mix(-3.3, -2.7, e), 0));
    return { cam: cam(drift(pos, vt), look, 44), key: { dir: [0.35, 0.55, 0.75], target: arr(look), int: 1.3, color: "#eaf2ff", span: 5 } };
  }) as never,
};

// ------------------------------------------------------------------ belly + foot: through the window pane
const pane = () => {
  const g = new THREE.Group();
  const sky = new THREE.Mesh(new THREE.SphereGeometry(80, 32, 20), new THREE.MeshBasicMaterial({ side: THREE.BackSide, map: canvasTex(64, 256, (c) => {
    const q = c.createLinearGradient(0, 0, 0, 256); q.addColorStop(0, "#0b1030"); q.addColorStop(0.5, "#1d2a5c"); q.addColorStop(0.72, "#3b2a5e"); q.addColorStop(1, "#120a1e"); c.fillStyle = q; c.fillRect(0, 0, 64, 256); }) }));
  g.add(sky);
  const dot = canvasTex(64, 64, (c) => { const q = c.createRadialGradient(32, 32, 2, 32, 32, 31); q.addColorStop(0, "rgba(255,255,255,1)"); q.addColorStop(0.7, "rgba(255,255,255,0.75)"); q.addColorStop(1, "rgba(255,255,255,0)"); c.fillStyle = q; c.fillRect(0, 0, 64, 64); });
  const cols = ["#ffcf7a", "#ff9f6a", "#e879f9", "#8fd0ff", "#fff1c9"];
  for (let i = 0; i < 46; i++) {     // lights of the street behind, far out of focus
    const s = 0.9 + 2.2 * h1(i, 3), b = new THREE.Mesh(new THREE.PlaneGeometry(s, s), new THREE.MeshBasicMaterial({ map: dot, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, color: new THREE.Color(cols[i % 5]).multiplyScalar(0.5 + 0.9 * h1(i, 4)) }));
    b.position.set((h1(i, 1) - 0.5) * 34, (h1(i, 2) - 0.5) * 44, -16 - 22 * h1(i, 5)); g.add(b);
  }
  const glass = plane(30, 44, clear("#cfe6ff", 0.07, { roughness: 0.04 }), 0, 0, 0); glass.renderOrder = 3; g.add(glass);
  const wood = std("#3a2a20", { roughness: 0.7 });
  g.add(bx(30, 0.5, 0.5, wood, 0, 2.3, 0), bx(30, 0.5, 0.5, wood, 0, -4.4, 0), bx(0.5, 44, 0.5, wood, -1.05, -22, 0), bx(0.5, 44, 0.5, wood, 2.9, -22, 0));
  const gk = makeGecko(), O = v(0.15, -0.9, -0.002), F = v(-0.22, 1, 0).normalize(), N = v(0, 0, -1);
  stickTo(gk.g, O, F, N); g.add(gk.g);
  return { g, gk, O, F, N };
};
type PaneM = ReturnType<typeof pane>;
const belly: ShotDef = {
  hdr: "night", env: 0.5, exposure: 1.0, bg: "#141a3a", post: { blur: 1.3, bloom: 0.35, threshold: 1.1, warm: 0.6, ao: false, sat: 1.1, con: 0.12 },
  build: () => pane(),
  frame: ((m: PaneM, t: number, D: number, vt: number): Frame => {
    const d = -0.3 + 0.42 * t, pose = { d, vt, wave: 0.85, tailSway: 0.4 };
    m.gk.set(pose);
    const look = toWorld(m.gk.g, m.gk.mid(pose)), e = sm(0, 1, t / D);
    return { cam: cam(drift(look.clone().add(v(mix(0.5, 0.15, e), mix(-0.9, -0.5, e), mix(4.9, 4.1, e))), vt), look, 40), key: { dir: [0.3, 0.45, 1], target: arr(look), int: 2.4, color: "#fff1dc", span: 4 } };
  }) as never,
};
const foot: ShotDef = {
  ...belly, post: { ...belly.post, blur: 0.9 },
  frame: ((m: PaneM, t: number, D: number, vt: number): Frame => {
    const pose = { d: restAt(1), vt, wave: 0.2, tailSway: 0.4 };
    m.gk.set(pose);
    const f = toWorld(m.gk.g, m.gk.legs[1].foot.position.clone().add(v(0.05, 0, 0.03))), e = outQ(t / D, 2.2);
    const look = toWorld(m.gk.g, m.gk.mid(pose)).lerp(f, sm(0, 0.5, e));
    return { cam: cam(drift(look.clone().add(v(0.05, -0.1, mix(3.6, 0.62, e))), vt, 0.004), look, mix(40, 30, e)), key: { dir: [0.3, 0.45, 1], target: arr(look), int: 2.6, color: "#fff1dc", span: 2 } };
  }) as never,
};

// ------------------------------------------------------------------ hairs + glow: the forest under one toe pad
const NH = 5200;
const hairGeo = () => {
  const g = new THREE.CylinderGeometry(0.03, 0.085, 1, 6, 8); g.translate(0, 0.5, 0);
  const p = g.attributes.position as THREE.BufferAttribute;
  for (let i = 0; i < p.count; i++) { const y = p.getY(i); p.setX(i, p.getX(i) + 0.6 * y * y); }
  g.computeVertexNormals(); return g;
};
const hairAt = (i: number): [number, number, number] => { const ix = i % 80, iz = Math.floor(i / 80); return [-7 + (14 * (ix + h1(i, 1))) / 80, -5 + (10 * (iz + h1(i, 2))) / 65, 1.05 + 0.5 * h1(i, 3)]; };
const forest = (accent: string) => {
  const g = new THREE.Group();
  g.add(plane(60, 60, std("#d9a68f", { roughness: 0.8 }), 0, 0, 0, -Math.PI / 2));
  for (let k = -4; k <= 4; k++) { const r = bx(1.5, 0.12, 60, std("#e3b49d", { roughness: 0.8 }), k * 3.4, 0, 0); g.add(r); }
  const hairs = inst(hairGeo(), new THREE.MeshPhysicalMaterial({ color: "#ffffff", roughness: 0.38, sheen: 1, sheenColor: new THREE.Color("#fff0d0"), sheenRoughness: 0.4 }), NH);
  g.add(hairs);
  const rim = new THREE.PointLight(accent, 40, 30, 2); rim.position.set(6, 3, -5); g.add(rim);
  let star = 0, best = 9; for (let i = 0; i < NH; i++) { const [x, z] = hairAt(i), q = Math.hypot(x + 0.4, z - 0.3); if (q < best) { best = q; star = i; } }
  return { g, hairs, star, acc: new THREE.Color(accent) };
};
type ForestM = ReturnType<typeof forest>;
const BASE = new THREE.Color("#f0d3aa"), COL = new THREE.Color();
const sway = (m: ForestM, vt: number, lit: (i: number, x: number, z: number) => number) => {
  for (let i = 0; i < NH; i++) {
    const [x, z, hgt] = hairAt(i), k = lit(i, x, z);
    put(m.hairs, i, x, 0, z, [1, hgt, 1], [0, (h1(i, 4) - 0.5) * 0.8, 0.06 * Math.sin(vt * 1.7 + x * 0.6 + z * 0.4)]);
    if (k < 0) COL.copy(BASE).multiplyScalar(-k); else COL.copy(BASE).lerp(m.acc, 0.55 * k).multiplyScalar(1 + 3.2 * k);
    m.hairs.setColorAt(i, COL);
  }
  done(m.hairs);
};
const hairs: ShotDef = {
  hdr: "lab", env: 0.35, exposure: 1.0, bg: "#2a0f33", fog: ["#2a0f33", 6, 26], post: { blur: 1.5, bloom: 0.4, threshold: 1.1, warm: 0.5, ao: false, sat: 1.12, con: 0.14 },
  build: (_L, accent) => forest(accent),
  frame: ((m: ForestM, t: number, D: number, vt: number): Frame => {
    sway(m, vt, () => 0);
    const e = sm(0, 1, t / D), look = v(mix(0.5, 2.2, e), 0.75, 0);
    return { cam: cam(drift(v(mix(-6.0, -1.8, e), mix(2.9, 1.25, e), mix(4.6, 2.7, e)), vt, 0.02), look, 40), key: { dir: [-0.6, 0.75, -0.45], target: arr(look), int: 3.2, color: "#ffe4bd", span: 9 } };
  }) as never,
};
const glowShot: ShotDef = {
  ...hairs, post: { ...hairs.post, bloom: 0.75, threshold: 0.95, blur: 1.2 },
  frame: ((m: ForestM, t: number, D: number, vt: number): Frame => {
    const u = t / D, [sx, sz] = hairAt(m.star), R = 14 * sm(0.42, 0.95, u);
    sway(m, vt, (i, x, z) => { if (i === m.star) return 1; const q = Math.hypot(x - sx, z - sz); return q < R ? 0.55 + 0.45 * Math.sin(vt * 5 - q) ** 2 : -0.3; });
    const e = sm(0.38, 1, u), look = v(sx + 0.3, mix(0.8, 0.4, e), sz);
    return { cam: cam(drift(v(sx + mix(-2.3, -6.5, e), mix(1.4, 6.2, e), sz + mix(2.5, 7.5, e)), vt, 0.02), look, 40), key: { dir: [-0.6, 0.75, -0.45], target: arr(look), int: mix(1.4, 2.6, e), color: "#ffe4bd", span: 10 } };
  }) as never,
};

// ------------------------------------------------------------------ tips: one hair ends in hundreds of flat pads
const NB = 9, NT = 7;
const tipsBuild = (_L: Lib, accent: string) => {
  const g = new THREE.Group(), ker = new THREE.MeshPhysicalMaterial({ color: "#f3d9b2", roughness: 0.35, sheen: 1, sheenColor: new THREE.Color("#fff1d6") });
  const padM = new THREE.MeshPhysicalMaterial({ color: "#ffe9c4", roughness: 0.25, emissive: new THREE.Color(accent), emissiveIntensity: 0.25 });
  const far = inst(hairGeo(), std("#b98f76", { roughness: 0.6 }), 420);
  for (let i = 0; i < 420; i++) { const a = h1(i, 1) * 6.283, r = 5 + 16 * h1(i, 2); put(far, i, Math.cos(a) * r, -1, Math.sin(a) * r - 6, [2.4, 5 + 3 * h1(i, 3), 2.4], [0, h1(i, 4) * 6, 0]); }
  done(far); g.add(far);
  g.add(tube([v(-1.2, -1, 0), v(-0.9, 1, 0), v(-0.2, 3, 0), v(0.5, 4.3, 0)], 0.17, ker, 60));
  const top = new THREE.Group(); top.position.set(0.5, 4.3, 0); top.rotation.z = -0.45; g.add(top);
  const branches = Array.from({ length: NB }, (_, i) => {
    const b = new THREE.Group(), len = 0.95 + 0.35 * h1(i, 5);
    b.rotation.set(0, (i / NB) * 6.283 + 0.3, 0.3 + 0.55 * h1(i, 6), "YZX");
    b.add(rod(v(0, 0, 0), v(0, len, 0), 0.07, ker, 0.04, 8));
    const twigs = Array.from({ length: NT }, (_, j) => {
      const w = new THREE.Group(), l2 = 0.38 + 0.2 * h1(i * 9 + j, 7); w.position.set(0, len * (0.72 + 0.28 * (j / (NT - 1))), 0);
      w.rotation.set(0, (j / NT) * 6.283 + i, 0.5 + 0.5 * h1(i * 9 + j, 8), "YZX");
      w.add(rod(v(0, 0, 0), v(0, l2, 0), 0.028, ker, 0.014, 6));
      const pad = ball(1, padM, 0, l2 + 0.03, 0.02, 10); pad.scale.set(0.085, 0.014, 0.11); pad.rotation.x = 0.5; w.add(pad);
      b.add(w); return w;
    });
    top.add(b); return { b, twigs };
  });
  const l = new THREE.PointLight(accent, 14, 14, 2); l.position.set(2.5, 6.5, 2.5); g.add(l);
  return { g, branches };
};
const tips: ShotDef = {
  hdr: "lab", env: 0.4, exposure: 1.0, bg: "#2a0f33", fog: ["#2a0f33", 9, 34], post: { blur: 1.6, bloom: 0.45, threshold: 1.05, warm: 0.5, ao: false, sat: 1.12, con: 0.14 },
  build: tipsBuild,
  frame: ((m: ReturnType<typeof tipsBuild>, t: number, D: number, vt: number): Frame => {
    const u = t / D;
    m.branches.forEach(({ b, twigs }, i) => {
      b.scale.setScalar(Math.max(0.001, back((u - 0.12 - i * 0.03) / 0.22)));
      twigs.forEach((w, j) => w.scale.setScalar(Math.max(0.001, back((u - 0.4 - i * 0.025 - j * 0.02) / 0.2))));
    });
    const e = sm(0, 0.55, u), o = sm(0.3, 1, u), look = v(mix(-0.5, 0.9, e), mix(1.6, 5.0, e), 0), az = mix(-0.5, 0.35, o);
    return { cam: cam(drift(look.clone().add(v(Math.sin(az) * mix(7.6, 6.9, e), mix(0.2, 0.7, e), Math.cos(az) * mix(7.6, 6.9, e))), vt, 0.02), look, 38), key: { dir: [-0.5, 0.8, 0.5], target: arr(look), int: 3.0, color: "#ffe9c9", span: 6 } };
  }) as never,
};

// ------------------------------------------------------------------ atoms: the wall pulls the tip in
const AX = 6, AZ = 3, WX = 30, WZ = 16;
const atomsBuild = (_L: Lib, accent: string) => {
  const g = new THREE.Group();
  const wall = inst(new THREE.SphereGeometry(0.42, 18, 12), new THREE.MeshPhysicalMaterial({ color: "#ffffff", roughness: 0.3, clearcoat: 0.6 }), WX * WZ * 2);
  let n = 0; for (let k = 0; k < 2; k++) for (let i = 0; i < WX; i++) for (let j = 0; j < WZ; j++) put(wall, n++, (i - WX / 2 + 0.5 * k) * 0.8, -0.7 * k, (j - WZ / 2 + 0.5 * k) * 0.8, 1);
  done(wall); g.add(wall);
  const mkPad = () => {
    const p = new THREE.Group(), slab = ball(1, new THREE.MeshPhysicalMaterial({ color: "#f6cf8c", roughness: 0.3, transparent: true, opacity: 0.78, clearcoat: 1 }), 0, 0.42, 0, 28); slab.scale.set(2.7, 0.36, 1.45); slab.castShadow = true; p.add(slab);
    const at = inst(new THREE.SphereGeometry(0.34, 16, 10), new THREE.MeshPhysicalMaterial({ color: "#ffb74a", roughness: 0.3, clearcoat: 0.6 }), AX * AZ);
    for (let i = 0; i < AX; i++) for (let j = 0; j < AZ; j++) put(at, i * AZ + j, (i - (AX - 1) / 2) * 0.8, 0, (j - (AZ - 1) / 2) * 0.8, 1);
    done(at); p.add(at);
    p.add(tube([v(-1.9, 0.5, 0), v(-3.4, 1.5, 0), v(-5, 4.5, 0), v(-5.8, 10, 0)], 0.3, std("#eecb96", { roughness: 0.4 }), 40));
    g.add(p); return p;
  };
  const pads = [mkPad(), mkPad(), mkPad()];
  const lines = inst(new THREE.CylinderGeometry(0.035, 0.035, 1, 6), glow(accent, 3.5), AX * AZ);
  g.add(lines);
  const light = new THREE.PointLight(accent, 0, 16, 2); light.position.set(2.5, 0.6, 1.5); g.add(light);
  return { g, wall, pads, lines, light, acc: new THREE.Color(accent) };
};
const atoms: ShotDef = {
  hdr: "lab", env: 0.45, exposure: 1.0, bg: "#160a22", fog: ["#160a22", 10, 36], post: { blur: 1.2, bloom: 0.7, threshold: 0.95, warm: 0.3, ao: false, sat: 1.15, con: 0.14 },
  build: atomsBuild,
  frame: ((m: ReturnType<typeof atomsBuild>, t: number, D: number, vt: number): Frame => {
    const u = t / D, fallU = sm(0.05, 0.5, u), snap = sm(0.5, 0.62, u);
    // the tip floats down, then the last gap closes fast: it is pulled
    const gap = mix(mix(4.2, 1.35, fallU), 0.78, snap) + (snap >= 1 ? 0.05 * Math.exp(-(u - 0.62) * 30) * Math.sin((u - 0.62) * 90) : 0);
    m.pads[0].position.set(0, gap, 0); m.pads[0].rotation.set(0, 0, mix(0.34, 0, sm(0.25, 0.62, u)));
    m.pads.slice(1).forEach((p, k) => { const s = sm(0.6 + k * 0.1, 0.78 + k * 0.1, u); p.position.set(k ? -8.6 : -6.8, mix(7, 0.78, s * s), k ? 4.6 : -4.4); p.rotation.set(0, 0.4 - 0.8 * k, mix(0.3, 0, s)); });
    const pull = sm(2.1, 0.8, gap), c = new THREE.Color();
    for (let i = 0; i < AX; i++) for (let j = 0; j < AZ; j++) {
      const k = i * AZ + j, x = (i - (AX - 1) / 2) * 0.8, z = (j - (AZ - 1) / 2) * 0.8, tw = 0.6 + 0.4 * Math.sin(vt * 9 + k * 1.3), len = Math.max(0.01, gap - 0.5);
      put(m.lines, k, x, len / 2 + 0.25, z, [Math.max(0.01, pull * tw * 1.6), len, Math.max(0.01, pull * tw * 1.6)]);
    }
    done(m.lines);
    for (let n = 0; n < WX * WZ * 2; n++) {
      const top = n < WX * WZ, i = Math.floor((top ? n : n - WX * WZ) / WZ), j = (top ? n : n - WX * WZ) % WZ, x = (i - WX / 2) * 0.8, z = (j - WZ / 2) * 0.8;
      const under = top && Math.abs(x) < 2.6 && Math.abs(z) < 1.4 ? pull : 0;
      c.set(top ? "#9fb6d6" : "#6f86a8").lerp(m.acc, 0.6 * under).multiplyScalar(1 + 1.6 * under); m.wall.setColorAt(n, c);
    }
    if (m.wall.instanceColor) m.wall.instanceColor.needsUpdate = true;
    m.light.intensity = 26 * pull;
    const e = sm(0, 1, u), look = v(0, mix(1.6, 0.7, e), 0);
    return { cam: cam(drift(v(mix(10.5, 8.2, e), mix(2.8, 1.5, e), mix(3.2, 1.8, e)), vt, 0.03), look, 36), key: { dir: [-0.4, 1, 0.55], target: arr(look), int: 2.4, color: "#fff1dc", span: 12 } };
  }) as never,
};

// ------------------------------------------------------------------ hang: weights under the ceiling
const hangBuild = (L: Lib, accent: string) => {
  const r = room(L), gk = makeGecko(), O = v(-6, CEIL, 9), F = v(1, 0, 0.25).normalize(), N = v(0, -1, 0);
  stickTo(gk.g, O, F, N); r.g.add(gk.g);
  const strap = new THREE.Mesh(new THREE.TorusGeometry(0.125, 0.02, 8, 28), std("#2a2a30", { roughness: 0.5 })); r.g.add(strap);
  const line = rod(v(0, 0, 0), v(0, 1, 0), 0.012, std("#d8d8d8", { roughness: 0.4 })); r.g.add(line);
  const brass = metal("#d3a94e", 0.3);
  const ws = Array.from({ length: 5 }, () => { const w = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.34, 0.2, 28), brass); w.castShadow = true; r.g.add(w); return w; });
  const hook = ball(0.05, brass, 0, 0, 0, 12); r.g.add(hook);
  const fill = new THREE.PointLight("#ffe7c4", 18, 16, 2); fill.position.set(-4.5, CEIL - 3.2, 12); r.g.add(fill);
  const rim = new THREE.PointLight(accent, 6, 12, 2); rim.position.set(-8.5, CEIL - 1.5, 7); r.g.add(rim);
  return { g: r.g, fly: r.fly, gk, O, F, N, strap, line, ws, hook };
};
const hang: ShotDef = {
  hdr: "night", env: 0.3, exposure: 0.95, bg: "#1c2224", post: { blur: 0.8, bloom: 0.4, threshold: 1.05, warm: 0.4, ao: true, aoRadius: 0.25, sat: 1.06, con: 0.1 },
  build: hangBuild,
  frame: ((m: ReturnType<typeof hangBuild>, t: number, D: number, vt: number): Frame => {
    const each = Math.min(0.55, (D - 0.5) / 5), on = (k: number) => sat((t - 0.25 - k * each) / 0.16), load = [0, 1, 2, 3, 4].reduce((a, k) => a + on(k), 0) / 5;
    const jolt = [0, 1, 2, 3, 4].reduce((a, k) => { const q = t - 0.25 - k * each - 0.16; return a + (q > 0 ? Math.exp(-q * 7) * Math.sin(q * 26) : 0); }, 0);
    const pose = { d: restAt(0), vt, wave: 0, squash: 0.5 * load, tailCurl: -0.5 * load, tailSway: 0.5, headYaw: 0.3 * Math.sin(vt * 0.8) };
    m.gk.set(pose); m.fly(vt);
    const belt = toWorld(m.gk.g, m.gk.mid(pose).setY(0.085));
    m.strap.position.copy(belt); m.strap.rotation.set(0, Math.PI / 2 + Math.atan2(m.F.z, m.F.x) * -1, 0); m.strap.scale.set(1.05, 0.75, 1);
    const top = belt.clone().add(v(0, -0.09, 0)), drop = 1.1 + 0.12 * load + 0.03 * jolt, bot = top.clone().add(v(0.03 * Math.sin(vt * 1.3), -drop, 0.02 * Math.cos(vt * 1.1)));
    m.line.position.copy(top).lerp(bot, 0.5); m.line.scale.set(1, drop, 1); m.line.quaternion.setFromUnitVectors(v(0, 1, 0), top.clone().sub(bot).normalize());
    m.hook.position.copy(bot);
    m.ws.forEach((w, k) => { const s = on(k); w.visible = s > 0; w.position.copy(bot).add(v(0, -0.14 - k * 0.215 - (1 - back(s)) * 0.9, 0)); w.scale.setScalar(0.4 + 0.6 * back(s)); });
    const e = sm(0, 1, t / D), look = belt.clone().add(v(0.15, -0.75, 0));
    return { cam: cam(drift(look.clone().add(v(mix(1.6, 1.0, e), mix(-2.3, -1.9, e), mix(4.9, 4.2, e))), vt, 0.02), look, 40), key: { dir: [0.5, -0.25, 0.8], target: arr(look), int: 1.5, color: "#eef3ff", span: 4 } };
  }) as never,
};

// ------------------------------------------------------------------ peel: the toe lets go from its tip
const SEG = 11;
const peelBuild = (_L: Lib, accent: string) => {
  const g = new THREE.Group();
  g.add(plane(80, 80, new THREE.MeshPhysicalMaterial({ color: "#dfe7da", roughness: 0.35, clearcoat: 0.4 }), 0, 0, 0, -Math.PI / 2));
  const skin = new THREE.MeshPhysicalMaterial({ color: "#d9b79c", roughness: 0.55, sheen: 0.6, sheenColor: new THREE.Color("#ffdcc8") }), ker = std("#f6e3c4", { roughness: 0.4 });
  const segs: { j: THREE.Group; grip: THREE.Mesh }[] = [];
  let parent: THREE.Object3D = g;
  for (let i = 0; i < SEG; i++) {
    const j = new THREE.Group(), w = i < 3 ? 0.3 + i * 0.07 : 0.52 - Math.max(0, i - 8) * 0.1;
    j.position.set(i === 0 ? -2.6 : 0.5, i === 0 ? 0.42 : 0, 0);
    const b = ball(1, skin, 0.25, 0.02, 0, 18); b.scale.set(0.36, 0.2 + (i < 3 ? 0.04 : 0), w); j.add(b);
    for (let k = 0; k < 9; k++) { const x = 0.03 + 0.055 * k, z = (h1(i * 9 + k, 1) - 0.5) * w * 1.5; j.add(rod(v(x, -0.12, z), v(x + 0.13, -0.4, z), 0.014, ker, 0.007, 5)); }
    const grip = new THREE.Mesh(new THREE.PlaneGeometry(0.5, w * 1.9), new THREE.MeshBasicMaterial({ color: new THREE.Color(accent).multiplyScalar(2.6), transparent: true, opacity: 0.9, depthWrite: false, blending: THREE.AdditiveBlending }));
    grip.rotation.x = -Math.PI / 2; g.add(grip);
    parent.add(j); parent = j; segs.push({ j, grip });
  }
  const leg = tube([v(-2.6, 0.5, 0), v(-4, 1.0, 0.2), v(-6, 2.6, 0.8), v(-8, 5.5, 2)], 0.3, skin, 40); g.add(leg);
  const l = new THREE.PointLight(accent, 10, 12, 2); l.position.set(1, 1.6, 3); g.add(l);
  return { g, segs };
};
const peel: ShotDef = {
  hdr: "lab", env: 0.55, exposure: 1.0, bg: "#20122c", fog: ["#20122c", 12, 40], post: { blur: 1.1, bloom: 0.6, threshold: 0.95, warm: 0.5, ao: true, aoRadius: 0.2, sat: 1.1, con: 0.12 },
  build: peelBuild,
  frame: ((m: ReturnType<typeof peelBuild>, t: number, D: number, vt: number): Frame => {
    const u = t / D, c = sm(0.3, 0.8, u), wp = v();
    m.segs.forEach(({ j, grip }, i) => {
      const k = i < 2 ? 0 : sm(0, 1, c * (SEG + 2) - (SEG - 1 - i) * 1.0);       // the tip (last) goes first
      j.rotation.z = (i < 2 ? 0 : 0.15) * k;
      j.updateWorldMatrix(true, false); wp.set(0.25, 0, 0).applyMatrix4(j.matrixWorld);
      grip.position.set(wp.x, 0.012, wp.z); grip.visible = i >= 2;
      (grip.material as THREE.MeshBasicMaterial).opacity = 0.85 * sat(1 - (wp.y - 0.42) / 0.12) * (0.75 + 0.25 * Math.sin(vt * 7 + i));
    });
    const e = sm(0, 1, u), look = v(mix(1.0, 1.6, e), mix(0.5, 1.1, e), 0);
    return { cam: cam(drift(v(mix(7.0, 6.2, e), mix(1.5, 1.9, e), mix(4.8, 3.8, e)), vt, 0.02), look, 36), key: { dir: [-0.5, 0.9, 0.6], target: arr(look), int: 2.6, color: "#fff0dc", span: 8 } };
  }) as never,
};

// ------------------------------------------------------------------ ask: it looks at us, slips, and drops
const askBuild = (L: Lib, accent: string) => {
  const r = room(L), gk = makeGecko(), O = v(-6, CEIL, 9), F = v(0.2, 0, 1).normalize(), N = v(0, -1, 0);
  r.g.add(gk.g);
  const fill = new THREE.PointLight("#ffe7c4", 18, 16, 2); fill.position.set(-5, CEIL - 3.4, 13); r.g.add(fill);
  const rim = new THREE.PointLight(accent, 6, 12, 2); rim.position.set(-9, CEIL - 1.5, 8); r.g.add(rim);
  return { g: r.g, fly: r.fly, gk, O, F, N };
};
const ask: ShotDef = {
  ...hang, build: askBuild,
  frame: ((m: ReturnType<typeof askBuild>, t: number, D: number, vt: number): Frame => {
    const slip = sm(D - 1.25, D - 1.05, t), go = Math.max(0, t - (D - 0.62)), fall = 34 * go * go, all = sat(go / 0.08);
    const pose = { d: restAt(0), vt, wave: 0, tailSway: 1, tailCurl: 0.3 * Math.sin(vt * 1.1), headYaw: 0.25 * Math.sin(vt * 0.9), headPitch: 0.25 * sm(0.3, 0.9, t),
      free: [Math.max(slip, all), all, all, all] };
    m.gk.set(pose);
    const tum = go * 5, Fq = m.F.clone().applyAxisAngle(v(1, 0, 0), tum * 0.6), Nq = m.N.clone().applyAxisAngle(v(1, 0, 0), tum * 0.6);
    stickTo(m.gk.g, m.O.clone().add(v(0, -fall, 0.5 * go)), Fq, Nq); m.fly(vt);
    const look = m.O.clone().add(v(0.05, -0.25 - Math.min(fall, 1.6) * 0.5, 0.35)), e = sm(0, 1, t / D);
    return { cam: cam(drift(look.clone().add(v(mix(0.9, 0.5, e), mix(-3.3, -3.0, e), mix(2.5, 2.1, e))), vt, 0.02), look, 40), key: { dir: [0.4, -0.3, 0.85], target: arr(look), int: 1.6, color: "#eef3ff", span: 4 } };
  }) as never,
};

export const SHOTS: Record<string, ShotDef> = { dash, belly, foot, hairs, glow: glowShot, tips, atoms, hang, peel, ask };
