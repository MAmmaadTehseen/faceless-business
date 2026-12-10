// launch3d/util.ts: deterministic helpers for the real-motion 3D shot library (Launch3D, 2026-12-11).
// Every value is a pure function of the frame, so any frame renders the same in any tab (Remotion renders out of order).
import * as THREE from "three";
import { useEffect, useState } from "react";
import { cancelRender, continueRender, delayRender, staticFile } from "remotion";

export const FPSR = 30;
export const clamp = (x: number, a: number, b: number): number => Math.min(b, Math.max(a, x));
export const sat = (x: number): number => clamp(x, 0, 1);
export const mixn = (a: number, b: number, t: number): number => a + (b - a) * t;
export const smooth = (a: number, b: number, x: number): number => {
  const t = sat((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};
export const easeInOut = (t: number): number => {
  const x = sat(t);
  return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
};
export const easeOut = (t: number): number => 1 - Math.pow(1 - sat(t), 3);
export const easeIn = (t: number): number => Math.pow(sat(t), 2);

/** Hash in [0,1) from an integer index and a seed. */
export const h1 = (i: number, s = 0): number => {
  const x = Math.sin(i * 127.1 + s * 311.7 + 0.5) * 43758.5453;
  return x - Math.floor(x);
};
/** Smooth 1D value noise in [-1,1]. */
export const n1 = (t: number, s = 0): number => {
  const i = Math.floor(t), f = t - i, u = f * f * (3 - 2 * f);
  return (mixn(h1(i, s), h1(i + 1, s), u)) * 2 - 1;
};
/** Camera shake offsets (x, y in metres-ish units scaled by amp; roll in radians). */
export const shake = (t: number, amp: number, seed = 1): [number, number, number] => [
  amp * (n1(t * 17, seed) * 0.7 + n1(t * 41, seed + 3) * 0.3),
  amp * (n1(t * 19, seed + 7) * 0.7 + n1(t * 37, seed + 11) * 0.3),
  amp * 0.02 * n1(t * 13, seed + 17),
];

export type V3 = [number, number, number];
export const v3 = (x: number, y: number, z: number): V3 => [x, y, z];
export const add = (a: V3, b: V3): V3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
export const scl = (a: V3, k: number): V3 => [a[0] * k, a[1] * k, a[2] * k];
export const vlerp = (a: V3, b: V3, t: number): V3 => [mixn(a[0], b[0], t), mixn(a[1], b[1], t), mixn(a[2], b[2], t)];
export const norm = (a: V3): V3 => {
  const l = Math.hypot(a[0], a[1], a[2]) || 1;
  return [a[0] / l, a[1] / l, a[2] / l];
};

/** Seeded PRNG (mulberry32) for building textures once. */
export const rng = (seed: number) => {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
};

// ------------------------------------------------------------------ textures
const cache = new Map<string, THREE.Texture>();

/** Load a texture from motion/public once per tab; blocks the render until it is ready. */
export const useTex = (src: string, srgb = false): THREE.Texture | null => {
  const key = `${src}|${srgb}`;
  const [tex, setTex] = useState<THREE.Texture | null>(() => cache.get(key) ?? null);
  const [handle] = useState(() => (cache.has(key) ? null : delayRender(`texture ${src}`, { timeoutInMilliseconds: 120000 })));
  useEffect(() => {
    if (tex || handle === null) return;
    new THREE.TextureLoader().load(
      staticFile(src),
      (t) => {
        if (srgb) t.colorSpace = THREE.SRGBColorSpace;
        t.wrapS = THREE.RepeatWrapping;
        t.wrapT = THREE.ClampToEdgeWrapping;
        t.anisotropy = 4;
        t.needsUpdate = true;
        cache.set(key, t);
        setTex(t);
        continueRender(handle);
      },
      undefined,
      (e) => cancelRender(new Error(`texture ${src} failed: ${String(e)}`)),
    );
  }, [tex, handle, src, key, srgb]);
  return tex;
};

const canvasCache = new Map<string, THREE.CanvasTexture>();
export const canvasTex = (key: string, w: number, h: number, draw: (g: CanvasRenderingContext2D, w: number, h: number) => void,
  opts: { repeat?: boolean; srgb?: boolean } = {}): THREE.CanvasTexture => {
  const hit = canvasCache.get(key);
  if (hit) return hit;
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  const g = c.getContext("2d")!;
  draw(g, w, h);
  const t = new THREE.CanvasTexture(c);
  if (opts.repeat) { t.wrapS = THREE.RepeatWrapping; t.wrapT = THREE.RepeatWrapping; }
  if (opts.srgb) t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  t.needsUpdate = true;
  canvasCache.set(key, t);
  return t;
};

/** Soft billowing puff (smoke/steam), white RGB with a lumpy alpha and slight self-shading. */
export const puffTex = (): THREE.CanvasTexture => canvasTex("puff", 256, 256, (g, w, h) => {
  const r = rng(7);
  g.clearRect(0, 0, w, h);
  for (let i = 0; i < 46; i++) {
    const a = r() * Math.PI * 2, d = Math.pow(r(), 0.7) * w * 0.26;
    const x = w / 2 + Math.cos(a) * d, y = h / 2 + Math.sin(a) * d;
    const rad = w * (0.1 + r() * 0.16);
    const shade = Math.round(205 + 50 * (1 - (y / h)) * r());
    const gr = g.createRadialGradient(x - rad * 0.2, y - rad * 0.25, rad * 0.1, x, y, rad);
    gr.addColorStop(0, `rgba(${shade},${shade},${shade},0.55)`);
    gr.addColorStop(0.6, `rgba(${shade - 25},${shade - 25},${shade - 25},0.28)`);
    gr.addColorStop(1, "rgba(160,160,160,0)");
    g.fillStyle = gr;
    g.beginPath();
    g.arc(x, y, rad, 0, Math.PI * 2);
    g.fill();
  }
  // round off the square: radial mask
  const img = g.getImageData(0, 0, w, h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const dx = (x - w / 2) / (w / 2), dy = (y - h / 2) / (h / 2);
    const m = sat(1.25 - Math.sqrt(dx * dx + dy * dy) * 1.25);
    img.data[(y * w + x) * 4 + 3] *= m;
  }
  g.putImageData(img, 0, 0);
});

/** Radial glow: white core, soft falloff. */
export const glowTex = (): THREE.CanvasTexture => canvasTex("glow", 128, 128, (g, w, h) => {
  const gr = g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
  gr.addColorStop(0, "rgba(255,255,255,1)");
  gr.addColorStop(0.18, "rgba(255,255,255,0.75)");
  gr.addColorStop(0.45, "rgba(255,255,255,0.22)");
  gr.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = gr;
  g.fillRect(0, 0, w, h);
});

/** Tileable crater relief (grey heights, 0.5 = flat) for close lunar views. */
export const craterTex = (): THREE.CanvasTexture => canvasTex("craters", 512, 512, (g, w, h) => {
  const r = rng(42);
  g.fillStyle = "rgb(128,128,128)";
  g.fillRect(0, 0, w, h);
  const crater = (x: number, y: number, rad: number) => {
    for (const ox of [-w, 0, w]) for (const oy of [-h, 0, h]) {
      const cx = x + ox, cy = y + oy;
      if (cx + rad * 1.4 < 0 || cx - rad * 1.4 > w || cy + rad * 1.4 < 0 || cy - rad * 1.4 > h) continue;
      const gr = g.createRadialGradient(cx, cy, 0, cx, cy, rad * 1.35);
      gr.addColorStop(0, "rgba(70,70,70,0.9)");
      gr.addColorStop(0.55, "rgba(95,95,95,0.7)");
      gr.addColorStop(0.72, "rgba(200,200,200,0.85)");
      gr.addColorStop(0.82, "rgba(150,150,150,0.4)");
      gr.addColorStop(1, "rgba(128,128,128,0)");
      g.fillStyle = gr;
      g.beginPath();
      g.arc(cx, cy, rad * 1.35, 0, Math.PI * 2);
      g.fill();
    }
  };
  for (let i = 0; i < 520; i++) crater(r() * w, r() * h, 2 + Math.pow(r(), 3.2) * 46);
}, { repeat: true });

/** Scrubland ground colour for the Florida launch-site shots. */
export const groundTex = (): THREE.CanvasTexture => canvasTex("ground", 512, 512, (g, w, h) => {
  const r = rng(3);
  g.fillStyle = "rgb(118,122,86)";
  g.fillRect(0, 0, w, h);
  for (let i = 0; i < 900; i++) {
    const x = r() * w, y = r() * h, rad = 4 + r() * 30;
    const k = r();
    g.fillStyle = k < 0.45 ? `rgba(84,98,58,${0.25 + r() * 0.3})` : k < 0.8 ? `rgba(150,140,104,${0.2 + r() * 0.3})` : `rgba(60,72,52,${0.3})`;
    g.beginPath();
    g.ellipse(x, y, rad, rad * (0.4 + r()), r() * 3, 0, Math.PI * 2);
    g.fill();
  }
}, { repeat: true, srgb: true });
