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
//   ask     the ceiling again; the gecko looks at us, slips and lands flat on the lens
import * as THREE from "three";
import { CamOut, V3 } from "../explain3d/look";
import { Lib, bx, canvasTex, h1, pbr, plane, sat, sm, std } from "../explain3d/lib";
import { ball, clear, done, glow, inst, metal, mix, put, rod, tube, v } from "../explain3d/bits";
import { Gecko, basisQ, makeGecko, restAt, stickQ, stickTo, toWorld } from "./gecko";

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

// ------------------------------------------------------------------ the room: a green wall at night, one tube light, moths
const CEIL = 50, TUBE = v(2.5, 46.2, 0.5), WALL = "#5fc4a8";
const mkMoth = (i: number) => {
  const m = new THREE.Group(), body = ball(1, std("#a8957c"), 0, 0, 0, 10); body.scale.set(0.13, 0.045, 0.045);
  const wm = std(i % 2 ? "#e6dcc8" : "#d2c3a6", { side: THREE.DoubleSide, roughness: 0.9 });
  const wings = [-1, 1].map((s) => { const w = new THREE.Mesh(new THREE.CircleGeometry(0.19, 3), wm), p = new THREE.Group(); w.rotation.x = -Math.PI / 2; w.position.z = s * 0.11; p.add(w); m.add(p); return { p, s }; });
  m.add(body); return { m, wings };
};
const room = (L: Lib, mothAt = v(1.7, 46.0, 0)) => {
  const g = new THREE.Group();
  g.add(plane(90, 70, pbr(L, "wall_beige", 11, 9, { color: WALL }), 0, 26, 0));
  g.add(plane(90, 70, pbr(L, "wall_beige", 11, 9, { color: "#d5dcd8" }), 0, CEIL, 35, Math.PI / 2));
  g.add(plane(70, 70, pbr(L, "wall_beige", 9, 9, { color: WALL }), -32, 26, 35, 0, Math.PI / 2));
  const white = std("#f1f1ea", { roughness: 0.5 }), grey = std("#cfcfc6", { roughness: 0.6 });
  g.add(bx(90, 0.4, 0.28, white, 0, CEIL - 0.4, 0.14));                                                   // the border under the ceiling
  g.add(bx(15.9, 0.42, 0.3, white, TUBE.x, TUBE.y - 0.21, 0.15), bx(0.34, 0.62, 0.66, white, TUBE.x - 7.75, TUBE.y - 0.31, 0.33), bx(0.34, 0.62, 0.66, white, TUBE.x + 7.75, TUBE.y - 0.31, 0.33));
  const tb = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.2, 15.1, 20), glow("#f3f8ff", 2.6)); tb.rotation.z = Math.PI / 2; tb.position.copy(TUBE); g.add(tb);
  for (const dx of [-6, -3, 0, 3, 6]) { const l = new THREE.PointLight("#e9f1ff", 3.6, 70, 2); l.position.set(TUBE.x + dx, TUBE.y, 1.7); g.add(l); }
  g.add(bx(0.13, 14, 0.09, white, TUBE.x + 0.55, TUBE.y - 14.2, 0.045));                                // cable casing down to the switches
  for (let k = 0; k < 6; k++) g.add(bx(0.19, 0.05, 0.1, grey, TUBE.x + 0.55, TUBE.y - 1.4 - k * 2.2, 0.05));
  g.add(bx(2.4, 3.2, 0.3, white, TUBE.x + 0.55, TUBE.y - 17.4, 0.15));
  const moths = Array.from({ length: 6 }, (_, i) => { const m = mkMoth(i); g.add(m.m); return m; });
  const fly = (vt: number) => moths.forEach(({ m, wings }, i) => {
    const a = vt * (1.3 + 0.5 * h1(i, 1)) + i * 1.7;
    m.position.set(mothAt.x + (0.5 + 1.2 * h1(i, 2)) * Math.cos(a), mothAt.y + 0.15 + 0.55 * Math.sin(a * 2.1 + i), 0.75 + 0.5 * Math.sin(a * 1.3 + i * 2));
    m.rotation.set(0.4 * Math.sin(a * 3), -a, 0.3);
    wings.forEach(({ p, s }) => { p.rotation.x = s * (0.15 + 0.95 * Math.abs(Math.sin(vt * 34 + i * 2))); });
  });
  return { g, fly };
};
const NIGHT = { hdr: "night", env: 0.12, exposure: 1.0, bg: "#0c1315" };

// ------------------------------------------------------------------ dash: the hook
const dash: ShotDef = {
  ...NIGHT, post: { blur: 0.6, bloom: 0.22, threshold: 1.1, warm: 0.3, ao: true, aoRadius: 0.25, sat: 1.16, con: 0.2 },
  build: (L) => {
    const r = room(L), gk = makeGecko(), O = v(1.2, 44.4, 0), F = v(0.26, 0.97, 0).normalize(), N = v(0, 0, 1);
    stickTo(gk.g, O, F, N); r.g.add(gk.g);
    return { g: r.g, fly: r.fly, gk, O, F, N };
  },
  frame: ((m: { fly: (t: number) => void; gk: Gecko; O: THREE.Vector3; F: THREE.Vector3; N: THREE.Vector3 }, t: number, _D: number, vt: number): Frame => {
    const run = outQ(t / 0.9), d = mix(-3.2, restAt(0), run), still = sm(0.75, 1.05, t);
    m.gk.set({ d, vt, wave: 1 - 0.85 * still, headYaw: 0.4 * sm(1.2, 1.6, t) - 0.3 * sm(2.2, 2.6, t), headPitch: 0.12 * still, tailSway: still, tailCurl: 0.25 * still });
    m.fly(vt);
    const look = v(1.27, 44.62, 0), e = sm(0, 2.4, t);
    const pos = look.clone().add(v(mix(-0.9, -0.65, e), mix(-1.4, -1.15, e), mix(4.7, 4.0, e)));
    return { cam: cam(drift(pos, vt, 0.02), look, 42), key: { dir: [0.2, 0.8, 0.55], target: arr(look), int: 2.5, color: "#f2f6ff", span: 5 } };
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
  hdr: "night", env: 0.5, exposure: 1.0, bg: "#141a3a", post: { blur: 1.3, bloom: 0.35, threshold: 1.1, warm: 0.6, ao: false, sat: 1.1, con: 0.14 },
  build: () => pane(),
  frame: ((m: PaneM, t: number, D: number, vt: number): Frame => {
    const d = -0.3 + 0.42 * t, pose = { d, vt, wave: 0.85, tailSway: 0.4 };
    m.gk.set(pose);
    const look = toWorld(m.gk.g, m.gk.mid(pose)).add(v(0, 0.1, 0)), e = sm(0, 1, t / D);
    return { cam: cam(drift(look.clone().add(v(mix(0.5, 0.15, e), mix(-0.9, -0.5, e), mix(4.9, 4.1, e))), vt), look, 40), key: { dir: [0.3, 0.45, 1], target: arr(look), int: 2.1, color: "#fff1dc", span: 4 } };
  }) as never,
};
const foot: ShotDef = {
  ...belly, post: { ...belly.post, blur: 0.9 },
  frame: ((m: PaneM, t: number, D: number, vt: number): Frame => {
    const pose = { d: restAt(1), vt, wave: 0.2, tailSway: 0.4 };
    m.gk.set(pose);
    const f = toWorld(m.gk.g, m.gk.legs[1].foot.position.clone().add(v(0.05, 0, 0.03))), e = outQ(t / D, 2.2);
    const look = toWorld(m.gk.g, m.gk.mid(pose)).lerp(f, sm(0, 0.5, e));
    return { cam: cam(drift(look.clone().add(v(0.05, -0.1, mix(3.6, 0.62, e))), vt, 0.004), look, mix(40, 30, e)), key: { dir: [0.3, 0.45, 1], target: arr(look), int: 2.3, color: "#fff1dc", span: 2 } };
  }) as never,
};

// ------------------------------------------------------------------ hairs + glow: the forest under one toe pad
const NH = 5200;
const hairGeo = () => {
  const g = new THREE.CylinderGeometry(0.026, 0.08, 1, 6, 8); g.translate(0, 0.5, 0);
  const p = g.attributes.position as THREE.BufferAttribute;
  for (let i = 0; i < p.count; i++) { const y = p.getY(i); p.setX(i, p.getX(i) + 0.6 * y * y); }
  g.computeVertexNormals(); return g;
};
const hairAt = (i: number): [number, number, number] => { const ix = i % 80, iz = Math.floor(i / 80); return [-7 + (14 * (ix + h1(i, 1))) / 80, -5 + (10 * (iz + h1(i, 2))) / 65, 1.05 + 0.5 * h1(i, 3)]; };
const forest = (accent: string) => {
  const g = new THREE.Group();
  g.add(plane(60, 60, std("#c98f7a", { roughness: 0.8 }), 0, 0, 0, -Math.PI / 2));
  for (let k = -4; k <= 4; k++) { const r = bx(1.5, 0.12, 60, std("#d9a28c", { roughness: 0.8 }), k * 3.4, 0, 0); g.add(r); }
  const hairs = inst(hairGeo(), new THREE.MeshPhysicalMaterial({ color: "#ffffff", roughness: 0.38, sheen: 1, sheenColor: new THREE.Color("#fff0d0"), sheenRoughness: 0.4 }), NH);
  g.add(hairs);
  const rim = new THREE.PointLight(accent, 40, 30, 2); rim.position.set(6, 3, -5); g.add(rim);
  let star = 0, best = 9; for (let i = 0; i < NH; i++) { const [x, z] = hairAt(i), q = Math.hypot(x + 0.4, z - 0.3); if (q < best) { best = q; star = i; } }
  return { g, hairs, star, acc: new THREE.Color(accent) };
};
type ForestM = ReturnType<typeof forest>;
const BASE = new THREE.Color("#f0d3aa"), COL = new THREE.Color();
const sway = (m: ForestM, vt: number, lit: (i: number, x: number, z: number) => number, big = -1) => {
  for (let i = 0; i < NH; i++) {
    const [x, z, hgt] = hairAt(i), k = lit(i, x, z), s = i === big ? 1.5 : 1;
    put(m.hairs, i, x, 0, z, [s, hgt * (i === big ? 1.3 : 1), s], [0, (h1(i, 4) - 0.5) * 0.8, 0.06 * Math.sin(vt * 1.7 + x * 0.6 + z * 0.4)]);
    if (k < 0) COL.copy(BASE).multiplyScalar(-k); else COL.copy(BASE).lerp(m.acc, 0.6 * k).multiplyScalar(1 + 1.3 * k);
    m.hairs.setColorAt(i, COL);
  }
  done(m.hairs);
};
const MICRO = "#220c2b";
const hairs: ShotDef = {
  hdr: "lab", env: 0.35, exposure: 1.0, bg: MICRO, fog: [MICRO, 8, 30], post: { blur: 1.3, bloom: 0.4, threshold: 1.1, warm: 0.5, ao: false, sat: 1.12, con: 0.14 },
  build: (_L, accent) => forest(accent),
  frame: ((m: ForestM, t: number, D: number, vt: number): Frame => {
    sway(m, vt, () => 0);
    const e = sm(0, 1, t / D), look = v(mix(0, 0.3, e), mix(0.9, 1.2, e), mix(0, 3.4, e));       // stay outside the field, end low at its edge
    return { cam: cam(drift(v(mix(-5.5, -1.4, e), mix(4.4, 1.9, e), mix(11, 6.9, e)), vt, 0.02), look, 40), key: { dir: [-0.6, 0.75, -0.45], target: arr(look), int: 3.2, color: "#ffe4bd", span: 9 } };
  }) as never,
};
const glowShot: ShotDef = {
  ...hairs, post: { ...hairs.post, bloom: 0.5, threshold: 1.0, blur: 1.0 },
  frame: ((m: ForestM, t: number, D: number, vt: number): Frame => {
    const u = t / D, [sx, sz] = hairAt(m.star), R = 16 * sm(0.45, 0.95, u);
    sway(m, vt, (i, x, z) => { if (i === m.star) return 1; const q = Math.hypot(x - sx, z - sz); return q < R ? 0.5 + 0.5 * Math.sin(vt * 5 - q) ** 2 : -0.35; }, m.star);
    const e = sm(0.4, 1, u), look = v(sx + mix(0.5, 0, e), mix(1.35, 0.6, e), sz + mix(0, 0.5, e));   // from above: one lit hair, then the whole field
    return { cam: cam(drift(v(sx + mix(0.9, -1.5, e), mix(3.1, 9.5, e), sz + mix(2.7, 11.5, e)), vt, 0.02), look, 40), key: { dir: [-0.6, 0.75, -0.45], target: arr(look), int: mix(1.6, 2.4, e), color: "#ffe4bd", span: 10 } };
  }) as never,
};

// ------------------------------------------------------------------ tips: one hair ends in hundreds of flat pads
const NB = 7, NT = 5, NW = 3;
const tipsBuild = (_L: Lib, accent: string) => {
  const g = new THREE.Group(), ker = new THREE.MeshPhysicalMaterial({ color: "#f0cf9c", roughness: 0.4, sheen: 1, sheenColor: new THREE.Color("#fff1d6") });
  const padM = new THREE.MeshPhysicalMaterial({ color: "#ffe6bd", roughness: 0.3, emissive: new THREE.Color(accent), emissiveIntensity: 0.35 });
  const far = inst(hairGeo(), std("#5a3550", { roughness: 0.7 }), 260);                           // other hairs, far behind only
  for (let i = 0; i < 260; i++) put(far, i, (h1(i, 1) - 0.5) * 44, -4, -7 - 18 * h1(i, 2), [2.2, 7 + 4 * h1(i, 3), 2.2], [0, h1(i, 4) * 6, 0]);
  done(far); g.add(far);
  g.add(tube([v(-2.2, -4.5, 0.3), v(-1.5, -2, 0.1), v(-0.6, 0.4, 0), v(0, 2, 0)], 0.2, ker, 60), ball(0.2, ker, 0, 2, 0, 16));
  const top = new THREE.Group(); top.position.set(0, 2, 0); top.rotation.z = -0.36; g.add(top);
  const branches = Array.from({ length: NB }, (_, i) => {
    const b = new THREE.Group(), len = 1.25 + 0.4 * h1(i, 5);
    b.rotation.set(0, (i / NB) * 6.283 + 0.3, 0.22 + 0.5 * h1(i, 6), "YZX");
    b.add(rod(v(0, 0, 0), v(0, len, 0), 0.085, ker, 0.045, 8));
    const twigs = Array.from({ length: NT }, (_, j) => {
      const w = new THREE.Group(), l2 = 0.6 + 0.25 * h1(i * 9 + j, 7); w.position.set(0, len * (0.6 + 0.4 * (j / (NT - 1))), 0);
      w.rotation.set(0, (j / NT) * 6.283 + i, 0.35 + 0.5 * h1(i * 9 + j, 8), "YZX");
      w.add(rod(v(0, 0, 0), v(0, l2, 0), 0.04, ker, 0.02, 6));
      const ends = Array.from({ length: NW }, (_, k) => {
        const q = new THREE.Group(), l3 = 0.28 + 0.12 * h1(i * 81 + j * 9 + k, 9); q.position.set(0, l2 * (0.7 + 0.3 * (k / (NW - 1))), 0);
        q.rotation.set(0, (k / NW) * 6.283 + j, 0.4 + 0.5 * h1(i * 81 + j * 9 + k, 10), "YZX");
        q.add(rod(v(0, 0, 0), v(0, l3, 0), 0.018, ker, 0.01, 5));
        const pad = ball(1, padM, 0.035, l3 + 0.012, 0, 12); pad.scale.set(0.095, 0.014, 0.08); pad.rotation.z = -0.6; q.add(pad);
        w.add(q); return q;
      });
      b.add(w); return { w, ends };
    });
    top.add(b); return { b, twigs };
  });
  const l = new THREE.PointLight(accent, 30, 22, 2); l.position.set(2.8, 5.2, -3); g.add(l);
  return { g, top, branches };
};
const tips: ShotDef = {
  hdr: "lab", env: 0.4, exposure: 1.0, bg: MICRO, fog: [MICRO, 12, 40], post: { blur: 1.2, bloom: 0.4, threshold: 1.05, warm: 0.5, ao: false, sat: 1.12, con: 0.14 },
  build: tipsBuild,
  frame: ((m: ReturnType<typeof tipsBuild>, t: number, D: number, vt: number): Frame => {
    const u = t / D, pop = (x: number) => Math.max(0.001, back(x));
    m.top.rotation.x = 0.04 * Math.sin(vt * 1.3);
    m.branches.forEach(({ b, twigs }, i) => {
      b.scale.setScalar(pop((u - 0.04 - i * 0.02) / 0.2));
      twigs.forEach(({ w, ends }, j) => {
        w.scale.setScalar(pop((u - 0.22 - i * 0.015 - j * 0.012) / 0.18));
        ends.forEach((q, k) => q.scale.setScalar(pop((u - 0.42 - i * 0.012 - j * 0.01 - k * 0.01) / 0.16)));
      });
    });
    const e = sm(0.02, 0.6, u), look = v(mix(0, 0.45, e), mix(2.2, 3.5, e), 0), az = mix(-0.45, 0.3, sm(0, 1, u)), d = mix(5.2, 9.0, e);
    return { cam: cam(drift(look.clone().add(v(Math.sin(az) * d, mix(0.3, 0.9, e), Math.cos(az) * d)), vt, 0.02), look, 38), key: { dir: [-0.5, 0.8, 0.5], target: arr(look), int: 3.0, color: "#ffe9c9", span: 6 } };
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
  const lines = inst(new THREE.CylinderGeometry(0.035, 0.035, 1, 6), glow(accent, 2.0), AX * AZ);
  g.add(lines);
  const light = new THREE.PointLight(accent, 0, 16, 2); light.position.set(2.5, 0.6, 1.5); g.add(light);
  return { g, wall, pads, lines, light, acc: new THREE.Color(accent) };
};
const atoms: ShotDef = {
  hdr: "lab", env: 0.45, exposure: 1.0, bg: "#160a22", fog: ["#160a22", 10, 36], post: { blur: 0.8, bloom: 0.4, threshold: 1.05, warm: 0.3, ao: false, sat: 1.15, con: 0.14 },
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
      put(m.lines, k, x, len / 2 + 0.25, z, [Math.max(0.01, pull * tw * 1.5), len, Math.max(0.01, pull * tw * 1.5)]);
    }
    done(m.lines);
    for (let n = 0; n < WX * WZ * 2; n++) {
      const top = n < WX * WZ, i = Math.floor((top ? n : n - WX * WZ) / WZ), j = (top ? n : n - WX * WZ) % WZ, x = (i - WX / 2) * 0.8, z = (j - WZ / 2) * 0.8;
      const under = top && Math.abs(x) < 2.6 && Math.abs(z) < 1.4 ? pull : 0;
      c.set(top ? "#86c2b0" : "#4d8777").lerp(m.acc, 0.5 * under).multiplyScalar(1 + 0.45 * under); m.wall.setColorAt(n, c);
    }
    if (m.wall.instanceColor) m.wall.instanceColor.needsUpdate = true;
    m.light.intensity = 5 * pull;
    const e = sm(0, 1, u), look = v(0, mix(1.6, 0.7, e), 0);
    return { cam: cam(drift(v(mix(10.5, 9.3, e), mix(2.8, 2.0, e), mix(3.2, 2.5, e)), vt, 0.03), look, 36), key: { dir: [-0.4, 1, 0.55], target: arr(look), int: 2.2, color: "#fff1dc", span: 12 } };
  }) as never,
};

// ------------------------------------------------------------------ hang: weights under the ceiling
const hangBuild = (L: Lib, accent: string) => {
  const O = v(2.0, CEIL, 5.0), F = v(0.5, 0, 0.87).normalize(), N = v(0, -1, 0), r = room(L, v(14, 46.2, 0)), gk = makeGecko();
  stickTo(gk.g, O, F, N); r.g.add(gk.g);
  const strap = new THREE.Mesh(new THREE.TorusGeometry(0.14, 0.02, 8, 28), std("#26262c", { roughness: 0.5 })); r.g.add(strap);
  const line = rod(v(0, 0, 0), v(0, 1, 0), 0.011, std("#e4e4e4", { roughness: 0.4 })); r.g.add(line);
  const brass = metal("#d9ad4c", 0.3), dark = std("#3a3020", { roughness: 0.6 });
  const ws = Array.from({ length: 5 }, () => {
    const w = new THREE.Group(), d = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.26, 0.115, 32), brass); d.castShadow = true;
    const gap = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.2, 0.135, 24), dark); w.add(d, gap); r.g.add(w); return w;
  });
  const hook = ball(0.045, brass, 0, 0, 0, 12); r.g.add(hook);
  const fill = new THREE.PointLight("#fff4e8", 9, 14, 2); fill.position.set(O.x + 0.6, CEIL - 2.4, O.z + 3.2); r.g.add(fill);
  const rim = new THREE.PointLight(accent, 5, 10, 2); rim.position.set(O.x - 2.2, CEIL - 1.2, O.z - 1.5); r.g.add(rim);
  return { g: r.g, fly: r.fly, gk, O, F, N, strap, line, ws, hook };
};
const hang: ShotDef = {
  ...NIGHT, env: 0.2, post: { blur: 0.9, bloom: 0.35, threshold: 1.0, warm: 0.4, ao: true, aoRadius: 0.25, sat: 1.12, con: 0.14 },
  build: hangBuild,
  frame: ((m: ReturnType<typeof hangBuild>, t: number, D: number, vt: number): Frame => {
    const each = Math.min(0.5, (D - 0.6) / 5), on = (k: number) => sat((t - 0.2 - k * each) / 0.16), load = [0, 1, 2, 3, 4].reduce((a, k) => a + on(k), 0) / 5;
    const jolt = [0, 1, 2, 3, 4].reduce((a, k) => { const q = t - 0.2 - k * each - 0.16; return a + (q > 0 ? Math.exp(-q * 7) * Math.sin(q * 26) : 0); }, 0);
    const pose = { d: restAt(0), vt, wave: 0, squash: 0.5 * load, tailCurl: -0.5 * load, tailSway: 0.5, headYaw: 0.3 * Math.sin(vt * 0.8), headPitch: 0.1 };
    m.gk.set(pose); m.fly(vt);
    const belt = toWorld(m.gk.g, m.gk.mid(pose).setY(0.085));
    m.strap.position.copy(belt); m.strap.quaternion.setFromUnitVectors(v(0, 0, 1), m.F); m.strap.scale.set(1.27, 0.66, 1);
    const top = belt.clone().add(v(0, -0.09, 0)), drop = 0.55 + 0.1 * load + 0.03 * jolt, bot = top.clone().add(v(0.02 * Math.sin(vt * 1.3), -drop, 0.015 * Math.cos(vt * 1.1)));
    m.line.position.copy(top).lerp(bot, 0.5); m.line.scale.set(1, drop, 1); m.line.quaternion.setFromUnitVectors(v(0, 1, 0), top.clone().sub(bot).normalize());
    m.hook.position.copy(bot);
    m.ws.forEach((w, k) => { const s = on(k); w.visible = s > 0; w.position.copy(bot).add(v(0, -0.1 - k * 0.14 - (1 - back(s)) * 0.8, 0)); w.scale.setScalar(0.4 + 0.6 * back(s)); });
    // level with the ceiling: the animal above, the lit wall behind the weights
    const e = sm(0, 1, t / D), look = belt.clone().add(v(-0.1, -0.45, 0));
    return { cam: cam(drift(look.clone().add(v(mix(-1.0, -0.75, e), mix(-1.1, -0.9, e), mix(4.9, 4.35, e))), vt, 0.02), look, 40), key: { dir: [0.3, -0.5, 0.8], target: arr(look), int: 1.5, color: "#eef3ff", span: 4 } };
  }) as never,
};

// ------------------------------------------------------------------ peel: the toe lets go from its tip
const TS = 46, TR = 16, TLEN = 5.4, FIXS = 0.2, NP = 42;
const toeW = (s: number) => (0.27 + 0.36 * sm(0.18, 0.55, s)) * Math.min(1, Math.sqrt(Math.max(0, 1 - s) / 0.1));
const toeH = (s: number) => (0.2 - 0.04 * sm(0.2, 0.6, s)) * Math.min(1, Math.sqrt(Math.max(0, 1 - s) / 0.06));
const peelBuild = (_L: Lib, accent: string) => {
  const g = new THREE.Group();
  g.add(plane(80, 80, new THREE.MeshPhysicalMaterial({ color: "#63b39d", roughness: 0.45, clearcoat: 0.3 }), 0, 0, 0, -Math.PI / 2));
  const scales = canvasTex(256, 256, (c) => {
    c.fillStyle = "#d3aa8c"; c.fillRect(0, 0, 256, 256);
    for (let y = 0; y < 17; y++) for (let x = 0; x < 9; x++) {
      const cx = x * 32 + (y % 2 ? 16 : 0), cy = y * 16;
      c.fillStyle = `rgb(${222 + 12 * h1(x * 31 + y, 1)},${186 + 10 * h1(x * 31 + y, 2)},${158 + 10 * h1(x * 31 + y, 3)})`;
      c.strokeStyle = "rgba(128,90,70,0.55)"; c.lineWidth = 2;
      c.beginPath(); c.ellipse(cx, cy, 14.5, 9.5, 0, 0, 6.283); c.fill(); c.stroke();
    }
  });
  scales.wrapS = scales.wrapT = THREE.RepeatWrapping; scales.repeat.set(3, 9);
  const skin = new THREE.MeshPhysicalMaterial({ map: scales, roughness: 0.6, sheen: 0.5, sheenColor: new THREE.Color("#ffdcc8") }), ker = new THREE.MeshPhysicalMaterial({ color: "#f6dccb", roughness: 0.5, sheen: 0.8, sheenColor: new THREE.Color("#fff1e6") });
  const geo = new THREE.BufferGeometry(), n = (TS + 1) * (TR + 1), pos = new Float32Array(n * 3), uv = new Float32Array(n * 2), idx: number[] = [];
  for (let i = 0; i <= TS; i++) for (let j = 0; j <= TR; j++) { uv[(i * (TR + 1) + j) * 2] = j / TR; uv[(i * (TR + 1) + j) * 2 + 1] = i / TS; }
  for (let i = 0; i < TS; i++) for (let j = 0; j < TR; j++) { const a = i * (TR + 1) + j, b = a + TR + 1; idx.push(a, b, a + 1, b, b + 1, a + 1); }
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3)); geo.setAttribute("uv", new THREE.BufferAttribute(uv, 2)); geo.setIndex(idx);
  const toe = new THREE.Mesh(geo, skin); toe.castShadow = true; toe.receiveShadow = true; toe.frustumCulled = false; g.add(toe);
  const flap = new THREE.SphereGeometry(1, 14, 10);                                              // soft flaps that overlap like roof tiles
  const plates = Array.from({ length: NP }, () => { const p = new THREE.Mesh(flap, ker); p.castShadow = true; g.add(p); return p; });
  const grips = Array.from({ length: NP }, () => {
    const q = new THREE.Mesh(new THREE.PlaneGeometry(0.13, 1), new THREE.MeshBasicMaterial({ color: new THREE.Color(accent).multiplyScalar(1.5), transparent: true, opacity: 0.8, depthWrite: false, blending: THREE.AdditiveBlending }));
    q.rotation.x = -Math.PI / 2; g.add(q); return q;
  });
  const claw = new THREE.Mesh(new THREE.ConeGeometry(0.055, 0.36, 10), std("#4a3a2c", { roughness: 0.4 })); g.add(claw);
  g.add(tube([v(-2.5, 0.3, 0), v(-3.6, 0.42, 0.05), v(-5.2, 1.5, 0.5), v(-8, 5.0, 1.6)], 0.25, skin, 40));
  const l = new THREE.PointLight(accent, 7, 12, 2); l.position.set(1, 1.6, 3); g.add(l);
  return { g, geo, pos, plates, grips, claw };
};
const RX = new Float32Array(TS + 1), RY = new Float32Array(TS + 1), RT = new Float32Array(TS + 1), NV = v(0, 0);
const peel: ShotDef = {
  hdr: "lab", env: 0.5, exposure: 1.0, bg: MICRO, fog: [MICRO, 14, 44], post: { blur: 1.0, bloom: 0.45, threshold: 1.0, warm: 0.5, ao: true, aoRadius: 0.2, sat: 1.12, con: 0.14 },
  build: peelBuild,
  frame: ((m: ReturnType<typeof peelBuild>, t: number, D: number, vt: number): Frame => {
    const u = t / D, c = sm(0.26, 0.78, u), ds = TLEN / TS;
    let th = 0, px = -2.6, py = 0.3;
    for (let i = 0; i <= TS; i++) {                                              // the spine of the toe: flat on the wall, then rolling up from the tip
      const s = i / TS; RX[i] = px; RY[i] = py; RT[i] = th;
      th += s < FIXS ? 0 : (1.7 / (TS * (1 - FIXS))) * sm(0, 1, (c * 1.25 - (1 - s)) / 0.25);
      px += ds * Math.cos(th); py += ds * Math.sin(th);
    }
    for (let i = 0; i <= TS; i++) {
      const s = i / TS, w = toeW(s), h = toeH(s), nx = -Math.sin(RT[i]), ny = Math.cos(RT[i]);
      for (let j = 0; j <= TR; j++) {
        const a = (j / TR) * 6.283185, sn = Math.sin(a), up = sn * h * (sn < 0 ? 0.55 : 1), o = (i * (TR + 1) + j) * 3;
        m.pos[o] = RX[i] + nx * up; m.pos[o + 1] = RY[i] + ny * up; m.pos[o + 2] = Math.cos(a) * w;
      }
    }
    m.geo.attributes.position.needsUpdate = true; m.geo.computeVertexNormals();
    const nm = m.geo.attributes.normal as THREE.BufferAttribute;
    for (let i = 0; i <= TS; i++) { const a = i * (TR + 1), b = a + TR; NV.set(nm.getX(a) + nm.getX(b), nm.getY(a) + nm.getY(b), nm.getZ(a) + nm.getZ(b)).normalize(); nm.setXYZ(a, NV.x, NV.y, NV.z); nm.setXYZ(b, NV.x, NV.y, NV.z); }
    m.plates.forEach((p, k) => {
      const s = 0.24 + (0.71 * k) / (NP - 1), f = s * TS, i = Math.min(TS - 1, Math.floor(f)), q1 = f - i, w = toeW(s), off = toeH(s) * 0.55 + 0.055;
      const th = mix(RT[i], RT[i + 1], q1), x = mix(RX[i], RX[i + 1], q1) + Math.sin(th) * off, y = mix(RY[i], RY[i + 1], q1) - Math.cos(th) * off;
      p.position.set(x, y, 0); p.rotation.z = th - 0.75; p.scale.set(0.024, 0.105, w * 0.8);
      const q = m.grips[k]; q.position.set(x, 0.012, 0); q.scale.y = w * 1.9;
      (q.material as THREE.MeshBasicMaterial).opacity = 0.8 * sat(1 - (y - 0.145) / 0.09) * (0.75 + 0.25 * Math.sin(vt * 7 + k));
    });
    m.claw.position.set(RX[TS] + 0.12 * Math.cos(RT[TS] + 0.5), RY[TS] + 0.12 * Math.sin(RT[TS] + 0.5), 0); m.claw.rotation.z = RT[TS] + 0.5 - Math.PI / 2;
    const e = sm(0, 1, u), look = v(mix(0.1, 0.5, e), mix(0.8, 1.5, e), 0);
    return { cam: cam(drift(v(mix(6.3, 5.6, e), mix(2.4, 2.9, e), mix(5.6, 5.0, e)), vt, 0.02), look, 38), key: { dir: [-0.5, 0.9, 0.6], target: arr(look), int: 2.6, color: "#fff0dc", span: 8 } };
  }) as never,
};

// ------------------------------------------------------------------ ask: it looks at us, slips, and lands flat on the lens
const askBuild = (L: Lib, accent: string) => {
  const O = v(1.5, CEIL, 3.4), F = v(0.25, 0, 1).normalize(), N = v(0, -1, 0), r = room(L, v(14, 46.2, 0)), gk = makeGecko();
  r.g.add(gk.g);
  const fill = new THREE.PointLight("#fff4e8", 9, 14, 2); fill.position.set(O.x + 0.8, CEIL - 2.6, O.z + 3.0); r.g.add(fill);
  const rim = new THREE.PointLight(accent, 5, 10, 2); rim.position.set(O.x - 2.4, CEIL - 1.3, O.z - 1.0); r.g.add(rim);
  return { g: r.g, fly: r.fly, gk, O, F, N };
};
const ask: ShotDef = {
  ...hang, build: askBuild,
  frame: ((m: ReturnType<typeof askBuild>, t: number, D: number, vt: number): Frame => {
    const tg = D - 1.95, ti = tg + 0.38;                                     // lets go on the last words, hits the lens as they end
    const look = m.O.clone().add(v(0.05, -0.2, 0.3)), P = m.O.clone().add(v(0.5, -2.9, 3.4)).lerp(look, 0.08 * sm(0, 1, t / D));
    const vd = look.clone().sub(P).normalize(), right = vd.clone().cross(v(0, 1, 0)).normalize(), up = right.clone().cross(vd).normalize();
    const slide = t > ti + 0.4 ? 0.7 * (t - ti - 0.4) ** 2 : 0;
    const G = P.clone().addScaledVector(vd, 3.2).addScaledVector(up, -0.55 - slide).addScaledVector(right, 0.05), F1 = up.clone().applyAxisAngle(vd, 0.22);
    const fu = sat((t - tg) / (ti - tg)), landed = sat((t - ti) / 0.06), slip = sm(tg - 0.6, tg - 0.4, t), loose = sat((t - tg) / 0.08) * (1 - landed);
    const hit = t > ti ? Math.exp(-(t - ti) * 7) : 0;
    m.gk.set({ d: restAt(0), vt, wave: 0, tailSway: 1, tailCurl: 0.3 * Math.sin(vt * 1.1) + 0.5 * loose, headYaw: 0.25 * Math.sin(vt * 0.9) * (1 - landed), headPitch: 0.25 * sm(0.3, 0.9, t) * (1 - fu),
      squash: 0.9 * hit, free: [Math.max(slip * (1 - landed), loose), loose, loose, loose] });
    if (t <= tg) stickTo(m.gk.g, m.O, m.F, m.N);
    else stickQ(m.gk.g, m.O.clone().lerp(G, fu * fu), basisQ(m.F, m.N).slerp(basisQ(F1, vd), sm(0, 1, fu)));
    m.fly(vt);
    const shake = hit * 0.05 * Math.sin((t - ti) * 60), c = cam(drift(P.clone().addScaledVector(up, shake), vt, 0.012), look, 42);
    c.focus = mix(c.focus, 3.2, sm(tg, ti, t));
    return { cam: c, key: { dir: [0.4, -0.3, 0.85], target: arr(look), int: 1.6, color: "#eef3ff", span: 5 } };
  }) as never,
};

export const SHOTS: Record<string, ShotDef> = { dash, belly, foot, hairs, glow: glowShot, tips, atoms, hang, peel, ask };
