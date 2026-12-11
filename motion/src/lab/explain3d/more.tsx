// explain3d/more.tsx: the generic half of the Explain3D library (2026-12-11, round 3).
//   sets    tabletop (product-shot table, blurred real room behind), bakery (historic bakery with a brick oven),
//           market (cobbled square with stalls), citywall (stone parapet at dusk), paris (1830s shop street at dusk),
//           cafe (modern cafe table by a window), oldstreet (rebuilt: PBR plaster/timber/tile facades, no game houses)
//   things  topic-free objects that ACT, so any script can be staged: vessel (fill / drain / still), gears (turn /
//           start / stop), document (unroll / stamp), plant (grow / still), bulb (on / off), balance (tip_left /
//           tip_right / level), hourglass (run), stack (grow / compare / shrink), globe (spin), food (croissant / rolls)
// Everything is procedural or a Poly Haven CC0 asset (lab/explain3d/assets.json); licences in lab/explain3d/LICENSES.md.
import React, { useMemo } from "react";
import * as THREE from "three";
import { useTex } from "../launch3d/util";
import { Lib, SetDef, ThingP, bx, canvasTex, h1, pbr, plane, prop, shadow, sm, std, tree, windowPane } from "./lib";

// ================================================================== historic architecture kit
const PLASTER_TINTS = ["#f2e6cf", "#e8d2a8", "#efd9c8", "#d9d4c6", "#ead9b0", "#e3c9a2"];
/** One historic town house: stone ground floor, plaster upper floors (some half-timbered), shuttered windows (a few
 *  lit), a door, a tiled pitched roof. Faces +z, base centred at the origin. */
export const house = (L: Lib, w: number, h: number, seed: number, o: { lit?: number; timber?: boolean; shop?: boolean; depth?: number } = {}): THREE.Group => {
  const g = new THREE.Group();
  const d = o.depth ?? 5;
  const tint = PLASTER_TINTS[seed % PLASTER_TINTS.length];
  const plaster = pbr(L, "plaster", w / 2.2, h / 2.2, { color: tint });
  const stone = pbr(L, "castle_wall", w / 2.5, 1.2);
  const timberM = pbr(L, "timber", 0.6, 2, { color: "#6a5040" });
  const ground = 2.6;
  g.add(bx(w, ground, d, stone, 0, 0, -d / 2));
  g.add(bx(w, h - ground, d, plaster, 0, ground, -d / 2));
  g.add(bx(w + 0.12, 0.14, 0.16, stone, 0, ground - 0.07, 0.02));          // string course
  if (o.timber) {
    const beams: [number, number, number, number][] = [];
    for (let i = 0; i <= 4; i++) beams.push([-w / 2 + 0.1 + (i * (w - 0.2)) / 4, ground + (h - ground) / 2, 0.16, h - ground]);
    for (const y of [ground + 0.08, ground + (h - ground) / 2, h - 0.1]) beams.push([0, y, w, 0.16]);
    for (const [x, y, bw, bh] of beams) g.add(bx(bw, bh, 0.06, timberM, x, y - bh / 2, 0.03));
  }
  // windows: dark glass with a frame, shutters, some lit warm from inside
  const floors = Math.max(1, Math.floor((h - ground - 0.4) / 2.2));
  const per = Math.max(1, Math.round(w / 1.9));
  const frameM = std("#3d3026", { roughness: 0.7 });
  const shutM = std(["#3f5a4a", "#5a3a2e", "#44566e", "#6b5a3a"][seed % 4], { roughness: 0.75 });
  for (let f = 0; f < floors; f++) for (let i = 0; i < per; i++) {
    const x = -w / 2 + (w / per) * (i + 0.5), y = ground + 0.55 + f * 2.2;
    const lit = h1(seed * 7 + f * 3 + i, 2) < (o.lit ?? 0.25);
    const glass = new THREE.MeshStandardMaterial({ color: "#1b2129", roughness: 0.15, metalness: 0.3, emissive: lit ? "#ffb35c" : "#000000",
      emissiveIntensity: lit ? 1.6 : 0 });
    const pane = new THREE.Mesh(new THREE.PlaneGeometry(0.8, 1.25), glass);
    pane.position.set(x, y + 0.62, 0.005);
    g.add(pane, bx(0.94, 0.08, 0.1, frameM, x, y - 0.04, 0.03), bx(0.94, 0.08, 0.1, frameM, x, y + 1.25, 0.03),
      bx(0.06, 1.3, 0.08, frameM, x - 0.44, y, 0.03), bx(0.06, 1.3, 0.08, frameM, x + 0.44, y, 0.03), bx(0.8, 0.04, 0.05, frameM, x, y + 0.6, 0.02));
    if (!lit) g.add(bx(0.42, 1.3, 0.04, shutM, x - 0.68, y, 0.05, 0.25), bx(0.42, 1.3, 0.04, shutM, x + 0.68, y, 0.05, -0.25));
  }
  // door (or a shop front with a big lit window)
  const doorM = pbr(L, "oak_planks", 0.6, 1.2, { color: "#7a5a40" });
  if (o.shop) {
    const sw = new THREE.MeshStandardMaterial({ color: "#2a2018", emissive: "#ffc27a", emissiveIntensity: 1.8, roughness: 0.2 });
    const win = new THREE.Mesh(new THREE.PlaneGeometry(w * 0.55, 1.6), sw);
    win.position.set(-w * 0.12, 1.25, 0.012);
    g.add(win, bx(w * 0.6, 0.12, 0.14, frameM, -w * 0.12, 0.35, 0.05), bx(w * 0.6, 0.12, 0.14, frameM, -w * 0.12, 2.05, 0.05));
    g.add(bx(1.0, 2.2, 0.08, doorM, w * 0.32, 0, 0.02));
  } else {
    g.add(bx(1.05, 2.15, 0.08, doorM, (h1(seed, 9) - 0.5) * (w - 1.4), 0, 0.02));
  }
  // roof: two tiled slopes + a ridge, gable end in plaster
  const roofM = pbr(L, "roof_tiles", w / 1.6, 2.2, { color: ["#b8806a", "#9a6a55", "#7a6a66"][seed % 3] });
  const pitch = 0.75, run = d / 2 + 0.35, rl = run / Math.cos(pitch);
  for (const sz of [1, -1]) {
    const r = new THREE.Mesh(new THREE.BoxGeometry(w + 0.5, 0.12, rl), roofM);
    r.position.set(0, h + (Math.tan(pitch) * run) / 2, -d / 2 + (sz * run) / 2);
    r.rotation.x = sz * pitch;
    r.castShadow = r.receiveShadow = true;
    g.add(r);
  }
  const gab = new THREE.Shape();
  gab.moveTo(-d / 2, 0); gab.lineTo(d / 2, 0); gab.lineTo(0, Math.tan(pitch) * d / 2); gab.closePath();
  const gg = new THREE.ExtrudeGeometry(gab, { depth: w - 0.02, bevelEnabled: false });
  const gm = new THREE.Mesh(gg, plaster);
  gm.rotation.y = Math.PI / 2;
  gm.position.set(-w / 2 + 0.01, h, -d / 2);
  g.add(gm);
  return shadow(g) as THREE.Group;
};
/** A row of houses along x (facing +z), with varied widths and heights. */
const row = (L: Lib, x0: number, x1: number, z: number, seed: number, o: { lit?: number; hmin?: number; hmax?: number; shopAt?: number } = {}): THREE.Group => {
  const g = new THREE.Group();
  let x = x0, i = 0;
  while (x < x1) {
    const w = 4 + 2.2 * h1(seed + i, 1);
    const hh = (o.hmin ?? 7) + ((o.hmax ?? 10) - (o.hmin ?? 7)) * h1(seed + i, 2);
    const shop = o.shopAt !== undefined && Math.abs(x + w / 2 - o.shopAt) < w / 2;
    const hs = house(L, w, hh, seed + i, { lit: o.lit, timber: h1(seed + i, 3) < 0.45, shop });
    hs.position.set(x + w / 2, 0, z);
    g.add(hs);
    x += w + 0.02;
    i++;
  }
  return g;
};
const ground = (L: Lib, k: string, size: number, rep: number) => plane(size, size, pbr(L, k, rep, rep), 0, 0, 0, -Math.PI / 2);
/** Market stall: counter, four posts, a striped linen awning. */
const stall = (L: Lib, seed: number): THREE.Group => {
  const g = new THREE.Group();
  const wood = pbr(L, "oak_planks", 1.5, 0.6, { color: "#8a6a4a" });
  g.add(bx(2.0, 0.9, 0.9, wood, 0, 0, 0));
  for (const [x, z] of [[-0.95, -0.4], [0.95, -0.4], [-0.95, 0.4], [0.95, 0.4]]) g.add(bx(0.07, 2.3, 0.07, wood, x, 0, z));
  const stripes = canvasTex(256, 64, (c) => {
    for (let i = 0; i < 8; i++) { c.fillStyle = i % 2 ? "#efe6d2" : ["#9a3b2e", "#2f5a6e", "#6b7a3a"][seed % 3]; c.fillRect(i * 32, 0, 32, 64); }
  });
  const aw = new THREE.Mesh(new THREE.PlaneGeometry(2.3, 1.3, 8, 4), new THREE.MeshStandardMaterial({ map: stripes, roughness: 0.9, side: THREE.DoubleSide }));
  const p = aw.geometry.getAttribute("position") as THREE.BufferAttribute;
  for (let i = 0; i < p.count; i++) p.setZ(i, -0.06 * Math.sin(((p.getX(i) + 1.15) / 2.3) * Math.PI * 4));
  aw.geometry.computeVertexNormals();
  aw.rotation.x = -Math.PI / 2 + 0.25;
  aw.position.set(0, 2.25, 0.05);
  g.add(aw);
  return shadow(g) as THREE.Group;
};
const goods = (L: Lib, x: number, y: number, z: number, n: number, seed: number, key = "croissant"): THREE.Group => {
  const g = new THREE.Group();
  for (let i = 0; i < n; i++) {
    const o = prop(L, key, key === "croissant" ? 0.16 : 0.12, x + (i % 4) * 0.2 - 0.3, y, z + Math.floor(i / 4) * 0.18 - 0.1, h1(i, seed) * 6, "x");
    g.add(o);
  }
  return g;
};
const oven = (): THREE.Group => {
  const g = new THREE.Group();
  const brick = std("#8a4a34", { roughness: 0.9 });
  const dome = new THREE.Mesh(new THREE.SphereGeometry(1.1, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2), brick);
  dome.scale.set(1, 0.8, 1);
  dome.position.y = 0.9;
  g.add(bx(2.4, 0.9, 2.2, brick, 0, 0, 0), dome);
  const mouth = new THREE.Mesh(new THREE.CircleGeometry(0.42, 24, 0, Math.PI),
    new THREE.MeshStandardMaterial({ color: "#000", emissive: "#ff7a2a", emissiveIntensity: 3.2 }));
  mouth.position.set(0, 0.92, 1.105);
  g.add(mouth);
  return shadow(g) as THREE.Group;
};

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
  oldstreet: (L) => {
    const g = new THREE.Group();
    g.add(ground(L, "cobble", 80, 40));
    g.add(row(L, -16, 16, -7.5, 3, { lit: 0.2 }));
    const side = row(L, -14, 6, 0, 11, { lit: 0.2, hmin: 6, hmax: 8 });
    side.rotation.y = Math.PI / 2; side.position.set(-8.5, 0, 0);
    g.add(side);
    g.add(prop(L, "barrel", 0.9, 3.2, 0, -4.6), prop(L, "barrel", 0.9, 3.9, 0, -4.9, 1), prop(L, "crate", 0.6, 2.4, 0, -4.7, 0.4));
    for (const x of [-4, 4]) g.add(prop(L, "lantern", 0.45, x, 2.9, -4.85));
    return { group: g, hdr: "courtyard", sky: true, bg: "#d8c8a8", fog: ["#d9cdb5", 12, 55], exposure: 0.95, env: 0.9,
      key: { dir: [0.6, 0.6, 0.4], int: 2.4, color: "#ffe2b8" }, warm: 1.4,
      slots: { work: { x: 3, z: -3.6, ry: Math.PI }, stand: [{ x: -0.6, z: -2.4, ry: 0.4 }, { x: 0.8, z: -2.0, ry: -0.3 }],
        path: [[[-7, -2.6], [7, -2.4]], [[7, -1.4], [-7, -1.6]], [[-7, -3.6], [7, -3.4]]], thing: [0, 0, -3] },
      subject: [0, 1.3, -2.6], cam: { dist: 6.0, height: 0.5, az: 6 } };
  },
  paris: (L) => {
    const g = new THREE.Group();
    g.add(ground(L, "cobble", 80, 40));
    g.add(bx(60, 0.14, 2.4, pbr(L, "castle_wall", 20, 1), 0, 0, -6.3));
    g.add(row(L, -18, 18, -7.5, 21, { lit: 0.45, hmin: 9, hmax: 12, shopAt: 0.5 }));
    // the bakery's awning + a lamp post glow
    const aw = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 1.2), new THREE.MeshStandardMaterial({ map: canvasTex(256, 64, (c) => {
      for (let i = 0; i < 8; i++) { c.fillStyle = i % 2 ? "#efe6d2" : "#7a2a2a"; c.fillRect(i * 32, 0, 32, 64); } }), roughness: 0.9, side: THREE.DoubleSide }));
    aw.rotation.x = -Math.PI / 2 + 0.45;
    aw.position.set(0, 2.75, -6.9);
    g.add(aw, goods(L, -0.3, 0.55, -7.35, 6, 3));
    for (const x of [-5, 5]) g.add(prop(L, "street_lamp", 4.0, x, 0.14, -5.4));
    return { group: g, hdr: "street", sky: true, bgIntensity: 0.25, bg: "#3a3f52", fog: ["#4a4c5e", 9, 45], exposure: 0.85, env: 0.45,
      key: { dir: [-0.5, 0.35, 0.6], int: 1.2, color: "#a9b8e0" }, warm: 1.25,
      practicals: [{ pos: [0, 1.6, -6.2], color: "#ffb766", int: 5, dist: 7 }, { pos: [-5, 3.8, -5.4], color: "#ffcf8a", int: 3, dist: 8 },
        { pos: [5, 3.8, -5.4], color: "#ffcf8a", int: 3, dist: 8 }],
      slots: { work: { x: 0, z: -5.8, ry: Math.PI }, stand: [{ x: 0.9, z: -4.6, ry: -0.5 }, { x: -1.2, z: -4.2, ry: 0.4 }],
        path: [[[-7, -4.4], [-0.2, -5.6]], [[7, -3.2], [-7, -3.4]], [[-7, -2.4], [7, -2.6]]], thing: [0, 0, -6.6] },
      subject: [0, 1.4, -5.8], cam: { dist: 5.6, height: 0.4, az: 10 } };
  },
  bakery: (L) => {
    const g = new THREE.Group();
    g.add(plane(16, 14, pbr(L, "oak_planks", 6, 5, { color: "#9a7a5a" }), 0, 0, 0, -Math.PI / 2));
    const wall = pbr(L, "plaster", 4, 1.6, { color: "#e8d6b6" });
    g.add(plane(16, 3.4, wall, 0, 1.7, -3.2), plane(14, 3.4, wall, -4.5, 1.7, 0, 0, Math.PI / 2), plane(14, 3.4, wall, 4.5, 1.7, 0, 0, -Math.PI / 2));
    const beamM = pbr(L, "timber", 4, 0.3, { color: "#5a4030" });
    for (let i = -3; i <= 3; i++) g.add(bx(0.18, 0.22, 7, beamM, i * 1.3, 3.2, -0.5));
    g.add(plane(16, 14, std("#3a2c22"), 0, 3.42, 0, Math.PI / 2));
    g.add(windowPane(1.2, 1.3, 2.6, 1.9, -3.18, 0, "#ffe9c4", 2.4));
    const ov = oven(); ov.position.set(-2.6, 0, -2.0); ov.rotation.y = 0.5; g.add(ov);
    // the work table with dough and crescent rolls, flour sacks, shelves of bread
    const tw = pbr(L, "oak_planks", 1.2, 0.6, { color: "#b08a62" });
    const table = new THREE.Group();
    table.add(bx(1.9, 0.08, 0.85, tw, 0, 0.82, 0));
    for (const [x, z] of [[-0.85, -0.35], [0.85, -0.35], [-0.85, 0.35], [0.85, 0.35]]) table.add(bx(0.08, 0.82, 0.08, tw, x, 0, z));
    table.position.set(0.2, 0, -1.35);
    g.add(shadow(table));
    g.add(goods(L, 0.5, 0.9, -1.4, 8, 5));
    const dough = new THREE.Mesh(new THREE.SphereGeometry(0.17, 24, 12), new THREE.MeshPhysicalMaterial({ color: "#efdcb8", roughness: 0.75, sheen: 0.6, sheenColor: new THREE.Color("#fff3dc") }));
    dough.scale.set(1.2, 0.35, 1); dough.position.set(-0.3, 0.92, -1.35);
    g.add(dough);
    g.add(prop(L, "oil_lamp", 0.36, 0.95, 0.86, -1.6), prop(L, "barrel", 0.9, 3.2, 0, -2.4), prop(L, "crate", 0.55, 3.6, 0, -1.4, 0.3));
    const shelf = bx(2.2, 0.05, 0.4, tw, 1.6, 1.6, -3.0);
    g.add(shelf, bx(2.2, 0.05, 0.4, tw, 1.6, 2.2, -3.0), goods(L, 1.3, 1.65, -3.0, 4, 2, "buns"), goods(L, 1.3, 2.25, -3.0, 4, 6, "buns"));
    return { group: g, hdr: "oldroom", bg: "#2a2018", exposure: 0.95, env: 0.5, key: { dir: [0.45, 0.6, -0.65], int: 2.0, color: "#ffdcae" }, warm: 1.45,
      practicals: [{ pos: [-2.2, 0.95, -1.0], color: "#ff8a3a", int: 4, dist: 5 }, { pos: [0.95, 1.2, -1.5], color: "#ffbf70", int: 1.6, dist: 3.5 }],
      slots: { work: { x: 0.2, z: -0.7, ry: Math.PI }, stand: [{ x: 1.4, z: -0.2, ry: -0.6 }, { x: -1.0, z: 0.2, ry: 0.5 }],
        path: [[[3.8, 1.5], [1.3, -0.4]], [[-3.5, 1], [3.5, 1]]], thing: [0.4, 0.86, -1.35] },
      subject: [0.2, 1.15, -1.1], cam: { dist: 3.4, height: 0.35, az: 16 }, dof: 1.2 };
  },
  market: (L) => {
    const g = new THREE.Group();
    g.add(ground(L, "cobble", 80, 40));
    g.add(row(L, -18, 18, -9, 41, { lit: 0.1, hmin: 7, hmax: 10 }));
    const xs = [-2.8, 0.2, 3.2];
    xs.forEach((x, i) => {
      const s = stall(L, i);
      s.position.set(x, 0, -3.4);
      g.add(s, goods(L, x, 0.92, -3.4, 8, i * 3, i === 1 ? "croissant" : i === 0 ? "buns" : "croissant"));
    });
    g.add(prop(L, "barrel", 0.9, -4.6, 0, -3.0), prop(L, "crate", 0.55, 4.9, 0, -3.3, 0.6), prop(L, "crate", 0.55, 5.0, 0.55, -3.3, 0.2));
    return { group: g, hdr: "courtyard", sky: true, bg: "#d8c8a8", fog: ["#dccfb6", 12, 55], exposure: 1.0, env: 0.95,
      key: { dir: [0.55, 0.7, 0.45], int: 2.5, color: "#ffe4bd" }, warm: 1.35,
      slots: { work: { x: 0.2, z: -2.6, ry: Math.PI }, stand: [{ x: 1.4, z: -1.8, ry: -0.6 }, { x: -1.2, z: -1.6, ry: 0.6 }],
        path: [[[-7, -1.4], [7, -1.6]], [[7, -0.6], [-7, -0.8]], [[-7, -2.2], [7, -2.0]]], thing: [0.2, 0.92, -3.4] },
      subject: [0.2, 1.2, -3.0], cam: { dist: 5.0, height: 0.4, az: 8 } };
  },
  citywall: (L) => {
    const g = new THREE.Group();
    const stone = pbr(L, "castle_wall", 10, 1.4);
    // walkway on top of the wall (y = 0 is the walk), battlements toward the field (-z), the city below (+z side far)
    g.add(bx(60, 0.3, 4, stone, 0, -0.3, 0));
    g.add(bx(60, 1.1, 0.6, stone, 0, 0, -2.2));
    for (let i = -30; i < 30; i++) g.add(bx(0.9, 0.7, 0.6, stone, i * 1.6, 1.1, -2.2));
    g.add(bx(60, 12, 3.6, stone, 0, -12.3, 0.2));
    const city = row(L, -40, 40, 26, 61, { lit: 0.5, hmin: 8, hmax: 12 });
    city.position.y = -12; city.rotation.y = Math.PI; city.position.z = 52;
    g.add(city);
    g.add(plane(400, 400, std("#3a4a2e", { roughness: 1 }), 0, -12, 0, -Math.PI / 2));
    for (let i = 0; i < 18; i++) { const t = tree(i, 1.6); t.position.set(-60 + i * 7, -12, -24 - 10 * h1(i, 3)); g.add(t); }
    g.add(prop(L, "lantern", 0.5, 1.6, 1.8, -2.2));
    return { group: g, hdr: "nature", sky: true, bgIntensity: 0.35, bg: "#6a6070", fog: ["#8a7a80", 14, 120], exposure: 0.85, env: 0.5,
      key: { dir: [-0.8, 0.22, -0.55], int: 2.6, color: "#ffb27a" }, warm: 1.6,
      practicals: [{ pos: [1.6, 2.4, -1.8], color: "#ffb766", int: 2.5, dist: 5 }],
      slots: { work: { x: 0, z: -1.4, ry: Math.PI }, stand: [{ x: 0.3, z: -1.2, ry: Math.PI * 0.85 }, { x: -1.0, z: -0.6, ry: 0.5 }],
        path: [[[-6, -0.6], [6, -0.6]], [[6, 0.4], [-6, 0.4]]], thing: [0, 0, -1] },
      subject: [0, 1.3, -1.0], cam: { dist: 5.2, height: 0.6, az: 25 } };
  },
  cafe: (L) => {
    const g = new THREE.Group();
    g.add(plane(14, 12, pbr(L, "floor_parquet", 5, 4), 0, 0, 0, -Math.PI / 2));
    const wall = pbr(L, "wall_beige", 4, 1.4, { color: "#efe4d4" });
    g.add(plane(14, 3.2, wall, 0, 1.6, -2.6), plane(12, 3.2, wall, -4, 1.6, 0, 0, Math.PI / 2));
    g.add(windowPane(3.2, 2.0, 0.6, 1.5, -2.58, 0, "#f6f1e6", 2.6));
    g.add(plane(14, 12, std("#f1ece4"), 0, 3.2, 0, Math.PI / 2));
    // round cafe table: pedestal + marble-ish top, plate with a croissant, cup and saucer
    const top = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.035, 48), new THREE.MeshPhysicalMaterial({ color: "#efece6", roughness: 0.25, clearcoat: 0.5 }));
    top.position.set(0, 0.74, -1.0);
    const ped = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.05, 0.72, 16), std("#2a2a2c", { metalness: 0.8, roughness: 0.35 }));
    ped.position.set(0, 0.36, -1.0);
    const foot = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.26, 0.03, 32), std("#2a2a2c", { metalness: 0.8, roughness: 0.35 }));
    foot.position.set(0, 0.015, -1.0);
    g.add(shadow(top), shadow(ped), shadow(foot));
    g.add(prop(L, "chair", 0.85, -0.05, 0, -1.6, 0), prop(L, "plant", 1.3, -3.2, 0, -2.0), prop(L, "plant2", 0.9, 3.0, 0, -2.2));
    g.add(prop(L, "tea_set", 0.3, 0.22, 0.757, -1.05, -0.6, "x"));
    return { group: g, hdr: "home", bg: "#e6ddcf", exposure: 1.0, env: 0.95, key: { dir: [0.2, 0.6, -0.8], int: 2.2, color: "#fff4e4" }, warm: 1.15,
      slots: { work: { x: 0, z: -0.45, ry: Math.PI }, stand: [{ x: 0.8, z: -0.4, ry: -0.6 }], path: [[[-3.5, 0.6], [3.5, 0.6]]],
        thing: [-0.08, 0.757, -0.95], sit: { x: -0.05, z: -1.55, ry: 0 } },
      subject: [0, 0.85, -1.0], cam: { dist: 1.6, height: 0.35, az: 10 }, dof: 0.7 };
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

let _paper: THREE.Texture | null = null;
const paperTex = (): THREE.Texture => {
  if (_paper) return _paper;
  _paper = canvasTex(512, 768, (c) => {
    c.fillStyle = "#efe4cc"; c.fillRect(0, 0, 512, 768);
    const gr = c.createRadialGradient(256, 384, 150, 256, 384, 520); gr.addColorStop(0, "rgba(0,0,0,0)"); gr.addColorStop(1, "rgba(110,80,40,0.35)");
    c.fillStyle = gr; c.fillRect(0, 0, 512, 768);
    c.strokeStyle = "rgba(60,45,30,0.55)";
    for (let y = 120; y < 700; y += 26) {   // lines of handwriting-like strokes (illegible on purpose: no invented text)
      let x = 60;
      c.lineWidth = 2.2; c.beginPath(); c.moveTo(x, y);
      while (x < 450 - 40 * h1(y, 3)) { x += 6; c.lineTo(x, y + 3 * Math.sin(x * 0.45 + y) * h1(x, y)); }
      c.stroke();
    }
  });
  return _paper;
};
/** A document on the table: unroll (a scroll unrolls toward the camera), stamp (a seal presses down, leaves a mark). */
export const Document: React.FC<ThingP> = ({ t, D, mode, at, accent }) => {
  const m = useMemo(() => {
    const g = new THREE.Group();
    const W = 0.3, Hh = 0.42, seg = 60;
    const geo = new THREE.PlaneGeometry(W, Hh, 1, seg);
    const base = Float32Array.from((geo.getAttribute("position") as THREE.BufferAttribute).array as Float32Array);
    const sheet = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ map: paperTex(), roughness: 0.9, side: THREE.DoubleSide }));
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
    g.add(sheet, stamp, mark);
    return { g: shadow(g) as THREE.Group, sheet, base, stamp, mark, Hh };
  }, [accent]);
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
  m.stamp.position.set(0.04, Math.max(0.002, hover * (1 - press)), 0.02);
  m.mark.position.set(0.04, 0.004, 0.02);
  (m.mark.material as THREE.MeshBasicMaterial).opacity = st ? 0.85 * sm(D * 0.42, D * 0.5, t) : 0;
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
      c.position.set(x + 0.002 * Math.sin(i * 2.3), shrink ? y + 0.25 * (1 - k) : y + 0.25 * (1 - k), 0.002 * Math.cos(i * 1.7));
      c.rotation.y = i * 0.7;
    });
  };
  if (mode === "compare") { place(m.a, -0.07, 6, 0.1, D * 0.35, false); place(m.b, 0.07, N, D * 0.3, D * 0.85, false); }
  else if (mode === "shrink") { place(m.a, 0, N, D * 0.15, D * 0.85, true); m.b.forEach((c) => { c.visible = false; }); }
  else { place(m.a, 0, N, 0.1, D * 0.85, false); m.b.forEach((c) => { c.visible = false; }); }
  return <primitive object={m.g} />;
};

/** A desk globe that spins (NASA Blue Marble texture from the Launch3D set, public domain). */
export const Globe: React.FC<ThingP> = ({ t, at }) => {
  const earth = useTex("launch3d/earth_day.jpg", true);
  const m = useMemo(() => {
    const g = new THREE.Group();
    const ball = new THREE.Mesh(new THREE.SphereGeometry(0.16, 64, 32), new THREE.MeshPhysicalMaterial({ color: "#ffffff", roughness: 0.45, clearcoat: 0.6 }));
    const tilt = new THREE.Group(); tilt.rotation.z = 0.41; tilt.position.y = 0.3; tilt.add(ball);
    const arc = new THREE.Mesh(new THREE.TorusGeometry(0.18, 0.006, 8, 64, Math.PI), brassM());
    arc.rotation.z = 0.41 + Math.PI / 2; arc.position.y = 0.3;
    const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.01, 0.014, 0.12, 16), brassM()); stem.position.y = 0.07;
    const foot = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.085, 0.02, 32), std("#3a2a20", { roughness: 0.4 })); foot.position.y = 0.01;
    g.add(tilt, arc, stem, foot);
    return { g: shadow(g) as THREE.Group, ball };
  }, []);
  const mat = m.ball.material as THREE.MeshPhysicalMaterial;
  if (earth && mat.map !== earth) { mat.map = earth; mat.needsUpdate = true; }
  m.g.position.set(...at);
  m.ball.rotation.y = t * 0.6;
  return <primitive object={m.g} />;
};

/** Food on a plate: croissant | rolls; the plate slides in and a little steam rises. */
export const Food: React.FC<ThingP> = ({ L, t, mode, at }) => {
  const m = useMemo(() => {
    const g = new THREE.Group();
    const plate = new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.1, 0.014, 48), new THREE.MeshPhysicalMaterial({ color: "#f6f4ef", roughness: 0.2, clearcoat: 0.8 }));
    plate.position.y = 0.007;
    g.add(plate);
    if (mode === "rolls") { g.add(prop(L, "buns", 0.1, -0.04, 0.014, 0, 0.3, "x"), prop(L, "buns", 0.1, 0.05, 0.014, 0.03, 1.2, "x")); }
    else g.add(prop(L, "croissant", 0.17, 0, 0.014, 0, 0.5, "x"));
    const steam = Array.from({ length: 5 }, (_, i) => {
      const s = new THREE.Mesh(new THREE.SphereGeometry(0.012, 10, 8), new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0, depthWrite: false }));
      s.userData.i = i; g.add(s); return s;
    });
    return { g: shadow(g) as THREE.Group, steam };
  }, [L, mode]);
  const slide = 1 - sm(0, 0.8, t);
  m.g.position.set(at[0] + 0.25 * slide, at[1], at[2]);
  m.steam.forEach((s) => {
    const ph = ((t * 0.35 + (s.userData.i as number) / 5) % 1);
    s.position.set(0.01 * Math.sin(ph * 6 + (s.userData.i as number)), 0.06 + ph * 0.18, 0);
    s.scale.setScalar(1 + ph * 2.5);
    (s.material as THREE.MeshBasicMaterial).opacity = 0.12 * Math.sin(ph * Math.PI);
  });
  return <primitive object={m.g} />;
};

export const MORE_THINGS: Record<string, React.FC<ThingP>> = {
  vessel: Vessel, gears: Gears, document: Document, plant: Plant, bulb: Bulb, balance: Balance, hourglass: Hourglass, stack: Stack,
  globe: Globe, food: Food,
};
// subject point (relative to the thing) + a comfortable camera distance/height for each generic object
export const MORE_CAM: Record<string, { off: [number, number, number]; dist: number; height: number }> = {
  vessel: { off: [0, 0.17, 0], dist: 0.9, height: 0.12 }, gears: { off: [0, 0.3, 0], dist: 0.95, height: 0.05 },
  document: { off: [0, 0.02, 0], dist: 0.75, height: 0.45 }, plant: { off: [0, 0.22, 0], dist: 0.8, height: 0.1 },
  bulb: { off: [0, 0.13, 0], dist: 0.6, height: 0.05 }, balance: { off: [0, 0.25, 0], dist: 0.95, height: 0.08 },
  hourglass: { off: [0, 0.18, 0], dist: 0.85, height: 0.08 }, stack: { off: [0, 0.1, 0], dist: 0.7, height: 0.12 },
  globe: { off: [0, 0.28, 0], dist: 0.95, height: 0.1 }, food: { off: [0, 0.05, 0], dist: 0.6, height: 0.3 },
};
