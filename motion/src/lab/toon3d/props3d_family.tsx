// toon3d/props3d_family.tsx: props for the Leo & Mia family series (and the pet series). Bottom at y=0, centred,
// h/w in px (/100 = units). st: 0 normal, 1 broken/knocked over, 2 on, 3 being eaten (shrinks), 9 gone.
import React from "react";
import { P } from "./kit";
import { M, useDress } from "./dress";
import { Prop3DProps } from "./props3d";

const eat = (st: number) => (st === 3 ? 0.55 : 1);

const Beanie: React.FC<Prop3DProps> = ({ ink, h, w, frame }) => {
  const H = h / 100, Wd = w / 100;
  return (
    <group>
      <P k="sphere" c="#F5C542" ink={ink} p={[0, H * 0.25, 0]} s={[Wd, H * 1.2, Wd * 0.95]} ol={0.02} />
      <P k="cyl" a={[0.5, 0.5]} c="#E0A92E" ink={ink} p={[0, H * 0.1, 0]} s={[Wd * 1.02, H * 0.3, Wd * 0.97]} ol={0.02} />
      {[-0.3, -0.1, 0.1, 0.3].map((u, i) => <P key={i} k="box" c="#E0A92E" noOutline p={[u * Wd, H * 0.45, Wd * 0.45]} s={[0.012, H * 0.5, 0.01]} />)}
      <P k="sphere" c="#FFFFFF" ink={ink} p={[Math.sin(frame * 0.2) * 0.02, H * 0.95, 0]} s={H * 0.55} ol={0.02} />
    </group>
  );
};

const Cap: React.FC<Prop3DProps> = ({ ink, h, w }) => {
  const H = h / 100, Wd = w / 100;
  return (
    <group>
      <P k="sphere" c="#C2452D" ink={ink} p={[0, H * 0.1, 0]} s={[Wd * 0.9, H * 1.6, Wd * 0.9]} ol={0.02} />
      <P k="box" c="#C2452D" ink={ink} p={[Wd * 0.5, H * 0.05, 0]} s={[Wd * 0.55, H * 0.12, Wd * 0.7]} ol={0.015} />
      <P k="sphere" c="#FFFFFF" noOutline p={[0, H * 0.9, 0]} s={0.04} />
    </group>
  );
};

const BaldCap: React.FC<Prop3DProps> = ({ ink, h, w }) => {
  const H = h / 100, Wd = w / 100;
  return (
    <group>
      <P k="sphere" c="#F0C29E" ink={ink} p={[0, H * 0.2, 0]} s={[Wd, H * 1.5, Wd * 0.95]} ol={0.02} />
      <P k="sphere" c="#FFFFFF" noOutline op={0.55} p={[-Wd * 0.18, H * 0.75, Wd * 0.3]} s={[Wd * 0.3, H * 0.25, 0.05]} />
    </group>
  );
};

const Ball: React.FC<Prop3DProps> = ({ ink, h }) => (
  <group>
    <P k="sphere" c="#E5463B" ink={ink} p={[0, h / 200, 0]} s={h / 100} />
    <P k="torus" a={[0.06]} c="#FFFFFF" noOutline p={[0, h / 200, 0]} r={[0.3, 0.4, 0]} s={(h / 100) * 0.5} />
  </group>
);

const IceCream: React.FC<Prop3DProps> = ({ ink, h, w, st }) => {
  const H = h / 100, Wd = w / 100;
  return (
    <group>
      <P k="cone" c="#D9A05B" ink={ink} p={[0, H * 0.3, 0]} r={[Math.PI, 0, 0]} s={[Wd, H * 0.6, Wd]} ol={0.02} />
      <P k="sphere" c="#F7A1C4" ink={ink} p={[0, H * 0.7, 0]} s={Wd * 1.1 * eat(st)} ol={0.02} />
      {st !== 3 ? <P k="sphere" c="#FFFFFF" ink={ink} p={[0, H * 0.92, 0]} s={Wd * 0.7} ol={0.02} /> : null}
      <P k="sphere" c="#C8102E" ink={ink} p={[0, H * 1.08, 0]} s={Wd * 0.25} ol={0.012} />
    </group>
  );
};

const Cupcake: React.FC<Prop3DProps> = ({ ink, h, w, st, frame }) => {
  const H = h / 100, Wd = w / 100;
  return (
    <group scale={eat(st)}>
      <P k="cyl" a={[0.5, 0.38]} c="#7FB8E8" ink={ink} p={[0, H * 0.22, 0]} s={[Wd, H * 0.44, Wd]} ol={0.02} />
      <P k="sphere" c="#FFF1F5" ink={ink} p={[0, H * 0.55, 0]} s={[Wd * 1.05, H * 0.55, Wd * 1.05]} ol={0.02} />
      <P k="cyl" a={[0.5, 0.5]} c="#FFD54F" ink={ink} p={[0, H * 0.95, 0]} s={[0.04, H * 0.35, 0.04]} ol={0.01} />
      <P k="sphere" c="#FF9B2E" e="#FF7A00" noOutline p={[0, H * 1.18 + Math.sin(frame * 0.8) * 0.01, 0]} s={[0.05, 0.09, 0.05]} />
    </group>
  );
};

const Hose: React.FC<Prop3DProps> = ({ ink, h, w }) => {
  const H = h / 100, Wd = w / 100;
  return (
    <group>
      <P k="torus" a={[0.18]} c="#3BA55C" ink={ink} p={[-Wd * 0.2, H * 0.3, 0]} r={[Math.PI / 2, 0, 0]} s={[Wd * 0.55, Wd * 0.55, H * 0.4]} ol={0.02} />
      <P k="cyl" a={[0.5, 0.5]} c="#F2B134" ink={ink} p={[Wd * 0.4, H * 0.35, 0]} r={[0, 0, Math.PI / 2]} s={[H * 0.28, Wd * 0.4, H * 0.28]} ol={0.02} />
      {/* the water itself is the 2D "jet" effect: it has to reach whoever it hits */}
    </group>
  );
};

const Bucket: React.FC<Prop3DProps> = ({ ink, h, w, st }) => {
  const H = h / 100, Wd = w / 100;
  const lib = useDress();
  if (lib?.models.bucket) {   // Poly Haven wooden bucket, cel-shaded; water drawn on top
    return (
      <group rotation={[0, 0, st === 1 ? 1.4 : 0]}>
        <M lib={lib} k="bucket" h={H} p={[0, 0, 0]} ink={ink} ol={0.012} />
        {st !== 1 ? <P k="cyl" a={[0.5, 0.5]} c="#9ED6F5" noOutline p={[0, H * 0.86, 0]} s={[Wd * 0.8, 0.02, Wd * 0.8]} /> : null}
      </group>
    );
  }
  return (
    <group rotation={[0, 0, st === 1 ? 1.4 : 0]}>
      <P k="cyl" a={[0.5, 0.4]} c="#4C8BF5" ink={ink} p={[0, H * 0.5, 0]} s={[Wd, H, Wd]} />
      {st !== 1 ? <P k="cyl" a={[0.5, 0.5]} c="#9ED6F5" noOutline p={[0, H * 0.96, 0]} s={[Wd * 0.92, 0.02, Wd * 0.92]} /> : null}
      <P k="torus" a={[0.06, Math.PI]} c="#2F5FB5" ink={ink} p={[0, H, 0]} s={[Wd * 0.9, H * 0.6, Wd * 0.9]} ol={0.012} />
    </group>
  );
};

const Frisbee: React.FC<Prop3DProps> = ({ ink, h, w }) => (
  <P k="cyl" a={[0.5, 0.42]} c="#3D9BE9" ink={ink} p={[0, h / 200, 0]} s={[w / 100, h / 100, w / 100]} ol={0.015} />
);

const Flower: React.FC<Prop3DProps> = ({ ink, h }) => {
  const H = h / 100;
  return (
    <group>
      <P k="cyl" a={[0.5, 0.5]} c="#3E9A4C" ink={ink} p={[0, H * 0.4, 0]} s={[0.04, H * 0.8, 0.04]} ol={0.012} />
      {Array.from({ length: 8 }, (_, i) => (
        <P key={i} k="sphere" c="#F5C542" ink={ink} p={[Math.cos(i * 0.785) * 0.12, H * 0.85 + Math.sin(i * 0.785) * 0.12, 0]} s={[0.1, 0.1, 0.04]} ol={0.01} />
      ))}
      <P k="sphere" c="#7A4A22" ink={ink} p={[0, H * 0.85, 0.02]} s={[0.12, 0.12, 0.06]} ol={0.012} />
    </group>
  );
};

const Sign: React.FC<Prop3DProps> = ({ ink, h, w }) => {
  const H = h / 100, Wd = w / 100;
  return (
    <group>
      <P k="box" c="#D9B98A" ink={ink} p={[0, H * 0.62, 0]} s={[Wd, H * 0.7, 0.04]} ol={0.02} />
      <P k="cyl" a={[0.5, 0.5]} c="#9A6A3E" ink={ink} p={[0, H * 0.15, -0.03]} s={[0.05, H * 0.35, 0.05]} ol={0.012} />
      {/* a hand-drawn smiley (letters stay in the 2D overlay layer if ever needed) */}
      <P k="torus" a={[0.1, Math.PI]} c="#2B2B2B" noOutline p={[0, H * 0.55, 0.03]} r={[0, 0, Math.PI]} s={[Wd * 0.45, H * 0.3, 0.02]} />
      {[-1, 1].map((s) => <P key={s} k="sphere" c="#2B2B2B" noOutline p={[s * Wd * 0.15, H * 0.75, 0.03]} s={[0.06, 0.08, 0.02]} />)}
    </group>
  );
};

const Box: React.FC<Prop3DProps> = ({ ink, h, w, st }) => {
  const H = h / 100, Wd = w / 100;
  const lib = useDress();
  if (lib?.models.box) {   // Poly Haven cardboard box, long side to the camera, flaps open
    return (
      <group rotation={[0, 0, st === 1 ? 0.3 : 0]}>
        <M lib={lib} k="box" h={Wd} by="z" p={[0, 0, 0]} ry={Math.PI / 2} ink={ink} ol={0.014} />
      </group>
    );
  }
  return (
    <group rotation={[0, 0, st === 1 ? 0.3 : 0]}>
      <P k="box" c="#C99A62" ink={ink} p={[0, H * 0.5, 0]} s={[Wd, H, Wd * 0.8]} />
      <P k="box" c="#B08550" noOutline p={[0, H * 0.6, Wd * 0.405]} s={[Wd * 0.25, H * 0.12, 0.01]} />
      <P k="box" c="#C99A62" ink={ink} p={[-Wd * 0.3, H + 0.02, 0]} r={[0, 0, 0.5]} s={[Wd * 0.45, 0.03, Wd * 0.8]} ol={0.015} />
    </group>
  );
};

// ------------------------------------------------------------------ pet series props
const Sausage: React.FC<Prop3DProps> = ({ ink, h, w, st }) => (
  <group scale={eat(st)}>
    <P k="capsule" a={[1]} c="#B5523B" ink={ink} p={[0, h / 200, 0]} r={[0, 0, Math.PI / 2 + 0.15]} s={[h / 200, w / 300, h / 200]} ol={0.018} />
  </group>
);

const Yarn: React.FC<Prop3DProps> = ({ ink, h }) => (
  <group>
    <P k="sphere" c="#D8433B" ink={ink} p={[0, h / 200, 0]} s={h / 100} />
    {[0, 1, 2].map((i) => <P key={i} k="torus" a={[0.05]} c="#A92E28" noOutline p={[0, h / 200, 0]} r={[i * 1.0, i * 0.7, 0]} s={(h / 100) * 0.52} />)}
  </group>
);

const Vacuum: React.FC<Prop3DProps> = ({ ink, h, w, st, frame }) => {
  const H = h / 100, Wd = w / 100;
  const on = st === 2, broken = st === 1;
  const jit = on ? Math.sin(frame * 2.1) * 0.02 : 0;
  return (
    <group rotation={[0, 0, broken ? 1.2 : jit]}>
      <P k="box" c="#5B6F8A" ink={ink} p={[0, 0.08, 0]} s={[Wd, 0.16, Wd * 0.6]} />
      <P k="capsule" a={[1]} c="#E5463B" ink={ink} p={[-Wd * 0.15, H * 0.4, 0]} s={[Wd * 0.28, H * 0.22, Wd * 0.28]} />
      <P k="cyl" a={[0.5, 0.5]} c="#9AA9B3" ink={ink} p={[-Wd * 0.2, H * 0.8, 0]} r={[0, 0, 0.15]} s={[0.06, H * 0.5, 0.06]} ol={0.015} />
      <P k="box" c="#2B2F36" ink={ink} p={[-Wd * 0.27, H * 1.03, 0]} s={[0.3, 0.08, 0.08]} ol={0.012} />
      {on ? <P k="sphere" c="#FFE066" e="#FFD000" noOutline p={[Wd * 0.05, H * 0.5, Wd * 0.17]} s={0.07} /> : null}
    </group>
  );
};

const Vase: React.FC<Prop3DProps> = ({ ink, h, w, st }) => {
  const H = h / 100, Wd = w / 100;
  const lib = useDress();
  if (st === 1) {
    return (
      <group>
        {[[-0.2, 0.2], [0.1, -0.5], [0.25, 0.7], [-0.05, 1.4]].map(([u, r], i) => (
          <P key={i} k="box" c="#3D7FD0" ink={ink} p={[u * Wd * 2, 0.04, (i % 2 - 0.5) * 0.2]} r={[0, r, r]} s={[Wd * 0.4, 0.05, Wd * 0.3]} ol={0.012} />
        ))}
      </group>
    );
  }
  if (lib?.models.vase) return <M lib={lib} k="vase" h={H} p={[0, 0, 0]} ink={ink} ol={0.012} />;
  return (
    <group>
      <P k="lathe" a={[0, 0, Wd * 0.35, 0, Wd * 0.5, H * 0.35, Wd * 0.3, H * 0.75, Wd * 0.22, H * 0.85, Wd * 0.3, H, 0, H]} c="#3D7FD0" ink={ink} />
      <P k="torus" a={[0.1]} c="#F5C542" noOutline p={[0, H * 0.4, 0]} r={[Math.PI / 2, 0, 0]} s={[Wd * 0.98, Wd * 0.98, Wd * 0.5]} />
    </group>
  );
};

const CookieJar: React.FC<Prop3DProps> = ({ ink, h, w, st }) => {
  const H = h / 100, Wd = w / 100;
  if (st === 1) {
    return (
      <group>
        {[-0.3, 0.1, 0.35].map((u, i) => <P key={i} k="box" c="#E9E2D6" ink={ink} p={[u * Wd * 2, 0.04, 0]} r={[0, u * 3, u]} s={[Wd * 0.4, 0.05, Wd * 0.3]} ol={0.012} />)}
        {[-0.5, -0.1, 0.3, 0.6].map((u, i) => <P key={`c${i}`} k="cyl" a={[0.5, 0.5]} c="#C98F52" ink={ink} p={[u * Wd * 2, 0.03, 0.2]} s={[0.12, 0.04, 0.12]} ol={0.01} />)}
      </group>
    );
  }
  return (
    <group>
      <P k="cyl" a={[0.5, 0.5]} c="#E9E2D6" ink={ink} op={1} p={[0, H * 0.42, 0]} s={[Wd, H * 0.84, Wd]} />
      <P k="cyl" a={[0.5, 0.5]} c="#C98F52" noOutline p={[0, H * 0.3, Wd * 0.48]} r={[Math.PI / 2, 0, 0]} s={[Wd * 0.4, 0.02, Wd * 0.4]} />
      <P k="sphere" c="#B5485B" ink={ink} p={[0, H * 0.9, 0]} s={[Wd * 1.05, H * 0.18, Wd * 1.05]} ol={0.015} />
      <P k="sphere" c="#B5485B" ink={ink} p={[0, H * 1.0, 0]} s={Wd * 0.25} ol={0.012} />
    </group>
  );
};

const Newspaper: React.FC<Prop3DProps> = ({ ink, h, w }) => (
  <P k="cyl" a={[0.5, 0.5]} c="#EDEAE2" ink={ink} p={[0, h / 100, 0]} r={[0, 0, Math.PI / 2]} s={[h / 50, w / 100, h / 50]} ol={0.015} />
);

const Cushion: React.FC<Prop3DProps> = ({ ink, h, w }) => (
  <P k="sphere" c="#F5C542" ink={ink} p={[0, h / 200, 0]} s={[w / 100, h / 100, w / 140]} />
);

export const PROPS3D_FAMILY: Record<string, React.FC<Prop3DProps>> = {
  beanie: Beanie, cap: Cap, bald_cap: BaldCap, bald_cap_2: BaldCap, bald_cap_3: BaldCap, ball: Ball, ice_cream: IceCream, cupcake: Cupcake, hose: Hose,
  family_bucket: Bucket, frisbee: Frisbee, flower: Flower, family_sign: Sign, box: Box,
  sausage: Sausage, yarn: Yarn, vacuum: Vacuum, vase: Vase, vase_2: Vase, cookie_jar: CookieJar, newspaper: Newspaper, cushion: Cushion,
};
