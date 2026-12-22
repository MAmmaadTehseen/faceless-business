// hindi3d/gecko.ts: a house gecko built in code (2026-12-22). No downloaded model.
// The animal lives in its own flat frame: +x forward, +y away from the surface it clings to, +z its right side.
// Whoever uses it turns that frame onto a wall, a window or a ceiling. Every pose is a pure function of the numbers
// passed to set(): the renderer draws frames in any order.
//   body   one lofted skin (rings along the spine) with a painted hide; it bends as the animal walks
//   legs   two bones each, solved from shoulder to a foot that stays planted while the body moves on
//   feet   five spread toes with pads; the underside of each pad carries the striped lamellae
import * as THREE from "three";
import { canvasTex, h1, sat, sm, std } from "../explain3d/lib";
import { aim, ball, rod } from "../explain3d/bits";

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const TAU = Math.PI * 2;
export const LEN = 2.0;            // snout to tail tip
export const STRIDE = 0.42;        // ground covered by one foot cycle
const DUTY = 0.6;                  // share of the cycle a foot is planted
const HIP = 0.47, SHOULDER = 0.205;
/** d values at which all four feet are planted */
export const restAt = (k: number) => STRIDE * (k + 0.05);

// s, half width, half height, height of the centre above the surface
const PROF: [number, number, number, number][] = [
  [0.0, 0.002, 0.002, 0.085], [0.014, 0.046, 0.03, 0.088], [0.032, 0.078, 0.048, 0.093], [0.065, 0.106, 0.068, 0.1], [0.105, 0.1, 0.068, 0.1],
  [0.145, 0.07, 0.054, 0.092], [0.2, 0.1, 0.068, 0.088], [0.33, 0.13, 0.08, 0.086], [0.46, 0.096, 0.068, 0.084],
  [0.53, 0.076, 0.058, 0.07], [0.75, 0.044, 0.038, 0.046], [1.0, 0.004, 0.004, 0.012],
];
const prof = (s: number): [number, number, number] => {
  let i = 0;
  while (i < PROF.length - 2 && s > PROF[i + 1][0]) i++;
  const a = PROF[i], b = PROF[i + 1], u = sat((s - a[0]) / (b[0] - a[0])), k = i === 0 ? Math.sqrt(u) : (1 - Math.cos(u * Math.PI)) / 2;   // the snout is round, not a point
  return [(a[1] + (b[1] - a[1]) * k) * 1.15, (a[2] + (b[2] - a[2]) * k) * 1.08, a[3] + (b[3] - a[3]) * k];   // a little stockier than life: it reads on a phone
};

export type Pose = {
  d: number;            // distance walked along +x
  vt: number;           // clock, for breathing and small life
  wave?: number;        // 0..1 how much the body snakes (1 while walking)
  headYaw?: number;     // + turns the head to its right
  headPitch?: number;   // + lifts the snout off the surface
  tailCurl?: number;    // + bends the tail to its right
  tailSway?: number;    // 0..1 slow idle sway
  free?: number[];      // per foot (FL, FR, HL, HR) 0..1: 1 = let go, the leg hangs loose
  squash?: number;      // 0..1 presses the body flat (holding a load)
};

const hideTex = () => canvasTex(256, 1024, (c) => {
  // u (x) goes round the body: 0.25 is the back, 0.75 the belly. v (y) runs snout to tail.
  c.fillStyle = "#efdccb"; c.fillRect(0, 0, 256, 1024);
  const g = c.createLinearGradient(0, 0, 256, 0);
  g.addColorStop(0.0, "rgba(214,180,150,0)"); g.addColorStop(0.07, "rgba(214,180,150,1)"); g.addColorStop(0.25, "rgba(190,150,118,1)");
  g.addColorStop(0.43, "rgba(214,180,150,1)"); g.addColorStop(0.5, "rgba(214,180,150,0)");
  c.fillStyle = g; c.fillRect(0, 0, 256, 1024);
  for (let i = 0; i < 260; i++) {     // darker blotches on the back
    const x = 20 + 96 * h1(i, 1), y = 1024 * h1(i, 2), r = 5 + 13 * h1(i, 3);
    c.fillStyle = `rgba(110,78,58,${0.16 + 0.22 * h1(i, 4)})`;
    c.beginPath(); c.ellipse(x, y, r * 0.7, r * 1.5, h1(i, 5) * 3, 0, TAU); c.fill();
  }
  for (let i = 0; i < 900; i++) {     // pale grains
    c.fillStyle = `rgba(250,236,214,${0.25 + 0.35 * h1(i, 7)})`;
    c.beginPath(); c.arc(8 + 120 * h1(i, 8), 1024 * h1(i, 9), 1 + 1.6 * h1(i, 10), 0, TAU); c.fill();
  }
  for (let i = 0; i < 9; i++) {       // faint rings on the tail
    c.fillStyle = "rgba(120,86,64,0.22)"; c.fillRect(0, 560 + i * 50, 128, 14);
  }
  for (let y = 40; y < 1000; y += 9) { c.fillStyle = "rgba(170,120,100,0.10)"; c.fillRect(134, y, 116, 1.6); }   // rows of belly scales
  c.save(); c.translate(192, 350); c.scale(1, 4.6);                         // pink of the belly showing through, no hard edge
  const bg = c.createRadialGradient(0, 0, 4, 0, 0, 56); bg.addColorStop(0, "rgba(232,150,150,0.34)"); bg.addColorStop(1, "rgba(232,150,150,0)");
  c.fillStyle = bg; c.beginPath(); c.arc(0, 0, 56, 0, TAU); c.fill(); c.restore();
  c.save(); c.translate(192, 96); c.scale(1, 1.5);                          // a yellowish throat
  const th = c.createRadialGradient(0, 0, 2, 0, 0, 50); th.addColorStop(0, "rgba(240,214,150,0.4)"); th.addColorStop(1, "rgba(240,214,150,0)");
  c.fillStyle = th; c.beginPath(); c.arc(0, 0, 50, 0, TAU); c.fill(); c.restore();
});
const grainTex = () => { const t = canvasTex(128, 128, (c) => { const im = c.createImageData(128, 128); for (let i = 0; i < 128 * 128; i++) { const v = 120 + Math.floor(h1(i, 31) * 135); im.data[i * 4] = im.data[i * 4 + 1] = im.data[i * 4 + 2] = v; im.data[i * 4 + 3] = 255; } c.putImageData(im, 0, 0); }); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(6, 22); t.colorSpace = THREE.NoColorSpace; return t; };
const eyeTex = () => canvasTex(256, 128, (c) => {
  // the pupil sits at u = 0.25 (the +z side of a sphere)
  c.fillStyle = "#3a2a16"; c.fillRect(0, 0, 256, 128);
  const g = c.createRadialGradient(64, 64, 4, 64, 64, 60);
  g.addColorStop(0, "#e8c45a"); g.addColorStop(0.55, "#c9973a"); g.addColorStop(1, "#5a3c18");
  c.fillStyle = g; c.beginPath(); c.ellipse(64, 64, 58, 58, 0, 0, TAU); c.fill();
  for (let i = 0; i < 70; i++) { c.strokeStyle = `rgba(90,56,20,${0.25 + 0.3 * h1(i, 3)})`; c.lineWidth = 1; const a = h1(i, 1) * TAU; c.beginPath(); c.moveTo(64 + Math.cos(a) * 10, 64 + Math.sin(a) * 14); c.lineTo(64 + Math.cos(a) * 54, 64 + Math.sin(a) * 54); c.stroke(); }
  c.fillStyle = "#050505"; c.beginPath(); c.ellipse(64, 64, 7, 40, 0, 0, TAU); c.fill();
});
/** the underside of a toe pad: pale cross stripes (lamellae) with a split down the middle */
export const soleTex = () => canvasTex(256, 128, (c) => {
  c.clearRect(0, 0, 256, 128);
  c.fillStyle = "#f8ebe2"; c.beginPath(); c.ellipse(140, 64, 108, 56, 0, 0, TAU); c.fill();
  c.globalCompositeOperation = "source-atop";
  for (let i = 0; i < 17; i++) { c.fillStyle = "#e2b6a8"; c.beginPath(); c.ellipse(34 + i * 13, 64, 3.2, 70, 0, 0, TAU); c.fill(); c.fillStyle = "rgba(255,250,246,0.9)"; c.fillRect(38 + i * 13, 0, 2, 128); }
  c.fillStyle = "#d39c8e"; c.fillRect(30, 61.5, 226, 5);
  c.globalCompositeOperation = "source-over";
});

const NS = 60, NR = 16;
type Leg = { side: number; s: number; phase: number; front: boolean; up: THREE.Mesh; low: THREE.Mesh; knee: THREE.Mesh; sh: THREE.Mesh; foot: THREE.Group; l1: number; l2: number };

export const makeGecko = () => {
  const g = new THREE.Group();
  const skin = new THREE.MeshPhysicalMaterial({ map: hideTex(), bumpMap: grainTex(), bumpScale: 0.6, roughness: 0.62, sheen: 0.5, sheenRoughness: 0.5, sheenColor: new THREE.Color("#ffd9c4") });
  const limb = std("#cfa98a", { roughness: 0.65 }), padTop = std("#dcc0a8", { roughness: 0.6 }), lidM = std("#b98f6e", { roughness: 0.6 });
  // ---- the skin
  const geo = new THREE.BufferGeometry();
  const pos = new Float32Array((NS + 1) * (NR + 1) * 3), uv = new Float32Array((NS + 1) * (NR + 1) * 2), idx: number[] = [];
  for (let i = 0; i <= NS; i++) for (let j = 0; j <= NR; j++) { uv[(i * (NR + 1) + j) * 2] = j / NR; uv[(i * (NR + 1) + j) * 2 + 1] = 1 - i / NS; }
  for (let i = 0; i < NS; i++) for (let j = 0; j < NR; j++) { const a = i * (NR + 1) + j, b = a + NR + 1; idx.push(a, b, a + 1, b, b + 1, a + 1); }
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3)); geo.setAttribute("uv", new THREE.BufferAttribute(uv, 2)); geo.setIndex(idx);
  const body = new THREE.Mesh(geo, skin); body.castShadow = true; body.receiveShadow = true; body.frustumCulled = false; g.add(body);
  // ---- eyes
  const eyeM = new THREE.MeshPhysicalMaterial({ map: eyeTex(), roughness: 0.08, clearcoat: 1, clearcoatRoughness: 0.03 });
  const eyes = [-1, 1].map((side) => { const e = ball(0.043, eyeM, 0, 0, 0, 24); e.castShadow = false; g.add(e); return { e, side }; });
  const lids = [-1, 1].map((side) => { const l = new THREE.Mesh(new THREE.SphereGeometry(0.048, 20, 12, 0, TAU, 0, 0.95), lidM); l.castShadow = false; g.add(l); return { l, side }; });
  // ---- legs and feet
  const sole = new THREE.MeshStandardMaterial({ map: soleTex(), alphaTest: 0.4, side: THREE.DoubleSide, roughness: 0.5 });
  const mkFoot = (side: number, front: boolean) => {
    const f = new THREE.Group(), palm = ball(0.03, limb, 0, 0.014, 0, 14); palm.scale.set(1, 0.5, 1); f.add(palm);
    const ang = [-1.25, -0.62, 0, 0.62, 1.25], len = [0.072, 0.088, 0.094, 0.088, 0.076];
    ang.forEach((a, i) => {
      const t = new THREE.Group(), L = len[i] * (front ? 1 : 1.12); t.rotation.y = -a;
      t.add(rod(V(0.015, 0.012, 0), V(L * 0.55, 0.011, 0), 0.008, limb, 0.011, 8));
      const pad = ball(1, padTop, L * 0.78, 0.0095, 0, 14); pad.scale.set(L * 0.42, 0.008, 0.021); t.add(pad);
      const d = new THREE.Mesh(new THREE.PlaneGeometry(L * 0.92, 0.046), sole); d.rotation.x = Math.PI / 2; d.position.set(L * 0.74, 0.0012, 0); d.renderOrder = 2; t.add(d);
      f.add(t);
    });
    void side; g.add(f); return f;
  };
  const legs: Leg[] = [[-1, SHOULDER, 0, true], [1, SHOULDER, 0.5, true], [-1, HIP, 0.5, false], [1, HIP, 0, false]].map(([side, s, phase, front]) => {
    const fr = front as boolean, l1 = fr ? 0.17 : 0.2, l2 = fr ? 0.16 : 0.19;
    const up = rod(V(), V(0, 1, 0), 0.038, limb, 0.029, 12), low = rod(V(), V(0, 1, 0), 0.029, limb, 0.019, 12), knee = ball(0.0295, limb, 0, 0, 0, 14), sh = ball(0.035, limb, 0, 0, 0, 14);
    g.add(up, low, knee, sh);
    return { side: side as number, s: s as number, phase: phase as number, front: fr, up, low, knee, sh, foot: mkFoot(side as number, fr), l1, l2 };
  });

  const sp: THREE.Vector3[] = Array.from({ length: NS + 1 }, () => V());
  const tan = V(), lat = V(), nor = V(), tmp = V();
  /** centre of the spine at s for this pose (the flat frame) */
  const spine = (s: number, p: Pose, out: THREE.Vector3) => {
    const [, , cy] = prof(s), w = p.wave ?? 0, cyc = p.d / STRIDE;
    const x = p.d + (HIP - s) * LEN;
    let z = w * (0.012 + 0.03 * sm(0.15, 0.5, s) + 0.07 * sm(0.5, 1, s)) * Math.sin(TAU * cyc - TAU * 1.1 * s + 0.6);
    let y = cy * (1 - 0.22 * (p.squash ?? 0));
    const tl = sat((s - 0.5) / 0.5);
    z += (p.tailCurl ?? 0) * tl * tl * 0.55 + (p.tailSway ?? 0) * 0.1 * Math.pow(tl, 1.5) * Math.sin(p.vt * 1.5 - s * 5);
    const hd = sm(0.2, 0.05, s), xn = (HIP - 0.19) * LEN;     // the head swings from the neck
    z += Math.tan(p.headYaw ?? 0) * ((HIP - s) * LEN - xn) * hd * (s < 0.19 ? 1 : 0);
    y += Math.tan(p.headPitch ?? 0) * Math.max(0, (HIP - s) * LEN - xn) * hd;
    return out.set(x, y, z);
  };
  const set = (p: Pose) => {
    const breath = 1 + 0.035 * Math.sin(p.vt * 2.6);
    for (let i = 0; i <= NS; i++) spine(i / NS, p, sp[i]);
    for (let i = 0; i <= NS; i++) {
      const s = i / NS, [rz, ry] = prof(s), c = sp[i];
      tan.copy(sp[Math.min(NS, i + 1)]).sub(sp[Math.max(0, i - 1)]).normalize();     // points to the tail
      lat.set(-tan.z, 0, tan.x).normalize();                                          // the animal's right
      nor.crossVectors(tan, lat).normalize(); if (nor.y < 0) nor.negate();
      const br = s > 0.2 && s < 0.46 ? breath : 1, fl = 1 + 0.3 * (p.squash ?? 0);
      for (let j = 0; j <= NR; j++) {
        const a = (j / NR) * TAU, cs = Math.cos(a), sn = Math.sin(a);
        const w = rz * br * fl * (sn < 0 ? 1 + 0.12 * -sn : 1), h = ry * (sn < 0 ? 0.62 : 1) * (sn > 0 ? br : 1);
        const o = (i * (NR + 1) + j) * 3;
        pos[o] = c.x + lat.x * cs * w + nor.x * sn * h; pos[o + 1] = Math.max(0.004, c.y + lat.y * cs * w + nor.y * sn * h); pos[o + 2] = c.z + lat.z * cs * w + nor.z * sn * h;
      }
    }
    geo.attributes.position.needsUpdate = true; geo.computeVertexNormals();
    // seam: the first and last vertex of each ring share a place, so they must share a normal
    const nm = geo.attributes.normal as THREE.BufferAttribute;
    for (let i = 0; i <= NS; i++) { const a = i * (NR + 1), b = a + NR; tmp.set(nm.getX(a) + nm.getX(b), nm.getY(a) + nm.getY(b), nm.getZ(a) + nm.getZ(b)).normalize(); nm.setXYZ(a, tmp.x, tmp.y, tmp.z); nm.setXYZ(b, tmp.x, tmp.y, tmp.z); }
    // eyes ride on the head
    const hs = 0.072, hc = spine(hs, p, V()), hb = spine(hs + 0.03, p, V()), ht = hc.clone().sub(hb).normalize(), hl = V(-ht.z, 0, ht.x);
    const yaw = Math.atan2(-ht.z, ht.x);
    eyes.forEach(({ e, side }) => { e.position.copy(hc).addScaledVector(hl, side * 0.094).add(V(0, 0.047, 0)); e.rotation.set(side * -0.35, yaw + (side > 0 ? 0.3 : Math.PI - 0.3), 0); });
    lids.forEach(({ l, side }) => { l.position.copy(hc).addScaledVector(hl, side * 0.09).add(V(0, 0.05, 0)).addScaledVector(ht, -0.008); l.rotation.set(side * 0.5, yaw, 0); });
    // legs
    legs.forEach((L, k) => {
      const c = spine(L.s, p, V()), cb = spine(L.s + 0.02, p, V()), t = c.clone().sub(cb).normalize(), r = V(-t.z, 0, t.x);
      const A = c.clone().addScaledVector(r, L.side * prof(L.s)[0] * 0.86); A.y = 0.076; L.sh.position.copy(A);   // the shoulder sits at the edge of the body, not under the belly
      const cyc = p.d / STRIDE + L.phase, n = Math.floor(cyc), f = cyc - n, u = sat((f - DUTY) / (1 - DUTY)), sw = u * u * (3 - 2 * u);
      const rest = (HIP - L.s) * LEN + (L.front ? 0.1 : 0.03);
      const F = V(STRIDE * (n + sw - L.phase) + rest + (DUTY * STRIDE) / 2, 0.016 + (f > DUTY ? 0.06 * Math.sin(Math.PI * u) : 0), L.side * (L.front ? 0.26 : 0.275));
      const fr = sat(p.free?.[k] ?? 0);
      if (fr > 0) { const hang = A.clone().add(V((L.front ? 0.08 : -0.06) + 0.03 * Math.sin(p.vt * 9 + k * 2), 0.19 + 0.03 * Math.sin(p.vt * 7 + k), L.side * (0.13 + 0.03 * Math.cos(p.vt * 8 + k)))); F.lerp(hang, fr); }
      const D = Math.min(L.l1 + L.l2 - 0.004, Math.max(0.05, A.distanceTo(F))), dir = F.clone().sub(A).normalize();
      const a = (L.l1 * L.l1 - L.l2 * L.l2 + D * D) / (2 * D), h = Math.sqrt(Math.max(0, L.l1 * L.l1 - a * a));
      const pole = V(L.front ? -0.25 : 0.35, 1, L.side * 0.45); pole.addScaledVector(dir, -pole.dot(dir)).normalize();
      const K = A.clone().addScaledVector(dir, a).addScaledVector(pole, h), E = A.clone().addScaledVector(dir, D);
      aim(L.up, A, K); aim(L.low, K, E); L.knee.position.copy(K);
      L.foot.position.set(E.x, Math.max(0, E.y - 0.016), E.z);
      L.foot.rotation.set(0, -L.side * (L.front ? 0.45 : 1.0) + yawOf(t), fr * L.side * 0.5);
    });
  };
  const yawOf = (t: THREE.Vector3) => Math.atan2(-t.z, t.x);
  /** where the middle of the body is (flat frame), to aim a camera */
  const mid = (p: Pose) => spine(0.3, p, V());
  const head = (p: Pose) => spine(0.07, p, V());
  return { g, set, mid, head, legs };
};
export type Gecko = ReturnType<typeof makeGecko>;

/** Stand the flat frame on a surface: origin o, forward f (in the surface), n pointing out of the surface. */
export const stickTo = (g: THREE.Object3D, o: THREE.Vector3, f: THREE.Vector3, n: THREE.Vector3) => {
  const F = f.clone().normalize(), N = n.clone().normalize(), R = F.clone().cross(N);
  g.matrixAutoUpdate = false; g.matrix.makeBasis(F, N, R).setPosition(o); g.matrixWorldNeedsUpdate = true;
};
/** a point of the flat frame in the world, after stickTo */
export const toWorld = (g: THREE.Object3D, p: THREE.Vector3) => p.clone().applyMatrix4(g.matrix);
/** the turn that stickTo gives, as a quaternion: to tumble from one surface to another */
export const basisQ = (f: THREE.Vector3, n: THREE.Vector3) => { const F = f.clone().normalize(), N = n.clone().normalize(); return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(F, N, F.clone().cross(N))); };
export const stickQ = (g: THREE.Object3D, o: THREE.Vector3, q: THREE.Quaternion) => { g.matrixAutoUpdate = false; g.matrix.compose(o, q, new THREE.Vector3(1, 1, 1)); g.matrixWorldNeedsUpdate = true; };
