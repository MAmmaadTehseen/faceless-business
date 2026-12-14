// explain3d/worlds.tsx: planets as things you can hold next to each other (2026-12-14). Colours drawn in code; no logos, no people.
//   set   deepSpace: near-black space with stars
//   thing saturn: whole (Saturn turns, its rings tilt), chunks (fly into the rings: ice and rock), thin (the rings edge-on, a thin
//         line), lanes (inner lumps overtake outer ones), torn (an icy moon comes close and breaks into a ring)
//   thing giants: grape (Earth as a grape, Jupiter as a basketball on a table), across (eleven Earths line up across Jupiter),
//         fill (Earths pour into a hollow glass Jupiter), spin (Jupiter spins next to a slower Earth), wide
import React, { useMemo } from "react";
import * as THREE from "three";
import { CamOut } from "./look";
import { Lib, SetDef, ThingP, bx, canvasTex, h1, plane, sat, shadow, sm, std } from "./lib";
import { ball, clear, done, glow, inst, mesh, mix, orb, put, rod, v } from "./bits";

export const deepSpace = (_L: Lib, mode = ""): SetDef => {
  const g = new THREE.Group(), table = mode === "grape";
  if (table) { const w = new THREE.Mesh(new THREE.CylinderGeometry(40, 40, 90, 40, 1, true), std("#26466e", { roughness: 1, side: THREE.BackSide })); g.add(w, bx(60, 0.4, 24, std("#b9794a", { roughness: 0.55 }), 0, -0.4, 0)); for (let i = 0; i < 8; i++) g.add(plane(60, 0.05, std("#8d5730", { roughness: 1 }), 0, 0.004, -10 + i * 3, -Math.PI / 2)); shadow(g, true, true); }
  else { const s = inst(new THREE.SphereGeometry(1, 6, 5), glow("#ffffff", 1.1), 900); for (let i = 0; i < 900; i++) { const a = h1(i, 1) * 6.283, z = h1(i, 2) * 2 - 1, r = Math.sqrt(1 - z * z), d = 150; put(s, i, Math.cos(a) * r * d, z * d, Math.sin(a) * r * d, 0.06 + 0.22 * h1(i, 3) ** 5); } s.castShadow = false; done(s); g.add(s); }
  return { group: g, hdr: "lab", bg: table ? "#26466e" : "#070b1c", exposure: 1.0, env: table ? 0.6 : 0.14, tone: "neutral", sat: 1.15, con: 0.2, blur: 0.25, warm: 0.2, ao: false, key: { dir: table ? [-0.5, 1, 0.7] : [-0.9, 0.45, 0.65], int: table ? 2.6 : 3.4, color: "#fff3dd" },
    slots: { work: { x: 0, z: 0, ry: 0 }, stand: [], path: [], thing: [0, 0, 0] }, subject: [0, 0, 0], cam: { dist: 12, height: 1, az: 0 } };
};
const bandsTex = (cols: string[], wob: number, spot: boolean) => { const t = canvasTex(1024, 512, (c) => {
  const n = cols.length; for (let y = 0; y < 512; y++) { const k = (y / 512) * n, i = Math.floor(k), a = new THREE.Color(cols[i]), b = new THREE.Color(cols[Math.min(n - 1, i + 1)]); a.lerp(b, sm(0.6, 1, k - i)); c.fillStyle = `#${a.getHexString(THREE.LinearSRGBColorSpace)}`; c.fillRect(0, y, 1024, 1); }
  for (let j = 0; j < 220; j++) { const y = h1(j, 1) * 512, x = h1(j, 2) * 1024, l = 60 + 220 * h1(j, 3); c.strokeStyle = h1(j, 4) < 0.5 ? "rgba(255,245,225,0.22)" : "rgba(110,62,34,0.2)"; c.lineWidth = 2 + 5 * h1(j, 5); for (const dx of [0, -1024]) { c.beginPath(); for (let q = 0; q <= 12; q++) c.lineTo(x + dx + (q / 12) * l, y + wob * Math.sin(q * 1.1 + j)); c.stroke(); } }
  if (spot) { c.fillStyle = "#f6dcc0"; c.beginPath(); c.ellipse(560, 330, 74, 42, 0, 0, 7); c.fill(); c.fillStyle = "#cf5a35"; c.beginPath(); c.ellipse(560, 330, 56, 30, 0, 0, 7); c.fill(); c.strokeStyle = "#f3a27c"; c.lineWidth = 5; c.beginPath(); c.ellipse(560, 330, 34, 15, 0, 0, 7); c.stroke(); }
}); t.wrapS = THREE.RepeatWrapping; return t; };
const JUP = ["#a98668", "#c9a884", "#8d5a3c", "#ead7bb", "#b9774c", "#f3e6cf", "#9c5a38", "#efdcc0", "#c58a5e", "#e6cfae", "#a5805f", "#8f755e"], SATC = ["#b59a68", "#d8bf8c", "#c8a873", "#ecd9ab", "#d9bd86", "#f2e3ba", "#dcc28c", "#caa96f", "#b8975f"];
const earthTex = () => canvasTex(512, 256, (c) => { c.fillStyle = "#2f7fd0"; c.fillRect(0, 0, 512, 256); c.fillStyle = "#58ad55"; for (let i = 0; i < 26; i++) { c.beginPath(); c.ellipse(h1(i, 1) * 512, 50 + h1(i, 2) * 150, 18 + 34 * h1(i, 3), 12 + 22 * h1(i, 4), h1(i, 5) * 3, 0, 7); c.fill(); } c.fillStyle = "rgba(255,255,255,0.85)"; c.fillRect(0, 0, 512, 16); c.fillRect(0, 240, 512, 16); for (let i = 0; i < 22; i++) { c.beginPath(); c.ellipse(h1(i, 6) * 512, 30 + h1(i, 7) * 200, 30 + 40 * h1(i, 8), 5, 0, 0, 7); c.fill(); } });

const RIN = 2.75, ROUT = 5.1;
export const Saturn: React.FC<ThingP> = ({ t, D, mode, vt }) => {
  const m = useMemo(() => {
    const g = new THREE.Group(), tilt = new THREE.Group(), p = ball(2, std("#ffffff", { map: bandsTex(SATC, 2, false), roughness: 0.9 }), 0, 0, 0, 64); p.scale.y = 0.92;
    const rg = new THREE.RingGeometry(RIN, ROUT, 160, 1), pos = rg.getAttribute("position"), uv = rg.getAttribute("uv"); for (let i = 0; i < pos.count; i++) uv.setXY(i, (Math.hypot(pos.getX(i), pos.getY(i)) - RIN) / (ROUT - RIN), 0.5);
    const rt = canvasTex(1024, 8, (c) => { for (let x = 0; x < 1024; x++) { const k = x / 1024, gap = k > 0.66 && k < 0.715 ? 0.05 : 1, e = 0.55 + 0.45 * h1(Math.floor(x / 5), 3), a = gap * (k < 0.16 ? 0.35 : 0.95) * e; c.fillStyle = `rgba(${210 + 35 * h1(Math.floor(x / 9), 5)},${186 + 34 * h1(Math.floor(x / 9), 5)},${146 + 30 * h1(Math.floor(x / 9), 6)},${a})`; c.fillRect(x, 0, 1, 8); } });
    const ring = new THREE.Mesh(rg, new THREE.MeshStandardMaterial({ map: rt, transparent: true, side: THREE.DoubleSide, roughness: 1, emissive: "#8a7452", emissiveIntensity: 0.35, emissiveMap: rt })); ring.rotation.x = -Math.PI / 2; ring.receiveShadow = true;
    tilt.add(p, ring); g.add(tilt);
    const ice = new THREE.IcosahedronGeometry(1, 1), q = ice.getAttribute("position"); for (let i = 0; i < q.count; i++) { const k = 0.78 + 0.4 * h1(Math.round(q.getX(i) * 90) + Math.round(q.getY(i) * 170) + Math.round(q.getZ(i) * 310), 2); q.setXYZ(i, q.getX(i) * k, q.getY(i) * k, q.getZ(i) * k); } ice.computeVertexNormals();
    const rock = inst(ice, std("#ffffff", { roughness: 0.7, flatShading: true, emissive: "#22304a", emissiveIntensity: 0.35 }), 620); for (let i = 0; i < 620; i++) rock.setColorAt(i, new THREE.Color(["#e9f4ff", "#cfe3f5", "#b79a7c", "#f6f1e4"][Math.floor(h1(i, 9) * 4)]));
    const moon = mesh(ice.clone(), std("#d9e6f2", { roughness: 0.8, flatShading: true })), hot = glow("#ffd27a", 1.2), hl = ball(0.14, hot, 0, 0, 0), hl2 = ball(0.14, glow("#7ee0ff", 1.2), 0, 0, 0);
    g.add(rock, moon, hl, hl2); return { g, tilt, p, ring, rock, moon, hl, hl2 };
  }, []);
  const u = sat(t / D), close = mode === "chunks" || mode === "lanes"; m.p.rotation.y = vt * 0.35; m.tilt.rotation.set(mode === "thin" ? 0 : 0.0, 0, 0); m.ring.rotation.z = vt * 0.12;
  m.rock.visible = close || mode === "torn"; m.moon.visible = mode === "torn"; m.hl.visible = m.hl2.visible = mode === "lanes"; m.ring.visible = mode !== "torn" || u > 0.7; (m.ring.material as THREE.Material).opacity = mode === "torn" ? sm(0.7, 1, u) : close ? 0.5 : 1;
  if (close) { for (let i = 0; i < 620; i++) { const r = 3.0 + 1.9 * h1(i, 1), w = (mode === "lanes" ? 1.5 : 0.6) * Math.pow(3 / r, 1.5), a = h1(i, 2) * 1.5 - 0.75 + (((w * vt * 0.35 + h1(i, 7) * 1.5) % 1.5) - 0.75) * 1, s = 0.012 + 0.075 * h1(i, 3) ** 3; put(m.rock, i, Math.sin(a) * r, (h1(i, 4) - 0.5) * 0.16, Math.cos(a) * r, s, [vt * h1(i, 5), vt, i]); } }
  if (mode === "lanes") { const A = (r: number) => -0.5 + (t * 1.5 * 0.35 * Math.pow(3 / r, 1.5) * 1.1); m.hl.position.set(Math.sin(A(3.2)) * 3.2, 0.12, Math.cos(A(3.2)) * 3.2); m.hl2.position.set(Math.sin(A(4.7)) * 4.7, 0.12, Math.cos(A(4.7)) * 4.7); }
  if (mode === "torn") { const a0 = -1.2 + 1.0 * u, k = sm(0.3, 0.42, u), c = v(Math.sin(a0) * 3.9, 0, Math.cos(a0) * 3.9); m.moon.visible = k < 0.6; m.moon.position.copy(c); m.moon.scale.setScalar(0.55 * (1 - k)); m.moon.scale.z *= 1 + 0.5 * sm(0.1, 0.35, u); m.moon.rotation.y = t;
    const sp = sm(0.34, 1, u); for (let i = 0; i < 620; i++) { const r = mix(3.9 + (h1(i, 1) - 0.5) * 0.7, 2.85 + 2.1 * h1(i, 1), sp), a = a0 + (h1(i, 2) - 0.5) * mix(0.2, 6.283, sp), y = (h1(i, 4) - 0.5) * mix(0.8, 0.05, sp); put(m.rock, i, Math.sin(a) * r, y, Math.cos(a) * r, k * (0.02 + 0.08 * h1(i, 3) ** 2), [t * h1(i, 5) * 3, t, i]); } }
  done(m.rock); return <primitive object={m.g} />;
};
export const saturnCam = (t: number, D: number, mode: string, seed: number): CamOut => {
  const e = sm(0, 1, sat(t / D)), s = seed % 2 ? 1 : -1, F = -99;
  if (mode === "chunks") return orb(v(0, 0, mix(4.4, 3.9, e)), mix(7, 1.5, e), mix(0.5, 0.2, e), mix(0.5, 0.2, e), 40, F);
  if (mode === "thin") return orb(v(0, 0, 0), mix(17, 14, e), mix(0.34, 0.004, sm(0, 0.75, sat(t / D))), mix(0.3, 0.05, e), 40, F);
  if (mode === "lanes") return orb(v(0, -0.5, 4.2), mix(6.8, 6.0, e), mix(1.0, 0.8, e), mix(-0.1, 0.1, e), 40, F);
  if (mode === "torn") return orb(v(0, -0.2, 0), mix(15, 17, e), mix(0.42, 0.5, e), mix(-0.5, -0.1, e), 40, F);
  return orb(v(0, 0, 0), mix(20, 17, e), mix(0.5, 0.3, e), s * mix(0.5, 0.1, e), 40, F);
};

const JR = 2.4, ER = JR / 11;
const ROW = (17 - JR - ER) / Math.sqrt(17 * 17 - JR * JR);   // the row stands nearer to the camera (17 away): shrunk so eleven Earths end exactly at the planet's edge
export const Giants: React.FC<ThingP> = ({ t, D, mode, vt }) => {
  const m = useMemo(() => {
    const g = new THREE.Group(), jm = std("#ffffff", { map: bandsTex(JUP, 4, true), roughness: 0.85 }), j = ball(JR, jm, 0, 0, 0, 72), et = earthTex(), em = std("#ffffff", { map: et, roughness: 0.6 }), es = inst(new THREE.SphereGeometry(ER, 18, 12), em, 420), big = ball(ER * 2.2, em, 0, 0, 0, 40);
    const shell = mesh(new THREE.SphereGeometry(JR, 56, 36), clear("#ffdcae", 0.2)), rimr = mesh(new THREE.TorusGeometry(JR, 0.035, 10, 90), glow("#ffd9a0", 0.9));
    const orange = canvasTex(512, 256, (c) => { c.fillStyle = "#e2732c"; c.fillRect(0, 0, 512, 256); for (let i = 0; i < 2600; i++) { c.fillStyle = h1(i, 3) < 0.5 ? "rgba(255,170,100,0.35)" : "rgba(120,44,10,0.3)"; c.beginPath(); c.arc(h1(i, 1) * 512, h1(i, 2) * 256, 2, 0, 7); c.fill(); } c.strokeStyle = "#2a1208"; c.lineWidth = 6; c.beginPath(); c.moveTo(0, 128); c.lineTo(512, 128); c.stroke(); for (const x of [0, 128, 256, 384, 512]) { c.beginPath(); c.moveTo(x, 0); c.lineTo(x, 256); c.stroke(); } });
    const bb = ball(2.4, std("#ffffff", { map: orange, bumpMap: orange, bumpScale: 1, roughness: 0.75 }), 0, 2.4, 0, 56), grape = ball(0.22, new THREE.MeshPhysicalMaterial({ color: "#7b3fb0", roughness: 0.2, clearcoat: 0.7 }), 0, 0.22, 0), stem = rod(v(0, 0.2, 0), v(0.05, 0.34, 0), 0.02, std("#6b8b3a")); grape.add(stem);
    g.add(j, es, big, shell, rimr, bb, grape); return { g, j, es, big, shell, rimr, bb, grape };
  }, []);
  const u = sat(t / D), n = 420; for (const o of [m.j, m.es, m.big, m.shell, m.rimr, m.bb, m.grape]) o.visible = false;
  if (mode === "grape") { const k = sm(0.3, 0.5, u), b = Math.abs(Math.cos(sat((u - 0.5) / 0.3) * Math.PI * 1.5)) * (1 - sat((u - 0.5) / 0.3)) * 0.9; m.grape.visible = m.bb.visible = true; m.grape.position.set(mix(-2.0, 1.9, sm(0, 0.34, u)), 0.22, 2.7); m.grape.rotation.z = -mix(0, 36, sm(0, 0.3, u)); m.bb.position.set(-0.9, 2.4 + (1 - k) * 12 + (u > 0.5 ? b : 0), 0); m.bb.rotation.set(0.3, t * 0.8, 0.3); m.bb.visible = u > 0.28; }
  else if (mode === "fill") { m.shell.visible = m.es.visible = m.rimr.visible = true; m.rimr.rotation.y = t * 0.3; const c = mix(0.08, 1, u);
    for (let i = 0; i < n; i++) { const l = i / n, st = l * c * 0 + l * 0.9, k = sat((u - st) / 0.09), lev = -JR + 0.25 + 2 * (JR - 0.3) * Math.pow(l, 0.86), rr = Math.sqrt(Math.max(0, (JR - 0.25) ** 2 - lev * lev)) * Math.sqrt(h1(i, 1)), a = h1(i, 2) * 6.283; put(m.es, i, Math.cos(a) * rr * Math.min(1, k * 1.4), mix(5.4, lev, k * k), Math.sin(a) * rr * Math.min(1, k * 1.4), k > 0 ? 1 : 0.0001, [i, t * 0.6 + i, 0]); } done(m.es); }
  else if (mode === "across") { m.j.visible = m.es.visible = true; m.j.rotation.y = vt * 0.3; for (let i = 0; i < n; i++) { const k = i < 11 ? sm(i * 0.06, i * 0.06 + 0.13, u) : 0; put(m.es, i, (i - 5) * ER * 2 * ROW, mix(3.4, 0, k), JR + ER + 0.05, k > 0 ? ROW : 0.0001, [0, vt + i, 0]); } done(m.es); }
  else { m.j.visible = m.big.visible = true; m.j.rotation.set(0.05, vt * (mode === "spin" ? 2.4 : 0.5), 0); m.big.position.set(3.0, mode === "spin" ? 0.6 : 1.5, 1.0); m.big.rotation.y = vt * (mode === "spin" ? 1.0 : 0.3); m.big.scale.setScalar(mode === "spin" ? 1 : 1 / 2.2); }
  return <primitive object={m.g} />;
};
export const giantsCam = (t: number, D: number, mode: string, seed: number): CamOut => {
  const e = sm(0, 1, sat(t / D)), s = seed % 2 ? 1 : -1, F = -99;
  if (mode === "grape") return orb(v(-0.3, mix(0.6, 1.7, e), 0), mix(12.5, 17, e), 0.16, mix(0.1, -0.05, e), 40);
  if (mode === "across") return orb(v(0, -0.2, 0), mix(16.5, 17.5, e), mix(0.12, 0.2, e), mix(-0.3, 0, e), 40, F);
  if (mode === "fill") return orb(v(0, 0.5, 0), mix(15, 13.5, e), 0.12, mix(-0.3, 0.2, e), 40, F);
  if (mode === "spin") return orb(v(0.6, -0.4, 0), mix(18, 17, e), 0.08, mix(0.1, -0.05, e), 40, F);
  return orb(v(0.4, -0.4, 0), mix(19, 16.5, e), mix(0.16, 0.08, e), s * mix(0.16, 0, e), 40, F);
};
