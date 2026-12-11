// explain3d/lib.tsx: the reusable Explain3D library (3D sprint 1, 2026-12-11).
//   assets   Poly Haven CC0 HDRIs/PBR textures/glTF props (motion/public/explain3d) + the CC0 People3D cast
//   cast     rigged characters with ACTIONS (walk, walk_in, work, point, talk with lip sync, wave, react, clap, look_up,
//            sit, carry, flush), blocked on named marks of each set; every pose is a pure function of scene time
//   sets     office, home, bathroom, workshop, street, oldstreet, nature, courtyard, hall, comb, studio
//   things   objects that act: toilet flush, S-bend trap (water seal, gas blocked), honeybees (dance, flight),
//            elephant water clock (tank, sinking bowl, ball release), open book, crowd, wall screen
// Licences: lab/explain3d/LICENSES.md.
import React, { useEffect, useMemo, useState } from "react";
import { cancelRender, continueRender, delayRender, staticFile } from "remotion";
import * as THREE from "three";
import { GLTF, GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { HDRLoader } from "three/examples/jsm/loaders/HDRLoader.js";
import { clone as skClone } from "three/examples/jsm/utils/SkeletonUtils.js";
import { Actor, Assets, boneAt, makeActor, poseActor, Seg, Mark, fit } from "../people3d/stage";
import { V3 } from "./look";

// ================================================================== assets
export type Lib = {
  p3: Assets;
  models: Record<string, GLTF>;
  tex: Record<string, { map: THREE.Texture; normal?: THREE.Texture; rough?: THREE.Texture }>;
  hdr: Record<string, THREE.Texture>;
};
export type Needs = { models: string[]; tex: string[]; hdr: string[] };

export const useLib = (p3: Assets | null, needs: Needs): Lib | null => {
  const [handle] = useState(() => delayRender("explain3d assets", { timeoutInMilliseconds: 240000 }));
  const [lib, setLib] = useState<Omit<Lib, "p3"> | null>(null);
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
      ]);
      setLib({ models, tex, hdr });
    })().catch((e) => cancelRender(e));
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (lib && p3) continueRender(handle);
  }, [lib, p3, handle]);
  return lib && p3 ? { ...lib, p3 } : null;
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
    if (x.isMesh) { x.castShadow = cast; x.receiveShadow = receive; }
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

// ================================================================== cast
export type ActorSpec = { who: string; action: string };
type Who = { model: "man" | "baker" | "dress" | "worker" | "king"; h: number; colors: Record<string, string> };
export const CAST: Record<string, Who> = {
  man: { model: "man", h: 1.78, colors: { Shirt: "#3d5a73", Pants: "#2b2e35", Socks: "#2b2e35" } },
  woman: { model: "baker", h: 1.68, colors: { Orange: "#b35c44", Grey: "#3a3f4a", White: "#ece6dc", Brown: "#4a3426" } },
  dress: { model: "dress", h: 1.68, colors: { LimeGreen: "#2f6d5a", Red: "#4a2c1d" } },   // Red = her hair
  worker: { model: "worker", h: 1.76, colors: { Worker_Yellow: "#c9a227", Worker_Vest: "#d46a1f" } },
  craftsman: { model: "worker", h: 1.74, colors: { Worker_Yellow: "#5b4432", Worker_Vest: "#7a5a3a", Black: "#2a221c", Grey: "#5a4c40" } },
  officer: { model: "worker", h: 1.76, colors: { Worker_Yellow: "#1f2a44", Worker_Vest: "#22304f", Grey: "#d8d2c4", Brown: "#2a2a2e" } },
  presenter: { model: "baker", h: 1.7, colors: { Orange: "#22324a", Grey: "#2a2d34", White: "#e9e5de", Brown: "#2b2420" } },
  shopper: { model: "dress", h: 1.66, colors: { LimeGreen: "#5b4a6e", Red: "#2b1d14" } },
};
// what each rig can do (the man rig has a different clip set)
const CLIPS_STD: Record<string, string> = { walk: "Walk", idle: "Idle_Neutral", idle2: "Idle", work: "Interact", point: "Idle_Gun_Pointing",
  wave: "Wave", react: "HitRecieve", hold: "Idle_Gun" };
const CLIPS_MAN: Record<string, string> = { walk: "Man_Walk", idle: "Man_Idle", idle2: "Man_Standing", sit: "Man_Sitting", clap: "Man_Clapping" };
export const ACTIONS = ["walk", "walk_in", "work", "point", "talk", "wave", "react", "clap", "look_up", "sit", "carry", "flush", "idle"] as const;
const SUPPORTS = (w: Who, a: string): boolean => (w.model === "man"
  ? ["walk", "walk_in", "talk", "clap", "look_up", "sit", "idle"].includes(a)
  : !["sit", "clap"].includes(a));

/** Resolve the rig for (who, action): swap to a rig that can do the action instead of faking it. */
export const resolveWho = (who: string, action: string): string => {
  const w = CAST[who] ?? CAST.man;
  if (SUPPORTS(w, action)) return CAST[who] ? who : "man";
  return w.model === "man" ? "woman" : "man";
};

/** Upper-body override clip (arms of `upper` over the legs/hips of `lower`), for carry. */
const ARM = /(Shoulder|UpperArm|LowerArm|Wrist|Palm|Hand|Index|Middle|Ring|Pinky|Thumb|Fingers)/;
const comboCache = new WeakMap<THREE.AnimationClip, THREE.AnimationClip>();
const carryClip = (walk: THREE.AnimationClip, hold: THREE.AnimationClip): THREE.AnimationClip => {
  let c = comboCache.get(walk);
  if (!c) {
    const tracks = [...walk.tracks.filter((t) => !ARM.test(t.name)), ...hold.tracks.filter((t) => ARM.test(t.name))];
    c = new THREE.AnimationClip("Carry", walk.duration, tracks);
    comboCache.set(walk, c);
  }
  return c;
};

export type Slots = {
  work: { x: number; z: number; ry: number };          // at the bench/desk/fixture, facing it
  stand: { x: number; z: number; ry: number }[];       // presenter marks (facing camera-ish)
  path: [number, number][][];                          // walking lanes across the set
  thing: V3;                                           // where the set's acting object sits
  sit?: { x: number; z: number; ry: number };
};


/** Film materials for the low-poly CC0 cast: woven cloth sheen, satin skin with a warm subsurface-like rim, colours
 *  pulled toward a filmic palette (less saturated than the game-asset originals). The silhouette stays, the toy
 *  plastic look goes. */
const HAIR = /hair|moustache|eyebrow/i;
export const filmic = (A: Actor): Actor => {
  A.root.traverse((m) => {
    const mesh = m as THREE.Mesh;
    if (!mesh.isMesh) return;
    const conv = (x: THREE.Material): THREE.Material => {
      const src = x as THREE.MeshStandardMaterial;
      if ((src as unknown as { _filmic?: boolean })._filmic) return src;
      const c = new THREE.Color().copy(src.color);
      const hsl = { h: 0, s: 0, l: 0 };
      c.getHSL(hsl);
      const skin = /skin/i.test(src.name), hair = HAIR.test(src.name), eye = /eye/i.test(src.name) && !/brow/i.test(src.name);
      if (!skin && !eye) c.setHSL(hsl.h, hsl.s * 0.72, hsl.l);
      const p = new THREE.MeshPhysicalMaterial({
        name: src.name, color: c, metalness: 0,
        roughness: skin ? 0.52 : hair ? 0.6 : eye ? 0.15 : 0.88,
        sheen: skin ? 0.35 : hair ? 0.5 : eye ? 0 : 0.8,
        sheenRoughness: skin ? 0.45 : 0.7,
        sheenColor: skin ? new THREE.Color("#ff9a7a") : c.clone().lerp(new THREE.Color("#ffffff"), 0.35),
        clearcoat: eye ? 1 : 0, clearcoatRoughness: 0.1,
      });
      (p as unknown as { _filmic?: boolean })._filmic = true;
      return p;
    };
    mesh.material = Array.isArray(mesh.material) ? mesh.material.map(conv) : conv(mesh.material);
  });
  return A;
};
const NATURAL_HAIR = ["#2b1d14", "#4a2c1d", "#1c1612", "#6b4a2e", "#8a6a45", "#3b2a20"];

export type CastMember = { A: Actor; who: string; action: string; mouth?: THREE.Mesh; box?: THREE.Object3D; idx: number };
export const makeCast = (L: Lib, specs: ActorSpec[]): CastMember[] => specs.map((s, i) => {
  const who = resolveWho(s.who, s.action);
  const w = CAST[who];
  const A = filmic(makeActor(L.p3.glb[w.model], w.h, w.colors));
  if (s.action === "carry" && w.model !== "man") {
    const raw = L.p3.glb[w.model].animations;
    const walk = raw.find((c) => c.name.endsWith("|Walk"));
    const hold = raw.find((c) => c.name.endsWith("|Idle_Gun"));
    if (walk && hold) {
      const a = A.mixer.clipAction(carryClip(walk, hold));
      a.setLoop(THREE.LoopRepeat, Infinity);
      A.actions.Carry = a;
      A.durations.Carry = walk.duration;
    }
  }
  const m: CastMember = { A, who, action: s.action, idx: i };
  if (s.action === "talk") {
    const mouth = new THREE.Mesh(new THREE.CircleGeometry(0.5, 24), new THREE.MeshStandardMaterial({ color: "#3a1c1c", roughness: 0.6 }));
    m.mouth = mouth;
  }
  if (s.action === "carry") m.box = L.models.box ? prop(L, "box", 0.32, 0, 0, 0) : bx(0.4, 0.3, 0.3, std("#b08a5a"));
  return m;
});

/** Speech envelope 0..1 at time t (seconds, video clock) from the narration word timings: syllable-rate flapping. */
export const speech = (words: [number, number][], t: number): number => {
  for (const [s, e] of words) {
    if (t >= s - 0.02 && t <= e + 0.03) {
      const ph = (t - s) / Math.max(0.12, e - s);
      return 0.35 + 0.65 * Math.abs(Math.sin(ph * Math.PI * Math.max(1, Math.round((e - s) / 0.18))));
    }
  }
  return 0;
};

const clip = (M: CastMember, k: string) => (CAST[M.who].model === "man" ? CLIPS_MAN : CLIPS_STD)[k] ?? (CAST[M.who].model === "man" ? "Man_Idle" : "Idle");

/** Block + pose one cast member for scene time t (0..D). vt = video time (seconds) for lip sync. */
export const actCast = (M: CastMember, S: Slots, t: number, D: number, words: [number, number][], vt: number, look?: V3): void => {
  const { A, action, idx } = M;
  const st = S.stand[idx % S.stand.length];
  const lane = S.path[idx % S.path.length];
  let marks: Mark[] = [{ t: 0, x: st.x, z: st.z, ry: st.ry }];
  let segs: Seg[] = [{ clip: clip(M, "idle"), at: 0, offset: idx * 0.7 }];
  const faceTo = (x: number, z: number, tx: number, tz: number) => Math.atan2(tx - x, tz - z);
  const walkAlong = (a: [number, number], b: [number, number], t0: number, t1: number): Mark[] => {
    const ry = faceTo(a[0], a[1], b[0], b[1]);
    return [{ t: t0, x: a[0], z: a[1], ry }, { t: t1, x: b[0], z: b[1], ry }];
  };
  switch (action) {
    case "walk": case "carry": {
      const [a, b] = [lane[0], lane[1]];
      const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
      const speed = action === "carry" ? 1.0 : 1.25;
      const dur = len / speed;
      // the walk is centred on the shot: start part-way so the actor is in frame for the whole shot
      const t0 = (D - dur) / 2 - idx * 0.6;
      marks = walkAlong(a, b, t0, t0 + dur);
      segs = [{ clip: action === "carry" && A.actions.Carry ? "Carry" : clip(M, "walk"), at: -10, offset: idx * 0.37 }];
      break;
    }
    case "walk_in": {
      const a = lane[0];
      const arrive = Math.min(D * 0.55, 2.6);
      const ry = faceTo(st.x, st.z, 0, 6);
      const len = Math.hypot(st.x - a[0], st.z - a[1]);
      const t0 = arrive - len / 1.25;
      marks = [...walkAlong(a, [st.x, st.z], t0, arrive), { t: arrive + 0.45, x: st.x, z: st.z, ry }];
      segs = [{ clip: clip(M, "walk"), at: -10 }, { clip: clip(M, "idle"), at: arrive - 0.05 }];
      break;
    }
    case "work": case "flush": {
      const w = S.work;
      marks = [{ t: 0, x: w.x + idx * 0.9, z: w.z, ry: w.ry }];
      segs = [{ clip: clip(M, "work"), at: 0, speed: action === "flush" ? 0.8 : 1.05, offset: idx * 0.4, loop: action !== "flush" }];
      if (action === "flush") segs = [{ clip: clip(M, "idle"), at: -1 }, { clip: clip(M, "work"), at: Math.min(0.5, D * 0.15), speed: 0.9, loop: false },
        { clip: clip(M, "idle"), at: Math.min(0.5, D * 0.15) + 1.6 }];
      break;
    }
    case "point": {
      const ry = look ? faceTo(st.x, st.z, look[0], look[2]) : st.ry;
      marks = [{ t: 0, x: st.x, z: st.z, ry: st.ry }, { t: 0.6, x: st.x, z: st.z, ry }];
      segs = [{ clip: clip(M, "idle"), at: -1 }, { clip: clip(M, "point"), at: Math.min(0.8, D * 0.25), loop: false }];
      break;
    }
    case "wave": segs = [{ clip: clip(M, "wave"), at: 0 }]; break;
    case "react": segs = [{ clip: clip(M, "idle"), at: -1 }, { clip: clip(M, "react"), at: Math.min(0.7, D * 0.2), loop: false },
      { clip: clip(M, "idle"), at: Math.min(0.7, D * 0.2) + 1.1 }]; break;
    case "clap": segs = [{ clip: clip(M, "clap"), at: 0 }]; break;
    case "sit": {
      const s = S.sit ?? st;
      marks = [{ t: 0, x: s.x, z: s.z, ry: s.ry }];
      segs = [{ clip: clip(M, "sit"), at: 0, offset: 3.0, loop: false }];
      break;
    }
    default: break;   // talk, look_up, idle: standing idle with procedural head/mouth below
  }
  poseActor(A, marks, segs, t);
  // procedural layer on top of the clip (after the mixer): head nods on speech, look up
  const head = A.root.getObjectByName("Head");
  const env = action === "talk" ? speech(words, vt) : 0;
  if (head) {
    if (action === "talk") head.rotateX(-0.06 * env + 0.03 * Math.sin(vt * 2.1 + idx));
    if (action === "look_up") head.rotateX(-0.45 * sm(0.2, 1.0, t));
    head.updateMatrixWorld(true);
  }
  if (M.mouth) {
    const hb = boneAt(A, "Head");
    const he = boneAt(A, "Head_end");
    const len = hb.distanceTo(he);
    const ry = A.group.rotation.y;
    const fwd = new THREE.Vector3(Math.sin(ry), 0, Math.cos(ry));
    const p = hb.clone().lerp(he, 0.22).addScaledVector(fwd, len * 0.43);
    M.mouth.position.copy(p);
    M.mouth.lookAt(p.clone().add(fwd));
    const r = len * 0.075;
    M.mouth.scale.set(r * (1 - 0.2 * env), r * (0.15 + 0.85 * env), 1);
  }
  if (M.box) {
    const l = boneAt(A, "Wrist.L", "Wrist.R", 0.5);
    M.box.position.set(l.x, l.y - 0.12, l.z);
    M.box.rotation.y = A.group.rotation.y;
  }
};

export const CastView: React.FC<{ cast: CastMember[] }> = ({ cast }) => (
  <>
    {cast.map((c, i) => (
      <React.Fragment key={i}>
        <primitive object={c.A.group} />
        {c.mouth ? <primitive object={c.mouth} /> : null}
        {c.box ? <primitive object={c.box} /> : null}
      </React.Fragment>
    ))}
  </>
);

// ================================================================== sets
export type SetDef = {
  group: THREE.Group; hdr: string; sky?: boolean; bg: string; fog?: [string, number, number]; exposure: number; env: number;
  key: { dir: V3; int: number; color: string }; slots: Slots; subject: V3; cam: { dist: number; height: number; az: number };
  practicals?: { pos: V3; color: string; int: number; dist: number }[]; warm?: number; dof?: number;
  bgBlur?: number; bgIntensity?: number;   // visible HDRI background: blur (0..1) and brightness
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

const flower = (seed: number, color: string): THREE.Group => {
  const g = new THREE.Group();
  const stemH = 0.25 + 0.2 * h1(seed, 3);
  const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.008, stemH, 5), std("#4f7a35"));
  stem.position.y = stemH / 2;
  g.add(stem);
  const pm = std(color, { roughness: 0.6, side: THREE.DoubleSide });
  for (let i = 0; i < 6; i++) {
    const p = new THREE.Mesh(new THREE.SphereGeometry(0.03, 8, 6), pm);
    p.scale.set(1, 0.25, 0.55);
    const a = (i / 6) * Math.PI * 2;
    p.position.set(Math.cos(a) * 0.03, stemH, Math.sin(a) * 0.03);
    p.rotation.y = -a;
    g.add(p);
  }
  const c = new THREE.Mesh(new THREE.SphereGeometry(0.016, 8, 6), std("#e8b923"));
  c.position.y = stemH + 0.005;
  g.add(c);
  return shadow(g, true, false) as THREE.Group;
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

/** Painted wooden bee hive (Langstroth boxes). */
const hive = (): THREE.Group => {
  const g = new THREE.Group();
  const m = std("#efe8d8", { roughness: 0.7 });
  g.add(bx(0.55, 0.12, 0.6, std("#6a5440"), 0, 0, 0));
  for (let i = 0; i < 3; i++) g.add(bx(0.5, 0.25, 0.5, i === 1 ? std("#e9d8a6", { roughness: 0.7 }) : m, 0, 0.12 + i * 0.255, 0));
  g.add(bx(0.58, 0.06, 0.58, std("#8a8f95", { roughness: 0.4, metalness: 0.6 }), 0, 0.89, 0));
  g.add(bx(0.2, 0.02, 0.02, std("#1a1410"), 0, 0.14, 0.255));
  return shadow(g) as THREE.Group;
};

export const SETS: Record<string, (L: Lib) => SetDef> = {
  office: (L) => {
    const g = room(L, "floor_laminate", "wall_beige", 9, 7);
    g.add(windowPane(2.6, 1.7, 1.3, 1.6, -3.48), windowPane(2.6, 1.7, -1.8, 1.6, -3.48));
    g.add(prop(L, "desk", 1.5, 0, 0, -0.6, 0, "x"));
    g.add(prop(L, "laptop", 0.36, 0.1, 0.76, -0.68, Math.PI, "x"), prop(L, "notepads", 0.3, -0.45, 0.76, -0.5, 0.4, "x"),
      prop(L, "lamp", 0.5, 0.58, 0.76, -0.8, -2.4));
    g.add(prop(L, "chair", 0.85, 0.05, 0, -1.25, 0));
    g.add(prop(L, "plant", 1.3, -2.6, 0, -2.6), prop(L, "plant2", 0.9, 2.9, 0, -2.8), prop(L, "cabinet", 0.75, 2.3, 0, -3.1));
    g.add(prop(L, "wall_clock", 0.4, -0.2, 2.15, -3.48, 0, "x"));
    g.add(prop(L, "desk", 1.5, -2.6, 0, 0.9, Math.PI / 2, "x"), prop(L, "chair", 0.85, -2.0, 0, 0.9, -Math.PI / 2));
    return { group: g, hdr: "office", bg: "#d9d4cb", exposure: 1.0, env: 0.9, key: { dir: [0.4, 0.8, -0.6], int: 1.6, color: "#fff4e4" },
      slots: { work: { x: 0.05, z: -1.15, ry: 0 }, stand: [{ x: 0.9, z: 0.4, ry: -0.35 }, { x: -0.9, z: 0.6, ry: 0.4 }, { x: 1.8, z: -0.2, ry: -0.6 }],
        path: [[[-4, 1.2], [4, 1.6]], [[4, -1.9], [-4, -1.9]]], thing: [0, 0.8, -0.6] },
      subject: [0, 1.15, -0.7], cam: { dist: 4.2, height: 0.35, az: 12 } };
  },
  home: (L) => {
    const g = room(L, "floor_parquet", "wall_beige", 9, 7, 3, "#f3e6d4");
    g.add(windowPane(2.2, 1.6, -1.6, 1.55, -3.48, 0, "#fff1d8", 2.0));
    g.add(prop(L, "sofa", 2.1, 0, 0, -2.4, 0, "x"), prop(L, "coffee_table", 1.0, 0, 0, -1.2, 0, "x"),
      prop(L, "armchair", 0.95, 2.0, 0, -1.0, -1.0, "x"), prop(L, "bookshelf", 1.9, -3.6, 0, -1.4, Math.PI / 2),
      prop(L, "plant", 1.2, 2.9, 0, -2.9), prop(L, "lamp", 0.5, 1.6, 0, -2.8), prop(L, "vase", 0.3, 0.2, 0.42, -1.2));
    return { group: g, hdr: "home", bg: "#e8d9c4", exposure: 1.0, env: 0.9, key: { dir: [-0.5, 0.7, -0.6], int: 1.8, color: "#ffe9cf" },
      slots: { work: { x: 0, z: -0.6, ry: Math.PI }, stand: [{ x: 0.8, z: 0.2, ry: -0.3 }, { x: -0.8, z: 0.3, ry: 0.3 }],
        path: [[[-4, 0.4], [4, 0.6]]], thing: [0, 0.4, -1.2], sit: { x: 0, z: -2.1, ry: 0 } },
      subject: [0, 1.0, -0.8], cam: { dist: 4.0, height: 0.4, az: 0 }, warm: 1.2 };
  },
  bathroom: (L) => {
    const g = new THREE.Group();
    const tile = canvasTex(512, 512, (c) => {
      c.fillStyle = "#9aa6ab"; c.fillRect(0, 0, 512, 512);
      c.fillStyle = "#d9e0e2";
      for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) c.fillRect(i * 128 + 3, j * 128 + 3, 122, 122);
    });
    tile.wrapS = tile.wrapT = THREE.RepeatWrapping;
    const tm = (rx: number, ry: number) => { const t = tile.clone(); t.repeat.set(rx, ry); t.needsUpdate = true; return std("#ffffff", { map: t, roughness: 0.35 }); };
    g.add(plane(10, 10, tm(14, 14), 0, 0, 0, -Math.PI / 2));
    g.add(plane(6, 3, tm(8, 4), 0, 1.5, -1.6), plane(6, 3, tm(8, 4), -1.8, 1.5, 0, 0, Math.PI / 2), plane(6, 3, tm(8, 4), 2.2, 1.5, 0, 0, -Math.PI / 2));
    g.add(plane(6, 6, std("#f4f4f2"), 0, 2.8, 0, Math.PI / 2));
    g.add(windowPane(0.8, 0.9, 1.2, 2.0, -1.58, 0, "#f2f7ff", 1.6));
    // sink + mirror
    g.add(bx(0.7, 0.85, 0.45, std("#f2f2ef", { roughness: 0.2 }), 1.25, 0, -1.35));
    g.add(bx(0.6, 0.8, 0.02, new THREE.MeshStandardMaterial({ color: "#b8c4cc", metalness: 1, roughness: 0.05 }), 1.25, 1.2, -1.58));
    g.add(prop(L, "plant2", 0.6, -1.4, 0, -1.25));
    return { group: g, hdr: "home", bg: "#dfe6ea", exposure: 0.82, env: 0.7, key: { dir: [0.5, 0.8, 0.3], int: 1.5, color: "#fbf3e6" }, warm: 1.15,
      slots: { work: { x: -0.05, z: -0.75, ry: Math.PI }, stand: [{ x: 0.55, z: 0.35, ry: -0.9 }, { x: -0.8, z: 0.5, ry: 0.5 }],
        path: [[[2.0, 2.2], [0.55, 0.35]]], thing: [0, 0, -1.25] },
      subject: [0, 0.75, -1.0], cam: { dist: 3.0, height: 0.6, az: 18 } };
  },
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
  street: (L) => {
    const g = new THREE.Group();
    g.add(plane(120, 120, pbr(L, "ground_asphalt", 40, 40), 0, 0, 0, -Math.PI / 2));
    const walk = pbr(L, "floor_concrete", 30, 2);
    g.add(bx(80, 0.15, 3.2, walk, 0, 0, -4.2), bx(80, 0.15, 3.2, walk, 0, 0, 4.2));
    const brick = pbr(L, "wall_brick", 3, 5);
    const winM = new THREE.MeshStandardMaterial({ color: "#1d2630", roughness: 0.1, metalness: 0.4, emissive: "#ffcf8a", emissiveIntensity: 0.0 });
    for (let i = 0; i < 10; i++) {
      const x = -22 + i * 4.6, hgt = 8 + 5 * h1(i, 1);
      g.add(bx(4.4, hgt, 4, brick, x, 0, -8.0));
      for (let fy = 0; fy < Math.floor(hgt / 2.6); fy++) for (let fx = 0; fx < 2; fx++) {
        const w = new THREE.Mesh(new THREE.PlaneGeometry(1.1, 1.5), winM);
        w.position.set(x - 1 + fx * 2, 1.8 + fy * 2.6, -5.98);
        g.add(w);
      }
      g.add(bx(4.4, hgt, 4, brick, x + 2, 0, 8.0));
    }
    for (let i = 0; i < 6; i++) g.add(prop(L, "street_lamp", 4.2, -15 + i * 6, 0.15, -3.0));
    for (let i = 0; i < 6; i++) g.add(tree(i, 1.1).translateX(-12 + i * 5.2).translateZ(-3.4).translateY(0.15));
    return { group: g, hdr: "street", sky: true, bg: "#c9d4de", fog: ["#c9d3dc", 14, 60], exposure: 1.0, env: 1.0,
      key: { dir: [-0.6, 0.75, 0.4], int: 2.2, color: "#fff1dc" },
      slots: { work: { x: 0, z: -3.8, ry: Math.PI }, stand: [{ x: 0.4, z: -3.0, ry: 0.2 }, { x: -1.0, z: -3.4, ry: 0.4 }],
        path: [[[-7, -3.4], [7, -3.6]], [[7, -4.6], [-7, -4.4]], [[-7, -2.9], [7, -2.9]], [[7, -5.0], [-7, -5.1]]], thing: [0, 0, -4] },
      subject: [0, 1.2, -3.8], cam: { dist: 6.5, height: 0.6, az: 8 } };
  },
  oldstreet: (L) => {
    const g = new THREE.Group();
    g.add(plane(80, 80, std("#ffffff", { map: (() => { const t = L.p3.tex.cobble.clone(); t.repeat.set(30, 30); t.needsUpdate = true; return t; })(), roughness: 0.9 }), 0, 0, 0, -Math.PI / 2));
    const houses = [L.p3.glb.house, L.p3.glb.inn];
    for (let i = 0; i < 6; i++) {
      const o = fit(houses[i % 2], 5.5 + 1.2 * h1(i, 4));
      o.position.set(-13 + i * 5.2, 0, -7.5);
      o.rotation.y = 0;
      g.add(o);
    }
    for (let i = 0; i < 3; i++) g.add(tree(i + 3, 1.2).translateX(-6 + i * 6).translateZ(-4.6));
    g.add(fit(L.p3.glb.stand, 2.2).translateX(3).translateZ(-3.6), fit(L.p3.glb.barrel, 0.9).translateX(4.6).translateZ(-3.2),
      fit(L.p3.glb.crate, 0.6).translateX(1.6).translateZ(-3.2));
    return { group: g, hdr: "courtyard", sky: true, bg: "#d8c8a8", fog: ["#d9cdb5", 10, 45], exposure: 0.95, env: 0.9,
      key: { dir: [0.6, 0.6, 0.4], int: 2.4, color: "#ffe2b8" }, warm: 1.5,
      slots: { work: { x: 3, z: -2.6, ry: Math.PI }, stand: [{ x: -0.6, z: -2.4, ry: 0.4 }],
        path: [[[-7, -2.6], [7, -2.4]], [[7, -1.4], [-7, -1.6]], [[-7, -3.6], [7, -3.4]]], thing: [0, 0, -3] },
      subject: [0, 1.2, -2.6], cam: { dist: 6.0, height: 0.5, az: 6 } };
  },
  nature: (L) => {
    const g = new THREE.Group();
    g.add(plane(200, 200, pbr(L, "ground_grass", 60, 60), 0, 0, 0, -Math.PI / 2));
    const cols = ["#f2f2f0", "#f5d34a", "#b57edc", "#f08aa8", "#ffffff"];
    for (let i = 0; i < 160; i++) {
      const f = flower(i, cols[i % cols.length]);
      const a = h1(i, 7) * Math.PI * 2, r = Math.sqrt(h1(i, 8)) * 3.2;
      f.position.set(3.2 + Math.cos(a) * r, 0, -1.5 + Math.sin(a) * r * 0.7);
      g.add(f);
    }
    for (let i = 0; i < 9; i++) g.add(tree(i, 1.3 + 0.4 * h1(i, 5)).translateX(-14 + i * 3.8).translateZ(-12 - 4 * h1(i, 6)));
    for (let i = 0; i < 6; i++) g.add(prop(L, "fern", 0.6, -3 + i * 1.3, 0, -3.4 - h1(i, 2)), prop(L, "shrub", 0.9, -6 + i * 2.6, 0, -6));
    const hv = hive();
    hv.position.set(-2.2, 0, -0.6);
    hv.rotation.y = 0.5;
    g.add(hv);
    return { group: g, hdr: "nature", sky: true, bg: "#bcd6ee", fog: ["#cfe0ee", 12, 70], exposure: 1.0, env: 1.0,
      key: { dir: [0.5, 0.7, 0.45], int: 2.6, color: "#fff3df" },
      slots: { work: { x: -2.2, z: 0.0, ry: Math.PI }, stand: [{ x: -1.2, z: 0.4, ry: -0.2 }], path: [[[-6, 1], [6, 1]]], thing: [-2.2, 0.5, -0.6] },
      subject: [0, 0.4, -0.6], cam: { dist: 4.2, height: 0.4, az: 0 }, dof: 1.4 };
  },
  courtyard: (L) => {
    const g = new THREE.Group();
    g.add(plane(60, 60, pbr(L, "floor_sandstone", 18, 18), 0, 0, 0, -Math.PI / 2));
    const stone = pbr(L, "wall_sandstone", 2, 2);
    // arcade: piers + pointed arches (shape extruded) along the back and the side
    const arch = new THREE.Shape();
    arch.moveTo(-1.1, 0); arch.lineTo(-1.1, 4); arch.lineTo(1.1, 4); arch.lineTo(1.1, 0); arch.lineTo(0.8, 0); arch.lineTo(0.8, 1.9);
    arch.quadraticCurveTo(0.8, 2.9, 0, 3.3); arch.quadraticCurveTo(-0.8, 2.9, -0.8, 1.9); arch.lineTo(-0.8, 0); arch.lineTo(-1.1, 0);
    const ag = new THREE.ExtrudeGeometry(arch, { depth: 0.6, bevelEnabled: false });
    for (let i = -4; i <= 4; i++) {
      const a = new THREE.Mesh(ag, stone);
      a.position.set(i * 2.2, 0, -5.2);
      a.castShadow = a.receiveShadow = true;
      g.add(a);
    }
    g.add(bx(22, 0.5, 0.8, stone, 0, 4, -4.9));
    g.add(bx(22, 4.5, 0.3, std("#6b4f3a", { roughness: 0.9 }), 0, 0, -6.2));
    // tiled band (zellige-like canvas pattern)
    const z = canvasTex(512, 128, (c) => {
      const cs = ["#1f6f78", "#e9e1cf", "#2d4f8a", "#c58a2a"];
      for (let i = 0; i < 32; i++) for (let j = 0; j < 8; j++) {
        c.fillStyle = cs[(i + j * 3) % 4];
        c.beginPath(); c.moveTo(i * 16 + 8, j * 16); c.lineTo(i * 16 + 16, j * 16 + 8); c.lineTo(i * 16 + 8, j * 16 + 16); c.lineTo(i * 16, j * 16 + 8); c.fill();
      }
    });
    z.wrapS = THREE.RepeatWrapping; z.repeat.set(6, 1);
    g.add(bx(22, 0.5, 0.05, std("#ffffff", { map: z, roughness: 0.35 }), 0, 0.0, -4.88));
    // fountain
    const basin = new THREE.Mesh(new THREE.CylinderGeometry(1.2, 1.25, 0.45, 8, 1, true), stone);
    basin.position.set(2.8, 0.225, -2.2);
    const water = new THREE.Mesh(new THREE.CircleGeometry(1.15, 8), new THREE.MeshStandardMaterial({ color: "#3d7d86", roughness: 0.05, metalness: 0.2 }));
    water.rotation.x = -Math.PI / 2;
    water.position.set(2.8, 0.38, -2.2);
    g.add(shadow(basin), water);
    g.add(prop(L, "brass_pot", 0.45, -2.4, 0, -3.8), prop(L, "lantern", 0.5, -3.2, 0, -3.9), prop(L, "plant", 1.4, 5.2, 0, -4.2),
      prop(L, "plant2", 1.0, -5.0, 0, -4.0), prop(L, "vase", 0.5, -1.6, 0, -4.1));
    return { group: g, hdr: "courtyard", sky: true, bg: "#e6d3b3", fog: ["#e3d2b6", 14, 50], exposure: 1.0, env: 1.0,
      key: { dir: [0.55, 0.75, 0.35], int: 2.6, color: "#ffe6c2" }, warm: 1.3,
      slots: { work: { x: 0, z: -1.0, ry: Math.PI }, stand: [{ x: 0, z: 0, ry: 0 }], path: [[[-6, 0], [6, 0]]], thing: [0, 0, -1.6] },
      subject: [0, 1.1, -1.6], cam: { dist: 4.6, height: 0.3, az: 10 } };
  },
  hall: (L) => {
    const g = room(L, "floor_concrete", "wall_beige", 12, 9, 4.5, "#aab4c0");
    g.add(bx(24, 0.02, 9, std("#2a3550", { roughness: 0.7 }), 0, 0.001, 0));
    const pod = new THREE.Group();
    pod.add(bx(0.8, 1.1, 0.5, pbr(L, "wood_table", 1, 1), 0, 0, 0));
    pod.add(bx(0.86, 0.06, 0.56, std("#3a2a1e"), 0, 1.1, 0));
    pod.position.set(0.0, 0, -0.6);
    g.add(pod);
    for (let i = -3; i <= 3; i++) if (i) g.add(prop(L, "plant2", 1.0, i * 1.8, 0, -4.0));
    return { group: g, hdr: "office", bg: "#2b3448", exposure: 0.95, env: 0.7, key: { dir: [0.3, 0.8, 0.8], int: 2.2, color: "#fff2e6" },
      practicals: [{ pos: [0, 3.2, 1.0], color: "#cfe0ff", int: 6, dist: 7 }],
      slots: { work: { x: 0, z: -1.05, ry: 0 }, stand: [{ x: 0, z: -1.05, ry: 0 }, { x: 1.4, z: -0.8, ry: -0.4 }], path: [[[-5, 0.6], [5, 0.6]]],
        thing: [0, 2.6, -4.45] },
      subject: [0, 1.45, -1.0], cam: { dist: 3.4, height: 0.1, az: 0 } };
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

// ---------------- toilet (procedural ceramic) + flush swirl
const ceramic = new THREE.MeshPhysicalMaterial({ color: "#f7f7f4", roughness: 0.18, clearcoat: 0.8, clearcoatRoughness: 0.1 });
export const toiletModel = (): { g: THREE.Group; water: THREE.Mesh; handle: THREE.Mesh } => {
  const g = new THREE.Group();
  const prof = [[0.0, 0.0], [0.17, 0.0], [0.15, 0.18], [0.16, 0.3], [0.21, 0.38], [0.23, 0.42], [0.22, 0.44], [0.0, 0.44]].map(([x, y]) => new THREE.Vector2(x, y));
  const bowl = new THREE.Mesh(new THREE.LatheGeometry(prof, 40), ceramic);
  bowl.scale.set(1, 1, 1.3);
  const tank = bx(0.42, 0.38, 0.18, ceramic, 0, 0.42, -0.33);
  const lid = bx(0.45, 0.04, 0.2, ceramic, 0, 0.8, -0.33);
  const seat = new THREE.Mesh(new THREE.TorusGeometry(0.17, 0.025, 12, 40), ceramic);
  seat.rotation.x = Math.PI / 2;
  seat.scale.set(1, 1.3, 1);
  seat.position.y = 0.455;
  const water = new THREE.Mesh(new THREE.CircleGeometry(0.15, 40), new THREE.MeshStandardMaterial({ color: "#a9d4de", roughness: 0.02, metalness: 0.1, transparent: true, opacity: 0.9 }));
  water.rotation.x = -Math.PI / 2;
  water.scale.set(1, 1.3, 1);
  water.position.y = 0.36;
  const handle = bx(0.07, 0.02, 0.02, new THREE.MeshStandardMaterial({ color: "#c0c6cc", metalness: 1, roughness: 0.2 }), -0.17, 0.72, -0.23);
  g.add(bowl, tank, lid, seat, water, handle);
  shadow(g);
  return { g, water, handle };
};
export const Toilet: React.FC<ThingP> = ({ t, mode, at }) => {
  const m = useMemo(() => toiletModel(), []);
  m.g.position.set(...at);
  const tf = mode === "flush" ? Math.max(0, t - 0.9) : -1;
  m.handle.rotation.z = mode === "flush" && t > 0.6 && t < 1.4 ? -0.5 : 0;
  // flush: the water swirls down and refills
  const lvl = tf < 0 ? 1 : tf < 1.2 ? 1 - 0.6 * sm(0, 0.6, tf) : 0.4 + 0.6 * sm(1.2, 3.2, tf);
  m.water.position.y = 0.30 + 0.06 * lvl;
  m.water.rotation.z = tf > 0 && tf < 3 ? tf * 6 : 0;
  m.water.scale.set(0.8 + 0.2 * lvl, 1.04 + 0.26 * lvl, 1);
  return <primitive object={m.g} />;
};

// ---------------- S-bend trap cut-away: water fills the bend and stays; sewer gas rises and stops at the water
const trapCurve = (): THREE.CatmullRomCurve3 => new THREE.CatmullRomCurve3([
  new THREE.Vector3(-0.9, 1.7, 0), new THREE.Vector3(-0.9, 1.0, 0), new THREE.Vector3(-0.75, 0.55, 0), new THREE.Vector3(-0.35, 0.42, 0),
  new THREE.Vector3(0.0, 0.6, 0), new THREE.Vector3(0.15, 1.05, 0), new THREE.Vector3(0.45, 1.2, 0), new THREE.Vector3(0.75, 1.0, 0),
  new THREE.Vector3(0.9, 0.5, 0), new THREE.Vector3(0.9, -0.2, 0)], false, "centripetal");
export const Trap: React.FC<ThingP> = ({ t, D, mode, at, accent }) => {
  const parts = useMemo(() => {
    const curve = trapCurve();
    const g = new THREE.Group();
    const glass = new THREE.MeshPhysicalMaterial({ color: "#cfe3ee", roughness: 0.08, metalness: 0, transparent: true, opacity: 0.22, side: THREE.DoubleSide,
      depthWrite: false, clearcoat: 1 });
    const pipe = new THREE.Mesh(new THREE.TubeGeometry(curve, 220, 0.16, 32, false), glass);
    const rimM = std("#d8dde2", { roughness: 0.3, metalness: 0.6 });
    // rings along the pipe so its form reads
    for (let i = 0; i <= 14; i++) {
      const u = i / 14, p = curve.getPointAt(u), tg = curve.getTangentAt(u);
      const r = new THREE.Mesh(new THREE.TorusGeometry(0.162, 0.008, 8, 40), rimM);
      r.position.copy(p);
      r.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), tg);
      g.add(r);
    }
    g.add(pipe);
    const waterM = new THREE.MeshPhysicalMaterial({ color: "#3a9ad9", roughness: 0.05, transparent: true, opacity: 0.85, emissive: "#0d3b66", emissiveIntensity: 0.25 });
    const water = new THREE.Mesh(new THREE.BufferGeometry(), waterM);
    g.add(water);
    const gasM = new THREE.MeshStandardMaterial({ color: "#8bc34a", emissive: "#4c7a1a", emissiveIntensity: 0.6, transparent: true, opacity: 0.55, roughness: 0.3 });
    const gas: THREE.Mesh[] = [];
    for (let i = 0; i < 14; i++) { const b = new THREE.Mesh(new THREE.SphereGeometry(0.035 + 0.02 * h1(i, 2), 12, 8), gasM); gas.push(b); g.add(b); }
    // samples of the curve's lowest stretch (the water seal sits between u0..u1 where y < level)
    const us = Array.from({ length: 401 }, (_, i) => i / 400);
    const ys = us.map((u) => curve.getPointAt(u).y);
    return { curve, g, water, gas, us, ys };
  }, []);
  const { curve, g, water, gas, us, ys } = parts;
  g.position.set(...at);
  // water level: fill (rises to the seal level), seal/flush (sits at it, a little slosh)
  const seal = 0.86;
  const lvl = mode === "fill" ? 0.42 + (seal - 0.42) * sm(0.3, D * 0.7, t) : seal + 0.015 * Math.sin(t * 3.1);
  // the contiguous stretch around the U's bottom (u ~ 0.35) below the level
  let i0 = us.findIndex((u) => u > 0.33), i1 = i0;
  while (i0 > 0 && ys[i0 - 1] < lvl) i0--;
  while (i1 < us.length - 1 && ys[i1 + 1] < lvl) i1++;
  if (i1 > i0 + 1) {
    const pts: THREE.Vector3[] = [];
    for (let i = i0; i <= i1; i += 2) pts.push(curve.getPointAt(us[i]));
    water.geometry.dispose();
    water.geometry = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 60, 0.148, 24, true);
  }
  // gas: bubbles rise from the sewer end (u=1) back along the pipe and stop at the far water surface
  const stopU = us[i1] ?? 0.5;
  gas.forEach((b, i) => {
    const show = mode === "seal" || mode === "gas";
    b.visible = show;
    if (!show) return;
    const ph = ((t * 0.28 + i / gas.length) % 1);
    const u = 1 - ph * (1 - stopU - 0.03);
    const p = curve.getPointAt(Math.min(1, Math.max(0, u)));
    p.x += 0.07 * Math.sin(i * 2.1 + t * 2);
    p.z += 0.06 * Math.cos(i * 1.7 + t * 1.5);
    b.position.copy(p);
    const s = 1 - sm(0.82, 1, ph);
    b.scale.setScalar(Math.max(0.01, s));
  });
  void accent;
  return <primitive object={g} />;
};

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
const flap = (b: THREE.Object3D, t: number, k = 1) => {
  const L = b.getObjectByName("WL"), R = b.getObjectByName("WR");
  const LB = b.getObjectByName("WLB"), RB = b.getObjectByName("WRB");
  const fly = k > 0.6;
  const ph = h1(Math.floor(t * 30), 5);
  for (const [w, sx] of [[L, -1], [R, 1]] as [THREE.Object3D | undefined, number][]) {
    if (!w) continue;
    if (fly) {
      w.rotation.set(0.15, sx * (0.25 + 0.9 * ph), sx * (1.3 + 0.2 * ph));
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

/** The waggle dance on the vertical comb (bee "up" = local +y). modes: dance | angle | distance */
export const Dance: React.FC<ThingP> = ({ t, mode, at, accent }) => {
  const parts = useMemo(() => {
    const g = new THREE.Group();
    const dancer = makeBee(1.05);
    const fol = Array.from({ length: 9 }, () => makeBee(1));
    // the rest of the crowd on the comb: workers walking slowly, heads into cells (a real dance floor is crowded)
    const crowd = Array.from({ length: 16 }, (_, i) => {
      const b = makeBee(0.95 + 0.1 * h1(i, 3));
      const a = h1(i, 1) * Math.PI * 2, r = 0.34 + 0.3 * h1(i, 2);
      b.position.set(Math.cos(a) * r * 0.8, Math.sin(a) * r, 0.036);
      b.rotation.z = h1(i, 4) * Math.PI * 2;
      b.userData.base = { x: b.position.x, y: b.position.y, rz: b.rotation.z };
      return b;
    });
    g.add(dancer, ...fol, ...crowd);
    const tm = new THREE.LineBasicMaterial({ color: accent, transparent: true, opacity: 0.9 });
    const trail = new THREE.Line(new THREE.BufferGeometry(), tm);
    g.add(trail);
    // angle helpers: gravity line (dashed) + waggle line + arc
    const lineM = new THREE.LineDashedMaterial({ color: "#ffffff", dashSize: 0.02, gapSize: 0.015, transparent: true, opacity: 0.9 });
    const up = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, -0.05, 0.06), new THREE.Vector3(0, 0.42, 0.06)]), lineM);
    up.computeLineDistances();
    const dir = new THREE.Line(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({ color: accent }));
    const arc = new THREE.Line(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({ color: "#ffd166" }));
    const sun = new THREE.Mesh(new THREE.CircleGeometry(0.035, 24), new THREE.MeshBasicMaterial({ color: "#ffd166" }));
    sun.position.set(0, 0.47, 0.06);
    g.add(up, dir, arc, sun);
    return { g, dancer, fol, crowd, trail, up, dir, arc, sun };
  }, [accent]);
  const { g, dancer, fol, crowd, trail, up, dir, arc, sun } = parts;
  crowd.forEach((b, i) => {
    const bs = b.userData.base as { x: number; y: number; rz: number };
    const w = 0.012 * Math.sin(t * 0.7 + i * 1.3);
    b.position.set(bs.x + w * Math.cos(bs.rz + Math.PI / 2), bs.y + w * Math.sin(bs.rz + Math.PI / 2), 0.036);
    b.rotation.z = bs.rz + 0.08 * Math.sin(t * 1.1 + i);
    flap(b, t + i, 0);
  });
  g.position.set(...at);
  const theta = (40 * Math.PI) / 180;            // waggle angle to the right of vertical
  const run = mode === "distance" ? 0.34 : 0.2;  // length of the waggle run
  const runT = mode === "distance" ? 1.5 : 0.85;
  const loopT = 1.1;
  const cyc = runT + loopT;
  // path in the dance frame (y along the run), then rotated by theta; centre of the run at origin
  const pos = (tt: number): [number, number, number, number] => {  // x, y, heading, waggling 0/1
    const k = Math.floor(tt / cyc), p = tt - k * cyc;
    const side = k % 2 ? 1 : -1;
    if (p < runT) {
      const y = -run / 2 + run * (p / runT);
      return [0.012 * Math.sin(p * 2 * Math.PI * 13), y, 0, 1];
    }
    const a = ((p - runT) / loopT) * Math.PI;       // return loop: semicircle back to the start of the run
    const r = run / 2;
    return [side * r * Math.sin(a), r * Math.cos(a), Math.PI + side * (Math.PI / 2 - a) * 0, 0];
  };
  const rot = (x: number, y: number): [number, number] => [x * Math.cos(-theta) - y * Math.sin(-theta), x * Math.sin(-theta) + y * Math.cos(-theta)];
  const [x0, y0, , wag] = pos(t);
  const [xa, ya] = pos(t + 0.02);
  const [rx, ry] = rot(x0, y0);
  const [rxa, rya] = rot(xa, ya);
  dancer.position.set(rx, ry, 0.036);
  dancer.rotation.z = Math.atan2(-(rxa - rx), rya - ry) + (wag ? 0.35 * Math.sin(t * 2 * Math.PI * 13) : 0);
  flap(dancer, t, wag ? 0.35 : 0.1);
  fol.forEach((b, i) => {
    const a = (i / fol.length) * Math.PI * 2 + 0.3;
    const r = run * 0.75 + 0.1 + 0.015 * Math.sin(t * 1.3 + i);
    const fx = Math.cos(a) * r, fy = Math.sin(a) * r * 1.2;
    b.position.set(fx, fy, 0.036);
    b.rotation.z = Math.atan2(-(rx - fx), ry - fy) + 0.1 * Math.sin(t * 3 + i);
    flap(b, t + i, 0.05);
  });
  // trail of the last ~1.6 s
  const pts: THREE.Vector3[] = [];
  for (let k = 40; k >= 0; k--) {
    const tt = t - k * 0.045;
    if (tt < 0) continue;
    const [px, py] = pos(tt);
    const [qx, qy] = rot(mode === "dance" ? px : 0 * px, py);
    pts.push(new THREE.Vector3(mode === "dance" ? qx : rot(0, py)[0], mode === "dance" ? qy : rot(0, py)[1], 0.055));
  }
  trail.geometry.dispose();
  trail.geometry = new THREE.BufferGeometry().setFromPoints(pts.length > 1 ? pts : [new THREE.Vector3(), new THREE.Vector3()]);
  const showA = mode === "angle" ? sm(0.6, 1.4, t) : 0;
  up.visible = dir.visible = arc.visible = sun.visible = showA > 0.01;
  if (showA > 0.01) {
    const L2 = 0.4 * showA;
    dir.geometry.dispose();
    dir.geometry = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0, 0.06), new THREE.Vector3(Math.sin(theta) * L2, Math.cos(theta) * L2, 0.06)]);
    const ap: THREE.Vector3[] = [];
    for (let i = 0; i <= 24; i++) { const a = (i / 24) * theta * showA; ap.push(new THREE.Vector3(Math.sin(a) * 0.14, Math.cos(a) * 0.14, 0.06)); }
    arc.geometry.dispose();
    arc.geometry = new THREE.BufferGeometry().setFromPoints(ap);
  }
  return <primitive object={g} />;
};

/** A bee flies from the hive to the flowers (near or far). Returns its position for the camera to follow. */
export const beeFlightPos = (t: number, D: number, far: boolean): THREE.Vector3 => {
  const u = sm(0.1, 0.95, t / D);
  const a = new THREE.Vector3(-2.1, 0.75, -0.3), b = far ? new THREE.Vector3(9, 0.55, -6) : new THREE.Vector3(3.2, 0.45, -1.4);
  const p = a.clone().lerp(b, u);
  p.y += 0.5 * Math.sin(u * Math.PI) + 0.05 * Math.sin(t * 7);
  p.z += 0.15 * Math.sin(t * 2.3);
  return p;
};
export const Flight: React.FC<ThingP> = ({ t, D, mode }) => {
  const bees = useMemo(() => Array.from({ length: 4 }, () => makeBee(1.6)), []);
  const far = mode === "far";
  bees.forEach((b, i) => {
    const p = beeFlightPos(t - i * 0.5, D, far);
    const q = beeFlightPos(t - i * 0.5 + 0.05, D, far);
    b.position.copy(p);
    b.lookAt(q);
    b.rotateX(Math.PI / 2);
    b.rotateY(Math.PI);   // back up, legs down
    b.visible = i === 0 || t - i * 0.5 > 0;
    flap(b, t + i, 1);
  });
  return <>{bees.map((b, i) => <primitive key={i} object={b} />)}</>;
};

// ---------------- al-Jazari's elephant clock (stylised): elephant + howdah tower + serpent + ball; cut-away tank
const brass = new THREE.MeshStandardMaterial({ color: "#c9a24a", metalness: 1, roughness: 0.28 });
export const elephantClock = (L: Lib): { g: THREE.Group; ball: THREE.Mesh; serpent: THREE.Group; top: THREE.Vector3; mouth: THREE.Vector3 } => {
  const g = new THREE.Group();
  const el = L.models.elephant ? prop(L, "elephant", 1.25, 0, 0, 0, 0) : bx(1.4, 1.1, 0.7, std("#7b6a58"));
  g.add(el);
  // howdah tower on the back
  const box = new THREE.Box3().setFromObject(el);
  const topY = box.max.y - 0.04;
  const tw = new THREE.Group();
  const teal = std("#1f6f78", { roughness: 0.4 });
  const ivory = std("#efe6d2", { roughness: 0.6 });
  tw.add(bx(0.62, 0.06, 0.42, brass, 0, 0, 0));
  for (const [x, z] of [[-0.26, -0.16], [0.26, -0.16], [-0.26, 0.16], [0.26, 0.16]]) {
    const c = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.5, 12), ivory);
    c.position.set(x, 0.31, z);
    tw.add(c);
  }
  tw.add(bx(0.66, 0.08, 0.46, teal, 0, 0.56, 0));
  const dome = new THREE.Mesh(new THREE.SphereGeometry(0.22, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2), brass);
  dome.position.y = 0.64;
  dome.scale.set(1, 1.25, 1);
  tw.add(dome);
  const fin = new THREE.Mesh(new THREE.SphereGeometry(0.03, 12, 8), brass);
  fin.position.y = 0.93;
  tw.add(fin);
  tw.position.set(0, topY, 0);
  g.add(tw);
  // serpent: a curved brass body coiling down the tower's side, open mouth facing up
  const serpent = new THREE.Group();
  const sc = new THREE.CatmullRomCurve3([new THREE.Vector3(0, 0, 0), new THREE.Vector3(0.08, 0.12, 0.02), new THREE.Vector3(0.02, 0.25, 0.05),
    new THREE.Vector3(-0.06, 0.36, 0.02), new THREE.Vector3(0.0, 0.46, 0.0)]);
  serpent.add(new THREE.Mesh(new THREE.TubeGeometry(sc, 50, 0.025, 12, false), std("#2f7a4a", { roughness: 0.35, metalness: 0.3 })));
  const head = new THREE.Mesh(new THREE.ConeGeometry(0.045, 0.09, 16, 1, true), std("#2f7a4a", { roughness: 0.35, metalness: 0.3, side: THREE.DoubleSide }));
  head.position.set(0, 0.5, 0);
  head.rotation.x = Math.PI;
  serpent.add(head);
  serpent.position.set(0.34, topY + 0.06, 0.0);
  g.add(serpent);
  const ball = new THREE.Mesh(new THREE.SphereGeometry(0.035, 20, 14), brass);
  shadow(g);
  g.add(ball);
  return { g, ball, serpent, top: new THREE.Vector3(0.1, topY + 0.95, 0), mouth: new THREE.Vector3(0.34, topY + 0.6, 0) };
};
export const Clock: React.FC<ThingP> = ({ L, t, D, mode, at }) => {
  const m = useMemo(() => elephantClock(L), [L]);
  m.g.position.set(...at);
  // release: the ball rolls off the top and drops into the serpent's mouth; the serpent tips under the weight
  const tr = mode === "release" ? D * 0.35 : 1e9;
  const u = sm(tr, tr + 0.9, t);
  const p = m.top.clone().lerp(m.mouth, u);
  p.y += 0.12 * Math.sin(Math.min(1, u) * Math.PI);
  m.ball.position.copy(p);
  m.serpent.rotation.z = -0.35 * sm(tr + 0.85, tr + 1.3, t);
  return <primitive object={m.g} />;
};

/** Cut-away tank: a bowl with a small hole floats; water jets in through the hole; the bowl fills and sinks. */
export const Tank: React.FC<ThingP> = ({ t, D, mode, at }) => {
  const m = useMemo(() => {
    const g = new THREE.Group();
    const glass = new THREE.MeshPhysicalMaterial({ color: "#d8ecf2", roughness: 0.05, transparent: true, opacity: 0.18, depthWrite: false, side: THREE.DoubleSide });
    const tank = new THREE.Mesh(new THREE.BoxGeometry(1.4, 1.1, 0.9), glass);
    tank.position.y = 0.55;
    const edges = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(1.4, 1.1, 0.9)), new THREE.LineBasicMaterial({ color: "#c9a24a" }));
    edges.position.y = 0.55;
    const water = new THREE.Mesh(new THREE.BoxGeometry(1.36, 0.7, 0.86), new THREE.MeshPhysicalMaterial({ color: "#2f86c4", roughness: 0.05, transparent: true,
      opacity: 0.55, emissive: "#0c3352", emissiveIntensity: 0.25, depthWrite: false }));
    water.position.y = 0.35;
    const prof = Array.from({ length: 13 }, (_, i) => { const a = (i / 12) * (Math.PI / 2); return new THREE.Vector2(0.03 + 0.3 * Math.sin(a), -0.2 * Math.cos(a)); });
    const bowl = new THREE.Group();
    const shell = new THREE.Mesh(new THREE.LatheGeometry(prof, 48), new THREE.MeshStandardMaterial({ color: "#b87333", metalness: 1, roughness: 0.3, side: THREE.DoubleSide }));
    shell.position.y = 0.2;
    const inner = new THREE.Mesh(new THREE.CircleGeometry(1, 40), new THREE.MeshStandardMaterial({ color: "#3a9ad9", roughness: 0.05, transparent: true, opacity: 0.85 }));
    inner.rotation.x = -Math.PI / 2;
    bowl.add(shell, inner);
    const jet: THREE.Mesh[] = [];
    const jm = new THREE.MeshStandardMaterial({ color: "#bfe6ff", emissive: "#2a6fa0", emissiveIntensity: 0.4, transparent: true, opacity: 0.8 });
    for (let i = 0; i < 10; i++) { const d = new THREE.Mesh(new THREE.SphereGeometry(0.012, 8, 6), jm); jet.push(d); bowl.add(d); }
    const string = new THREE.Line(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({ color: "#efe6d2" }));
    g.add(water, bowl, tank, edges, string);
    shadow(g, false, true);
    return { g, bowl, inner, jet, string };
  }, []);
  m.g.position.set(...at);
  const fill = mode === "sink" ? sm(0.2, D * 0.9, t) : 0.12 + 0.02 * Math.sin(t * 1.3);
  const bowlY = 0.7 - 0.05 - 0.42 * sm(0.45, 1.0, fill);   // floats at the surface, sinks once heavy
  m.bowl.position.set(0, bowlY + 0.01 * Math.sin(t * 2.2), 0);
  const lvl = fill * 0.16;
  const r = 0.03 + 0.3 * Math.sin(Math.acos(Math.max(0, Math.min(1, 1 - lvl / 0.2))));
  m.inner.position.y = 0.01 + lvl;
  m.inner.scale.setScalar(Math.max(0.03, r));
  m.jet.forEach((d, i) => {
    const ph = ((t * 1.6 + i / m.jet.length) % 1);
    d.position.set(0.01 * Math.sin(i * 3), 0.0 + ph * (0.02 + lvl), 0.01 * Math.cos(i * 2));
    d.visible = fill < 0.98;
    d.scale.setScalar(1 - ph * 0.6);
  });
  const top = new THREE.Vector3(0, 1.6, 0);
  m.string.geometry.dispose();
  m.string.geometry = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0.27, bowlY + 0.2, 0), top]);
  return <primitive object={m.g} />;
};

/** An open manuscript with an ink drawing of an elephant carrying a tower; one page turns at the start. */
const manuscript = (): THREE.CanvasTexture => canvasTex(1024, 768, (c) => {
  c.fillStyle = "#efe2c2"; c.fillRect(0, 0, 1024, 768);
  const g = c.createRadialGradient(512, 384, 200, 512, 384, 620); g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(1, "rgba(120,80,30,0.35)");
  c.fillStyle = g; c.fillRect(0, 0, 1024, 768);
  c.strokeStyle = "#8a2f1c"; c.lineWidth = 6; c.strokeRect(560, 60, 400, 640); c.strokeStyle = "#1f6f78"; c.lineWidth = 3; c.strokeRect(574, 74, 372, 612);
  // right page: elephant + tower drawing
  c.fillStyle = "#7b8d8f"; c.strokeStyle = "#2a1d12"; c.lineWidth = 4;
  c.beginPath(); c.ellipse(760, 520, 130, 80, 0, 0, Math.PI * 2); c.fill(); c.stroke();
  for (const x of [660, 700, 810, 850]) { c.fillRect(x, 560, 28, 90); c.strokeRect(x, 560, 28, 90); }
  c.beginPath(); c.ellipse(880, 470, 45, 55, 0, 0, Math.PI * 2); c.fill(); c.stroke();
  c.beginPath(); c.moveTo(915, 490); c.quadraticCurveTo(950, 560, 930, 640); c.lineWidth = 16; c.stroke(); c.lineWidth = 4;
  c.fillStyle = "#c9a24a"; c.fillRect(690, 330, 140, 110); c.strokeRect(690, 330, 140, 110);
  c.fillStyle = "#1f6f78"; c.beginPath(); c.arc(760, 330, 60, Math.PI, 0); c.fill(); c.stroke();
  c.fillStyle = "#2f7a4a"; c.beginPath(); c.moveTo(835, 440); c.quadraticCurveTo(880, 380, 850, 320); c.lineWidth = 10; c.strokeStyle = "#2f7a4a"; c.stroke();
  // left page: decorative geometric panel (no writing)
  c.strokeStyle = "#8a2f1c"; c.lineWidth = 6; c.strokeRect(64, 60, 400, 640);
  for (let i = 0; i < 6; i++) for (let j = 0; j < 9; j++) {
    c.strokeStyle = (i + j) % 2 ? "#1f6f78" : "#c9a24a"; c.lineWidth = 3;
    c.beginPath(); c.arc(124 + i * 56, 120 + j * 66, 22, 0, Math.PI * 2); c.stroke();
  }
});
export const Book: React.FC<ThingP> = ({ L, t, at }) => {
  const m = useMemo(() => {
    const g = new THREE.Group();
    g.add(prop(L, "table", 1.4, 0, 0, 0, 0, "x"));
    const tex = manuscript();
    const pages = new THREE.Mesh(new THREE.PlaneGeometry(0.8, 0.6, 32, 1), std("#ffffff", { map: tex, roughness: 0.85 }));
    const pos = pages.geometry.getAttribute("position") as THREE.BufferAttribute;
    for (let i = 0; i < pos.count; i++) { const x = pos.getX(i); pos.setZ(i, 0.04 * (1 - Math.cos((x / 0.4) * Math.PI))); }
    pages.geometry.computeVertexNormals();
    pages.rotation.x = -Math.PI / 2;
    const cover = bx(0.86, 0.025, 0.64, std("#5a2a1a", { roughness: 0.6 }), 0, 0, 0);
    const turn = new THREE.Mesh(new THREE.PlaneGeometry(0.4, 0.58), std("#efe2c2", { roughness: 0.85, side: THREE.DoubleSide }));
    turn.geometry.translate(0.2, 0, 0);
    turn.rotation.x = -Math.PI / 2;
    const top = new THREE.Box3().setFromObject(g.children[0]).max.y;
    const book = new THREE.Group();
    book.add(cover, pages, turn);
    pages.position.y = 0.03; turn.position.y = 0.045;
    book.position.y = top;
    book.rotation.y = 0.15;
    g.add(book);
    return { g: shadow(g) as THREE.Group, turn };
  }, [L]);
  m.g.position.set(...at);
  // the page lifts from the right and settles on the left
  const a = Math.PI * sm(0.3, 1.6, t);
  m.turn.rotation.set(-Math.PI / 2, 0, 0);
  m.turn.rotateY(-a);
  return <primitive object={m.g} />;
};

/** Wall screen: a big display whose text appears on its spoken word (reveal = scene time). */
export const Screen: React.FC<ThingP> = ({ t, at, text, reveal, accent }) => {
  const m = useMemo(() => {
    const tex = canvasTex(1024, 512, (c) => {
      const g = c.createLinearGradient(0, 0, 0, 512); g.addColorStop(0, "#14243f"); g.addColorStop(1, "#0b1424");
      c.fillStyle = g; c.fillRect(0, 0, 1024, 512);
      c.strokeStyle = "rgba(255,255,255,0.08)";
      for (let i = 0; i < 1024; i += 64) { c.beginPath(); c.moveTo(i, 0); c.lineTo(i, 512); c.stroke(); }
      // a portrait frame sees the middle ~60% of the screen: fit the text into 560 px of the 1024 px canvas
      let px = 150;
      c.font = `800 ${px}px Poppins, sans-serif`;
      while (px > 48 && c.measureText(text).width > 560) { px -= 6; c.font = `800 ${px}px Poppins, sans-serif`; }
      c.fillStyle = accent; c.textAlign = "center"; c.textBaseline = "middle";
      c.fillText(text, 512, 256);
    });
    const blank = canvasTex(1024, 512, (c) => {
      const g = c.createLinearGradient(0, 0, 0, 512); g.addColorStop(0, "#14243f"); g.addColorStop(1, "#0b1424");
      c.fillStyle = g; c.fillRect(0, 0, 1024, 512);
    });
    const mat2 = new THREE.MeshStandardMaterial({ color: "#000", emissive: "#ffffff", emissiveMap: blank, emissiveIntensity: 1.0 });
    const s = new THREE.Mesh(new THREE.PlaneGeometry(3.6, 1.8), mat2);
    const frame = bx(3.75, 1.95, 0.06, std("#1b1f26", { roughness: 0.4, metalness: 0.5 }), 0, -0.975, -0.04);
    const g = new THREE.Group();
    g.add(frame, s);
    return { g, mat2, tex, blank };
  }, [text, accent]);
  m.g.position.set(...at);
  m.mat2.emissiveMap = t >= reveal ? m.tex : m.blank;
  m.mat2.needsUpdate = true;
  return <primitive object={m.g} />;
};

/** A crowd walking along the set's lanes; `count` grows over the shot when mode = grow. */
export const useCrowd = (L: Lib, n: number, seed: number): CastMember[] => useMemo(() => {
  const who = ["man", "woman", "dress", "worker", "shopper", "presenter", "man", "woman"];
  return Array.from({ length: n }, (_, i) => {
    const w = CAST[who[(i + seed) % who.length]];
    const tint: Record<string, string> = { ...w.colors };
    const hue = ["#7a2e3a", "#2f5d7a", "#6b6b2f", "#4a3a6b", "#8a5a2a", "#2f6d5a"][(i * 5 + seed) % 6];
    for (const k of Object.keys(tint)) if (/Shirt|Orange|LimeGreen|Worker_Yellow/.test(k)) tint[k] = hue;
    // natural hair only (the dress model's hair material is called "Red")
    const hair = NATURAL_HAIR[(i * 3 + seed) % NATURAL_HAIR.length];
    if (w.model === "dress") tint.Red = hair; else if (w.model === "baker") { tint.Hair_Brown = hair; tint.Hair_Blond = hair; } else tint.Hair = hair;
    const A = filmic(makeActor(L.p3.glb[w.model], w.h * (0.96 + 0.06 * h1(i, seed)), tint));
    return { A, who: who[(i + seed) % who.length], action: "walk", idx: i };
  });
}, [L, n, seed]);
export const actCrowd = (crowd: CastMember[], lanes: [number, number][][], t: number, D: number, grow: boolean): void => {
  crowd.forEach((M, i) => {
    const lane = lanes[i % lanes.length];
    const [a, b] = [lane[0], lane[1]];
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const sp = 1.1 + 0.3 * h1(i, 4);
    const dur = len / sp;
    // spread walkers along the lane; with grow, walkers keep arriving from the edges during the shot
    const enter = grow ? (i / crowd.length) * D * 0.8 - dur * 0.35 : -h1(i, 6) * dur;
    const ry = Math.atan2(b[0] - a[0], b[1] - a[1]);
    const off = (Math.floor(i / lanes.length) % 3) * 0.5;
    poseActor(M.A, [{ t: enter, x: a[0], z: a[1] + off, ry }, { t: enter + dur, x: b[0], z: b[1] + off, ry }],
      [{ clip: CAST[M.who].model === "man" ? "Man_Walk" : "Walk", at: -10, offset: h1(i, 9) * 2 }], t);
    M.A.group.visible = t >= enter - 0.01;
  });
};

export { skClone };
