// toon3d/rigs3d.tsx: the cast as 3D cel-shaded rigs built from primitives (no downloaded models, so no licences).
// Each rig is built 1 unit tall, feet at y=0, facing the camera (+z) with its "forward" (where arms reach, where it
// walks) along +x; the composition mirrors x for facing left and turns the rig a little towards its direction.
// Pose and expression names are the same as the 2D rigs (lab/toon/engine.py drives both).
import React from "react";
import { poseArms } from "../toon/rigs";
import { D2R, Limb, P } from "./kit";

export type Rig3DProps = {
  col: Record<string, string>; pose: string; expr: string; ph: number; blink: boolean; look: [number, number];
  frame: number; ink: string; h: number; carry?: boolean; holding?: boolean; bald?: boolean;
};

const MOVING = new Set(["walk", "run", "sneak"]);

/** eyes, brows and mouth on a surface facing +z. ex: eye spacing, er: eye radius, mouthY: mouth offset below eyes */
export const Face: React.FC<{
  expr: string; blink: boolean; look: [number, number]; frame: number; ink: string; er: number; ex: number;
  p: [number, number, number]; mouthY?: number; mouth?: boolean; brows?: boolean; eyeColor?: string; eyes?: boolean;
}> = ({ expr, blink, look, frame, ink, er, ex, p, mouthY = er * 1.7, mouth = true, brows = true, eyeColor = "#FFFFFF", eyes = true }) => {
  const big = expr === "shocked" || expr === "scared" ? 1.25 : 1;
  const lid = blink ? 0.08 : expr === "sleepy" ? 0.3 : expr === "suspicious" || expr === "smug" ? 0.55 : expr === "happy" ? 0.8 : 1;
  const pr = expr === "shocked" ? 0.28 : 0.42;
  const dz = expr === "dizzy" ? frame * 0.35 : 0;
  const lx = expr === "dizzy" ? Math.cos(dz) * 0.4 : Math.max(-1, Math.min(1, look[0]));
  const ly = expr === "dizzy" ? Math.sin(dz) * 0.4 : Math.max(-1, Math.min(1, look[1]));
  // brow tilt (rad) per side: positive = inner end down (angry)
  const tilt = { angry: 0.45, determined: 0.25, sad: -0.4, scared: -0.35, suspicious: 0.3, smug: -0.15 }[expr] ?? 0;
  const lift = { shocked: 0.45, scared: 0.4, sad: 0.15, happy: 0.12 }[expr] ?? 0;
  const eye = (side: number) => {
    const x = side * ex;
    const browTilt = expr === "suspicious" && side > 0 ? -0.2 : tilt;
    return (
      <group key={side} position={[x, 0, 0]}>
        <P k="sphere" c={eyeColor} ink={ink} s={[er * 2 * big, er * 2 * big * lid, er * 1.4]} ol={0.022} />
        {lid > 0.15 ? (
          <group>
            <P k="sphere" c={ink} noOutline p={[lx * er * 0.45, ly * er * 0.35 * lid, er * 0.62]} s={[er * 2 * pr * big, er * 2 * pr * big * Math.min(1, lid * 1.3), er * 0.3]} />
            <P k="sphere" c="#FFFFFF" e="#FFFFFF" noOutline shadow={false} p={[lx * er * 0.45 - er * 0.14, ly * er * 0.35 * lid + er * 0.16 * lid, er * 0.78]} s={er * 0.26 * big} />
          </group>
        ) : null}
        {brows ? (
          <P k="box" c={ink} noOutline p={[0, er * (1.35 + lift) * big, er * 0.3]} r={[0, 0, -side * browTilt]} s={[er * 1.7, er * 0.32, er * 0.3]} />
        ) : null}
      </group>
    );
  };
  let m: React.ReactNode = null;
  if (mouth) {
    const mr = er * 1.1;
    if (expr === "shocked" || expr === "scared") m = <P k="sphere" c="#5A1E1E" ink={ink} p={[0, -mouthY, 0]} s={[mr * 0.9, mr * 1.2, mr * 0.4]} ol={0.02} />;
    else if (expr === "happy" || expr === "smug" || expr === "celebrate")
      m = <P k="torus" a={[0.14, Math.PI]} c={ink} noOutline p={[expr === "smug" ? er * 0.5 : 0, -mouthY + mr * 0.35, 0]} r={[0, 0, Math.PI + (expr === "smug" ? 0.35 : 0)]} s={[mr * 2, mr * 1.6, mr]} />;
    else if (expr === "angry" || expr === "sad")
      m = <P k="torus" a={[0.14, Math.PI]} c={ink} noOutline p={[0, -mouthY - mr * 0.45, 0]} s={[mr * 1.8, mr * 1.2, mr]} />;
    else if (expr === "dizzy") m = <P k="torus" a={[0.16, Math.PI * 2]} c={ink} noOutline p={[0, -mouthY, 0]} s={[mr * 0.9, mr * 0.6, mr * 0.5]} />;
    else m = <P k="box" c={ink} noOutline p={[0, -mouthY, 0]} s={[mr * 1.3, mr * 0.22, mr * 0.3]} />;
  }
  return (
    <group position={p}>
      {eyes ? eye(-1) : null}
      {eyes ? eye(1) : null}
      {m}
    </group>
  );
};

const cr = (h: number, crouch: number) => Math.min(0.25, crouch / Math.max(80, h));

// ------------------------------------------------------------------ crab (hermit crab shopkeeper, green visor)
const Crab: React.FC<Rig3DProps> = ({ col, pose, expr, ph, blink, look, frame, ink, h }) => {
  const ar = poseArms(pose, ph, frame);
  const by = 0.3 - cr(h, ar.crouch);
  const mv = MOVING.has(pose);
  const legs = [-0.3, -0.1, 0.12].flatMap((x, i) => [-1, 1].map((z) => {
    const sw = mv ? Math.sin(ph * 1.3 + i * 1.9 + (z > 0 ? 0 : 1.5)) : 0;
    return (
      <group key={`${i}${z}`} position={[x, by - 0.12, z * 0.2]} rotation={[z * 0.9, 0, -0.9 + sw * 0.35]}>
        <P k="capsule" a={[1]} c={col.body_dark ?? "#B83A28"} ink={ink} p={[0, -0.12, 0]} s={[0.05, 0.11, 0.05]} ol={0.02} />
      </group>
    );
  }));
  const claw = (a: number, z: number, open: number, front: boolean) => (
    <group position={[0.22, by + 0.02, z]}>
      <Limb a={a} L={0.3} w={0.075} c={col.body ?? "#E5533D"} ink={ink}>
        <group rotation={[0, 0, 0]}>
          <P k="sphere" c={front ? col.body ?? "#E5533D" : col.body_dark ?? "#B83A28"} ink={ink} p={[0.1, 0.04 + open * 0.04, 0]} r={[0, 0, 0.5 * open]} s={[0.24, 0.12, 0.14]} />
          <P k="sphere" c={col.body_dark ?? "#B83A28"} ink={ink} p={[0.09, -0.05 - open * 0.03, 0]} r={[0, 0, -0.4 * open]} s={[0.2, 0.08, 0.12]} />
        </group>
      </Limb>
    </group>
  );
  const ey = by + 0.52;
  return (
    <group>
      {legs}
      {claw(ar.ba, -0.24, ar.open, false)}
      <P k="sphere" c={col.shell ?? "#3FA7A0"} ink={ink} p={[-0.2, by + 0.2, -0.12]} s={[0.56, 0.6, 0.52]} />
      <P k="torus" a={[0.08]} c={col.shell_line ?? "#BFEDE6"} ink={ink} p={[-0.2, by + 0.2, -0.12]} r={[0, 0.6, 0]} s={[0.42, 0.46, 0.42]} ol={0.015} />
      <P k="torus" a={[0.1]} c={col.shell_dark ?? "#2A7C77"} ink={ink} p={[-0.2, by + 0.2, -0.12]} r={[0, 0.6, 0]} s={[0.22, 0.24, 0.22]} ol={0.015} />
      <P k="sphere" c={col.body ?? "#E5533D"} ink={ink} p={[0.08, by, 0.04]} s={[0.62, 0.36, 0.48]} />
      {[-1, 1].map((s) => (
        <P key={s} k="capsule" a={[1]} c={col.body ?? "#E5533D"} ink={ink} p={[0.1 + s * 0.07, by + 0.32, 0.12]} s={[0.05, 0.11, 0.05]} ol={0.02} />
      ))}
      <Face expr={expr} blink={blink} look={look} frame={frame} ink={ink} er={0.075} ex={0.075} p={[0.1, ey, 0.16]} mouth={false} />
      <P k="cyl" a={[0.5, 0.5]} c={col.visor ?? "#3BB273"} ink={ink} p={[0.12, ey + 0.12, 0.12]} s={[0.34, 0.05, 0.24]} ol={0.02} />
      <P k="box" c={col.visor ?? "#3BB273"} ink={ink} p={[0.12, ey + 0.11, 0.27]} r={[0.35, 0, 0]} s={[0.3, 0.02, 0.12]} ol={0.015} />
      <Face expr={expr} blink={false} look={look} frame={frame} ink={ink} er={0.06} ex={0} p={[0.16, by + 0.06, 0.27]} mouthY={0} brows={false} eyes={false} />
      {claw(ar.fa, 0.26, ar.open, true)}
    </group>
  );
};

// ------------------------------------------------------------------ gull (smug thief)
const Gull: React.FC<Rig3DProps> = ({ col, pose, expr, ph, blink, look, frame, ink, h }) => {
  const ar = poseArms(pose, ph, frame);
  const fly = pose === "fly" || pose === "jump" || pose === "fall";
  const by = 0.42 - cr(h, ar.crouch) * 0.6;
  const mv = MOVING.has(pose);
  const wing = (a: number, z: number, dark: boolean) => (
    <group position={[-0.02, by + 0.1, z]} rotation={[z > 0 ? -0.25 : 0.25, 0, 0]}>
      <group rotation={[0, 0, (fly ? a : -150 + (a + 70) * 0.25) * D2R]}>
        <P k="sphere" c={dark ? col.wing_dark ?? "#8C98A6" : col.wing ?? "#B7C2CE"} ink={ink} p={[0.24, 0, 0]} s={[0.56, 0.16, 0.22]} />
        <P k="sphere" c={col.tip ?? "#2B2F36"} ink={ink} p={[0.48, 0, 0]} s={[0.16, 0.1, 0.16]} ol={0.02} />
      </group>
    </group>
  );
  const leg = (x: number, z: number, k: number) => {
    const sw = mv ? Math.sin(ph + k * Math.PI) * 0.45 : 0;
    return fly ? null : (
      <group key={k} position={[x, by - 0.16, z]} rotation={[0, 0, sw]}>
        <P k="cyl" a={[0.5, 0.5]} c={col.legs ?? "#F2A541"} ink={ink} p={[0, -0.12, 0]} s={[0.035, 0.26, 0.035]} ol={0.015} />
        <P k="sphere" c={col.legs ?? "#F2A541"} ink={ink} p={[0.05, -0.26, 0]} s={[0.14, 0.03, 0.09]} ol={0.015} />
      </group>
    );
  };
  return (
    <group>
      {wing(ar.ba, -0.2, true)}
      {leg(-0.05, -0.08, 0)}
      {leg(0.07, 0.08, 1)}
      <P k="cone" c={col.wing_dark ?? "#8C98A6"} ink={ink} p={[-0.42, by + 0.06, 0]} r={[0, 0, 1.9]} s={[0.22, 0.3, 0.16]} />
      <P k="sphere" c={col.body ?? "#F7F8FA"} ink={ink} p={[0, by, 0]} s={[0.7, 0.42, 0.42]} />
      <P k="sphere" c={col.body ?? "#F7F8FA"} ink={ink} p={[0.28, by + 0.34, 0.02]} s={[0.34, 0.32, 0.3]} />
      <P k="cone" c={col.beak ?? "#F2C14E"} ink={ink} p={[0.53, by + 0.3, 0.02]} r={[0, 0, -Math.PI / 2]} s={[0.1, 0.24, 0.08]} ol={0.02} />
      <P k="sphere" c={col.spot ?? "#E5533D"} noOutline p={[0.5, by + 0.27, 0.05]} s={0.035} />
      <Face expr={expr} blink={blink} look={look} frame={frame} ink={ink} er={0.06} ex={0.07} p={[0.31, by + 0.4, 0.15]} mouth={false} />
      {wing(ar.fa, 0.22, false)}
    </group>
  );
};

// ------------------------------------------------------------------ kettle (old, dented, grumpy)
const KETTLE = [0, 0, 0.36, 0, 0.43, 0.08, 0.45, 0.28, 0.4, 0.48, 0.28, 0.6, 0, 0.6];
const Kettle: React.FC<Rig3DProps> = ({ col, pose, expr, ph, blink, look, frame, ink, h }) => {
  const ar = poseArms(pose, ph, frame);
  const by = 0.08 - cr(h, ar.crouch) * 0.5;
  const mv = MOVING.has(pose);
  const foot = (x: number, k: number) => (
    <P key={k} k="sphere" c={col.knob ?? "#1D2330"} ink={ink} p={[x + (mv ? Math.sin(ph + k * Math.PI) * 0.06 : 0), 0.04 + (mv ? Math.max(0, Math.sin(ph + k * Math.PI)) * 0.05 : 0), 0.05]} s={[0.16, 0.08, 0.14]} ol={0.02} />
  );
  return (
    <group>
      {foot(-0.15, 0)}
      {foot(0.15, 1)}
      <group position={[0.3, by + 0.32, -0.15]}><Limb a={ar.ba} L={0.26} w={0.06} c={col.body_dark ?? "#7E929E"} ink={ink}>
        <P k="sphere" c={col.body_dark ?? "#7E929E"} ink={ink} s={0.1} ol={0.02} />
      </Limb></group>
      <P k="torus" a={[0.1, Math.PI * 1.1]} c={col.handle ?? "#1D2330"} ink={ink} p={[-0.42, by + 0.36, 0]} r={[0, 0, Math.PI * 0.45]} s={[0.36, 0.42, 0.36]} ol={0.02} />
      <P k="lathe" a={KETTLE} c={col.body ?? "#B9C7CF"} ink={ink} p={[0, by, 0]} />
      <P k="sphere" c={col.body_dark ?? "#7E929E"} noOutline p={[-0.2, by + 0.28, 0.36]} s={[0.12, 0.1, 0.05]} />
      <group position={[0.36, by + 0.18, 0]} rotation={[0, 0, -0.75]}>
        <P k="cyl" a={[0.35, 0.55]} c={col.body ?? "#B9C7CF"} ink={ink} p={[0, 0.2, 0]} s={[0.16, 0.42, 0.16]} />
      </group>
      <P k="cyl" a={[0.5, 0.5]} c={col.rim ?? "#E7EEF2"} ink={ink} p={[0, by + 0.6, 0]} s={[0.6, 0.04, 0.6]} ol={0.02} />
      <P k="sphere" c={col.lid ?? "#8FA2AE"} ink={ink} p={[0, by + 0.63, 0]} s={[0.5, 0.12, 0.5]} />
      <P k="sphere" c={col.knob ?? "#1D2330"} ink={ink} p={[0, by + 0.72, 0]} s={0.11} ol={0.02} />
      <Face expr={expr} blink={blink} look={look} frame={frame} ink={ink} er={0.07} ex={0.11} p={[0.06, by + 0.4, 0.4]} mouthY={0.12} />
      <group position={[0.3, by + 0.32, 0.22]}><Limb a={ar.fa} L={0.26} w={0.06} c={col.body_dark ?? "#7E929E"} ink={ink}>
        <P k="sphere" c={col.body_dark ?? "#7E929E"} ink={ink} s={0.1} ol={0.02} />
      </Limb></group>
    </group>
  );
};

// ------------------------------------------------------------------ tap (fixed to the wall, drips)
const Tap: React.FC<Rig3DProps> = ({ col, expr, blink, look, frame, ink, pose }) => {
  const twist = pose === "celebrate" ? Math.sin(frame * 0.5) * 0.6 : 0;
  return (
    <group>
      <P k="cyl" a={[0.5, 0.5]} c={col.body_dark ?? "#9AA9B3"} ink={ink} p={[-0.1, 0.5, -0.2]} r={[Math.PI / 2, 0, 0]} s={[0.36, 0.08, 0.36]} />
      <P k="cyl" a={[0.5, 0.5]} c={col.body ?? "#D5DEE4"} ink={ink} p={[-0.1, 0.6, -0.02]} s={[0.2, 0.5, 0.2]} />
      <P k="torus" a={[0.1, Math.PI / 2]} c={col.body ?? "#D5DEE4"} ink={ink} p={[0.15, 0.82, -0.02]} r={[0, 0, Math.PI / 2]} s={[0.5, 0.5, 0.5]} />
      <P k="cyl" a={[0.5, 0.5]} c={col.body ?? "#D5DEE4"} ink={ink} p={[0.4, 0.75, -0.02]} s={[0.16, 0.14, 0.16]} />
      <group position={[-0.1, 0.9, -0.02]} rotation={[0, twist, 0]}>
        <P k="cyl" a={[0.5, 0.5]} c={col.handle ?? "#5B8BD9"} ink={ink} p={[0, 0.04, 0]} s={[0.1, 0.1, 0.1]} ol={0.02} />
        <P k="box" c={col.handle ?? "#5B8BD9"} ink={ink} p={[0, 0.1, 0]} s={[0.36, 0.06, 0.08]} ol={0.02} />
        <P k="box" c={col.handle ?? "#5B8BD9"} ink={ink} p={[0, 0.1, 0]} s={[0.08, 0.06, 0.36]} ol={0.02} />
      </group>
      <Face expr={expr} blink={blink} look={look} frame={frame} ink={ink} er={0.055} ex={0.06} p={[-0.1, 0.62, 0.1]} mouthY={0.1} />
    </group>
  );
};

// ------------------------------------------------------------------ toaster (jumpy)
const Toaster: React.FC<Rig3DProps> = ({ col, pose, expr, ph, blink, look, frame, ink, h }) => {
  const ar = poseArms(pose, ph, frame);
  const by = 0.08 - cr(h, ar.crouch) * 0.5;
  const mv = MOVING.has(pose);
  const body = col.body ?? "#E06C53";
  return (
    <group>
      {[-0.28, 0.28].map((x, k) => (
        <P key={k} k="box" c={col.dark ?? "#2B2F36"} ink={ink} p={[x, 0.04 + (mv ? Math.max(0, Math.sin(ph + k * Math.PI)) * 0.05 : 0), 0]} s={[0.14, 0.08, 0.3]} ol={0.02} />
      ))}
      <group position={[0.42, by + 0.3, -0.12]}><Limb a={ar.ba} L={0.24} w={0.055} c={col.dark ?? "#2B2F36"} ink={ink}>
        <P k="sphere" c={col.dark ?? "#2B2F36"} ink={ink} s={0.09} ol={0.02} />
      </Limb></group>
      <P k="capsule" a={[0.2]} c={body} ink={ink} p={[0, by + 0.38, 0]} r={[0, 0, Math.PI / 2]} s={[0.62, 0.4, 0.5]} />
      <P k="box" c={body} ink={ink} p={[0, by + 0.26, 0]} s={[0.94, 0.4, 0.5]} />
      {[-0.16, 0.16].map((x, k) => <P key={k} k="box" c={col.slot ?? "#1D2330"} noOutline p={[x, by + 0.69, 0]} s={[0.22, 0.03, 0.3]} />)}
      <P k="box" c={col.chrome ?? "#D5DEE4"} ink={ink} p={[0.48, by + 0.4 - (pose === "jump" ? 0.12 : 0), 0.1]} s={[0.06, 0.06, 0.14]} ol={0.02} />
      <P k="box" c={col.chrome ?? "#D5DEE4"} noOutline p={[0, by + 0.12, 0.26]} s={[0.9, 0.04, 0.02]} />
      <Face expr={expr} blink={blink} look={look} frame={frame} ink={ink} er={0.075} ex={0.15} p={[0, by + 0.44, 0.27]} mouthY={0.13} />
      <group position={[0.42, by + 0.3, 0.2]}><Limb a={ar.fa} L={0.24} w={0.055} c={col.dark ?? "#2B2F36"} ink={ink}>
        <P k="sphere" c={col.dark ?? "#2B2F36"} ink={ink} s={0.09} ol={0.02} />
      </Limb></group>
    </group>
  );
};

// ------------------------------------------------------------------ moth (loves light)
const Moth: React.FC<Rig3DProps> = ({ col, expr, ph, blink, look, frame, ink, pose }) => {
  const flap = pose === "fly" || pose === "celebrate" ? Math.sin(ph * 2.2) : Math.sin(frame * 0.12) * 0.2;
  const wing = (z: number, up: boolean) => (
    <group position={[-0.02, 0.56, z * 0.06]} rotation={[z * (0.5 + flap * 0.7), 0, 0]}>
      <P k="sphere" c={up ? col.wing ?? "#D9C7A3" : col.wing_dark ?? "#B9A47E"} ink={ink} p={[up ? 0.05 : -0.1, up ? 0.08 : -0.06, z * 0.32]} r={[0, 0, up ? 0.5 : -0.4]}
        s={[up ? 0.42 : 0.32, 0.04, up ? 0.52 : 0.4]} ol={0.02} />
      <P k="sphere" c={col.spot ?? "#7C5233"} noOutline p={[up ? 0.07 : -0.1, up ? 0.11 : -0.04, z * 0.4]} s={[0.1, 0.05, 0.1]} />
    </group>
  );
  return (
    <group>
      {wing(-1, true)}
      {wing(-1, false)}
      <P k="sphere" c={col.body ?? "#C9B48A"} ink={ink} p={[0, 0.5, 0]} s={[0.24, 0.5, 0.24]} />
      <P k="sphere" c={col.fuzz ?? "#EFE3C8"} ink={ink} p={[0.02, 0.78, 0.02]} s={[0.3, 0.26, 0.28]} />
      {[-1, 1].map((s) => (
        <group key={s} position={[0.04 + s * 0.06, 0.9, 0.04]} rotation={[0, 0, -s * 0.35]}>
          <P k="capsule" a={[1]} c={col.ink ?? "#3B2A1A"} noOutline p={[0, 0.1, 0]} s={[0.02, 0.1, 0.02]} />
          <P k="sphere" c={col.ink ?? "#3B2A1A"} noOutline p={[0, 0.22, 0]} s={0.05} />
        </group>
      ))}
      <Face expr={expr} blink={blink} look={look} frame={frame} ink={ink} er={0.07} ex={0.075} p={[0.03, 0.8, 0.14]} mouthY={0.1} />
      {wing(1, true)}
      {wing(1, false)}
    </group>
  );
};

export const RIGS3D: Record<string, React.FC<Rig3DProps>> = { crab: Crab, gull: Gull, kettle: Kettle, tap: Tap, toaster: Toaster, moth: Moth };
