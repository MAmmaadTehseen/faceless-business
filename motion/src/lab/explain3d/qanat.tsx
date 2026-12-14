// explain3d/qanat.tsx: a Persian qanat, the dry hillside cut open (2026-12-14). No people, no writing.
// Shape from UNESCO list 1506: a mother well sunk to the aquifer, an almost horizontal tunnel with a gentle slope, shafts at
// regular intervals that look like craters from above, an exit, channels to the fields. Slope exaggerated so it can be seen.
//   set   qanatHill   thing qanat: craters (a line of craters across the desert leads to a green field), aquifer (water in the
//         gravel under the mountain), well (the mother well sinks to the water), tunnel (the tunnel opens and water runs down it),
//         shafts (soil goes up the shafts, air goes down), exit (water runs out and the field turns green), wide
import React, { useMemo } from "react";
import * as THREE from "three";
import { CamOut } from "./look";
import { Lib, SetDef, ThingP, bx, canvasTex, h1, sat, shadow, sm, std } from "./lib";
import { ball, clear, done, inst, mesh, mix, orb, put, rod, v } from "./bits";

const X0 = -11, X1 = 13, WX = -7.6, EX = 7.4, SH = [-7.6, -4.9, -2.2, 0.5, 3.2, 5.6];
const top = (x: number) => (x < EX ? mix(6.2, 0.35, sm(-13, EX + 0.6, x)) + 0.06 * Math.sin(x * 2.3) : 0.12);
const tunY = (x: number) => mix(-0.55, 0.05, sat((x - EX) / (WX - EX)) * 1) * 1 + mix(0.5, 0, sat((x - WX) / (EX - WX)));
const aqY = (x: number) => 0.9 - 0.04 * (x - X0) + 0.06 * Math.sin(x * 1.4);          // top of the water in the gravel
const Zc = 0, DEP = 7;                                                             // cut face at z = 0, land runs back
const sandT = () => { const t = canvasTex(512, 512, (c) => { c.fillStyle = "#d9b47c"; c.fillRect(0, 0, 512, 512); for (let i = 0; i < 2600; i++) { c.fillStyle = h1(i, 4) < 0.5 ? "rgba(150,108,64,0.18)" : "rgba(250,226,178,0.22)"; const r = 1 + 9 * h1(i, 3) ** 3; c.beginPath(); c.ellipse(h1(i, 1) * 512, h1(i, 2) * 512, r * 2, r, 0, 0, 7); c.fill(); } }); t.wrapS = t.wrapT = THREE.RepeatWrapping; return t; };
export const qanatHill = (_L: Lib): SetDef => {
  const g = new THREE.Group(), st = sandT(), sand = std("#ffffff", { map: st, roughness: 1, side: THREE.DoubleSide }), soil = std("#b07c4c", { roughness: 1 }), deep = std("#8a5c3a", { roughness: 1 }), grav = std("#9c8468", { roughness: 1 });
  const nx = 120, pg = new THREE.PlaneGeometry(X1 - X0 + 40, 60, nx, 24); pg.rotateX(-Math.PI / 2); const p = pg.getAttribute("position"), uv = pg.getAttribute("uv"); for (let i = 0; i < p.count; i++) { const x = p.getX(i) + 1, z = -Math.abs(p.getZ(i) - 30), z1 = z; let y = top(x); for (const s of SH) { const d = Math.hypot(x - s, z1 - Zc); y += 0.34 * Math.exp(-(((d - 0.85) / 0.3) ** 2)); } y += x < EX ? 0.35 * Math.sin(x * 0.7 + z1 * 0.5) * sat(-z1 / 5 - 0.3) + 5 * sm(8, 30, -z1) * sat((4 - x) / 14) : 0; p.setXYZ(i, x, y, z1); uv.setXY(i, x * 0.2, z1 * 0.2); } pg.computeVertexNormals(); g.add(new THREE.Mesh(pg, sand));
  const face = (f0: (x: number) => number, f1: (x: number) => number, m: THREE.Material, z: number, a = X0 - 14, b = X1 + 14) => { const s = new THREE.Shape(), n = 120; for (let i = 0; i <= n; i++) { const x = mix(a, b, i / n); if (i) s.lineTo(x, f1(x)); else s.moveTo(x, f1(x)); } for (let i = n; i >= 0; i--) { const x = mix(a, b, i / n); s.lineTo(x, f0(x)); } s.closePath(); const o = new THREE.Mesh(new THREE.ShapeGeometry(s), m); o.position.z = z; g.add(o); return o; };
  const lip = (x: number) => { let y = top(x); for (const s of SH) y += 0.34 * Math.exp(-(((Math.abs(x - s) - 0.85) / 0.3) ** 2)); return y; };
  face(() => -9, () => -2.1, deep, 0.01); face(() => -2.1, lip, soil, 0);
  face(() => -2.1, (x) => Math.min(lip(x) - 0.3, 2.3 - 0.12 * (x - X0)), grav, 0.02, X0 - 14, -3.4);
  const peb = inst(new THREE.IcosahedronGeometry(1, 0), std("#ffffff", { roughness: 0.9, flatShading: true }), 420); for (let i = 0; i < 420; i++) { const x = mix(X0 - 6, -3.6, h1(i, 1)), y = mix(-2, Math.min(top(x) - 0.4, 2.2 - 0.12 * (x - X0)), h1(i, 2)), s = 0.05 + 0.13 * h1(i, 3); put(peb, i, x, y, 0.03, [s, s * 0.75, s * 0.4], [0, 0, h1(i, 4) * 3]); peb.setColorAt(i, new THREE.Color(["#c9b393", "#84705a", "#b39a7a", "#6e5f50"][i % 4])); } done(peb); g.add(peb);
  // three long broken ridge lines, higher over the water source (never single cones: those read as pyramids)
  for (let k = 0; k < 3; k++) { const s = new THREE.Shape(), n = 110; s.moveTo(-95, -6); for (let i = 0; i <= n; i++) { const x = -95 + (190 * i) / n, r = (f: number, q: number) => { const a = x * f + q, j = Math.floor(a), w = a - j; return mix(h1(j, 11 + k), h1(j + 1, 11 + k), w * w * (3 - 2 * w)); }; s.lineTo(x, 2.5 + k * 1.6 + 5 * Math.exp(-(((x + 34) / 34) ** 2)) + 4.2 * r(0.07, k * 5) + 2.1 * r(0.23, k) + 0.9 * r(0.7, 3)); } s.lineTo(95, -6); s.closePath();
    const m = new THREE.Mesh(new THREE.ShapeGeometry(s), std(["#b58a66", "#c39c7c", "#d0b296"][k], { roughness: 1 })); m.position.z = -40 - k * 9; g.add(m); }
  for (let i = 0; i < 5; i++) { const x = 9.2 + (i % 3) * 1.9, z = -4.8 - 1.6 * Math.floor(i / 3), h = 0.9 + 0.5 * h1(i, 4); g.add(bx(1.3, h, 1.1, std("#d8b183", { roughness: 1 }), x, 0.1, z)); if (i % 2) g.add(mesh(new THREE.SphereGeometry(0.5, 20, 10, 0, 6.3, 0, 1.6), std("#e2c095", { roughness: 1 }), [x, 0.1 + h, z])); g.add(bx(0.3, 0.55, 0.05, std("#5b3a22"), x - 0.2, 0.1, z + 0.56)); }
  shadow(g, true, true);
  return { group: g, hdr: "nature", bg: "#a9dcf3", fog: ["#e8d3a8", 40, 120], exposure: 1.0, env: 0.65, tone: "neutral", sat: 1.1, con: 0.18, blur: 0.25, warm: 0.6, ao: false, key: { dir: [0.35, 0.95, 0.7], int: 2.6, color: "#fff0cf" },
    slots: { work: { x: 0, z: 0, ry: 0 }, stand: [], path: [], thing: [0, 0, 0] }, subject: [0, 1, 0], cam: { dist: 18, height: 1, az: 0 } };
};
export const Qanat: React.FC<ThingP> = ({ t, D, mode, vt }) => {
  const m = useMemo(() => {
    const g = new THREE.Group(), dark = std("#3a2415", { roughness: 1 }), wet = new THREE.MeshPhysicalMaterial({ color: "#2fa8e6", roughness: 0.08, clearcoat: 1, emissive: "#0f6fb0", emissiveIntensity: 0.35 });
    const shafts = SH.map((x) => { const y0 = tunY(x), h = top(x) + 0.25 - y0, o = bx(0.5, h, 0.05, dark, x, y0, 0.06); o.userData = { y0, h }; g.add(o); return o; });
    const strip = (y: (x: number) => number, h: number, m2: THREE.Material, z: number) => { const n = 60, q = new THREE.PlaneGeometry(1, 1, n, 1), p = q.getAttribute("position"); for (let i = 0; i <= n; i++) { const x = mix(WX - 0.25, EX + 0.4, i / n); p.setXYZ(i, x, y(x) + h, z); p.setXYZ(i + n + 1, x, y(x), z); } q.computeVertexNormals(); const o = new THREE.Mesh(q, m2); g.add(o); return o; };
    const tun = strip((x) => tunY(x) - 0.35, 0.95, dark, 0.07), wat = strip((x) => tunY(x) - 0.33, 0.32, wet, 0.09);
    const aq = new THREE.Mesh(new THREE.PlaneGeometry(1, 1, 40, 1), new THREE.MeshBasicMaterial({ color: "#2fa8e6", transparent: true, opacity: 0.55, depthWrite: false })); g.add(aq);
    const gl = inst(new THREE.SphereGeometry(1, 10, 8), new THREE.MeshBasicMaterial({ color: "#dff5ff" }), 70), drops = inst(new THREE.SphereGeometry(1, 10, 8), wet, 160), soil = inst(new THREE.IcosahedronGeometry(1, 0), std("#c98f58", { roughness: 1, flatShading: true }), 60), air = inst(new THREE.SphereGeometry(1, 10, 8), clear("#ffffff", 0.75), 60);
    const chan = [bx(5.4, 0.06, 0.42, wet, EX + 2.8, 0.14, -0.35), bx(0.34, 0.06, 4.2, wet, EX + 1.9, 0.14, -2.3), bx(0.34, 0.06, 4.2, wet, EX + 4.1, 0.14, -2.3)]; chan.forEach((c) => g.add(c));
    const bl = new THREE.ConeGeometry(0.06, 1, 4); bl.translate(0, 0.5, 0); const crop = inst(bl, std("#ffffff", { roughness: 0.9 }), 700); crop.castShadow = false;
    const trees = [0, 1, 2, 3].map((i) => { const x = EX + 1 + i * 1.5, q = new THREE.Group(); q.add(rod(v(0, 0, 0), v(0, 1.3, 0), 0.09, std("#7a5232")), ball(0.62, std("#4fa04b"), 0, 1.7, 0, 14), ball(0.42, std("#66b858"), 0.35, 1.45, 0.15, 12)); q.position.set(x, 0.1, -4.2 - (i % 2) * 0.5); g.add(q); return q; });
    g.add(gl, drops, soil, air, crop); return { g, shafts, tun, wat, aq, gl, drops, soil, air, chan, crop, trees };
  }, []);
  const u = sat(t / D), openT = !["craters", "aquifer", "well"].includes(mode), all = mode === "shafts" || mode === "exit" || mode === "wide" || mode === "craters" || mode === "tunnel";
  m.shafts.forEach((o, i) => { const k = mode === "well" ? (i ? 0 : sm(0.05, 0.75, u)) : mode === "aquifer" ? 0 : 1, { y0, h } = o.userData as { y0: number; h: number }, hh = h * Math.max(0.001, k); o.visible = k > 0.01; o.scale.y = hh / h; o.position.y = y0 + h - hh / 2; void all; });
  const tk = mode === "tunnel" ? sm(0, 0.4, u) : openT || mode === "craters" ? 1 : 0, wk = mode === "tunnel" ? sm(0.3, 0.95, u) : tk, rev = (o: THREE.Mesh, k: number) => { o.visible = k > 0.01; o.geometry.setDrawRange(0, Math.floor(60 * k) * 6); }; rev(m.tun, tk); rev(m.wat, wk);
  const ak = mode === "aquifer" ? sm(0.05, 0.6, u) : 1, ap = m.aq.geometry.getAttribute("position") as THREE.BufferAttribute; for (let i = 0; i <= 40; i++) { const x = mix(X0 - 12, -3.7, i / 40), y = mix(-2.1, aqY(x) + 0.04 * Math.sin(x * 3 + vt * 2), ak); ap.setXYZ(i, x, y, 0.05); ap.setXYZ(i + 41, x, -2.1, 0.05); } ap.needsUpdate = true;
  for (let i = 0; i < 70; i++) { const k = (vt * 0.16 + h1(i, 1)) % 1, x = mix(WX, EX, k); put(m.gl, i, x, tunY(x) - 0.2 + 0.12 * h1(i, 2), 0.1, k < wk && tk > 0 ? [0.09, 0.018, 0.02] : 0.0001); } 
  for (let i = 0; i < 160; i++) { const aqm = mode === "aquifer" || mode === "well", k = (vt * (aqm ? 0.45 : 0.7) + h1(i, 1)) % 1; if (aqm) { const x = mix(X0 - 5, -4, h1(i, 2)), y1 = top(x) - 0.4, y0 = aqY(x); put(m.drops, i, x, mix(y1, y0, k), 0.1, mode === "aquifer" ? 0.06 : 0.0001); } else { const on = wk > 0.96 && (mode === "exit" || mode === "wide" || mode === "tunnel"); put(m.drops, i, EX + 0.3 + 0.75 * k, tunY(EX) - 0.05 - 0.16 * k * k + 0.1 * h1(i, 3) * 0.6, 0.1 - 0.4 * h1(i, 4), on ? 0.05 : 0.0001); } }
  for (let i = 0; i < 60; i++) { const s = SH[i % SH.length], k = (vt * 0.42 + h1(i, 1)) % 1, y0 = tunY(s), y1 = top(s) + 0.3, on = mode === "shafts", sd = i % 2 ? 1 : -1; put(m.soil, i, s - 0.12 + (k > 0.85 ? -(k - 0.85) * 5 : 0), k > 0.85 ? y1 + 0.25 - (k - 0.85) * 1.6 : mix(y0, y1, k / 0.85), 0.14, on && i % 2 ? 0.1 : 0.0001, [t * 2 + i, t, 0]); put(m.air, i, s + 0.13 + 0.03 * sd, mix(y1 + 0.5, y0 + 0.2, k), 0.14, on && i % 2 === 0 ? [0.045, 0.14, 0.045] : 0.0001); }
  done(m.gl, m.drops, m.soil, m.air);
  const gk = mode === "exit" ? sm(0.2, 0.9, u) : 1, c = new THREE.Color(); m.chan[0].scale.x = Math.max(0.01, mode === "exit" ? sm(0, 0.35, u) : 1); m.chan[0].position.x = EX + 0.1 + 2.7 * m.chan[0].scale.x; for (const k of [1, 2]) m.chan[k].visible = gk > 0.1;
  for (let i = 0; i < 700; i++) { const x = EX + 0.9 + 5.2 * h1(i, 1), z = -0.8 - 3.3 * h1(i, 2), kk = sm(0.5 * h1(i, 5), 0.5 * h1(i, 5) + 0.5, gk); put(m.crop, i, x, 0.12, z, [1, mix(0.18, 0.75 + 0.3 * h1(i, 3), kk), 1], [0.1 * Math.sin(vt * 2 + x), 0, 0.12 * Math.sin(vt * 1.7 + i)]); m.crop.setColorAt(i, c.set("#b99a5c").lerp(new THREE.Color(i % 3 ? "#5bb04e" : "#8fcf5a"), kk)); } done(m.crop); m.trees.forEach((q) => q.scale.setScalar(mix(0.5, 1, gk)));
  return <primitive object={m.g} />;
};
export const qanatCam = (t: number, D: number, mode: string, seed: number): CamOut => {
  const u = sat(t / D), e = sm(0, 1, u), s = seed % 2 ? 1 : -1, F = -30;
  if (mode === "craters") return orb(v(mix(-3, 3.4, e), 1.6, -1), mix(19, 17, e), mix(0.62, 0.5, e), mix(0.55, 0.35, e), 42, F);
  if (mode === "aquifer") return orb(v(-7.4, 1.6, 0), mix(17, 13, e), 0.06, mix(0.25, 0.05, e), 42, F);
  if (mode === "well") return orb(v(WX + 0.3, mix(3.6, 1.2, e), 0), mix(12.5, 10.5, e), 0.06, mix(-0.2, 0.1, e), 42, F);
  if (mode === "tunnel") return orb(v(mix(-5.6, 4.6, sm(0.15, 1, u)), 0.8, 0), mix(11, 12, e), 0.06, mix(0.15, -0.15, e), 42, F);
  if (mode === "shafts") return orb(v(mix(-2.4, 1.6, e), 1.6, 0), mix(12, 11, e), 0.12, mix(-0.2, 0.12, e), 42, F);
  if (mode === "exit") return orb(v(mix(7.6, 9.4, e), 0.5, -1), mix(9.5, 12, e), mix(0.2, 0.42, e), mix(-0.25, 0.2, e), 42, F);
  return orb(v(1, 1.4, 0), mix(27, 30, e), 0.2, s * mix(0.25, 0.1, e), 42, F);
};
