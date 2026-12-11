// explain3d/look.tsx: the cinematic layer of the Explain3D library (3D sprint 1, 2026-12-11).
// - Hdri: a Poly Haven (CC0) HDRI as image-based light (PMREM), optionally as the visible sky
// - Key: one large soft-shadow key light aimed at the subject (+ a cool fill from the env)
// - Cine: post chain RenderPass -> GTAO (ambient occlusion) -> Bokeh (depth of field, focus on the subject) ->
//   gentle bloom -> film grade (highlight shoulder, split tone, vignette, grain) -> OutputPass
// - Cam: documentary camera moves (slow dolly, push-in, truck, orbit, crane, low push) around a subject point,
//   with a tiny deterministic float so nothing is ever locked off like a game camera.
import React, { useMemo } from "react";
import * as THREE from "three";
import { useFrame, useThree } from "@react-three/fiber";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/examples/jsm/postprocessing/UnrealBloomPass.js";
import { ShaderPass } from "three/examples/jsm/postprocessing/ShaderPass.js";
import { OutputPass } from "three/examples/jsm/postprocessing/OutputPass.js";
import { BokehPass } from "three/examples/jsm/postprocessing/BokehPass.js";
import { GTAOPass } from "three/examples/jsm/postprocessing/GTAOPass.js";

export type V3 = [number, number, number];
const sat = (x: number) => Math.min(1, Math.max(0, x));
export const ease = (t: number): number => {
  const x = sat(t);
  return x * x * (3 - 2 * x);
};
const n1 = (t: number, s = 0): number => {
  const h = (i: number) => {
    const x = Math.sin(i * 127.1 + s * 311.7 + 0.5) * 43758.5453;
    return x - Math.floor(x);
  };
  const i = Math.floor(t), f = t - i, u = f * f * (3 - 2 * f);
  return (h(i) + (h(i + 1) - h(i)) * u) * 2 - 1;
};

// ------------------------------------------------------------------ image-based light
const pmCache = new WeakMap<THREE.WebGLRenderer, Map<THREE.Texture, THREE.Texture>>();
export const Hdri: React.FC<{ tex: THREE.Texture | null; intensity?: number; background?: boolean; bgIntensity?: number; rotY?: number; blur?: number }> = ({
  tex, intensity = 1, background = false, bgIntensity = 1, rotY = 0, blur = 0.02,
}) => {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  if (!tex) return null;
  let m = pmCache.get(gl);
  if (!m) { m = new Map(); pmCache.set(gl, m); }
  let env = m.get(tex);
  if (!env) {
    const pm = new THREE.PMREMGenerator(gl);
    env = pm.fromEquirectangular(tex).texture;
    pm.dispose();
    m.set(tex, env);
  }
  scene.environment = env;
  scene.environmentIntensity = intensity;
  scene.environmentRotation.set(0, rotY, 0);
  if (background) {
    scene.background = tex;
    scene.backgroundIntensity = bgIntensity;
    scene.backgroundBlurriness = blur;
    scene.backgroundRotation.set(0, rotY, 0);
  }
  return null;
};

// ------------------------------------------------------------------ soft key light that follows the subject
export const Key: React.FC<{ dir: V3; target: V3; intensity: number; color?: string; span?: number; radius?: number }> = ({
  dir, target, intensity, color = "#fff2e0", span = 6, radius = 6,
}) => {
  const light = useMemo(() => {
    const l = new THREE.DirectionalLight();
    l.castShadow = true;
    l.shadow.mapSize.set(2048, 2048);
    l.shadow.bias = -0.0003;
    l.shadow.normalBias = 0.03;
    return l;
  }, []);
  const d = 30;
  const k = Math.hypot(...dir) || 1;
  light.position.set(target[0] + (dir[0] / k) * d, target[1] + (dir[1] / k) * d, target[2] + (dir[2] / k) * d);
  light.target.position.set(...target);
  light.target.updateMatrixWorld();
  light.intensity = intensity;
  light.color.set(color);
  light.shadow.radius = radius;
  const c = light.shadow.camera;
  c.left = -span; c.right = span; c.top = span; c.bottom = -span; c.near = 1; c.far = d * 2 + span;
  c.updateProjectionMatrix();
  return (
    <>
      <primitive object={light} />
      <primitive object={light.target} />
    </>
  );
};

// ------------------------------------------------------------------ camera moves
export type CamSpec = {
  move: string;          // dolly_in | push_in | truck | orbit | crane | low | wide | follow | static
  at: V3;                // subject point (also the focus point)
  dist: number;          // distance at the start of the move
  height: number;        // camera height above the subject point
  az: number;            // azimuth in degrees (0 = from +z, the front)
  fov?: number;
  side?: 1 | -1;         // direction of lateral moves
  track?: V3;            // follow: subject end point (the subject moves from `at` to `track`)
};
export type CamOut = { pos: THREE.Vector3; look: THREE.Vector3; fov: number; focus: number };

export const camAt = (c: CamSpec, u: number, tSec: number, seed = 1): CamOut => {
  const p = ease(u);
  const side = c.side ?? 1;
  let dist = c.dist, h = c.height, az = c.az, fov = c.fov ?? 38;
  const at = new THREE.Vector3(...c.at);
  let lift = 0, lat = 0;
  switch (c.move) {
    case "dolly_in": dist = c.dist * (1 - 0.22 * p); break;
    case "push_in": dist = c.dist * (1 - 0.12 * p); fov = (c.fov ?? 38) * (1 - 0.16 * p); break;
    case "truck": lat = side * (p - 0.5) * c.dist * 0.45; break;
    case "orbit": az = c.az + side * 24 * (p - 0.5); break;
    case "crane": h = c.height + (p - 0.5) * c.dist * 0.5; lift = -0.15 * (p - 0.5); break;
    case "low": h = Math.min(c.height, -0.45 * (1 - 0.2 * p)) ; dist = c.dist * (1 - 0.15 * p); break;
    case "wide": dist = c.dist * (1.06 - 0.08 * p); az = c.az + side * 6 * (p - 0.5); break;
    case "follow": {
      if (c.track) at.lerp(new THREE.Vector3(...c.track), u);
      az = c.az + side * 10 * (p - 0.5);
      break;
    }
    default: break;
  }
  const a = (az * Math.PI) / 180;
  const fwd = new THREE.Vector3(Math.sin(a), 0, Math.cos(a));
  const right = new THREE.Vector3(Math.cos(a), 0, -Math.sin(a));
  const pos = at.clone().addScaledVector(fwd, dist).addScaledVector(right, lat);
  pos.y += h;
  // documentary float: a few millimetres of slow drift
  pos.x += 0.012 * n1(tSec * 0.6, seed);
  pos.y += 0.01 * n1(tSec * 0.5, seed + 3);
  const look = at.clone().addScaledVector(right, lat * 0.35);
  look.y += lift;
  return { pos, look, fov, focus: pos.distanceTo(at) };
};

export const CamRig: React.FC<{ c: CamOut }> = ({ c }) => {
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  camera.position.copy(c.pos);
  camera.up.set(0, 1, 0);
  camera.lookAt(c.look);
  camera.fov = c.fov;
  camera.near = 0.05;
  camera.far = 900;
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld();
  return null;
};

// ------------------------------------------------------------------ post
const GRADE = {
  uniforms: { tDiffuse: { value: null }, time: { value: 0 }, warm: { value: 1 }, grain: { value: 1 }, vig: { value: 1 }, lift: { value: 0 } },
  vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
  fragmentShader: `
uniform sampler2D tDiffuse; uniform float time; uniform float warm; uniform float grain; uniform float vig; uniform float lift; varying vec2 vUv;
float hs(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233))) * 43758.5453); }
vec3 shoulder(vec3 c){ vec3 k = 0.7 + 0.3 * (1.0 - exp(-(c - 0.7) / 0.3)); return mix(c, k, step(0.7, c)); }
void main(){
  vec3 c = texture2D(tDiffuse, vUv).rgb;
  if (any(isnan(c)) || any(isinf(c))) c = vec3(0.0);
  c = max(c, 0.0);
  float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
  c = mix(c * vec3(0.93, 0.99, 1.07), c * mix(vec3(1.0), vec3(1.06, 1.0, 0.92), warm), smoothstep(0.02, 0.5, l));
  c = max(mix(vec3(l), c, 0.96), 0.0);
  c = c + lift * (1.0 - c) * 0.04;
  vec2 q = (vUv - 0.5) * vec2(0.85, 1.0);
  c *= 1.0 - smoothstep(0.2, 0.8, dot(q, q) * 1.6) * 0.38 * vig;
  float g = hs(floor(vUv * vec2(1080.0, 1920.0) / 1.6) + fract(time * 0.6180339) * 113.0) - 0.5;
  c += g * 0.045 * grain * (0.3 + 0.7 * sqrt(clamp(l, 0.0, 1.0)));
  gl_FragColor = vec4(c, 1.0);
}`,
};

export type PostOpts = { focus: number; aperture?: number; maxblur?: number; bloom?: number; threshold?: number; warm?: number; ao?: boolean;
  aoRadius?: number; grain?: number; level?: number };

export const Cine: React.FC<{ frame: number; o: PostOpts }> = ({ frame, o }) => {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  const camera = useThree((s) => s.camera);
  const size = useThree((s) => s.size);
  const level = o.level ?? 2;           // debug: 0 = no post, 1 = bloom + grade, 2 = + depth of field (+ AO)
  const useAo = o.ao !== false && level >= 2;
  const comp = useMemo(() => {
    const w = size.width, h = size.height;
    const rt = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, samples: 4 });
    const c = new EffectComposer(gl, rt);
    c.setPixelRatio(1);
    c.setSize(w, h);
    c.addPass(new RenderPass(scene, camera));
    let ao: GTAOPass | null = null;
    if (useAo) {
      ao = new GTAOPass(scene, camera, w, h);
      ao.output = GTAOPass.OUTPUT.Default;
      ao.blendIntensity = 0.85;
      ao.updateGtaoMaterial({ radius: 0.35, distanceExponent: 1.5, thickness: 1.0, scale: 1.0, samples: 12 });
      ao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 6, rings: 2, samples: 8 });
      c.addPass(ao);
    }
    const bokeh = new BokehPass(scene, camera, { focus: 3, aperture: 0.002, maxblur: 0.008 });
    if (level >= 2) c.addPass(bokeh);
    const bp = new UnrealBloomPass(new THREE.Vector2(w, h), 0.25, 0.55, 1.2);
    c.addPass(bp);
    const gp = new ShaderPass(GRADE);
    c.addPass(gp);
    c.addPass(new OutputPass());
    return { c, bokeh, bp, gp, ao };
  }, [gl, scene, camera, size.width, size.height, useAo, level]);
  const u = (comp.bokeh as unknown as { uniforms: Record<string, { value: number }> }).uniforms;
  u.focus.value = o.focus;
  u.aperture.value = o.aperture ?? 0.0022;
  u.maxblur.value = o.maxblur ?? 0.009;
  if (comp.ao) comp.ao.updateGtaoMaterial({ radius: o.aoRadius ?? 0.35 });
  comp.bp.strength = o.bloom ?? 0.22;
  comp.bp.threshold = o.threshold ?? 1.2;
  comp.gp.uniforms.time.value = frame;
  comp.gp.uniforms.warm.value = o.warm ?? 1;
  comp.gp.uniforms.grain.value = o.grain ?? 1;
  useFrame(() => { if (level > 0) comp.c.render(); else gl.render(scene, camera); }, 1);
  return null;
};
