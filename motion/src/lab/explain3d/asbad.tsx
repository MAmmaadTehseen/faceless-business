// explain3d/asbad.tsx: an asbad, the upright (vertical-axis) windmill of eastern Iran, which grinds grain (2026-12-14).
// One machine tells the whole story and everything that is said moves. No people, no faces, no writing.
//   set    asbadHill: a row of two-storey mud-brick mills on a dry hilltop; the middle mill's lower room is cut open
//   thing  asbad: spin (the rotors turn like carousels), gap (the wind squeezes through the wall opening, a measuring line
//          across it), blades (gusts push the blades on one side), shaft (down the pole, through the roof, to the stone),
//          stone (the top millstone turns), shake (the stick trembles, grain slides into the stone's eye),
//          flour (faster wind, more grain, flour heaps up), wide (a calm closing view of the row)
// Shape and sizes follow the measured mill in Nehbandan (nature.com/articles/s40494-021-00587-0): two storeys; upper walls
// 4 m on three sides, the third facing the wind with a 1-1.2 m opening; 3 m blades, 6 to 8 of them, turning clockwise; the
// upright axle goes through the roof into the 1.4 m runner stone; a 0.4 m stick on the stone shakes the grain gutter.
// 1 unit = 1 / 0.6 m. The wind blows to +z; the open lee side faces the camera. Clockwise from above = the +x blades go
// downwind, so the opening stands on the +x side.
import React, { useMemo } from "react";
import * as THREE from "three";
import { CamOut } from "./look";
import { Lib, SetDef, ThingP, bx, canvasTex, h1, pbr, plane, sat, shadow, sm, std } from "./lib";

const v = (x: number, y: number, z = 0) => new THREE.Vector3(x, y, z);
const mix = (a: number, b: number, t: number) => a + (b - a) * t;
const H0 = 2.4, SLAB = 0.16, TOP = 4.96, W = 2.5, T = 0.44, PITCH = W + T, ZW = -1.4, ZF = 1.45;   // rooms, walls, wind wall, lee edge
const GX = 0.72, GW = 0.66;                         // the opening: centre and width (1.1 m)
const RR = 1.12;                                    // rotor radius
const SR = 0.42, SY = 0.86;                         // runner stone radius (1.4 m across), its top
const MILLS = [-3, -2, -1, 0, 1, 2, 3];

let _mud: THREE.Texture | null = null;
/** Straw-flecked mud plaster with weathered courses. */
const mudTex = () => (_mud ??= (() => {
  const t = canvasTex(1024, 1024, (c) => {
    c.fillStyle = "#c79a68"; c.fillRect(0, 0, 1024, 1024);
    for (let i = 0; i < 900; i++) { const r = 20 + 80 * h1(i, 3), k = h1(i, 4); c.fillStyle = k < 0.5 ? `rgba(150,104,62,${0.05 + 0.07 * h1(i, 5)})` : `rgba(232,196,146,${0.05 + 0.08 * h1(i, 5)})`; c.beginPath(); c.ellipse(h1(i, 1) * 1024, h1(i, 2) * 1024, r * 1.6, r * 0.6, 0, 0, 7); c.fill(); }
    for (let j = 0; j < 16; j++) { c.strokeStyle = "rgba(112,74,42,0.22)"; c.lineWidth = 3; c.beginPath(); for (let x = 0; x <= 1024; x += 32) c.lineTo(x, j * 64 + 6 * Math.sin(x * 0.02 + j * 3)); c.stroke();
      for (let i = 0; i < 8; i++) { const x = i * 128 + (j % 2) * 64 + 14 * h1(i, j); c.beginPath(); c.moveTo(x, j * 64 + 4); c.lineTo(x + 4, j * 64 + 60); c.stroke(); } }
    for (let i = 0; i < 2600; i++) { const a = h1(i, 13) * 3.2, l = 5 + 12 * h1(i, 14), x = h1(i, 11) * 1024, y = h1(i, 12) * 1024; c.strokeStyle = h1(i, 15) < 0.6 ? "rgba(244,218,160,0.5)" : "rgba(96,62,34,0.35)"; c.lineWidth = 1.6; c.beginPath(); c.moveTo(x, y); c.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l); c.stroke(); }
  });
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  return t;
})());
const mud = (rx: number, ry: number, color = "#ffffff") => { const m = mudTex().clone(); m.repeat.set(rx, ry); m.needsUpdate = true; return std(color, { map: m, bumpMap: m, bumpScale: 1.2, roughness: 1 }); };

/** The lee edge of a side wall steps down, as on the real mills. */
const sideWall = (mat: THREE.Material, y0: number): THREE.Mesh => {
  const s = new THREE.Shape(), z = [ZW - T / 2, ZF];
  s.moveTo(-z[0], y0); s.lineTo(-z[1], y0);
  if (y0 > 1) { s.lineTo(-z[1], 2.95); s.lineTo(-z[1] + 0.35, 2.95); s.lineTo(-z[1] + 0.35, 3.6); s.lineTo(-z[1] + 0.75, 3.6); s.lineTo(-z[1] + 0.75, 4.3); s.lineTo(-z[1] + 1.2, 4.3); s.lineTo(-z[1] + 1.2, TOP); }
  else s.lineTo(-z[1], H0);
  s.lineTo(-z[0], y0 > 1 ? TOP : H0); s.closePath();
  const m = new THREE.Mesh(new THREE.ExtrudeGeometry(s, { depth: T, bevelEnabled: true, bevelSize: 0.025, bevelThickness: 0.025, bevelSegments: 2 }), mat);
  m.rotation.y = Math.PI / 2;                       // shape x -> -z
  return m;
};

export const asbadHill = (_L: Lib, mode = ""): SetDef => {
  const g = new THREE.Group();
  const sand = canvasTex(1024, 1024, (c) => {
    c.fillStyle = "#cfae7c"; c.fillRect(0, 0, 1024, 1024);
    for (let i = 0; i < 5000; i++) { const k = h1(i, 4); c.fillStyle = k < 0.5 ? `rgba(140,104,66,${0.06 + 0.16 * h1(i, 5)})` : `rgba(246,222,176,${0.06 + 0.16 * h1(i, 5)})`; const r = 2 + 20 * h1(i, 3) ** 4; c.beginPath(); c.ellipse(h1(i, 1) * 1024, h1(i, 2) * 1024, r * 2, r, 0, 0, 7); c.fill(); }
  });
  sand.wrapS = sand.wrapT = THREE.RepeatWrapping; sand.repeat.set(40, 40);
  g.add(plane(400, 400, std("#ffffff", { map: sand, roughness: 1 }), 0, 0, 0, -Math.PI / 2));
  const wm = mud(0.36, 0.36), box = mud(1.1, 0.9), inner = mud(1.0, 0.9, "#e9cfae"), beam = std("#7d5a38", { roughness: 0.95 }), dark = std("#24170d", { roughness: 1 });
  for (let i = MILLS[0]; i <= MILLS[MILLS.length - 1] + 1; i++) {                    // shared side walls
    const x = (i - 0.5) * PITCH - T / 2;
    for (const y0 of [0, H0]) { const s = sideWall(wm, y0); s.position.x = x; g.add(s); }
  }
  for (const i of MILLS) {
    const x = i * PITCH, hw = W / 2, m = i === 0 ? inner : box;
    g.add(bx(W, H0, T, m, x, 0, ZW));                                                  // lower back wall
    const l = GX - GW / 2 + hw, r = hw - GX - GW / 2;                                 // wind wall with its opening
    g.add(bx(l, TOP - H0, T, box, x - hw + l / 2, H0, ZW), bx(r, TOP - H0, T, box, x + hw - r / 2, H0, ZW));
    g.add(bx(GW + 0.3, 0.1, T * 0.8, beam, x + GX, TOP - 0.1, ZW));
    if (i === 0) {                                                                     // the floor between the rooms, with the pole's hole
      const s = new THREE.Shape([new THREE.Vector2(-hw, ZW), new THREE.Vector2(hw, ZW), new THREE.Vector2(hw, ZF), new THREE.Vector2(-hw, ZF)]);
      const h = new THREE.Path(); h.absarc(0, 0, 0.17, 0, Math.PI * 2, true); s.holes.push(h);
      const f = new THREE.Mesh(new THREE.ExtrudeGeometry(s, { depth: SLAB, bevelEnabled: false }), wm); f.rotation.x = Math.PI / 2; f.position.y = H0 + 0.02; g.add(f);
      for (let k = 0; k < 5; k++) if (k !== 2) { const b = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, W, 10), beam); b.rotation.z = Math.PI / 2; b.position.set(0, H0 - SLAB - 0.03, -1.0 + k * 0.5); g.add(b); }
    } else {
      g.add(bx(W, SLAB, ZF - ZW, box, x, H0 - SLAB, (ZF + ZW) / 2), bx(W, H0, 0.3, box, x, 0, ZF - 0.2), bx(0.62, 1.15, 0.04, dark, x - 0.3, 0, ZF - 0.04), bx(0.8, 0.09, 0.1, beam, x - 0.3, 1.15, ZF - 0.04));
    }
    const kb = new THREE.Mesh(new THREE.CylinderGeometry(0.085, 0.085, PITCH + 0.5, 12), beam); kb.rotation.z = Math.PI / 2; kb.position.set(x, TOP - 0.04, 0); g.add(kb);
  }
  for (let i = 0; i < 26; i++) {                                                        // bare hills far away, dry shrubs near
    const far = i < 12, m = new THREE.Mesh(new THREE.IcosahedronGeometry(1, 3), std(far ? ["#b99a72", "#a98b68", "#c7a97e"][i % 3] : "#8d8350", { roughness: 1, flatShading: !far }));
    if (far) { m.position.set(-130 + i * 24, -4, -120 - 60 * h1(i, 1)); m.scale.set(34 + 20 * h1(i, 2), 10 + 12 * h1(i, 3), 20); }
    else { const a = h1(i, 1) * 6.28, d = 12 + 16 * h1(i, 2), s = 0.14 + 0.2 * h1(i, 3); m.position.set(Math.cos(a) * d, s * 0.4, Math.sin(a) * d * 0.8 + (Math.sin(a) > 0 ? 3 : -5)); m.scale.set(s * 1.5, s, s * 1.4); }
    g.add(m);
  }
  shadow(g, true, true);
  return { group: g, hdr: "nature", bg: "#d9e2e6", fog: ["#e3cfae", 26, 190], exposure: 0.96, env: 0.62, tone: "neutral", sat: 1.04, con: 0.18, blur: 0.35, ao: false, warm: 0.7,
    key: { dir: mode === "gap" ? [-0.55, 0.7, -0.85] : [0.5, 0.72, 0.85], int: 2.6, color: "#ffe6bd" },
    slots: { work: { x: 0, z: 0, ry: 0 }, stand: [], path: [], thing: [0, 0, 0] }, subject: [0, 3.6, 0], cam: { dist: 12, height: 1, az: 0 } };
};

const ROTW = () => std("#b98a55", { roughness: 0.85 });
const buildRotor = (L: Lib, full: boolean): THREE.Group => {
  const g = new THREE.Group(), wood = pbr(L, "oak_planks", 0.22, 1.1, { color: "#e2c49a" }), dk = std("#6d4c2e", { roughness: 0.9 }), y0 = H0 + 0.2, len = 1.8, mat = L.tex.oak_planks ? wood : ROTW();
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.085, 0.085, full ? TOP - SY + 0.1 : TOP - H0, 16), dk); pole.position.y = full ? (TOP + SY - 0.1) / 2 : (TOP + H0) / 2; g.add(pole);
  if (full) for (const y of [1.5, 2.05]) { const r = new THREE.Mesh(new THREE.TorusGeometry(0.09, 0.02, 8, 20), std("#4a3826")); r.rotation.x = Math.PI / 2; r.position.y = y; g.add(r); }
  for (let i = 0; i < 6; i++) {
    const a = new THREE.Group(); a.rotation.y = (i / 6) * Math.PI * 2;
    for (const y of [0.16, 0.5, 0.84]) a.add(bx(RR, 0.06, 0.07, dk, RR / 2, y0 + len * y - 0.03, 0));
    for (let k = 0; k < 4; k++) a.add(bx(0.2, len - 0.06 * h1(i * 4 + k), 0.035, mat, 0.36 + k * 0.215, y0 + 0.04 * h1(i * 4 + k, 2), 0.05));
    g.add(a);
  }
  return shadow(g) as THREE.Group;
};

const stoneTex = () => canvasTex(512, 512, (c) => {
  c.fillStyle = "#a79d90"; c.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 2600; i++) { const k = h1(i, 4); c.fillStyle = k < 0.5 ? `rgba(70,62,54,${0.1 + 0.25 * h1(i, 5)})` : `rgba(226,218,204,${0.1 + 0.25 * h1(i, 5)})`; c.beginPath(); c.arc(h1(i, 1) * 512, h1(i, 2) * 512, 1 + 4 * h1(i, 3), 0, 7); c.fill(); }
  c.strokeStyle = "rgba(60,50,42,0.8)"; c.lineWidth = 7;
  for (let i = 0; i < 12; i++) { const a = (i / 12) * 6.283; c.beginPath(); c.moveTo(256 + Math.cos(a) * 88, 256 + Math.sin(a) * 88); c.lineTo(256 + Math.cos(a + 0.3) * 246, 256 + Math.sin(a + 0.3) * 246); c.stroke(); }
});

const NWIND = 190, NGRAIN = 120, NFLOUR = 220;
/** A puff of wind on its way: outside it is spread wide, it squeezes into the opening, passes the +x blades and leaves. */
const windAt = (i: number, s: number, out: THREE.Vector3): THREE.Vector3 => {
  const z = mix(-9, 5.5, s), a = h1(i, 1) - 0.5, b = h1(i, 2), far = sat((ZW - z) / 5), through = 1 - Math.min(1, far * 1.15);
  const xg = GX + a * GW * 0.86, yg = H0 + 0.3 + b * 1.95, after = sat((z - ZW) / (5.5 - ZW));
  return out.set(mix(a * 6.5 + GX, xg, sm(0, 1, through)) + after * after * (a * 3 + 0.4) + 0.06 * Math.sin(z * 2 + i), mix(1.4 + b * 4.6, yg, sm(0, 1, through)) + after * 0.5 * (b - 0.3), z);
};

export const Asbad: React.FC<ThingP> = ({ L, t, D, mode, vt, accent }) => {
  const m = useMemo(() => {
    const g = new THREE.Group(), rotors = MILLS.map((i) => { const r = buildRotor(L, i === 0); r.position.x = i * PITCH; g.add(r); return r; });
    const st = stoneTex(), top = std("#ffffff", { map: st, roughness: 0.95 }), side = std("#9c9285", { roughness: 1 }), wood = std("#8a6239", { roughness: 0.85 }), pale = std("#c99a5e", { roughness: 0.8 });
    const runner = new THREE.Group(), rs = new THREE.Mesh(new THREE.CylinderGeometry(SR, SR * 1.01, 0.17, 48), [side, top, top]); rs.position.y = SY - 0.085; runner.add(rs);
    for (let i = 0; i < 9; i++) { const a = (i / 9) * 6.283 + h1(i) * 0.3, c = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.09, 0.03), std("#6f665b")); c.position.set(Math.cos(a) * SR, SY - 0.09, Math.sin(a) * SR); c.rotation.y = -a + Math.PI / 2; runner.add(c); }
    const eye = new THREE.Mesh(new THREE.RingGeometry(0.085, 0.15, 32), std("#2a2019", { roughness: 1 })); eye.rotation.x = -Math.PI / 2; eye.position.y = SY + 0.004; runner.add(eye);
    const bed = new THREE.Mesh(new THREE.CylinderGeometry(SR, SR, 0.16, 48), side); bed.position.y = SY - 0.27;
    const plinth = new THREE.Mesh(new THREE.CylinderGeometry(0.78, 0.86, 0.46, 40), mud(2, 0.5)); plinth.position.y = 0.23;
    const rim = new THREE.Mesh(new THREE.TorusGeometry(0.74, 0.06, 12, 48), mud(4, 0.3)); rim.rotation.x = Math.PI / 2; rim.position.y = 0.48;
    g.add(runner, bed, plinth, rim);
    // grain box on two posts, its gutter and the stick that rides on the stone
    const hop = new THREE.Group(), hb = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.15, 0.5, 4, 1, true), std("#a3743f", { roughness: 0.85, side: THREE.DoubleSide })); hb.rotation.y = Math.PI / 4; hb.position.set(-0.62, 1.62, 0);
    const heap = new THREE.Mesh(new THREE.SphereGeometry(0.31, 24, 12, 0, 6.283, 0, Math.PI / 2), std("#e0a63a", { roughness: 0.9 })); heap.scale.set(0.95, 0.5, 0.95); heap.position.set(-0.62, 1.79, 0);
    for (const z of [-0.34, 0.34]) hop.add(bx(0.07, 1.7, 0.07, wood, -0.98, 0, z)); hop.add(bx(0.07, 0.07, 0.75, wood, -0.98, 1.66, 0), bx(0.5, 0.05, 0.05, wood, -0.8, 1.45, 0.3), bx(0.5, 0.05, 0.05, wood, -0.8, 1.45, -0.3));
    hop.add(hb, heap); g.add(shadow(hop));
    const gut = new THREE.Group(); gut.add(bx(0.52, 0.02, 0.15, pale, 0, 0, 0), bx(0.52, 0.07, 0.018, pale, 0, 0, 0.075), bx(0.52, 0.07, 0.018, pale, 0, 0, -0.075));
    const stick = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.026, 0.42, 12), std(accent, { roughness: 0.6 }));
    g.add(shadow(gut), stick);
    const grain = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 8, 6), std("#f0b840", { roughness: 0.6 }), NGRAIN); grain.frustumCulled = false; grain.castShadow = true;
    const flour = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 7, 5), std("#fff8ea", { roughness: 1, emissive: "#fff3da", emissiveIntensity: 0.25 }), NFLOUR); flour.frustumCulled = false;
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.585, 0.13, 14, 60), std("#fff6e4", { roughness: 1 })); ring.rotation.x = Math.PI / 2;
    const wm = new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.62, depthWrite: false });
    const wind = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), wm, NWIND); wind.frustumCulled = false; wind.renderOrder = 4;
    const dm = new THREE.MeshBasicMaterial({ color: "#edd5ac", transparent: true, opacity: 0.16, depthWrite: false });
    const dust = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 10, 8), dm, 70); dust.frustumCulled = false;
    const lm = new THREE.MeshBasicMaterial({ color: new THREE.Color(accent), depthTest: false }), bar = new THREE.Mesh(new THREE.BoxGeometry(1, 0.075, 0.05), lm), e0 = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.36, 0.05), lm), e1 = e0.clone();
    for (const x of [bar, e0, e1]) { x.renderOrder = 9; g.add(x); }
    g.add(grain, flour, ring, wind, dust);
    return { g, rotors, runner, gut, stick, grain, flour, ring, wind, dust, wm, bar, e0, e1 };
  }, [L, accent]);
  const M = new THREE.Matrix4(), q = new THREE.Quaternion(), p = new THREE.Vector3(), p2 = new THREE.Vector3(), s = new THREE.Vector3(), X = v(1, 0, 0), u = sat(t / D);
  // speed: calm 1.5 rad/s; "flour" starts there and speeds up with the wind
  const w0 = 1.5, boost = mode === "flour" ? 2.6 * (t * t) / (2 * Math.max(0.8, D)) : 0, ang = w0 * vt + boost, fast = mode === "flour" ? 1 + 1.7 * u : 1;
  m.rotors.forEach((r, k) => { const i = MILLS[k]; r.rotation.y = -(i === 0 ? ang : w0 * (0.9 + 0.2 * h1(k, 7)) * vt + k * 0.4); });   // minus = clockwise from above
  m.runner.rotation.y = -ang;
  // the stick hops on the rough stone and shakes the gutter
  const jit = (k: number) => 0.016 * Math.sin(vt * 47 * Math.sqrt(fast) + k) + 0.01 * Math.sin(vt * 71 + 2 * k);
  const top = v(-0.3 + jit(1), 1.2 + Math.abs(jit(2)) * 1.4, 0.13), foot = v(-0.2 + jit(3), SY + 0.012 + Math.abs(jit(4)), 0.25);
  m.stick.position.copy(top).add(foot).multiplyScalar(0.5); m.stick.quaternion.setFromUnitVectors(v(0, 1, 0), top.clone().sub(foot).normalize());
  m.gut.position.set(-0.34 + jit(1) * 0.7, 1.17 + Math.abs(jit(2)), 0); m.gut.rotation.z = -0.42 + jit(5) * 1.2;
  for (let i = 0; i < NGRAIN; i++) {
    const on = h1(i, 9) < (mode === "flour" ? 0.45 + 0.55 * u : 0.55), ph = (vt * (0.75 + 0.15 * h1(i, 1)) * Math.sqrt(fast) + h1(i, 2)) % 1, z = (h1(i, 3) - 0.5) * 0.11;
    if (ph < 0.62) { const k = ph / 0.62; p.set(-0.56 + 0.45 * k + jit(i) * 0.4, 1.29 - 0.2 * k + Math.abs(jit(i + 1)) * 0.9, z); }
    else { const k = (ph - 0.62) / 0.38; p.set(-0.11 + 0.02 * k, 1.09 - (1.09 - SY) * k * k, z * (1 - 0.3 * k) + 0.02); }
    const r = on ? 0.016 : 0.0001; q.setFromAxisAngle(X, h1(i, 4) * 6 + vt * 5); M.compose(p, q, s.set(r, r * 0.75, r * 1.6)); m.grain.setMatrixAt(i, M);
  }
  m.grain.instanceMatrix.needsUpdate = true;
  // flour falls out of the joint between the stones all the way round, and the ring of flour in the trough grows
  for (let i = 0; i < NFLOUR; i++) {
    const on = h1(i, 9) < (mode === "flour" ? 0.4 + 0.6 * u : 0.4), ph = (vt * (1.5 + h1(i, 1)) + h1(i, 2)) % 1, a = h1(i, 3) * 6.283 - ang * 0.3, r = SR + 0.02 + 0.13 * ph * (0.4 + h1(i, 4));
    const k = on ? 0.01 + 0.012 * h1(i, 5) : 0.0001; M.compose(p.set(Math.cos(a) * r, SY - 0.19 - 0.17 * ph * ph, Math.sin(a) * r), q.identity(), s.set(k, k, k)); m.flour.setMatrixAt(i, M);
  }
  m.flour.instanceMatrix.needsUpdate = true;
  const heap = mode === "flour" ? mix(0.45, 1.25, u) : 0.45; m.ring.scale.set(1, 1, heap); m.ring.position.y = 0.44 + 0.05 * heap;
  // wind: thin bright streaks that follow the squeeze through the opening
  const strong = mode === "gap" || mode === "blades" || mode === "spin" ? 1 : mode === "wide" ? 0.6 : 0.35;
  m.wm.opacity = 0.6 * strong; m.wind.visible = !["stone", "shake", "flour"].includes(mode) || false;
  for (let i = 0; i < NWIND; i++) {
    const c = i % 3 === 0 && mode !== "gap" && mode !== "blades" ? MILLS[Math.floor(h1(i, 8) * MILLS.length)] * PITCH : 0, sp = 0.42 + 0.2 * h1(i, 5), k = (vt * sp + h1(i, 6)) % 1;
    windAt(i, k, p); windAt(i, Math.min(1, k + 0.035), p2); const d = p2.clone().sub(p), len = d.length(); p.add(p2).multiplyScalar(0.5); p.x += c;
    const near = mode === "gap" ? sat((p.z + 5.6) / 1.6) : 1 - sat((p.z - 0.6) / 1.6);   // none right in front of the lens
    const th = 0.0001 + 0.011 * near * (0.6 + 0.8 * h1(i, 7)) * Math.sin(Math.PI * k) ** 0.5; q.setFromUnitVectors(X, d.multiplyScalar(1 / Math.max(1e-6, len))); M.compose(p, q, s.set(len * 1.8, th, th)); m.wind.setMatrixAt(i, M);
  }
  m.wind.instanceMatrix.needsUpdate = true;
  for (let i = 0; i < 70; i++) { const k = (vt * (0.2 + 0.1 * h1(i, 1)) + h1(i, 2)) % 1, r = (0.15 + 0.5 * h1(i, 3)) * Math.sin(Math.PI * k); M.compose(p.set((h1(i, 4) - 0.5) * 26, 0.15 + 0.5 * h1(i, 5) * k, mix(-14, 12, k)), q.identity(), s.set(r * 2.4, r * 0.6, r)); m.dust.setMatrixAt(i, M); }
  m.dust.instanceMatrix.needsUpdate = true;
  // measuring line across the opening, on the windward face
  const sz = mode === "gap" ? sm(0.25, 0.5, u) : 0, zb = ZW - T / 2 - 0.06, yb = 3.55;
  for (const x of [m.bar, m.e0, m.e1]) x.visible = sz > 0.02;
  m.bar.scale.x = GW * Math.max(0.01, sz); m.bar.position.set(GX, yb, zb); m.e0.position.set(GX - (GW * sz) / 2, yb, zb); m.e1.position.set(GX + (GW * sz) / 2, yb, zb);
  return <primitive object={m.g} />;
};

export const asbadCam = (t: number, D: number, mode: string, seed: number): CamOut => {
  const u = sat(t / D), e = sm(0, 1, u), side = seed % 2 ? 1 : -1;
  const at = (look: THREE.Vector3, d: number, el: number, az: number, fov = 38): CamOut => {
    const pos = look.clone().add(v(Math.sin(az) * Math.cos(el) * d, Math.sin(el) * d, Math.cos(az) * Math.cos(el) * d));
    pos.y = Math.max(0.3, pos.y);
    return { pos, look, fov, focus: d };
  };
  if (mode === "spin") return at(v(0, mix(3.1, 3.2, e), 0), mix(9.6, 7.6, e), mix(0.5, 0.42, e), mix(-0.42, 0.1, e));                // from above: a carousel
  if (mode === "gap") return at(v(mix(0.5, GX, e), mix(3.2, 3.35, e), ZW), mix(9.2, 5.2, e), mix(0.12, 0.05, e), Math.PI + mix(0.5, 0.16, e));   // from the windward side
  if (mode === "blades") return at(v(0.25, 3.35, 0), mix(6.0, 5.2, e), mix(0.34, 0.2, e), mix(0.42, -0.2, e));
  if (mode === "shaft") { const f = sm(0.12, 0.85, u); return at(v(0, mix(3.5, 0.6, f), 0), mix(5.6, 4.6, f), mix(0.12, 0.22, f), mix(0.28, 0.02, f)); }
  if (mode === "stone") return at(v(0, 0.42, 0), mix(3.9, 3.3, e), mix(0.5, 0.36, e), mix(-0.3, 0.2, e));
  if (mode === "shake") return at(v(-0.2, 0.8, 0.05), mix(2.6, 2.05, e), mix(0.24, 0.32, e), mix(0.5, 0.22, e));
  if (mode === "flour") return at(v(0.1, 0.3, 0.25), mix(3.0, 3.7, e), mix(0.85, 0.98, e), mix(0.7, 0.35, e));
  return at(v(mix(0.4, 0, e) * side, 2.9, 0), mix(14.5, 17.5, e), mix(0.12, 0.2, e), side * mix(0.5, 0.3, e));
};
