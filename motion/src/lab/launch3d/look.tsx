// launch3d/look.tsx: the "cinematic" layer (polish round, 2026-12-11): image-based lighting from a per-shot sky,
// a soft-shadow sun that follows the subject, and post-processing (bloom, highlight roll-off, split-tone grade,
// vignette, film grain). Shaders in fx.tsx output LINEAR colour so the composer's OutputPass encodes everything once.
import React, { useMemo } from "react";
import * as THREE from "three";
import { useFrame, useThree } from "@react-three/fiber";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/examples/jsm/postprocessing/UnrealBloomPass.js";
import { ShaderPass } from "three/examples/jsm/postprocessing/ShaderPass.js";
import { OutputPass } from "three/examples/jsm/postprocessing/OutputPass.js";
import { V3 } from "./util";

// ------------------------------------------------------------------ environment light (PMREM of a gradient sky)
const envCache = new WeakMap<THREE.WebGLRenderer, Map<string, THREE.Texture>>();

export const Env: React.FC<{ top: V3; hor: V3; bottom: V3; sun: V3; sunCol?: V3; intensity?: number }> = ({
  top, hor, bottom, sun, sunCol = [6, 5.5, 5], intensity = 0.6,
}) => {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  const key = JSON.stringify([top, hor, bottom, sun, sunCol]);
  let m = envCache.get(gl);
  if (!m) { m = new Map(); envCache.set(gl, m); }
  let tex = m.get(key);
  if (!tex) {
    const sc = new THREE.Scene();
    const geo = new THREE.SphereGeometry(10, 48, 24);
    const col = new Float32Array(geo.attributes.position.count * 3);
    for (let i = 0; i < geo.attributes.position.count; i++) {
      const y = geo.attributes.position.getY(i) / 10;
      const c = y > 0 ? top.map((v, k) => hor[k] + (v - hor[k]) * Math.pow(y, 0.6)) : bottom.map((v, k) => hor[k] + (v - hor[k]) * Math.min(1, -y * 3));
      col.set(c, i * 3);
    }
    geo.setAttribute("color", new THREE.BufferAttribute(col, 3));
    sc.add(new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide })));
    const sunM = new THREE.Mesh(new THREE.SphereGeometry(0.9, 16, 8), new THREE.MeshBasicMaterial({ color: new THREE.Color(...sunCol) }));
    sunM.position.set(sun[0] * 8, sun[1] * 8, sun[2] * 8);
    sc.add(sunM);
    const pm = new THREE.PMREMGenerator(gl);
    tex = pm.fromScene(sc, 0.03).texture;
    pm.dispose();
    m.set(key, tex);
  }
  scene.environment = tex;
  scene.environmentIntensity = intensity;
  return null;
};

// ------------------------------------------------------------------ soft-shadow sun aimed at the subject
export const ShadowSun: React.FC<{ dir: V3; target: V3; intensity: number; color?: string; size?: number; map?: number }> = ({
  dir, target, intensity, color = "#FFF4E6", size = 60, map = 1024,
}) => {
  const light = useMemo(() => {
    const l = new THREE.DirectionalLight();
    l.castShadow = true;
    l.shadow.mapSize.set(map, map);
    l.shadow.bias = -0.0004;
    l.shadow.normalBias = 0.05;
    l.shadow.radius = 3;
    return l;
  }, [map]);
  const d = size * 3;
  light.position.set(target[0] + dir[0] * d, target[1] + dir[1] * d, target[2] + dir[2] * d);
  light.target.position.set(...target);
  light.target.updateMatrixWorld();
  light.intensity = intensity;
  light.color.set(color);
  const c = light.shadow.camera;
  c.left = -size; c.right = size; c.top = size; c.bottom = -size; c.near = 1; c.far = d * 2;
  c.updateProjectionMatrix();
  return (
    <>
      <primitive object={light} />
      <primitive object={light.target} />
    </>
  );
};

// ------------------------------------------------------------------ post: bloom + grade + grain
const GRADE = {
  uniforms: { tDiffuse: { value: null }, time: { value: 0 }, warm: { value: 1 } },
  vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
  fragmentShader: `
uniform sampler2D tDiffuse; uniform float time; uniform float warm; varying vec2 vUv;
float hs(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233))) * 43758.5453); }
vec3 shoulder(vec3 c){ vec3 k = 0.62 + 0.38 * (1.0 - exp(-(c - 0.62) / 0.38)); return mix(c, k, step(0.62, c)); }
void main(){
  vec3 c = texture2D(tDiffuse, vUv).rgb;
  if (any(isnan(c)) || any(isinf(c))) c = vec3(0.0);
  c = shoulder(max(c, 0.0));
  float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
  // split tone: cool shadows, warm highlights; slight saturation lift
  c = mix(c * vec3(0.9, 0.98, 1.1), c * mix(vec3(1.0), vec3(1.07, 1.0, 0.9), warm), smoothstep(0.02, 0.45, l));
  c = max(mix(vec3(l), c, 1.08), 0.0);
  // gentle toe so blacks are inky but not crushed
  c = c * c / (c + 0.0015);
  vec2 q = (vUv - 0.5) * vec2(0.85, 1.0);
  c *= 1.0 - smoothstep(0.18, 0.75, dot(q, q) * 1.6) * 0.45;
  float g = hs(floor(vUv * vec2(1080.0, 1920.0) / 1.5) + fract(time * 0.6180339) * 113.0) - 0.5;
  c += g * 0.03 * (0.25 + 0.75 * sqrt(clamp(l, 0.0, 1.0))) * 0.35;
  gl_FragColor = vec4(c, 1.0);
}`,
};

export const Post: React.FC<{ frame: number; bloom?: number; threshold?: number; warm?: number }> = ({ frame, bloom = 0.55, threshold = 1.15, warm = 1 }) => {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  const camera = useThree((s) => s.camera);
  const size = useThree((s) => s.size);
  const comp = useMemo(() => {
    const w = size.width, h = size.height;
    const rt = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, samples: 2 });
    const c = new EffectComposer(gl, rt);
    c.setPixelRatio(gl.getPixelRatio());
    c.setSize(w, h);
    c.addPass(new RenderPass(scene, camera));
    const bp = new UnrealBloomPass(new THREE.Vector2(w, h), bloom, 0.6, threshold);
    c.addPass(bp);
    const gp = new ShaderPass(GRADE);
    c.addPass(gp);
    c.addPass(new OutputPass());
    return { c, bp, gp };
  }, [gl, scene, camera, size.width, size.height]); // eslint-disable-line react-hooks/exhaustive-deps
  comp.bp.strength = bloom;
  comp.bp.threshold = threshold;
  comp.gp.uniforms.time.value = frame;
  comp.gp.uniforms.warm.value = warm;
  useFrame(() => { comp.c.render(); }, 1);
  return null;
};
