// toon3d/dress.tsx: real modelled objects for the 3D cartoon sets (owner 2026-12-13: "the objects are not very good,
// work on them in detail, see the 3d work"). Poly Haven CC0 glTF models and textures (lab/toon/assets3d.json, fetched
// on the runner into motion/public/toon3d) are drawn in the SAME cel style as the cast: their own texture through the
// 3-step toon ramp, plus an ink outline pushed out along the normals. Missing files (a local render without the fetch)
// fall back to the primitive sets, so nothing breaks.
import React, { useEffect, useMemo, useState } from "react";
import { continueRender, delayRender, staticFile } from "remotion";
import * as THREE from "three";
import { GLTF, GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { gradient } from "./kit";

export type Dress = { models: Record<string, GLTF>; tex: Record<string, THREE.Texture> };
const EMPTY: Dress = { models: {}, tex: {} };
let LOAD: Promise<Dress> | null = null;

const load = (): Promise<Dress> => {
  if (LOAD) return LOAD;
  LOAD = (async () => {
    let idx: Record<string, string>;
    try {
      const r = await fetch(staticFile("toon3d/models.json"));
      if (!r.ok) return EMPTY;
      idx = await r.json();
    } catch {
      return EMPTY;
    }
    const gl = new GLTFLoader();
    const tl = new THREE.TextureLoader();
    const models: Dress["models"] = {};
    const tex: Dress["tex"] = {};
    await Promise.all([
      ...Object.entries(idx).map(async ([k, f]) => {
        try { models[k] = await gl.loadAsync(staticFile(`toon3d/${f}`)); } catch { /* one missing model: that slot falls back */ }
      }),
      ...["floor_wood", "wall_beige", "grass", "brick", "wood_fence"].map(async (k) => {
        try {
          const t = await tl.loadAsync(staticFile(`toon3d/${k}_diff.jpg`));
          t.colorSpace = THREE.SRGBColorSpace;
          t.wrapS = t.wrapT = THREE.RepeatWrapping;
          t.anisotropy = 8;
          tex[k] = t;
        } catch { /* fall back to a flat colour */ }
      }),
    ]);
    return { models, tex };
  })();
  return LOAD;
};

/** The dressing library; holds the render until it is loaded (or known to be absent). */
export const useDress = (): Dress | null => {
  const [handle] = useState(() => delayRender("toon3d dressing", { timeoutInMilliseconds: 240000 }));
  const [lib, setLib] = useState<Dress | null>(null);
  useEffect(() => {
    load().then(setLib).catch(() => setLib(EMPTY));
  }, []);
  useEffect(() => {
    if (lib) continueRender(handle);
  }, [lib, handle]);
  return lib;
};

const TOONS = new Map<THREE.Material, THREE.Material>();
const toonOf = (m: THREE.Material, tint?: string): THREE.Material => {
  const key = m;
  const hit = tint ? undefined : TOONS.get(key);
  if (hit) return hit;
  const src = m as THREE.MeshStandardMaterial;
  const t = new THREE.MeshToonMaterial({
    color: tint ? new THREE.Color(tint) : src.color?.clone() ?? new THREE.Color("#ffffff"),
    map: tint ? null : src.map ?? null,
    gradientMap: gradient(),
    transparent: src.transparent,
    alphaTest: src.alphaTest || (src.transparent ? 0.4 : 0),
    side: src.side,
  });
  // the textures are photographic: lift them a little so they sit with the bright cartoon palette
  if (t.map) t.color.multiplyScalar(1.12);
  if (!tint) TOONS.set(key, t);
  return t;
};

const OUTLINES = new Map<string, THREE.Material>();
/** ink outline: back faces pushed out along the normals by `w` world units (works on any mesh, unlike a scaled hull) */
const outlineMat = (ink: string, w: number): THREE.Material => {
  const k = `${ink}|${w.toFixed(5)}`;
  let m = OUTLINES.get(k);
  if (m) return m;
  const mm = new THREE.MeshBasicMaterial({ color: ink, side: THREE.BackSide });
  mm.onBeforeCompile = (sh) => {
    sh.uniforms.olw = { value: w };
    sh.vertexShader = "uniform float olw;\n" + sh.vertexShader.replace("#include <begin_vertex>",
      "#include <begin_vertex>\n transformed += normalize(objectNormal) * olw;");
  };
  mm.customProgramCacheKey = () => `ol${w.toFixed(5)}`;
  OUTLINES.set(k, mm);
  m = mm;
  return m;
};

/**
 * A model scaled so its height is `h` world units (or its width, with by="x"), standing on its base at the origin and
 * centred in x/z. `ol` = outline width in world units (0 = none, for far background), `tint` = repaint every part.
 */
export const toonModel = (g: GLTF, h: number, opts: { by?: "x" | "y" | "z"; ol?: number; ink?: string; tint?: string } = {}): THREE.Group => {
  const root = g.scene.clone(true);
  root.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(root);
  const sz = box.getSize(new THREE.Vector3());
  const by = opts.by ?? "y";
  const s = h / Math.max(1e-6, by === "y" ? sz.y : by === "x" ? sz.x : sz.z);
  const ol = opts.ol ?? 0.02;
  const meshes: THREE.Mesh[] = [];
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (m.isMesh) meshes.push(m);
  });
  for (const m of meshes) {
    m.material = Array.isArray(m.material) ? m.material.map((x) => toonOf(x, opts.tint)) : toonOf(m.material, opts.tint);
    m.castShadow = true;
    m.receiveShadow = true;
    if (ol > 0 && m.geometry.attributes.normal) {
      // the mesh's own world scale (node scale x model scale) turns the world-unit width into a local one
      const ws = new THREE.Vector3();
      m.getWorldScale(ws);
      const local = ol / (s * Math.max(1e-6, (ws.x + ws.y + ws.z) / 3));
      const hull = new THREE.Mesh(m.geometry, outlineMat(opts.ink ?? "#1A1414", local));
      hull.castShadow = false;
      m.add(hull);
    }
  }
  root.scale.multiplyScalar(s);
  root.position.set(-((box.min.x + box.max.x) / 2) * s, -box.min.y * s, -((box.min.z + box.max.z) / 2) * s);
  const out = new THREE.Group();
  out.add(root);
  return out;
};

/** One dressed model in a set. Renders nothing when the model is not available (the caller draws its fallback). */
export const M: React.FC<{
  lib: Dress | null; k: string; h: number; p: [number, number, number]; ry?: number; by?: "x" | "y" | "z"; ol?: number;
  ink?: string; tint?: string; fallback?: React.ReactNode;
}> = ({ lib, k, h, p, ry = 0, by, ol, ink, tint, fallback }) => {
  const g = lib?.models[k];
  const obj = useMemo(() => (g ? toonModel(g, h, { by, ol, ink, tint }) : null), [g, h, by, ol, ink, tint]);
  if (!obj) return <>{fallback ?? null}</>;
  return <primitive object={obj} position={p} rotation={[0, ry, 0]} />;
};

/** A cel-shaded material with a tiled photo texture (floor boards, wallpaper, grass), or a flat colour without it. */
export const useTexMat = (lib: Dress | null, k: string, repeat: [number, number], color: string, lift = 1.0): THREE.Material => {
  const t = lib?.tex[k];
  return useMemo(() => {
    if (!t) return new THREE.MeshToonMaterial({ color, gradientMap: gradient() });
    const tt = t.clone();
    tt.needsUpdate = true;
    tt.repeat.set(repeat[0], repeat[1]);
    const m = new THREE.MeshToonMaterial({ color: new THREE.Color(color).multiplyScalar(lift), map: tt, gradientMap: gradient() });
    return m;
  }, [t, repeat[0], repeat[1], color, lift]); // eslint-disable-line react-hooks/exhaustive-deps
};
