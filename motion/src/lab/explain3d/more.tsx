// explain3d/more.tsx: topic-free objects that ACT on a tabletop, so a script's idea can be staged with things: vessel
// (fill / drain / still), gears (turn / start / stop), document (unroll / stamp / patent), plant (grow / still), bulb
// (on / off), balance (tip_left / tip_right / level), hourglass (run), stack (grow / compare / shrink), globe (spin).
// Procedural or Poly Haven CC0 (lab/explain3d/assets.json); licences in lab/explain3d/LICENSES.md. The historic street
// sets went with the human cast in round 4 (git history: 5734cbb).
import React, { useMemo } from "react";
import * as THREE from "three";
import { Lib, SetDef, ThingP, bx, canvasTex, h1, pbr, plane, prop, shadow, sm, std } from "./lib";
import { trapLead } from "./machine";

export const MORE_SETS: Record<string, (L: Lib) => SetDef> = {
  tabletop: (L) => {
    const g = new THREE.Group();
    const top = plane(6, 6, pbr(L, "wood_table", 2.2, 2.2), 0, 0, 0, -Math.PI / 2);
    g.add(top);
    return { group: g, hdr: "home", sky: true, bgBlur: 0.55, bgIntensity: 0.55, bg: "#2a221c", exposure: 1.0, env: 0.8,
      key: { dir: [-0.6, 0.75, 0.5], int: 2.2, color: "#ffeedd" }, warm: 1.15,
      slots: { work: { x: 0, z: -0.6, ry: 0 }, stand: [{ x: 0.6, z: -0.5, ry: -0.3 }], path: [[[-2, -0.8], [2, -0.8]]], thing: [0, 0, 0] },
      subject: [0, 0.15, 0], cam: { dist: 1.2, height: 0.35, az: 12 }, dof: 0.6 };
  },
};

// ================================================================== generic acting objects (y = 0 is the surface)
const glassM = () => new THREE.MeshPhysicalMaterial({ color: "#e8f2f6", roughness: 0.04, transparent: true, opacity: 0.2, side: THREE.DoubleSide,
  depthWrite: false, clearcoat: 1, clearcoatRoughness: 0.02, ior: 1.5, specularIntensity: 1 });
const waterM = () => new THREE.MeshPhysicalMaterial({ color: "#7fb8d0", roughness: 0.05, transparent: true, opacity: 0.62, clearcoat: 1, depthWrite: false });
const brassM = () => new THREE.MeshStandardMaterial({ color: "#c9a24a", metalness: 1, roughness: 0.3 });
const steelM = () => new THREE.MeshStandardMaterial({ color: "#b9bec4", metalness: 1, roughness: 0.32 });

/** Glass vessel: fill (a stream pours in and the level rises), drain (the level falls, a stream leaves the spout), still. */
export const Vessel: React.FC<ThingP> = ({ t, D, mode, at }) => {
  const m = useMemo(() => {
    const g = new THREE.Group();
    const prof = [[0.0, 0.0], [0.11, 0.0], [0.115, 0.01], [0.115, 0.3], [0.125, 0.31]].map(([x, y]) => new THREE.Vector2(x, y));
    const glass = new THREE.Mesh(new THREE.LatheGeometry(prof, 48), glassM());
    const liquid = new THREE.Mesh(new THREE.CylinderGeometry(0.108, 0.108, 1, 48), waterM());
    const surf = new THREE.Mesh(new THREE.CircleGeometry(0.108, 48), new THREE.MeshPhysicalMaterial({ color: "#9fd0e0", roughness: 0.02, clearcoat: 1, transparent: true, opacity: 0.8 }));
    surf.rotation.x = -Math.PI / 2;
    const stream = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.012, 1, 12), waterM());
    const spout = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.06, 12), steelM());
    spout.rotation.z = Math.PI / 2; spout.position.set(0.14, 0.02, 0);
    const ticks = new THREE.Group();
    for (let i = 1; i <= 5; i++) { const tk = bx(0.03, 0.003, 0.002, std("#ffffff", { roughness: 0.4 }), -0.1, i * 0.05, 0.1); ticks.add(tk); }
    g.add(liquid, surf, stream, glass, ticks, mode === "drain" ? spout : new THREE.Group());
    return { g, liquid, surf, stream };
  }, [mode]);
  m.g.position.set(...at);
  const u = sm(0.15, Math.max(0.6, D * 0.85), t);
  const lvl = mode === "fill" ? 0.03 + 0.22 * u : mode === "drain" ? 0.25 - 0.22 * u : 0.18 + 0.003 * Math.sin(t * 2);
  m.liquid.scale.y = lvl; m.liquid.position.y = lvl / 2;
  m.surf.position.y = lvl + 0.001;
  m.surf.rotation.z = t * 0.6;
  const pouring = (mode === "fill" || mode === "drain") && u < 0.98;
  m.stream.visible = pouring;
  if (mode === "fill") { const top = 0.6; m.stream.scale.y = top - lvl; m.stream.position.set(0.0, lvl + (top - lvl) / 2, 0); m.stream.rotation.z = 0; }
  if (mode === "drain") { m.stream.scale.y = 0.18; m.stream.position.set(0.2, -0.05, 0); m.stream.rotation.z = 0.5; }
  return <primitive object={m.g} />;
};

const gearGeo = (r: number, teeth: number, th: number): THREE.ExtrudeGeometry => {
  const s = new THREE.Shape();
  const ro = r, ri = r * 0.86;
  for (let i = 0; i < teeth; i++) {
    const a0 = (i / teeth) * Math.PI * 2, da = (Math.PI * 2) / teeth;
    const pts = [[ri, a0], [ro, a0 + da * 0.18], [ro, a0 + da * 0.48], [ri, a0 + da * 0.66], [ri, a0 + da]] as [number, number][];
    pts.forEach(([rr, a], k) => { const x = Math.cos(a) * rr, y = Math.sin(a) * rr; if (i === 0 && k === 0) s.moveTo(x, y); else s.lineTo(x, y); });
  }
  const hole = new THREE.Path(); hole.absarc(0, 0, r * 0.18, 0, Math.PI * 2, true); s.holes.push(hole);
  for (let k = 0; k < 4; k++) {
    const h = new THREE.Path(); const a = (k / 4) * Math.PI * 2 + 0.4;
    h.absarc(Math.cos(a) * r * 0.52, Math.sin(a) * r * 0.52, r * 0.18, 0, Math.PI * 2, true); s.holes.push(h);
  }
  const g = new THREE.ExtrudeGeometry(s, { depth: th, bevelEnabled: true, bevelThickness: th * 0.12, bevelSize: th * 0.1, bevelSegments: 2, curveSegments: 12 });
  g.translate(0, 0, -th / 2);
  return g;
};
/** Three meshing gears on a back plate: turn (steady), start (spin up from rest), stop (spin down to rest). */
export const Gears: React.FC<ThingP> = ({ t, D, mode, at }) => {
  const m = useMemo(() => {
    const g = new THREE.Group();
    const plate = bx(0.7, 0.55, 0.02, std("#2f2a26", { roughness: 0.6, metalness: 0.4 }), 0, 0.02, -0.03);
    const specs: [number, number, number, number, THREE.Material][] = [[0.15, 24, -0.1, 0.3, brassM()], [0.095, 15, 0.145, 0.38, steelM()], [0.075, 12, 0.1, 0.17, brassM()]];
    const gears = specs.map(([r, n, x, y, mat]) => { const gm = new THREE.Mesh(gearGeo(r, n, 0.025), mat); gm.position.set(x, y, 0); return gm; });
    const pins = specs.map(([, , x, y]) => { const p = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.06, 16), steelM()); p.rotation.x = Math.PI / 2; p.position.set(x, y, 0); return p; });
    g.add(plate, ...gears, ...pins);
    return { g: shadow(g) as THREE.Group, gears, teeth: specs.map((x) => x[1]) };
  }, []);
  m.g.position.set(...at);
  const w = 1.4;
  const ang = mode === "start" ? w * (Math.max(0, t - 0.3) ** 2) / (2 * Math.max(0.5, D * 0.6)) * 1.0 : mode === "stop" ? w * (t - (t * t) / (2 * D)) : w * t;
  m.gears[0].rotation.z = ang;
  m.gears[1].rotation.z = -ang * (m.teeth[0] / m.teeth[1]) + Math.PI / m.teeth[1];
  m.gears[2].rotation.z = -ang * (m.teeth[0] / m.teeth[2]) + 0.2;
  return <primitive object={m.g} />;
};

const _paper: Record<string, THREE.Texture> = {};
const paperTex = (figure = ""): THREE.Texture => (_paper[figure] ??= canvasTex(768, 1152, (c) => {
    c.scale(1.5, 1.5);
    c.fillStyle = "#efe4cc"; c.fillRect(0, 0, 512, 768);
    const gr = c.createRadialGradient(256, 384, 150, 256, 384, 520); gr.addColorStop(0, "rgba(0,0,0,0)"); gr.addColorStop(1, "rgba(110,80,40,0.35)");
    c.fillStyle = gr; c.fillRect(0, 0, 512, 768);
    c.strokeStyle = "rgba(60,45,30,0.55)";
    const rows = figure ? [[60, 110], [560, 700]] : [[120, 700]];
    for (const [r0, r1] of rows) for (let y = r0; y < r1; y += 26) {   // lines of handwriting-like strokes (illegible on purpose: no invented text)
      let x = 60;
      c.lineWidth = 2.2; c.beginPath(); c.moveTo(x, y);
      while (x < 450 - 40 * h1(y, 3)) { x += 6; c.lineTo(x, y + 3 * Math.sin(x * 0.45 + y) * h1(x, y)); }
      c.stroke();
    }
    if (figure) {   // an ink drawing of the S-bend: two parallel lines, water in the bend, a basin on top
      const line = (off: number) => {
        c.beginPath();
        c.moveTo(150 + off, 150); c.lineTo(150 + off, 400);
        c.arc(212, 400, 62 - off, Math.PI, 0, true);
        c.lineTo(274 - off, 285);
        c.arc(336, 285, 62 + off, Math.PI, 0, false);
        c.lineTo(398 + off, 530); c.stroke();
      };
      c.fillStyle = "rgba(70,120,150,0.45)";
      c.beginPath(); c.moveTo(124, 262); c.lineTo(124, 400); c.arc(212, 400, 88, Math.PI, 0, true); c.lineTo(300, 262); c.lineTo(248, 262); c.lineTo(248, 400);
      c.arc(212, 400, 36, 0, Math.PI, false); c.lineTo(176, 262); c.closePath(); c.fill();
      c.strokeStyle = "#2a1d12"; c.lineWidth = 7; c.lineJoin = "round"; c.lineCap = "round";
      line(-26); line(26);
      c.lineWidth = 3;
      for (let i = 0; i < 9; i++) { c.beginPath(); c.moveTo(438, 300 + i * 22); c.lineTo(452, 300 + i * 22 - 12); c.stroke(); }
      c.beginPath(); c.moveTo(438, 285); c.lineTo(438, 530); c.stroke();
    }
}));
/** A document on the table: unroll (a scroll unrolls toward the camera), stamp (a seal presses down, leaves a mark). */
export const Document: React.FC<ThingP> = ({ t, D, mode, at, accent, text }) => {
  const fig = text === "strap" ? "strap" : "";
  const m = useMemo(() => {
    const g = new THREE.Group();
    if (fig) { const tr = trapLead(0.17); tr.position.set(0.115, 0.016, 0.16); tr.rotation.set(-Math.PI / 2, 0, -0.2); g.add(tr); }
    const W = 0.3, Hh = 0.42, seg = 60;
    const geo = new THREE.PlaneGeometry(W, Hh, 1, seg);
    const base = Float32Array.from((geo.getAttribute("position") as THREE.BufferAttribute).array as Float32Array);
    const sheet = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ map: paperTex(fig), roughness: 0.9, side: THREE.DoubleSide }));
    sheet.castShadow = true; sheet.receiveShadow = true;
    const stamp = new THREE.Group();
    const handle = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.024, 0.09, 24), std("#5a3a24", { roughness: 0.5 }));
    handle.position.y = 0.075;
    const knob = new THREE.Mesh(new THREE.SphereGeometry(0.026, 20, 12), std("#5a3a24", { roughness: 0.5 }));
    knob.position.y = 0.13;
    const foot = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.03, 32), brassM());
    foot.position.y = 0.015;
    stamp.add(handle, knob, foot);
    const mark = new THREE.Mesh(new THREE.RingGeometry(0.02, 0.037, 40), new THREE.MeshBasicMaterial({ color: accent, transparent: true, opacity: 0 }));
    mark.rotation.x = -Math.PI / 2;
    const wax = new THREE.Mesh(new THREE.CylinderGeometry(0.041, 0.044, 0.006, 40), new THREE.MeshPhysicalMaterial({ color: "#a5131a", roughness: 0.3, clearcoat: 0.8 }));
    const ringW = new THREE.Mesh(new THREE.TorusGeometry(0.027, 0.003, 10, 40), wax.material);
    ringW.rotation.x = Math.PI / 2; ringW.position.y = 0.004; wax.add(ringW);
    g.add(sheet, stamp, mark, wax);
    return { g: shadow(g) as THREE.Group, sheet, base, stamp, mark, wax, Hh };
  }, [accent, fig]);
  m.g.position.set(...at);
  // the sheet lies on the table (local plane y -> world -z); unroll: the far part is still rolled into a cylinder
  const pos = m.sheet.geometry.getAttribute("position") as THREE.BufferAttribute;
  const open = mode === "unroll" ? sm(0.2, Math.max(0.8, D * 0.7), t) : 1;
  const flatLen = m.Hh * (0.08 + 0.92 * open);
  const R = 0.022;
  for (let i = 0; i < pos.count; i++) {
    const x = m.base[i * 3], v = m.base[i * 3 + 1] + m.Hh / 2;      // v: 0 (near edge) .. Hh (far edge)
    let y = 0.002, z = -v;
    if (v > flatLen) { const a = (v - flatLen) / R; y = 0.002 + R - R * Math.cos(a); z = -flatLen - R * Math.sin(a); }
    pos.setXYZ(i, x, y, z + m.Hh / 2);
  }
  pos.needsUpdate = true;
  m.sheet.geometry.computeVertexNormals();
  m.sheet.rotation.set(0, 0, 0);
  const st = mode === "stamp";
  m.stamp.visible = st;
  const press = st ? Math.max(0, 1 - Math.abs((t - D * 0.45) / 0.25)) : 0;
  const hover = st ? 0.25 * (1 - sm(0, D * 0.4, t)) + 0.03 * (1 - sm(D * 0.4, D * 0.45, t)) + 0.08 * sm(D * 0.55, D * 0.8, t) : 0;
  const sx = fig ? -0.085 : 0.04, sz = fig ? 0.15 : 0.02;
  m.stamp.position.set(sx, Math.max(0.002, hover * (1 - press)), sz);
  m.mark.position.set(sx, 0.004, sz);
  m.wax.position.set(sx, 0.004, sz);
  m.wax.visible = !!fig && st && t > D * 0.43;                 // a patent gets a red wax seal
  (m.mark.material as THREE.MeshBasicMaterial).opacity = st && !fig ? 0.85 * sm(D * 0.42, D * 0.5, t) : 0;
  return <primitive object={m.g} />;
};

/** A seedling in a clay pot: grow (the stem rises and leaves unfold), still. */
export const Plant: React.FC<ThingP> = ({ t, D, mode, at }) => {
  const m = useMemo(() => {
    const g = new THREE.Group();
    const potProf = [[0, 0], [0.07, 0], [0.09, 0.13], [0.1, 0.13], [0.1, 0.145], [0.086, 0.145]].map(([x, y]) => new THREE.Vector2(x, y));
    const pot = new THREE.Mesh(new THREE.LatheGeometry(potProf, 40), std("#b4643e", { roughness: 0.85 }));
    const soil = new THREE.Mesh(new THREE.CircleGeometry(0.086, 32), std("#3a2a1c", { roughness: 1 }));
    soil.rotation.x = -Math.PI / 2; soil.position.y = 0.13;
    const curve = new THREE.CatmullRomCurve3([new THREE.Vector3(0, 0.13, 0), new THREE.Vector3(0.01, 0.2, 0), new THREE.Vector3(-0.012, 0.28, 0.01), new THREE.Vector3(0.005, 0.36, 0)]);
    const stem = new THREE.Mesh(new THREE.TubeGeometry(curve, 40, 0.0045, 8), std("#5a8a3a", { roughness: 0.6 }));
    const leafS = new THREE.Shape(); leafS.moveTo(0, 0); leafS.quadraticCurveTo(0.03, 0.02, 0.06, 0); leafS.quadraticCurveTo(0.03, -0.02, 0, 0);
    const leafG = new THREE.ShapeGeometry(leafS, 12);
    const leafM = new THREE.MeshPhysicalMaterial({ color: "#5f9a3e", roughness: 0.45, side: THREE.DoubleSide, sheen: 0.4, sheenColor: new THREE.Color("#c8f0a0") });
    const leaves = [0.45, 0.62, 0.8, 0.97].map((u, i) => {
      const lf = new THREE.Mesh(leafG, leafM);
      const p = curve.getPointAt(u);
      const holder = new THREE.Group(); holder.position.copy(p); holder.rotation.y = i * 2.4; holder.add(lf);
      holder.userData.u = u;
      return holder;
    });
    g.add(pot, soil, stem, ...leaves);
    return { g: shadow(g) as THREE.Group, stem, curve, leaves };
  }, []);
  m.g.position.set(...at);
  const grow = mode === "grow" ? sm(0.1, Math.max(0.8, D * 0.9), t) : 1;
  m.stem.geometry.setDrawRange(0, Math.floor((m.stem.geometry.index?.count ?? 0) * grow / 6) * 6);
  m.leaves.forEach((h) => {
    const u = h.userData.u as number;
    const k = sm(u - 0.05, u + 0.15, grow);
    h.scale.setScalar(Math.max(0.001, k));
    h.rotation.z = 0.6 * (1 - k) + 0.05 * Math.sin(t * 1.3 + u * 7);
  });
  return <primitive object={m.g} />;
};

/** A light bulb in a socket: on (filament warms up, the room lights), off (goes dark). */
export const Bulb: React.FC<ThingP> = ({ L, t, D, mode, at }) => {
  const m = useMemo(() => {
    const g = new THREE.Group();
    const base = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.06, 0.06, 32), std("#2a2a2c", { roughness: 0.4, metalness: 0.5 }));
    base.position.y = 0.03;
    g.add(base);
    const b = L.models.bulb ? prop(L, "bulb", 0.16, 0, 0.055, 0) : (() => {
      const s = new THREE.Mesh(new THREE.SphereGeometry(0.05, 32, 16), glassM()); s.position.y = 0.12; return s;
    })();
    g.add(b);
    const fil = new THREE.Mesh(new THREE.TorusGeometry(0.012, 0.0025, 8, 24, Math.PI), new THREE.MeshStandardMaterial({ color: "#000", emissive: "#ffb24a", emissiveIntensity: 0 }));
    fil.position.y = 0.15;
    const light = new THREE.PointLight("#ffc27a", 0, 3, 2);
    light.position.y = 0.15;
    g.add(fil, light);
    return { g: shadow(g, true, true) as THREE.Group, fil, light };
  }, [L]);
  m.g.position.set(...at);
  const on = mode === "off" ? 1 - sm(D * 0.3, D * 0.45, t) : sm(D * 0.25, D * 0.4, t);
  (m.fil.material as THREE.MeshStandardMaterial).emissiveIntensity = 14 * on;
  m.light.intensity = 3.5 * on;
  return <primitive object={m.g} />;
};

/** A beam balance with two pans: tip_left / tip_right (a weight lands and the beam tips), level. */
export const Balance: React.FC<ThingP> = ({ t, D, mode, at }) => {
  const m = useMemo(() => {
    const g = new THREE.Group();
    const b = brassM();
    const foot = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.1, 0.02, 32), std("#2b2420", { roughness: 0.5 }));
    foot.position.y = 0.01;
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.01, 0.34, 16), b); post.position.y = 0.18;
    const beam = new THREE.Group(); beam.position.y = 0.35;
    beam.add(bx(0.44, 0.012, 0.012, b, 0, -0.006, 0));
    const pans = [-1, 1].map((sx) => {
      const hang = new THREE.Group();
      const pan = new THREE.Mesh(new THREE.SphereGeometry(0.07, 32, 8, 0, Math.PI * 2, Math.PI * 0.62, Math.PI * 0.38), b);
      pan.position.y = -0.17 + 0.055;
      const strings = [0, 1, 2].map((k) => {
        const a = (k / 3) * Math.PI * 2;
        const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0, 0), new THREE.Vector3(Math.cos(a) * 0.055, -0.12, Math.sin(a) * 0.055)]),
          new THREE.LineBasicMaterial({ color: "#8a7a5a" }));
        return l;
      });
      hang.add(pan, ...strings);
      hang.position.x = sx * 0.21;
      beam.add(hang);
      return hang;
    });
    const wL = bx(0.05, 0.05, 0.05, std("#6a6e74", { metalness: 0.8, roughness: 0.35 }), 0, -0.165, 0);
    const wR = bx(0.05, 0.05, 0.05, std("#6a6e74", { metalness: 0.8, roughness: 0.35 }), 0, -0.165, 0);
    const wR2 = bx(0.045, 0.045, 0.045, std("#6a6e74", { metalness: 0.8, roughness: 0.35 }), 0, -0.165, 0);
    pans[0].add(wL); pans[1].add(wR, wR2);
    g.add(foot, post, beam);
    return { g: shadow(g) as THREE.Group, beam, pans, wL, wR, wR2 };
  }, []);
  m.g.position.set(...at);
  const land = sm(D * 0.25, D * 0.4, t);
  const tilt = mode === "tip_left" ? 0.22 : mode === "tip_right" ? -0.22 : 0;
  const tt = Math.max(0, t - D * 0.4);
  const settle = land * tilt * (1 + 0.15 * Math.exp(-3 * tt) * Math.cos(9 * tt));
  m.beam.rotation.z = settle;
  m.pans.forEach((p) => { p.rotation.z = -settle; });
  // tip_left: a weight lands in the left pan; tip_right: in the right pan; level: one weight sits in each pan
  m.wR2.visible = false;
  m.wL.visible = mode !== "tip_right";
  m.wR.visible = mode !== "tip_left";
  const drop = 0.35 * (1 - land);
  m.wL.position.y = -0.165 + (mode === "tip_left" ? drop : 0);
  m.wR.position.y = -0.165 + (mode === "tip_right" ? drop : 0);
  return <primitive object={m.g} />;
};

/** An hourglass: run (sand drains from the top bulb into a growing pile, a thin stream between). */
export const Hourglass: React.FC<ThingP> = ({ t, D, at }) => {
  const m = useMemo(() => {
    const g = new THREE.Group();
    const prof: THREE.Vector2[] = [];
    for (let i = 0; i <= 40; i++) { const y = i / 40; const r = 0.012 + 0.075 * Math.pow(Math.abs(Math.sin(y * Math.PI)), 0.8) * (Math.abs(y - 0.5) > 0.02 ? 1 : 0.15); prof.push(new THREE.Vector2(r, 0.03 + y * 0.3)); }
    const glass = new THREE.Mesh(new THREE.LatheGeometry(prof, 40), glassM());
    const wood = std("#6a4a32", { roughness: 0.55 });
    const capA = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 0.03, 40), wood); capA.position.y = 0.015;
    const capB = capA.clone(); capB.position.y = 0.345;
    const posts = [0, 1, 2].map((k) => { const a = (k / 3) * Math.PI * 2; const p = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.3, 12), wood); p.position.set(Math.cos(a) * 0.088, 0.18, Math.sin(a) * 0.088); return p; });
    const sandM = new THREE.MeshStandardMaterial({ color: "#d9b779", roughness: 0.95 });
    const top = new THREE.Mesh(new THREE.ConeGeometry(0.07, 0.1, 32, 1, false), sandM); top.rotation.x = Math.PI;
    const pile = new THREE.Mesh(new THREE.ConeGeometry(0.075, 0.07, 32), sandM);
    const stream = new THREE.Mesh(new THREE.CylinderGeometry(0.0025, 0.0025, 0.13, 8), sandM); stream.position.y = 0.11;
    g.add(capA, capB, ...posts, top, pile, stream, glass);
    return { g: shadow(g) as THREE.Group, top, pile, stream };
  }, []);
  m.g.position.set(...at);
  const u = 0.15 + 0.7 * sm(0, D, t);
  const k1 = Math.cbrt(1 - u), k2 = Math.cbrt(u);
  m.top.scale.set(k1, k1, k1); m.top.position.y = 0.19 + 0.05 * k1;
  m.pile.scale.set(Math.max(0.2, k2), k2, Math.max(0.2, k2)); m.pile.position.y = 0.045 + 0.035 * k2;
  m.stream.visible = u < 0.98;
  return <primitive object={m.g} />;
};

/** Stacks of coins: grow (coins drop onto one stack), compare (a small stack and a tall one rise), shrink. */
export const Stack: React.FC<ThingP> = ({ t, D, mode, at }) => {
  const N = 26;
  const m = useMemo(() => {
    const g = new THREE.Group();
    const cg = new THREE.CylinderGeometry(0.035, 0.035, 0.008, 40);
    const mat = new THREE.MeshStandardMaterial({ color: "#d8b25a", metalness: 1, roughness: 0.28 });
    const mk = () => Array.from({ length: N }, () => { const c = new THREE.Mesh(cg, mat); c.castShadow = c.receiveShadow = true; g.add(c); return c; });
    return { g, a: mk(), b: mk() };
  }, []);
  m.g.position.set(...at);
  const place = (arr: THREE.Mesh[], x: number, n: number, t0: number, t1: number, shrink: boolean) => {
    arr.forEach((c, i) => {
      const ti = t0 + ((t1 - t0) * i) / Math.max(1, n);
      const k = shrink ? 1 - sm(ti, ti + 0.12, t) : sm(ti, ti + 0.18, t);
      const visible = i < n && (shrink ? k > 0.01 : t >= ti - 0.25);
      c.visible = visible;
      const y = 0.004 + i * 0.0085;
      c.position.set(x + 0.002 * Math.sin(i * 2.3), shrink ? y + 0.25 * (1 - k) : y + 0.07 * (1 - k), 0.002 * Math.cos(i * 1.7));
      c.rotation.y = i * 0.7;
    });
  };
  if (mode === "compare") { place(m.a, -0.07, 6, 0.1, D * 0.35, false); place(m.b, 0.07, N, D * 0.3, D * 0.85, false); }
  else if (mode === "shrink") { place(m.a, 0, N, D * 0.15, D * 0.85, true); m.b.forEach((c) => { c.visible = false; }); }
  else { place(m.a, 0, N, 0.1, D * 0.85, false); m.b.forEach((c) => { c.visible = false; }); }
  return <primitive object={m.g} />;
};

/** A desk globe that spins (NASA Blue Marble texture from the Launch3D set, public domain). */
export const Globe: React.FC<ThingP> = ({ L, t, at }) => {
  const m = useMemo(() => {
    const g = new THREE.Group();
    const ball = new THREE.Mesh(new THREE.SphereGeometry(0.16, 64, 32), new THREE.MeshPhysicalMaterial({ color: "#ffffff",
      map: L.img["launch3d/earth_day.jpg"] ?? null, roughness: 0.5, clearcoat: 0.4 }));
    const tilt = new THREE.Group(); tilt.rotation.z = 0.41; tilt.position.y = 0.3; tilt.add(ball);
    const arc = new THREE.Mesh(new THREE.TorusGeometry(0.18, 0.006, 8, 64, Math.PI), brassM());
    arc.rotation.z = 0.41 + Math.PI / 2; arc.position.y = 0.3;
    const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.01, 0.014, 0.12, 16), brassM()); stem.position.y = 0.07;
    const foot = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.085, 0.02, 32), std("#3a2a20", { roughness: 0.4 })); foot.position.y = 0.01;
    g.add(tilt, arc, stem, foot);
    return { g: shadow(g) as THREE.Group, ball };
  }, [L]);
  m.g.position.set(...at);
  m.ball.rotation.y = t * 0.6;
  return <primitive object={m.g} />;
};

export const MORE_THINGS: Record<string, React.FC<ThingP>> = {
  vessel: Vessel, gears: Gears, document: Document, plant: Plant, bulb: Bulb, balance: Balance, hourglass: Hourglass, stack: Stack,
  globe: Globe,
};
// subject point (relative to the thing) + a comfortable camera distance/height for each generic object
export const MORE_CAM: Record<string, { off: [number, number, number]; dist: number; height: number }> = {
  vessel: { off: [0, 0.17, 0], dist: 0.9, height: 0.12 }, gears: { off: [0, 0.3, 0], dist: 0.95, height: 0.05 },
  document: { off: [0, 0.01, 0.01], dist: 0.62, height: 0.75 }, plant: { off: [0, 0.22, 0], dist: 0.8, height: 0.1 },
  bulb: { off: [0, 0.13, 0], dist: 0.6, height: 0.05 }, balance: { off: [0, 0.25, 0], dist: 0.95, height: 0.08 },
  hourglass: { off: [0, 0.18, 0], dist: 0.85, height: 0.08 }, stack: { off: [0, 0.12, 0], dist: 0.85, height: 0.12 },
  globe: { off: [0, 0.28, 0], dist: 0.95, height: 0.1 },
};
