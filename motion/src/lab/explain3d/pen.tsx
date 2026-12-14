// explain3d/pen.tsx: a ballpoint pen, cut open at the tip (2026-12-14). No hands, no people.
//   set   penDesk: ruled paper on a desk (giant scale)
//   thing pen: write (the pen writes a loop by itself), ball (the cut-open tip: ball, socket, thick ink), roll (the ball rolls and
//         lays a blue line), ink (the ink column in the clear barrel sinks), marble (a marble rolls through a puddle and leaves a
//         trail), blot (a fountain pen nib blots), wide (the pen stands beside a finished line)
import React, { useMemo } from "react";
import * as THREE from "three";
import { CamOut } from "./look";
import { Lib, SetDef, ThingP, bx, canvasTex, h1, plane, sat, shadow, sm, std } from "./lib";
import { aim, ball, clear, inst, done, put, mesh, metal, mix, orb, reveal, rod, studio, tube, v } from "./bits";

const INKC = "#1d3fd1";
let _paper: THREE.Texture | null = null;
const paper = () => (_paper ??= (() => { const t = canvasTex(1024, 1024, (c) => {
  c.fillStyle = "#f7f1e2"; c.fillRect(0, 0, 1024, 1024);
  for (let i = 0; i < 5200; i++) { c.strokeStyle = h1(i, 4) < 0.5 ? "rgba(180,160,120,0.22)" : "rgba(255,255,255,0.6)"; c.lineWidth = 1 + 2 * h1(i, 5); const x = h1(i, 1) * 1024, y = h1(i, 2) * 1024, a = h1(i, 3) * 6.28, l = 8 + 26 * h1(i, 6); c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x + Math.cos(a) * l * 0.5 + 5, y + Math.sin(a) * l * 0.5, x + Math.cos(a) * l, y + Math.sin(a) * l); c.stroke(); }
}); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(5, 5); return t; })());
export const penDesk = (_L: Lib): SetDef => {
  const g = new THREE.Group();
  const s = studio(g, "#e7b36a", "#8a5a34", { key: { dir: [-0.6, 1, 0.6], int: 2.7, color: "#fff1dc" }, warm: 0.6 }, 60, -0.25);
  g.add(bx(52, 0.22, 52, std("#ffffff", { map: paper(), bumpMap: paper(), bumpScale: 1.5, roughness: 0.95 }), 0, -0.22, 0));
  for (let i = -6; i < 7; i++) g.add(plane(52, 0.07, std("#9cc3e6", { roughness: 1 }), 0, 0.006, i * 4, -Math.PI / 2));
  shadow(g, true, true); return s;
};
const R = 0.5;                                                                        // ball radius; the pen is about 18 units long
const buildPen = () => {
  const g = new THREE.Group(), brass = metal("#e3b24c", 0.25), open = { a: Math.PI * 0.72, l: Math.PI * 1.5 };
  brass.side = THREE.DoubleSide;
  const lathe = (p: [number, number][], m: THREE.Material, cut: boolean) => { const o = new THREE.Mesh(new THREE.LatheGeometry(p.map(([x, y]) => new THREE.Vector2(x, y)), 48, cut ? open.a - Math.PI / 2 : 0, cut ? open.l : Math.PI * 2), m); o.castShadow = !m.transparent; o.receiveShadow = true; return o; };
  const b = ball(R, new THREE.MeshPhysicalMaterial({ color: "#cfd6e2", metalness: 0.9, roughness: 0.16, map: canvasTex(256, 128, (c) => { c.fillStyle = "#e8edf5"; c.fillRect(0, 0, 256, 128); c.fillStyle = INKC; for (let i = 0; i < 9; i++) { c.beginPath(); c.ellipse(h1(i, 1) * 256, 30 + h1(i, 2) * 70, 26, 13, h1(i, 3) * 3, 0, 7); c.fill(); } }) }), 0, R, 0, 40);
  const ink = std(INKC, { roughness: 0.18 }), inkCone = lathe([[0.02, R * 1.96], [0.3, R * 1.86], [0.3, 2.2], [0.46, 3.2], [0.46, 5]], ink, false);
  const tip = lathe([[0.44, 0.34], [0.53, 0.46], [0.56, 0.8], [0.84, 3.1], [1.0, 5]], brass, true), inner = lathe([[0.5, 0.42], [0.51, 0.86], [0.33, 1.1], [0.33, 2.2], [0.5, 3.2], [0.5, 5]], std("#a97a26", { metalness: 0.6, roughness: 0.4, side: THREE.DoubleSide }), true);
  const barrel = lathe([[1.0, 5], [1.12, 5.4], [1.12, 17.5], [0.9, 18], [0, 18]], clear("#dff0ff", 0.3), false), col = mesh(new THREE.CylinderGeometry(0.46, 0.46, 1, 24), ink, [0, 5.5, 0]);
  const refill = mesh(new THREE.CylinderGeometry(0.56, 0.56, 12, 24, 1, true), clear("#ffffff", 0.22), [0, 11, 0]), cap = mesh(new THREE.CylinderGeometry(1.16, 1.16, 1.1, 32), std(INKC, { roughness: 0.35 }), [0, 17.9, 0]);
  const collar = mesh(new THREE.TorusGeometry(1.05, 0.13, 12, 40), metal("#e9edf3", 0.2), [0, 5.1, 0], [Math.PI / 2, 0, 0]);
  g.add(b, inkCone, tip, inner, refill, col, barrel, cap, collar);
  return { g, b, col };
};
const LOOP = Array.from({ length: 60 }, (_, i) => { const u = i / 59, a = u * Math.PI * 6; return v(-7 + 14 * u + 1.5 * Math.sin(a), 0.03, 1.9 * Math.cos(a) * (0.75 + 0.25 * Math.sin(u * 9))); });

export const Pen: React.FC<ThingP> = ({ t, D, mode, vt }) => {
  const m = useMemo(() => {
    const g = new THREE.Group(), p = buildPen(), ink = std(INKC, { roughness: 0.5 });
    const curve = new THREE.CatmullRomCurve3(LOOP), loop = tube(LOOP, 0.12, ink, 300); loop.scale.y = 0.25;
    const line = bx(1, 0.035, 0.4, ink, 0, 0, 0);
    const marble = ball(1, new THREE.MeshPhysicalMaterial({ color: "#f04f5f", roughness: 0.08, clearcoat: 1, map: canvasTex(256, 128, (c) => { c.fillStyle = "#ff6a5c"; c.fillRect(0, 0, 256, 128); c.lineWidth = 16; for (const [k, s] of [[0, "#ffe27a"], [80, "#ffffff"], [170, "#7fd6ff"]] as [number, string][]) { c.strokeStyle = s; c.beginPath(); c.moveTo(k, 0); c.bezierCurveTo(k + 70, 40, k - 40, 90, k + 40, 128); c.stroke(); } }) }), 0, 1, 0, 48);
    const wet = new THREE.MeshPhysicalMaterial({ color: "#3f86d8", roughness: 0.05, clearcoat: 1 }), puddle = mesh(new THREE.CylinderGeometry(2.2, 2.35, 0.05, 48), wet, [-3.4, 0.02, 0]); puddle.scale.set(1.15, 1, 0.8);
    const trail = bx(1, 0.04, 0.62, wet, 0, 0, 0), nib = new THREE.Group();
    const s = new THREE.Shape(); s.moveTo(0, 0); s.quadraticCurveTo(1.1, 2.2, 1.0, 4.4); s.lineTo(-1.0, 4.4); s.quadraticCurveTo(-1.1, 2.2, 0, 0);
    nib.add(mesh(new THREE.ExtrudeGeometry(s, { depth: 0.12, bevelEnabled: true, bevelSize: 0.04, bevelThickness: 0.04 }), metal("#e9c057", 0.22)), bx(0.05, 2.7, 0.2, std("#2a1d10"), 0, 0.2, 0.06), mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.22, 20), std("#2a1d10"), [0, 3, 0.08], [Math.PI / 2, 0, 0]), mesh(new THREE.CylinderGeometry(1.15, 1.0, 9, 32), std("#22304f", { roughness: 0.25 }), [0, 8.6, 0.05]));
    const blots = inst(new THREE.CylinderGeometry(1, 1, 1, 32), std(INKC, { roughness: 0.25 }), 9), drop = ball(0.2, ink);
    g.add(p.g, loop, line, marble, puddle, trail, nib, blots, drop);
    return { g, p, curve, loop, line, marble, puddle, trail, nib, blots, drop };
  }, []);
  const u = sat(t / D), P = m.p, macro = mode === "ball" || mode === "roll", writes = mode === "write" || mode === "wide", pen = macro || writes || mode === "ink";
  P.g.visible = pen; m.loop.visible = writes; m.line.visible = macro || mode === "ink"; m.marble.visible = m.puddle.visible = m.trail.visible = mode === "marble"; m.nib.visible = m.blots.visible = m.drop.visible = mode === "blot";
  if (writes) { const k = mode === "wide" ? 1 : 0.06 + 0.94 * sat(t / (D * 1.02)), q = m.curve.getPointAt(k); reveal(m.loop, k); P.g.position.set(q.x, 0, q.z); P.g.rotation.set(0.32, 0.2, -0.42 + 0.05 * Math.sin(t * 5)); P.b.rotation.set(t * 5, 0, -t * 4); if (mode === "wide") { P.g.position.set(5.4, 0.2, -1.6); P.g.rotation.set(0.1, vt * 0.5, -0.16); } }
  if (macro || mode === "ink") { const sp = mode === "ball" ? 0.55 : mode === "ink" ? 2.2 : 1.5, x = -4 + sp * t; P.g.position.set(x, 0, 0); P.g.rotation.set(0.05, 0, -0.2); P.b.rotation.set(0, 0, -(sp * t) / R + 0.2); m.line.scale.x = x + 26; m.line.position.set((x - 26) / 2, 0.02, 0); }
  const lv = mode === "ink" ? mix(10.6, 3.2, u) : 9; P.col.scale.y = lv; P.col.position.y = 5 + lv / 2;
  if (mode === "marble") { const x = mix(-9.5, 6.5, sm(0, 1, u * 0.85 + 0.08)), w = Math.max(0, x + 2.2); m.marble.position.set(x, 1, 0); m.marble.rotation.z = -x; m.trail.visible = w > 0.02; m.trail.scale.set(w, 1, 1 - 0.25 * u); m.trail.position.set(x - w / 2, 0.01, 0); m.puddle.scale.set(1.15 + 0.05 * Math.sin(t * 9) * sm(0.2, 0.3, u), 1, 0.8); }
  if (mode === "blot") { m.nib.position.set(0.3, 0.25 + 0.2 * Math.abs(Math.sin(t * 2.2)), 0); m.nib.rotation.set(0.5, 0, -0.35); for (let i = 0; i < 9; i++) { const a = h1(i, 1) * 6.28, d = i ? 1.1 + 2.3 * h1(i, 2) : 0, k = sm(0.06 + i * 0.07, 0.3 + i * 0.07, u) * (i ? 0.25 + 0.4 * h1(i, 3) : 1.7); put(m.blots, i, Math.cos(a) * d, 0.01, Math.sin(a) * d, [k, 0.04, k * 0.9]); } done(m.blots); const f = (t * 1.6) % 1; m.drop.position.set(0.25, 0.9 * (1 - f * f) + 0.05, 0.1); }
  return <primitive object={m.g} />;
};
export const penCam = (t: number, D: number, mode: string, seed: number): CamOut => {
  const u = sat(t / D), e = sm(0, 1, u), s = seed % 2 ? 1 : -1;
  if (mode === "ball") return orb(v(-4 + 0.55 * t, 1.25, 0), mix(8.2, 6.2, e), mix(0.12, 0.06, e), mix(0.35, 0.05, e));
  if (mode === "roll") return orb(v(-4.6 + 1.5 * t, 0.7, 0), mix(6.4, 7.6, e), mix(0.2, 0.3, e), mix(-0.35, 0.25, e));
  if (mode === "ink") return orb(v(-2.4 + 2.2 * t, mix(7.2, 6.4, e), 0), mix(22, 20, e), 0.1, mix(-0.2, 0.2, e));
  if (mode === "marble") return orb(v(mix(-4.2, 1.8, e), 0.7, 0), mix(11, 13, e), mix(0.4, 0.5, e), mix(-0.35, 0.2, e));
  if (mode === "blot") return orb(v(0.2, 1.2, 0), mix(12, 9.5, e), mix(0.34, 0.5, e), mix(0.45, 0.1, e));
  if (mode === "wide") return orb(v(0.6, 4.4, 0), mix(27, 30, e), 0.36, s * mix(0.3, 0.1, e));
  return orb(v(mix(-3.5, 3.5, e), 3.2, 0), mix(21, 19, e), mix(0.42, 0.36, e), mix(-0.3, 0.15, e));
};
void aim; void rod;
