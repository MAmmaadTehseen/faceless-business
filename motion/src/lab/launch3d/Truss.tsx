// launch3d/Truss.tsx: steel lattice (tower, swing arms) as one instanced mesh of beams.
import React, { useMemo } from "react";
import * as THREE from "three";
import { V3 } from "./util";

export type Beam = [V3, V3, number];

export const Truss: React.FC<{ beams: Beam[]; color: string; position?: V3; rotationY?: number }> = ({ beams, color, position = [0, 0, 0], rotationY = 0 }) => {
  const mesh = useMemo(() => {
    const geo = new THREE.BoxGeometry(1, 1, 1);
    const mat = new THREE.MeshStandardMaterial({ color, roughness: 0.7, metalness: 0.2 });
    const m = new THREE.InstancedMesh(geo, mat, beams.length);
    const up = new THREE.Vector3(0, 1, 0);
    const q = new THREE.Quaternion();
    const mtx = new THREE.Matrix4();
    beams.forEach(([a, b, w], i) => {
      const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b);
      const d = B.clone().sub(A);
      const len = d.length();
      q.setFromUnitVectors(up, d.normalize());
      mtx.compose(A.clone().add(B).multiplyScalar(0.5), q, new THREE.Vector3(w, len, w));
      m.setMatrixAt(i, mtx);
    });
    m.instanceMatrix.needsUpdate = true;
    m.frustumCulled = false;
    return m;
  }, [beams, color]);
  return <primitive object={mesh} position={position} rotation={[0, rotationY, 0]} />;
};

/** A square lattice column: corner legs, rings every `step`, one diagonal per face per bay. */
export const towerBeams = (cx: number, cz: number, half: number, height: number, step: number, w = 0.5): Beam[] => {
  const out: Beam[] = [];
  const cs: [number, number][] = [[-half, -half], [half, -half], [half, half], [-half, half]];
  cs.forEach(([x, z]) => out.push([[cx + x, 0, cz + z], [cx + x, height, cz + z], w * 1.6]));
  for (let y = step; y <= height; y += step) {
    for (let k = 0; k < 4; k++) {
      const [x0, z0] = cs[k], [x1, z1] = cs[(k + 1) % 4];
      out.push([[cx + x0, y, cz + z0], [cx + x1, y, cz + z1], w]);
      out.push([[cx + x0, y - step, cz + z0], [cx + x1, y, cz + z1], w * 0.7]);
    }
  }
  return out;
};

/** A horizontal arm along +x from the origin: two chords top and bottom on each side plus zig-zag webbing. */
export const armBeams = (len: number, hgt: number, wid: number, w = 0.3): Beam[] => {
  const out: Beam[] = [];
  for (const z of [-wid / 2, wid / 2]) {
    out.push([[0, 0, z], [len, 0, z], w]);
    out.push([[0, hgt, z], [len, hgt, z], w]);
    for (let x = 0; x < len; x += hgt) {
      out.push([[x, 0, z], [x, hgt, z], w * 0.8]);
      out.push([[x, 0, z], [Math.min(len, x + hgt), hgt, z], w * 0.7]);
    }
  }
  for (let x = 0; x <= len; x += hgt) {
    out.push([[x, 0, -wid / 2], [x, 0, wid / 2], w * 0.7]);
    out.push([[x, hgt, -wid / 2], [x, hgt, wid / 2], w * 0.7]);
  }
  return out;
};
