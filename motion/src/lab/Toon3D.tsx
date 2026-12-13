// Toon3D: the wordless cartoon in 3D (owner 2026-12-11: "move to 3d"). Same props as Toon (lab/toon/engine.py owns
// every number per frame); this file draws them as a cel-shaded 3D stage. The camera reproduces the 2D framing exactly
// on the z=0 plane (1 unit = 100 px), so the engine's marks, reach, jumps and auto-framing stay valid; depth comes
// from where each surface really is (actors on a counter stand ON it, actors on the sand stand in front of the kiosk).
// Comic marks (bang, stars, zzz, dust...) stay 2D on top, drawn with the same camera transform.
import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { ToonProps } from "./Toon";
import { Fx, ActorAt } from "./toon/fx";
import { RIGS3D } from "./toon3d/rigs3d";
import { PEOPLE_RIGS } from "./toon3d/rigs3d_people";

const RIGS: typeof RIGS3D = { ...RIGS3D, ...PEOPLE_RIGS };
/** landscape, people-and-pets series (their own props and sets) */
export const FAMILY = new Set(["leomia", "pets"]);
import { PROPS3D } from "./toon3d/props3d";
import { PROPS3D_FAMILY } from "./toon3d/props3d_family";
import { Set3D, keyLight } from "./toon3d/sets3d";
import { FAMILY_STAGE, FamilySet } from "./toon3d/sets3d_family";
import { D2R, InkScale, setStage, wx, wy } from "./toon3d/kit";

const FOV = 30;
/** camera distance that shows exactly `vh` px of the z=0 plane at zoom 1 */
const dist = (vh: number) => vh / 200 / Math.tan((FOV / 2) * D2R);

type Surf = { x0: number; x1: number; top: number; z: number };
/** ground y (px) + its z, and raised surfaces per set (px extents, top y, z). Kiosk extents come from its prop track. */
const STAGE: Record<string, { ground: number; gz: number; surfs: Surf[]; floor?: number }> = {
  kiosk: { ground: 1500, gz: 0.95, surfs: [] },
  pier: { ground: 1480, gz: 0.1, surfs: [{ x0: 790, x1: 822, top: 1240, z: 0.2 }] },
  rocks: { ground: 1520, gz: 0.6, surfs: [{ x0: 770, x1: 950, top: 1250, z: -0.2 }] },
  counter: { ground: 1400, gz: 0.1, surfs: [{ x0: 690, x1: 1060, top: 990, z: -0.9 }], floor: 1840 },
  window: { ground: 1360, gz: -0.4, surfs: [] },
  table: { ground: 1440, gz: -0.1, surfs: [], floor: 1860 },
};
const KIOSK_Z = -0.75;

const zAt = (set: string, x: number, y: number, kiosk: Surf[] = []): number => {
  const S = STAGE[set] ?? FAMILY_STAGE[set] ?? { ground: 1500, gz: 0, surfs: [] };
  if (S.floor && y > S.ground + 60) return 2.2;   // fell off the counter/table: on the floor in front
  let z = S.gz;
  for (const s of [...S.surfs, ...kiosk]) {
    if (x >= s.x0 - 40 && x <= s.x1 + 40 && y <= s.top + 25) {
      const k = Math.max(0, Math.min(1, (S.ground - y) / Math.max(1, S.ground - s.top)));
      z = S.gz + (s.z - S.gz) * k;
    }
  }
  return z;
};

const Cam: React.FC<{ x: number; y: number; z: number; vh: number; key3: ReturnType<typeof keyLight> }> = ({ x, y, z, vh }) => {
  const { camera } = useThree();
  const c = camera as THREE.PerspectiveCamera;
  c.position.set(x, y, dist(vh) / z);
  c.up.set(0, 1, 0);
  c.lookAt(x, y, 0);
  c.fov = FOV;
  c.near = 0.5;
  c.far = 1200;
  c.updateProjectionMatrix();
  return null;
};

const Key: React.FC<{ tx: number; ty: number; key3: ReturnType<typeof keyLight> }> = ({ tx, ty, key3 }) => {
  const light = useMemo(() => {
    const l = new THREE.DirectionalLight(key3.color, key3.intensity);
    l.castShadow = true;
    l.shadow.mapSize.set(2048, 2048);
    l.shadow.bias = -0.0006;
    l.shadow.normalBias = 0.03;
    const cam = l.shadow.camera as THREE.OrthographicCamera;
    cam.left = -14; cam.right = 14; cam.top = 14; cam.bottom = -14; cam.near = 0.5; cam.far = 80;   // portrait or landscape view
    return l;
  }, [key3.color, key3.intensity]);
  light.position.set(tx + key3.pos[0], ty + key3.pos[1], key3.pos[2]);
  light.target.position.set(tx, ty, 0);
  light.target.updateMatrixWorld();
  return (
    <>
      <primitive object={light} />
      <primitive object={light.target} />
    </>
  );
};

export const Toon3D: React.FC<ToonProps> = (p) => {
  const frame = useCurrentFrame();
  const f = Math.max(0, Math.min(frame, p.frames - 1));
  setStage(p.width, p.height);
  const VW = p.vw ?? p.width, VH = p.vh ?? p.height;   // output view (a portrait Short of a landscape stage: 1080x1920)
  const pal = p.palette;
  const ink = pal.ink;
  const cx = p.cam.x[Math.min(f, p.cam.x.length - 1)], cy = p.cam.y[Math.min(f, p.cam.y.length - 1)], cz = p.cam.z[Math.min(f, p.cam.z.length - 1)];
  const key3 = keyLight(p.series, p.weather);
  const kiosk: Surf[] = p.propList.filter((pp) => pp.kind === "kiosk" && p.P[pp.id] && p.P[pp.id].st[f] !== 9).map((pp) => {
    const t = p.P[pp.id];
    return { x0: t.x[f] - pp.w / 2, x1: t.x[f] + pp.w / 2, top: t.y[f] - pp.h * (265 / 470), z: KIOSK_Z };
  });

  const actor = (c: ToonProps["cast"][number]) => {
    const t = p.A[c.id];
    const Rig = RIGS[c.rig];
    if (!t || !Rig) return null;
    const r = t.r[f];
    const fc = t.fc[f] >= 0 ? 1 : -1;
    const hid = t.z[f] === -1;
    const z = c.rig === "tap" ? -1.25 : zAt(p.set, t.x[f], t.y[f], kiosk) + (hid ? -0.7 : 0);
    const H = c.h / 100;
    const moving = ["walk", "run", "sneak"].includes(p.poses[t.pose[f]]);
    const yaw = c.rig === "tap" ? 0.15 : fc * (moving ? 0.55 : 0.32);
    // the engine turns an actor round its middle; a tall person lying down would hover, so lower them to the ground
    const down = c.rig === "kid" || c.rig === "adult" ? Math.abs(Math.sin(r * D2R)) * 0.31 * H : 0;
    return (
      <group key={c.id} position={[wx(t.x[f]), wy(t.y[f]) - down, z]}>
        <group position={[0, H / 2, 0]} rotation={[0, 0, -r * D2R]}>
          <group position={[0, -H / 2, 0]} rotation={[0, yaw, 0]}>
            <group scale={[fc * t.sx[f] * H, t.sy[f] * H, t.sx[f] * H]}>
              <InkScale.Provider value={FAMILY.has(p.series) ? Math.min(1, 1.9 / H) : 1}>
              <Rig col={c.colors} pose={p.poses[t.pose[f]]} expr={p.exprs[t.expr[f]]} ph={t.ph[f]} blink={t.blink[f] === 1}
                look={[fc * t.lx[f], t.ly[f]]} frame={frame} ink={ink} h={c.h} carry={t.carry?.[f] === 1} holding={t.carry?.[f] === 2} bald={t.bald?.[f] === 1} />
              </InkScale.Provider>
            </group>
          </group>
        </group>
      </group>
    );
  };
  const prop = (pp: ToonProps["propList"][number]) => {
    const t = p.P[pp.id];
    const Comp = (FAMILY.has(p.series) ? PROPS3D_FAMILY[pp.kind] ?? PROPS3D_FAMILY[`family_${pp.kind}`] : undefined) ?? PROPS3D[pp.kind];
    if (!t || !Comp || t.st[f] === 9) return null;
    const big = pp.kind === "kiosk";
    const z = big ? KIOSK_Z : zAt(p.set, t.x[f], t.y[f], kiosk) + (t.front[f] ? 0.45 : -0.05);
    const H = pp.h / 100;
    return (
      <group key={pp.id} position={[wx(t.x[f]), wy(t.y[f]), z]}>
        <group position={[0, H / 2, 0]} rotation={[0, 0, -t.r[f] * D2R]}>
          <group position={[0, -H / 2, 0]} scale={t.s[f]}>
            <Comp st={t.st[f]} ink={ink} frame={frame} pal={pal} h={pp.h} w={pp.w} />
          </group>
        </group>
      </group>
    );
  };
  const at: ActorAt = (id, ff) => {
    const t = p.A[id], c = p.cast.find((q) => q.id === id)!;
    const k = Math.max(0, Math.min(ff, (t?.x.length ?? 1) - 1));
    const fc = t.fc[k];
    return { x: t.x[k], y: t.y[k], hx: t.x[k] + fc * c.head[0] * t.sx[k], hy: t.y[k] + c.head[1] * t.sy[k], fc, h: c.h, rig: c.rig };
  };
  const night = p.series === "nightkettle";
  return (
    <AbsoluteFill style={{ backgroundColor: night ? "#141A2E" : "#BFE3F5" }}>
      <ThreeCanvas width={VW} height={VH} shadows="soft" dpr={1} gl={{ antialias: true, preserveDrawingBuffer: true }}>
        <Cam x={wx(cx)} y={wy(cy)} z={cz} vh={VH} key3={key3} />
        {night ? <fog attach="fog" args={["#141A2E", 30, 90]} /> : <fog attach="fog" args={[p.weather === "rain" ? "#AEB9C2" : "#D8EEF6", 60, 420]} />}
        <Key tx={wx(cx)} ty={wy(cy)} key3={key3} />
        {FAMILY.has(p.series) ? <FamilySet set={p.set} weather={p.weather} frame={frame} pal={pal} ink={ink} />
          : <Set3D series={p.series} set={p.set} weather={p.weather} frame={frame} pal={pal} ink={ink} />}
        {p.propList.map(prop)}
        {p.cast.map(actor)}
      </ThreeCanvas>
      <svg width={VW} height={VH} viewBox={`0 0 ${VW} ${VH}`} style={{ position: "absolute", inset: 0 }}>
        <g transform={`translate(${VW / 2} ${VH / 2}) scale(${cz}) translate(${-cx} ${-cy})`}>
          {p.fx.map((fx, i) => <Fx key={i} fx={fx} f={f} at={at} ink={ink} propAt={(id) => (p.P[id] ? { x: p.P[id].x[f], y: p.P[id].y[f] } : null)} />)}
        </g>
        {p.weather === "rain" ? Array.from({ length: 70 }, (_, i) => {
          const x = (i * 157 + frame * 9) % 1180 - 50, y = (i * 263 + frame * 46) % 2000 - 60;
          return <line key={i} x1={x} y1={y} x2={x - 10} y2={y + 46} stroke="#E6F0F7" strokeOpacity={0.45} strokeWidth={3} />;
        }) : null}
        <defs>
          <radialGradient id="t3vig" cx="50%" cy="50%" r="75%">
            <stop offset="0.62" stopColor="#000000" stopOpacity={0} />
            <stop offset="1" stopColor="#000000" stopOpacity={night ? 0.42 : 0.2} />
          </radialGradient>
        </defs>
        <rect x={0} y={0} width={VW} height={VH} fill="url(#t3vig)" />
      </svg>
    </AbsoluteFill>
  );
};
