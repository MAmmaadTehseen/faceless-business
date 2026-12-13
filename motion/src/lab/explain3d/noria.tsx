// explain3d/noria.tsx: a noria of Hama, the river-driven wheel that lifts water into an aqueduct (2026-12-13). One machine
// tells the whole story, and everything that is said moves. No people, no faces, no writing.
//   set    noriaRiver: the Orontes between stone banks, the aqueduct on arches, gardens, a mosque at the far end
//   thing  noria: wheel (the whole wheel turns), build (the timber parts fly together), size (a measuring line grows up the
//          wheel), push (close on the water: the current drives the paddles), scoop (boxes dip, fill and ride up), boxes
//          (the rim's 120 boxes light up one after the other), pour (full boxes tip out at the top), aqueduct (the water
//          runs along the arches to the mosque and the gardens turn green), wide (a calm closing view)
// The wheel follows the Noria al-Muhammadiyya: undershot, 120 boxes in the rim (en.wikipedia.org/wiki/Norias_of_Hama).
// The river flows to +x, so the lowest point moves to +x: the wheel turns counter-clockwise and lifts on the right.
import React, { useMemo } from "react";
import * as THREE from "three";
import { CamOut } from "./look";
import { Lib, SetDef, ThingP, bx, canvasTex, h1, pbr, plane, sat, shadow, sm, std, tree } from "./lib";

const v = (x: number, y: number, z = 0) => new THREE.Vector3(x, y, z);
const mix = (a: number, b: number, t: number) => a + (b - a) * t;
const R = 2.6, CY = 2.28, NB = 120, WZ = 0.17;          // rim radius, axle height, boxes, half width
const TROUGH = CY + R * 0.8, AZ = -0.78;                // water level in the aqueduct, its centre line
const END = -15.5;                                       // the aqueduct's far end (mosque and gardens)
const SPEED = 0.3;                                       // rad/s

let _flow: THREE.Texture | null = null;
const flowTex = () => (_flow ??= (() => {
  const t = canvasTex(1024, 512, (c) => {
    c.fillStyle = "#3f8d93"; c.fillRect(0, 0, 1024, 512);
    for (let i = 0; i < 700; i++) {
      const x = h1(i, 1) * 1024, y = h1(i, 2) * 512, l = 40 + 190 * h1(i, 3), k = h1(i, 4);
      c.strokeStyle = k < 0.45 ? `rgba(18,74,84,${0.12 + 0.25 * h1(i, 5)})` : `rgba(215,244,242,${0.08 + 0.3 * h1(i, 5) ** 2})`;
      c.lineWidth = 1 + 3 * h1(i, 6);
      for (const o of [-1024, 0]) { c.beginPath(); c.moveTo(x + o, y); c.bezierCurveTo(x + o + l * 0.3, y - 5, x + o + l * 0.7, y + 5, x + o + l, y); c.stroke(); }
    }
  });
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  return t;
})());

/** The aqueduct wall as one shape with round-headed arches cut out of it. */
const archWall = (x0: number, x1: number, y0: number, y1: number, depth: number): THREE.BufferGeometry => {
  const s = new THREE.Shape([new THREE.Vector2(x0, y0), new THREE.Vector2(x1, y0), new THREE.Vector2(x1, y1), new THREE.Vector2(x0, y1)]);
  const step = 2.3, r = 0.72;
  for (let x = x1 - 3.9; x - r > x0 + 0.4; x -= step) {
    const p = new THREE.Path(), spring = y1 - 1.25;
    p.moveTo(x - r, y0 + 0.02); p.lineTo(x - r, spring); p.absarc(x, spring, r, Math.PI, 0, true); p.lineTo(x + r, y0 + 0.02); p.closePath();
    s.holes.push(p);
  }
  return new THREE.ExtrudeGeometry(s, { depth, bevelEnabled: false, curveSegments: 18 });
};

const stone = (L: Lib, rx: number, ry: number) => pbr(L, "castle_wall", rx, ry, { color: "#f3e3c4" });

/** Stone courtyard mosque: prayer hall, domes and a square Syrian minaret. A building only. */
const mosque = (L: Lib): THREE.Group => {
  const g = new THREE.Group(), st = stone(L, 2, 1), dark = std("#3a3027", { roughness: 1 }), lead = std("#8fa7a3", { roughness: 0.5, metalness: 0.25 });
  g.add(bx(4.6, 1.7, 2.6, st), bx(4.8, 0.12, 2.8, st, 0, 1.7, 0));
  const dome = (x: number, r: number) => {
    const drum = new THREE.Mesh(new THREE.CylinderGeometry(r, r, 0.35, 32), st); drum.position.set(x, 1.98, 0);
    const d = new THREE.Mesh(new THREE.SphereGeometry(r * 1.02, 40, 20, 0, Math.PI * 2, 0, Math.PI / 2), lead); d.position.set(x, 2.14, 0); d.scale.y = 1.12;
    const f = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.35, 8), std("#c79a3c", { metalness: 0.8, roughness: 0.3 })); f.position.set(x, 2.14 + r * 1.12 + 0.14, 0);
    g.add(drum, d, f);
  };
  dome(0, 0.82); dome(-1.55, 0.5); dome(1.55, 0.5);
  for (let i = 0; i < 5; i++) {
    const x = -1.8 + i * 0.9, a = new THREE.Mesh(new THREE.CircleGeometry(0.24, 20, 0, Math.PI), dark);
    a.position.set(x, 0.85, 1.31); g.add(a, bx(0.48, 0.85, 0.02, dark, x, 0, 1.3));
  }
  g.add(bx(0.8, 4.6, 0.8, st, 2.9, 0, -0.4), bx(1.0, 0.12, 1.0, st, 2.9, 4.6, -0.4), bx(0.5, 0.7, 0.5, st, 2.9, 4.72, -0.4));
  for (const y of [1.6, 2.8, 3.9]) g.add(bx(0.16, 0.4, 0.02, dark, 2.9, y, 0.01));
  const cap = new THREE.Mesh(new THREE.SphereGeometry(0.28, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2), lead); cap.position.set(2.9, 5.42, -0.4);
  g.add(cap);
  return shadow(g) as THREE.Group;
};

export const noriaRiver = (L: Lib): SetDef => {
  const g = new THREE.Group();
  const grass = pbr(L, "ground_grass", 60, 24, { color: "#d9d8a0" });
  g.add(plane(160, 60, grass, 0, 0.5, -31.2, -Math.PI / 2));                                  // far bank
  const quay = bx(160, 1.6, 0.5, stone(L, 46, 0.6), 0, -1.1, -1.35);
  g.add(quay);
  const wallMat = stone(L, 0.28, 0.28);                                                       // extrude UVs are in world units
  const wall = new THREE.Mesh(archWall(END, 1.7, 0.2, TROUGH - 0.16, 0.6), wallMat);
  wall.position.z = AZ - 0.3;
  g.add(wall, bx(1.7 - END, 0.34, 0.1, stone(L, 8, 0.2), (1.7 + END) / 2, TROUGH - 0.2, AZ - 0.27), bx(1.7 - END, 0.22, 0.1, stone(L, 8, 0.2), (1.7 + END) / 2, TROUGH - 0.2, AZ + 0.27),
    bx(0.1, 0.34, 0.6, stone(L, 0.3, 0.2), 1.68, TROUGH - 0.2, AZ));
  // the stepped pier that carries the front end of the axle
  for (let i = 0; i < 6; i++) g.add(bx(1.5 - i * 0.2, 0.44, 0.34, stone(L, 0.6, 0.18), 0, -0.45 + i * 0.44, 0.62));
  const m = mosque(L); m.position.set(END - 3.4, 0.5, -3.6); m.rotation.y = 0.32; g.add(m);
  for (let i = 0; i < 13; i++) { const t = tree(i + 3, 0.95 + 0.6 * h1(i, 5)); t.position.set(9 - i * 2.6 + 1.2 * h1(i, 1), 0.45, -6.5 - 6 * h1(i, 2)); g.add(t); }
  shadow(g, true, true);
  return { group: g, hdr: "nature", bg: "#cfe4f2", fog: ["#dfe3d6", 30, 170], exposure: 0.86, env: 0.5, tone: "neutral", sat: 1.14, con: 0.24, blur: 0.35, ao: false, warm: 0.9,
    key: { dir: [0.55, 0.85, 0.75], int: 2.5, color: "#ffeccb" },
    slots: { work: { x: 0, z: 0, ry: 0 }, stand: [], path: [], thing: [0, 0, 0] }, subject: [0, CY, 0], cam: { dist: 14, height: 1, az: 0 } };
};

type Part = { o: THREE.Object3D; from: THREE.Vector3; rot: THREE.Vector3; at: number };
const buildWheel = (L: Lib) => {
  const root = new THREE.Group(), wheel = new THREE.Group(), parts: Part[] = [];
  wheel.position.set(0, CY, 0); root.add(wheel);
  const wood = pbr(L, "oak_planks", 0.4, 0.4, { color: "#c79a68" }), dark = pbr(L, "oak_planks", 0.3, 0.3, { color: "#8a6038" });
  const put = (o: THREE.Object3D, at: number, i: number) => {     // every part sits in a holder that flies in for "build"
    const h = new THREE.Group(); h.add(o); wheel.add(h);
    const a = h1(i, 31) * 6.28;
    parts.push({ o: h, from: v(Math.cos(a) * 5, 1.5 + Math.sin(a) * 3.4, 1.5 + 3 * h1(i, 32)), rot: v(h1(i, 33) * 2 - 1, h1(i, 34) * 2 - 1, h1(i, 35) * 4 - 2), at });
  };
  const axle = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.17, 1.35, 20), dark); axle.rotation.x = Math.PI / 2; axle.position.z = 0.1; put(axle, 0, 1);
  const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.36, 0.42, 12), dark); hub.rotation.x = Math.PI / 2; put(hub, 0.04, 2);
  for (let i = 0; i < 8; i++) {                                     // paired beams that cross beside the hub, as at Hama
    const a = (i / 8) * Math.PI, b = new THREE.Group();
    for (const z of [-WZ, WZ]) for (const o of [-0.3, 0.3]) { const m = new THREE.Mesh(new THREE.BoxGeometry(2 * Math.sqrt(R * R * 0.86 - o * o), 0.085, 0.07), wood); m.position.set(0, o, z); b.add(m); }
    b.rotation.z = a; put(b, 0.08 + 0.05 * i, 10 + i);
  }
  for (let i = 0; i < 12; i++) {                                    // the two rims in twelve curved pieces
    const b = new THREE.Group();
    for (const z of [-WZ, WZ]) for (const r of [R * 0.79, R * 0.93]) {
      const s = new THREE.Shape(); const a0 = 0, a1 = Math.PI / 6;
      s.absarc(0, 0, r + 0.05, a0, a1, false); s.absarc(0, 0, r - 0.05, a1, a0, true);
      const m = new THREE.Mesh(new THREE.ExtrudeGeometry(s, { depth: 0.06, bevelEnabled: false, curveSegments: 10 }), dark); m.position.z = z - 0.03; b.add(m);
    }
    b.rotation.z = (i / 12) * Math.PI * 2; put(b, 0.45 + 0.025 * i, 30 + i);
  }
  const M = new THREE.Matrix4(), q = new THREE.Quaternion(), Z = v(0, 0, 1);
  const inst = (geo: THREE.BufferGeometry, mat: THREE.Material, n = NB) => { const m = new THREE.InstancedMesh(geo, mat, n); m.frustumCulled = false; m.castShadow = m.receiveShadow = true; return m; };
  const paddles = inst(new THREE.BoxGeometry(0.46, 0.022, 0.46), wood);
  const boxes = inst(new THREE.BoxGeometry(0.2, 0.1, 0.4), std("#ffffff", { map: wood.map ?? null, roughness: 0.9 }));
  const water = inst(new THREE.BoxGeometry(0.165, 0.078, 0.415), new THREE.MeshPhysicalMaterial({ color: "#43b4e6", roughness: 0.08, clearcoat: 1, emissive: "#1272a8", emissiveIntensity: 0.35 }));
  for (let i = 0; i < NB; i++) {
    const a = (i / NB) * Math.PI * 2, b = a + Math.PI / NB;
    q.setFromAxisAngle(Z, a); M.compose(v(Math.cos(a) * R * 0.98, Math.sin(a) * R * 0.98, 0), q, v(1, 1, 1)); paddles.setMatrixAt(i, M);
    q.setFromAxisAngle(Z, b); M.compose(v(Math.cos(b) * R * 0.86, Math.sin(b) * R * 0.86, 0), q, v(1, 1, 1)); boxes.setMatrixAt(i, M);
    boxes.setColorAt(i, new THREE.Color("#b58655"));
  }
  wheel.add(paddles, boxes, water);
  return { root, wheel, parts, paddles, boxes, water };
};

/** How full a box is when it stands at angle `a` (0 = right, counter-clockwise): fills under water, empties at the top. */
const fullAt = (a: number): number => {
  const d = ((a * 180) / Math.PI + 450) % 360;                        // 0 = lowest point, 90 = right, 180 = top
  if (d < 12) return sm(-6, 12, d);
  if (d < 166) return 1;
  if (d < 200) return 1 - sm(166, 200, d);
  return d > 350 ? sm(350, 372, d) : 0;
};

export const Noria: React.FC<ThingP> = ({ L, t, D, mode, vt, accent }) => {
  const m = useMemo(() => {
    const w = buildWheel(L), g = new THREE.Group();
    const river = flowTex().clone(); river.repeat.set(7, 1.4); river.needsUpdate = true;
    const rm = new THREE.MeshPhysicalMaterial({ map: river, roughness: 0.16, clearcoat: 0.7, clearcoatRoughness: 0.15 });
    g.add(plane(90, 14, rm, 0, 0, 5.9, -Math.PI / 2));
    const ch = flowTex().clone(); ch.repeat.set(5, 0.12); ch.needsUpdate = true;
    const cm = new THREE.MeshPhysicalMaterial({ map: ch, color: "#b9ecff", roughness: 0.08, clearcoat: 1, emissive: "#1c6f94", emissiveIntensity: 0.3 });
    const chan = new THREE.Mesh(new THREE.BoxGeometry(1, 0.08, 0.46), cm); chan.position.set(0, TROUGH, AZ);
    const fm = new THREE.MeshBasicMaterial({ color: "#eefaf8", transparent: true, opacity: 0.55, depthWrite: false });
    const foam = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 8, 6), fm, 240); foam.frustumCulled = false;
    const dm = new THREE.MeshPhysicalMaterial({ color: "#8bd6f2", roughness: 0.05, clearcoat: 1, emissive: "#1f86b5", emissiveIntensity: 0.4 });
    const drops = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 8, 6), dm, 200); drops.frustumCulled = false;
    const jets = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.55, 1, 1, 8), dm, NB); jets.frustumCulled = false;
    // the garden at the end of the aqueduct: plants that grow when the water arrives
    const beds = new THREE.Group();
    const soil = std("#5b4330", { roughness: 1 }), wet = new THREE.MeshPhysicalMaterial({ color: "#58b7d8", roughness: 0.1, clearcoat: 1, emissive: "#1c6f94", emissiveIntensity: 0.3 });
    for (let i = 0; i < 5; i++) beds.add(bx(7.4, 0.1, 0.62, soil, 0, 0, i * 1.05));
    const rills = Array.from({ length: 5 }, (_, i) => { const r = bx(7.4, 0.05, 0.2, wet, 0, 0.02, i * 1.05 + 0.5); beds.add(r); return r; });
    const leaf = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1, 1), std("#ffffff", { roughness: 0.9 }), 150); leaf.frustumCulled = false; leaf.castShadow = true;
    beds.add(leaf); beds.position.set(END - 1.4, 0.5, -0.95);
    const fall = new THREE.Mesh(new THREE.BoxGeometry(0.1, 1, 0.42), dm); g.add(fall);
    // measuring line
    const lm = new THREE.MeshBasicMaterial({ color: new THREE.Color(accent) });
    const bar = new THREE.Mesh(new THREE.BoxGeometry(0.07, 1, 0.07), lm), t0 = new THREE.Mesh(new THREE.BoxGeometry(0.6, 0.07, 0.07), lm), t1 = t0.clone();
    g.add(bar, t0, t1);
    g.add(w.root, chan, foam, drops, jets, beds);
    return { ...w, g, river, ch, chan, foam, drops, jets, beds, rills, leaf, fall, bar, t0, t1 };
  }, [L, accent]);
  const M = new THREE.Matrix4(), q = new THREE.Quaternion(), p = new THREE.Vector3(), s = new THREE.Vector3(), up = v(0, 1, 0), Z = v(0, 0, 1);
  const u = sat(t / D);
  // build: parts fly in and lock, then the wheel starts to turn
  const bu = mode === "build" ? t / Math.max(0.1, D * 0.8) : 9;
  m.parts.forEach((x) => {
    const e = sm(x.at * 0.95, x.at * 0.95 + 0.2, bu), k = 1 - e;
    x.o.position.copy(x.from).multiplyScalar(k); x.o.rotation.set(x.rot.x * k * 2, x.rot.y * k * 2, x.rot.z * k * 2);
    x.o.visible = e > 0.001;
  });
  const rim = mode === "build" ? sm(0.72, 1.0, bu) : 1;
  const ang = mode === "build" ? SPEED * Math.max(0, t - D * 0.8) : SPEED * vt;
  m.wheel.rotation.z = ang;
  // boxes: water level by position on the wheel; the count runs around the rim
  const seen = mode === "build" ? rim * NB : NB, lit = mode === "boxes" ? sm(0.02, 0.85, u) * NB : -1;
  const wood = new THREE.Color("#b58655"), hot = new THREE.Color(accent).multiplyScalar(1.5), col = new THREE.Color();
  m.paddles.count = m.boxes.count = Math.max(1, Math.round(seen)); m.paddles.visible = m.boxes.visible = seen > 1;
  let nj = 0;
  for (let i = 0; i < NB; i++) {
    const b = (i / NB) * Math.PI * 2 + Math.PI / NB, w = b + ang, lv = mode === "build" ? 0 : fullAt(w);
    q.setFromAxisAngle(Z, b); p.set(Math.cos(b) * R * 0.86, Math.sin(b) * R * 0.86, 0); s.set(Math.max(0.001, lv), lv > 0.02 ? 1 : 0.001, lv > 0.02 ? 1 : 0.001);
    M.compose(p, q, s); m.water.setMatrixAt(i, M);
    const from = ((i - NB / 4) % NB + NB) % NB;
    col.copy(wood); if (lit > 0 && from < lit) col.lerp(hot, 0.9);
    m.boxes.setColorAt(i, col);
    // the spout: a full box near the top pours sideways into the channel behind the wheel
    const deg = (((w * 180) / Math.PI) % 360 + 360) % 360;
    if (mode !== "build" && deg > 74 && deg < 112) {
      const a = v(Math.cos(w) * R * 0.88, CY + Math.sin(w) * R * 0.88, -0.22), e = v(a.x - 0.1, TROUGH + 0.03, AZ + 0.05 + 0.04 * Math.sin(i + vt * 9));
      const d = e.clone().sub(a), len = d.length(), th = 0.032 * Math.sin(((deg - 74) / 38) * Math.PI) ** 0.5 * (1 + 0.15 * Math.sin(vt * 21 + i));
      q.setFromUnitVectors(up, d.clone().multiplyScalar(-1 / len)); M.compose(a.add(e).multiplyScalar(0.5), q, s.set(th, len, th)); m.jets.setMatrixAt(nj++, M);
    }
  }
  m.jets.count = nj; m.jets.visible = nj > 0;
  for (const x of [m.water, m.jets, m.boxes]) x.instanceMatrix.needsUpdate = true;
  if (m.boxes.instanceColor) m.boxes.instanceColor.needsUpdate = true;
  // river: streaks and foam drift downstream, churned up where the paddles dip
  m.river.offset.x = -vt * 0.085; m.ch.offset.x = vt * 0.32;
  for (let i = 0; i < 240; i++) {
    const near = i < 130, span = near ? 3.4 : 16, x = ((h1(i, 1) * span + vt * (1.1 + 0.4 * h1(i, 2))) % span) - (near ? 0.9 : 8);
    const z = near ? (h1(i, 3) - 0.5) * 0.75 + 0.05 : 0.4 + 4.5 * h1(i, 3), r = (near ? 0.018 + 0.035 * h1(i, 4) : 0.014 + 0.02 * h1(i, 4)) * (near ? 1 - sat((x - 0.6) / 2) * 0.8 : 1);
    M.compose(p.set(x, 0.012 + (near ? 0.03 * Math.abs(Math.sin(vt * 6 + i)) : 0), z), q.identity(), s.set(r * 1.7, r * 0.5, r)); m.foam.setMatrixAt(i, M);
  }
  m.foam.instanceMatrix.needsUpdate = true;
  // drips from the rising boxes, splashes in the channel
  for (let i = 0; i < 200; i++) {
    const ph = (vt * (0.9 + 0.5 * h1(i, 1)) + h1(i, 2)) % 1, spl = i >= 130, on = mode !== "build";
    if (spl) p.set(-0.85 + 1.5 * h1(i, 3), TROUGH + 0.05 + 0.5 * ph * (1 - ph), AZ + 0.2 * (h1(i, 4) - 0.5) * (1 + ph));
    else { const a = -1.2 + 2.4 * h1(i, 3); p.set(Math.cos(a) * R * 0.9, CY + Math.sin(a) * R * 0.9 - 1.6 * ph * ph, (h1(i, 4) - 0.5) * 0.5); }
    const r = (!on || p.y < 0 ? 0.0001 : 0.013 + 0.012 * h1(i, 5)); M.compose(p, q.identity(), s.set(r, r * (spl ? 1 : 1.8), r)); m.drops.setMatrixAt(i, M);
  }
  m.drops.instanceMatrix.needsUpdate = true;
  // the channel: the water front runs to the far end in "aqueduct", otherwise the channel is full
  const front = mode === "build" ? 0 : mode === "aqueduct" ? mix(0.08, 1, sat(u / 0.55)) : 1, x0 = 1.6, len = Math.max(0.01, (x0 - END) * front);
  m.chan.visible = front > 0; m.chan.scale.x = len; m.chan.position.x = x0 - len / 2; m.ch.repeat.x = len * 0.3;
  const arr = mode === "aqueduct" ? sat((u - 0.55) / 0.12) : mode === "build" ? 0 : 1, fh = (TROUGH - 0.5) * arr;
  m.fall.visible = arr > 0.01; m.fall.scale.set(1 + 0.2 * Math.sin(vt * 17), Math.max(0.01, fh), 1); m.fall.position.set(END - 0.06, TROUGH - fh / 2, AZ);
  const wetU = mode === "aqueduct" ? sat((u - 0.64) / 0.2) : arr;
  m.rills.forEach((r, i) => { const k = sat(wetU * 1.5 - i * 0.1); r.visible = k > 0.01; r.scale.x = Math.max(0.01, k); r.position.x = 3.7 * (1 - k); });
  for (let i = 0; i < 150; i++) {
    const c = i % 30, row = Math.floor(i / 30), gr = 0.12 + 0.88 * sm(0.0, 0.5, sat(wetU * 1.6 - (1 - c / 30) * 0.4 - row * 0.08)), r = (0.15 + 0.08 * h1(i, 1)) * gr;
    M.compose(p.set(-3.5 + c * 0.242, 0.1 + r * 0.9, row * 1.05 + 0.1 * (h1(i, 2) - 0.5)), q.setFromAxisAngle(up, h1(i, 3) * 6), s.set(r, r * 1.35, r)); m.leaf.setMatrixAt(i, M);
    m.leaf.setColorAt(i, col.set("#8a7a3c").lerp(new THREE.Color(["#5d9a34", "#79b443", "#4b8531"][i % 3]), sat(gr * 1.15 - 0.15)));
  }
  m.leaf.instanceMatrix.needsUpdate = true; if (m.leaf.instanceColor) m.leaf.instanceColor.needsUpdate = true;
  // measuring line up the left side of the wheel
  const sz = mode === "size" ? sm(0.08, 0.6, u) : 0, y0 = CY - R * 1.06, H2 = 2 * R * 1.06 * sz, X = -R - 0.34;
  for (const x of [m.bar, m.t0, m.t1]) x.visible = sz > 0.01;
  m.bar.scale.y = Math.max(0.01, H2); m.bar.position.set(X, y0 + H2 / 2, 0.3); m.t0.position.set(X, Math.max(0.05, y0), 0.3); m.t1.position.set(X, y0 + H2, 0.3);
  return <primitive object={m.g} />;
};

export const noriaCam = (t: number, D: number, mode: string, seed: number): CamOut => {
  const u = sat(t / D), e = sm(0, 1, u), side = seed % 2 ? 1 : -1;
  const at = (look: THREE.Vector3, d: number, el: number, az: number, fov = 38): CamOut => {
    const pos = look.clone().add(v(Math.sin(az) * Math.cos(el) * d, Math.sin(el) * d, Math.cos(az) * Math.cos(el) * d));
    pos.y = Math.max(0.35, pos.y);
    return { pos, look, fov, focus: d };
  };
  if (mode === "push") return at(v(mix(-0.5, 0.35, e), 0.3, 0), mix(5.0, 4.4, e), 0.2, mix(-0.55, -0.2, e));
  if (mode === "scoop") return at(v(mix(0.9, 2.1, e), mix(0.45, 2.5, e), 0), mix(5.2, 5.8, e), 0.12, mix(0.45, 0.2, e));
  if (mode === "boxes") return at(v(0, CY - 0.1, 0), mix(14.6, 13.8, e), 0.04, mix(0.12, -0.08, e));
  if (mode === "pour") return at(v(mix(0.35, -0.15, e), CY + R * 0.88, -0.35), mix(5.6, 4.6, e), 0.36, mix(0.55, 0.3, e));
  if (mode === "aqueduct") { const k = sat(u / 0.62), f = k * k * (3 - 2 * k); return at(v(mix(-0.8, END - 1.6, f), mix(CY + 1.4, 2.1, f), -1), mix(8.5, 15, f), mix(0.24, 0.3, f), mix(0.55, 0.3, f)); }
  if (mode === "size") return at(v(-0.15, CY - 0.1, 0), mix(16, 15, e), 0.05, mix(-0.12, 0.05, e));
  if (mode === "build") return at(v(0, CY, 0), mix(16, 14.4, e), 0.08, mix(0.35, 0.05, e));
  return at(v(0, CY + (mode === "wide" ? 0.2 : 0), -0.2), mode === "wide" ? mix(16, 18, e) : mix(13.2, 14.6, e), 0.07, side * mix(0.45, 0.2, e));
};
