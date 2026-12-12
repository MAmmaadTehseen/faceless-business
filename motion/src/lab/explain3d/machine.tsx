// explain3d/machine.tsx: the toilet and its S-trap as one cut-away model (round 4, 2026-12-13). The whole story plays on
// the same object, so a viewer sees where the bend is, what fills it and what it stops. No person.
//   set    cutaway: a tiled bathroom wall above the floor, earth and a sewer main below
//   thing  trap: question (green sewer gas rises under the floor; the bend stays hidden), bend (the ground opens and the
//          bend lights up), flush (bowl empties, the bend refills and keeps its water), gas (gas stops at the water),
//          wide (the whole machine at rest)
import React, { useMemo } from "react";
import * as THREE from "three";
import { CamOut, V3 } from "./look";
import { Billboards, Part } from "../launch3d/fx";
import { puffTex } from "../launch3d/util";
import { Lib, SetDef, ThingP, bx, canvasTex, h1, plane, sat, shadow, sm, std } from "./lib";

const v = (x: number, y: number, z = 0) => new THREE.Vector3(x, y, z);
const mix = (a: number, b: number, t: number) => a + (b - a) * t;
const PR = 0.075, PW = 0.018;                                     // pipe inner radius, wall
const LEVEL = -0.34;                                              // standing water in the bend
const SEWER_Y = -1.42;

/** Centre line of the S-trap: down from the bowl, round the bend, up, over the crest, down to the sewer. */
const centre = (): { pts: THREE.Vector3[]; crest: number } => {
  const p: THREE.Vector3[] = [];
  const line = (a: THREE.Vector3, b: THREE.Vector3, n: number) => { for (let i = 0; i < n; i++) p.push(a.clone().lerp(b, i / n)); };
  line(v(0, 0.16), v(0, -0.67), 22);
  for (let i = 0; i < 26; i++) { const a = Math.PI + (i / 26) * Math.PI; p.push(v(0.17 + 0.17 * Math.cos(a), -0.67 + 0.17 * Math.sin(a))); }
  line(v(0.34, -0.67), v(0.34, -0.42), 8);
  let crest = 0;
  for (let i = 0; i < 26; i++) { if (i === 13) crest = p.length; const a = Math.PI - (i / 26) * Math.PI; p.push(v(0.51 + 0.17 * Math.cos(a), -0.42 + 0.17 * Math.sin(a))); }
  line(v(0.68, -0.42), v(0.68, SEWER_Y + 0.1), 24);
  p.push(v(0.68, SEWER_Y + 0.1));
  return { pts: p, crest };
};
const CL = centre();
const NORM = CL.pts.map((_, i) => {
  const a = CL.pts[Math.max(0, i - 1)], b = CL.pts[Math.min(CL.pts.length - 1, i + 1)];
  const d = b.clone().sub(a).normalize();
  return v(-d.y, d.x);
});
/** Sweep a cross-section (u across the normal, w along z) along the centre line from point i0 to i1. */
const sweep = (sec: [number, number][], i0: number, i1: number): THREE.BufferGeometry => {
  const pos: number[] = [], uv: number[] = [], idx: number[] = [];
  const M = sec.length;
  let len = 0;
  for (let i = i0; i <= i1; i++) {
    if (i > i0) len += CL.pts[i].distanceTo(CL.pts[i - 1]);
    sec.forEach(([u, w], j) => { const c = CL.pts[i], n = NORM[i]; pos.push(c.x + n.x * u, c.y + n.y * u, w); uv.push(j / (M - 1), len); });
  }
  for (let i = 0; i < i1 - i0; i++) for (let j = 0; j < M - 1; j++) { const a = i * M + j, b = a + M; idx.push(a, a + 1, b, a + 1, b + 1, b); }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
};
const halfSec = (r: number, n = 18): [number, number][] => Array.from({ length: n + 1 }, (_, i) => { const a = (i / n) * Math.PI; return [r * Math.cos(a), -r * Math.sin(a)]; });

/** The same S-bend as a closed lead pipe (props on the patent table). `h` = its height. */
export const trapLead = (h: number): THREE.Group => {
  const g = new THREE.Group();
  const c = new THREE.CatmullRomCurve3([v(0, 0.3), v(0, 0), v(0.05, -0.12), v(0.17, -0.17), v(0.29, -0.12), v(0.34, 0), v(0.34, 0.1), v(0.39, 0.22), v(0.51, 0.27), v(0.63, 0.22),
    v(0.68, 0.1), v(0.68, -0.35)]);
  const lead = new THREE.MeshStandardMaterial({ color: "#8d9297", metalness: 0.75, roughness: 0.42 });
  const t = new THREE.Mesh(new THREE.TubeGeometry(c, 120, 0.07, 20), lead);
  const col = (x: number, y: number) => { const r = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.05, 28), lead); r.position.set(x, y, 0); return r; };
  g.add(t, col(0, 0.29), col(0.68, -0.34));
  g.children.forEach((o) => { o.position.x -= 0.34; });
  g.scale.setScalar(h / 0.75);
  return g;
};

let _tile: THREE.Texture | null = null, _soil: THREE.Texture | null = null, _flow: THREE.Texture | null = null;
const tileTex = () => (_tile ??= canvasTex(512, 512, (c) => {
  c.fillStyle = "#b4cdd0"; c.fillRect(0, 0, 512, 512);
  for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) {
    const k = Math.floor(10 * h1(x * 7 + y, 3));
    c.fillStyle = `rgb(${58 + k},${122 + k},${134 + k})`; c.fillRect(x * 128 + 4, y * 128 + 4, 120, 120);
  }
}));
const soilTex = () => (_soil ??= canvasTex(1024, 1024, (c) => {
  const g = c.createLinearGradient(0, 0, 0, 1024); g.addColorStop(0, "#7a5638"); g.addColorStop(0.35, "#5f4029"); g.addColorStop(1, "#38261a");
  c.fillStyle = g; c.fillRect(0, 0, 1024, 1024);
  for (let i = 0; i < 2600; i++) {
    const x = h1(i, 1) * 1024, y = h1(i, 2) * 1024, r = 1 + 5 * h1(i, 3) ** 3;
    c.fillStyle = h1(i, 4) < 0.5 ? "rgba(30,18,10,0.35)" : "rgba(170,130,90,0.25)";
    c.beginPath(); c.ellipse(x, y, r * 1.4, r, h1(i, 5) * 3, 0, 7); c.fill();
  }
  for (let i = 0; i < 46; i++) {
    const x = h1(i, 11) * 1024, y = 60 + h1(i, 12) * 940, r = 9 + 20 * h1(i, 13);
    c.fillStyle = ["#8d8072", "#75695d", "#9b8f80"][i % 3]; c.beginPath(); c.ellipse(x, y, r * 1.3, r, h1(i, 14) * 3, 0, 7); c.fill();
    c.fillStyle = "rgba(255,255,255,0.14)"; c.beginPath(); c.ellipse(x - r * 0.3, y - r * 0.3, r * 0.6, r * 0.35, 0.4, 0, 7); c.fill();
  }
}));
const flowTex = () => (_flow ??= (() => {
  const t = canvasTex(128, 512, (c) => {
    c.fillStyle = "#4fa9d6"; c.fillRect(0, 0, 128, 512);
    for (let i = 0; i < 150; i++) {
      c.strokeStyle = `rgba(235,250,255,${0.1 + 0.4 * h1(i, 1)})`; c.lineWidth = 1 + 3 * h1(i, 2);
      const x = h1(i, 3) * 128, y = h1(i, 4) * 512, l = 40 + 120 * h1(i, 5);
      for (const o of [-512, 0]) { c.beginPath(); c.moveTo(x, y + o); c.lineTo(x + 4, y + l + o); c.stroke(); }
    }
  });
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  return t;
})());

export const cutaway = (_L: Lib): SetDef => {
  const g = new THREE.Group();
  const tiles = tileTex().clone(); tiles.wrapS = tiles.wrapT = THREE.RepeatWrapping; tiles.repeat.set(4, 3); tiles.needsUpdate = true;
  g.add(plane(4.8, 3.6, std("#ffffff", { map: tiles, roughness: 0.25 }), 0.3, 1.8, -0.62));
  g.add(bx(4.8, 0.1, 0.03, std("#cfdcde", { roughness: 0.3 }), 0.3, 0, -0.6));
  const floorTop = std("#c8b79c", { roughness: 0.45 }), slab = std("#a9a59d", { roughness: 0.9 });
  const gapL = -0.11, gapR = 0.11;
  for (const [x0, x1] of [[-2.1, gapL], [gapR, 2.7]]) {
    g.add(bx(x1 - x0, 0.025, 0.62, floorTop, (x0 + x1) / 2, -0.025, -0.31), bx(x1 - x0, 0.1, 0.62, slab, (x0 + x1) / 2, -0.125, -0.31));
  }
  // the earth behind the pipe + the sewer main along the bottom (half-open brick pipe)
  const soil = std("#ffffff", { map: soilTex(), roughness: 1 });
  g.add(plane(4.8, 2.4, soil, 0.3, -1.32, -0.14));
  const brick = canvasTex(512, 256, (c) => {
    c.fillStyle = "#3b2d27"; c.fillRect(0, 0, 512, 256);
    for (let y = 0; y < 8; y++) for (let x = -1; x < 8; x++) {
      c.fillStyle = ["#7d5040", "#8c5a45", "#6f4638"][(x + y * 3 + 9) % 3]; c.fillRect(x * 64 + (y % 2) * 32 + 2, y * 32 + 2, 60, 28);
    }
  });
  brick.wrapS = brick.wrapT = THREE.RepeatWrapping; brick.repeat.set(6, 1);
  const main = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.26, 4.8, 40, 1, true, 0, Math.PI), std("#ffffff", { map: brick, side: THREE.DoubleSide, roughness: 0.9 }));
  main.rotation.z = Math.PI / 2; main.rotation.y = 0;
  const holder = new THREE.Group(); holder.add(main);
  main.rotation.set(0, Math.PI / 2, 0); holder.rotation.z = Math.PI / 2; holder.position.set(0.3, SEWER_Y, 0.1);
  g.add(holder);
  for (const s of [1, -1]) g.add(bx(4.8, 0.035, 0.03, std("#8c5a45", { roughness: 0.9 }), 0.3, SEWER_Y + s * 0.27 - 0.0175, 0.1));
  g.add(bx(4.8, 0.13, 0.2, std("#3f4a34", { roughness: 0.15 }), 0.3, SEWER_Y - 0.24, 0));
  shadow(g, false, true);
  return { group: g, hdr: "home", bg: "#20242a", exposure: 0.8, env: 0.42, tone: "neutral", sat: 1.12, con: 0.25, warm: 0.15, blur: 0.45,
    key: { dir: [-0.5, 0.8, 0.9], int: 1.9, color: "#fffaf2" },
    practicals: [{ pos: [0.9, -0.5, 1.4], color: "#fff2e0", int: 0.7, dist: 4 }],
    slots: { work: { x: 0, z: 0, ry: 0 }, stand: [], path: [], thing: [0, 0, 0] }, subject: [0.3, -0.3, 0], cam: { dist: 4, height: 0.1, az: 0 } };
};

// ------------------------------------------------------------------ the toilet, cut in half
const INNER: [number, number][] = [[0.075, 0.0], [0.075, 0.12], [0.1, 0.16], [0.155, 0.24], [0.19, 0.33], [0.2, 0.42]];
const OUTER: [number, number][] = [[0.17, 0.0], [0.15, 0.05], [0.14, 0.13], [0.19, 0.22], [0.235, 0.31], [0.245, 0.42]];
const toilet = () => {
  const g = new THREE.Group();
  const cer = new THREE.MeshPhysicalMaterial({ color: "#f7f9f8", roughness: 0.14, clearcoat: 1, clearcoatRoughness: 0.08, side: THREE.DoubleSide });
  const lathe = (p: [number, number][]) => new THREE.Mesh(new THREE.LatheGeometry(new THREE.SplineCurve(p.map(([x, y]) => new THREE.Vector2(x, y))).getPoints(30), 40, Math.PI / 2, Math.PI), cer);
  g.add(lathe(INNER), lathe(OUTER));
  const ip = new THREE.SplineCurve(INNER.map(([x, y]) => new THREE.Vector2(x, y))).getPoints(30), op = new THREE.SplineCurve(OUTER.map(([x, y]) => new THREE.Vector2(x, y))).getPoints(30);
  for (const s of [1, -1]) {
    const sh = new THREE.Shape([...ip.map((q) => new THREE.Vector2(q.x * s, q.y)), ...[...op].reverse().map((q) => new THREE.Vector2(q.x * s, q.y))]);
    const f = new THREE.Mesh(new THREE.ShapeGeometry(sh), std("#d5dee2", { roughness: 0.55, side: THREE.DoubleSide })); f.position.z = 0.001; g.add(f);
  }
  // seat ring (back half), cistern with lid and chrome lever on the left
  const seat = new THREE.Mesh(new THREE.TorusGeometry(0.215, 0.018, 12, 40, Math.PI), cer); seat.rotation.x = -Math.PI / 2; seat.position.y = 0.437; g.add(seat);
  g.add(bx(0.21, 0.4, 0.36, cer, -0.36, 0.42, -0.19), bx(0.24, 0.035, 0.4, cer, -0.36, 0.82, -0.19), bx(0.12, 0.42, 0.2, cer, -0.27, 0.0, -0.2));
  const chrome = new THREE.MeshStandardMaterial({ color: "#dfe5ea", metalness: 1, roughness: 0.15 });
  const lever = new THREE.Group(); lever.position.set(-0.4, 0.74, 0.0);
  const bar = bx(0.12, 0.022, 0.018, chrome, 0.05, -0.011, 0.02); const kn = new THREE.Mesh(new THREE.SphereGeometry(0.017, 16, 12), chrome); kn.position.z = 0.015;
  lever.add(bar, kn); g.add(lever);
  // the lid standing open against the cistern
  const lid = new THREE.Mesh(new THREE.CylinderGeometry(0.205, 0.205, 0.022, 40), cer); lid.rotation.z = Math.PI / 2 + 0.1; lid.scale.z = 0.9; lid.position.set(-0.225, 0.66, -0.12); g.add(lid);
  // a paper roll on the wall
  const roll = new THREE.Mesh(new THREE.CylinderGeometry(0.065, 0.065, 0.13, 28), std("#f3efe6", { roughness: 0.95 })); roll.rotation.z = Math.PI / 2; roll.position.set(0.62, 0.56, -0.5); g.add(roll);
  g.add(bx(0.13, 0.17, 0.004, std("#f3efe6", { roughness: 0.95 }), 0.62, 0.39, -0.436), bx(0.19, 0.016, 0.016, chrome, 0.62, 0.552, -0.5));
  return { g, lever };
};

export const Trap: React.FC<ThingP> = ({ t, D, mode }) => {
  const m = useMemo(() => {
    const g = new THREE.Group();
    const T = toilet();
    const n = CL.pts.length - 1;
    const pipeM = new THREE.MeshPhysicalMaterial({ color: "#e4e9ec", roughness: 0.3, clearcoat: 0.6, side: THREE.DoubleSide });
    const cutM = new THREE.MeshStandardMaterial({ color: "#f2b33d", roughness: 0.4, emissive: "#f2a61f", emissiveIntensity: 0 });
    const inner = new THREE.Mesh(sweep(halfSec(PR), 0, n), pipeM);
    const rimA = new THREE.Mesh(sweep([[PR, 0.002], [PR + PW, 0.002]], 0, n), cutM), rimB = new THREE.Mesh(sweep([[-PR - PW, 0.002], [-PR, 0.002]], 0, n), cutM);
    cutM.side = THREE.DoubleSide;
    // water: a flat cut face + body filling the pipe up to the crest, clipped at the level; plus the running flush
    const clip = new THREE.Plane(v(0, -1, 0), LEVEL);
    const waterM = new THREE.MeshPhysicalMaterial({ color: "#3f9fd2", roughness: 0.08, clearcoat: 1, transparent: true, opacity: 0.9, side: THREE.DoubleSide, clippingPlanes: [clip],
      emissive: "#0d4c74", emissiveIntensity: 0.35 });
    const water = new THREE.Mesh(sweep([[-PR * 0.98, -0.003], [PR * 0.98, -0.003]], 0, CL.crest), waterM);
    const surf = [0, 0.34].map((x) => { const s = new THREE.Mesh(new THREE.CircleGeometry(PR * 0.98, 24, 0, Math.PI), new THREE.MeshPhysicalMaterial({ color: "#a9def5", roughness: 0.03, clearcoat: 1, side: THREE.DoubleSide }));
      s.rotation.x = -Math.PI / 2; s.position.set(x, LEVEL, -0.002); return s; });
    const ft = flowTex().clone(); ft.needsUpdate = true; ft.repeat.set(1, 1.6);
    const flowM = new THREE.MeshPhysicalMaterial({ color: "#ffffff", map: ft, roughness: 0.15, clearcoat: 1, transparent: true, opacity: 0, side: THREE.DoubleSide });
    const flow = new THREE.Mesh(sweep([[-PR * 0.95, -0.001], [PR * 0.95, -0.001]], 0, n), flowM);
    const bowlM = new THREE.MeshPhysicalMaterial({ color: "#6fbfe4", roughness: 0.06, clearcoat: 1, transparent: true, opacity: 0.85, side: THREE.DoubleSide });
    const bowl = new THREE.Mesh(new THREE.CircleGeometry(1, 40, 0, Math.PI), bowlM); bowl.rotation.x = -Math.PI / 2;
    // falling sheet of water inside the bowl during the flush
    const sheetM = new THREE.MeshPhysicalMaterial({ color: "#ffffff", map: ft, transparent: true, opacity: 0, side: THREE.DoubleSide, roughness: 0.2 });
    const sheet = new THREE.Mesh(new THREE.LatheGeometry(new THREE.SplineCurve(INNER.map(([x, y]) => new THREE.Vector2(x * 0.97, y))).getPoints(24), 36, Math.PI / 2, Math.PI), sheetM);
    // the ground in front of the bend (question: solid; bend: slides away)
    const st = soilTex().clone(); st.needsUpdate = true;
    const lidM = std("#ffffff", { map: st, roughness: 1, transparent: true });
    const lid = new THREE.Mesh(new THREE.BoxGeometry(4.8, 1.0, 0.12), lidM); lid.position.set(0.3, -0.63, 0.14);
    g.add(T.g, inner, rimA, rimB, water, ...surf, flow, bowl, sheet, lid);
    shadow(g, true, true); water.castShadow = flow.castShadow = false;
    return { g, T, cutM, clip, water, surf, flowM, ft, bowl, sheetM, lid, lidM };
  }, []);
  const flushT = mode === "flush" ? sat((t - 0.15) / Math.min(2.1, D * 0.55)) : -1;
  const running = flushT >= 0 ? Math.sin(Math.PI * sat(flushT)) ** 0.5 : 0;
  m.T.lever.rotation.z = mode === "flush" ? -0.55 * Math.max(0, 1 - Math.abs(t - 0.25) / 0.35) : 0;
  m.flowM.opacity = m.sheetM.opacity = 0.95 * running;
  m.flowM.visible = m.sheetM.visible = running > 0.01;
  m.ft.offset.y = -t * 2.2;
  const refill = mode === "flush" ? sm(Math.min(2.1, D * 0.55) * 0.6, Math.min(2.1, D * 0.55) + 0.25, t) : 1;
  const lvl = mode === "flush" && t > 0.4 ? mix(-0.72, LEVEL, refill) : LEVEL;
  const wob = 0.004 * Math.sin(t * 5) * (mode === "gas" ? 1.6 : 1);
  m.clip.constant = lvl + wob;
  m.surf.forEach((s, i) => { s.position.y = lvl + wob * (i ? 1 : -1); });
  // the pool in the bowl sits on top of its own water: shown only while the flush runs down
  const by = mix(0.3, 0.13, sm(0.1, 0.8, flushT));
  m.bowl.visible = mode === "flush" && flushT < 0.8;
  m.bowl.position.y = by; m.bowl.scale.setScalar(mix(0.08, 0.175, sat((by - 0.12) / 0.2)));
  m.cutM.emissiveIntensity = mode === "bend" ? 0.9 * sm(0.35, 0.6, t / D) * (0.7 + 0.3 * Math.sin(t * 6)) : 0;
  const open = mode === "question" ? 0 : mode === "bend" ? sm(0.08, 0.42, t / D) : 1;
  m.lid.visible = open < 0.99;
  m.lid.position.y = -0.63 - 0.9 * open; m.lidM.opacity = 1 - 0.95 * sm(0.5, 1, open);
  // sewer gas
  const gas: Part[] = [];
  const G: V3 = [0.5, 0.82, 0.22];
  const show = mode === "question" || mode === "gas" || mode === "bend" || mode === "wide";
  if (show) {
    for (let i = 0; i < 60; i++) {                                 // drifting in the sewer main
      const x = ((h1(i, 1) * 3 + t * 0.1 * (0.5 + h1(i, 2))) % 3) - 1.2;
      gas.push({ p: [x, SEWER_Y + 0.02 + 0.17 * h1(i, 3) + 0.02 * Math.sin(t * 1.4 + i), 0.12], s: 0.06 + 0.07 * h1(i, 4), c: G, a: 0.4, r: t * 0.3 + i });
    }
    const n = CL.pts.length - 1;
    const end = CL.pts.findIndex((p, i) => i > CL.crest - 16 && p.x > 0.33 && p.y > LEVEL + 0.02);      // the water face on the sewer side
    const N = mode === "gas" ? 90 : mode === "question" ? 60 : 0;
    const rise = mode === "gas" ? sm(0, 0.35 * D, t) : 1;
    for (let i = 0; i < N; i++) {
      const ph = (h1(i, 7) + t * (0.22 + 0.1 * h1(i, 8))) % 1;
      const u = Math.min(ph, rise);
      const k = n - u * (n - end);
      const c = CL.pts[Math.round(k)], nn = NORM[Math.round(k)];
      const o = (h1(i, 9) - 0.5) * 2 * PR * 0.65;
      const stop = sm(0.86, 1, u);                                  // it piles up against the water and rolls back
      gas.push({ p: [c.x + nn.x * o + 0.012 * Math.sin(t * 5 + i) * stop, c.y + nn.y * o + 0.015 * stop * Math.abs(Math.sin(t * 4 + i * 2)), 0.01], s: 0.035 + 0.025 * h1(i, 10), c: G,
        a: 0.6 * sm(0, 0.06, ph) * (1 - sm(0.93, 1, ph)), r: t + i });
    }
    if (mode === "question") for (let i = 0; i < 46; i++) {          // curling up through the ground under the toilet: will it get in?
      const ph = (h1(i, 17) + t * 0.2) % 1;
      gas.push({ p: [0.35 - 0.3 * ph + 0.16 * Math.sin(ph * 7 + i * 1.7), SEWER_Y + 0.2 + 1.0 * ph, 0.24], s: 0.06 + 0.08 * h1(i, 18), c: G, a: 0.34 * Math.sin(Math.PI * ph), r: t * 0.5 + i });
    }
  }
  return (
    <>
      <primitive object={m.g} />
      <Billboards parts={gas} cap={260} map={puffTex()} order={6} light={[-0.4, 0.8, 0.5]} shade={0.35} />
    </>
  );
};

export const trapCam = (t: number, D: number, mode: string, seed: number): CamOut => {
  const u = sat(t / D), e = sm(0, 1, u), side = seed % 2 ? 1 : -1;
  const K: Record<string, [number, number, number, number, number, number]> = {    // x, y, distance: start -> end
    question: [0.12, 0.02, 5.7, 0.1, 0.08, 5.2], bend: [0.14, -0.15, 4.3, 0.28, -0.58, 3.2], flush: [0.14, -0.05, 4.2, 0.27, -0.55, 3.3],
    gas: [0.36, -0.8, 3.5, 0.36, -0.62, 2.8], wide: [0.15, -0.3, 4.5, 0.15, -0.28, 4.8],
  };
  const k = K[mode] ?? K.wide;
  const x = mix(k[0], k[3], e), y = mix(k[1], k[4], e), d = mix(k[2], k[5], e);
  const az = side * mix(0.14, -0.1, e);
  const look = v(x, y, 0), pos = v(x + Math.sin(az) * d, y + 0.28, Math.cos(az) * d);
  return { pos, look, fov: 34, focus: pos.distanceTo(look) };
};
