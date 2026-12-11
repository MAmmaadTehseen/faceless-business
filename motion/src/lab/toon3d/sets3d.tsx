// toon3d/sets3d.tsx: the six sets as 3D stages. Surfaces sit exactly where the 2D layout puts them (series json marks:
// sand y=1500, kiosk counter 1235, pier 1480, post top 1240, rocks 1520, big rock 1250, kitchen counter 1400, shelf 990,
// sill 1360, table 1440), so the engine's physics stay valid; depth (z) only adds what the 2D sets painted flat.
import React, { useMemo } from "react";
import * as THREE from "three";
import { P, wx, wy } from "./kit";

export type Set3DProps = { series: string; set: string; weather: string; frame: number; pal: Record<string, string> };

const skyTexture = (top: string, bottom: string): THREE.Texture => {
  const c = document.createElement("canvas");
  c.width = 4;
  c.height = 256;
  const g = c.getContext("2d")!;
  const gr = g.createLinearGradient(0, 0, 0, 256);
  gr.addColorStop(0, top);
  gr.addColorStop(1, bottom);
  g.fillStyle = gr;
  g.fillRect(0, 0, 4, 256);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
};

const Sky: React.FC<{ top: string; bottom: string; z?: number; y?: number; size?: number }> = ({ top, bottom, z = -300, y = 40, size = 900 }) => {
  const tex = useMemo(() => skyTexture(top, bottom), [top, bottom]);
  return (
    <mesh position={[0, y, z]}>
      <planeGeometry args={[size * 1.6, size]} />
      <meshBasicMaterial map={tex} depthWrite={false} fog={false} />
    </mesh>
  );
};

const Cloud: React.FC<{ p: [number, number, number]; s: number; c?: string }> = ({ p, s, c = "#FFFFFF" }) => (
  <group position={p} scale={s}>
    {[[0, 0, 0, 1.4], [1.1, -0.2, 0.2, 1.1], [-1.1, -0.25, 0.1, 1.0], [0.4, 0.5, -0.1, 1.0]].map(([x, y, z, r], i) => (
      <P key={i} k="sphere" c={c} noOutline shadow={false} p={[x, y, z]} s={[r * 1.6, r * 1.1, r]} />
    ))}
  </group>
);

const Lighthouse: React.FC<{ p: [number, number, number]; s: number; ink: string }> = ({ p, s, ink }) => (
  <group position={p} scale={s}>
    {[0, 1, 2, 3, 4].map((i) => (
      <P key={i} k="cyl" a={[0.42 - i * 0.02, 0.44 - i * 0.02]} c={i % 2 ? "#FFFFFF" : "#D64545"} ink={ink} ol={0.04} p={[0, 0.9 + i * 1.8, 0]} s={[2, 1.8, 2]} />
    ))}
    <P k="cyl" a={[0.5, 0.5]} c="#FFF3C4" e="#B89C4A" ink={ink} ol={0.04} p={[0, 9.6, 0]} s={[1.2, 0.9, 1.2]} />
    <P k="cone" c="#2B2F36" ink={ink} ol={0.04} p={[0, 10.5, 0]} s={[1.6, 0.9, 1.6]} />
  </group>
);

// ------------------------------------------------------------------ Crab Watch
const SEASIDE = {
  sun: { top: "#59B7E8", bottom: "#DDF3F7", sea: "#2E8FB8", sun: "#FFF1B8", light: "#FFF4DE", li: 2.4, amb: "#BFE3F5", ai: 1.25 },
  sunset: { top: "#3B3E7A", bottom: "#F6A86B", sea: "#3A5F8F", sun: "#FFB36B", light: "#FFC08A", li: 2.0, amb: "#C79AB8", ai: 1.0 },
  rain: { top: "#6E7E8C", bottom: "#B9C4CC", sea: "#4A6F82", sun: "#DDE3E8", light: "#DDE6EE", li: 1.1, amb: "#A9B8C4", ai: 1.35 },
};

const Seaside: React.FC<Set3DProps & { ink: string }> = ({ set, weather, frame, pal, ink }) => {
  const W = SEASIDE[weather as keyof typeof SEASIDE] ?? SEASIDE.sun;
  const sandY = set === "pier" ? wy(1640) : set === "rocks" ? wy(1520) : wy(1500);
  const waveY = 0.06 * Math.sin(frame * 0.08);
  return (
    <group>
      <Sky top={W.top} bottom={W.bottom} />
      {weather !== "rain" ? (
        <P k="sphere" c={W.sun} e={W.sun} noOutline shadow={false} p={[weather === "sunset" ? -30 : -60, weather === "sunset" ? 24 : 95, -290]} s={weather === "sunset" ? 34 : 22} />
      ) : null}
      <Cloud p={[-40 + ((frame * 0.02) % 20), 70, -260]} s={7} c={weather === "rain" ? "#9AA6B0" : "#FFFFFF"} />
      <Cloud p={[55 - ((frame * 0.015) % 20), 88, -270]} s={6} c={weather === "rain" ? "#8E9AA4" : "#FFFFFF"} />
      <mesh position={[0, 3.0 + waveY, -150]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[900, 300]} />
        <meshToonMaterial color={W.sea} />
      </mesh>
      {[-12, -24, -40].map((z, i) => (
        <P key={i} k="box" c="#FFFFFF" noOutline shadow={false} op={0.55} p={[((frame * (0.03 + i * 0.01) + i * 7) % 30) - 15, 3.05 + waveY, z]} s={[3 + i, 0.02, 0.12]} />
      ))}
      <Lighthouse p={[set === "kiosk" ? 10 : 18, 3.0, -55]} s={1.05} ink={ink} />
      {set === "kiosk" || set === "rocks" ? (
        // deep + tall so the frame bottom is always sand (look check 48784321711 showed sky under a 1-unit slab)
        <mesh position={[0, sandY - 10, 6]} receiveShadow>
          <boxGeometry args={[80, 20, 30]} />
          <meshToonMaterial color={set === "rocks" ? "#B9A88C" : pal.sand ?? "#F2D49B"} />
        </mesh>
      ) : null}
      {set === "kiosk" ? (
        <mesh position={[0, sandY - 0.6, -10]} rotation={[0.03, 0, 0]} receiveShadow>
          <boxGeometry args={[60, 1, 4]} />
          <meshToonMaterial color={pal.sand_dark ?? "#DDB574"} />
        </mesh>
      ) : null}
      {set === "pier" ? (
        <group>
          {Array.from({ length: 14 }, (_, i) => (
            <P key={i} k="box" c={i % 2 ? pal.wood ?? "#A9744A" : "#B98458"} ink={ink} ol={0.015}
              p={[-9 + i * 0.95, wy(1480) - 0.12, 0]} s={[0.9, 0.24, 2.6]} />
          ))}
          {[-7, -3, 1, 4.4].map((x, i) => (
            <P key={`l${i}`} k="cyl" a={[0.5, 0.5]} c={pal.wood_dark ?? "#7C5233"} ink={ink} p={[x, (wy(1480) + 2.6) / 2, 1.1]} s={[0.36, wy(1480) - 2.6, 0.36]} />
          ))}
          <P k="cyl" a={[0.5, 0.5]} c={pal.wood_dark ?? "#7C5233"} ink={ink} p={[wx(806), (wy(1240) + 2.6) / 2, 0.2]} s={[0.34, wy(1240) - 2.6, 0.34]} />
          <P k="torus" a={[0.08]} c="#E8D8B0" ink={ink} p={[wx(806), wy(1330), 0.2]} r={[Math.PI / 2, 0, 0]} s={[0.42, 0.42, 0.42]} ol={0.012} />
        </group>
      ) : null}
      {set === "rocks" ? (
        <group>
          <P k="sphere" c="#8C8072" ink={ink} p={[wx(860), wy(1250) - 1.4, -0.2]} s={[2.1, 2.9, 2.0]} />
          <P k="box" c="#8C8072" ink={ink} p={[wx(860), wy(1250) - 0.08, -0.2]} s={[1.75, 0.16, 1.3]} ol={0.02} />
          <mesh position={[wx(520), wy(1520) + 0.01, 0.6]} rotation={[-Math.PI / 2, 0, 0]}>
            <circleGeometry args={[1.4, 40]} />
            <meshToonMaterial color="#4FB3D9" transparent opacity={0.8} />
          </mesh>
          {[[-4, -1.5, 1.2], [-1.4, -3, 0.9], [2, -2.4, 1.0], [-6, 0.6, 0.8]].map(([x, z, r], i) => (
            <P key={i} k="sphere" c={i % 2 ? "#9A8E80" : "#7D7266"} ink={ink} p={[x, wy(1520) + r * 0.2, z]} s={[r * 1.6, r, r * 1.2]} />
          ))}
        </group>
      ) : null}
      <hemisphereLight args={[W.amb, set === "rocks" ? "#B9A88C" : pal.sand ?? "#F2D49B", W.ai]} />
    </group>
  );
};

// ------------------------------------------------------------------ Night Kettle
const Kitchen: React.FC<Set3DProps & { ink: string }> = ({ set, frame, pal, ink }) => {
  const wall = pal.wall ?? "#26304F";
  const floorY = wy(1850);
  const tiles: React.ReactNode[] = [];
  for (let i = 0; i < 9; i++) for (let j = 0; j < 4; j++) {
    tiles.push(<P key={`t${i}${j}`} k="box" c={(i + j) % 2 ? pal.tile ?? "#2E3A5E" : "#34416A"} noOutline shadow={false}
      p={[-6 + i * 1.5, wy(1400) + 0.5 + j * 0.9, -1.49]} s={[1.46, 0.86, 0.02]} />);
  }
  const winX = set === "window" ? 0 : set === "table" ? -2.6 : 0;
  const winY = set === "window" ? wy(900) : wy(640);
  const winW = set === "window" ? 7.6 : 4.2, winH = set === "window" ? 6.4 : 4.6;
  const moonX = set === "window" ? wx(700) : winX + 0.9;
  const moonY = set === "window" ? wy(640) : winY + 0.8;
  return (
    <group>
      <mesh position={[0, 10, -1.6]} receiveShadow>
        <planeGeometry args={[40, 40]} />
        <meshToonMaterial color={wall} />
      </mesh>
      <mesh position={[0, floorY, 2]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[40, 12]} />
        <meshToonMaterial color={pal.floor ?? "#1A2036"} />
      </mesh>
      {set !== "table" ? (
        // window: night sky + moon behind the glass
        <group position={[winX, winY, -1.55]}>
          <mesh position={[0, 0, -0.02]}>
            <planeGeometry args={[winW, winH]} />
            <meshBasicMaterial color="#0E1838" />
          </mesh>
          {[[-0.3, 0.3], [0.2, -0.25], [-0.15, -0.1], [0.35, 0.15]].map(([u, v], i) => (
            <P key={i} k="sphere" c="#FFFFFF" e="#FFFFFF" noOutline shadow={false} p={[u * winW, v * winH, 0]} s={0.05 + (i % 2) * 0.03} />
          ))}
          <P k="sphere" c={pal.moon ?? "#FFF3C4"} e={pal.moon ?? "#FFF3C4"} noOutline shadow={false} p={[moonX - winX, moonY - winY, 0.05]} s={[1.4, 1.4, 0.2]} />
          <P k="box" c="#3A4566" ink={ink} p={[0, winH / 2, 0.1]} s={[winW + 0.4, 0.25, 0.3]} />
          <P k="box" c="#3A4566" ink={ink} p={[0, -winH / 2, 0.1]} s={[winW + 0.4, 0.25, 0.3]} />
          <P k="box" c="#3A4566" ink={ink} p={[-winW / 2, 0, 0.1]} s={[0.25, winH, 0.3]} />
          <P k="box" c="#3A4566" ink={ink} p={[winW / 2, 0, 0.1]} s={[0.25, winH, 0.3]} />
          <P k="box" c="#3A4566" ink={ink} p={[0, 0, 0.1]} s={[0.14, winH, 0.2]} />
        </group>
      ) : null}
      {set === "counter" ? (
        <group>
          {tiles}
          <P k="box" c={pal.counter ?? "#4C6F7E"} ink={ink} p={[0, wy(1400) - 0.12, -0.1]} s={[16, 0.24, 2.9]} />
          <P k="box" c={pal.counter_front ?? "#33505E"} ink={ink} p={[0, (wy(1400) - 0.24 + floorY) / 2, -0.15]} s={[16, wy(1400) - 0.24 - floorY, 2.7]} />
          {[-4.5, -1.5, 1.5, 4.5].map((x, i) => (
            <group key={i}>
              <P k="box" c="#3B5D6C" ink={ink} ol={0.015} p={[x, (wy(1400) + floorY) / 2 - 0.1, 1.23]} s={[2.6, 3.2, 0.06]} />
              <P k="box" c="#C9D3DA" ink={ink} ol={0.015} p={[x + (i % 2 ? -1.0 : 1.0), (wy(1400) + floorY) / 2 + 1.0, 1.3]} s={[0.12, 0.6, 0.1]} />
            </group>
          ))}
          {/* steel sink under the tap: rim + dark basin, so the drip has somewhere to land */}
          <P k="box" c="#AEB9C3" ink={ink} p={[wx(230), wy(1400) + 0.09, -0.1]} s={[2.3, 0.2, 1.8]} />
          <P k="box" c="#55626E" noOutline p={[wx(230), wy(1400) + 0.2, -0.1]} s={[1.9, 0.02, 1.4]} />
          {/* wall pipe: the tap (mark 150,1150 on the wall) is plumbed down to the sink, so it never floats */}
          <P k="cyl" a={[0.5, 0.5]} c="#9AA9B3" ink={ink} p={[wx(150), (wy(1150) + wy(1400)) / 2, -1.38]} s={[0.16, wy(1150) - wy(1400), 0.16]} />
          <P k="cyl" a={[0.5, 0.5]} c="#9AA9B3" ink={ink} p={[wx(150), wy(1400) + 0.15, -1.38]} s={[0.3, 0.12, 0.3]} />
          {[-0.6, 0.6].map((x, i) => <P key={`b${i}`} k="cyl" a={[0.5, 0.5]} c="#14181F" noOutline p={[x, wy(1400) + 0.02, -0.2]} s={[0.9, 0.03, 0.9]} />)}
          <P k="box" c={pal.wood ?? "#6B4E3A"} ink={ink} p={[wx(875), wy(990) - 0.09, -0.9]} s={[3.8, 0.18, 1.4]} />
          {[1.8, 4.8].map((x, i) => <P key={`s${i}`} k="box" c="#4A3628" ink={ink} p={[x, wy(990) - 0.4, -1.4]} s={[0.12, 0.6, 0.3]} />)}
        </group>
      ) : null}
      {set === "window" ? (
        <group>
          <P k="box" c="#3A4566" ink={ink} p={[0, wy(1360) - 0.15, -0.6]} s={[9.6, 0.3, 2.2]} />
          <P k="box" c={pal.counter_front ?? "#33505E"} noOutline p={[0, (wy(1360) - 0.3 + floorY) / 2, -1.0]} s={[16, wy(1360) - 0.3 - floorY, 1.0]} />
          <P k="cyl" a={[0.5, 0.38]} c="#B8653E" ink={ink} p={[wx(990), wy(1360) + 0.35, -1.0]} s={[0.6, 0.7, 0.6]} />
          {[-0.5, 0, 0.5].map((r, i) => <P key={i} k="sphere" c="#3E9A4C" ink={ink} p={[wx(990) + r * 0.4, wy(1360) + 1.0 + (i % 2) * 0.3, -1.0]} r={[0, 0, r]} s={[0.25, 0.7, 0.12]} />)}
        </group>
      ) : null}
      {set === "table" ? (
        <group>
          <P k="cyl" a={[0.5, 0.5]} c="#F4F4F4" ink={ink} p={[0, wy(520), -1.45]} r={[Math.PI / 2, 0, 0]} s={[2.0, 0.15, 2.0]} />
          <P k="box" c="#1D2330" noOutline p={[0, wy(520) + 0.35, -1.36]} r={[0, 0, (frame * 0.002) % (Math.PI * 2)]} s={[0.07, 0.7, 0.02]} />
          <P k="box" c="#1D2330" noOutline p={[0.25, wy(520), -1.36]} r={[0, 0, -1.2]} s={[0.07, 0.5, 0.02]} />
          <P k="box" c={pal.wood ?? "#8A5A3C"} ink={ink} p={[0, wy(1440) - 0.12, -0.2]} s={[10, 0.24, 2.6]} />
          {[-4.4, 4.4].map((x, i) => <P key={i} k="box" c="#6B4530" ink={ink} p={[x, (wy(1440) + floorY) / 2, 0.6]} s={[0.25, wy(1440) - floorY, 0.25]} />)}
          <P k="box" c="#6B4530" ink={ink} p={[3.2, wy(1440) + 1.4, -1.0]} s={[2.0, 2.4, 0.2]} />
        </group>
      ) : null}
      <hemisphereLight args={["#7083BE", "#1C2238", 1.35]} />
      <pointLight position={[moonX, moonY, 2]} intensity={25} distance={30} decay={1.4} color="#BFD0FF" />
      {/* warm night-light over the stove: separates the cast from the blue wall (3D look check, run 48784321711) */}
      <pointLight position={[wx(560), wy(1080), 2.2]} intensity={22} distance={11} decay={1.6} color="#FFC27A" />
      {/* soft camera-side fill so faces never sink into the wall colour */}
      <directionalLight position={[0, 2, 20]} intensity={0.55} color="#E8ECFF" />
    </group>
  );
};

export const Set3D: React.FC<Set3DProps & { ink: string }> = (p) => (p.series === "crabwatch" ? <Seaside {...p} /> : <Kitchen {...p} />);

/** key light per series/weather (casts the shadows) */
export const keyLight = (series: string, weather: string): { pos: [number, number, number]; color: string; intensity: number } => {
  if (series === "crabwatch") {
    const W = SEASIDE[weather as keyof typeof SEASIDE] ?? SEASIDE.sun;
    return { pos: weather === "sunset" ? [-14, 9, 10] : [-8, 20, 14], color: W.light, intensity: W.li };
  }
  if (series === "nightkettle") return { pos: [-6, 16, 10], color: "#AFC2FF", intensity: 1.3 };
  // family / pet series: warm daylight, low orange sun in the evening
  return weather === "evening" ? { pos: [-16, 8, 12], color: "#FFC48A", intensity: 1.4 } : { pos: [-9, 18, 14], color: "#FFF6E6", intensity: 1.7 };
};
