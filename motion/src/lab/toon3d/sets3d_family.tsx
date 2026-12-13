// toon3d/sets3d_family.tsx: landscape sets (stage 1920x1080 px, ground y=900) for the Leo & Mia family series and
// the pet series: front yard, school playground, living room. Primitives only. Marks/surfaces must match
// lab/toon/series/leomia.json (yard: bench top 760; playground: slide top 560, bench 770, frame 560; living: sofa 760).
import React from "react";
import { P, wx, wy } from "./kit";

type FP = { set: string; weather: string; frame: number; pal: Record<string, string>; ink: string };

const G = 900; // ground line (px)

const Sky: React.FC<{ evening: boolean }> = ({ evening }) => (
  <group>
    <mesh position={[0, 6, -30]}>
      <planeGeometry args={[160, 70]} />
      <meshBasicMaterial color={evening ? "#F6B37A" : "#9AD6F2"} />
    </mesh>
    <mesh position={[0, 30, -29.9]}>
      <planeGeometry args={[160, 40]} />
      <meshBasicMaterial color={evening ? "#7E7BC4" : "#6DBEEA"} />
    </mesh>
    <P k="sphere" c={evening ? "#FF9A4D" : "#FFF3B0"} e={evening ? "#FF8A3D" : "#FFE98A"} noOutline shadow={false} p={[evening ? -18 : 16, evening ? 3 : 14, -29]} s={4} />
    {[[-14, 11], [6, 13], [22, 9]].map(([x, y], i) => (
      <group key={i} position={[x, y, -28]}>
        {[-1, 0, 1].map((u) => <P key={u} k="sphere" c="#FFFFFF" noOutline shadow={false} p={[u * 1.6, u === 0 ? 0.5 : 0, 0]} s={[2.6, 1.8, 0.5]} />)}
      </group>
    ))}
  </group>
);

const Ground: React.FC<{ c: string; dark: string; y?: number }> = ({ c, dark, y = G }) => (
  <group>
    <mesh position={[0, wy(y) - 10, 4]} receiveShadow>
      <boxGeometry args={[120, 20, 40]} />
      <meshToonMaterial color={c} />
    </mesh>
    <mesh position={[0, wy(y) + 0.001, -12]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
      <planeGeometry args={[120, 14]} />
      <meshToonMaterial color={dark} />
    </mesh>
  </group>
);

const Tree: React.FC<{ x: number; z: number; ink: string; s?: number }> = ({ x, z, ink, s = 1 }) => (
  <group position={[wx(x), wy(G), z]} scale={s}>
    <P k="cyl" a={[0.35, 0.5]} c="#8A5A36" ink={ink} p={[0, 2.2, 0]} s={[0.7, 4.4, 0.7]} />
    {[[0, 5.6, 2.6], [-1.5, 4.8, 1.9], [1.6, 4.9, 2.0], [0.4, 6.6, 1.8]].map(([u, v, r], i) => (
      <P key={i} k="sphere" c={i % 2 ? "#5FA552" : "#6DB85E"} ink={ink} p={[u, v, 0]} s={r} />
    ))}
  </group>
);

const Yard: React.FC<FP> = ({ pal, ink, frame, weather }) => {
  const sw = Math.sin(frame * 0.05) * 0.06;
  return (
    <group>
      <Sky evening={weather === "evening"} />
      <Ground c={pal.grass ?? "#7CC46A"} dark={pal.grass_dark ?? "#5FA552"} />
      {/* street + far houses behind the fence */}
      <P k="box" c="#9AA3AD" noOutline p={[0, wy(G) + 0.02, -6]} s={[80, 0.04, 3]} />
      {[-14, -3, 8, 19].map((x, i) => (
        <group key={i} position={[x, wy(G), -11]}>
          <P k="box" c={["#E8D3B0", "#CFE0EE", "#F0C9C0", "#D8E8C8"][i]} ink={ink} p={[0, 1.6, 0]} s={[4, 3.2, 2]} />
          <P k="cone" a={[]} c="#9C5A48" ink={ink} p={[0, 3.9, 0]} r={[0, Math.PI / 4, 0]} s={[4.4, 1.6, 3]} />
        </group>
      ))}
      {/* the family house (left) */}
      <group position={[wx(330), wy(G), -2.6]}>
        <P k="box" c={pal.wall ?? "#F3E3C3"} ink={ink} p={[0, 2.6, 0]} s={[6.4, 5.2, 3]} />
        <P k="cone" c={pal.roof ?? "#C8553D"} ink={ink} p={[0, 6.3, 0]} r={[0, Math.PI / 4, 0]} s={[6.6, 2.6, 4.2]} />
        <P k="box" c="#7E5536" ink={ink} p={[0.2, 1.3, 1.52]} s={[1.4, 2.6, 0.08]} />
        <P k="sphere" c="#F5C542" noOutline p={[0.7, 1.3, 1.6]} s={0.12} />
        {[-2, 2].map((x) => (
          <group key={x} position={[x, 3.5, 1.52]}>
            <P k="box" c="#BFE4F5" ink={ink} s={[1.3, 1.2, 0.06]} ol={0.02} />
            <P k="box" c="#FFFFFF" noOutline p={[0, 0, 0.04]} s={[0.08, 1.2, 0.02]} />
          </group>
        ))}
        <P k="box" c={pal.wall_dark ?? "#D9C39A"} ink={ink} p={[0.2, 0.12, 2.1]} s={[2.4, 0.24, 1.2]} />
      </group>
      {/* path */}
      <P k="box" c={pal.path ?? "#E9D9B8"} noOutline p={[wx(400), wy(G) + 0.01, 0.6]} s={[1.6, 0.02, 5]} />
      {/* tree + rope swing */}
      <Tree x={1060} z={-1.6} ink={ink} />
      <group position={[wx(1240), wy(G) + 4.7, -1.4]} rotation={[sw, 0, 0]}>
        {[-0.45, 0.45].map((x) => <P key={x} k="cyl" a={[0.5, 0.5]} c="#C9A56B" ink={ink} p={[x, -1.75, 0]} s={[0.04, 3.5, 0.04]} ol={0.01} />)}
        <P k="box" c={pal.wood ?? "#B07A4E"} ink={ink} p={[0, -3.5, 0]} s={[1.2, 0.12, 0.45]} />
      </group>
      {/* bench (surface top 760) */}
      <group position={[wx(620), wy(760), -0.4]}>
        <P k="box" c={pal.wood ?? "#B07A4E"} ink={ink} p={[0, -0.06, 0]} s={[1.7, 0.12, 0.6]} />
        {[-0.7, 0.7].map((x) => <P key={x} k="box" c={pal.wood_dark ?? "#7E5536"} ink={ink} p={[x, -0.75, 0]} s={[0.12, 1.3, 0.5]} />)}
      </group>
      {/* picket fence (right) */}
      {Array.from({ length: 12 }, (_, i) => (
        <P key={i} k="box" c={pal.fence ?? "#FFFFFF"} ink={ink} ol={0.02} p={[wx(1330 + i * 60), wy(G) + 0.6, -3.2]} s={[0.36, 1.2, 0.1]} />
      ))}
      <P k="box" c={pal.fence ?? "#FFFFFF"} ink={ink} ol={0.02} p={[wx(1660), wy(G) + 0.8, -3.25]} s={[7.4, 0.14, 0.08]} />
      {[[300, 1], [1600, 0.7], [1840, 0.9]].map(([x, s], i) => (
        <P key={`b${i}`} k="sphere" c="#5FA552" ink={ink} p={[wx(x), wy(G) + 0.3 * s, -1.0]} s={[1.4 * s, 0.9 * s, 0.9 * s]} />
      ))}
    </group>
  );
};

const Playground: React.FC<FP> = ({ pal, ink, weather }) => (
  <group>
    <Sky evening={weather === "evening"} />
    <Ground c="#8CCB77" dark="#6FB05F" />
    {/* school behind the fence */}
    <group position={[2, wy(G), -14]}>
      <P k="box" c="#E8B58C" ink={ink} p={[0, 3.2, 0]} s={[22, 6.4, 3]} />
      {Array.from({ length: 8 }, (_, i) => <P key={i} k="box" c="#BFE4F5" ink={ink} ol={0.02} p={[-8.4 + i * 2.4, 3.6, 1.52]} s={[1.3, 1.4, 0.06]} />)}
      <P k="box" c="#5B8DD9" ink={ink} p={[0, 6.8, 0.3]} s={[23, 0.5, 3.6]} />
    </group>
    {Array.from({ length: 34 }, (_, i) => <P key={i} k="cyl" a={[0.5, 0.5]} c="#6B7A88" noOutline p={[-17 + i * 1.0, wy(G) + 0.9, -6]} s={[0.05, 1.8, 0.05]} />)}
    <P k="box" c="#6B7A88" noOutline p={[0, wy(G) + 1.8, -6]} s={[34, 0.08, 0.08]} />
    {/* slide: ladder at 200, platform top 560 (x 200-320), ramp down to 420,900 */}
    <group position={[0, 0, -0.4]}>
      {[wx(205), wx(315)].map((x) => <P key={x} k="cyl" a={[0.5, 0.5]} c="#E5463B" ink={ink} p={[x, (wy(560) + wy(G)) / 2, -0.4]} s={[0.12, wy(560) - wy(G), 0.12]} />)}
      {[wx(205), wx(315)].map((x) => <P key={`f${x}`} k="cyl" a={[0.5, 0.5]} c="#E5463B" ink={ink} p={[x, (wy(560) + wy(G)) / 2, 0.4]} s={[0.12, wy(560) - wy(G), 0.12]} />)}
      <P k="box" c="#F5C542" ink={ink} p={[wx(260), wy(560) - 0.08, 0]} s={[1.4, 0.16, 1.0]} />
      {[0, 1, 2, 3].map((i) => <P key={i} k="box" c="#F5C542" ink={ink} ol={0.015} p={[wx(160), wy(G) + 0.7 + i * 0.75, 0]} s={[0.1, 0.08, 0.9]} />)}
      <P k="box" c="#E5463B" ink={ink} p={[(wx(320) + wx(440)) / 2 + 0.15, (wy(560) + wy(G)) / 2 - 0.1, 0]} r={[0, 0, -Math.atan2(wy(560) - wy(G), wx(440) - wx(320))]}
        s={[Math.hypot(wy(560) - wy(G), wx(440) - wx(320)) + 0.4, 0.1, 0.9]} />
    </group>
    {/* bench 680-840, top 770 */}
    <group position={[wx(760), wy(770), -0.5]}>
      <P k="box" c="#5B8DD9" ink={ink} p={[0, -0.06, 0]} s={[1.7, 0.12, 0.6]} />
      {[-0.7, 0.7].map((x) => <P key={x} k="box" c="#3B5D9A" ink={ink} p={[x, -0.65, 0]} s={[0.12, 1.1, 0.5]} />)}
    </group>
    {/* sandbox */}
    <group position={[wx(980), wy(G), 0.2]}>
      <P k="box" c={pal.wood ?? "#B07A4E"} ink={ink} p={[0, 0.15, 0]} s={[2.8, 0.3, 1.6]} />
      <P k="box" c="#F2D49B" noOutline p={[0, 0.29, 0]} s={[2.6, 0.04, 1.4]} />
      <P k="cone" c="#E5463B" ink={ink} p={[0.6, 0.45, 0.2]} r={[Math.PI, 0, 0.3]} s={[0.3, 0.35, 0.3]} ol={0.015} />
    </group>
    {/* climbing frame 1380-1540, top 560 */}
    <group position={[0, 0, -0.6]}>
      {[1385, 1535].flatMap((x) => [-0.4, 0.4].map((z) => (
        <P key={`${x}${z}`} k="cyl" a={[0.5, 0.5]} c="#3BA55C" ink={ink} p={[wx(x), (wy(560) + wy(G)) / 2, z]} s={[0.1, wy(560) - wy(G), 0.1]} />
      )))}
      {[0, 1, 2, 3, 4].map((i) => <P key={i} k="cyl" a={[0.5, 0.5]} c="#F5C542" ink={ink} ol={0.015} p={[wx(1460), wy(G) + 0.7 * (i + 1), 0.4]} r={[0, 0, Math.PI / 2]} s={[0.06, 1.5, 0.06]} />)}
      <P k="box" c="#3BA55C" ink={ink} p={[wx(1460), wy(560) - 0.06, 0]} s={[1.6, 0.12, 0.9]} />
    </group>
    <Tree x={1850} z={-2.5} ink={ink} s={0.9} />
  </group>
);

const Living: React.FC<FP> = ({ pal, ink, frame, weather }) => (
  <group>
    <Ground c={pal.floor ?? "#C98F5E"} dark="#B07A4E" />
    {[...Array(14)].map((_, i) => <P key={i} k="box" c="#B98250" noOutline p={[-13 + i * 2, wy(G) + 0.005, 1]} s={[0.03, 0.01, 12]} />)}
    {/* back wall */}
    <mesh position={[0, 8, -2.6]} receiveShadow>
      <planeGeometry args={[60, 30]} />
      <meshToonMaterial color={pal.wall ?? "#F3E3C3"} />
    </mesh>
    <P k="box" c={pal.wall_dark ?? "#D9C39A"} noOutline p={[0, wy(G) + 0.3, -2.55]} s={[60, 0.6, 0.05]} />
    {/* window with curtains */}
    <group position={[wx(960), wy(420), -2.5]}>
      <mesh position={[0, 0, 0]}><planeGeometry args={[4.2, 3]} /><meshBasicMaterial color={weather === "evening" ? "#F6B37A" : "#9AD6F2"} /></mesh>
      <P k="box" c="#FFFFFF" ink={ink} p={[0, 0, 0.05]} s={[0.12, 3, 0.08]} ol={0.015} />
      <P k="box" c="#FFFFFF" ink={ink} p={[0, -1.55, 0.12]} s={[4.6, 0.12, 0.3]} ol={0.015} />
      {[-1, 1].map((s) => <P key={s} k="box" c="#E5463B" ink={ink} p={[s * 2.5, -0.1 + Math.sin(frame * 0.04 + s) * 0.02, 0.15]} s={[0.9, 3.6, 0.1]} />)}
    </group>
    {/* mirror on the left wall */}
    <group position={[wx(300), wy(560), -2.45]}>
      <P k="box" c={pal.wood ?? "#B07A4E"} ink={ink} s={[1.5, 2.6, 0.08]} />
      <P k="box" c="#CFE8F2" noOutline p={[0, 0, 0.05]} s={[1.25, 2.35, 0.02]} />
      <P k="box" c="#FFFFFF" noOutline op={0.6} p={[-0.3, 0.4, 0.07]} r={[0, 0, 0.6]} s={[0.12, 1.2, 0.01]} />
    </group>
    {/* sofa 690-1230 (wide enough for Grandpa and a pet side by side), seat top 760 */}
    <group position={[wx(960), wy(G), -0.9]}>
      <P k="box" c={pal.rug ?? "#5B8DD9"} ink={ink} p={[0, 0.45, 0]} s={[5.4, 0.9, 1.4]} />
      <P k="box" c="#6D9BE3" ink={ink} p={[0, (wy(760) - wy(G)) - 0.1, 0.1]} s={[5.1, 0.2, 1.2]} />
      <P k="box" c={pal.rug ?? "#5B8DD9"} ink={ink} p={[0, 1.7, -0.55]} s={[5.4, 1.6, 0.4]} />
      {[-1, 1].map((s) => <P key={s} k="box" c={pal.rug ?? "#5B8DD9"} ink={ink} p={[s * 2.6, 1.0, 0]} s={[0.4, 1.2, 1.4]} />)}
      <P k="box" c="#F5C542" ink={ink} p={[-1.9, 1.65, -0.2]} r={[0, 0, 0.2]} s={[0.8, 0.7, 0.25]} />
    </group>
    {/* rug */}
    <P k="cyl" a={[0.5, 0.5]} c="#E9A23B" noOutline p={[wx(960), wy(G) + 0.01, 0.8]} s={[7, 0.02, 2.4]} />
    {/* TV on a stand */}
    <group position={[wx(1640), wy(G), -1.6]}>
      <P k="box" c={pal.wood_dark ?? "#7E5536"} ink={ink} p={[0, 0.45, 0]} s={[2.2, 0.9, 0.8]} />
      <P k="box" c="#22262E" ink={ink} p={[0, 1.75, 0]} s={[2.4, 1.5, 0.12]} />
      <P k="box" c="#3C6FA8" e="#1E3A5A" noOutline p={[0, 1.75, 0.07]} s={[2.2, 1.3, 0.01]} />
    </group>
    {/* door frame right + picture frames */}
    <P k="box" c="#FFFFFF" ink={ink} p={[wx(1820), wy(G) + 2.2, -2.5]} s={[1.8, 4.4, 0.06]} />
    <P k="box" c="#B98A5E" noOutline p={[wx(1820), wy(G) + 2.1, -2.46]} s={[1.5, 4.1, 0.02]} />
    {[[600, 450, "#F5C542"], [1330, 430, "#7CC46A"]].map(([x, y, c], i) => (
      <group key={i} position={[wx(x as number), wy(y as number), -2.5]}>
        <P k="box" c={pal.wood_dark ?? "#7E5536"} ink={ink} s={[1.1, 0.9, 0.06]} ol={0.015} />
        <P k="box" c={c as string} noOutline p={[0, 0, 0.04]} s={[0.85, 0.65, 0.02]} />
      </group>
    ))}
    <pointLight position={[wx(500), wy(300), 1]} intensity={8} distance={14} color="#FFD9A0" />
  </group>
);

export const FamilySet: React.FC<FP> = (p) => (
  <group>
    {p.set === "playground" ? <Playground {...p} /> : p.set === "living" ? <Living {...p} /> : <Yard {...p} />}
    <hemisphereLight args={[p.weather === "evening" ? "#FFD2A8" : "#DDF1FF", p.set === "living" ? "#8A6040" : "#6FA85E", 1.25]} />
    <directionalLight position={[0, 3, 20]} intensity={0.45} color="#FFFFFF" />
  </group>
);

/** ground / raised surfaces for depth (px, matches the series marks) */
export const FAMILY_STAGE: Record<string, { ground: number; gz: number; surfs: { x0: number; x1: number; top: number; z: number }[] }> = {
  yard: { ground: G, gz: 0.3, surfs: [{ x0: 540, x1: 700, top: 760, z: -0.4 }] },
  playground: { ground: G, gz: 0.3, surfs: [{ x0: 200, x1: 320, top: 560, z: -0.4 }, { x0: 680, x1: 840, top: 770, z: -0.5 }, { x0: 1380, x1: 1540, top: 560, z: -0.6 }] },
  living: { ground: G, gz: 0.4, surfs: [{ x0: 700, x1: 1220, top: 760, z: -0.6 }] },
};
