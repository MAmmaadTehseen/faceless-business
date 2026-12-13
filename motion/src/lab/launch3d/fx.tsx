// launch3d/fx.tsx: particles, exhaust plumes, skies, the analytic planet/moon backdrop and the ocean.
// All shaders take plain uniforms set every frame from the shot's pure-function timeline.
import React, { useMemo } from "react";
import * as THREE from "three";
import { useThree } from "@react-three/fiber";
import { V3 } from "./util";

// ------------------------------------------------------------------ camera-facing particles
export type Part = { p: V3; s: number; c: V3; a: number; r?: number };

const BB_VS = `
attribute vec3 center; attribute vec2 corner; attribute float size; attribute vec4 pcolor; attribute float rot;
varying vec2 vUv; varying vec4 vColor; varying vec2 vQ;
void main(){
  vec4 mv = modelViewMatrix * vec4(center, 1.0);
  float c = cos(rot), s = sin(rot);
  vec2 q = vec2(c*corner.x - s*corner.y, s*corner.x + c*corner.y);
  mv.xy += q * size;
  gl_Position = projectionMatrix * mv;
  vUv = corner * 0.5 + 0.5; vColor = pcolor; vQ = q;
}`;
const BB_FS = `
uniform sampler2D map; uniform vec3 lightV; uniform float shade; varying vec2 vUv; varying vec4 vColor; varying vec2 vQ;
void main(){
  vec4 t = texture2D(map, vUv);
  float a = vColor.a * t.a;
  if (a < 0.004) discard;
  // each puff lit like a soft sphere: bright towards the sun, shadowed away from it
  vec3 n = vec3(vQ, sqrt(max(0.0, 1.0 - dot(vQ, vQ))));
  float dif = mix(1.0, 0.42 + 0.78 * max(dot(n, lightV), 0.0) + 0.12 * (1.0 - n.z), shade);
  gl_FragColor = vec4(vColor.rgb * t.rgb * dif, a);
  if (any(isnan(gl_FragColor)) || any(isinf(gl_FragColor))) gl_FragColor = vec4(0.0, 0.0, 0.0, gl_FragColor.a == gl_FragColor.a ? gl_FragColor.a : 0.0);
  gl_FragColor.rgb = min(pow(max(gl_FragColor.rgb, vec3(0.0)), vec3(2.2)), vec3(64.0));
}`;

/** Up to `cap` billboards; sorted back-to-front when not additive. Positions are world space. */
export const Billboards: React.FC<{ parts: Part[]; cap: number; map: THREE.Texture; additive?: boolean; cam?: V3; order?: number;
  light?: V3; shade?: number }> = ({ parts, cap, map, additive = false, cam, order = 0, light, shade = 0 }) => {
  const camera = useThree((st) => st.camera);
  const geo = useMemo(() => {
    const g = new THREE.BufferGeometry();
    const corner = new Float32Array(cap * 8);
    const idx = new Uint32Array(cap * 6);
    for (let i = 0; i < cap; i++) {
      corner.set([-1, -1, 1, -1, 1, 1, -1, 1], i * 8);
      idx.set([i * 4, i * 4 + 1, i * 4 + 2, i * 4, i * 4 + 2, i * 4 + 3], i * 6);
    }
    g.setAttribute("corner", new THREE.BufferAttribute(corner, 2));
    g.setAttribute("center", new THREE.BufferAttribute(new Float32Array(cap * 12), 3));
    g.setAttribute("size", new THREE.BufferAttribute(new Float32Array(cap * 4), 1));
    g.setAttribute("pcolor", new THREE.BufferAttribute(new Float32Array(cap * 16), 4));
    g.setAttribute("rot", new THREE.BufferAttribute(new Float32Array(cap * 4), 1));
    // three needs a position attribute for bounds; frustum culling is off anyway
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(cap * 12), 3));
    g.setIndex(new THREE.BufferAttribute(idx, 1));
    return g;
  }, [cap]);
  const mat = useMemo(() => new THREE.ShaderMaterial({
    vertexShader: BB_VS, fragmentShader: BB_FS, uniforms: { map: { value: map }, lightV: { value: new THREE.Vector3(0, 0, 1) }, shade: { value: 0 } }, transparent: true, depthWrite: false,
    blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending,
  }), [map, additive]);
  mat.uniforms.shade.value = light ? shade : 0;
  if (light) mat.uniforms.lightV.value.set(...light).normalize().transformDirection(camera.matrixWorldInverse);
  let list = parts.length > cap ? parts.slice(0, cap) : parts;
  if (!additive && cam) {
    const d = (q: Part) => (q.p[0] - cam[0]) ** 2 + (q.p[1] - cam[1]) ** 2 + (q.p[2] - cam[2]) ** 2;
    list = [...list].sort((a, b) => d(b) - d(a));
  }
  const C = geo.getAttribute("center") as THREE.BufferAttribute;
  const S = geo.getAttribute("size") as THREE.BufferAttribute;
  const K = geo.getAttribute("pcolor") as THREE.BufferAttribute;
  const R = geo.getAttribute("rot") as THREE.BufferAttribute;
  list.forEach((q, i) => {
    for (let k = 0; k < 4; k++) {
      const j = i * 4 + k;
      C.setXYZ(j, q.p[0], q.p[1], q.p[2]);
      S.setX(j, q.s);
      K.setXYZW(j, q.c[0], q.c[1], q.c[2], q.a);
      R.setX(j, q.r ?? 0);
    }
  });
  C.needsUpdate = S.needsUpdate = K.needsUpdate = R.needsUpdate = true;
  geo.setDrawRange(0, list.length * 6);
  return <mesh geometry={geo} material={mat} frustumCulled={false} renderOrder={order} />;
};

// ------------------------------------------------------------------ exhaust plume (additive cone, nozzle at the top)
const PL_VS = `
varying float vY; varying float vU; varying float vF;
void main(){
  vY = 1.0 - uv.y; vU = uv.x;
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  vec3 n = normalize(normalMatrix * normal);
  vF = abs(dot(n, normalize(-mv.xyz)));
  gl_Position = projectionMatrix * mv;
}`;
const PL_FS = `
uniform vec3 cCore; uniform vec3 cTail; uniform float power; uniform float t; uniform float dark; uniform float tailFade;
varying float vY; varying float vU; varying float vF;
float hs(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233))) * 43758.5453); }
float vn(vec2 p){ vec2 i=floor(p), f=fract(p); vec2 u=f*f*(3.0-2.0*f);
  return mix(mix(hs(i),hs(i+vec2(1,0)),u.x), mix(hs(i+vec2(0,1)),hs(i+vec2(1,1)),u.x), u.y); }
void main(){
  float n = vn(vec2(vU*9.0, vY*7.0 - t*26.0)) * 0.6 + vn(vec2(vU*23.0, vY*19.0 - t*61.0)) * 0.4;
  float body = pow(vF, 0.8) * (1.0 - smoothstep(tailFade, 1.0, vY));
  float soot = 1.0 - dark * (1.0 - smoothstep(0.0, 0.07, vY)) * 0.85;
  float a = power * body * (0.55 + 0.75 * n) * soot;
  vec3 col = mix(cCore, cTail, smoothstep(0.0, 0.85, vY + 0.15 * (n - 0.5)));
  gl_FragColor = vec4(col * a, a);
  if (any(isnan(gl_FragColor)) || any(isinf(gl_FragColor))) gl_FragColor = vec4(0.0, 0.0, 0.0, gl_FragColor.a == gl_FragColor.a ? gl_FragColor.a : 0.0);
  gl_FragColor.rgb = min(pow(max(gl_FragColor.rgb, vec3(0.0)), vec3(2.2)), vec3(64.0));
}`;

/** Cone from the nozzle (y=0) down to y=-len, widening from r0 to r1. Lives in the parent's local space. */
export const Plume: React.FC<{ pos: V3; r0: number; r1: number; len: number; power: number; t: number; core: V3; tail: V3;
  dark?: number; tailFade?: number; seg?: number }> = ({ pos, r0, r1, len, power, t, core, tail, dark = 0, tailFade = 0.35, seg = 24 }) => {
  const geo = useMemo(() => new THREE.CylinderGeometry(r0, r1, len, seg, 12, true), [r0, r1, len, seg]);
  const mat = useMemo(() => new THREE.ShaderMaterial({
    vertexShader: PL_VS, fragmentShader: PL_FS, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
    uniforms: { cCore: { value: new THREE.Color() }, cTail: { value: new THREE.Color() }, power: { value: 0 }, t: { value: 0 },
      dark: { value: 0 }, tailFade: { value: 0.35 } },
  }), []);
  mat.uniforms.cCore.value.setRGB(core[0], core[1], core[2]);
  mat.uniforms.cTail.value.setRGB(tail[0], tail[1], tail[2]);
  mat.uniforms.power.value = power;
  mat.uniforms.t.value = t;
  mat.uniforms.dark.value = dark;
  mat.uniforms.tailFade.value = tailFade;
  if (power <= 0.001) return null;
  return <mesh geometry={geo} material={mat} position={[pos[0], pos[1] - len / 2, pos[2]]} frustumCulled={false} renderOrder={5} />;
};

// ------------------------------------------------------------------ sky gradient dome (ground shots)
const SKY_VS = `varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position,1.0); vW = w.xyz - cameraPosition;
  gl_Position = projectionMatrix * viewMatrix * w; }`;
const SKY_FS = `
uniform vec3 top; uniform vec3 hor; uniform vec3 low; uniform vec3 sunDir; uniform vec3 sunCol; uniform float sunSize;
varying vec3 vW;
void main(){
  vec3 d = normalize(vW);
  float y = d.y;
  vec3 c = y > 0.0 ? mix(hor, top, pow(clamp(y, 0.0, 1.0), 0.55)) : mix(hor, low, clamp(-y * 6.0, 0.0, 1.0));
  float s = max(dot(d, normalize(sunDir)), 0.0);
  c += sunCol * (pow(s, 6.0) * 0.35 + pow(s, 90.0) * 0.8 + smoothstep(1.0 - sunSize, 1.0, s) * 2.0);
  gl_FragColor = vec4(c, 1.0);
  if (any(isnan(gl_FragColor)) || any(isinf(gl_FragColor))) gl_FragColor = vec4(0.0, 0.0, 0.0, gl_FragColor.a == gl_FragColor.a ? gl_FragColor.a : 0.0);
  gl_FragColor.rgb = min(pow(max(gl_FragColor.rgb, vec3(0.0)), vec3(2.2)), vec3(64.0));
}`;

export const SkyDome: React.FC<{ top: V3; hor: V3; low: V3; sunDir: V3; sunCol?: V3; sunSize?: number; radius?: number; center: V3 }> = ({
  top, hor, low, sunDir, sunCol = [1, 0.85, 0.6], sunSize = 0.0004, radius = 9000, center,
}) => {
  const mat = useMemo(() => new THREE.ShaderMaterial({
    vertexShader: SKY_VS, fragmentShader: SKY_FS, side: THREE.BackSide, depthWrite: false,
    uniforms: { top: { value: new THREE.Color() }, hor: { value: new THREE.Color() }, low: { value: new THREE.Color() },
      sunDir: { value: new THREE.Vector3() }, sunCol: { value: new THREE.Color() }, sunSize: { value: 0 } },
  }), []);
  mat.uniforms.top.value.setRGB(...top);
  mat.uniforms.hor.value.setRGB(...hor);
  mat.uniforms.low.value.setRGB(...low);
  mat.uniforms.sunDir.value.set(...sunDir);
  mat.uniforms.sunCol.value.setRGB(...sunCol);
  mat.uniforms.sunSize.value = sunSize;
  return (
    <mesh position={center} material={mat} renderOrder={-10} frustumCulled={false}>
      <sphereGeometry args={[radius, 48, 24]} />
    </mesh>
  );
};

// ------------------------------------------------------------------ analytic space backdrop: up to two bodies + stars
// Bodies are ray-traced per pixel (exact at any distance or zoom), so a 110 m rocket and a 6,371 km Earth share a frame
// without depth-buffer trouble. Body centres are given in km RELATIVE TO THE CAMERA, in world axes.
const SP_FS = `
uniform vec3 cA; uniform float rA; uniform mat3 rotA; uniform sampler2D texA; uniform sampler2D cloudA; uniform float atmoA; uniform float onA;
uniform vec3 cB; uniform float rB; uniform mat3 rotB; uniform sampler2D texB; uniform sampler2D hgtB; uniform sampler2D detB; uniform float onB;
uniform float bumpB; uniform float detScale; uniform float detAmt;
uniform sampler2D patchC; uniform sampler2D patchH; uniform vec4 patchR; uniform float patchOn; uniform float patchBump; uniform vec2 patchPx;
uniform vec3 sunDir; uniform float stars; uniform float starScale; uniform float exposure; uniform float earthshine;
varying vec3 vW;
const float PI = 3.14159265;
float hs3(vec3 p){ return fract(sin(dot(p, vec3(127.1,311.7,74.7))) * 43758.5453); }
vec2 sph(vec3 n){ return vec2(atan(n.z, -n.x) / (2.0*PI) + 0.5, asin(clamp(n.y,-1.0,1.0)) / PI + 0.5); }
vec4 tex(sampler2D s, vec2 uv){
  vec2 uv2 = vec2(fract(uv.x + 0.5) - 0.5, uv.y);
  vec2 dx = dFdx(uv), dy = dFdy(uv), dx2 = dFdx(uv2), dy2 = dFdy(uv2);
  if (abs(dx.x) + abs(dy.x) > abs(dx2.x) + abs(dy2.x)) { dx = dx2; dy = dy2; }
  return textureGrad(s, uv, dx, dy);
}
float hit(vec3 d, vec3 c, float r){
  float b = dot(d, c); float q = dot(c, c) - r*r; float det = b*b - q;
  if (det < 0.0) return -1.0; float t = b - sqrt(det); return t > 0.0 ? t : -1.0;
}
void main(){
  vec3 d = normalize(vW);
  vec3 col = vec3(0.0);
  // stars
  if (stars > 0.0) {
    vec3 p = d * starScale; vec3 cell = floor(p); vec3 f = fract(p) - 0.5;
    float h = hs3(cell);
    if (h > 0.985) {
      vec3 o = vec3(hs3(cell+1.3), hs3(cell+2.7), hs3(cell+4.1)) - 0.5;
      float dd = length((f - o * 0.6));
      float b = smoothstep(0.09, 0.0, dd) * (0.35 + 0.65 * pow((h - 0.985) / 0.015, 3.0));
      col += vec3(0.85, 0.9, 1.0) * b * stars;
    }
  }
  float tA = onA > 0.5 ? hit(d, cA, rA) : -1.0;
  float tB = onB > 0.5 ? hit(d, cB, rB) : -1.0;
  vec3 L = normalize(sunDir);
  // atmosphere limb glow of body A (outside its disk)
  if (onA > 0.5 && atmoA > 0.0) {
    float b = dot(d, cA);
    if (b > 0.0) {
      float dmin = sqrt(max(dot(cA,cA) - b*b, 0.0));
      float hgt = (dmin - rA) / rA;
      vec3 pc = normalize(d * b - cA);
      float lit = smoothstep(-0.35, 0.35, dot(pc, L));
      if (tA < 0.0 && hgt > 0.0) col += vec3(0.32, 0.6, 1.0) * exp(-hgt * 95.0) * lit * atmoA * 1.6
                                   + vec3(1.0, 0.45, 0.2) * exp(-hgt * 160.0) * smoothstep(0.25, 0.0, abs(dot(pc, L))) * atmoA * 0.6;
    }
  }
  bool useA = tA > 0.0 && (tB < 0.0 || tA < tB);
  bool useB = tB > 0.0 && !useA;
  if (useA) {
    vec3 n = normalize(d * tA - cA);
    vec2 uv = sph(rotA * n);
    vec3 day = tex(texA, uv).rgb;
    float cl = atmoA > 0.0 ? tex(cloudA, uv + vec2(0.003, 0.0)).r : 0.0;
    float l = dot(n, L);
    vec3 c = mix(day, vec3(0.97), smoothstep(0.15, 0.85, cl) * 0.95);
    float diff = smoothstep(-0.08, 0.3, l) * (0.25 + 0.85 * max(l, 0.0));
    c *= diff * 1.15;
    float ocean = smoothstep(0.03, 0.12, day.b - day.r) * (1.0 - cl);
    vec3 v = -d; vec3 hv = normalize(L + v);
    c += vec3(1.0, 0.92, 0.8) * pow(max(dot(n, hv), 0.0), 60.0) * ocean * 0.7 * step(0.0, l);
    float rim = pow(1.0 - max(dot(n, v), 0.0), 2.2);
    c += vec3(0.3, 0.55, 1.0) * rim * 0.75 * atmoA * smoothstep(-0.25, 0.35, l);
    c = mix(c, c * vec3(1.0, 0.75, 0.55), atmoA * smoothstep(0.25, 0.0, abs(l)) * step(0.0, l) * 0.6);
    col = c;
  }
  if (useB) {
    vec3 n = normalize(d * tB - cB);
    vec3 bn = rotB * n;
    vec2 uv = sph(bn);
    vec3 alb = tex(texB, uv).rgb;
    float pw = 0.0; vec2 puv = vec2(0.0); float phx = 0.0, phy = 0.0;
    if (patchOn > 0.5) {
      puv = (uv - patchR.xy) / (patchR.zw - patchR.xy);
      vec2 edge = min(puv, 1.0 - puv);
      pw = smoothstep(0.0, 0.06, min(edge.x, edge.y));
      if (pw > 0.0) {
        alb = mix(alb, texture2D(patchC, puv).rgb, pw);
        float p0 = texture2D(patchH, puv).r;
        phx = texture2D(patchH, puv + vec2(patchPx.x, 0.0)).r - p0;
        phy = texture2D(patchH, puv + vec2(0.0, patchPx.y)).r - p0;
      }
    }
    // relief from the height map: slope along longitude/latitude, plus tiled craters for close views
    vec2 e = vec2(1.0/1024.0, 1.0/512.0);
    float h0 = texture2D(hgtB, uv).r;
    float hx = texture2D(hgtB, uv + vec2(e.x, 0.0)).r - h0;
    float hy = texture2D(hgtB, uv + vec2(0.0, e.y)).r - h0;
    vec2 duv = uv * vec2(detScale, detScale * 0.5);
    vec2 ed = vec2(1.0/512.0);
    float d0 = texture2D(detB, duv).r;
    float dx = texture2D(detB, duv + vec2(ed.x, 0.0)).r - d0;
    float dy = texture2D(detB, duv + vec2(0.0, ed.y)).r - d0;
    vec3 up = abs(bn.y) > 0.99 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 1.0, 0.0);
    vec3 east = normalize(cross(up, n)); vec3 north = cross(n, east);
    vec3 pn = normalize(n - bumpB * (1.0 - pw) * (hx * east + hy * north) - pw * patchBump * (phx * east + phy * north) - detAmt * (dx * east + dy * north));
    float l = max(dot(pn, L), 0.0);
    float ln = max(dot(n, L), 0.0);
    vec3 c = alb * (l * 1.35 + 0.012) * smoothstep(-0.02, 0.06, dot(n, L) + 0.03);
    c += alb * earthshine * 0.05;
    col = c;
  }
  gl_FragColor = vec4(col * exposure, 1.0);
  if (any(isnan(gl_FragColor)) || any(isinf(gl_FragColor))) gl_FragColor = vec4(0.0, 0.0, 0.0, gl_FragColor.a == gl_FragColor.a ? gl_FragColor.a : 0.0);
  gl_FragColor.rgb = min(pow(max(gl_FragColor.rgb, vec3(0.0)), vec3(2.2)), vec3(64.0));
}`;

export type BodySpec = { c: V3; r: number; rot?: THREE.Matrix3; tex: THREE.Texture | null; clouds?: THREE.Texture | null; atmo?: number;
  hgt?: THREE.Texture | null; det?: THREE.Texture | null; bump?: number; detScale?: number; detAmt?: number;
  patch?: { c: THREE.Texture | null; h: THREE.Texture | null; rect: [number, number, number, number]; bump: number; px: [number, number] } };

const blank = new THREE.DataTexture(new Uint8Array([128, 128, 128, 255]), 1, 1);
blank.needsUpdate = true;

export const SpaceBackdrop: React.FC<{ center: V3; A?: BodySpec; B?: BodySpec; sun: V3; stars?: number; starScale?: number;
  exposure?: number; earthshine?: number }> = ({ center, A, B, sun, stars = 0, starScale = 300, exposure = 1, earthshine = 0 }) => {
  const mat = useMemo(() => new THREE.ShaderMaterial({
    vertexShader: SKY_VS, fragmentShader: SP_FS, side: THREE.BackSide, depthWrite: false,
    uniforms: {
      cA: { value: new THREE.Vector3() }, rA: { value: 1 }, rotA: { value: new THREE.Matrix3() }, texA: { value: blank }, cloudA: { value: blank },
      atmoA: { value: 0 }, onA: { value: 0 },
      cB: { value: new THREE.Vector3() }, rB: { value: 1 }, rotB: { value: new THREE.Matrix3() }, texB: { value: blank }, hgtB: { value: blank },
      detB: { value: blank }, onB: { value: 0 }, patchC: { value: blank }, patchH: { value: blank }, patchR: { value: new THREE.Vector4() },
      patchOn: { value: 0 }, patchBump: { value: 0 }, patchPx: { value: new THREE.Vector2(0.001, 0.001) }, bumpB: { value: 0 }, detScale: { value: 64 }, detAmt: { value: 0 },
      sunDir: { value: new THREE.Vector3(1, 0, 0) }, stars: { value: 0 }, starScale: { value: 300 }, exposure: { value: 1 }, earthshine: { value: 0 },
    },
  }), []);
  const u = mat.uniforms;
  u.onA.value = A && A.tex ? 1 : 0;
  if (A) {
    u.cA.value.set(...A.c); u.rA.value = A.r; u.rotA.value = A.rot ?? new THREE.Matrix3();
    u.texA.value = A.tex ?? blank; u.cloudA.value = A.clouds ?? blank; u.atmoA.value = A.atmo ?? 0;
  }
  u.onB.value = B && B.tex ? 1 : 0;
  if (B) {
    u.cB.value.set(...B.c); u.rB.value = B.r; u.rotB.value = B.rot ?? new THREE.Matrix3();
    u.texB.value = B.tex ?? blank; u.hgtB.value = B.hgt ?? blank; u.detB.value = B.det ?? blank;
    u.bumpB.value = B.bump ?? 0; u.detScale.value = B.detScale ?? 64; u.detAmt.value = B.detAmt ?? 0;
    const P = B.patch;
    u.patchOn.value = P && P.c && P.h ? 1 : 0;
    if (P && P.c && P.h) { u.patchC.value = P.c; u.patchH.value = P.h; u.patchR.value.set(...P.rect); u.patchBump.value = P.bump; u.patchPx.value.set(...P.px); }
  }
  u.sunDir.value.set(...sun);
  u.stars.value = stars; u.starScale.value = starScale; u.exposure.value = exposure; u.earthshine.value = earthshine;
  return (
    <mesh position={center} material={mat} renderOrder={-10} frustumCulled={false}>
      <sphereGeometry args={[5000, 64, 32]} />
    </mesh>
  );
};

/** Rotation matrix (body-fixed -> world inverse) from yaw/pitch in radians, for choosing which face of a body we see. */
export const bodyRot = (yaw: number, tilt = 0): THREE.Matrix3 => {
  const m = new THREE.Matrix4().makeRotationY(yaw).multiply(new THREE.Matrix4().makeRotationX(tilt));
  return new THREE.Matrix3().setFromMatrix4(m);
};

// ------------------------------------------------------------------ ocean (splashdown)
const OC_VS = `varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position,1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
const OC_FS = `
uniform float t; uniform vec3 deep; uniform vec3 skyHor; uniform vec3 skyTop; uniform vec3 glowDir; uniform vec3 glowCol;
uniform vec3 splash; uniform float splashT;
varying vec3 vW;
float hs(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233))) * 43758.5453); }
float vn(vec2 p){ vec2 i=floor(p), f=fract(p); vec2 u=f*f*(3.0-2.0*f);
  return mix(mix(hs(i),hs(i+vec2(1,0)),u.x), mix(hs(i+vec2(0,1)),hs(i+vec2(1,1)),u.x), u.y); }
float hgt(vec2 p){
  float h = 0.0;
  h += sin(p.x*0.045 + t*0.9) * 0.6 + sin(p.y*0.06 - t*1.1 + p.x*0.02) * 0.5;
  h += (vn(p*0.12 + vec2(t*0.4, t*0.2)) - 0.5) * 0.9 + (vn(p*0.4 - vec2(t*0.7, 0.0)) - 0.5) * 0.35;
  return h;
}
void main(){
  vec2 p = vW.xz;
  float e = 0.6;
  float hx = hgt(p + vec2(e, 0.0)) - hgt(p - vec2(e, 0.0));
  float hz = hgt(p + vec2(0.0, e)) - hgt(p - vec2(0.0, e));
  vec3 n = normalize(vec3(-hx, 2.0 * e * 2.2, -hz));
  vec3 v = normalize(cameraPosition - vW);
  vec3 r = reflect(-v, n);
  float fres = 0.02 + 0.98 * pow(1.0 - max(dot(n, v), 0.0), 5.0);
  vec3 sky = mix(skyHor, skyTop, pow(clamp(r.y, 0.0, 1.0), 0.5));
  sky += glowCol * pow(max(dot(normalize(r), normalize(glowDir)), 0.0), 18.0) * 1.2;
  vec3 c = mix(deep, sky, fres);
  float dist = length(vW.xz - cameraPosition.xz);
  c = mix(c, skyHor, smoothstep(600.0, 3800.0, dist));
  // splash ring foam
  if (splashT > 0.0) {
    float rr = length(vW.xz - splash.xz);
    float ring = smoothstep(2.0, 0.0, abs(rr - (3.0 + splashT * 9.0))) * exp(-splashT * 0.9);
    float foam = smoothstep(3.0 + splashT * 6.0, 0.0, rr) * exp(-splashT * 0.6) * (0.4 + 0.6 * vn(vW.xz * 0.9));
    c += vec3(0.75, 0.8, 0.85) * (ring * 0.7 + foam * 0.5);
  }
  gl_FragColor = vec4(c, 1.0);
  if (any(isnan(gl_FragColor)) || any(isinf(gl_FragColor))) gl_FragColor = vec4(0.0, 0.0, 0.0, gl_FragColor.a == gl_FragColor.a ? gl_FragColor.a : 0.0);
  gl_FragColor.rgb = min(pow(max(gl_FragColor.rgb, vec3(0.0)), vec3(2.2)), vec3(64.0));
}`;

export const Ocean: React.FC<{ t: number; deep: V3; skyHor: V3; skyTop: V3; glowDir: V3; glowCol: V3; splash: V3; splashT: number }> = (p) => {
  const mat = useMemo(() => new THREE.ShaderMaterial({
    vertexShader: OC_VS, fragmentShader: OC_FS,
    uniforms: { t: { value: 0 }, deep: { value: new THREE.Color() }, skyHor: { value: new THREE.Color() }, skyTop: { value: new THREE.Color() },
      glowDir: { value: new THREE.Vector3() }, glowCol: { value: new THREE.Color() }, splash: { value: new THREE.Vector3() }, splashT: { value: 0 } },
  }), []);
  const u = mat.uniforms;
  u.t.value = p.t; u.deep.value.setRGB(...p.deep); u.skyHor.value.setRGB(...p.skyHor); u.skyTop.value.setRGB(...p.skyTop);
  u.glowDir.value.set(...p.glowDir); u.glowCol.value.setRGB(...p.glowCol); u.splash.value.set(...p.splash); u.splashT.value = p.splashT;
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} material={mat} frustumCulled={false}>
      <planeGeometry args={[12000, 12000, 1, 1]} />
    </mesh>
  );
};
