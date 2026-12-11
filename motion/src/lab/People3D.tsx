// People3D.tsx: real-motion 3D Short where people act (People3D showcase, 2026-12-11).
// Five sets, each with rigged CC0 characters walking, working, pointing, picking up and waving, shot with directed
// camera moves. Shot list + timing come from lab/people3d/make.py; actors keep one clock per scene so a cut never
// restarts their action. Legend = cool dusk + storybook grade + LEGEND badge; facts = warm light + FACT badge.
import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { C, FONT, W, H, clamp01, easeInOutSine, easeOutBack, prog, rgba, textW } from "./kit/core";
import { CapEvent, useKitFont } from "./kit/text";
import { Grain, Vignette } from "./kit/world";
import { EndCard, EndCardProps } from "./kit/endcard";
import { Callout, CalloutView, Captions } from "./Broll";
import {
  Assets, boneAt, box, chefHat, cup, fit, ground, kipferl, makeActor, mat, moon, place, poseActor,
  rep, skyDome, useAssets,
} from "./people3d/stage";

type Shot = { scene: string; cam: string; from: number; to: number; sceneFrom: number; badge: string };
export type People3DProps = {
  frames: number; seed: string; accent: string; shots: Shot[]; captions: CapEvent[]; callouts: Callout[];
  endcard?: EndCardProps; cap: { y: number; size: number };
};
export type SceneProps = { A: Assets; t: number; D: number; cam: string; u: number };

const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
const lerpV = (a: THREE.Vector3, b: THREE.Vector3, k: number) => a.clone().lerp(b, k);

/** Puts the camera where the shot wants it; runs inside the canvas on every frame render. */
const CamRig: React.FC<{ pos: THREE.Vector3; look: THREE.Vector3; fov: number; roll?: number }> = ({ pos, look, fov, roll = 0 }) => {
  const { camera } = useThree();
  const c = camera as THREE.PerspectiveCamera;
  c.position.copy(pos);
  c.up.set(Math.sin(roll), Math.cos(roll), 0);
  c.lookAt(look);
  c.fov = fov;
  c.near = 0.05;
  c.far = 600;
  c.updateProjectionMatrix();
  return null;
};

const Sun: React.FC<{ pos: [number, number, number]; color: string; intensity: number; span?: number; target?: [number, number, number] }> = ({
  pos, color, intensity, span = 8, target = [0, 0, 0],
}) => {
  const light = useMemo(() => {
    const l = new THREE.DirectionalLight(color, intensity);
    l.castShadow = true;
    l.shadow.mapSize.set(2048, 2048);
    l.shadow.radius = 5;
    l.shadow.bias = -0.0004;
    l.shadow.normalBias = 0.02;
    const cam = l.shadow.camera as THREE.OrthographicCamera;
    cam.left = -span; cam.right = span; cam.top = span; cam.bottom = -span; cam.near = 0.5; cam.far = 120;
    return l;
  }, [color, intensity, span]);
  light.position.set(...pos);
  light.target.position.set(...target);
  light.target.updateMatrixWorld();
  return <primitive object={light} />;
};

// ================================================================== 1. BAKERY (night, warm): the Austrian roll
const Bakery: React.FC<SceneProps> = ({ A, t, D, cam, u }) => {
  const set = useMemo(() => {
    const g = new THREE.Group();
    g.add(ground(14, mat("#ffffff", { map: rep(A.tex.planks, 4, 4), roughness: 0.85 })));
    const wallM = mat("#ffffff", { map: rep(A.tex.plaster, 3, 1.4), roughness: 0.95 });
    const back = new THREE.Mesh(new THREE.PlaneGeometry(12, 4.2), wallM);
    back.position.set(0, 2.1, -2.3);
    back.receiveShadow = true;
    const side = new THREE.Mesh(new THREE.PlaneGeometry(10, 4.2), wallM);
    side.position.set(-2.7, 2.1, 1.5);
    side.rotation.y = Math.PI / 2;
    side.receiveShadow = true;
    g.add(back, side);
    // night window on the back wall: deep blue glass, wooden frame and mullions
    const win = new THREE.Mesh(new THREE.PlaneGeometry(1.3, 1.1), new THREE.MeshBasicMaterial({ color: "#1b2f5c" }));
    win.position.set(1.6, 1.9, -2.28);
    g.add(win);
    const frameM = mat("#4a2f1c");
    g.add(box(1.45, 0.08, 0.08, frameM, 1.6, 1.3, -2.25), box(1.45, 0.08, 0.08, frameM, 1.6, 2.42, -2.25),
      box(0.06, 1.1, 0.06, frameM, 1.6, 1.35, -2.25), box(1.3, 0.05, 0.05, frameM, 1.6, 1.88, -2.25));
    // brick oven with a glowing mouth
    const brickM = mat("#ffffff", { map: rep(A.tex.brick, 2, 1), roughness: 0.9 });
    g.add(box(1.5, 0.9, 1.3, brickM, -1.85, 0, -1.4));
    const dome = new THREE.Mesh(new THREE.SphereGeometry(0.75, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2), brickM);
    dome.position.set(-1.85, 0.9, -1.4);
    dome.castShadow = true;
    const mouth = new THREE.Mesh(new THREE.CircleGeometry(0.3, 24, 0, Math.PI), new THREE.MeshBasicMaterial({ color: "#ff8a2a" }));
    mouth.position.set(-1.85, 0.92, -0.74);
    g.add(dome, mouth);
    // table with dough, rolling pin, a tray of kipferl, flour
    const woodM = mat("#ffffff", { map: rep(A.tex.wood, 1.5, 1), roughness: 0.6 });
    g.add(box(1.9, 0.08, 0.95, woodM, 0, 0.86, 0));
    for (const [x, z] of [[-0.85, -0.4], [0.85, -0.4], [-0.85, 0.4], [0.85, 0.4]]) g.add(box(0.08, 0.86, 0.08, woodM, x, 0, z));
    const flour = new THREE.Mesh(new THREE.CircleGeometry(0.32, 24), mat("#f3efe6", { roughness: 1 }));
    flour.rotation.x = -Math.PI / 2;
    flour.position.set(-0.05, 0.945, -0.08);
    g.add(flour);
    g.add(place(fit(A.glb.pin, 0.5, "x"), -0.55, 0.94, 0.12, 0.4));
    const tray = box(0.62, 0.03, 0.4, mat("#6e4a2b"), 0.55, 0.94, 0.08);
    g.add(tray);
    for (let i = 0; i < 6; i++) {
      const k = kipferl(1.05);
      k.position.set(0.37 + (i % 3) * 0.18, 0.975, -0.02 + Math.floor(i / 3) * 0.2);
      k.rotation.y = 0.3 * (i % 2 ? 1 : -1);
      g.add(k);
    }
    // shelf with loaves, barrel and crate, hanging lanterns
    g.add(box(2.2, 0.05, 0.4, woodM, -0.2, 1.75, -2.08), box(2.2, 0.05, 0.4, woodM, -0.2, 1.25, -2.08));
    for (let i = 0; i < 4; i++) g.add(place(fit(A.glb.loaf, 0.3, "x"), -1.0 + i * 0.5, 1.8, -2.05, i));
    for (let i = 0; i < 5; i++) g.add(place(fit(A.glb.roll, 0.17, "x"), -1.05 + i * 0.42, 1.3, -2.05, i));
    g.add(place(fit(A.glb.barrel, 0.95), 2.3, 0, -1.6), place(fit(A.glb.crate, 0.6), 2.35, 0, -0.75, 0.3));
    g.add(place(fit(A.glb.lantern, 0.75), -0.45, 2.35, -0.15), place(fit(A.glb.lantern, 0.75), 0.95, 2.35, 0.55));
    return g;
  }, [A]);
  const baker = useMemo(() => makeActor(A.glb.baker, 1.7, { Orange: "#5a4636", Grey: "#3a2a20" }), [A]);
  const guest = useMemo(() => makeActor(A.glb.dress, 1.68, { LimeGreen: "#2f6d5a" }), [A]);
  const hat = useMemo(() => chefHat(), []);
  const dough = useMemo(() => {
    const m = new THREE.Mesh(new THREE.SphereGeometry(0.2, 24, 12), mat("#efdfc0", { roughness: 0.9 }));
    m.castShadow = true;
    return m;
  }, []);
  // blocking: baker works behind the table; guest walks in from the front right, stops, turns to the tray and points
  const arrive = D * 0.5;
  poseActor(baker, [{ t: 0, x: -0.05, z: -0.78, ry: 0 }], [{ clip: "Interact", at: 0, speed: 1.1 }], t);
  poseActor(guest, [
    { t: 0, x: 2.4, z: 2.6, ry: -2.49 }, { t: arrive, x: 1.15, z: 0.95, ry: -2.49 }, { t: arrive + 0.35, x: 1.15, z: 0.95, ry: -2.2 },
  ], [{ clip: "Walk", at: 0 }, { clip: "Idle", at: arrive - 0.05 }, { clip: "Idle_Gun_Pointing", at: arrive + 0.3, loop: false }], t);
  const head = boneAt(baker, "Head_end");
  hat.position.set(head.x, head.y - 0.07, head.z);
  hat.rotation.y = baker.group.rotation.y;
  const knead = Math.max(0, Math.sin((2 * Math.PI * t * 1.1) / baker.durations.Interact));
  dough.scale.set(1.1 + 0.12 * knead, 0.34 - 0.08 * knead, 0.8 + 0.06 * knead);
  dough.position.set(-0.05, 0.95, -0.12);
  // flicker of the oven fire (deterministic)
  const fl = 6 + 1.5 * Math.sin(t * 17) + Math.sin(t * 29 + 1);
  const p = easeInOutSine(u);
  const shot = cam === "bakery_wide"
    ? { pos: lerpV(V(1.9, 1.7, 4.7), V(1.3, 1.55, 3.9), p), look: V(0.35, 1.05, -0.2), fov: 50 }
    : { pos: lerpV(V(1.85, 1.62, 2.35), V(1.6, 1.55, 1.95), p), look: V(-0.05, 1.2, -0.6), fov: 40 };
  return (
    <>
      <color attach="background" args={["#120c0a"]} />
      <fog attach="fog" args={["#1d130e", 5, 14]} />
      <hemisphereLight args={["#ffd9b0", "#2a1a12", 0.55]} />
      <Sun pos={[2.5, 5, 3.5]} color="#ffc58a" intensity={1.6} span={4} />
      <pointLight position={[-0.45, 1.9, -0.15]} color="#ffb060" intensity={5} distance={7} decay={2} />
      <pointLight position={[0.95, 1.9, 0.55]} color="#ffb060" intensity={5} distance={7} decay={2} />
      <pointLight position={[-1.85, 1.0, -0.4]} color="#ff7a2a" intensity={fl} distance={5} decay={2} />
      <pointLight position={[1.6, 1.9, -1.9]} color="#6f8cff" intensity={1.2} distance={4} decay={2} />
      <primitive object={set} />
      <primitive object={baker.group} />
      <primitive object={guest.group} />
      <primitive object={hat} />
      <primitive object={dough} />
      <Flour t={t} />
      <CamRig {...shot} />
    </>
  );
};

/** Flour dust drifting in the lantern light (seeded, frame-pure). */
const Flour: React.FC<{ t: number }> = ({ t }) => {
  const pts = useMemo(() => {
    const n = 160;
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(new Float32Array(n * 3), 3));
    const m = new THREE.PointsMaterial({ color: "#fff1d6", size: 0.018, transparent: true, opacity: 0.7, depthWrite: false });
    return new THREE.Points(g, m);
  }, []);
  const a = pts.geometry.getAttribute("position") as THREE.BufferAttribute;
  for (let i = 0; i < a.count; i++) {
    const r1 = Math.sin(i * 12.9898) * 43758.5453, r2 = Math.sin(i * 78.233) * 12345.678, r3 = Math.sin(i * 39.425) * 24634.6345;
    const fx = r1 - Math.floor(r1), fy = r2 - Math.floor(r2), fz = r3 - Math.floor(r3);
    const y = 0.95 + ((fy * 1.6 + t * 0.08) % 1.6);
    a.setXYZ(i, -0.9 + fx * 1.8 + 0.05 * Math.sin(t * 0.7 + i), y, -0.6 + fz * 1.6 + 0.05 * Math.cos(t * 0.5 + i));
  }
  a.needsUpdate = true;
  return <primitive object={pts} />;
};

// ================================================================== 2. CITY WALL 1683 (dusk, the legend)
const WALL_Y = 4;
const Wall: React.FC<SceneProps> = ({ A, t, D, cam, u }) => {
  const set = useMemo(() => {
    const g = new THREE.Group();
    g.add(skyDome("#2c2556", "#f2a066", "#6b4a52"));
    const m = moon(2.2);
    m.position.set(-9, 19, 70);
    m.rotation.y = Math.PI;
    g.add(m);
    g.add(ground(400, mat("#5d5a3c", { roughness: 1 })));
    const stone = mat("#ffffff", { map: rep(A.tex.castle, 14, 2.5), roughness: 0.95 });
    g.add(box(60, WALL_Y, 2.6, stone, 0, 0, 0));
    const merlonM = mat("#ffffff", { map: rep(A.tex.castle, 0.5, 0.5), roughness: 0.95 });
    for (let x = -29.5; x <= 29.5; x += 1.25) g.add(box(0.7, 0.85, 0.45, merlonM, x, WALL_Y, 1.1));
    g.add(box(60, 0.5, 0.25, merlonM, 0, WALL_Y, -1.2));          // low inner parapet
    for (const tx of [-10, 11]) {
      const tw = new THREE.Mesh(new THREE.CylinderGeometry(2.2, 2.4, 7.5, 24), mat("#ffffff", { map: rep(A.tex.castle, 4, 2), roughness: 0.95 }));
      tw.position.set(tx, 3.75, 0);
      tw.castShadow = tw.receiveShadow = true;
      const roof = new THREE.Mesh(new THREE.ConeGeometry(2.8, 3.2, 24), mat("#7a2f25", { roughness: 0.8 }));
      roof.position.set(tx, 9.1, 0);
      roof.castShadow = true;
      g.add(tw, roof);
    }
    // houses inside the city
    g.add(place(fit(A.glb.house, 7), -14, 0, -9, 0.6), place(fit(A.glb.house, 8), 9.5, 0, -12, -0.4), place(fit(A.glb.inn, 6.5), 16, 0, -6, 0.2));
    // siege camp on the plain beyond the wall: tents and campfires (the legend's setting, not a battle)
    let s = 7;
    const rnd = () => { s = (s * 16807) % 2147483647; return s / 2147483647; };
    const tentM = mat("#e9dcc0", { roughness: 0.9 });
    for (let i = 0; i < 70; i++) {
      const tent = new THREE.Mesh(new THREE.ConeGeometry(0.9 + rnd() * 0.6, 1.4 + rnd(), 6), tentM);
      tent.position.set(-45 + rnd() * 90, 0.8, 22 + rnd() * 70);
      tent.castShadow = true;
      g.add(tent);
      if (i % 4 === 0) {
        const fire = new THREE.Mesh(new THREE.SphereGeometry(0.25, 8, 6), new THREE.MeshBasicMaterial({ color: "#ffb347" }));
        fire.position.set(tent.position.x + 1.4, 0.25, tent.position.z + 0.6);
        g.add(fire);
      }
    }
    return g;
  }, [A]);
  const king = useMemo(() => makeActor(A.glb.king, 1.78, {}), [A]);
  const baker = useMemo(() => makeActor(A.glb.baker, 1.68, { Orange: "#5a4636", Grey: "#3a2a20" }), [A]);
  const hat = useMemo(() => chefHat(), []);
  const roll = useMemo(() => kipferl(3.2, "#e0a458"), []);
  // the ruler strolls along the walkway, stops and waves out over the plain; the baker lifts a giant crescent roll
  const stop = D * 0.62;
  poseActor(king, [
    { t: 0, x: -4.6, z: -0.1, ry: Math.PI / 2, y: WALL_Y }, { t: stop, x: 0.2, z: -0.1, ry: Math.PI / 2, y: WALL_Y },
    { t: stop + 0.45, x: 0.2, z: -0.1, ry: 0.15, y: WALL_Y },
  ], [{ clip: "Walk", at: 0 }, { clip: "Wave", at: stop + 0.1 }], t);
  poseActor(baker, [{ t: 0, x: 2.2, z: 0.0, ry: -0.5, y: WALL_Y }],
    [{ clip: "Idle", at: 0 }, { clip: "Wave", at: D * 0.45, offset: 0.2 }], t);
  const head = boneAt(baker, "Head_end");
  hat.position.set(head.x, head.y - 0.07, head.z);
  hat.rotation.y = baker.group.rotation.y;
  const hand = boneAt(baker, "Wrist.R", "Middle2.R", 0.6);
  roll.position.set(hand.x, hand.y + 0.05, hand.z);
  roll.rotation.set(-0.3, baker.group.rotation.y + Math.PI, 0.2);
  const kx = king.group.position.x;
  const p = easeInOutSine(u);
  const shot = cam === "wall_crane"
    ? { pos: lerpV(V(-5.5, 3.0, -10.5), V(-4.2, 6.6, -7.0), p), look: lerpV(V(-2.0, 4.6, 0), V(kx + 1.2, 4.9, 0.5), p), fov: 46 }
    : { pos: V(kx - 2.6 + 0.6 * p, 5.4, -3.6 + 0.5 * p), look: V(kx + 1.4, 5.0, 0.8), fov: 40 };
  return (
    <>
      <fog attach="fog" args={["#b9786a", 18, 130]} />
      <hemisphereLight args={["#ffcf9f", "#5a4660", 1.6]} />
      <directionalLight position={[-6, 8, -14]} color="#ffb59a" intensity={1.4} />
      <Sun pos={[6, 9, 24]} color="#ff9f63" intensity={2.4} span={12} target={[0, 3, 0]} />
      <directionalLight position={[-8, 10, -12]} color="#8c90d8" intensity={0.6} />
      <primitive object={set} />
      <primitive object={king.group} />
      <primitive object={baker.group} />
      <primitive object={hat} />
      <primitive object={roll} />
      <CamRig {...shot} />
    </>
  );
};

// ================================================================== 3. MARKET, 13th century (warm daylight, fact)
const Market: React.FC<SceneProps> = ({ A, t, D, cam, u }) => {
  const set = useMemo(() => {
    const g = new THREE.Group();
    g.add(skyDome("#6fa8dc", "#f6dfb8", "#cdb38f"));
    g.add(ground(80, mat("#ffffff", { map: rep(A.tex.cobble, 16, 16), roughness: 0.95 })));
    g.add(place(fit(A.glb.stand, 2.7), 0, 0, -0.55), place(fit(A.glb.stand, 2.6), -3.4, 0, -1.4, 0.35), place(fit(A.glb.stand, 2.6), 3.6, 0, -2.2, -0.4));
    const woodM = mat("#ffffff", { map: rep(A.tex.wood, 1.5, 0.6), roughness: 0.6 });
    g.add(box(2.1, 0.88, 0.75, woodM, 0, 0, 0.05));
    g.add(box(2.15, 0.02, 0.8, mat("#efe6d2", { roughness: 1 }), 0, 0.88, 0.05));
    const wicker = mat("#9a6b3a", { roughness: 0.95 });
    for (const bx of [-0.6, 0.0, 0.6]) {
      const basket = new THREE.Mesh(new THREE.CylinderGeometry(0.27, 0.22, 0.12, 20), wicker);
      basket.position.set(bx, 0.96, 0.05);
      basket.castShadow = basket.receiveShadow = true;
      g.add(basket);
      for (let i = 0; i < 4; i++) {
        if (bx === 0 && i === 0) continue;              // that one is picked up by the shopper
        const k = kipferl(0.95, "#d8a35e");
        k.position.set(bx - 0.1 + (i % 2) * 0.2, 1.03 + (i > 1 ? 0.03 : 0), -0.03 + Math.floor(i / 2) * 0.15);
        k.rotation.y = i * 0.8;
        g.add(k);
      }
    }
    g.add(place(fit(A.glb.loaf, 0.32, "x"), -0.95, 0.9, -0.15), place(fit(A.glb.roll, 0.16, "x"), 0.95, 0.9, -0.2));
    g.add(place(fit(A.glb.inn, 7.5), -6, 0, -9, 0.4), place(fit(A.glb.house, 8.5), 4.8, 0, -9, -0.3), place(fit(A.glb.house, 7.5), 10, 0, -4, -1.1));
    g.add(place(fit(A.glb.barrel, 0.95), -1.6, 0, 0.6), place(fit(A.glb.crate, 0.6), 1.55, 0, 0.7, 0.4), place(fit(A.glb.crate, 0.5), 1.65, 0.6, 0.65, 1));
    return g;
  }, [A]);
  const shopper = useMemo(() => makeActor(A.glb.dress, 1.66, { LimeGreen: "#8a3b2a", Gold: "#d9c08a", Red: "#5b3a22" }), [A]);
  const vendor = useMemo(() => makeActor(A.glb.man, 1.74, { Shirt: "#e8dcc0", Pants: "#5b4330" }), [A]);
  const roll = useMemo(() => kipferl(0.95, "#d8a35e"), []);
  // shopper walks up to the stall, reaches into the middle basket, lifts a kipferl and turns to us
  const at = D * 0.36, pick = at + 0.35, grab = pick + 0.65, turn = pick + 1.35;
  poseActor(shopper, [
    { t: 0, x: 2.5, z: 2.8, ry: -2.25 }, { t: at, x: 0.1, z: 0.85, ry: -2.25 }, { t: at + 0.35, x: 0.1, z: 0.85, ry: Math.PI },
    { t: turn, x: 0.1, z: 0.85, ry: Math.PI }, { t: turn + 0.6, x: 0.1, z: 0.9, ry: 0.5 },
  ], [{ clip: "Walk", at: 0 }, { clip: "Interact", at: pick, loop: false }, { clip: "Idle", at: turn }], t);
  poseActor(vendor, [{ t: 0, x: -0.55, z: -0.7, ry: 0.2 }], [{ clip: "Man_Idle", at: 0, offset: 0.7 }], t);
  if (t < grab) {
    roll.position.set(-0.1, 1.03, -0.03);
    roll.rotation.set(0, 0, 0);
  } else {
    const hand = boneAt(shopper, "Wrist.R", "Middle2.R", 0.7);
    roll.position.set(hand.x, hand.y + 0.02, hand.z);
    roll.rotation.set(0, shopper.group.rotation.y, 0.4);
    roll.scale.setScalar(1.35);
  }
  const p = easeInOutSine(u);
  const ang = 0.75 - 0.55 * p;
  const shot = cam === "market_orbit"
    ? { pos: V(Math.sin(ang) * 4.6, 1.75 + 0.2 * p, 0.3 + Math.cos(ang) * 4.6), look: V(0.25, 1.0, 0.3), fov: 46 }
    : { pos: lerpV(V(1.4, 1.35, 2.9), V(1.0, 1.25, 2.45), p), look: lerpV(V(0.05, 1.0, 0.45), V(0.15, 1.0, 0.85), p), fov: 42 };
  return (
    <>
      <fog attach="fog" args={["#efd8b0", 12, 60]} />
      <hemisphereLight args={["#fff1d8", "#7a6248", 0.85]} />
      <Sun pos={[-5, 9, 6]} color="#ffe0b0" intensity={2.6} span={7} />
      <primitive object={set} />
      <primitive object={shopper.group} />
      <primitive object={vendor.group} />
      <primitive object={roll} />
      <CamRig {...shot} />
    </>
  );
};

// ================================================================== 4. PARIS, late 1830s (blue hour, lamps): August Zang
const Paris: React.FC<SceneProps> = ({ A, t, D, cam, u }) => {
  const set = useMemo(() => {
    const g = new THREE.Group();
    g.add(skyDome("#162447", "#4b5d8f", "#232b44"));
    g.add(ground(80, mat("#ffffff", { map: rep(A.tex.cobble, 18, 18), roughness: 0.6, color: "#b8b4c8" })));
    // facades along z = -1.6: plaster blocks with warm windows, our shop in the middle
    const plaster = (c: string) => mat(c, { map: rep(A.tex.plaster, 2, 2), roughness: 0.95 });
    const winM = new THREE.MeshBasicMaterial({ color: "#ffcf7a" });
    const darkWin = new THREE.MeshBasicMaterial({ color: "#2b3150" });
    const blocks: [number, number, string][] = [[-9, 4.6, "#d9cdb4"], [-4.6, 4.2, "#cbb79a"], [0, 4.0, "#e3d6bd"], [4.6, 4.2, "#c9bfae"], [9, 4.4, "#d6c3a3"]];
    for (const [x, w, c] of blocks) {
      g.add(box(w, 9, 3, plaster(c), x, 0, -3.1));
      for (let fl = 0; fl < 3; fl++) for (let k = -1; k <= 1; k++) {
        if (x === 0 && fl === 0) continue;
        const wq = new THREE.Mesh(new THREE.PlaneGeometry(0.7, 1.1), (fl + k + Math.round(x)) % 3 === 0 ? darkWin : winM);
        wq.position.set(x + k * 1.25, 3.2 + fl * 2.0, -1.58);
        g.add(wq);
      }
      g.add(box(w + 0.2, 0.25, 3.3, mat("#3d3f52"), x, 9, -3.1));
    }
    // the bakery shop front: dark wood frame, glowing display window with kipferl, striped awning
    const frameM = mat("#3a2418", { roughness: 0.6 });
    g.add(box(2.9, 2.8, 0.15, frameM, -0.55, 0, -1.55), box(1.1, 0.6, 0.15, frameM, 1.4, 2.2, -1.55), box(0.12, 2.2, 0.15, frameM, 1.9, 0, -1.55));
    const glow = new THREE.Mesh(new THREE.PlaneGeometry(2.2, 1.7), new THREE.MeshBasicMaterial({ color: "#c98d4c" }));
    glow.position.set(-0.6, 1.35, -1.46);
    g.add(glow);
    g.add(box(2.3, 0.05, 0.3, frameM, -0.6, 0.85, -1.38));
    for (let i = 0; i < 5; i++) {
      const k = kipferl(0.9, "#c98a45");
      k.position.set(-1.4 + i * 0.4, 0.92, -1.36);
      k.rotation.set(0.2, 0, 0);
      g.add(k);
    }
    for (let i = 0; i < 10; i++) {
      const s = box(0.4, 0.06, 1.0, mat(i % 2 ? "#f1e8d8" : "#9e2a2b", { roughness: 0.9 }), -1.8 + i * 0.4, 2.75, -0.95);
      s.rotation.x = 0.35;
      g.add(s);
    }
    // street lamps
    for (const lx of [-3.2, 3.4]) {
      const post = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.08, 2.8, 10), mat("#1d1f26", { roughness: 0.5 }));
      post.position.set(lx, 1.4, -0.9);
      post.castShadow = true;
      g.add(post, place(fit(A.glb.lamp, 0.6), lx, 2.8, -0.9));
    }
    return g;
  }, [A]);
  const door = useMemo(() => {
    const pivot = new THREE.Group();
    const d = box(0.9, 2.2, 0.08, mat("#5a3420", { roughness: 0.55 }), 0.45, 0, 0);
    pivot.add(d);
    pivot.position.set(0.95, 0, -1.53);
    return pivot;
  }, []);
  const doorLight = useMemo(() => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 2.2), new THREE.MeshBasicMaterial({ color: "#ffc66e" }));
    m.position.set(1.4, 1.1, -1.59);
    return m;
  }, []);
  const zang = useMemo(() => makeActor(A.glb.worker, 1.8, {
    Worker_Yellow: "#1f2a44", Worker_Vest: "#22305a", LightBrown: "#1d2742", Brown: "#c9c2b0", Brown2: "#b6ae9b", Grey: "#151515",
  }), [A]);
  const passer = useMemo(() => makeActor(A.glb.man, 1.74, { Shirt: "#5a3b2a", Pants: "#2c2c34" }), [A]);
  // Zang walks down the street to his shop, opens the door (warm light spills out), turns and greets us
  const at = D * 0.45, open = at + 0.4, turn = open + 1.1;
  poseActor(zang, [
    { t: 0, x: -4.3, z: 0.1, ry: Math.PI / 2 }, { t: at, x: 1.4, z: 0.1, ry: Math.PI / 2 },
    { t: at + 0.35, x: 1.4, z: -0.45, ry: Math.PI }, { t: turn, x: 1.4, z: -0.45, ry: Math.PI }, { t: turn + 0.6, x: 1.4, z: -0.35, ry: 0.3 },
  ], [{ clip: "Walk", at: 0 }, { clip: "Interact", at: open, loop: false }, { clip: "Wave", at: turn + 0.2 }], t);
  poseActor(passer, [{ t: 0, x: 7.5, z: -0.95, ry: -Math.PI / 2 }, { t: D, x: 7.5 - D * 1.05, z: -0.95, ry: -Math.PI / 2 }],
    [{ clip: "Man_Walk", at: 0 }], t);
  const k = clamp01((t - (open + 0.45)) / 0.7);
  door.rotation.y = 1.5 * easeInOutSine(k);           // swings inwards, warm light spills out
  (doorLight.material as THREE.MeshBasicMaterial).color.set(k > 0 ? "#ffc66e" : "#1b1410");
  const zx = zang.group.position.x;
  const p = easeInOutSine(u);
  const shot = cam === "paris_track"
    ? { pos: V(zx - 0.6, 1.55, 4.6 - 0.4 * p), look: V(zx + 0.9, 1.35, -0.6), fov: 46 }
    : { pos: lerpV(V(2.5, 1.62, 2.9), V(2.1, 1.55, 2.25), p), look: V(0.7, 1.35, -0.9), fov: 40 };
  return (
    <>
      <fog attach="fog" args={["#26304d", 9, 40]} />
      <hemisphereLight args={["#7f93d6", "#2a2230", 0.6]} />
      <Sun pos={[-6, 12, 8]} color="#9fb2ff" intensity={0.9} span={8} />
      <pointLight position={[-3.2, 2.9, -0.6]} color="#ffbb66" intensity={9} distance={9} decay={2} />
      <pointLight position={[3.4, 2.9, -0.6]} color="#ffbb66" intensity={9} distance={9} decay={2} />
      <pointLight position={[-0.6, 1.4, -0.9]} color="#ffc277" intensity={4 + 6 * k} distance={6} decay={2} />
      <primitive object={set} />
      <primitive object={door} />
      <primitive object={doorLight} />
      <primitive object={zang.group} />
      <primitive object={passer.group} />
      <CamRig {...shot} />
    </>
  );
};

// ================================================================== 5. CAFÉ today (morning sun): the croissant
const Cafe: React.FC<SceneProps> = ({ A, t, u }) => {
  const set = useMemo(() => {
    const g = new THREE.Group();
    g.add(ground(14, mat("#ffffff", { map: rep(A.tex.planks, 5, 5), roughness: 0.7, color: "#d9c4a8" })));
    const wall = new THREE.Mesh(new THREE.PlaneGeometry(12, 4.5), mat("#ffffff", { map: rep(A.tex.plaster, 3, 1.2), color: "#f3e7d3", roughness: 0.95 }));
    wall.position.set(0, 2.25, -2.6);
    wall.receiveShadow = true;
    g.add(wall);
    const win = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 2.2), new THREE.MeshBasicMaterial({ color: "#dcefff" }));
    win.position.set(-1.2, 1.9, -2.58);
    g.add(win);
    const fr = mat("#2d2d30", { roughness: 0.5 });
    g.add(box(0.06, 2.2, 0.06, fr, -1.2, 0.8, -2.55), box(2.6, 0.06, 0.06, fr, -1.2, 1.88, -2.55));
    g.add(place(fit(A.glb.table, 0.76), 0, 0, 0));
    g.add(place(fit(A.glb.chair, 1.02), 0, 0, -0.78, 0), place(fit(A.glb.chair, 1.02), 0.95, 0, 0.5, -1.9));
    g.add(place(fit(A.glb.table, 0.76), 2.6, 0, -1.4), place(fit(A.glb.chair, 1.02), 2.6, 0, -2.1, 0));
    const plate = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.11, 0.015, 40), mat("#fbfaf6", { roughness: 0.3 }));
    plate.position.set(0.1, 0.77, 0.18);
    plate.castShadow = plate.receiveShadow = true;
    g.add(plate);
    g.add(place(fit(A.glb.croissant, 0.19, "x"), 0.1, 0.778, 0.18, 0.5));
    g.add(place(cup(), -0.2, 0.765, 0.12));
    // counter at the side with a few pastries
    g.add(box(1.8, 1.0, 0.6, mat("#ffffff", { map: rep(A.tex.wood, 1.5, 1), roughness: 0.5 }), 3.0, 0, 0.9));
    for (let i = 0; i < 3; i++) g.add(place(fit(A.glb.croissant, 0.18, "x"), 2.5 + i * 0.4, 1.0, 0.9, i));
    return g;
  }, [A]);
  const guest = useMemo(() => makeActor(A.glb.man, 1.74, { Shirt: "#2f4f6f", Pants: "#2a2a30" }), [A]);
  const steam = useMemo(() => {
    const g = new THREE.Group();
    for (let i = 0; i < 4; i++) {
      const s = new THREE.Mesh(new THREE.SphereGeometry(0.025, 10, 8), new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.25, depthWrite: false }));
      g.add(s);
    }
    return g;
  }, []);
  poseActor(guest, [{ t: 0, x: 0, z: -0.62, ry: 0 }], [{ clip: "Man_Sitting", at: 0, offset: 3.0 }], t);
  steam.children.forEach((s, i) => {
    const ph = ((t * 0.35 + i / 4) % 1);
    s.position.set(-0.2 + 0.02 * Math.sin(t * 3 + i * 2), 0.86 + ph * 0.25, 0.12 + 0.015 * Math.cos(t * 2 + i));
    s.scale.setScalar(1 + ph * 1.6);
    ((s as THREE.Mesh).material as THREE.MeshBasicMaterial).opacity = 0.22 * (1 - ph);
  });
  // macro on the croissant, pulling back and rising to reveal the guest and the morning room
  const p = easeInOutSine(clamp01(u / 0.72));
  const pos = lerpV(V(0.52, 0.93, 0.72), V(1.25, 1.5, 2.55), p);
  pos.x += 0.12 * Math.sin(u * 2.2);
  const look = lerpV(V(0.1, 0.8, 0.18), V(0.0, 1.0, -0.2), p);
  return (
    <>
      <color attach="background" args={["#f1e4cf"]} />
      <fog attach="fog" args={["#f1e4cf", 6, 18]} />
      <hemisphereLight args={["#fff6e6", "#8a7258", 0.9]} />
      <Sun pos={[-3.5, 4.5, -5]} color="#fff0d0" intensity={2.6} span={4} />
      <pointLight position={[1.5, 2.2, 2.0]} color="#ffe4c0" intensity={4} distance={8} decay={2} />
      <primitive object={set} />
      <primitive object={guest.group} />
      <primitive object={steam} />
      <CamRig pos={pos} look={look} fov={lerpN(30, 42, p)} />
    </>
  );
};
const lerpN = (a: number, b: number, k: number) => a + (b - a) * k;

export const SCENES: Record<string, React.FC<SceneProps>> = { bakery: Bakery, wall: Wall, market: Market, paris: Paris, cafe: Cafe };
const GRADE: Record<string, string> = {
  bakery: "saturate(1.05) contrast(1.04)",
  wall: "sepia(0.32) saturate(0.8) contrast(1.08) brightness(1.06)",   // storybook: this is the legend
  market: "saturate(1.08) contrast(1.03)",
  paris: "saturate(1.04) contrast(1.05)",
  cafe: "saturate(1.06) contrast(1.02) brightness(1.02)",
};

const World: React.FC<{ A: Assets; shot: Shot; f: number; sceneEnd: number }> = ({ A, shot, f, sceneEnd }) => {
  const S = SCENES[shot.scene];
  const t = (f - shot.sceneFrom) / 30;
  const D = (sceneEnd - shot.sceneFrom) / 30;
  const u = clamp01((f - shot.from) / Math.max(1, shot.to - shot.from - 1));
  return <S key={shot.scene} A={A} t={t} D={D} cam={shot.cam} u={u} />;
};

const Badge: React.FC<{ text: string; f: number; from: number }> = ({ text, f, from }) => {
  if (!text) return null;
  const legend = text === "LEGEND";
  const col = legend ? "#F4C27A" : "#34D399";
  const size = 50;
  const w = textW(text, size) + 104;
  const a = easeOutBack(prog(f, from, 10));
  const x = 70, y = 250;
  return (
    <g transform={`translate(${x} ${y}) scale(${0.7 + 0.3 * a}) translate(${-x} ${-y})`} opacity={clamp01(a * 1.5)}>
      <rect x={x} y={y - 54} width={w} height={78} rx={39} fill={rgba(C.ink, 0.82)} stroke={col} strokeWidth={4} />
      {legend
        ? <path d={`M${x + 30} ${y - 34} q 12 -4 22 0 v 34 q -10 -4 -22 0 z M${x + 52} ${y - 34} q 12 -4 22 0 v 34 q -10 -4 -22 0 z`} fill={col} />
        : <path d={`M${x + 30} ${y - 16} l 12 13 l 24 -28`} fill="none" stroke={col} strokeWidth={9} strokeLinecap="round" strokeLinejoin="round" />}
      <text x={x + 88} y={y} fontFamily={FONT} fontWeight={800} fontSize={size} fill={col}>{text}</text>
    </g>
  );
};

export const People3D: React.FC<People3DProps> = (p) => {
  useKitFont();
  const A = useAssets();
  const f = useCurrentFrame();
  const shot = p.shots.find((s) => f >= s.from && f < s.to) ?? p.shots[p.shots.length - 1];
  const sceneEnd = Math.max(...p.shots.filter((s) => s.scene === shot.scene).map((s) => s.to));
  const first = p.shots.indexOf(shot) === 0;
  const k = f - shot.from;
  const blur = !first && k < 4 ? (4 - k) * 2.2 : 0;           // whip-in on every cut
  const sceneStart = p.shots.find((s) => s.scene === shot.scene)?.from ?? 0;
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <AbsoluteFill style={{ filter: `${GRADE[shot.scene] ?? ""}${blur ? ` blur(${blur}px)` : ""}`,
        transform: blur ? `scale(${1 + blur * 0.006})` : undefined }}>
        <ThreeCanvas width={W} height={H} shadows="percentage" dpr={1} gl={{ antialias: true, preserveDrawingBuffer: true }}>
          {A ? <World A={A} shot={shot} f={f} sceneEnd={sceneEnd} /> : null}
        </ThreeCanvas>
      </AbsoluteFill>
      {!first && k < 3 ? <AbsoluteFill style={{ backgroundColor: "#fff", opacity: 0.28 * (1 - k / 3) }} /> : null}
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
        <defs>
          <linearGradient id="p3top" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#000" stopOpacity={0.42} /><stop offset="1" stopColor="#000" stopOpacity={0} />
          </linearGradient>
          <linearGradient id="p3bot" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#000" stopOpacity={0} /><stop offset="1" stopColor="#000" stopOpacity={0.5} />
          </linearGradient>
        </defs>
        <rect x={0} y={0} width={W} height={400} fill="url(#p3top)" />
        <rect x={0} y={1180} width={W} height={740} fill="url(#p3bot)" />
        <Vignette strength={shot.scene === "wall" ? 0.5 : 0.3} />
        <Grain frame={f} seed={p.seed} opacity={shot.scene === "wall" ? 0.1 : 0.05} />
        {!p.endcard || f < p.endcard.from ? <Badge text={shot.badge} f={f} from={sceneStart} /> : null}
        {p.callouts.map((c, i) => <CalloutView key={i} c={c} f={f} accent={p.accent} />)}
        {!p.endcard || f < p.endcard.from ? <Captions events={p.captions} frame={f} y={p.cap.y} size={p.cap.size} /> : null}
        {p.endcard ? <EndCard e={p.endcard} f={f} fillOf={(c) => (c === "accent" ? p.accent : c === "muted" ? C.muted : C.text)} /> : null}
      </svg>
    </AbsoluteFill>
  );
};
