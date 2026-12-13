// explain3d/water.tsx: the Earth's water as one hundred glasses (round 4, 2026-12-13).
//   thing water: pour (a globe pours its water into a glass), hundred (a 10 x 10 tray of glasses fills up), salt (97 turn
//   sea-green and crusted with salt, 3 stay clear), fresh (push in on the 3; two freeze), ground (the last glass, not
//   full, soaks into a block of earth and fills the rock below), wide (the sum at the end: 97 salt, 2 ice, and the one
//   glass that is fresh and not frozen, not quite full, rises out of the tray)
import React, { useMemo } from "react";
import * as THREE from "three";
import { CamOut } from "./look";
import { Lib, SetDef, ThingP, bx, canvasTex, h1, plane, sat, shadow, sm, std } from "./lib";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";

const v = (x: number, y: number, z = 0) => new THREE.Vector3(x, y, z);
const mix = (a: number, b: number, t: number) => a + (b - a) * t;
const N = 10, STEP = 0.155, GH = 0.15, GR = 0.054;
const gx = (c: number) => (c - (N - 1) / 2) * STEP;
const gz = (r: number) => (r - (N - 1) / 2) * STEP;
const FRESH = [4, 5, 6].map((c) => 9 * N + c);                      // front row, around the middle
const isFresh = (i: number) => FRESH.includes(i);

export const waterSet = (_L: Lib, mode = ""): SetDef => {
  const g = new THREE.Group();
  const cyc = new THREE.Mesh(new THREE.CylinderGeometry(9, 9, 24, 48, 1, true), std("#1f5878", { roughness: 0.95, side: THREE.BackSide }));
  cyc.position.y = 0;
  g.add(cyc);
  if (mode !== "ground") g.add(plane(30, 30, std("#2a6a8c", { roughness: 0.6 }), 0, -0.06, 0, -Math.PI / 2));
  if (mode !== "ground") {
    const tray = bx(1.72, 0.045, 1.72, std("#d5e0e8", { roughness: 0.5 }), 0, -0.05, 0);
    if (mode !== "pour") g.add(tray);
  }
  shadow(g, true, true);
  cyc.castShadow = false;
  return { group: g, hdr: "lab", bg: "#1a4a66", fog: ["#1a4a66", 6, 18], exposure: 0.92, env: 0.55, tone: "neutral", sat: 1.12, con: 0.22, warm: 0.1, blur: 0.6,
    key: { dir: [-0.5, 1.1, 0.5], int: 2.3, color: "#ffffff" },
    practicals: [{ pos: [1.4, 1.2, -1.2], color: "#8fd3ff", int: 3, dist: 5 }],
    slots: { work: { x: 0, z: 0, ry: 0 }, stand: [], path: [], thing: [0, 0, 0] }, subject: [0, 0.1, 0], cam: { dist: 3, height: 1, az: 0 } };
};

const glassGeo = (r: number, h: number, seg = 22): THREE.BufferGeometry => new THREE.LatheGeometry(
  [[0, 0], [r * 0.82, 0], [r * 0.86, h * 0.03], [r, h], [r * 0.94, h], [r * 0.8, h * 0.07], [0, h * 0.07]].map(([x, y]) => new THREE.Vector2(x, y)), seg);
const glassMat = () => new THREE.MeshPhysicalMaterial({ color: "#eaf6fb", roughness: 0.04, transparent: true, opacity: 0.24, side: THREE.DoubleSide, depthWrite: false,
  clearcoat: 1, clearcoatRoughness: 0.02, specularIntensity: 1 });
const liquidGeo = (r: number, h: number): THREE.BufferGeometry => { const g = new THREE.CylinderGeometry(r * 0.9, r * 0.76, h, 32); g.translate(0, h / 2, 0); return g; };
const CLEAR = new THREE.Color("#58bdf0"), SALT = new THREE.Color("#0c7468"), ICE = new THREE.Color("#a5d6f2");

/** 1 big tumbler whose level, colour and ice can be driven (close shots). */
const tumbler = (r: number, h: number) => {
  const g = new THREE.Group();
  const glass = new THREE.Mesh(glassGeo(r, h, 48), glassMat());
  const wm = new THREE.MeshPhysicalMaterial({ color: CLEAR.clone(), roughness: 0.06, clearcoat: 1, transparent: true, opacity: 0.82 });
  const water = new THREE.Mesh(liquidGeo(r, h * 0.88), wm); water.position.y = h * 0.07;
  g.add(water, glass);
  return { g, water, wm };
};

/** Fill level 0..1 of a tumbler; the surface keeps clear of the tapered glass wall. */
const level = (w: THREE.Mesh, lv: number): void => { const k = (0.77 + 0.14 * lv) / 0.9; w.scale.set(k, lv, k); };

let _cube: THREE.BufferGeometry | null = null;
const iceCubes = (r: number, h: number, n: number, seed: number): THREE.Group => {
  _cube ??= new THREE.BoxGeometry(1, 1, 1, 3, 3, 3);
  const im = new THREE.MeshPhysicalMaterial({ color: "#cdeafc", roughness: 0.12, transparent: true, opacity: 0.9, clearcoat: 1, emissive: "#4fa8dc", emissiveIntensity: 0.28 });
  const g = new THREE.Group();
  for (let i = 0; i < n; i++) {
    const c = new THREE.Mesh(_cube, im), a = h1(i, seed) * 6.28, q = r * 0.3;
    c.scale.setScalar(r * 0.62); c.position.set(Math.cos(a) * q, h * (0.22 + 0.66 * (i / Math.max(1, n - 1))), Math.sin(a) * q);
    c.rotation.set(h1(i, seed + 1) * 3, h1(i, seed + 2) * 3, h1(i, seed + 3) * 3); c.castShadow = true; g.add(c);
  }
  return g;
};

// ------------------------------------------------------------------ the tray
const Tray: React.FC<{ t: number; D: number; mode: string }> = ({ t, D, mode }) => {
  const m = useMemo(() => {
    const g = new THREE.Group();
    const glasses = new THREE.InstancedMesh(glassGeo(GR, GH), glassMat(), N * N);
    const water = new THREE.InstancedMesh(liquidGeo(GR, GH * 0.86), new THREE.MeshPhysicalMaterial({ color: "#ffffff", roughness: 0.08, clearcoat: 1 }), N * N);
    const rim = mergeGeometries(Array.from({ length: 22 }, (_, i) => {
      const a = (i / 22) * 6.283 + h1(i, 1) * 0.2, b = new THREE.BoxGeometry(0.011, 0.011, 0.011); b.rotateX(h1(i, 2) * 3); b.rotateY(h1(i, 3) * 3);
      b.translate(Math.cos(a) * GR * (0.95 + 0.1 * h1(i, 5)), GH * (0.93 + 0.08 * h1(i, 4)), Math.sin(a) * GR * (0.95 + 0.1 * h1(i, 5))); return b; }), false) as THREE.BufferGeometry;
    const salt = new THREE.InstancedMesh(rim, std("#ffffff", { roughness: 0.6, emissive: "#ffffff", emissiveIntensity: 0.12 }), N * N);
    const M = new THREE.Matrix4();
    for (let i = 0; i < N * N; i++) { M.makeTranslation(gx(i % N), 0, gz(Math.floor(i / N))); glasses.setMatrixAt(i, M); water.setMatrixAt(i, M); salt.setMatrixAt(i, M); water.setColorAt(i, CLEAR); }
    for (const x of [glasses, water, salt]) { x.frustumCulled = false; x.receiveShadow = true; }
    water.castShadow = true; glasses.renderOrder = 3;
    const ices = [FRESH[0], FRESH[1]].map((i, k) => { const c = iceCubes(GR, GH, 5, 10 + k * 7); c.position.set(gx(i % N), 0, gz(Math.floor(i / N))); g.add(c); return c; });
    const pads = FRESH.map((i) => { const p = new THREE.Mesh(new THREE.CylinderGeometry(GR * 1.32, GR * 1.32, 0.006, 40), new THREE.MeshBasicMaterial({ color: new THREE.Color(1.6, 1.2, 0.35) }));
      p.position.set(gx(i % N), -0.002, gz(Math.floor(i / N))); g.add(p); return p; });
    g.add(glasses, water, salt);
    return { g, glasses, water, salt, ices, pads };
  }, []);
  const M = new THREE.Matrix4(), q = new THREE.Quaternion(), p = new THREE.Vector3(), s = new THREE.Vector3(), col = new THREE.Color();
  for (let i = 0; i < N * N; i++) {
    const c = i % N, r = Math.floor(i / N);
    const order = (r * 0.7 + c * 0.3 + h1(i, 3) * 0.6) / 10;                    // a wave from the back to the front
    const fill = mode === "hundred" ? sm(order * 0.45, order * 0.45 + 0.2, t / D) : 1;
    const drop = mode === "hundred" ? 1 - sm(order * 0.34 - 0.14, order * 0.34 + 0.02, t / D) : 0;
    const salted = isFresh(i) ? 0 : mode === "salt" ? sm(order * 0.38, order * 0.38 + 0.16, t / D) : mode === "fresh" || mode === "wide" ? 1 : 0;
    const up = mode === "wide" && i === FRESH[2] ? sm(0.12, 0.34, t / D) : 0;
    const y = 0.5 * drop * drop + up * (0.13 + 0.008 * Math.sin(t * 2.4));
    const vis = mode === "hundred" ? sm(order * 0.34 - 0.14, order * 0.34 - 0.06, t / D) : 1;
    p.set(gx(c), y, gz(r)); s.setScalar(Math.max(0.001, vis)); M.compose(p, q, s); m.glasses.setMatrixAt(i, M);
    const lv = fill * ((mode === "fresh" || mode === "wide") && i === FRESH[2] ? 0.78 : 0.96 + 0.04 * h1(i, 8)) * (1 + 0.012 * Math.sin(t * 4 + i));
    s.set(Math.max(0.001, vis), Math.max(0.001, lv * vis), Math.max(0.001, vis)); p.y = y + GH * 0.07; M.compose(p, q, s); m.water.setMatrixAt(i, M);
    col.copy(CLEAR).lerp(SALT, salted);
    if (mode === "fresh" && (i === FRESH[0] || i === FRESH[1])) col.lerp(ICE, sm(0.45, 0.62, t / D));
    if (mode === "wide" && (i === FRESH[0] || i === FRESH[1])) col.copy(ICE);
    m.water.setColorAt(i, col);
    const k = salted * vis; s.setScalar(Math.max(0.001, k)); p.y = y + 0.1 * (1 - k); M.compose(p, q, s); m.salt.setMatrixAt(i, M);
  }
  for (const x of [m.glasses, m.water, m.salt]) x.instanceMatrix.needsUpdate = true;
  if (m.water.instanceColor) m.water.instanceColor.needsUpdate = true;
  const fz = mode === "fresh" ? sm(0.42, 0.62, t / D) : mode === "wide" ? 1 : 0;
  m.ices.forEach((c, k) => { c.visible = fz > 0.01; c.scale.set(1, Math.max(0.01, fz), 1); c.position.y = 0.014 + 0.01 * Math.sin(k); });
  const on = mode === "salt" ? sm(0.6, 0.74, t / D) : mode === "fresh" ? 1 : 0;
  m.pads.forEach((x, k) => {
    const o = mode === "wide" ? (k === 2 ? sm(0.08, 0.2, t / D) * (1.12 + 0.1 * Math.sin(t * 4)) : 0) : on;   // wide: only the glass that counts
    x.visible = o > 0.01; x.scale.set(Math.max(0.01, o), 1, Math.max(0.01, o));
  });
  return <primitive object={m.g} />;
};

// ------------------------------------------------------------------ the globe pours its water into a glass
const PX = 0.17;
const Pour: React.FC<{ L: Lib; t: number; D: number }> = ({ L, t, D }) => {
  const m = useMemo(() => {
    const g = new THREE.Group();
    const ball = new THREE.Mesh(new THREE.SphereGeometry(0.36, 64, 40), new THREE.MeshPhysicalMaterial({ color: "#ffffff", map: L.img["launch3d/earth_day.jpg"] ?? null, roughness: 0.4, clearcoat: 0.5 }));
    const tilt = new THREE.Group(); tilt.position.set(0, 1.12, 0); tilt.rotation.z = -0.3; tilt.add(ball);
    const T = tumbler(0.17, 0.42);
    T.g.position.x = PX;
    const sm2 = new THREE.MeshPhysicalMaterial({ color: "#6cc7f3", roughness: 0.04, clearcoat: 1, transparent: true, opacity: 0.85 });
    const stream = new THREE.Mesh(new THREE.BufferGeometry(), sm2);
    const drops = Array.from({ length: 16 }, () => { const d = new THREE.Mesh(new THREE.SphereGeometry(0.011, 10, 8), sm2); g.add(d); return d; });
    g.add(tilt, T.g, stream);
    shadow(g, true, true);
    return { g, ball, T, stream, drops };
  }, [L]);
  m.ball.rotation.y = 2.4 + t * 0.5;
  const u = sat((t - 0.1) / (D * 0.95)), lv = 0.06 + 0.8 * u;
  level(m.T.water, lv);
  const top = v(PX + 0.05, 0.865), yl = 0.03 + 0.37 * lv;
  const pts = [top, v(PX + 0.052, 0.76, 0.02), v(PX + 0.02, 0.6, 0.015), v(PX, 0.45, 0.01), v(PX, yl)].map((p, i) => p.add(v(0.004 * Math.sin(t * 9 + i * 2), 0, 0.004 * Math.cos(t * 8 + i))));
  m.stream.geometry.dispose();
  const curve = new THREE.CatmullRomCurve3(pts), sg = new THREE.TubeGeometry(curve, 28, 0.017 + 0.0015 * Math.sin(t * 13), 14);
  const sp = sg.getAttribute("position") as THREE.BufferAttribute, q = new THREE.Vector3();
  for (let i = 0; i <= 28; i++) {                                   // wide where it leaves the ocean, thin as it falls
    const c = curve.getPointAt(i / 28), k = 1 + 2.6 * Math.pow(1 - i / 28, 4) + 0.12 * Math.sin(i * 1.3 - t * 22);
    for (let j = 0; j <= 14; j++) { q.fromBufferAttribute(sp, i * 15 + j).sub(c).multiplyScalar(k).add(c); sp.setXYZ(i * 15 + j, q.x, q.y, q.z); }
  }
  sg.computeVertexNormals();
  m.stream.geometry = sg;
  m.drops.forEach((d, i) => { const ph = (t * 1.9 + h1(i, 1)) % 1, a = h1(i, 2) * 6.28; d.position.set(PX + Math.cos(a) * 0.1 * ph, yl + 0.13 * ph * (1 - ph) * 2.4, Math.sin(a) * 0.1 * ph); });
  return <primitive object={m.g} />;
};

// ------------------------------------------------------------------ the last glass soaks into the ground
const Ground: React.FC<{ t: number; D: number }> = ({ t, D }) => {
  const m = useMemo(() => {
    const g = new THREE.Group();
    const side = canvasTex(1024, 1024, (c) => {
      const bands: [number, string][] = [[0, "#6a4a2e"], [0.22, "#8a6540"], [0.45, "#b09266"], [1, "#8c8577"]];
      bands.forEach(([y, col], i) => { const y1 = bands[i + 1]?.[0] ?? 1; c.fillStyle = col; c.fillRect(0, y * 1024, 1024, (y1 - y) * 1024 + 1); });
      for (let i = 0; i < 2400; i++) { const x = h1(i, 1) * 1024, y = h1(i, 2) * 1024, r = 1 + 4 * h1(i, 3); c.fillStyle = h1(i, 4) < 0.5 ? "rgba(40,25,12,0.25)" : "rgba(255,235,200,0.18)"; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); }
      for (let i = 0; i < 130; i++) { const x = h1(i, 11) * 1024, y = 470 + h1(i, 12) * 550, r = 14 + 22 * h1(i, 13); c.fillStyle = ["#a79f90", "#978f80", "#b6ae9e"][i % 3]; c.beginPath(); c.ellipse(x, y, r * 1.3, r, h1(i, 14) * 3, 0, 7); c.fill(); }
    });
    const block = bx(0.92, 0.95, 0.5, std("#ffffff", { map: side, roughness: 1 }), 0, -0.95, 0);
    const turf = bx(0.94, 0.03, 0.52, std("#6f9a3c", { roughness: 1 }), 0, 0, 0);
    const blades = new THREE.InstancedMesh(new THREE.ConeGeometry(0.004, 0.045, 4), std("#7fb045", { roughness: 0.9 }), 900);
    const M = new THREE.Matrix4(), q = new THREE.Quaternion();
    for (let i = 0; i < 900; i++) { q.setFromEuler(new THREE.Euler(0.5 * (h1(i, 1) - 0.5), 0, 0.5 * (h1(i, 2) - 0.5))); M.compose(v((h1(i, 3) - 0.5) * 0.92, 0.045, (h1(i, 4) - 0.5) * 0.5), q, v(1, 0.7 + 0.7 * h1(i, 5), 1)); blades.setMatrixAt(i, M); }
    // the aquifer: water filling the gaps between the stones, seen on the cut face
    const aq = canvasTex(1024, 512, (c) => {
      c.fillStyle = "#1f8fd0"; c.fillRect(0, 0, 1024, 512); c.globalCompositeOperation = "destination-out";
      for (let i = 0; i < 170; i++) { const x = h1(i, 21) * 1024, y = h1(i, 22) * 512, r = 13 + 22 * h1(i, 23); c.beginPath(); c.ellipse(x, y, r * 1.3, r, h1(i, 24) * 3, 0, 7); c.fill(); }
    });
    const clip = new THREE.Plane(v(0, -1, 0), -2);
    const aqM = new THREE.MeshPhysicalMaterial({ map: aq, transparent: true, roughness: 0.1, clearcoat: 1, emissive: "#0c5f94", emissiveIntensity: 0.5, clippingPlanes: [clip] });
    const aqF = new THREE.Mesh(new THREE.PlaneGeometry(0.92, 0.46), aqM); aqF.position.set(0, -0.72, 0.2515);
    const T = tumbler(0.14, 0.34); T.g.position.set(0, 0.03, 0.03);
    const dM = new THREE.MeshPhysicalMaterial({ color: "#5cc2f2", roughness: 0.05, clearcoat: 1, emissive: "#1a7db4", emissiveIntensity: 0.4 });
    const drops = Array.from({ length: 70 }, () => { const d = new THREE.Mesh(new THREE.SphereGeometry(0.009, 10, 8), dM); g.add(d); return d; });
    g.add(block, turf, blades, aqF, T.g);
    shadow(g, true, true);
    return { g, T, clip, drops };
  }, []);
  const u = sm(0.3, 0.95, t / D);
  level(m.T.water, mix(0.78, 0.2, u));
  m.clip.constant = mix(-0.96, -0.56, u) + 0.004 * Math.sin(t * 3);
  m.drops.forEach((d, i) => {
    const ph = (t * 0.55 + h1(i, 1)) % 1, born = t - ph / 0.55;
    const yb = m.clip.constant;
    d.visible = born > 0.24 * D && born < 0.9 * D;
    d.position.set((h1(i, 2) - 0.5) * (0.16 + 0.5 * ph) + 0.02 * Math.sin(ph * 9 + i), mix(0.0, yb, ph), 0.256);
    d.scale.set(1, 1.7, 0.5);
  });
  return <primitive object={m.g} />;
};

export const Water: React.FC<ThingP> = ({ L, t, D, mode }) =>
  mode === "pour" ? <Pour L={L} t={t} D={D} /> : mode === "ground" ? <Ground t={t} D={D} /> : <Tray t={t} D={D} mode={mode} />;

export const waterCam = (t: number, D: number, mode: string, seed: number): CamOut => {
  const u = sat(t / D), e = sm(0, 1, u), side = seed % 2 ? 1 : -1;
  const at = (look: THREE.Vector3, d: number, el: number, az: number, fov = 34): CamOut => {
    const pos = look.clone().add(v(Math.sin(az) * Math.cos(el) * d, Math.sin(el) * d, Math.cos(az) * Math.cos(el) * d));
    return { pos, look, fov, focus: d };
  };
  if (mode === "pour") return at(v(0.05, 0.94), mix(4.1, 3.8, e), 0.1, side * mix(0.25, -0.1, e));
  if (mode === "ground") return at(v(0, mix(-0.12, -0.42, sm(0.1, 0.6, u)), 0.1), mix(2.9, 3.3, e), 0.18, side * mix(0.3, 0.12, e));
  if (mode === "fresh") { const c = gx(5), z = gz(9); return at(v(c, 0.05, z - 0.02).lerp(v(0, 0, 0), 1 - sm(0, 0.35, u)), mix(5.5, 1.5, sm(0, 0.4, u)), mix(0.95, 0.42, sm(0, 0.4, u)), side * mix(0.1, -0.12, e)); }
  if (mode === "wide") { const k = sm(0.02, 0.4, u); return at(v(0, 0, 0.14).lerp(v(gx(6), 0.1, gz(9) - 0.02), k), mix(5.6, 1.75, k) - 0.12 * u, mix(0.95, 0.44, k), side * mix(0.12, -0.16, e)); }
  if (mode === "salt") return at(v(0, 0, 0.14), mix(5.7, 5.5, e), 0.98, side * mix(-0.05, 0.04, e));
  return at(v(0, 0.02, 0.14), mix(5.9, 5.6, e), mix(0.78, 1.0, e), side * mix(0.1, 0.0, e));
};
