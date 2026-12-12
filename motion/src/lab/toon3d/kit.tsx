// toon3d/kit.tsx: shared pieces of the 3D cartoon renderer (2026-12-11, owner: "move to 3d").
// Cel shading (MeshToonMaterial + a 3-step gradient) and an ink outline (inverted hull: the same shape drawn again,
// slightly bigger, back faces only, in the series ink colour). Units: 1 world unit = 100 px of the 2D layout.
import React, { createContext, useContext, useMemo } from "react";
import * as THREE from "three";

let GRAD: THREE.DataTexture | null = null;
export const gradient = (): THREE.DataTexture => {
  if (GRAD) return GRAD;
  const d = new Uint8Array([90, 90, 90, 255, 175, 175, 175, 255, 255, 255, 255, 255]);
  GRAD = new THREE.DataTexture(d, 3, 1, THREE.RGBAFormat);
  GRAD.minFilter = THREE.NearestFilter;
  GRAD.magFilter = THREE.NearestFilter;
  GRAD.needsUpdate = true;
  return GRAD;
};

const MATS = new Map<string, THREE.Material>();
export const toon = (color: string, emissive = "#000000", opacity = 1): THREE.Material => {
  const k = `${color}|${emissive}|${opacity}`;
  let m = MATS.get(k);
  if (!m) {
    m = new THREE.MeshToonMaterial({ color, gradientMap: gradient(), emissive, transparent: opacity < 1, opacity });
    MATS.set(k, m);
  }
  return m;
};
const INKS = new Map<string, THREE.Material>();
export const inkMat = (ink: string): THREE.Material => {
  let m = INKS.get(ink);
  if (!m) {
    m = new THREE.MeshBasicMaterial({ color: ink, side: THREE.BackSide });
    INKS.set(ink, m);
  }
  return m;
};

type V3 = [number, number, number];
export type ShapeKind = "sphere" | "box" | "cyl" | "cone" | "torus" | "capsule" | "lathe";

const GEOS = new Map<string, THREE.BufferGeometry>();
export const geo = (kind: ShapeKind, args: number[] = []): THREE.BufferGeometry => {
  const k = `${kind}:${args.join(",")}`;
  let g = GEOS.get(k);
  if (g) return g;
  switch (kind) {
    case "sphere": g = new THREE.SphereGeometry(0.5, 28, 20); break;
    case "box": g = new THREE.BoxGeometry(1, 1, 1, 1, 1, 1); break;
    case "cyl": g = new THREE.CylinderGeometry(args[0] ?? 0.5, args[1] ?? 0.5, 1, 24, 1); break;
    case "cone": g = new THREE.ConeGeometry(0.5, 1, 24, 1); break;
    case "torus": g = new THREE.TorusGeometry(0.5, args[0] ?? 0.12, 12, 32, args[1] ?? Math.PI * 2); break;
    case "capsule": g = new THREE.CapsuleGeometry(0.5, args[0] ?? 1, 8, 16); break;
    case "lathe": {
      const pts: THREE.Vector2[] = [];
      for (let i = 0; i + 1 < args.length; i += 2) pts.push(new THREE.Vector2(args[i], args[i + 1]));
      g = new THREE.LatheGeometry(pts, 32);
      break;
    }
  }
  GEOS.set(k, g!);
  return g!;
};

/** Outline factor for everything inside: actors are scaled up by their height, which also fattened their ink line. */
export const InkScale = createContext(1);

/** One outlined cel-shaded part. pos/rot/scale like a three object; outline thickness in world units. */
export const P: React.FC<{
  k: ShapeKind; a?: number[]; c: string; ink?: string; p?: V3; r?: V3; s?: V3 | number; ol?: number; e?: string;
  op?: number; noOutline?: boolean; shadow?: boolean;
}> = ({ k, a, c, ink = "#1A1414", p = [0, 0, 0], r = [0, 0, 0], s = 1, ol = 0.035, e, op = 1, noOutline, shadow = true }) => {
  const g = geo(k, a);
  const sc: V3 = typeof s === "number" ? [s, s, s] : s;
  // outline: grow each axis by the same absolute amount so long thin parts keep an even line
  const o = ol * useContext(InkScale);
  const os: V3 = [sc[0] + o * 2, sc[1] + o * 2, sc[2] + o * 2];
  return (
    <group position={p} rotation={r}>
      <mesh geometry={g} material={toon(c, e ?? "#000000", op)} scale={sc} castShadow={shadow} receiveShadow />
      {noOutline || op < 1 ? null : <mesh geometry={g} material={inkMat(ink)} scale={os} />}
    </group>
  );
};

/** A limb from the origin along a 2D angle (deg, 0 = forward +x, 90 = up) in the xy plane, length L, radius w. */
export const Limb: React.FC<{ a: number; L: number; w: number; c: string; ink: string; z?: number; children?: React.ReactNode }> = ({
  a, L, w, c, ink, z = 0, children,
}) => (
  <group position={[0, 0, z]} rotation={[0, 0, (a * Math.PI) / 180]}>
    <P k="capsule" a={[1]} c={c} ink={ink} p={[L / 2, 0, 0]} r={[0, 0, Math.PI / 2]} s={[w, L / 2, w]} ol={0.03} />
    <group position={[L, 0, 0]}>{children}</group>
  </group>
);

export const useMemoOnce = <T,>(f: () => T): T => useMemo(f, []); // eslint-disable-line react-hooks/exhaustive-deps

export const D2R = Math.PI / 180;
export const PX = 100; // px per world unit
// stage size in 2D layout px (portrait 1080x1920 for the original series, landscape 1920x1080 for episode-first
// series). Toon3D sets it from the props before any set/rig renders.
export let W2 = 540;
export let HH = 1920;
export const setStage = (w: number, h: number): void => {
  W2 = w / 2;
  HH = h;
};
/** 2D layout px -> world (x right, y up, z towards the camera) */
export const wx = (x: number) => (x - W2) / PX;
export const wy = (y: number) => (HH - y) / PX;
