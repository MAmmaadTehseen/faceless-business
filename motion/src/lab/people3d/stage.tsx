// people3d/stage.tsx: the reusable "cast and set" layer for real-motion 3D Shorts (2026-12-11).
// - useAssets: loads every GLB/texture once (delayRender), from motion/public/people3d (fetched + checksummed by
//   lab/people3d/fetch_assets.py).
// - makeActor/poseActor: a rigged CC0 character whose AnimationMixer time is set from the Remotion frame every
//   render (no clock, no deltas), so every frame is a pure function of (frame, props) and renders are deterministic.
// - small procedural props (kipferl crescent, chef hat, sky dome, cup) and helpers to place/fit static models.
import { useEffect, useState } from "react";
import { cancelRender, continueRender, delayRender, staticFile } from "remotion";
import * as THREE from "three";
import { GLTF, GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { clone as skClone } from "three/examples/jsm/utils/SkeletonUtils.js";
import { toCreasedNormals } from "three/examples/jsm/utils/BufferGeometryUtils.js";

// Explain3D (2026-12-11): soften the faceted low-poly look. Each source geometry gets creased normals once (edges
// sharper than ~50 degrees stay crisp, the rest shade smooth); cached so clones share it.
const _smooth = new WeakMap<THREE.BufferGeometry, THREE.BufferGeometry>();
export const smoothGeo = (g: THREE.BufferGeometry): THREE.BufferGeometry => {
  let s = _smooth.get(g);
  if (!s) {
    try { s = toCreasedNormals(g, 0.87); } catch { s = g; }
    _smooth.set(g, s);
  }
  return s;
};

export const GLBS = {
  baker: "char_casual_woman.glb", dress: "char_dress_woman.glb", worker: "char_worker.glb", king: "char_king.glb",
  man: "char_man.glb", croissant: "croissant.glb", stand: "market_stand.glb", house: "fantasy_house.glb", inn: "inn.glb",
  barrel: "barrel.glb", crate: "crate.glb", table: "table_round.glb", chair: "chair.glb", pin: "rolling_pin.glb",
  loaf: "loaf_round.glb", roll: "bread_roll.glb", lantern: "lantern_hanging.glb", lamp: "lantern_standing.glb",
} as const;
export const TEXS = {
  wood: "wood_table_001_diff_1k.jpg", planks: "wooden_planks_diff_1k.jpg", cobble: "cobblestone_floor_001_diff_1k.jpg",
  castle: "castle_brick_07_diff_1k.jpg", plaster: "rough_plasterbrick_05_diff_1k.jpg", brick: "brick_wall_001_diffuse_1k.jpg",
} as const;
export type Assets = { glb: Record<keyof typeof GLBS, GLTF>; tex: Record<keyof typeof TEXS, THREE.Texture> };

export const useAssets = (): Assets | null => {
  const [handle] = useState(() => delayRender("people3d assets", { timeoutInMilliseconds: 180000 }));
  const [a, setA] = useState<Assets | null>(null);
  useEffect(() => {
    const gl = new GLTFLoader();
    const tl = new THREE.TextureLoader();
    (async () => {
      const glb = {} as Assets["glb"];
      const tex = {} as Assets["tex"];
      await Promise.all([
        ...Object.entries(GLBS).map(async ([k, f]) => { glb[k as keyof typeof GLBS] = await gl.loadAsync(staticFile(`people3d/${f}`)); }),
        ...Object.entries(TEXS).map(async ([k, f]) => {
          const t = await tl.loadAsync(staticFile(`people3d/${f}`));
          t.colorSpace = THREE.SRGBColorSpace;
          t.wrapS = t.wrapT = THREE.RepeatWrapping;
          t.anisotropy = 4;
          tex[k as keyof typeof TEXS] = t;
        }),
      ]);
      setA({ glb, tex });
      continueRender(handle);
    })().catch((e) => cancelRender(e));
  }, [handle]);
  return a;
};

/** A texture copy with its own repeat (shared image, own UV transform). */
export const rep = (t: THREE.Texture, x: number, y: number): THREE.Texture => {
  const c = t.clone();
  c.repeat.set(x, y);
  c.needsUpdate = true;
  return c;
};

export const mat = (color: string, o: Partial<THREE.MeshStandardMaterialParameters> = {}) =>
  new THREE.MeshStandardMaterial({ color, roughness: 0.8, metalness: 0, ...o });

const shadowed = (o: THREE.Object3D, cast = true, receive = true): void => {
  o.traverse((m) => {
    const mesh = m as THREE.Mesh;
    if (mesh.isMesh) {
      mesh.castShadow = cast;
      mesh.receiveShadow = receive;
    }
  });
};

/** Clone a static model, scale it so its height (or width when `by` = "x") is `size`, feet on y=0, centred on xz. */
export const fit = (g: GLTF, size: number, by: "y" | "x" = "y", tint?: Record<string, string>): THREE.Group => {
  const root = g.scene.clone(true);
  root.traverse((m) => {
    const mesh = m as THREE.Mesh;
    if (mesh.isMesh) {
      const arr = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      const out = arr.map((x) => {
        const c = (x as THREE.MeshStandardMaterial).clone();
        c.metalness = Math.min(c.metalness ?? 0, 0.1);
        c.roughness = Math.max(c.roughness ?? 1, 0.65);
        if (tint && tint[c.name]) c.color.set(tint[c.name]);
        return c;
      });
      mesh.material = Array.isArray(mesh.material) ? out : out[0];
    }
  });
  root.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(root);
  const sz = box.getSize(new THREE.Vector3());
  const s = size / (by === "y" ? sz.y : sz.x);
  root.scale.multiplyScalar(s);
  root.position.set(-((box.min.x + box.max.x) / 2) * s, -box.min.y * s, -((box.min.z + box.max.z) / 2) * s);
  const g2 = new THREE.Group();
  g2.add(root);
  shadowed(g2);
  return g2;
};

export const place = (o: THREE.Object3D, x: number, y: number, z: number, ry = 0): THREE.Object3D => {
  o.position.set(x, y, z);
  o.rotation.y = ry;
  return o;
};

// ------------------------------------------------------------------ actors
export type Actor = {
  group: THREE.Group; root: THREE.Object3D; mixer: THREE.AnimationMixer;
  actions: Record<string, THREE.AnimationAction>; durations: Record<string, number>;
};
/** One animation segment: from scene time `at`, play `clip` (looped or held at its end), `speed`, start `offset` s. */
export type Seg = { clip: string; at: number; loop?: boolean; speed?: number; offset?: number };
/** Blocking: position and facing (radians, 0 = facing +z / camera) at scene time t; linear in between. */
export type Mark = { t: number; x: number; z: number; ry: number; y?: number };

export const makeActor = (g: GLTF, height: number, colors: Record<string, string> = {}): Actor => {
  const root = skClone(g.scene);
  root.traverse((m) => {
    const mesh = m as THREE.SkinnedMesh;
    if (mesh.isMesh) {
      mesh.frustumCulled = false;            // skinned bounds come from the bind pose; never cull a moving actor
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      if (!Array.isArray(mesh.material)) mesh.geometry = smoothGeo(mesh.geometry);
      const arr = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      const out = arr.map((x) => {
        const c = (x as THREE.MeshStandardMaterial).clone();
        c.metalness = 0;
        c.flatShading = false;
        // skin a little satin, cloth matte: reads as material, not plastic
        c.roughness = /skin/i.test(c.name) ? 0.55 : Math.max(c.roughness ?? 1, 0.78);
        if (colors[c.name]) c.color.set(colors[c.name]);
        return c;
      });
      mesh.material = Array.isArray(mesh.material) ? out : out[0];
    }
  });
  root.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(root);
  const s = height / (box.max.y - box.min.y);
  root.scale.multiplyScalar(s);
  root.position.y = -box.min.y * s;
  const group = new THREE.Group();
  group.add(root);
  const mixer = new THREE.AnimationMixer(root);
  const actions: Record<string, THREE.AnimationAction> = {};
  const durations: Record<string, number> = {};
  for (const clip of g.animations) {
    const name = clip.name.split("|").pop() as string;
    if (actions[name]) continue;
    const a = mixer.clipAction(clip);
    a.setLoop(THREE.LoopRepeat, Infinity);
    a.clampWhenFinished = true;
    actions[name] = a;
    durations[name] = clip.duration;
  }
  return { group, root, mixer, actions, durations };
};

const FADE = 0.28;
const angLerp = (a: number, b: number, t: number): number => {
  let d = ((b - a + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
  return a + d * t;
};

/** Set blocking + pose for scene time t. Pure: the same t always gives the same pose. */
export const poseActor = (A: Actor, marks: Mark[], segs: Seg[], t: number): void => {
  // blocking
  let k = 0;
  while (k < marks.length - 1 && t >= marks[k + 1].t) k++;
  const m0 = marks[k], m1 = marks[Math.min(k + 1, marks.length - 1)];
  const uu = m1 === m0 ? 0 : Math.min(1, Math.max(0, (t - m0.t) / Math.max(1e-6, m1.t - m0.t)));
  A.group.position.set(m0.x + (m1.x - m0.x) * uu, (m0.y ?? 0) + ((m1.y ?? 0) - (m0.y ?? 0)) * uu, m0.z + (m1.z - m0.z) * uu);
  A.group.rotation.y = angLerp(m0.ry, m1.ry, uu);
  // animation: current segment fades in over FADE s from the previous one
  let c = 0;
  while (c < segs.length - 1 && t >= segs[c + 1].at) c++;
  const w = c === 0 ? 1 : Math.min(1, Math.max(0, (t - segs[c].at) / FADE));
  for (const a of Object.values(A.actions)) {
    a.enabled = false;
    a.setEffectiveWeight(0);
  }
  const drive = (s: Seg, weight: number) => {
    const a = A.actions[s.clip];
    if (!a || weight <= 0) return;
    const dur = A.durations[s.clip];
    let lt = Math.max(0, t - s.at) * (s.speed ?? 1) + (s.offset ?? 0);
    lt = s.loop === false ? Math.min(lt, dur - 1e-3) : lt % dur;
    a.enabled = true;
    a.play();
    a.time = lt;
    a.setEffectiveTimeScale(1);
    a.setEffectiveWeight(weight);
  };
  drive(segs[c], w);
  if (c > 0 && w < 1) drive(segs[c - 1], 1 - w);
  A.mixer.update(0);
  A.group.updateMatrixWorld(true);
};

const _v = new THREE.Vector3();
const _v2 = new THREE.Vector3();
/** World position of a bone (optionally the midpoint towards a second bone). */
export const boneAt = (A: Actor, name: string, toward?: string, k = 0.5): THREE.Vector3 => {
  const b = A.root.getObjectByName(name);
  if (!b) return A.group.position.clone();
  b.getWorldPosition(_v);
  if (toward) {
    const b2 = A.root.getObjectByName(toward);
    if (b2) {
      b2.getWorldPosition(_v2);
      _v.lerp(_v2, k);
    }
  }
  return _v.clone();
};

// ------------------------------------------------------------------ procedural props
/** A kipferl / crescent roll: a tapered, slightly flattened tube bent along an arc. Size ~ 2R wide. */
export const crescentGeo = (R = 0.075, r = 0.03, arc = 2.5, S = 40, M = 16): THREE.BufferGeometry => {
  const pos: number[] = [];
  const idx: number[] = [];
  for (let i = 0; i <= S; i++) {
    const u = i / S;
    const th = -arc / 2 + arc * u;
    const cx = R * Math.sin(th), cz = R * Math.cos(th);
    const nx = Math.sin(th), nz = Math.cos(th);
    const rr = r * Math.pow(0.22 + 0.78 * Math.sin(Math.PI * u), 0.75);
    for (let j = 0; j <= M; j++) {
      const ph = (j / M) * Math.PI * 2;
      const ox = Math.cos(ph) * rr, oy = Math.sin(ph) * rr * 0.78;
      pos.push(cx + nx * ox, Math.max(-rr * 0.55, oy), cz + nz * ox);   // flat underside
    }
  }
  for (let i = 0; i < S; i++) {
    for (let j = 0; j < M; j++) {
      const a = i * (M + 1) + j, b = a + M + 1;
      idx.push(a, b, a + 1, b, b + 1, a + 1);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  g.translate(0, 0, -R * 0.55);
  return g;
};
const KIPFERL_MAT = mat("#d99a52", { roughness: 0.55 });
export const kipferl = (scale = 1, color?: string): THREE.Mesh => {
  const m = new THREE.Mesh(crescentGeo(), color ? mat(color, { roughness: 0.55 }) : KIPFERL_MAT);
  m.scale.setScalar(scale);
  m.castShadow = m.receiveShadow = true;
  return m;
};

export const chefHat = (): THREE.Group => {
  const g = new THREE.Group();
  const white = mat("#f6f3ec", { roughness: 0.9 });
  const band = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.15, 0.13, 24), white);
  band.position.y = 0.06;
  const puff = new THREE.Mesh(new THREE.SphereGeometry(0.2, 24, 16), white);
  puff.scale.set(1, 0.62, 1);
  puff.position.y = 0.17;
  g.add(band, puff);
  shadowed(g, true, false);
  return g;
};

export const cup = (): THREE.Group => {
  const g = new THREE.Group();
  const white = mat("#f4f1ea", { roughness: 0.35 });
  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.034, 0.075, 28, 1, true), white);
  body.position.y = 0.045;
  const bottom = new THREE.Mesh(new THREE.CircleGeometry(0.034, 24), white);
  bottom.rotation.x = -Math.PI / 2;
  bottom.position.y = 0.008;
  const coffee = new THREE.Mesh(new THREE.CircleGeometry(0.039, 24), mat("#3b2416", { roughness: 0.2 }));
  coffee.rotation.x = -Math.PI / 2;
  coffee.position.y = 0.07;
  const handle = new THREE.Mesh(new THREE.TorusGeometry(0.022, 0.006, 8, 20, Math.PI * 1.3), white);
  handle.position.set(0.045, 0.048, 0);
  handle.rotation.z = -Math.PI * 0.65;
  const saucer = new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.06, 0.01, 32), white);
  saucer.position.y = 0.004;
  g.add(body, bottom, coffee, handle, saucer);
  (body.material as THREE.MeshStandardMaterial).side = THREE.DoubleSide;
  shadowed(g);
  return g;
};

/** Gradient sky dome (no fog), top/horizon/bottom colours. */
export const skyDome = (top: string, horizon: string, bottom = horizon, r = 300): THREE.Mesh => {
  const m = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { top: { value: new THREE.Color(top) }, hor: { value: new THREE.Color(horizon) }, bot: { value: new THREE.Color(bottom) } },
    vertexShader: "varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }",
    fragmentShader: "uniform vec3 top; uniform vec3 hor; uniform vec3 bot; varying vec3 vP; void main(){ float h = vP.y; vec3 c = h > 0.0 ? mix(hor, top, pow(clamp(h,0.0,1.0), 0.55)) : mix(hor, bot, clamp(-h*4.0,0.0,1.0)); gl_FragColor = vec4(c,1.0); #include <colorspace_fragment> }",
  });
  return new THREE.Mesh(new THREE.SphereGeometry(r, 32, 16), m);
};

/** Flat crescent moon (emissive), facing +z by default. */
export const moon = (r = 3): THREE.Mesh => {
  const s = new THREE.Shape();
  const N = 40;
  for (let i = 0; i <= N; i++) {
    const a = -Math.PI / 2 + (Math.PI * i) / N;
    const p = [r * Math.cos(a), r * Math.sin(a)];
    if (i === 0) s.moveTo(p[0], p[1]); else s.lineTo(p[0], p[1]);
  }
  for (let i = N; i >= 0; i--) {
    const a = -Math.PI / 2 + (Math.PI * i) / N;
    s.lineTo(r * 0.45 * Math.cos(a), r * Math.sin(a));
  }
  const m = new THREE.Mesh(new THREE.ShapeGeometry(s), new THREE.MeshBasicMaterial({ color: "#fff3cf", fog: false }));
  return m;
};

export const box = (w: number, h: number, d: number, m: THREE.Material, x = 0, y = 0, z = 0): THREE.Mesh => {
  const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m);
  b.position.set(x, y + h / 2, z);
  b.castShadow = b.receiveShadow = true;
  return b;
};

export const ground = (size: number, m: THREE.Material): THREE.Mesh => {
  const g = new THREE.Mesh(new THREE.PlaneGeometry(size, size), m);
  g.rotation.x = -Math.PI / 2;
  g.receiveShadow = true;
  return g;
};
