// explain3d/amounts.tsx: two size pictures (2026-12-14). No people, no flags.
//   set   oceanCut: the Pacific cut open, the Challenger Deep in its floor (heights to scale: 1 unit = 1 km)
//   thing depth: surface (a ship on the waves, then the drop), dive (a small submersible sinks, lights on), everest (the
//         mountain slides in and its top stays under water), gap (the water above the summit, measured), average (the average
//         depth line), wide
//   set   vault: a bright hall
//   thing gold: scatter (rings, bars and coins fly together), cube (they become one cube that lands), size (a house and a
//         measuring line beside it), recent (two thirds of the cube light up), wide
import React, { useMemo } from "react";
import * as THREE from "three";
import { CamOut } from "./look";
import { Lib, SetDef, ThingP, bx, h1, sat, shadow, sm, std } from "./lib";
import { aim, ball, clear, done, glow, inst, mesh, metal, mix, orb, put, rod, studio, v } from "./bits";

const DEEP = -10.935, EVE = 8.848, AVG = -3.682, HW = 9;
const floorY = (x: number) => { const a = Math.abs(x), k = Math.exp(-((x / 4.3) ** 4)); return -4.6 + (DEEP + 4.6) * k + 0.25 * Math.sin(x * 1.7) * (1 - k) + 0.1 * Math.sin(a * 4.1) * (1 - k); };
export const oceanCut = (_L: Lib): SetDef => {
  const g = new THREE.Group();
  const sky = new THREE.Mesh(new THREE.CylinderGeometry(60, 60, 200, 48, 1, true), std("#bfe6f7", { roughness: 1, side: THREE.BackSide, emissive: "#8fcdea", emissiveIntensity: 0.25 })); g.add(sky);
  const s = new THREE.Shape(); s.moveTo(-HW, -13); for (let i = 0; i <= 90; i++) { const x = -HW + (i / 90) * 2 * HW; s.lineTo(x, floorY(x)); } s.lineTo(HW, -13); s.closePath();
  const rock = new THREE.Mesh(new THREE.ExtrudeGeometry(s, { depth: 5, bevelEnabled: false }), std("#8a6a54", { roughness: 1 })); rock.position.z = -4; g.add(rock);
  for (let i = 0; i < 5; i++) g.add(bx(2 * HW, 0.08, 0.05, std(i % 2 ? "#6f5342" : "#a58469", { roughness: 1 }), 0, -12.4 + i * 0.32, 1.02));
  shadow(g, false, true);
  return { group: g, hdr: "nature", bg: "#bfe6f7", exposure: 1.0, env: 0.7, tone: "neutral", sat: 1.12, con: 0.18, blur: 0.2, warm: 0.2, ao: false, key: { dir: [-0.4, 1, 0.8], int: 2.4, color: "#fff4e0" },
    slots: { work: { x: 0, z: 0, ry: 0 }, stand: [], path: [], thing: [0, 0, 0] }, subject: [0, -5, 0], cam: { dist: 26, height: 1, az: 0 } };
};
export const Depth: React.FC<ThingP> = ({ t, D, mode, vt, accent }) => {
  const m = useMemo(() => {
    const g = new THREE.Group(), wc = document.createElement("canvas"); wc.width = 8; wc.height = 256; const c = wc.getContext("2d") as CanvasRenderingContext2D, gr = c.createLinearGradient(0, 0, 0, 256); gr.addColorStop(0, "#35b4e6"); gr.addColorStop(0.35, "#1673b8"); gr.addColorStop(0.75, "#0b3470"); gr.addColorStop(1, "#061a3f"); c.fillStyle = gr; c.fillRect(0, 0, 8, 256); const tx = new THREE.CanvasTexture(wc); tx.colorSpace = THREE.SRGBColorSpace;
    const back = new THREE.Mesh(new THREE.PlaneGeometry(2 * HW, 13), new THREE.MeshBasicMaterial({ map: tx })); back.position.set(0, -6.5, -4.05);
    const front = new THREE.Mesh(new THREE.PlaneGeometry(2 * HW, 13), new THREE.MeshBasicMaterial({ map: tx, transparent: true, opacity: 0.34, depthWrite: false })); front.position.set(0, -6.5, 0.98); front.renderOrder = 4;
    const top = new THREE.Mesh(new THREE.PlaneGeometry(2 * HW, 5, 90, 20), new THREE.MeshPhysicalMaterial({ color: "#2fa3da", roughness: 0.12, clearcoat: 1, transparent: true, opacity: 0.9, side: THREE.DoubleSide })); top.rotation.x = -Math.PI / 2; top.position.z = -1.5;
    const ship = new THREE.Group(), h = new THREE.Shape(); h.moveTo(-0.9, 0.28); h.lineTo(1.05, 0.34); h.lineTo(0.75, -0.14); h.lineTo(-0.75, -0.14); h.closePath(); const hull = new THREE.Mesh(new THREE.ExtrudeGeometry(h, { depth: 0.42, bevelEnabled: true, bevelSize: 0.03, bevelThickness: 0.03 }), std("#e0503f", { roughness: 0.5 })); hull.position.z = -0.21; ship.add(hull, bx(0.62, 0.34, 0.34, std("#fffaf0"), -0.3, 0.3, 0), bx(0.4, 0.2, 0.3, std("#fffaf0"), -0.34, 0.64, 0), mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.3, 14), std("#f0b440"), [-0.55, 0.98, 0]), rod(v(0.4, 0.3, 0), v(0.75, 1.0, 0), 0.025, std("#33404f")));
    const sub = new THREE.Group(); sub.add(ball(0.34, std("#ffd23f", { roughness: 0.35 })), ball(0.2, clear("#bfefff", 0.6), 0.2, 0.02, 0.12), bx(0.5, 0.1, 0.5, std("#39465a"), 0, -0.42, 0), mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.2, 12), std("#39465a"), [0, 0.38, 0])); const lamp = new THREE.Mesh(new THREE.ConeGeometry(0.9, 2.4, 28, 1, true), new THREE.MeshBasicMaterial({ color: "#fff2b0", transparent: true, opacity: 0.28, depthWrite: false, side: THREE.DoubleSide })); lamp.position.set(0.1, -1.7, 0.1); sub.add(lamp);
    // the mountain: a ridged cone with snow, real height above the trench floor
    const cg = new THREE.ConeGeometry(2.3, EVE, 22, 18), p = cg.getAttribute("position"), col = new Float32Array(p.count * 3), C = new THREE.Color(); for (let i = 0; i < p.count; i++) { const y = p.getY(i) / EVE + 0.5, a = Math.atan2(p.getZ(i), p.getX(i)), k = 1 + (0.22 * Math.sin(a * 5) + 0.14 * Math.sin(a * 9 + 1)) * (1 - y) + 0.05 * Math.sin(y * 30 + a * 3); if (y < 0.999) { p.setX(i, p.getX(i) * k); p.setZ(i, p.getZ(i) * k); } C.set(y > 0.62 + 0.08 * Math.sin(a * 7) ? "#ffffff" : y > 0.3 ? "#8793a6" : "#6d7688"); C.toArray(col, i * 3); } cg.setAttribute("color", new THREE.BufferAttribute(col, 3)); cg.computeVertexNormals();
    const mt = new THREE.Mesh(cg, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.95, flatShading: true, emissive: "#31435c", emissiveIntensity: 0.35 }));
    const hot = glow(accent, 1), bar = rod(v(0, 0, 0), v(0, 1, 0), 0.06, hot), a0 = mesh(new THREE.ConeGeometry(0.2, 0.42, 18), hot), a1 = mesh(new THREE.ConeGeometry(0.2, 0.42, 18), hot), line = bx(1, 0.07, 0.07, hot);
    const bub = inst(new THREE.SphereGeometry(1, 10, 8), clear("#dff6ff", 0.55), 60); for (const o of [bar, a0, a1, line]) o.renderOrder = 9;
    g.add(back, front, top, ship, sub, mt, bar, a0, a1, line, bub); return { g, top, ship, sub, mt, bar, a0, a1, line, bub, lamp };
  }, [accent]);
  const u = sat(t / D), tp = m.top.geometry.getAttribute("position") as THREE.BufferAttribute; for (let i = 0; i < tp.count; i++) tp.setZ(i, 0.07 * Math.sin(tp.getX(i) * 2.1 + vt * 2.2) + 0.05 * Math.sin(tp.getY(i) * 3 + vt * 1.7)); tp.needsUpdate = true; m.top.geometry.computeVertexNormals();
  m.ship.position.set(mode === "surface" ? mix(-1.6, 0.6, u) : -4.6, 0.12 + 0.06 * Math.sin(vt * 2), -0.2); m.ship.rotation.z = 0.05 * Math.sin(vt * 1.6); m.ship.scale.setScalar(mode === "surface" ? 1 : 0.8);
  const y = mode === "dive" ? mix(-0.7, DEEP + 0.75, sm(0, 0.95, u)) : DEEP + 0.8; m.sub.visible = mode === "dive" || mode === "wide" || mode === "average"; m.sub.position.set(mode === "dive" ? 0.2 * Math.sin(t) : mode === "wide" ? 2.2 : 0, mode === "wide" ? -7.4 : y, 0.2); m.sub.rotation.y = 0.4 * Math.sin(vt * 0.7); m.lamp.visible = m.sub.position.y > DEEP + 2.4;
  const e = mode === "everest" ? sm(0.02, 0.62, u) : mode === "gap" || mode === "wide" ? 1 : 0, dip = mode === "everest" && u > 0.62 ? 0.12 * Math.sin((u - 0.62) * 40) * Math.exp(-(u - 0.62) * 16) : 0; m.mt.visible = e > 0; m.mt.position.set(0, mix(7.5, DEEP + EVE / 2, e) + dip, -1.2);
  const show = (a: number, b: number, k: number, x: number) => { const on = k > 0.02; m.bar.visible = m.a0.visible = m.a1.visible = on; const z = 1.05, q = mix(a, b, k); aim(m.bar, v(x, a, z), v(x, q, z)); m.a0.position.set(x, a - 0.1, z); m.a1.position.set(x, q + 0.1, z); m.a1.rotation.z = Math.PI; };
  if (mode === "gap") show(0, DEEP + EVE, sm(0.15, 0.5, u), 0.9); else if (mode === "surface") show(0, DEEP, 0, 0); else if (mode === "dive") show(0, y + 0.5, 1, -1.6); else show(0, 1, 0, 0);
  const ak = mode === "average" ? sm(0.1, 0.5, u) : 0; m.line.visible = ak > 0.01; m.line.scale.x = 2 * HW * Math.max(0.001, ak); m.line.position.set(-HW + HW * ak, AVG, 1.02);
  for (let i = 0; i < 60; i++) { const k = (vt * (0.09 + 0.08 * h1(i, 2)) + h1(i, 3)) % 1, x = mode === "dive" ? m.sub.position.x + (h1(i, 1) - 0.5) * 1.2 : (h1(i, 1) - 0.5) * 14, f = floorY(x); put(m.bub, i, x, mode === "dive" ? m.sub.position.y + 0.4 + 3.2 * k : mix(f + 0.2, -0.2, k), 0.4 - 2 * h1(i, 5), (0.03 + 0.05 * h1(i, 4)) * (mode === "dive" && m.sub.position.y + 0.4 + 3.2 * k > -0.15 ? 0.001 : 1)); } done(m.bub);
  return <primitive object={m.g} />;
};
export const depthCam = (t: number, D: number, mode: string, seed: number): CamOut => {
  const u = sat(t / D), e = sm(0, 1, u), s = seed % 2 ? 1 : -1, F = -99;
  if (mode === "surface") return orb(v(mix(-0.4, 0, e), mix(0.3, -3.6, sm(0.35, 1, u)), 0), mix(8, 19, sm(0.3, 1, u)), mix(0.16, 0.04, e), mix(0.3, 0.05, e), 40, F);
  if (mode === "dive") return orb(v(-0.3, mix(-1.0, DEEP + 2.0, sm(0, 0.95, u)), 0), mix(8, 9.5, e), 0.06, mix(0.25, -0.1, e), 40, F);
  if (mode === "everest") return orb(v(0, mix(-1.5, -5.2, e), 0), mix(25, 23, e), 0.05, mix(0.2, 0, e), 40, F);
  if (mode === "gap") return orb(v(0.2, mix(-2.2, -1.2, e), 0), mix(13, 10, e), 0.05, mix(-0.2, 0.05, e), 40, F);
  return orb(v(0, -5, 0), mix(25, 27, e), 0.08, s * mix(0.25, 0.1, e), 40, F);
};

const CS = 4.4, N3 = 10, G = "#f2b632";
export const vault = (_L: Lib): SetDef => { const g = new THREE.Group(), s = studio(g, "#4a2f7a", "#6b4aa6", { key: { dir: [-0.6, 1, 0.8], int: 2.9, color: "#fff0d0" }, env: 0.85, practicals: [{ pos: [5, 6, 6], color: "#ffd58a", int: 40, dist: 24 }] }, 40, 0); shadow(g, false, true); return s; };
export const Gold: React.FC<ThingP> = ({ t, D, mode, vt, accent }) => {
  const m = useMemo(() => {
    const g = new THREE.Group(), gm = metal(G, 0.22), n = 150, rings = inst(new THREE.TorusGeometry(0.26, 0.07, 10, 28), gm, n), coins = inst(new THREE.CylinderGeometry(0.28, 0.28, 0.07, 28), gm, n), bg = new THREE.CylinderGeometry(0.2, 0.3, 0.26, 4); bg.rotateY(Math.PI / 4); bg.scale(2.1, 1, 1); const bars = inst(bg, gm, n);
    const cells = inst(new THREE.BoxGeometry(CS / N3 - 0.012, CS / N3 - 0.012, CS / N3 - 0.012), std("#ffffff", { metalness: 0.75, roughness: 0.26 }), N3 ** 3), cube = bx(CS, CS, CS, gm); for (let i = 0; i < N3 ** 3; i++) cells.setColorAt(i, new THREE.Color(G));
    const house = new THREE.Group(), w = std("#fff3df"), r = std("#d9534a"), gx = 0; house.add(bx(1.9, 1.15, 1.5, w, gx, 0, 0)); const rs = new THREE.Shape(); rs.moveTo(-1.15, 0); rs.lineTo(0, 0.85); rs.lineTo(1.15, 0); rs.closePath(); const rf = new THREE.Mesh(new THREE.ExtrudeGeometry(rs, { depth: 1.8, bevelEnabled: false }), r); rf.position.set(0, 1.15, -0.9); house.add(rf, bx(0.38, 0.7, 0.04, std("#7a4a28"), 0, 0, 0.76), bx(0.36, 0.34, 0.04, std("#8fd3f0"), -0.6, 0.5, 0.76), bx(0.36, 0.34, 0.04, std("#8fd3f0"), 0.6, 0.5, 0.76));
    const tree = new THREE.Group(); tree.add(rod(v(0, 0, 0), v(0, 0.8, 0), 0.07, std("#7a4a28")), ball(0.5, std("#57a653"), 0, 1.15, 0), ball(0.36, std("#6dbb5a"), 0.26, 0.9, 0.1)); tree.position.set(1.5, 0, 0.2); house.add(tree);
    const hot = glow(accent, 1), bar = bx(1, 0.08, 0.08, hot), e0 = bx(0.08, 0.5, 0.08, hot), e1 = bx(0.08, 0.5, 0.08, hot); g.add(rings, coins, bars, cells, cube, house, bar, e0, e1); return { g, n, rings, coins, bars, cells, cube, house, bar, e0, e1 };
  }, [accent]);
  const u = sat(t / D), sc = mode === "scatter", land = mode === "cube"; for (const o of [m.rings, m.coins, m.bars]) o.visible = sc || (land && u < 0.5); m.cube.visible = mode === "size" || mode === "wide" || (land && u >= 0.3); m.cells.visible = mode === "recent"; m.house.visible = mode === "size" || mode === "wide";
  if (sc || land) { const k = land ? sm(0, 0.42, u) : 0; [m.rings, m.coins, m.bars].forEach((o, j) => { for (let i = 0; i < m.n; i++) { const q = i * 3 + j, a = h1(q, 1) * 6.283 + vt * (0.25 + 0.3 * h1(q, 6)), r = (1.4 + 3.4 * h1(q, 2)) * (1 - k), y = mix(0.6 + 5 * h1(q, 3) + 0.25 * Math.sin(vt * 2 + q), CS / 2 + 1.4, k), s = (0.75 + 0.6 * h1(q, 4)) * (1 - 0.6 * k) ;   // full size from frame 0: the first frame is the thumbnail
         put(o, i, Math.cos(a) * r, y, Math.sin(a) * r * 0.8, s, [vt * (1 + h1(q, 7)), vt + q, q]); } done(o); }); }
  if (land) { const g0 = sm(0.3, 0.45, u), f = sat((u - 0.45) / 0.14), b = u > 0.59 ? Math.abs(Math.sin((u - 0.59) * 26)) * Math.exp(-(u - 0.59) * 14) * 0.5 : 0; m.cube.scale.setScalar(Math.max(0.01, g0)); m.cube.position.y = CS / 2 + mix(1.4, 0, f * f) + b; m.cube.rotation.y = mix(1.2, 0.35, sm(0.3, 0.6, u)); } else { m.cube.scale.setScalar(1); m.cube.position.y = CS / 2; m.cube.rotation.y = mode === "size" ? 0 : 0.35 + 0.15 * Math.sin(vt * 0.5); }
  m.house.position.set(mode === "size" ? mix(8, 3.7, sm(0.05, 0.35, u)) : 4.2, 0, 0.6); m.house.scale.setScalar(0.86);
  const z = mode === "size" ? sm(0.35, 0.65, u) : 0; m.bar.visible = m.e0.visible = m.e1.visible = z > 0.01; m.bar.scale.x = CS * Math.max(0.01, z); m.bar.position.set(0, CS + 0.35, CS / 2); m.e0.position.set(-(CS * z) / 2, CS + 0.1, CS / 2); m.e1.position.set((CS * z) / 2, CS + 0.1, CS / 2);
  if (mode === "recent") { const hi = new THREE.Color("#ffd23f"), lo = new THREE.Color("#8a5a1c"), c = new THREE.Color(), th = 2 / 3; for (let i = 0; i < N3 ** 3; i++) { const x = i % N3, y = Math.floor(i / N3) % N3, zz = Math.floor(i / N3 / N3), l = (y * 100 + zz * 10 + x) / 1000, top = l >= 1 - th, k = top ? sm(0.15 + 0.4 * (l - (1 - th)) / th, 0.25 + 0.4 * (l - (1 - th)) / th, u) : 0, up = top ? 0.5 * k : 0; put(m.cells, i, (x - 4.5) * 0.44, 0.22 + y * 0.44 + up, (zz - 4.5) * 0.44, 1); m.cells.setColorAt(i, c.copy(lo).lerp(hi, k)); } done(m.cells); }
  return <primitive object={m.g} />;
};
export const goldCam = (t: number, D: number, mode: string, seed: number): CamOut => {
  const e = sm(0, 1, sat(t / D)), s = seed % 2 ? 1 : -1;
  if (mode === "scatter") return orb(v(0, 3, 0), mix(10.5, 12.5, e), mix(0.14, 0.2, e), mix(-0.4, 0.1, e), 40);
  if (mode === "size") return orb(v(mix(0.4, 1.1, e), 1.9, 0), mix(17, 19, e), 0.12, mix(0.1, -0.12, e), 40);
  if (mode === "recent") return orb(v(0, 1.9, 0), mix(17, 16, e), mix(0.35, 0.25, e), mix(0.8, 0.5, e), 40);
  if (mode === "wide") return orb(v(1.1, 1.6, 0), mix(21, 23, e), 0.16, s * mix(0.3, 0.1, e), 40);
  return orb(v(0, 2.0, 0), mix(17, 16.5, e), 0.16, mix(-0.5, 0.1, e), 40);
};
