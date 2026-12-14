// explain3d/critters.tsx: two animal powers (2026-12-14).
//   set   nightWood: a dark wood with ferns and trunks
//   thing firefly: random (each flashes alone), sync (they all flash together), body (one beetle close up, its lantern glows),
//         burst (six quick flashes in a row), dark (all dark, then dim answers from the ground), wide
//   set   gardenGap: two branches in a garden with a gap between them
//   thing web: drift (a silk line floats across the gap), spokes (straight threads), spiral (the sticky spiral), wait (the spider
//         head-down in the middle), catch (a fly hits the web, the web shakes, the spider runs to it), ball (the old web is rolled
//         into a ball), wide
import React, { useMemo } from "react";
import * as THREE from "three";
import { CamOut } from "./look";
import { Lib, SetDef, ThingP, canvasTex, h1, plane, sat, shadow, sm, std } from "./lib";
import { aim, ball, clear, done, glow, inst, mesh, mix, orb, put, reveal, rod, tube, v } from "./bits";

export const nightWood = (_L: Lib, mode = ""): SetDef => {
  const g = new THREE.Group(), sky = new THREE.Mesh(new THREE.SphereGeometry(70, 32, 20), new THREE.MeshBasicMaterial({ side: THREE.BackSide, map: canvasTex(64, 256, (c) => { const q = c.createLinearGradient(0, 0, 0, 256); q.addColorStop(0, "#0d1838"); q.addColorStop(0.45, "#22406b"); q.addColorStop(0.56, "#16304a"); q.addColorStop(1, "#071018"); c.fillStyle = q; c.fillRect(0, 0, 64, 256); }) })); g.add(sky, ball(2.6, glow("#fdf3cf", 0.9), -16, 24, -52, 32));
  g.add(plane(160, 160, std("#1c3426", { roughness: 1 }), 0, 0, 0, -Math.PI / 2));
  const bark = std("#33302f", { roughness: 1 }), lf = [std("#1f4a33", { roughness: 1 }), std("#2a5c3c", { roughness: 1 }), std("#173a2b", { roughness: 1 })];
  for (let i = 0; i < 46; i++) { const near = i < 8, a = near ? (i < 4 ? -1 : 1) * (0.55 + 0.22 * (i % 4)) : (h1(i, 1) - 0.5) * 2.4, d = near ? 6 + 2.2 * (i % 4) : 13 + 30 * h1(i, 2), x = Math.sin(a) * d, z = -Math.cos(a) * d + 4, r = 0.22 + 0.3 * h1(i, 3); g.add(rod(v(x, 0, z), v(x + (h1(i, 4) - 0.5) * 1.4, 18, z), r * 1.4, bark, r)); for (let k = 0; k < 3; k++) g.add(ball(2 + 1.6 * h1(i, 5 + k), lf[k], x + (h1(i, 8 + k) - 0.5) * 4, 10 + 4 * h1(i, 11 + k), z + (h1(i, 14 + k) - 0.5) * 3, 10)); }
  const bl = new THREE.ConeGeometry(0.05, 1, 4); bl.translate(0, 0.5, 0); const gr = inst(bl, std("#2f6b41", { roughness: 1, side: THREE.DoubleSide }), 2200); for (let i = 0; i < 2200; i++) { const r = 1 + 20 * Math.sqrt(h1(i, 1)), a = h1(i, 2) * 6.283; put(gr, i, Math.cos(a) * r, 0, Math.sin(a) * r, [1, 0.3 + 0.7 * h1(i, 3), 1], [(h1(i, 4) - 0.5) * 0.9, h1(i, 5) * 6, (h1(i, 6) - 0.5) * 0.9]); } done(gr); gr.castShadow = false; g.add(gr); shadow(g, false, true);
  return { group: g, hdr: "lab", bg: "#16304a", fog: ["#1a3550", 10, 60], exposure: 1.1, env: 0.28, tone: "neutral", sat: 1.15, con: 0.12, blur: 0.25, warm: 0, ao: false, key: { dir: [-0.5, 0.9, mode === "body" ? 0.8 : 0.2], int: mode === "body" ? 2.2 : 1.1, color: mode === "body" ? "#dfe8ff" : "#8fb4ff" },
    slots: { work: { x: 0, z: 0, ry: 0 }, stand: [], path: [], thing: [0, 0, 0] }, subject: [0, 2, 0], cam: { dist: 10, height: 1, az: 0 } };
};
const beetle = () => {
  const g = new THREE.Group(), dk = new THREE.MeshPhysicalMaterial({ color: "#2b2421", roughness: 0.35, clearcoat: 0.7 }), shell = new THREE.MeshPhysicalMaterial({ color: "#3a2f28", roughness: 0.4, clearcoat: 0.6, side: THREE.DoubleSide }), trim = std("#e7c46a"), lm = new THREE.MeshStandardMaterial({ color: "#f3f2a6", emissive: "#d8ff4a", emissiveIntensity: 0.2, roughness: 0.4 });
  const ab = ball(0.5, std("#4a3a30", { roughness: 0.6 }), -0.75, 0, 0); ab.scale.set(1.9, 0.72, 0.95); const la = ball(0.5, lm, -1.32, -0.08, 0); la.scale.set(0.82, 0.66, 0.86); const sh = ball(0.5, std("#e98d5f", { roughness: 0.5 }), 0.42, 0.12, 0); sh.scale.set(0.8, 0.55, 1.05); const sp = ball(0.2, dk, 0.44, 0.34, 0); sp.scale.set(1, 0.5, 1); const hd = ball(0.27, dk, 0.86, 0, 0); g.add(ab, la, sh, sp, hd);
  for (const s of [-1, 1]) { g.add(ball(0.13, new THREE.MeshPhysicalMaterial({ color: "#0f0f16", roughness: 0.1, clearcoat: 1 }), 0.98, 0.06, 0.2 * s)); g.add(tube([v(1.02, 0.16, 0.08 * s), v(1.35, 0.42, 0.22 * s), v(1.75, 0.46, 0.42 * s)], 0.035, dk, 16)); for (let k = 0; k < 3; k++) g.add(tube([v(0.45 - k * 0.45, -0.2, 0.25 * s), v(0.55 - k * 0.5, -0.5, 0.62 * s), v(0.5 - k * 0.62, -0.95, 0.72 * s)], 0.045, dk, 12)); }
  const wings = [-1, 1].map((s) => { const w = new THREE.Group(), e = ball(0.5, shell, -0.85, 0.02, 0.1 * s); e.scale.set(1.9, 0.22, 0.6); const e2 = ball(0.5, trim, -0.85, 0, 0.2 * s); e2.scale.set(1.86, 0.16, 0.56); w.add(e, e2); w.position.set(0.15, 0.3, 0.12 * s); g.add(w); const hw = mesh(new THREE.CircleGeometry(1.0, 24), clear("#dfeaff", 0.25)); hw.scale.set(1, 0.36, 1); const p = new THREE.Group(); hw.position.set(-0.5, 0, 0); p.add(hw); p.rotation.x = Math.PI / 2; p.position.set(0.1, 0.36, 0.25 * s); g.add(p); return { w, p, s }; });
  const halo = [0.62, 0.86].map((r, i) => { const b = ball(r * 0.8, new THREE.MeshBasicMaterial({ color: "#d9ff5a", transparent: true, opacity: 0.2, depthWrite: false, blending: THREE.AdditiveBlending }), -1.35, -0.1, 0); b.renderOrder = 5 + i; g.add(b); return b; });
  return { g, lm, wings, halo };
};
const N = 120;
/** flash strength 0..1 of firefly i at time t */
const lit = (mode: string, i: number, t: number, D: number): number => {
  const pulse = (p: number) => Math.exp(-(((p - 0.35) / 0.13) ** 2));
  if (mode === "random") return pulse((t * (0.8 + 0.5 * h1(i, 5)) + h1(i, 6)) % 1);
  if (mode === "dark") return t < 0.35 ? pulse(t + 0.2) : 0;
  if (mode === "sync") { const k = sm(0.1, 0.5, t / D); return pulse((((t * 1.6 + h1(i, 6) * (1 - k)) % 1) + 1) % 1); }
  return pulse((t * (mode === "burst" ? 2.3 : 1.7) + 0.04 * h1(i, 6)) % 1);
};
export const Firefly: React.FC<ThingP> = ({ t, D, mode, vt }) => {
  const m = useMemo(() => {
    const g = new THREE.Group(), b = beetle(), core = inst(new THREE.SphereGeometry(1, 10, 8), glow("#ffffff", 1), N), hm = new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.3, depthWrite: false, blending: THREE.AdditiveBlending }), halo = inst(new THREE.SphereGeometry(1, 14, 10), hm, N), body = inst(new THREE.SphereGeometry(1, 8, 6), std("#2a2422"), N);
    const fem = [0, 1, 2, 3, 4].map((i) => { const q = beetle(); q.g.scale.setScalar(0.26); q.g.position.set([-1.5, 0.4, 1.7, -2.8, 2.9][i], [0.75, 0.55, 0.85, 0.6, 0.7][i], [2.2, 3.0, 1.9, 0.8, 0.6][i]); q.g.rotation.y = i * 1.3; g.add(q.g); return q; });
    const light = new THREE.PointLight("#d9ff5a", 0, 22, 1.6); light.position.set(0, 3, 1); g.add(b.g, core, halo, body, light); return { g, b, core, halo, body, fem, light };
  }, []);
  const big = mode === "body", c = new THREE.Color(); let tot = 0;
  for (let i = 0; i < N; i++) { const a = h1(i, 1) * 6.283, r = 1.2 + 7.5 * Math.sqrt(h1(i, 2)), x = Math.cos(a) * r + 0.5 * Math.sin(vt * 0.6 + i), y = 0.9 + 4.6 * h1(i, 3) + 0.35 * Math.sin(vt * 0.9 + i * 2), z = Math.sin(a) * r * 0.7 - 0.8 + 0.4 * Math.cos(vt * 0.5 + i), k = lit(mode, i, t, D); tot += k; const on = big ? 0.0001 : 1; put(m.body, i, x, y + 0.04, z, [0.075 * on, 0.035 * on, 0.04 * on]); put(m.core, i, x, y, z, on * (0.028 + 0.05 * k)); put(m.halo, i, x, y, z, on * (0.001 + 0.3 * k)); m.core.setColorAt(i, c.set("#46503a").lerp(new THREE.Color("#f4ffb0"), k)); m.halo.setColorAt(i, c.set("#000000").lerp(new THREE.Color("#b6e83a"), k)); }
  done(m.core, m.halo, m.body); m.light.intensity = (tot / N) * (big ? 0 : 60);
  m.b.g.visible = big; if (big) { const k = 0.12 + 0.88 * Math.pow(0.5 + 0.5 * Math.sin(t * 3.4 - 1.4), 2); m.b.g.position.set(0, 2.6 + 0.08 * Math.sin(t * 3), 2); m.b.g.rotation.set(-0.25, 0.35 + 0.15 * Math.sin(t * 0.8), 0.28); m.b.lm.emissiveIntensity = 0.3 + 2.6 * k; m.b.halo.forEach((h, i) => { (h.material as THREE.MeshBasicMaterial).opacity = k * (i ? 0.12 : 0.22); }); m.b.wings.forEach((w) => { w.w.rotation.set(w.s * 0.8, w.s * -0.5, 0.35); w.p.rotation.set(Math.PI / 2 + w.s * (0.5 + 0.5 * Math.sin(t * 60)), 0, w.s * 0.5); }); }
  m.fem.forEach((q, i) => { q.g.visible = mode === "dark"; const k = mode === "dark" ? Math.pow(Math.max(0, Math.sin((t - 0.7) * 3.6 - i * 0.25)), 2) * sm(0.6, 0.9, t) : 0; q.lm.emissiveIntensity = 0.15 + 1.8 * k; q.halo.forEach((h, j) => { (h.material as THREE.MeshBasicMaterial).opacity = k * (j ? 0.1 : 0.2); }); q.wings.forEach((w) => { w.p.visible = false; }); });
  return <primitive object={m.g} />;
};
export const fireflyCam = (t: number, D: number, mode: string, seed: number): CamOut => {
  const e = sm(0, 1, sat(t / D)), s = seed % 2 ? 1 : -1;
  if (mode === "body") return orb(v(-0.3, 2.3, 2), mix(7.6, 6.4, e), mix(0.0, -0.08, e), mix(-0.25, 0.25, e), 40);
  if (mode === "dark") return orb(v(0, mix(1.4, 0.15, e), 1.4), mix(8.5, 6.6, e), 0.2, mix(-0.1, 0.1, e), 40);
  if (mode === "wide") return orb(v(0, 3, 0), mix(14, 16, e), 0.04, s * mix(0.15, 0.05, e), 44);
  if (mode === "burst") return orb(v(0, 2.8, 0), mix(9.5, 8.5, e), 0.06, mix(0.2, 0, e), 42);
  return orb(v(0, 2.9, 0), mix(12.5, 11, e), 0.03, mix(mode === "sync" ? 0.25 : -0.25, 0, e), 44);
};

// ------------------------------------------------------------------ the web (in the x-y plane, centre C)
const CY = 3.6, WR = 2.35, SP = 26, TURNS = 13;
const spokeEnd = (i: number) => { const a = (i / SP) * 6.2832 + 0.05, k = 1 + 0.16 * h1(i, 3) + 0.14 * Math.max(0, Math.cos(a * 2)); return v(Math.cos(a) * WR * 1.14 * k, CY + Math.sin(a) * WR * 1.14 * k, 0); };
const spiral = (u: number) => { const n = u * TURNS * SP, i = Math.floor(n), f = n - i, p = (k: number) => { const r = mix(WR, 0.42, k / (TURNS * SP)), e = spokeEnd(k % SP), a = Math.atan2(e.y - CY, e.x); return v(Math.cos(a) * r, CY + Math.sin(a) * r, 0); }; return p(i).lerp(p(i + 1), f); };
export const gardenGap = (_L: Lib): SetDef => {
  const g = new THREE.Group(), bg = canvasTex(1024, 512, (c) => { const q = c.createLinearGradient(0, 0, 0, 512); q.addColorStop(0, "#8fd0ee"); q.addColorStop(0.42, "#d8f0d0"); q.addColorStop(0.55, "#4f9a5e"); q.addColorStop(1, "#1e4a33"); c.fillStyle = q; c.fillRect(0, 0, 1024, 512); for (let i = 0; i < 420; i++) { const y = 200 + 300 * h1(i, 2), r = 10 + 34 * h1(i, 3); c.fillStyle = ["rgba(70,140,80,0.35)", "rgba(30,90,60,0.35)", "rgba(255,200,110,0.16)", "rgba(240,130,150,0.2)"][i % 4]; c.beginPath(); c.arc(h1(i, 1) * 1024, y, r, 0, 7); c.fill(); } });
  const w = new THREE.Mesh(new THREE.CylinderGeometry(34, 34, 60, 48, 1, true), new THREE.MeshBasicMaterial({ map: bg, side: THREE.BackSide, color: "#8fa79a" })); w.position.y = 2; g.add(w);
  const bark = std("#5f4632", { roughness: 1 }), lf = std("#4f9e4d", { roughness: 0.7, side: THREE.DoubleSide }), leaf = new THREE.CircleGeometry(0.34, 14); leaf.scale(1, 0.5, 1);
  for (const s of [-1, 1]) { const pts = [v(s * 3.9, -3, -0.1), v(s * 3.45, 1.2, 0), v(s * 3.2, 4, 0.05), v(s * 3.5, 7.2, -0.1), v(s * 2.6, 10.5, -0.2)], cv = new THREE.CatmullRomCurve3(pts), o = new THREE.Mesh(new THREE.TubeGeometry(cv, 60, 0.23, 12), bark); o.castShadow = true; g.add(o); for (let i = 0; i < 34; i++) { const p = cv.getPoint(0.2 + 0.8 * h1(i, s + 2)), l = new THREE.Mesh(leaf, lf); l.position.set(p.x + s * (0.2 + 0.6 * h1(i, 4)), p.y + (h1(i, 5) - 0.5) * 0.7, p.z + (h1(i, 6) - 0.5) * 0.9); l.rotation.set(h1(i, 7) * 2 - 1, h1(i, 8) * 2 - 1, h1(i, 9) * 6); l.castShadow = true; g.add(l); } }
  g.add(tube([v(-3.4, 6.5, 0), v(-1, 7.3, -0.1), v(1.4, 7.2, 0), v(3.5, 6.6, 0)], 0.12, bark));
  return { group: g, hdr: "nature", bg: "#4f9a5e", exposure: 1.0, env: 0.6, tone: "neutral", sat: 1.12, con: 0.18, blur: 0.5, warm: 0.4, ao: false, key: { dir: [-0.5, 0.8, 0.7], int: 2.5, color: "#fff0cf" },
    slots: { work: { x: 0, z: 0, ry: 0 }, stand: [], path: [], thing: [0, 0, 0] }, subject: [0, CY, 0], cam: { dist: 10, height: 0, az: 0 } };
};
export const Web: React.FC<ThingP> = ({ t, D, mode, vt }) => {
  const m = useMemo(() => {
    const g = new THREE.Group(), web = new THREE.Group(), silk = new THREE.MeshStandardMaterial({ color: "#ffffff", emissive: "#dfefff", emissiveIntensity: 0.55, roughness: 0.3 }), sticky = new THREE.MeshStandardMaterial({ color: "#f4fbff", emissive: "#bfe0ff", emissiveIntensity: 0.6, roughness: 0.2 });
    const spokes = Array.from({ length: SP }, (_, i) => { const r = rod(v(0, CY, 0), spokeEnd(i), 0.012, silk); web.add(r); return r; });
    const sp = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(Array.from({ length: TURNS * SP + 1 }, (_, i) => spiral(i / (TURNS * SP)))), TURNS * SP * 2, 0.0085, 5), sticky); web.add(sp);
    const frame = [v(-3.3, 5.9, 0), v(3.3, 6.0, 0), v(3.25, 1.5, 0), v(-3.4, 1.4, 0)], fr = frame.map((a, i) => { const r = rod(a, frame[(i + 1) % 4], 0.016, silk); web.add(r); return r; });
    const line = new THREE.Mesh(new THREE.BufferGeometry(), silk);
    const s = new THREE.Group(), bd = std("#8a5a34", { roughness: 0.8 }), dk = std("#5b3a22", { roughness: 0.8 }), ab = ball(0.3, bd, 0, 0.26, 0.2); ab.scale.set(1, 1.15, 0.95); s.add(ab, ball(0.18, dk, 0, -0.12, 0.14)); for (const [x, y] of [[0, 0.46], [0, 0.34], [0, 0.22], [-0.09, 0.34], [0.09, 0.34]]) s.add(ball(0.035, std("#fff6dc"), x, y, 0.47)); for (const e of [-1, 1]) s.add(ball(0.03, std("#120c08", { roughness: 0.1 }), 0.07 * e, -0.25, 0.25));
    const legs: { a: THREE.Mesh; b: THREE.Mesh; s: number; k: number }[] = []; for (const q of [-1, 1]) for (let k = 0; k < 4; k++) { const a = rod(v(0, 0, 0), v(0, 1, 0), 0.028, dk), b = rod(v(0, 0, 0), v(0, 1, 0), 0.02, bd, 0.012); s.add(a, b); legs.push({ a, b, s: q, k }); }
    const fly = new THREE.Group(), fb = std("#3f5a78", { metalness: 0.5, roughness: 0.3 }); const f1 = ball(0.16, fb, 0, 0, 0); f1.scale.set(1.5, 1, 1); fly.add(f1, ball(0.11, std("#2a3340"), 0.28, 0.02, 0), ball(0.07, std("#c8403a", { roughness: 0.2 }), 0.33, 0.05, 0.08), ball(0.07, std("#c8403a", { roughness: 0.2 }), 0.33, 0.05, -0.08)); const wg = [-1, 1].map((e) => { const w = mesh(new THREE.CircleGeometry(0.26, 18), clear("#eaf6ff", 0.45)), p = new THREE.Group(); w.scale.set(1, 0.45, 1); w.position.x = -0.2; p.add(w); p.position.set(-0.02, 0.12, 0.07 * e); fly.add(p); return { p, e }; });
    const bl = mesh(new THREE.IcosahedronGeometry(0.34, 3), silk, [0, CY, 0.1]); g.add(web, line, s, fly, bl); return { g, web, silk, spokes, sp, fr, line, s, legs, fly, wg, bl };
  }, []);
  const u = sat(t / D), n = SP; const have = { spokes: 1, sp: 1, fr: 1 };
  if (mode === "drift") { have.spokes = 0; have.sp = 0; have.fr = 0; } else if (mode === "spokes") { have.spokes = u * 1.1; have.sp = 0; } else if (mode === "spiral") have.sp = u * 1.02;
  const hit = 0.3, shk = mode === "catch" ? Math.max(0, t - hit * D) : 0, wob = mode === "catch" && shk > 0 ? Math.sin(shk * 38) * Math.exp(-shk * 1.9) * 0.16 : 0.012 * Math.sin(vt * 2.2), roll = mode === "ball" ? sm(0.05, 0.75, u) : 0;
  m.web.position.z = wob; m.web.rotation.set(wob * 0.12, wob * 0.2, 0); m.web.scale.setScalar(1); m.web.position.set(0, 0, wob);
  if (roll > 0) { const k = Math.max(0.02, 1 - roll); m.web.scale.set(k, k, 1); m.web.position.y = CY * (1 - k); m.web.rotation.z = roll * 2.2; } else m.web.rotation.z = 0; m.web.visible = roll < 0.97; m.bl.visible = roll > 0.15; m.bl.scale.setScalar(Math.max(0.01, sm(0.15, 1, roll))); m.bl.rotation.set(t * 3, t * 2, 0);
  m.spokes.forEach((r, i) => { const k = sat(have.spokes * n - ((i * 11) % n)); r.visible = k > 0.01; if (k > 0.01) aim(r, v(0, CY, 0), v(0, CY, 0).lerp(spokeEnd(i), k)); }); m.fr.forEach((r) => { r.visible = have.fr > 0; }); reveal(m.sp, have.sp);
  m.line.visible = mode === "drift"; if (mode === "drift") { const k = sm(0.02, 0.72, u), fre = 1 - sm(0.7, 0.85, u); const pts = Array.from({ length: 24 }, (_, i) => { const q = i / 23; return v(-3.3 + 6.6 * k * q, 5.0 + 0.5 * Math.sin(q * 3.1) * (1 - 2 * fre) * 0.4 + fre * (0.55 * Math.sin(q * 5 - t * 4) * q + 0.4 * q), fre * 0.5 * Math.sin(q * 4 - t * 3) * q); }); m.line.geometry.dispose(); m.line.geometry = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 60, 0.022, 6); }
  // the spider: where it sits and whether it walks
  let p = v(0, CY, 0.06), walk = 0, dir = Math.PI; const target = v(1.15, CY + 0.95, 0.06);
  if (mode === "drift") { p = v(-3.15, 5.0, 0.3); dir = -Math.PI / 2; } else if (mode === "spokes") { const i = Math.min(n - 1, Math.floor(have.spokes * n)), f = have.spokes * n - i; p = v(0, CY, 0.06).lerp(spokeEnd((i * 1) % n), 0.35 + 0.3 * Math.sin(f * Math.PI)); walk = 1; dir = Math.atan2(p.y - CY, p.x) - Math.PI / 2; } else if (mode === "spiral") { p = spiral(Math.min(0.999, have.sp)); p.z = 0.08; walk = 1; const q = spiral(Math.max(0, have.sp - 0.004)); dir = Math.atan2(p.y - q.y, p.x - q.x) + Math.PI / 2; }
  else if (mode === "catch") { const k = sm(hit + 0.14, hit + 0.45, u); p.lerp(target.clone().add(v(-0.3, -0.25, 0)), k); walk = k > 0 && k < 1 ? 1 : 0; dir = mix(Math.PI, Math.PI * 0.75, sm(hit, hit + 0.14, u)); dir = k > 0 ? Math.atan2(target.y - CY, target.x) + Math.PI / 2 : dir; } else if (mode === "ball") p = v(0.75, CY - 0.1, 0.15);
  m.s.position.copy(p); m.s.position.z += wob; m.s.rotation.z = mode === "wait" || mode === "wide" || (mode === "catch" && dir === Math.PI) ? 0 : dir; m.s.scale.setScalar(mode === "wide" ? 1.1 : 1.0);
  m.legs.forEach(({ a, b, s, k }) => { const an = [0.95, 0.35, -0.35, -1.0][k], w = walk * 0.12 * Math.sin(vt * 22 + k * 2 + s), kn = v(s * (0.36 + 0.03 * k), -0.1 - Math.sin(an) * 0.3 + w, 0.36), ft = v(s * (0.62 + 0.12 * (k === 1 || k === 2 ? 1 : 0)), -0.1 - Math.sin(an) * 0.85 + w * 1.5, -0.05); aim(a, v(s * 0.1, -0.1 - an * 0.05, 0.14), kn); aim(b, kn, ft); });
  m.fly.visible = mode === "catch"; if (mode === "catch") { const k = sat(u / hit), q = target.clone().add(v(-0.1, 0.1, 0.1)); m.fly.position.copy(v(2.6, CY + 2.4, 5).lerp(q, k)); if (k >= 1) m.fly.position.z += wob; else m.fly.position.y += 0.15 * Math.sin(t * 14); m.fly.rotation.set(0, k < 1 ? 2.2 : 1.2, k < 1 ? 0.2 : 0.5 + 0.35 * Math.sin(t * 30) * Math.exp(-shk)); m.wg.forEach(({ p: w, e }) => { w.rotation.x = e * (0.9 + 0.8 * Math.sin(t * 70)) * (u < 0.75 ? 1 : 0.3); }); }
  return <primitive object={m.g} />;
};
export const webCam = (t: number, D: number, mode: string, seed: number): CamOut => {
  const u = sat(t / D), e = sm(0, 1, u), s = seed % 2 ? 1 : -1;
  if (mode === "drift") return orb(v(mix(-2.0, 0, e), 4.5, 0), mix(9.5, 18, sm(0.2, 0.85, u)), 0, mix(0.25, 0.05, e), 40, -9);
  if (mode === "wait") return orb(v(0, CY, 0.2), mix(5.6, 3.4, e), mix(0.05, -0.05, e), mix(-0.5, 0.25, e), 40, -9);
  if (mode === "catch") return orb(v(mix(0.3, 0.75, e), mix(CY + 0.2, CY + 0.6, e), 0), mix(8, 4.8, sm(0.2, 0.9, u)), 0.03, mix(-0.35, 0.2, e), 40, -9);
  if (mode === "ball") return orb(v(0.2, CY, 0), mix(9, 6, e), 0, mix(0.2, -0.1, e), 40, -9);
  if (mode === "spiral") return orb(v(0, CY, 0), mix(7.6, 8.6, e), 0, mix(0.45, 0.1, e), 40, -9);
  return orb(v(0, CY, 0), mix(mode === "wide" ? 10 : 8.6, mode === "wide" ? 11.5 : 9.4, e), 0.02, s * mix(0.4, 0.05, e), 40, -9);
};
