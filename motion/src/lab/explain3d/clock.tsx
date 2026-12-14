// explain3d/clock.tsx: a pendulum clock with its works open (2026-12-14). No people, no writing.
//   set   clockWall: a dark green wall and wooden shelf
//   thing clock: swing (the whole clock, pendulum swinging), tick (close: the rocking lever lets one tooth pass per swing),
//         weight (the weight sinks and its cord turns the drum), hands (the second hand steps with every swing),
//         free (a pendulum alone, big and small swings), wide
import React, { useMemo } from "react";
import * as THREE from "three";
import { CamOut } from "./look";
import { Lib, SetDef, ThingP, bx, plane, sat, shadow, sm, std } from "./lib";
import { aim, ball, mesh, metal, mix, orb, rod, studio, v } from "./bits";

const TEETH = 30, WY = 6.2, WR = 0.95, PV = 7.35, PL = 4.3;                            // escape wheel centre and radius, pivot, pendulum length
export const clockWall = (_L: Lib): SetDef => {
  const g = new THREE.Group(), s = studio(g, "#1d5a52", "#5b3a22", { key: { dir: [-0.6, 0.8, 0.9], int: 2.6, color: "#ffe9c6" }, practicals: [{ pos: [2.5, 8, 4], color: "#ffd9a0", int: 22, dist: 14 }] }, 40, 0);
  const wood = std("#7a4a28", { roughness: 0.55 }), dark = std("#4e2d18", { roughness: 0.6 });
  g.add(plane(60, 40, std("#20665c", { roughness: 0.95 }), 0, 10, -2.2));
  for (const x of [-2.1, 2.1]) g.add(bx(0.34, 10.2, 1.5, wood, x, 0.4, -0.8));
  g.add(bx(4.9, 0.5, 1.9, dark, 0, 0, -0.7), bx(4.9, 0.45, 1.9, dark, 0, 10.4, -0.7), bx(4.0, 10, 0.12, std("#2b1a10", { roughness: 0.9 }), 0, 0.5, -1.5), bx(3.4, 0.35, 1.5, dark, 0, 10.85, -0.7));
  shadow(g, true, true); return s;
};
export const Clock: React.FC<ThingP> = ({ t, D, mode, vt, accent }) => {
  const m = useMemo(() => {
    const g = new THREE.Group(), brass = metal("#e6b64f", 0.24), steel = metal("#dfe5ee", 0.2), hot = std(accent, { roughness: 0.35, emissive: accent, emissiveIntensity: 0.25 });
    const gear = (r: number, n: number, h: number, d: number, saw: boolean) => { const s = new THREE.Shape(); for (let i = 0; i < n; i++) { const a = (i / n) * 6.2832, b = 6.2832 / n; const P = (an: number, ra: number) => [Math.cos(an) * ra, Math.sin(an) * ra] as [number, number]; const q = saw ? [P(a, r - h), P(a + b * 0.1, r), P(a + b * 0.22, r), P(a + b * 0.75, r - h)] : [P(a, r - h), P(a + b * 0.2, r), P(a + b * 0.5, r), P(a + b * 0.7, r - h)]; q.forEach(([x, y], k) => (i + k ? s.lineTo(x, y) : s.moveTo(x, y))); } s.closePath();
      for (let k = 0; k < 5; k++) { const h2 = new THREE.Path(), a = (k / 5) * 6.2832; h2.absarc(Math.cos(a) * r * 0.5, Math.sin(a) * r * 0.5, r * 0.2, 0, 6.2832, true); s.holes.push(h2); } const ge = new THREE.ExtrudeGeometry(s, { depth: d, bevelEnabled: true, bevelSize: 0.012, bevelThickness: 0.012, bevelSegments: 1 }); ge.translate(0, 0, -d / 2); return ge; };
    const wheel = mesh(gear(WR, TEETH, 0.15, 0.12, true), brass, [0, WY, 0.1]); wheel.add(mesh(new THREE.CylinderGeometry(0.1, 0.1, 0.9, 16), steel, [0, 0, -0.3], [Math.PI / 2, 0, 0]));
    const big = mesh(gear(1.5, 60, 0.1, 0.12, false), brass, [0, 4.3, -0.75]), drum = mesh(new THREE.CylinderGeometry(0.5, 0.5, 0.7, 32), std("#8a5a30", { roughness: 0.6 }), [0, 4.3, -0.35], [Math.PI / 2, 0, 0]);
    const lever = new THREE.Group(), s = new THREE.Shape(); s.moveTo(-0.14, 0.12); s.quadraticCurveTo(0, 0.22, 0.14, 0.12); s.quadraticCurveTo(0.78, -0.02, 0.8, -0.5); s.lineTo(0.62, -0.5); s.quadraticCurveTo(0.55, -0.2, 0, -0.16); s.quadraticCurveTo(-0.55, -0.2, -0.62, -0.5); s.lineTo(-0.8, -0.5); s.quadraticCurveTo(-0.78, -0.02, -0.14, 0.12);
    const an = new THREE.ExtrudeGeometry(s, { depth: 0.16, bevelEnabled: true, bevelSize: 0.02, bevelThickness: 0.02 }); lever.add(mesh(an, hot, [0, 0, 0.02]), mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.8, 16), steel, [0, 0, 0], [Math.PI / 2, 0, 0])); lever.position.set(0, PV, 0);
    const pend = new THREE.Group(); pend.add(rod(v(0, 0, 0.32), v(0, -PL, 0.32), 0.05, steel), mesh(new THREE.CylinderGeometry(0.62, 0.62, 0.22, 48), brass, [0, -PL, 0.32], [Math.PI / 2, 0, 0]), mesh(new THREE.TorusGeometry(0.62, 0.04, 10, 48), steel, [0, -PL, 0.44])); pend.position.set(0, PV, 0.1);
    const face = new THREE.Group(); face.add(mesh(new THREE.CylinderGeometry(1.5, 1.5, 0.1, 64), std("#fbf4e0", { roughness: 0.5 }), [0, 0, 0], [Math.PI / 2, 0, 0]), mesh(new THREE.TorusGeometry(1.5, 0.1, 14, 64), brass, [0, 0, 0.04]));
    for (let i = 0; i < 60; i++) { const a = (i / 60) * 6.2832, b = i % 5 === 0, k = bx(b ? 0.07 : 0.03, b ? 0.22 : 0.1, 0.03, std("#2b2118"), 0, 0, 0.06), w = new THREE.Group(); k.position.y = b ? 1.2 : 1.27; w.add(k); w.rotation.z = -a; face.add(w); }
    const hand = (l: number, w: number, c: THREE.Material, z: number) => { const h = new THREE.Group(); const b = bx(w, l, 0.03, c, 0, -0.12, z); h.add(b); face.add(h); return h; };
    const hh = hand(0.8, 0.1, std("#231a12"), 0.08), mh = hand(1.1, 0.07, std("#231a12"), 0.12), sh = hand(1.28, 0.035, hot, 0.16); face.add(mesh(new THREE.CylinderGeometry(0.08, 0.08, 0.2, 20), brass, [0, 0, 0.14], [Math.PI / 2, 0, 0])); face.position.set(0, 8.9, 0.2);
    const cord = rod(v(0.5, 4.3, -0.2), v(0.5, 2, -0.2), 0.035, std("#f0e4c8")), wt = mesh(new THREE.CylinderGeometry(0.42, 0.42, 1.2, 32), metal("#c78f3a", 0.3), [0.5, 1.6, -0.2]);
    const free = [0, 1].map((k) => { const p = new THREE.Group(); p.add(rod(v(0, 0, 0), v(0, -PL, 0), 0.05, steel), ball(0.55, k ? hot : brass, 0, -PL, 0, 32)); p.position.set(k ? 1.35 : -1.35, 8.2, 1.3); return p; });
    g.add(wheel, big, drum, lever, pend, face, cord, wt, ...free); return { g, wheel, big, drum, lever, pend, hh, mh, sh, cord, wt, free, face };
  }, [accent]);
  const alone = mode === "free"; for (const x of [m.wheel, m.big, m.drum, m.lever, m.pend, m.cord, m.wt]) x.visible = !alone; m.face.visible = !alone; m.free.forEach((p) => { p.visible = alone; });
  const th = Math.sin(vt * Math.PI), n = Math.floor(vt + 0.5), u = sat((vt + 0.5 - n) / 0.28), st = n - 1 + (1 - Math.pow(1 - u, 3));   // one swing per second, one step each time it passes the middle
  m.pend.rotation.z = 0.17 * th; m.lever.rotation.z = 0.13 * th; m.wheel.rotation.z = -(st * Math.PI) / TEETH; m.big.rotation.z = (st * Math.PI) / TEETH / 4;
  m.sh.rotation.z = -(st / 60) * 6.2832 - 0.6; m.mh.rotation.z = -1.1 - vt * 0.002; m.hh.rotation.z = 0.9;
  const fall = mode === "weight" ? mix(2.9, 1.5, t / D) : 2.2; m.wt.position.y = fall; aim(m.cord, v(0.5, 4.3, -0.2), v(0.5, fall + 0.6, -0.2)); m.drum.rotation.y = -fall * 2; if (mode === "weight") m.big.rotation.z = fall * 2;
  m.free[0].rotation.z = 0.5 * th; m.free[1].rotation.z = 0.16 * th;
  return <primitive object={m.g} />;
};
export const clockCam = (t: number, D: number, mode: string, seed: number): CamOut => {
  const e = sm(0, 1, sat(t / D)), s = seed % 2 ? 1 : -1;
  if (mode === "tick") return orb(v(0, mix(6.65, 6.8, e), 0.1), mix(5.2, 3.9, e), 0.06, mix(0.42, 0.12, e));
  if (mode === "weight") return orb(v(0.2, mix(3.9, 3.0, e), 0), mix(8.6, 7.8, e), 0.08, mix(-0.45, -0.2, e));
  if (mode === "hands") return orb(v(0, 8.6, 0.2), mix(6.6, 5.2, e), 0.03, mix(-0.3, 0.1, e));
  if (mode === "free") return orb(v(-0.25, 5.2, 1.3), mix(18, 17, e), 0.04, mix(0.16, -0.06, e));
  if (mode === "wide") return orb(v(0, 5.6, 0), mix(17, 19, e), 0.06, s * mix(0.4, 0.25, e));
  return orb(v(0, mix(5.6, 5.3, e), 0), mix(16, 12.5, e), 0.05, mix(-0.4, 0.05, e));
};
