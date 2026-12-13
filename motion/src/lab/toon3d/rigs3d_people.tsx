// toon3d/rigs3d_people.tsx: humans (kids + adults), a dog and a cat for the family / pet cartoon series (2026-12-11,
// owner's two cartoon ideas). Same contract as rigs3d.tsx: 1 unit tall, feet at y=0, forward = +x, camera on +z.
// Built from primitives (no downloaded models, no licences). Chunky, big-headed toon proportions so faces read on a
// phone. Colours, hair and outfit come from the cast entry in the series JSON (col.*).
import React from "react";
import { poseArms } from "../toon/rigs";
import { D2R, P } from "./kit";
import { Face, Rig3DProps } from "./rigs3d";

const MOVING = new Set(["walk", "run", "sneak"]);

type Build = { legL: number; hip: number; torsoH: number; torsoW: number; headR: number; armL: number; limbW: number };
const KID: Build = { legL: 0.3, hip: 0.32, torsoH: 0.28, torsoW: 0.3, headR: 0.2, armL: 0.24, limbW: 0.055 };
const ADULT: Build = { legL: 0.42, hip: 0.44, torsoH: 0.3, torsoW: 0.3, headR: 0.135, armL: 0.3, limbW: 0.05 };

/** hair (or none) on a head of radius R centred at the origin */
const Hair: React.FC<{ style: string; c: string; R: number; ink: string; frame: number }> = ({ style, c, R, ink, frame }) => {
  switch (style) {
    case "bald":
      return <P k="sphere" c="#FFFFFF" noOutline op={0.35} p={[-R * 0.25, R * 0.55, R * 0.45]} s={[R * 0.35, R * 0.2, R * 0.1]} />;
    case "long":
      return (
        <group>
          <P k="sphere" c={c} ink={ink} p={[-R * 0.06, R * 0.3, -R * 0.3]} s={[R * 2.12, R * 1.85, R * 1.8]} ol={0.02} />
          <P k="capsule" a={[1]} c={c} ink={ink} p={[-R * 0.55, -R * 0.75, -R * 0.2]} s={[R * 0.7, R * 0.55, R * 0.9]} ol={0.02} />
        </group>
      );
    case "pony":
      return (
        <group>
          <P k="sphere" c={c} ink={ink} p={[-R * 0.03, R * 0.42, -R * 0.36]} s={[R * 2.04, R * 1.5, R * 1.7]} ol={0.02} />
          <group position={[-R * 1.0, R * 0.25, 0]} rotation={[0, 0, 0.5 + Math.sin(frame * 0.2) * 0.12]}>
            <P k="capsule" a={[1]} c={c} ink={ink} p={[0, -R * 0.45, 0]} s={[R * 0.42, R * 0.45, R * 0.42]} ol={0.02} />
          </group>
        </group>
      );
    case "curly":
      return (
        <group>
          {[[-0.5, 0.75], [0, 0.95], [0.5, 0.75], [-0.85, 0.3], [0.8, 0.35], [-0.3, 0.9], [0.3, 0.92]].map(([u, v], i) => (
            <P key={i} k="sphere" c={c} ink={ink} p={[u * R, v * R, -R * 0.15]} s={R * 0.85} ol={0.018} />
          ))}
        </group>
      );
    case "bun":
      return (
        <group>
          <P k="sphere" c={c} ink={ink} p={[-R * 0.03, R * 0.42, -R * 0.36]} s={[R * 2.04, R * 1.5, R * 1.7]} ol={0.02} />
          <P k="sphere" c={c} ink={ink} p={[-R * 0.2, R * 1.12, -R * 0.2]} s={R * 0.8} ol={0.02} />
        </group>
      );
    case "cap":
      return (
        <group>
          <P k="sphere" c={c} ink={ink} p={[0, R * 0.3, 0]} s={[R * 2.1, R * 1.5, R * 2.1]} ol={0.02} />
          <P k="box" c={c} ink={ink} p={[R * 0.95, R * 0.42, 0]} s={[R * 0.9, R * 0.08, R * 1.4]} ol={0.015} />
        </group>
      );
    case "spiky":
      return (
        <group>
          <P k="sphere" c={c} ink={ink} p={[-R * 0.04, R * 0.45, -R * 0.22]} s={[R * 2.06, R * 1.45, R * 1.8]} ol={0.02} />
          {[-0.6, -0.2, 0.2, 0.6].map((u, i) => (
            <P key={i} k="cone" c={c} ink={ink} p={[u * R, R * 1.05, 0]} r={[0, 0, -u * 0.6]} s={[R * 0.4, R * 0.6, R * 0.4]} ol={0.015} />
          ))}
        </group>
      );
    default: // short: a cap of hair on the top and back of the head, the face stays clear
      return (
        <group>
          <P k="sphere" c={c} ink={ink} p={[-R * 0.04, R * 0.42, -R * 0.22]} s={[R * 2.06, R * 1.5, R * 1.8]} ol={0.02} />
          <P k="sphere" c={c} ink={ink} p={[R * 0.2, R * 0.78, R * 0.35]} r={[0.5, 0, -0.3]} s={[R * 0.9, R * 0.35, R * 0.7]} ol={0.015} />
        </group>
      );
  }
};

// elbow bend (deg, forearm turned forward/up from the upper arm) per pose
const ELBOW: Record<string, number> = { idle: 14, walk: 28, run: 85, jump: 25, fall: 35, push: 8, pull: 35, hold: 55,
  point: 4, sneak: 65, sit: 45, celebrate: 20, fly: 20, lie: 25 };

/** A two-part limb from its joint: upper part along `a` (deg, 0 = forward +x, -90 = down), lower part turned `bend` more. */
const Limb2: React.FC<{ a: number; bend: number; L1: number; L2: number; w1: number; w2: number; c1: string; c2: string; ink: string;
  children?: React.ReactNode }> = ({ a, bend, L1, L2, w1, w2, c1, c2, ink, children }) => (
  <group rotation={[0, 0, a * D2R]}>
    <P k="capsule" a={[1]} c={c1} ink={ink} p={[L1 / 2, 0, 0]} r={[0, 0, Math.PI / 2]} s={[w1, L1 / 2, w1]} ol={0.022} />
    <group position={[L1, 0, 0]} rotation={[0, 0, bend * D2R]}>
      <P k="sphere" c={c1} noOutline s={w1 * 1.9} />
      <P k="capsule" a={[1]} c={c2} ink={ink} p={[L2 / 2, 0, 0]} r={[0, 0, Math.PI / 2]} s={[w2, L2 / 2, w2]} ol={0.022} />
      <group position={[L2, 0, 0]}>{children}</group>
    </group>
  </group>
);

const human = (B: Build): React.FC<Rig3DProps> => ({ col, pose, expr, ph, blink, look, frame, ink, carry, holding, bald }) => {
  // people face the camera (turned a little towards where they go), so shoulders, hips and ears sit left/right (x)
  const pz = carry ? "hold" : pose;
  const raw = poseArms(pz, ph, frame);
  const back = ["push", "pull", "hold", "point", "run", "sneak"].includes(pz) ? raw.ba
    : pz === "walk" ? -180 - raw.fa : raw.ba > 0 ? Math.max(raw.ba, 180 - raw.ba) : -180 - raw.ba;
  const front = holding ? -8 : raw.fa > 90 ? 180 - raw.fa : raw.fa;
  const mv = MOVING.has(pose);
  const run = pose === "run";
  const seat = pose === "seat";   // on a sofa/bench: hips on the surface, thighs forward, shins hanging over the edge
  const sit = pose === "sit" || seat;
  const skin = col.skin ?? "#E8B48A";
  const shirt = col.shirt ?? "#4C8BF5";
  const pants = col.pants ?? "#2F3A56";
  const shoes = col.shoes ?? "#F4F4F4";
  const sleeve = col.dress ? skin : col.sleeve ?? shirt;
  const fore = col.dress || col.short_sleeves ? skin : sleeve;
  const round = col.build === "round";
  const crouch = Math.min(0.08, raw.crouch / 300);
  const bob = mv ? Math.abs(Math.sin(ph)) * (run ? 0.035 : 0.018) : pose === "celebrate" ? Math.abs(Math.sin(frame * 0.5)) * 0.06
    : 0.006 * Math.sin(frame * 0.09);   // breathing
  const hipY = (seat ? B.limbW * 1.6 : sit ? B.legL * 0.42 : B.hip - crouch) + bob;
  const LT = B.legL * 0.5, LS = B.legL * 0.46;
  const leg = (side: number) => {
    const sw = mv ? Math.sin(ph + (side > 0 ? 0 : Math.PI)) : 0;
    const thigh = sit ? 0 : pose === "jump" ? 25 * side : sw * (run ? 42 : 26);
    const knee = sit ? 0 : mv ? -Math.max(0, -Math.cos(ph + (side > 0 ? 0 : Math.PI))) * (run ? 85 : 45) - 4 : pose === "sneak" ? -35 : -4;
    const W1 = B.limbW * (round ? 1.7 : 1.45), W2 = B.limbW * 1.3;
    return (
      <group key={side} position={[side * B.torsoW * 0.22, hipY, 0]} rotation={seat ? [0, -Math.PI / 2, 0] : sit ? [-Math.PI / 2, 0, 0] : [0, 0, 0]}>
        {/* seat: the leg plane is turned to face sideways, so "forward" is towards the camera: thigh out, shin down */}
        <Limb2 a={seat ? 0 : -90 + thigh} bend={seat ? -90 : sit ? 0 : knee} L1={LT} L2={LS} w1={W1} w2={W2} c1={pants} c2={pants} ink={ink}>
          <group rotation={[sit && !seat ? Math.PI / 2 : 0, 0, (seat ? 90 : 90 - thigh - knee) * D2R]}>
            <P k="sphere" c={shoes} ink={ink} p={[B.limbW * 1.1, -B.limbW * 0.4, 0]} s={[B.limbW * 3.6, B.limbW * 1.7, B.limbW * 2.4]} ol={0.018} />
          </group>
        </Limb2>
      </group>
    );
  };
  const torsoH = B.torsoH, tw = B.torsoW * (round ? 1.12 : 1);
  const shY = hipY + torsoH * 0.86;
  const hand = (
    <group>
      <P k="sphere" c={skin} ink={ink} s={[B.limbW * 2.5, B.limbW * 2.2, B.limbW * 1.8]} ol={0.016} />
      <P k="sphere" c={skin} ink={ink} p={[-B.limbW * 0.2, B.limbW * 1.0, B.limbW * 0.4]} s={B.limbW * 1.0} ol={0.012} />
    </group>
  );
  const arm = (a: number, side: number) => (
    <group position={[side * tw * 0.47, shY, side > 0 ? 0.03 : -0.02]}>
      <P k="sphere" c={sleeve} ink={ink} s={B.limbW * 2.4} ol={0.018} />
      <Limb2 a={a} bend={ELBOW[pz] ?? 14} L1={B.armL * 0.52} L2={B.armL * 0.5} w1={B.limbW * 1.15} w2={B.limbW} c1={sleeve} c2={fore} ink={ink}>
        {hand}
      </Limb2>
    </group>
  );
  // torso: shoulders, waist and hips as one turned shape (a round belly for "build": "round")
  const T = [0, 0, tw * 0.44, 0, tw * (round ? 0.56 : 0.47), torsoH * 0.35, tw * (round ? 0.58 : 0.5), torsoH * 0.62,
    tw * 0.52, torsoH * 0.88, tw * 0.3, torsoH * 1.02, 0, torsoH * 1.04];
  const SK = [0, 0, tw * 0.95, 0, tw * 0.72, torsoH * 0.55, tw * 0.5, torsoH * 0.88, tw * 0.3, torsoH * 1.02, 0, torsoH * 1.04];
  const R = B.headR;
  const headY = hipY + torsoH + R * 1.02;
  const tilt = expr === "sad" ? -0.18 : expr === "happy" ? 0.06 : expr === "shocked" ? 0.05 : 0;
  const nod = expr === "angry" ? Math.sin(frame * 0.6) * 0.03 : 0;
  return (
    <group>
      {leg(-1)}
      {arm(back, -1)}
      <group position={[0, hipY - (col.dress ? torsoH * 0.35 : 0), 0]} scale={[1, col.dress ? 1.35 : 1, 0.78]}>
        <P k="lathe" a={col.dress ? SK : T} c={col.dress ?? shirt} ink={ink} />
      </group>
      {col.stripe ? (
        <group position={[0, hipY + torsoH * 0.5, 0]} scale={[1, 1, 0.78]}>
          <P k="cyl" a={[0.5, 0.5]} c={col.stripe} noOutline s={[tw * (round ? 1.17 : 1.01), torsoH * 0.13, tw * (round ? 1.17 : 1.01)]} />
        </group>
      ) : null}
      {!col.dress ? <P k="cyl" a={[0.5, 0.5]} c={col.belt ?? pants} noOutline p={[0, hipY + 0.012, 0]} s={[tw * 0.9, 0.03, tw * 0.7]} /> : null}
      {leg(1)}
      <P k="cyl" a={[0.5, 0.5]} c={skin} ink={ink} p={[0, hipY + torsoH + R * 0.12, 0]} s={[R * 0.6, R * 0.4, R * 0.6]} ol={0.015} />
      <group position={[0.01, headY, 0]} rotation={[nod, 0, tilt]}>
        <P k="sphere" c={skin} ink={ink} s={[R * 2, R * 2.04, R * 1.92]} />
        <P k="sphere" c={skin} noOutline p={[0, -R * 0.42, R * 0.3]} s={[R * 1.5, R * 1.1, R * 1.3]} />
        <P k="sphere" c={skin} ink={ink} p={[0, -R * 0.1, R * 0.98]} s={[R * 0.32, R * 0.26, R * 0.24]} ol={0.015} />
        {[-1, 1].map((s) => <P key={s} k="sphere" c={skin} ink={ink} p={[s * R * 0.98, -R * 0.05, 0]} s={[R * 0.25, R * 0.42, R * 0.3]} ol={0.015} />)}
        <Hair style={bald ? "bald" : col.hair_style ?? "short"} c={col.hair ?? "#3B2A20"} R={R} ink={ink} frame={frame} />
        {col.cheeks ? [-1, 1].map((s) => <P key={`c${s}`} k="sphere" c={col.cheeks!} noOutline op={0.6} p={[s * R * 0.55, -R * 0.3, R * 0.82]} s={[R * 0.3, R * 0.16, R * 0.1]} />) : null}
        <Face expr={expr} blink={blink} look={look} frame={frame} ink={ink} er={R * 0.26} ex={R * 0.38} p={[0, R * 0.12, R * 0.86]} mouthY={R * 0.5} />
        {col.glasses ? (
          <group position={[0, R * 0.12, R * 0.98]}>
            {[-1, 1].map((s) => <P key={s} k="torus" a={[0.1]} c={col.glasses!} noOutline p={[s * R * 0.38, 0, 0]} s={[R * 0.62, R * 0.62, R * 0.3]} />)}
            <P k="box" c={col.glasses!} noOutline p={[0, R * 0.05, 0]} s={[R * 0.2, R * 0.05, R * 0.05]} />
          </group>
        ) : null}
        {col.moustache ? <P k="sphere" c={col.moustache} ink={ink} p={[0, -R * 0.32, R * 0.92]} s={[R * 0.7, R * 0.2, R * 0.2]} ol={0.012} /> : null}
      </group>
      {arm(front, 1)}
    </group>
  );
};

export const Kid = human(KID);
export const Adult = human(ADULT);

// ------------------------------------------------------------------ dog (scruffy, floppy ears, big wagging tail)
const quad = (cat: boolean): React.FC<Rig3DProps> => ({ col, pose, expr, ph, blink, look, frame, ink, carry }) => {
  const mv = MOVING.has(pose);
  const run = pose === "run";
  const sit = pose === "sit";
  const lie = pose === "lie";
  const jump = pose === "jump" || pose === "fall";
  const body = col.body ?? (cat ? "#F2A14A" : "#C98F52");
  const dark = col.dark ?? (cat ? "#C9742B" : "#8A5A2E");
  const belly = col.belly ?? "#F7EAD6";
  const hop = mv ? Math.abs(Math.sin(ph)) * (run ? 0.06 : 0.025) : pose === "celebrate" ? Math.abs(Math.sin(frame * 0.6)) * 0.12 : 0;
  const by = (lie ? 0.16 : 0.34) + hop + (jump ? 0.06 : 0);
  const bodyL = cat ? 0.62 : 0.66, bodyH = cat ? 0.26 : 0.32;
  const legL = lie ? 0.05 : 0.3;
  // sitting: the body turns by SIT round the rump, which drops to the floor; front legs stay vertical
  const SIT = 0.6, rump: [number, number] = [-bodyL * 0.4, by], seat: [number, number] = [-0.2, 0.17];
  const sat = (x: number, y: number): [number, number] => {
    const dx = x - rump[0], dy = y - rump[1];
    return [seat[0] + dx * Math.cos(SIT) - dy * Math.sin(SIT), seat[1] + dx * Math.sin(SIT) + dy * Math.cos(SIT)];
  };
  const leg = (x: number, z: number, k: number, back: boolean) => {
    const sw = mv ? Math.sin(ph * (run ? 1.4 : 1) + k * Math.PI) * (run ? 0.8 : 0.45) : jump ? (back ? -0.6 : 0.6) : 0;
    const sitBend = sit ? (back ? Math.PI / 2 - SIT : -SIT) : 0;
    return (
      <group key={k} position={[x, by - bodyH * 0.25, z]} rotation={[0, 0, sw + sitBend]}>
        <P k="capsule" a={[1]} c={k % 2 ? body : dark} ink={ink} p={[0, -legL / 2, 0]} s={[0.07, legL * 0.32, 0.07]} ol={0.02} />
        <P k="sphere" c={col.paws ?? belly} ink={ink} p={[0.02, -legL, 0]} s={[0.12, 0.06, 0.1]} ol={0.015} />
      </group>
    );
  };
  const happy = expr === "happy" || pose === "celebrate";
  const wag = Math.sin(frame * (happy ? 1.1 : cat ? 0.12 : 0.35)) * (happy ? 0.6 : 0.25);
  const [hx, hy] = sit ? sat(bodyL * 0.48, by + bodyH * 0.55) : [bodyL * 0.48, by + bodyH * 0.55];
  const R = cat ? 0.17 : 0.19;
  return (
    <group>
      <group position={sit ? [...sat(0, 0), 0] as [number, number, number] : [0, 0, 0]} rotation={[0, 0, sit ? SIT : 0]}>
        {leg(-bodyL * 0.32, -0.11, 0, true)}
        {leg(bodyL * 0.3, -0.11, 1, false)}
        {/* tail */}
        <group position={[-bodyL * 0.5, by + bodyH * 0.2, 0]} rotation={[wag * 0.4, 0, (cat ? 1.1 : 0.7) + (cat ? 0 : wag * 0.3)]}>
          {cat ? (
            <group rotation={[wag, 0, 0]}>
              <P k="capsule" a={[1]} c={body} ink={ink} p={[0, 0.2, 0]} s={[0.05, 0.18, 0.05]} ol={0.018} />
              <P k="capsule" a={[1]} c={dark} ink={ink} p={[0.06, 0.42, 0]} r={[0, 0, -0.6]} s={[0.05, 0.09, 0.05]} ol={0.018} />
            </group>
          ) : (
            <P k="capsule" a={[1]} c={body} ink={ink} p={[0, 0.14, 0]} s={[0.07, 0.12, 0.07]} ol={0.02} />
          )}
        </group>
        <P k="capsule" a={[1]} c={body} ink={ink} p={[0, by, 0]} r={[0, 0, Math.PI / 2]} s={[bodyH / 2, bodyL * 0.42, bodyH / 2.2]} />
        <P k="sphere" c={belly} noOutline p={[bodyL * 0.1, by - bodyH * 0.12, bodyH * 0.3]} s={[bodyL * 0.55, bodyH * 0.6, bodyH * 0.3]} />
        {cat ? [-0.15, 0, 0.15].map((u, i) => <P key={i} k="box" c={dark} noOutline p={[u, by + bodyH * 0.42, 0]} r={[0, 0, 0.2]} s={[0.04, 0.03, bodyH * 0.8]} />) : null}
        {leg(-bodyL * 0.36, 0.11, 2, true)}
        {leg(bodyL * 0.26, 0.11, 3, false)}
      </group>
      {/* head (does not tilt with the sitting body) */}
      <group position={[hx, hy, 0.02]} rotation={[0, 0.35, 0]}>
        <P k="sphere" c={body} ink={ink} s={[R * 2.1, R * 1.9, R * 1.9]} />
        {cat ? (
          [-1, 1].map((s) => <P key={s} k="cone" c={body} ink={ink} p={[-R * 0.1, R * 0.9, s * R * 0.55]} r={[s * 0.25, 0, 0]} s={[R * 0.7, R * 0.75, R * 0.5]} ol={0.018} />)
        ) : (
          [-1, 1].map((s) => (
            <group key={s} position={[-R * 0.15, R * 0.65, s * R * 0.8]} rotation={[s * (0.25 + (mv ? Math.sin(ph * 2) * 0.15 : 0)), 0, -0.25]}>
              <P k="sphere" c={dark} ink={ink} p={[0, -R * 0.45, 0]} s={[R * 0.55, R * 1.1, R * 0.28]} ol={0.018} />
            </group>
          ))
        )}
        {/* snout + nose */}
        <P k="sphere" c={belly} ink={ink} p={[R * 0.75, -R * 0.3, R * 0.35]} s={[R * (cat ? 0.8 : 1.1), R * (cat ? 0.55 : 0.75), R * 0.9]} ol={0.018} />
        <P k="sphere" c={col.nose ?? (cat ? "#E58A9A" : "#2B1E1A")} ink={ink} p={[R * (cat ? 1.08 : 1.25), -R * 0.15, R * 0.5]} s={[R * 0.32, R * 0.24, R * 0.26]} ol={0.012} />
        {cat ? [-1, 1].flatMap((s) => [0.1, -0.1].map((d, i) => (
          <P key={`w${s}${i}`} k="box" c="#FFFFFF" noOutline p={[R * 0.9, -R * 0.32 + d * R, R * (0.75 + s * 0.15)]} r={[0, 0, d * 2]} s={[R * 0.9, 0.006, 0.006]} />
        ))) : null}
        {!cat && (expr === "happy" || pose === "run" || pose === "celebrate") ? (
          <P k="capsule" a={[1]} c="#E86A7A" ink={ink} p={[R * 0.9, -R * 0.75, R * 0.45]} r={[0, 0, 0.3]} s={[R * 0.18, R * 0.18, R * 0.14]} ol={0.012} />
        ) : null}
        <Face expr={expr} blink={blink} look={look} frame={frame} ink={ink} er={R * 0.24} ex={R * 0.36} p={[R * 0.35, R * 0.2, R * 0.8]} mouth={false}
          eyeColor={cat ? (col.eye ?? "#D7F27A") : "#FFFFFF"} />
        {carry ? <group position={[R * 1.1, -R * 0.6, R * 0.3]} /> : null}
        {col.collar ? <P k="torus" a={[0.18]} c={col.collar} ink={ink} p={[-R * 0.3, -R * 0.85, 0]} r={[Math.PI / 2, 0.4, 0]} s={[R * 1.3, R * 1.3, R * 1.3]} ol={0.012} /> : null}
      </group>
    </group>
  );
};

export const Dog = quad(false);
export const Cat = quad(true);

export const PEOPLE_RIGS: Record<string, React.FC<Rig3DProps>> = { kid: Kid, adult: Adult, dog: Dog, cat: Cat };
