// toon3d/props3d.tsx: series props in 3D, built from primitives. Origin = bottom centre, size from the series
// (h, w in px -> /100). st: 0 normal, 1 broken / knocked over / steaming, 2 on / ringing (same codes as 2D).
import React from "react";
import { P } from "./kit";

export type Prop3DProps = { st: number; ink: string; frame: number; pal: Record<string, string>; h: number; w: number };

const Kiosk: React.FC<Prop3DProps> = ({ st, ink, pal, h, w }) => {
  const H = h / 100, Wd = w / 100;
  const tilt = st === 1 ? 0.25 : 0;
  const stripes = 7;
  return (
    <group rotation={[0, 0, tilt]}>
      <P k="box" c={pal.wood ?? "#A9744A"} ink={ink} p={[0, H * 0.26, 0]} s={[Wd, H * 0.52, 1.1]} />
      {Array.from({ length: stripes }, (_, i) => (
        <P key={i} k="box" c={i % 2 ? "#FFFFFF" : pal.accent ?? "#E5533D"} noOutline p={[-Wd / 2 + (i + 0.5) * (Wd / stripes), H * 0.26, 0.56]} s={[Wd / stripes, H * 0.48, 0.02]} />
      ))}
      <P k="box" c={pal.wood_dark ?? "#7C5233"} ink={ink} p={[0, H * 0.564 - 0.04, 0.05]} s={[Wd * 1.08, 0.08, 1.25]} />
      {[-1, 1].map((s) => <P key={s} k="cyl" a={[0.5, 0.5]} c={pal.wood_dark ?? "#7C5233"} ink={ink} p={[s * Wd * 0.46, H * 0.85, 0.45]} s={[0.07, H * 0.58, 0.07]} />)}
      {Array.from({ length: stripes }, (_, i) => (
        <P key={`a${i}`} k="box" c={i % 2 ? "#FFFFFF" : pal.accent ?? "#E5533D"} ink={ink} p={[-Wd * 0.56 + (i + 0.5) * (Wd * 1.12 / stripes), H * 1.14, 0.35]} r={[0.35, 0, 0]}
          s={[Wd * 1.12 / stripes, 0.06, 1.0]} ol={0.015} />
      ))}
    </group>
  );
};

const Fries: React.FC<Prop3DProps & { fake?: boolean }> = ({ ink, h, w, fake }) => {
  const H = h / 100, Wd = w / 100;
  const stick = fake ? "#9A6A3E" : "#F6C945";
  return (
    <group>
      <P k="cone" c="#E5533D" ink={ink} p={[0, H * 0.32, 0]} r={[Math.PI, 0, 0]} s={[Wd, H * 0.64, Wd]} ol={0.02} />
      {[-0.3, -0.1, 0.1, 0.3].map((x, i) => (
        <P key={i} k="box" c={stick} ink={ink} p={[x * Wd, H * (0.7 + (i % 2) * 0.08), 0]} r={[0, 0, x * 0.6]} s={[Wd * 0.14, H * 0.42, Wd * 0.14]} ol={0.012} />
      ))}
      {fake ? <P k="cyl" a={[0.5, 0.5]} c="#8A94A6" ink={ink} p={[0, H * 0.35, Wd * 0.4]} r={[Math.PI / 2, 0, 0]} s={[0.04, 0.15, 0.04]} ol={0.01} /> : null}
    </group>
  );
};

const Fish: React.FC<Prop3DProps> = ({ ink, h, w }) => (
  <group>
    <P k="sphere" c="#D98B45" ink={ink} p={[0, h / 200, 0]} s={[w / 100 * 0.8, h / 100, h / 100 * 0.6]} />
    <P k="cone" c="#B86A2E" ink={ink} p={[-w / 100 * 0.45, h / 200, 0]} r={[0, 0, Math.PI / 2]} s={[h / 100, w / 100 * 0.3, h / 150]} ol={0.015} />
  </group>
);

const Lid: React.FC<Prop3DProps> = ({ st, ink, h, w }) => (
  <group rotation={[0, 0, st === 1 ? 0.5 : 0]}>
    <P k="sphere" c="#C9D3DB" ink={ink} p={[0, 0, 0]} s={[w / 100, (h / 100) * 1.7, w / 100 * 0.9]} />
    <P k="cyl" a={[0.5, 0.5]} c="#8A94A6" ink={ink} p={[0, 0.02, 0]} s={[w / 100 * 1.05, 0.04, w / 100 * 0.95]} ol={0.015} />
    <P k="sphere" c="#5D6B7A" ink={ink} p={[0, h / 100 * 0.88, 0]} s={0.12} ol={0.015} />
  </group>
);

const Sign: React.FC<Prop3DProps> = ({ st, ink, h, w }) => (
  <group rotation={[0, 0, st === 1 ? 0.6 : 0]}>
    <P k="box" c="#7C5233" ink={ink} p={[0, h / 200, 0]} s={[0.08, h / 100, 0.08]} />
    <P k="box" c="#FFF6E0" ink={ink} p={[0, h / 100 * 0.72, 0.05]} s={[w / 100, h / 100 * 0.5, 0.06]} />
    <P k="sphere" c="#F7F8FA" ink={ink} p={[0, h / 100 * 0.72, 0.1]} s={[w / 100 * 0.45, h / 100 * 0.22, 0.04]} ol={0.012} />
    <P k="box" c="#D64545" noOutline p={[0, h / 100 * 0.72, 0.13]} r={[0, 0, 0.7]} s={[w / 100 * 0.9, 0.05, 0.02]} />
  </group>
);

const Umbrella: React.FC<Prop3DProps> = ({ st, ink, h, w }) => {
  const H = h / 100, Wd = w / 100;
  return (
    <group rotation={[0, 0, st === 1 ? -0.9 : 0]}>
      <P k="cyl" a={[0.5, 0.5]} c="#F4F4F4" ink={ink} p={[0, H * 0.45, 0]} s={[0.06, H * 0.9, 0.06]} />
      <P k="cone" c="#E5533D" ink={ink} p={[0, H * 0.9, 0]} s={[Wd, H * 0.22, Wd]} />
      <P k="cone" c="#FFFFFF" noOutline p={[0, H * 0.905, 0]} r={[0, 0.4, 0]} s={[Wd * 0.7, H * 0.2, Wd * 0.7]} />
    </group>
  );
};

const Scarecrow: React.FC<Prop3DProps> = ({ st, ink, h, w }) => {
  const H = h / 100, Wd = w / 100;
  return (
    <group rotation={[0, 0, st === 1 ? 1.2 : 0]}>
      <P k="box" c="#7C5233" ink={ink} p={[0, H * 0.45, 0]} s={[0.08, H * 0.9, 0.08]} />
      <P k="box" c="#7C5233" ink={ink} p={[0, H * 0.68, 0]} s={[Wd, 0.07, 0.07]} />
      <P k="box" c="#3B6EA5" ink={ink} p={[0, H * 0.62, 0]} s={[Wd * 0.5, H * 0.3, 0.3]} />
      <P k="sphere" c="#E9C98B" ink={ink} p={[0, H * 0.88, 0]} s={[0.36, 0.38, 0.34]} />
      <P k="cone" c="#B8862E" ink={ink} p={[0, H * 1.0, 0]} s={[0.55, 0.22, 0.55]} />
    </group>
  );
};

const Bucket: React.FC<Prop3DProps> = ({ st, ink, h, w }) => (
  <group rotation={[0, 0, st === 1 ? 1.4 : 0]}>
    <P k="cyl" a={[0.5, 0.4]} c="#3BA7D9" ink={ink} p={[0, h / 200, 0]} s={[w / 100, h / 100, w / 100]} />
    <P k="torus" a={[0.06, Math.PI]} c="#8A94A6" ink={ink} p={[0, h / 100, 0]} s={[w / 100 * 0.9, w / 100 * 0.6, 1]} ol={0.01} />
  </group>
);

const Mug: React.FC<Prop3DProps> = ({ st, ink, h, w, frame }) => (
  <group rotation={[0, 0, st === 1 ? 1.5 : 0]}>
    <P k="cyl" a={[0.5, 0.45]} c="#F2A541" ink={ink} p={[0, h / 200, 0]} s={[w / 100 * 0.8, h / 100, w / 100 * 0.8]} />
    <P k="torus" a={[0.18]} c="#F2A541" ink={ink} p={[w / 100 * 0.45, h / 200, 0]} s={[h / 100 * 0.5, h / 100 * 0.5, 0.5]} ol={0.012} />
    {st === 2 ? <P k="sphere" c="#E7EEF2" noOutline op={0.5} p={[0, h / 100 * (1.3 + 0.1 * Math.sin(frame * 0.2)), 0]} s={[0.2, 0.3, 0.2]} /> : null}
  </group>
);

const Spoon: React.FC<Prop3DProps> = ({ ink, h }) => (
  <group>
    <P k="box" c="#C9D3DB" ink={ink} p={[0, h / 100 * 0.35, 0]} s={[0.05, h / 100 * 0.7, 0.03]} ol={0.012} />
    <P k="sphere" c="#C9D3DB" ink={ink} p={[0, h / 100 * 0.82, 0]} s={[0.16, 0.24, 0.06]} ol={0.012} />
  </group>
);

const TeaTowel: React.FC<Prop3DProps> = ({ ink, h, w }) => (
  <group>
    <P k="box" c="#F4F4F4" ink={ink} p={[0, h / 200, 0]} s={[w / 100, h / 100, 0.08]} ol={0.015} />
    {[-0.3, 0, 0.3].map((x, i) => <P key={i} k="box" c="#D64545" noOutline p={[x * w / 100, h / 200, 0.045]} s={[w / 100 * 0.12, h / 100, 0.01]} />)}
    {[-0.25, 0.1, 0.4].map((y, i) => <P key={`h${i}`} k="box" c="#D64545" noOutline p={[0, h / 100 * (0.5 + y * 0.9), 0.046]} s={[w / 100, h / 100 * 0.1, 0.01]} />)}
  </group>
);

const Sponge: React.FC<Prop3DProps> = ({ ink, h, w }) => (
  <group>
    <P k="box" c="#F6C945" ink={ink} p={[0, h / 100 * 0.35, 0]} s={[w / 100, h / 100 * 0.7, w / 100 * 0.6]} ol={0.015} />
    <P k="box" c="#3BB273" ink={ink} p={[0, h / 100 * 0.85, 0]} s={[w / 100, h / 100 * 0.3, w / 100 * 0.6]} ol={0.015} />
  </group>
);

const Toast: React.FC<Prop3DProps> = ({ ink, h, w }) => (
  <group>
    <P k="box" c="#C98A3E" ink={ink} p={[0, h / 200, 0]} s={[w / 100, h / 100, 0.1]} ol={0.015} />
    <P k="box" c="#F0D49A" noOutline p={[0, h / 200, 0.052]} s={[w / 100 * 0.8, h / 100 * 0.8, 0.01]} />
  </group>
);

const Clock: React.FC<Prop3DProps> = ({ st, ink, h, w, frame }) => {
  const ring = st === 2 ? Math.sin(frame * 2.2) * 0.12 : 0;
  const R = Math.min(h, w) / 100;
  return (
    <group rotation={[0, 0, ring + (st === 1 ? 1.4 : 0)]}>
      <P k="cyl" a={[0.5, 0.5]} c="#E5533D" ink={ink} p={[0, R * 0.5, 0]} r={[Math.PI / 2, 0, 0]} s={[R * 0.85, 0.2, R * 0.85]} />
      <P k="cyl" a={[0.5, 0.5]} c="#FFF6E0" noOutline p={[0, R * 0.5, 0.11]} r={[Math.PI / 2, 0, 0]} s={[R * 0.68, 0.01, R * 0.68]} />
      {[-1, 1].map((s) => <P key={s} k="sphere" c="#F2C14E" ink={ink} p={[s * R * 0.3, R * 0.98, 0]} s={[R * 0.32, R * 0.2, R * 0.2]} ol={0.012} />)}
      <P k="box" c="#1D2330" noOutline p={[0, R * 0.58, 0.12]} s={[0.025, R * 0.22, 0.01]} />
      <P k="box" c="#1D2330" noOutline p={[R * 0.08, R * 0.5, 0.12]} r={[0, 0, Math.PI / 2]} s={[0.025, R * 0.16, 0.01]} />
    </group>
  );
};

const Lamp: React.FC<Prop3DProps> = ({ st, ink, h, w }) => {
  const H = h / 100, on = st === 2;
  return (
    <group rotation={[0, 0, st === 1 ? 1.3 : 0]}>
      <P k="cyl" a={[0.5, 0.5]} c="#2F3B52" ink={ink} p={[0, 0.03, 0]} s={[w / 100 * 0.8, 0.06, w / 100 * 0.6]} />
      <P k="cyl" a={[0.5, 0.5]} c="#2F3B52" ink={ink} p={[0, H * 0.4, 0]} s={[0.05, H * 0.72, 0.05]} />
      <P k="cone" c={on ? "#FFE7A8" : "#2F8F83"} e={on ? "#C9A24A" : "#000000"} ink={ink} p={[0.05, H * 0.84, 0]} r={[0, 0, 0.35]} s={[w / 100 * 0.9, H * 0.3, w / 100 * 0.9]} />
      {on ? <P k="sphere" c="#FFF6D6" e="#FFE7A8" noOutline p={[0.08, H * 0.72, 0]} s={0.14} /> : null}
      {on ? <pointLight position={[0.1, H * 0.6, 0.3]} intensity={6} distance={6} decay={1.6} color="#FFD98A" /> : null}
    </group>
  );
};

const Slipper: React.FC<Prop3DProps> = ({ ink, h, w }) => (
  <group>
    <P k="sphere" c="#E86A9A" ink={ink} p={[0, h / 200, 0]} s={[w / 100, h / 100, w / 100 * 0.45]} />
    <P k="sphere" c="#FFFFFF" ink={ink} p={[w / 100 * 0.2, h / 100 * 0.85, 0]} s={[w / 100 * 0.4, h / 100 * 0.5, w / 100 * 0.4]} ol={0.012} />
  </group>
);

const Cork: React.FC<Prop3DProps> = ({ ink, h, w }) => (
  <P k="cyl" a={[0.45, 0.5]} c="#C99A5B" ink={ink} p={[0, h / 200, 0]} s={[w / 100, h / 100, w / 100]} ol={0.015} />
);

export const PROPS3D: Record<string, React.FC<Prop3DProps>> = {
  kiosk: Kiosk, fries: (p) => <Fries {...p} />, fake_fries: (p) => <Fries {...p} fake />, fish: Fish, lid: Lid, sign: Sign,
  umbrella: Umbrella, scarecrow: Scarecrow, bucket: Bucket, mug: Mug, spoon: Spoon, tea_towel: TeaTowel, sponge: Sponge,
  toast: Toast, alarm_clock: Clock, lamp: Lamp, slipper: Slipper, cork: Cork,
};
