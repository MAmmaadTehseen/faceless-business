// toon3d/sets3d_family.tsx: landscape sets (stage 1920x1080 px, ground y=900) for the Leo & Mia family series and
// the pet series: front yard, school playground, living room. Primitives only. Marks/surfaces must match
// lab/toon/series/leomia.json (yard: bench top 760; playground: slide top 560, bench 770, frame 560; living: sofa 760).
import React from "react";
import { P, wx, wy } from "./kit";
import { Dress, M, useDress, useTexMat } from "./dress";

type FP = { set: string; weather: string; frame: number; pal: Record<string, string>; ink: string; lib: Dress | null };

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

const Grass: React.FC<{ lib: Dress | null; c: string }> = ({ lib, c }) => {
  const m = useTexMat(lib, "grass", [24, 4], c, 1.25);
  if (!lib?.tex.grass) return null;
  return (
    <mesh position={[0, wy(G) + 0.004, -2]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow material={m}>
      <planeGeometry args={[80, 16]} />
    </mesh>
  );
};

/** dressing shared by the outdoor sets: a model where the library has it, the primitive version otherwise */
const TreeM: React.FC<{ lib: Dress | null; k?: string; x: number; z: number; ink: string; h?: number; ry?: number }> = ({ lib, k = "tree", x, z, ink, h = 6.5, ry = 0 }) => (
  <M lib={lib} k={k} h={h} p={[wx(x), wy(G), z]} ry={ry} ink={ink} ol={0} fallback={<Tree x={x} z={z} ink={ink} s={h / 6.5} />} />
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

const Yard: React.FC<FP> = ({ pal, ink, frame, weather, lib }) => {
  const sw = Math.sin(frame * 0.05) * 0.06;
  return (
    <group>
      <Sky evening={weather === "evening"} />
      <Ground c={pal.grass ?? "#7CC46A"} dark={pal.grass_dark ?? "#5FA552"} />
      <Grass lib={lib} c={pal.grass ?? "#8FD07A"} />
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
      <TreeM lib={lib} x={1080} z={-1.9} ink={ink} h={6.6} />
      <TreeM lib={lib} k="tree2" x={1880} z={-5} ink={ink} h={5.2} ry={1.2} />
      <M lib={lib} k="hose_reel" h={0.9} p={[wx(700), wy(G) + 0.4, -1.08]} ink={ink} ol={0.012} />
      <M lib={lib} k="gnome" h={0.7} p={[wx(470), wy(G), -0.5]} ry={0.4} ink={ink} ol={0.012} />
      <M lib={lib} k="trash" h={1.3} p={[wx(60), wy(G), -1.4]} ink={ink} ol={0.015} />
      <M lib={lib} k="picnic" h={1.15} p={[wx(1500), wy(G), -2.4]} ry={Math.PI / 2} ink={ink} ol={0.015} />
      {[[860, -1.2], [905, -1.35], [1290, -2.6], [1350, -2.7], [1760, -2.6]].map(([x, z], i) => (
        <M key={`fl${i}`} lib={lib} k="flower" h={0.55} p={[wx(x), wy(G), z]} ry={i} ink={ink} ol={0} />
      ))}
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
        <M key={`b${i}`} lib={lib} k="bush" h={1.1 * s} p={[wx(x), wy(G), -1.2]} ry={i * 2} ink={ink} ol={0} fallback={
          <P k="sphere" c="#5FA552" ink={ink} p={[wx(x), wy(G) + 0.3 * s, -1.0]} s={[1.4 * s, 0.9 * s, 0.9 * s]} />} />
      ))}
    </group>
  );
};

const Playground: React.FC<FP> = ({ pal, ink, weather, lib }) => (
  <group>
    <Sky evening={weather === "evening"} />
    <Ground c="#8CCB77" dark="#6FB05F" />
    <Grass lib={lib} c="#9AD584" />
    <TreeM lib={lib} k="tree2" x={-120} z={-4} ink={ink} h={6} />
    <TreeM lib={lib} x={1150} z={-4.5} ink={ink} h={5.6} ry={2} />
    {[[560, -1.6], [1240, -1.8], [1700, -1.4]].map(([x, z], i) => (
      <M key={`pb${i}`} lib={lib} k="bush" h={1.0} p={[wx(x), wy(G), z]} ry={i * 2} ink={ink} ol={0} />
    ))}
    <M lib={lib} k="trash" h={1.3} p={[wx(1640), wy(G), -2.2]} ink={ink} ol={0.015} />
    <M lib={lib} k="bench" h={1.4} p={[wx(1220), wy(G), -3.4]} ink={ink} ol={0.012} />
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
    <TreeM lib={lib} x={1850} z={-2.5} ink={ink} h={5.8} ry={0.7} />
  </group>
);

const Living: React.FC<FP> = ({ pal, ink, frame, weather, lib }) => {
  const floor = useTexMat(lib, "floor_wood", [10, 3], "#FFFFFF", 1.05);
  const wall = useTexMat(lib, "wall_beige", [8, 4], pal.wall ?? "#FFF1D6", 1.45);
  const has = (k: string) => !!lib?.models[k];
  return (
    <group>
      {/* floor boards (photo texture through the toon ramp) + the front edge */}
      <mesh position={[0, wy(G), -2]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow material={floor}>
        <planeGeometry args={[60, 16]} />
      </mesh>
      <mesh position={[0, wy(G) - 10, 16]} receiveShadow>
        <boxGeometry args={[120, 20, 20]} />
        <meshToonMaterial color={pal.floor ?? "#C98F5E"} />
      </mesh>
      {/* back wall + skirting board */}
      <mesh position={[0, 8, -2.6]} receiveShadow material={wall}>
        <planeGeometry args={[60, 30]} />
      </mesh>
      <P k="box" c="#FFFFFF" ink={ink} ol={0.012} p={[0, wy(G) + 0.15, -2.55]} s={[60, 0.3, 0.08]} />
      {/* window with curtains (cloth folds: a row of soft cylinders) and a rod */}
      <group position={[wx(960), wy(400), -2.5]}>
        <mesh><planeGeometry args={[4.2, 3]} /><meshBasicMaterial color={weather === "evening" ? "#F6B37A" : "#BFE6F7"} /></mesh>
        <P k="sphere" c="#FFFFFF" noOutline shadow={false} p={[-0.8, 0.6, 0.02]} s={[1.6, 0.6, 0.01]} />
        <P k="box" c="#FFFFFF" ink={ink} p={[0, 0, 0.05]} s={[0.1, 3, 0.08]} ol={0.012} />
        <P k="box" c="#FFFFFF" ink={ink} p={[0, 0, 0.05]} s={[4.2, 0.1, 0.08]} ol={0.012} />
        <P k="box" c="#FFFFFF" ink={ink} p={[0, -1.55, 0.12]} s={[4.6, 0.12, 0.3]} ol={0.012} />
        <P k="cyl" a={[0.5, 0.5]} c="#8A5A36" ink={ink} p={[0, 1.75, 0.25]} r={[0, 0, Math.PI / 2]} s={[0.07, 6.6, 0.07]} ol={0.012} />
        {[-1, 1].map((sd) => (
          <group key={sd} position={[sd * 2.65, -0.05, 0.2]} rotation={[0, 0, Math.sin(frame * 0.04 + sd) * 0.01]}>
            {[0, 1, 2, 3].map((q) => (
              <P key={q} k="cyl" a={[0.5, 0.62]} c={q % 2 ? "#D9473C" : "#E5584B"} ink={ink} ol={0.012} p={[(q - 1.5) * 0.24, 0, 0]} s={[0.3, 3.6, 0.22]} />
            ))}
          </group>
        ))}
      </group>
      {/* sofa (Poly Haven sofa_02, seat top 760 px when 2.42 units high; seat spans x 720-1200) */}
      <M lib={lib} k="sofa" h={2.42} p={[wx(960), wy(G), -0.9]} ink={ink} ol={0.018} tint={pal.sofa ?? pal.rug ?? "#D9574A"} fallback={
        <group position={[wx(960), wy(G), -0.9]}>
          <P k="box" c={pal.rug ?? "#5B8DD9"} ink={ink} p={[0, 0.45, 0]} s={[5.4, 0.9, 1.4]} />
          <P k="box" c="#6D9BE3" ink={ink} p={[0, (wy(760) - wy(G)) - 0.1, 0.1]} s={[5.1, 0.2, 1.2]} />
          <P k="box" c={pal.rug ?? "#5B8DD9"} ink={ink} p={[0, 1.7, -0.55]} s={[5.4, 1.6, 0.4]} />
        </group>} />
      {has("pillows") ? <M lib={lib} k="pillows" h={0.75} p={[wx(745), wy(760), -1.75]} ry={0.25} ink={ink} ol={0.012} /> : null}
      {/* armchair + shelf + plants on the left */}
      <M lib={lib} k="armchair" h={2.2} p={[wx(260), wy(G), -1.5]} ry={0.5} ink={ink} ol={0.018} tint="#F2C14E" />
      <M lib={lib} k="shelf" h={1.1} p={[wx(330), wy(470), -2.5]} by="y" ink={ink} ol={0.012} />
      <M lib={lib} k="plant" h={1.9} p={[wx(560), wy(G), -1.9]} ink={ink} ol={0.012} />
      <M lib={lib} k="basket" h={0.6} p={[wx(130), wy(G), -0.6]} ink={ink} ol={0.012} />
      <M lib={lib} k="duck" h={0.28} p={[wx(160), wy(G) - 0.0, -0.55]} ry={0.6} ink={ink} ol={0.01} />
      {/* pictures + clock on the wall */}
      {[[600, 450, "#F5C542", "#7CC46A"], [1330, 620, "#7CC46A", "#5B8DD9"]].map(([x, y, a, b], i) => (
        <group key={`pic${i}`} position={[wx(x as number), wy(y as number), -2.52]}>
          <P k="box" c="#8A5A36" ink={ink} s={[1.2, 0.95, 0.07]} ol={0.012} />
          <P k="box" c="#FFF6E0" noOutline p={[0, 0, 0.04]} s={[1.0, 0.75, 0.02]} />
          <P k="sphere" c={a as string} noOutline p={[0.22, 0.12, 0.06]} s={[0.28, 0.28, 0.02]} />
          <P k="cone" c={b as string} noOutline p={[-0.15, -0.12, 0.06]} s={[0.6, 0.45, 0.02]} />
        </group>
      ))}
      <M lib={lib} k="wall_clock" h={0.85} p={[wx(1330), wy(380), -2.58]} ink={ink} ol={0.012} />
      {/* rug */}
      <P k="cyl" a={[0.5, 0.5]} c="#E9A23B" noOutline p={[wx(960), wy(G) + 0.01, 0.8]} s={[7, 0.02, 2.4]} />
      <P k="cyl" a={[0.5, 0.5]} c="#F4C66A" noOutline p={[wx(960), wy(G) + 0.015, 0.8]} s={[6.2, 0.02, 2.0]} />
      {/* TV on its stand (Poly Haven console + television) */}
      {has("tv_stand") && has("tv") ? (
        <group>
          <M lib={lib} k="tv_stand" h={1.25} p={[wx(1640), wy(G), -1.7]} ink={ink} ol={0.015} tint="#B07A4E" />
          <M lib={lib} k="tv" h={1.25} p={[wx(1640), wy(G) + 1.25, -1.7]} ink={ink} ol={0.015} />
          <M lib={lib} k="plant2" h={1.6} p={[wx(1420), wy(G), -2.0]} ink={ink} ol={0.012} />
        </group>
      ) : (
        <group position={[wx(1640), wy(G), -1.6]}>
          <P k="box" c={pal.wood_dark ?? "#7E5536"} ink={ink} p={[0, 0.45, 0]} s={[2.2, 0.9, 0.8]} />
          <P k="box" c="#22262E" ink={ink} p={[0, 1.75, 0]} s={[2.4, 1.5, 0.12]} />
        </group>
      )}
      {/* door (panelled) + boots */}
      <group position={[wx(1820), wy(G), -2.5]}>
        <P k="box" c="#FFFFFF" ink={ink} p={[0, 2.2, 0]} s={[1.8, 4.4, 0.06]} ol={0.015} />
        <P k="box" c="#B98A5E" ink={ink} ol={0.01} p={[0, 2.1, 0.04]} s={[1.5, 4.1, 0.04]} />
        {[[0, 3.1], [0, 1.2]].map(([u, v], i) => <P key={i} k="box" c="#A87A50" ink={ink} ol={0.008} p={[u, v, 0.08]} s={[1.1, 1.3, 0.03]} />)}
        <P k="sphere" c="#F5C542" ink={ink} ol={0.008} p={[0.55, 2.1, 0.12]} s={0.14} />
      </group>
      <M lib={lib} k="boots" h={0.55} p={[wx(1700), wy(G), -2.1]} ry={-0.4} ink={ink} ol={0.01} />
      <M lib={lib} k="lamp" h={1.1} p={[wx(960), wy(150), -1.2]} ink={ink} ol={0.012} />
      <pointLight position={[wx(500), wy(300), 1]} intensity={8} distance={14} color="#FFD9A0" />
    </group>
  );
};

export const FamilySet: React.FC<Omit<FP, "lib">> = (p0) => {
  const lib = useDress();
  const p = { ...p0, lib };
  return (
  <group>
    {p.set === "playground" ? <Playground {...p} /> : p.set === "living" ? <Living {...p} /> : <Yard {...p} />}
    <hemisphereLight args={[p.weather === "evening" ? "#FFD2A8" : "#DDF1FF", p.set === "living" ? "#8A6040" : "#6FA85E", 1.25]} />
    <directionalLight position={[0, 3, 20]} intensity={0.45} color="#FFFFFF" />
  </group>
  );
};

/** ground / raised surfaces for depth (px, matches the series marks) */
export const FAMILY_STAGE: Record<string, { ground: number; gz: number; surfs: { x0: number; x1: number; top: number; z: number }[] }> = {
  yard: { ground: G, gz: 0.3, surfs: [{ x0: 540, x1: 700, top: 760, z: -0.4 }] },
  playground: { ground: G, gz: 0.3, surfs: [{ x0: 200, x1: 320, top: 560, z: -0.4 }, { x0: 680, x1: 840, top: 770, z: -0.5 }, { x0: 1380, x1: 1540, top: 560, z: -0.6 }] },
  living: { ground: G, gz: 0.4, surfs: [{ x0: 720, x1: 1200, top: 760, z: -0.6 }] },
};
