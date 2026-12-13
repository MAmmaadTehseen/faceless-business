// explain3d/look.tsx: the cinematic layer of the Explain3D library (3D sprint 1, 2026-12-11).
// - Hdri: a Poly Haven (CC0) HDRI as image-based light (PMREM), optionally as the visible sky
// - Key: one large soft-shadow key light aimed at the subject (+ a cool fill from the env)
// - Cine: post chain RenderPass -> GTAO (ambient occlusion, half size) -> depth of field (focus on the subject) ->
//   gentle bloom (half size) -> film grade (split tone, vignette, grain) -> OutputPass (tone map)
// - Cam: documentary camera moves (slow dolly, push-in, truck, orbit, crane, low push) around a subject point,
//   with a tiny deterministic float so nothing is ever locked off like a game camera.
import React, { useMemo } from "react";
import * as THREE from "three";
import { useFrame, useThree } from "@react-three/fiber";
import { UnrealBloomPass } from "three/examples/jsm/postprocessing/UnrealBloomPass.js";
import { ShaderPass } from "three/examples/jsm/postprocessing/ShaderPass.js";
import { OutputPass } from "three/examples/jsm/postprocessing/OutputPass.js";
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
    l.shadow.mapSize.set(1024, 1024);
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
  light.shadow.normalBias = Math.min(0.03, 0.006 * span);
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
const VS = "varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }";

// Depth of field from the beauty pass's own depth (no second scene render, so cut-out leaves and glass stay correct).
// Thin-lens circle of confusion; a golden-angle disc of taps; nearer blurred things may spill over, sharp things never
// bleed into the background.
const DOF = {
  uniforms: { tDiffuse: { value: null }, tDepth: { value: null as THREE.Texture | null }, focus: { value: 3 }, strength: { value: 0.02 }, maxR: { value: 0.012 },
    near: { value: 0.05 }, far: { value: 900 }, aspect: { value: 1080 / 1920 } },
  vertexShader: VS,
  fragmentShader: `
uniform sampler2D tDiffuse; uniform sampler2D tDepth; uniform float focus; uniform float strength; uniform float maxR; uniform float near; uniform float far;
uniform float aspect; varying vec2 vUv;
float z(vec2 uv){ float d = texture2D(tDepth, uv).x; return near * far / (far - d * (far - near)); }
float coc(float zz){ return clamp(strength * abs(zz - focus) / max(zz, 0.001), 0.0, maxR); }
float ign(vec2 p){ return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
void main(){
  float zc = z(vUv), cc = coc(zc);
  vec3 col = texture2D(tDiffuse, vUv).rgb; float tot = 1.0;
  float a0 = ign(gl_FragCoord.xy) * 6.2831853;
  for (int i = 0; i < 26; i++) {
    float r = sqrt((float(i) + 0.5) / 26.0) * maxR;
    float a = a0 + float(i) * 2.39996323;
    vec2 uv = vUv + vec2(cos(a) / aspect, sin(a)) * r;
    vec3 s = min(texture2D(tDiffuse, uv).rgb, vec3(12.0));
    float zs = z(uv), cs = coc(zs);
    if (zs > zc) cs = min(cs, cc * 2.0);
    float m = smoothstep(r - 0.0012, r + 0.0012, cs);
    col += mix(col / tot, s, m); tot += 1.0;
  }
  gl_FragColor = vec4(col / tot, 1.0);
}`,
};

const GRADE = {
  uniforms: { tDiffuse: { value: null }, time: { value: 0 }, warm: { value: 1 }, grain: { value: 1 }, vig: { value: 1 }, sat: { value: 0.96 }, con: { value: 0 } },
  vertexShader: VS,
  fragmentShader: `
uniform sampler2D tDiffuse; uniform float time; uniform float warm; uniform float grain; uniform float vig; uniform float sat; uniform float con; varying vec2 vUv;
float hs(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233))) * 43758.5453); }
vec3 shoulder(vec3 c){ vec3 k = 0.7 + 0.3 * (1.0 - exp(-(c - 0.7) / 0.3)); return mix(c, k, step(0.7, c)); }
void main(){
  vec3 c = texture2D(tDiffuse, vUv).rgb;
  if (any(isnan(c)) || any(isinf(c))) c = vec3(0.0);
  c = max(c, 0.0);
  float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
  c = mix(c * vec3(0.93, 0.99, 1.07), c * mix(vec3(1.0), vec3(1.06, 1.0, 0.92), warm), smoothstep(0.02, 0.5, l));
  c = max(mix(vec3(l), c, sat), 0.0);
  c = mix(c, c * c * (3.0 - 2.0 * min(c, 1.0)) * 1.12, con * step(c, vec3(1.0)));
  vec2 q = (vUv - 0.5) * vec2(0.85, 1.0);
  c *= 1.0 - smoothstep(0.2, 0.8, dot(q, q) * 1.6) * 0.3 * vig;
  float g = hs(floor(vUv * vec2(1080.0, 1920.0) / 1.6) + fract(time * 0.6180339) * 113.0) - 0.5;
  c += g * 0.035 * grain * (0.3 + 0.7 * sqrt(clamp(l, 0.0, 1.0)));
  gl_FragColor = vec4(c, 1.0);
}`,
};

/** Post targets: the scene renders once into a multisampled target with a readable depth texture; every later pass uses
 *  plain targets (full-screen passes on a multisampled buffer cost 4x on CPU WebGL). */
export const postTargets = (w: number, h: number, samples: number) => ({
  scene: new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, samples, depthTexture: new THREE.DepthTexture(w, h, THREE.UnsignedIntType) }),
  a: new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, depthBuffer: false }),
  b: new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, depthBuffer: false }),
});
export const halfBloom = (w: number, h: number, strength: number, radius: number, threshold: number): UnrealBloomPass => {
  const bp = new UnrealBloomPass(new THREE.Vector2(w / 2, h / 2), strength, radius, threshold);
  bp.setSize(Math.round(w / 2), Math.round(h / 2));
  return bp;
};
export const renderTo = (gl: THREE.WebGLRenderer, scene: THREE.Scene, camera: THREE.Camera, t: THREE.WebGLRenderTarget): void => {
  const prev = gl.getRenderTarget();
  gl.setRenderTarget(t);
  gl.clear();
  gl.render(scene, camera);
  gl.setRenderTarget(prev);
};

export type PostOpts = { focus: number; blur?: number; bloom?: number; threshold?: number; warm?: number; ao?: boolean;
  aoRadius?: number; grain?: number; sat?: number; con?: number };

/** Post chain, built for CPU WebGL (round 4): ONE scene render per frame. Ambient occlusion (half resolution) and depth
 *  of field both read the beauty pass's depth buffer instead of rendering the scene again; bloom runs at half size. */
export const Cine: React.FC<{ frame: number; o: PostOpts }> = ({ frame, o }) => {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  const size = useThree((s) => s.size);
  const useAo = o.ao !== false;
  const comp = useMemo(() => {
    const pr = gl.getPixelRatio();
    const w = Math.round(size.width * pr), h = Math.round(size.height * pr);
    const t = postTargets(w, h, 4);
    const depth = t.scene.depthTexture as THREE.DepthTexture;
    let ao: GTAOPass | null = null;
    if (useAo) {
      const aw = Math.round(w / 2), ah = Math.round(h / 2);
      ao = new GTAOPass(scene, camera, aw, ah, { depthTexture: depth } as never);
      ao.setSize(aw, ah);
      ao.output = GTAOPass.OUTPUT.Default;
      ao.blendIntensity = 0.9;
      ao.updateGtaoMaterial({ radius: 0.35, distanceExponent: 1.5, thickness: 1.0, scale: 1.0, samples: 8 });
      ao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 5, rings: 2, samples: 6 });
    }
    const dof = new ShaderPass(DOF);
    dof.uniforms.tDepth.value = depth;
    const bp = halfBloom(w, h, 0.25, 0.55, 1.2);
    const gp = new ShaderPass(GRADE);
    const out = new OutputPass();
    out.renderToScreen = true;
    return { t, dof, bp, gp, ao, out };
  }, [gl, scene, camera, size.width, size.height, useAo]);
  const u = comp.dof.uniforms;
  u.focus.value = o.focus;
  u.strength.value = 0.016 * (o.blur ?? 1);
  u.near.value = camera.near;
  u.far.value = camera.far;
  if (comp.ao) comp.ao.updateGtaoMaterial({ radius: o.aoRadius ?? 0.35 });
  comp.bp.strength = o.bloom ?? 0.22;
  comp.bp.threshold = o.threshold ?? 1.2;
  const g = comp.gp.uniforms;
  g.time.value = frame;
  g.warm.value = o.warm ?? 1;
  g.grain.value = o.grain ?? 1;
  g.sat.value = o.sat ?? 0.96;
  g.con.value = o.con ?? 0;
  useFrame(() => {
    const { scene: S, a, b } = comp.t;
    renderTo(gl, scene, camera, S);
    let cur = S;
    if (comp.ao) { comp.ao.render(gl, a, S, 0, false); cur = a; }
    comp.dof.render(gl, b, cur, 0, false);
    comp.bp.render(gl, a, b, 0, false);          // adds the bloom onto b
    comp.gp.render(gl, a, b, 0, false);
    comp.out.render(gl, b, a, 0, false);         // tone map + sRGB to the canvas
  }, 1);
  return null;
};
