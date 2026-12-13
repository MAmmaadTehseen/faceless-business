// explain3d/lib.tsx: the core of the Explain3D library (3D sprint 1; cast removed in round 4: no human characters in 3D).
//   assets   Poly Haven CC0 HDRIs/PBR textures/glTF props (motion/public/explain3d) + NASA public-domain images
//   helpers  materials, boxes, props, canvas textures; every pose is a pure function of scene time
//   sets     workshop, comb, studio here; meadow in nature.tsx, cutaway bath in machine.tsx, tabletop in more.tsx
//   models   the honeybee (makeBee / flapBee), trees
// Licences: lab/explain3d/LICENSES.md.
import React, { useEffect, useState } from "react";
import { cancelRender, continueRender, delayRender, staticFile } from "remotion";
import * as THREE from "three";
import { GLTF, GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { HDRLoader } from "three/examples/jsm/loaders/HDRLoader.js";
import { fit } from "../people3d/stage";
import { V3 } from "./look";

// ================================================================== assets
export type Lib = {
  models: Record<string, GLTF>;
  tex: Record<string, { map: THREE.Texture; normal?: THREE.Texture; rough?: THREE.Texture }>;
  hdr: Record<string, THREE.Texture>;
  img: Record<string, THREE.Texture>;   // plain sRGB images from motion/public (e.g. NASA Blue Marble)
};
export type Needs = { models: string[]; tex: string[]; hdr: string[]; img?: string[] };

export const useLib = (needs: Needs): Lib | null => {
  const [handle] = useState(() => delayRender("explain3d assets", { timeoutInMilliseconds: 240000 }));
  const [lib, setLib] = useState<Lib | null>(null);
  const key = JSON.stringify(needs);
  useEffect(() => {
    const gl = new GLTFLoader();
    const tl = new THREE.TextureLoader();
    const hl = new HDRLoader();
    (async () => {
      const idx: Record<string, string> = needs.models.length ? await (await fetch(staticFile("explain3d/models.json"))).json() : {};
      const models: Lib["models"] = {};
      const tex: Lib["tex"] = {};
      const hdr: Lib["hdr"] = {};
      const img: Lib["img"] = {};
      const T = async (f: string, srgb: boolean) => {
        const t = await tl.loadAsync(staticFile(`explain3d/${f}`));
        t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
        t.wrapS = t.wrapT = THREE.RepeatWrapping;
        t.anisotropy = 8;
        return t;
      };
      await Promise.all([
        ...needs.models.filter((k) => idx[k]).map(async (k) => { models[k] = await gl.loadAsync(staticFile(`explain3d/${idx[k]}`)); }),
        ...needs.tex.map(async (k) => {
          const [map, normal, rough] = await Promise.all([T(`${k}_diff.jpg`, true), T(`${k}_nor.jpg`, false).catch(() => undefined),
            T(`${k}_rough.jpg`, false).catch(() => undefined)]);
          tex[k] = { map, normal, rough };
        }),
        ...needs.hdr.map(async (k) => {
          const h = await hl.loadAsync(staticFile(`explain3d/${k}.hdr`));
          h.mapping = THREE.EquirectangularReflectionMapping;
          hdr[k] = h;
        }),
        ...(needs.img ?? []).map(async (f) => {
          const raw = f.startsWith("raw:");                       // raw: the space shaders linearise by themselves
          const t = await tl.loadAsync(staticFile(raw ? f.slice(4) : f));
          t.colorSpace = raw ? THREE.NoColorSpace : THREE.SRGBColorSpace;
          t.wrapS = THREE.RepeatWrapping;
          t.anisotropy = 4;
          img[f] = t;
        }),
      ]);
      setLib({ models, tex, hdr, img });
    })().catch((e) => cancelRender(e));
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (lib) continueRender(handle);
  }, [lib, handle]);
  return lib;
};

// ================================================================== materials + helpers
export const std = (color: string, o: Partial<THREE.MeshStandardMaterialParameters> = {}) =>
  new THREE.MeshStandardMaterial({ color, roughness: 0.75, metalness: 0, ...o });
export const pbr = (L: Lib, k: string, rx: number, ry: number, o: Partial<THREE.MeshStandardMaterialParameters> = {}) => {
  const t = L.tex[k];
  if (!t) return std("#9a8f82", o);
  const r = (x: THREE.Texture | undefined) => {
    if (!x) return undefined;
    const c = x.clone();
    c.repeat.set(rx, ry);
    c.needsUpdate = true;
    return c;
  };
  return new THREE.MeshStandardMaterial({ map: r(t.map), normalMap: r(t.normal), roughnessMap: r(t.rough), roughness: 1,
    normalScale: new THREE.Vector2(0.8, 0.8), ...o });
};
export const shadow = (o: THREE.Object3D, cast = true, receive = true) => {
  o.traverse((m) => {
    const x = m as THREE.Mesh;
    if (x.isMesh) { x.castShadow = cast && !(x.material as THREE.Material).transparent; x.receiveShadow = receive; }
  });
  return o;
};
export const bx = (w: number, h: number, d: number, m: THREE.Material, x = 0, y = 0, z = 0, ry = 0): THREE.Mesh => {
  const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m);
  b.position.set(x, y + h / 2, z);
  b.rotation.y = ry;
  b.castShadow = b.receiveShadow = true;
  return b;
};
export const plane = (w: number, h: number, m: THREE.Material, x: number, y: number, z: number, rx = 0, ry = 0): THREE.Mesh => {
  const p = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m);
  p.position.set(x, y, z);
  p.rotation.set(rx, ry, 0);
  p.receiveShadow = true;
  return p;
};
/** A Poly Haven model scaled to `size` (height, or width with by="x"), feet on y=0, centred. */
export const prop = (L: Lib, k: string, size: number, x: number, y: number, z: number, ry = 0, by: "x" | "y" = "y"): THREE.Object3D => {
  const g = L.models[k];
  if (!g) return new THREE.Group();
  const o = fit(g, size, by);
  // fit() clamps roughness for low-poly models; Poly Haven props carry real PBR maps, keep them
  o.traverse((m) => {
    const x2 = m as THREE.Mesh;
    if (x2.isMesh) {
      const src = (g.scene.getObjectByName(x2.name) as THREE.Mesh | undefined)?.material;
      if (src && !Array.isArray(src)) x2.material = src;
    }
  });
  o.position.set(x, y, z);
  o.rotation.y = ry;
  return o;
};
export const sat = (x: number) => Math.min(1, Math.max(0, x));
export const sm = (a: number, b: number, x: number) => { const t = sat((x - a) / (b - a)); return t * t * (3 - 2 * t); };
export const h1 = (i: number, s = 0) => { const x = Math.sin(i * 127.1 + s * 311.7 + 0.5) * 43758.5453; return x - Math.floor(x); };

/** Canvas texture helper (deterministic drawings: book pages, screens, comb wax). */
export const canvasTex = (w: number, h: number, draw: (c: CanvasRenderingContext2D) => void): THREE.CanvasTexture => {
  const cv = document.createElement("canvas");
  cv.width = w; cv.height = h;
  const c = cv.getContext("2d") as CanvasRenderingContext2D;
  draw(c);
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
};

export type Slots = {
  work: { x: number; z: number; ry: number };          // at the bench/desk/fixture, facing it
  stand: { x: number; z: number; ry: number }[];       // presenter marks (facing camera-ish)
  path: [number, number][][];                          // walking lanes across the set
  thing: V3;                                           // where the set's acting object sits
  sit?: { x: number; z: number; ry: number };
};
// ================================================================== sets
export type SetDef = {
  group: THREE.Group; hdr: string; sky?: boolean; bg: string; fog?: [string, number, number]; exposure: number; env: number;
  key: { dir: V3; int: number; color: string }; slots: Slots; subject: V3; cam: { dist: number; height: number; az: number };
  practicals?: { pos: V3; color: string; int: number; dist: number }[]; warm?: number; dof?: number;
  bgBlur?: number; bgIntensity?: number;   // visible HDRI background: blur (0..1) and brightness
  tone?: "agx" | "neutral"; sat?: number; con?: number; blur?: number; ao?: boolean;   // grade + depth of field strength
};

export const room = (L: Lib, floor: string, wall: string, w = 9, d = 7, h = 3.0, wallTint = "#ffffff"): THREE.Group => {
  const g = new THREE.Group();
  g.add(plane(w * 2, d * 2, pbr(L, floor, w / 1.6, d / 1.6), 0, 0, 0, -Math.PI / 2));
  const wm = pbr(L, wall, w / 2.5, h / 2.5, { color: wallTint });
  g.add(plane(w * 2, h, wm, 0, h / 2, -d / 2), plane(d * 2, h, wm, -w / 2, h / 2, 0, 0, Math.PI / 2), plane(d * 2, h, wm, w / 2, h / 2, 0, 0, -Math.PI / 2));
  // skirting board + ceiling so reflections stay indoors
  const sk = std("#e9e4da", { roughness: 0.5 });
  g.add(bx(w * 2, 0.1, 0.03, sk, 0, 0, -d / 2 + 0.015));
  const ceil = plane(w * 2, d * 2, std("#f1ede6", { roughness: 0.9 }), 0, h, 0, Math.PI / 2);
  g.add(ceil);
  return g;
};
/** A bright window: emissive pane with frame and mullions (reads as daylight, blooms softly). */
export const windowPane = (w: number, h: number, x: number, y: number, z: number, ry = 0, color = "#e9f2ff", glow = 2.2): THREE.Group => {
  const g = new THREE.Group();
  const pane = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshStandardMaterial({ color: "#000", emissive: color, emissiveIntensity: glow }));
  g.add(pane);
  const fr = std("#f4f1ea", { roughness: 0.5 });
  g.add(bx(w + 0.12, 0.08, 0.08, fr, 0, -h / 2 - 0.04, 0.02), bx(w + 0.12, 0.08, 0.08, fr, 0, h / 2 - 0.04, 0.02),
    bx(0.06, h, 0.06, fr, 0, -h / 2, 0.02), bx(w, 0.05, 0.05, fr, 0, -0.02, 0.02));
  g.position.set(x, y, z);
  g.rotation.y = ry;
  return g;
};

let _leaves: THREE.Texture | null = null;
const leafTex = (): THREE.Texture => {
  if (_leaves) return _leaves;
  _leaves = canvasTex(512, 512, (c) => {
    c.clearRect(0, 0, 512, 512);
    const cols = ["#2f5a24", "#3c6b2a", "#4f7d33", "#5d8a3a", "#27491d", "#6e9a45"];
    for (let i = 0; i < 1400; i++) {
      const x = 256 + (h1(i, 1) - 0.5) * 470 * Math.sqrt(h1(i, 5)), y = 256 + (h1(i, 2) - 0.5) * 470 * Math.sqrt(h1(i, 6));
      if (Math.hypot(x - 256, y - 256) > 235) continue;
      c.fillStyle = cols[i % cols.length];
      c.save(); c.translate(x, y); c.rotate(h1(i, 3) * Math.PI * 2);
      c.beginPath(); c.ellipse(0, 0, 9 + 5 * h1(i, 4), 4 + 2 * h1(i, 7), 0, 0, Math.PI * 2); c.fill(); c.restore();
    }
  });
  return _leaves;
};
/** A broadleaf tree: tapered trunk + limbs and a canopy of crossed alpha-tested leaf cards (reads as foliage, not
 *  as the green blobs of a game). */
export const tree = (seed: number, s = 1): THREE.Group => {
  const g = new THREE.Group();
  const bark = std("#4a3b2c", { roughness: 0.95 });
  const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.07 * s, 0.15 * s, 1.9 * s, 9), bark);
  trunk.position.y = 0.95 * s;
  g.add(trunk);
  for (let i = 0; i < 4; i++) {
    const a = h1(seed, i + 40) * Math.PI * 2;
    const limb = new THREE.Mesh(new THREE.CylinderGeometry(0.025 * s, 0.05 * s, 0.9 * s, 6), bark);
    limb.position.set(Math.cos(a) * 0.25 * s, 1.95 * s, Math.sin(a) * 0.25 * s);
    limb.rotation.set(Math.sin(a) * 0.7, 0, -Math.cos(a) * 0.7);
    g.add(limb);
  }
  const lm = new THREE.MeshStandardMaterial({ map: leafTex(), alphaTest: 0.5, side: THREE.DoubleSide, roughness: 0.8,
    color: ["#ffffff", "#e8f0d8", "#f4f8e8"][seed % 3] });
  for (let i = 0; i < 46; i++) {
    const p = new THREE.Mesh(new THREE.PlaneGeometry(1.0 * s, 1.0 * s), lm);
    const u = h1(seed * 13 + i, 1) * Math.PI * 2, v = Math.acos(2 * h1(seed * 13 + i, 2) - 1), r = Math.cbrt(h1(seed * 13 + i, 3)) * 0.95 * s;
    p.position.set(Math.sin(v) * Math.cos(u) * r * 1.2, 2.45 * s + Math.cos(v) * r * 0.8, Math.sin(v) * Math.sin(u) * r * 1.2);
    p.rotation.set(h1(i, seed + 4) * Math.PI, h1(i, seed + 5) * Math.PI, h1(i, seed + 6) * Math.PI);
    p.castShadow = true;
    g.add(p);
  }
  return shadow(g) as THREE.Group;
};

export const SETS: Record<string, (L: Lib) => SetDef> = {
  workshop: (L) => {
    const g = room(L, "floor_oldwood", "wall_beige", 8, 6, 3, "#d9c7aa");
    g.add(windowPane(1.4, 1.4, 1.4, 1.7, -2.98, 0, "#ffe7c2", 2.2));
    g.add(prop(L, "table", 1.6, 0, 0, -1.6, 0, "x"), prop(L, "crate", 0.5, 2.0, 0, -2.4), prop(L, "bookshelf", 1.8, -2.9, 0, -2.4, 0),
      prop(L, "jug", 0.25, -0.5, 0.78, -1.6), prop(L, "lantern", 0.35, 0.55, 0.78, -1.75), prop(L, "bowl", 0.22, 0.1, 0.78, -1.45, 0, "x"));
    return { group: g, hdr: "oldroom", bg: "#2a2018", exposure: 0.95, env: 0.55, key: { dir: [0.35, 0.6, -0.7], int: 2.2, color: "#ffd9a8" },
      practicals: [{ pos: [0.55, 1.2, -1.7], color: "#ffb766", int: 3, dist: 5 }],
      slots: { work: { x: 0, z: -2.2, ry: 0 }, stand: [{ x: 0.8, z: -0.4, ry: -0.4 }], path: [[[-3, 0.5], [3, 0.5]]], thing: [0, 0.8, -1.6] },
      subject: [0, 1.1, -1.9], cam: { dist: 3.4, height: 0.3, az: 14 }, warm: 1.4 };
  },
  comb: () => {
    const g = new THREE.Group();
    // a vertical comb of real hexagonal wax cells (thin walls with depth), open cells with glossy honey or dark
    // bottoms, pale domed caps on the honey store; warm hive light from above, falling off into the dark
    const R = 0.035, WALL = 0.0042, DEPTH = 0.07;
    const hex = (r: number) => { const s = new THREE.Shape(); for (let i = 0; i < 6; i++) { const a = (i / 6) * Math.PI * 2; const x = Math.cos(a) * r, y = Math.sin(a) * r; if (i) s.lineTo(x, y); else s.moveTo(x, y); } s.closePath(); return s; };
    const ring = hex(R + WALL / 2);
    ring.holes.push(hex(R - WALL / 2) as unknown as THREE.Path);
    const cellG = new THREE.ExtrudeGeometry(ring, { depth: DEPTH, bevelEnabled: true, bevelThickness: 0.0015, bevelSize: 0.0012, bevelSegments: 2, curveSegments: 1 });
    cellG.translate(0, 0, -DEPTH);
    const wax = new THREE.MeshPhysicalMaterial({ color: "#d9a64e", roughness: 0.36, sheen: 0.6, sheenColor: new THREE.Color("#ffd98a"), sheenRoughness: 0.5,
      clearcoat: 0.25, clearcoatRoughness: 0.4 });
    const capM = new THREE.MeshPhysicalMaterial({ color: "#ecd08a", roughness: 0.62, sheen: 0.5, sheenColor: new THREE.Color("#fff0c0") });
    const honeyM = new THREE.MeshPhysicalMaterial({ color: "#a4600f", roughness: 0.04, clearcoat: 1, clearcoatRoughness: 0.02, emissive: "#3a1a02",
      emissiveIntensity: 0.25 });
    const bottomM = new THREE.MeshStandardMaterial({ color: "#4a2a0e", roughness: 0.7 });
    const N = 34 * 30;
    const rims = new THREE.InstancedMesh(cellG, wax, N);
    const capG = new THREE.SphereGeometry(R * 0.98, 6, 4, 0, Math.PI * 2, 0, Math.PI / 2);
    capG.rotateX(Math.PI / 2); capG.scale(1, 1, 0.22);
    const caps = new THREE.InstancedMesh(capG, capM, N);
    const honGeo = new THREE.CircleGeometry(R * 0.96, 6);
    const honey = new THREE.InstancedMesh(honGeo, honeyM, N);
    const bottoms = new THREE.InstancedMesh(honGeo, bottomM, N);
    const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), one = new THREE.Vector3(1, 1, 1);
    let n = 0, nc = 0, nh = 0, nb = 0;
    for (let i = -17; i < 17; i++) for (let j = -15; j < 15; j++) {
      const x = i * R * 1.5 * 1.04, y = 1.0 + (j + (i & 1 ? 0.5 : 0)) * R * Math.sqrt(3) * 1.04;
      // the comb bulges gently (real combs are not flat): z follows a slow surface
      const z = 0.012 * Math.sin(x * 3.1 + 0.6) * Math.cos((y - 1) * 2.3);
      m4.compose(new THREE.Vector3(x, y, z), q, one); rims.setMatrixAt(n++, m4);
      const k = h1(i * 31 + j, 9);
      const store = y > 1.25 || (Math.abs(x) > 0.5 && k < 0.6);    // honey arch at the top and edges
      if (store && k < 0.72) { m4.compose(new THREE.Vector3(x, y, z - 0.004), q, one); caps.setMatrixAt(nc++, m4); }
      else if (k < 0.45) { m4.compose(new THREE.Vector3(x, y, z - DEPTH * (0.35 + 0.3 * h1(i, j))), q, one); honey.setMatrixAt(nh++, m4); }
      else { m4.compose(new THREE.Vector3(x, y, z - DEPTH * 0.95), q, one); bottoms.setMatrixAt(nb++, m4); }
    }
    rims.count = n; caps.count = nc; honey.count = nh; bottoms.count = nb;
    rims.castShadow = true;
    const back = new THREE.Mesh(new THREE.PlaneGeometry(4, 4), std("#2a1606", { roughness: 0.9 }));
    back.position.set(0, 1, -DEPTH - 0.01);
    g.add(back, rims, caps, honey, bottoms);
    g.traverse((o) => { o.receiveShadow = true; });
    return { group: g, hdr: "home", bg: "#120902", fog: ["#120902", 1.2, 3.6], exposure: 1.05, env: 0.35, warm: 1.5,
      key: { dir: [0.25, 0.9, 0.7], int: 2.6, color: "#ffd59a" },
      practicals: [{ pos: [-0.5, 1.6, 0.6], color: "#ffb25a", int: 1.4, dist: 3 }, { pos: [0.6, 0.6, 0.5], color: "#ff9a40", int: 0.6, dist: 2 }],
      slots: { work: { x: 0, z: 0, ry: 0 }, stand: [{ x: 0, z: 0, ry: 0 }], path: [[[0, 0], [0, 0]]], thing: [0, 1.0, 0.0] },
      subject: [0, 1.0, 0.03], cam: { dist: 1.1, height: 0.0, az: 0 }, dof: 0.5 };
  },
  studio: () => {
    // a soft dark cyclorama for cut-away diagrams of mechanisms (pipes, tanks)
    const g = new THREE.Group();
    const cyc = new THREE.Mesh(new THREE.CylinderGeometry(9, 9, 12, 48, 1, true, Math.PI * 0.75, Math.PI * 1.5), std("#273041", { roughness: 0.95, side: THREE.BackSide }));
    cyc.position.y = 6;
    g.add(cyc, plane(30, 30, std("#2c3546", { roughness: 0.85 }), 0, 0, 0, -Math.PI / 2));
    return { group: g, hdr: "lab", bg: "#1e2532", fog: ["#1e2532", 6, 16], exposure: 1.0, env: 0.7, key: { dir: [0.4, 0.8, 0.6], int: 2.0, color: "#f4f6ff" },
      practicals: [{ pos: [-1.5, 2, 1.5], color: "#9cc8ff", int: 2, dist: 6 }],
      slots: { work: { x: 0, z: 0, ry: 0 }, stand: [{ x: 1.4, z: 0.6, ry: -0.5 }], path: [[[-3, 1], [3, 1]]], thing: [0, 0, 0] },
      subject: [0, 0.75, 0], cam: { dist: 3.2, height: 0.25, az: 0 } };
  },
};

// ================================================================== things
export type ThingP = { L: Lib; t: number; D: number; mode: string; at: V3; accent: string; vt: number; reveal: number; text: string };


// ---------------- honeybee (macro-real: shell-fur thorax and abdomen, segmented banded abdomen, glossy compound eyes,
// elbowed antennae, six jointed legs, veined iridescent wings that fold over the back at rest and blur in flight)
let _furTex: THREE.Texture | null = null;
const furTex = (): THREE.Texture => {
  if (_furTex) return _furTex;
  _furTex = canvasTex(256, 256, (c) => {
    const im = c.createImageData(256, 256);
    for (let i = 0; i < 256 * 256; i++) { const v = Math.floor(h1(i, 77) * 255); im.data[i * 4] = im.data[i * 4 + 1] = im.data[i * 4 + 2] = v; im.data[i * 4 + 3] = 255; }
    c.putImageData(im, 0, 0);
  });
  _furTex.magFilter = THREE.NearestFilter;
  _furTex.minFilter = THREE.NearestFilter;
  _furTex.wrapS = _furTex.wrapT = THREE.RepeatWrapping;
  return _furTex;
};
/** Shell fur: n copies of the geometry pushed out along the normals; each shell keeps fewer texels (alpha test), so
 *  the strands taper. Root shells are darker (self-shadowing). */
const furCache = new Map<string, THREE.Material[]>();
const fur = (geo: THREE.BufferGeometry, n: number, len: number, color: string, rep: number, key: string): THREE.Mesh[] => {
  let mats = furCache.get(key);
  if (!mats) {
    mats = Array.from({ length: n }, (_, i) => {
      const k = (i + 1) / n;
      const t = furTex().clone();
      t.repeat.set(rep, rep);
      t.needsUpdate = true;
      const col = new THREE.Color(color).multiplyScalar(0.55 + 0.5 * k);
      return new THREE.MeshStandardMaterial({ color: col, alphaMap: t, alphaTest: 0.35 + 0.6 * k, roughness: 0.9, side: THREE.DoubleSide });
    });
    furCache.set(key, mats);
  }
  const pos = geo.getAttribute("position") as THREE.BufferAttribute;
  const nor = geo.getAttribute("normal") as THREE.BufferAttribute;
  return mats.map((m, i) => {
    const g = geo.clone();
    const p = g.getAttribute("position") as THREE.BufferAttribute;
    const off = len * ((i + 1) / n);
    for (let v = 0; v < pos.count; v++) p.setXYZ(v, pos.getX(v) + nor.getX(v) * off, pos.getY(v) + nor.getY(v) * off, pos.getZ(v) + nor.getZ(v) * off);
    p.needsUpdate = true;
    const mesh = new THREE.Mesh(g, m);
    mesh.castShadow = false;
    return mesh;
  });
};
let _bands: THREE.Texture | null = null;
const bands = (): THREE.Texture => {
  if (_bands) return _bands;
  // abdomen bands along the lathe's v (0 = tip, 1 = waist): amber tergites with dark rear edges, soft transitions
  _bands = canvasTex(32, 512, (c) => {
    const g = c.createLinearGradient(0, 512, 0, 0);
    const seg = [[0, "#1a120b"], [0.16, "#1a120b"], [0.2, "#2a1b0e"], [0.27, "#b5791f"], [0.33, "#c98a2a"], [0.36, "#1d140c"],
      [0.45, "#1d140c"], [0.5, "#b5791f"], [0.56, "#d39634"], [0.6, "#1d140c"], [0.68, "#241709"], [0.73, "#c4862a"], [0.83, "#d9a043"],
      [0.88, "#3a2610"], [1, "#2a1c0e"]] as [number, string][];
    for (const [o, col] of seg) g.addColorStop(o, col);
    c.fillStyle = g; c.fillRect(0, 0, 32, 512);
  });
  _bands.wrapS = THREE.RepeatWrapping;
  return _bands;
};
let _vein: THREE.Texture | null = null;
const veinTex = (): THREE.Texture => {
  if (_vein) return _vein;
  _vein = canvasTex(256, 512, (c) => {
    c.clearRect(0, 0, 256, 512);
    c.fillStyle = "rgba(235,240,245,0.20)"; c.fillRect(0, 0, 256, 512);
    c.strokeStyle = "rgba(60,40,25,0.95)"; c.lineCap = "round";
    const L = (pts: [number, number][], w: number) => { c.lineWidth = w; c.beginPath(); c.moveTo(pts[0][0], pts[0][1]); for (const p of pts.slice(1)) c.lineTo(p[0], p[1]); c.stroke(); };
    L([[128, 0], [70, 200], [60, 380], [90, 500]], 7);          // costa (leading edge)
    L([[128, 0], [140, 220], [150, 360]], 4);
    L([[128, 0], [190, 180], [200, 330]], 3);
    L([[70, 200], [140, 220], [190, 180]], 3);
    L([[60, 300], [150, 300], [205, 280]], 2.5);
    L([[150, 360], [200, 330], [215, 420]], 2.5);
    L([[90, 420], [150, 360]], 2);
  });
  return _vein;
};
const wingShape = (len: number, wid: number): THREE.ShapeGeometry => {
  const s = new THREE.Shape();
  s.moveTo(0, 0);
  s.bezierCurveTo(wid * 0.9, -len * 0.1, wid * 1.1, -len * 0.7, wid * 0.35, -len);
  s.bezierCurveTo(-wid * 0.2, -len * 1.02, -wid * 0.35, -len * 0.5, 0, 0);
  const g = new THREE.ShapeGeometry(s, 16);
  // uv from the bounding box so the vein texture spans the wing
  const p = g.getAttribute("position") as THREE.BufferAttribute;
  const uv = new Float32Array(p.count * 2);
  for (let i = 0; i < p.count; i++) { uv[i * 2] = 0.5 + p.getX(i) / (wid * 2.4); uv[i * 2 + 1] = 1 + p.getY(i) / len; }
  g.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
  return g;
};
const beeMats = () => ({
  chitin: new THREE.MeshPhysicalMaterial({ color: "#16100b", roughness: 0.42, clearcoat: 0.6, clearcoatRoughness: 0.35 }),
  eye: new THREE.MeshPhysicalMaterial({ color: "#2a1c14", roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.15, sheen: 0.6, sheenColor: new THREE.Color("#6a4a30") }),
  thorax: new THREE.MeshStandardMaterial({ color: "#3a2814", roughness: 0.8 }),
  abd: new THREE.MeshPhysicalMaterial({ color: "#ffffff", map: bands(), roughness: 0.38, clearcoat: 0.5, clearcoatRoughness: 0.3 }),
  leg: new THREE.MeshStandardMaterial({ color: "#21160d", roughness: 0.55 }),
  wing: new THREE.MeshPhysicalMaterial({ color: "#ffffff", map: veinTex(), transparent: true, roughness: 0.12, side: THREE.DoubleSide, depthWrite: false,
    iridescence: 1, iridescenceIOR: 1.35, iridescenceThicknessRange: [250, 600], metalness: 0.0 }),
  blur: new THREE.MeshBasicMaterial({ color: "#e8eef2", transparent: true, opacity: 0.16, side: THREE.DoubleSide, depthWrite: false }),
});
let _bm: ReturnType<typeof beeMats> | null = null;
const seg = (a: THREE.Vector3, b: THREE.Vector3, r0: number, r1: number, m: THREE.Material): THREE.Mesh => {
  const d = b.clone().sub(a);
  const c = new THREE.Mesh(new THREE.CylinderGeometry(r1, r0, d.length(), 6), m);
  c.position.copy(a).addScaledVector(d, 0.5);
  c.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize());
  return c;
};
/** A worker honeybee, head toward +y, back toward +z, about 0.13 units long at s = 1. */
export const makeBee = (s = 1): THREE.Group => {
  if (!_bm) _bm = beeMats();
  const M = _bm;
  const g = new THREE.Group();
  // head + compound eyes + mandibles
  const hd = new THREE.Mesh(new THREE.SphereGeometry(0.017, 20, 14), M.chitin);
  hd.scale.set(1.15, 0.95, 0.8); hd.position.set(0, 0.043, -0.002);
  const eyeG = new THREE.SphereGeometry(0.0105, 18, 12);
  const eL = new THREE.Mesh(eyeG, M.eye); eL.scale.set(0.55, 1.15, 0.9); eL.position.set(-0.0145, 0.045, 0.002);
  const eR = eL.clone(); eR.position.x = 0.0145;
  // antennae: scape up-forward, then the flagellum bends out (the elbow)
  const ants: THREE.Mesh[] = [];
  for (const sx of [-1, 1]) {
    const a0 = new THREE.Vector3(sx * 0.005, 0.055, 0.004), a1 = new THREE.Vector3(sx * 0.009, 0.068, 0.012), a2 = new THREE.Vector3(sx * 0.024, 0.092, 0.01);
    ants.push(seg(a0, a1, 0.0016, 0.0014, M.leg), seg(a1, a2, 0.0013, 0.0011, M.leg));
  }
  // thorax + fur
  const thG = new THREE.SphereGeometry(0.021, 22, 16);
  const th = new THREE.Mesh(thG, M.thorax); th.scale.set(1.05, 1.1, 0.98); th.position.y = 0.017;
  const thFur = fur(thG, 7, 0.0075, "#c99a52", 2, "thorax");
  thFur.forEach((f) => { f.scale.copy(th.scale); f.position.copy(th.position); });
  // abdomen: lathe with segment ridges, banded, short sparse fur
  const prof: THREE.Vector2[] = [];
  const LEN = 0.062;
  for (let i = 0; i <= 40; i++) {
    const v = i / 40;                                   // 0 = tip, 1 = waist
    const e = Math.sin(Math.PI * Math.pow(v, 0.85));    // ellipse-ish, fuller toward the front
    const ridge = 1 - 0.07 * Math.pow(Math.abs(Math.sin(v * Math.PI * 5)), 3);
    prof.push(new THREE.Vector2(Math.max(0.0008, 0.0215 * e * ridge), -LEN + v * LEN));
  }
  const abG = new THREE.LatheGeometry(prof, 28);
  const ab = new THREE.Mesh(abG, M.abd); ab.scale.set(1, 1, 0.86); ab.position.y = 0.0;
  const abFur = fur(abG, 4, 0.0035, "#b88a4a", 3, "abd");
  abFur.forEach((f) => { f.scale.copy(ab.scale); f.position.copy(ab.position); });
  const sting = seg(new THREE.Vector3(0, -LEN + 0.002, 0), new THREE.Vector3(0, -LEN - 0.005, 0), 0.0012, 0.0002, M.leg);
  // legs: three pairs from the underside of the thorax, femur / tibia / tarsus, splayed onto the surface below (-z)
  const legs = new THREE.Group(); legs.name = "LEGS";
  const LEG: [number, number, number][] = [[0.026, 0.02, 0.5], [0.016, 0.03, 0.05], [0.006, 0.038, -0.55]];   // y root, reach, angle
  for (const [yr, reach, ang] of LEG) for (const sx of [-1, 1]) {
    const r0 = new THREE.Vector3(sx * 0.009, yr, -0.012);
    const k1 = new THREE.Vector3(sx * (0.009 + reach * 0.7), yr + Math.sin(ang) * reach * 0.5, -0.004);
    const k2 = new THREE.Vector3(sx * (0.012 + reach * 1.1), yr + Math.sin(ang) * reach * 1.0, -0.024);
    const k3 = new THREE.Vector3(sx * (0.012 + reach * 1.25), yr + Math.sin(ang) * reach * 1.25, -0.028);
    legs.add(seg(r0, k1, 0.0022, 0.0018, M.leg), seg(k1, k2, 0.0018, 0.0014, M.leg), seg(k2, k3, 0.0011, 0.0008, M.leg));
  }
  // wings: fore + hind per side on hinges (WL / WR); rest = folded back over the abdomen
  const fw = wingShape(0.07, 0.016), hw = wingShape(0.045, 0.012);
  const mkW = (sx: number, name: string) => {
    const hinge = new THREE.Group(); hinge.name = name; hinge.position.set(sx * 0.008, 0.024, 0.016);
    const f = new THREE.Mesh(fw, M.wing); f.scale.x = sx;
    const h = new THREE.Mesh(hw, M.wing); h.scale.x = sx; h.position.set(sx * 0.002, -0.006, -0.001);
    const blur = new THREE.Mesh(new THREE.CircleGeometry(0.068, 24, Math.PI * 0.05, Math.PI * 0.9), M.blur);
    blur.name = "BLUR"; blur.rotation.z = sx > 0 ? -Math.PI / 2 : Math.PI / 2; blur.visible = false;
    hinge.add(f, h);
    const bh = new THREE.Group(); bh.add(blur); bh.position.copy(hinge.position); bh.name = name + "B";
    return [hinge, bh];
  };
  const [WL, WLB] = mkW(-1, "WL"), [WR, WRB] = mkW(1, "WR");
  g.add(hd, eL, eR, ...ants, th, ...thFur, ab, ...abFur, sting, legs, WL, WR, WLB, WRB);
  g.scale.setScalar(s);
  g.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh) { m.castShadow = !(m.material as THREE.Material).transparent; m.receiveShadow = false; } });
  return g;
};
/** k = 0: wings folded at rest; small k: the buzz of a waggling dancer (wings slightly lifted, trembling);
 *  k ~ 1: flight (motion-blurred stroke disc + a ghost wing at a pseudo-random phase, never a strobing flap). */
export const flapBee = (b: THREE.Object3D, t: number, k = 1) => {
  const L = b.getObjectByName("WL"), R = b.getObjectByName("WR");
  const LB = b.getObjectByName("WLB"), RB = b.getObjectByName("WRB");
  const fly = k > 0.6;
  const ph = h1(Math.floor(t * 30), 5);
  for (const [w, sx] of [[L, -1], [R, 1]] as [THREE.Object3D | undefined, number][]) {
    if (!w) continue;
    if (fly) {
      w.rotation.set(0.15, sx * (-0.8 + 1.15 * ph), sx * (1.3 + 0.2 * ph));
    } else {
      const tremble = k * 0.25 * Math.sin(t * 2 * Math.PI * 13);
      w.rotation.set(-0.12 - k * 0.3, sx * (0.06 + tremble * 0.3), sx * (0.12 + k * 0.4 + tremble * 0.2));
    }
  }
  for (const B of [LB, RB]) {
    if (!B) continue;
    const bl = B.getObjectByName("BLUR");
    if (bl) bl.visible = fly;
  }
};

