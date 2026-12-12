// toon3d/rigs3d_people.tsx: humans (kids + adults), a dog and a cat for the family / pet cartoon series (2026-12-11,
// owner's two cartoon ideas). Same contract as rigs3d.tsx: 1 unit tall, feet at y=0, forward = +x, camera on +z.
// Built from primitives (no downloaded models, no licences). Chunky, big-headed toon proportions so faces read on a
// phone. Colours, hair and outfit come from the cast entry in the series JSON (col.*).
import React from "react";
import { poseArms } from "../toon/rigs";
import { D2R, Limb, P } from "./kit";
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

const human = (B: Build): React.FC<Rig3DProps> => ({ col, pose, expr, ph, blink, look, frame, ink, carry, holding }) => {
  // people face the camera (turned a little towards where they go), so shoulders, hips and ears sit left/right (x)
  const raw = poseArms(carry ? "hold" : pose, ph, frame);
  const mirrored = ["push", "pull", "hold", "point", "run", "sneak"].includes(carry ? "hold" : pose) ? raw.ba : raw.ba > 0 ? Math.max(raw.ba, 180 - raw.ba) : -180 - raw.ba;
  const ar = { ...raw, fa: holding ? 0 : raw.fa > 90 ? 180 - raw.fa : raw.fa, ba: mirrored };
  const mv = MOVING.has(pose);
  const run = pose === "run";
  const sit = pose === "sit";
  const lie = pose === "lie";
  const skin = col.skin ?? "#E8B48A";
  const shirt = col.shirt ?? "#4C8BF5";
  const pants = col.pants ?? "#2F3A56";
  const shoes = col.shoes ?? "#F4F4F4";
  const crouch = Math.min(0.08, ar.crouch / 300);
  const bob = mv ? Math.abs(Math.sin(ph)) * (run ? 0.03 : 0.015) : pose === "celebrate" ? Math.abs(Math.sin(frame * 0.5)) * 0.06 : 0;
  const hipY = (sit ? B.legL * 0.45 : B.hip - crouch) + bob;
  const swing = mv ? Math.sin(ph) * (run ? 0.85 : 0.5) : pose === "jump" ? 0.5 : 0;
  const leg = (side: number) => {
    const a = sit ? Math.PI / 2 : swing * side;
    return (
      <group key={side} position={[side * B.torsoW * 0.24, hipY, side * -0.01]} rotation={[0, 0, a]}>
        <P k="capsule" a={[1]} c={pants} ink={ink} p={[0, -B.legL * 0.45, 0]} s={[B.limbW * 1.5, B.legL * 0.32, B.limbW * 1.5]} ol={0.02} />
        <P k="sphere" c={shoes} ink={ink} p={[B.limbW * 0.8, -B.legL + 0.02, 0]} s={[B.limbW * 3.2, B.limbW * 1.6, B.limbW * 2.2]} ol={0.018} />
      </group>
    );
  };
  const torsoY = hipY + B.torsoH / 2;
  const shY = hipY + B.torsoH * 0.88;
  const arm = (a: number, side: number) => (
    <group position={[side * B.torsoW * 0.46, shY, side > 0 ? B.torsoW * 0.16 : -0.02]}>
      <Limb a={a} L={B.armL} w={B.limbW} c={col.sleeve ?? (col.dress ? skin : shirt)} ink={ink}>
        <P k="sphere" c={skin} ink={ink} s={B.limbW * 2.2} ol={0.018} />
      </Limb>
    </group>
  );
  const headY = hipY + B.torsoH + B.headR * 0.95;
  const R = B.headR;
  const tilt = expr === "sad" ? -0.18 : expr === "happy" ? 0.06 : 0;
  const body = (
    <group>
      {leg(-1)}
      {arm(ar.ba, -1)}
      {/* torso: shirt (or dress) */}
      {col.dress ? (
        <P k="cone" c={col.dress} ink={ink} p={[0, torsoY - 0.02, 0]} s={[B.torsoW * 1.45, B.torsoH * 1.25, B.torsoW * 1.2]} />
      ) : (
        <P k="capsule" a={[0.6]} c={shirt} ink={ink} p={[0, torsoY, 0]} s={[B.torsoW, B.torsoH * 0.62, B.torsoW * 0.8]} />
      )}
      {col.stripe ? <P k="cyl" a={[0.5, 0.5]} c={col.stripe} noOutline p={[0, torsoY + 0.02, 0]} s={[B.torsoW * 1.02, B.torsoH * 0.12, B.torsoW * 0.82]} /> : null}
      {leg(1)}
      {/* head */}
      <group position={[0.01, headY, 0]} rotation={[0, 0, tilt]}>
        <P k="sphere" c={skin} ink={ink} s={[R * 2, R * 2, R * 1.9]} />
        <P k="sphere" c={skin} ink={ink} p={[0, -R * 0.1, R * 0.98]} s={[R * 0.32, R * 0.26, R * 0.22]} ol={0.015} />
        {[-1, 1].map((s) => <P key={s} k="sphere" c={skin} ink={ink} p={[s * R * 0.98, -R * 0.05, 0]} s={[R * 0.25, R * 0.45, R * 0.3]} ol={0.015} />)}
        <Hair style={col.hair_style ?? "short"} c={col.hair ?? "#3B2A20"} R={R} ink={ink} frame={frame} />
        {col.cheeks ? [-1, 1].map((s) => <P key={`c${s}`} k="sphere" c={col.cheeks!} noOutline op={0.6} p={[s * R * 0.55, -R * 0.3, R * 0.82]} s={[R * 0.3, R * 0.16, R * 0.1]} />) : null}
        <Face expr={expr} blink={blink} look={look} frame={frame} ink={ink} er={R * 0.24} ex={R * 0.38} p={[0, R * 0.12, R * 0.86]} mouthY={R * 0.48} />
        {col.glasses ? (
          <group position={[0, R * 0.12, R * 0.98]}>
            {[-1, 1].map((s) => <P key={s} k="torus" a={[0.1]} c={col.glasses!} noOutline p={[s * R * 0.38, 0, 0]} s={[R * 0.62, R * 0.62, R * 0.3]} />)}
          </group>
        ) : null}
      </group>
      {arm(ar.fa, 1)}
    </group>
  );
  void lie;   // lying down: the engine's r track turns the whole actor (rotating here too stood them on their head)
  return body;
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
// keep D2R imported for future rotations in degrees (tree-shaken if unused)
void D2R;
