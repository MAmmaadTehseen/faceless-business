// launch3d/Saturn.tsx: procedural Saturn V (Apollo 8 configuration: no lunar module, LTA-B test article inside the SLA)
// and the Apollo command/service module. Built from published dimensions (metres) so stages separate for real.
// No logos, flags or lettering (NASA media guidelines: no insignia; our call: no text on the vehicle at all).
import React, { useMemo } from "react";
import * as THREE from "three";
import { canvasTex } from "./util";

export const S = 0.93; // overall scale so the stack is ~111 m tall like the real vehicle

// key heights (unscaled, y=0 is the bottom of the S-IC thrust structure)
export const Y = { sicTop: 42, sIITop: 72, ivbBase: 77.5, ivbTop: 93.5, iuTop: 94.4, slaTop: 103, smTop: 107, cmTop: 110.6, lesTop: 119.5 };
export const R1 = 5.05; // S-IC / S-II radius
export const R3 = 3.3;  // S-IVB radius
/** F-1 nozzle exit positions (unscaled local), centre engine first. */
export const F1 = [[0, 0], [3.6, 3.6], [-3.6, 3.6], [-3.6, -3.6], [3.6, -3.6]].map(([x, z]) => [x * 0.72, -5.7, z * 0.72]) as [number, number, number][];
/** J-2 exits on the S-II (5) and the S-IVB (1). */
export const J2_II = [[0, 0], [2.4, 2.4], [-2.4, 2.4], [-2.4, -2.4], [2.4, -2.4]].map(([x, z]) => [x * 0.8, Y.sicTop + 2.0, z * 0.8]) as [number, number, number][];
export const J2_IVB: [number, number, number] = [0, Y.ivbBase - 3.4, 0];

/** Paint: white with the black roll-pattern quadrants that let ground cameras see the vehicle roll. */
const livery = (key: string, bands: [number, number, "q" | "qi" | "b" | "g"][], base = "#ECEDEA") =>
  canvasTex(`liv-${key}`, 512, 1024, (g, w, h) => {
    g.fillStyle = base;
    g.fillRect(0, 0, w, h);
    for (const [v0, v1, kind] of bands) {          // v measured from the TOP of the section (0..1)
      const y0 = v0 * h, y1 = v1 * h;
      if (kind === "b") { g.fillStyle = "#111214"; g.fillRect(0, y0, w, y1 - y0); }
      if (kind === "g") { g.fillStyle = "#9A9EA3"; g.fillRect(0, y0, w, y1 - y0); }
      if (kind === "q" || kind === "qi") {
        g.fillStyle = "#111214";
        for (let k = 0; k < 4; k++) if ((k % 2 === 0) === (kind === "q")) g.fillRect((k * w) / 4, y0, w / 4, y1 - y0);
      }
    }
    // weld lines and stringers: very faint, they keep big white areas from looking like plastic
    g.globalAlpha = 0.09;
    g.fillStyle = "#6B6F75";
    for (let y = 0; y < h; y += 26) g.fillRect(0, y, w, 1.5);
    g.globalAlpha = 0.05;
    for (let x = 0; x < w; x += 8) g.fillRect(x, 0, 1, h);
    g.globalAlpha = 1;
  }, { srgb: true });

/** Shared skin relief: stringers (vertical ribs), ring frames, weld seams and faint panel noise. */
const panelBump = () => canvasTex("panel-bump", 512, 1024, (g, w, h) => {
  g.fillStyle = "rgb(128,128,128)";
  g.fillRect(0, 0, w, h);
  for (let x = 0; x < w; x += 8) { g.fillStyle = "rgb(150,150,150)"; g.fillRect(x, 0, 2, h); g.fillStyle = "rgb(118,118,118)"; g.fillRect(x + 2, 0, 1, h); }
  for (let y = 0; y < h; y += 52) { g.fillStyle = "rgb(176,176,176)"; g.fillRect(0, y, w, 4); g.fillStyle = "rgb(96,96,96)"; g.fillRect(0, y + 4, w, 2); }
  for (let y = 26; y < h; y += 104) { g.fillStyle = "rgb(110,110,110)"; g.fillRect(0, y, w, 1); }
  const img = g.getImageData(0, 0, w, h);
  let a = 12345;
  for (let i = 0; i < img.data.length; i += 4) {
    a = (a * 1103515245 + 12345) & 0x7fffffff;
    const n = ((a >> 16) & 15) - 7;
    img.data[i] += n; img.data[i + 1] += n; img.data[i + 2] += n;
  }
  g.putImageData(img, 0, 0);
}, { repeat: true });

const mats = () => {
  const bump = panelBump();
  const m = (map?: THREE.Texture, color = "#ffffff", rough = 0.55, metal = 0.05, relief = 0) =>
    new THREE.MeshStandardMaterial({ map: map ?? null, color, roughness: rough, metalness: metal, bumpMap: relief ? bump : null, bumpScale: relief });
  return {
    sic: m(livery("sic", [[0, 0.06, "q"], [0.42, 0.5, "qi"], [0.8, 1, "q"]]), "#ffffff", 0.5, 0.05, 1.2),
    inter: m(livery("inter", []), "#ffffff", 0.5, 0.05, 1.6),
    sii: m(livery("sii", [[0.0, 0.03, "g"]]), "#ffffff", 0.5, 0.05, 0.9),
    cone: m(livery("cone", []), "#ffffff", 0.5, 0.05, 1.6),
    ivb: m(livery("ivb", [[0.55, 1, "q"]]), "#ffffff", 0.5, 0.05, 1.0),
    iu: m(livery("iu", [[0.1, 0.9, "g"]])),
    sla: m(livery("sla", [], "#E3E5E8"), "#ffffff", 0.45, 0.2, 0.8),
    sm: m(livery("sm", [[0.05, 0.18, "g"], [0.6, 0.7, "g"]], "#D9DCDF"), "#ffffff", 0.32, 0.6, 0.7),
    bpc: m(undefined, "#F1F1EE", 0.6),
    cmSilver: m(undefined, "#C9CDD2", 0.25, 0.85),
    heat: m(undefined, "#5A4636", 0.9, 0.05),
    engine: m(undefined, "#26272A", 0.45, 0.6),
    j2: m(undefined, "#8E8F92", 0.35, 0.75),
    fin: m(undefined, "#ECEDEA", 0.55),
    finBlack: m(undefined, "#141416", 0.6),
    les: m(undefined, "#C8461E", 0.6),
    lesMotor: m(undefined, "#EDEDEA", 0.5),
    black: m(undefined, "#18191B", 0.7),
  };
};
let MATS: ReturnType<typeof mats> | null = null;
const M = () => (MATS ??= mats());

/** Engine bell lathe: throat at the top (y=0), exit radius re at y=-len. */
const bellGeo = (rt: number, re: number, len: number) => {
  const pts: THREE.Vector2[] = [];
  for (let i = 0; i <= 14; i++) {
    const u = i / 14;
    pts.push(new THREE.Vector2(rt + (re - rt) * Math.pow(u, 0.65), -len * u));
  }
  return new THREE.LatheGeometry(pts, 32);
};

const Cyl: React.FC<{ r0: number; r1: number; y0: number; y1: number; mat: THREE.Material; seg?: number }> = ({ r0, r1, y0, y1, mat, seg = 64 }) => (
  <mesh position={[0, (y0 + y1) / 2, 0]} material={mat} castShadow receiveShadow>
    <cylinderGeometry args={[r1, r0, y1 - y0, seg, 1, false]} />
  </mesh>
);

/** S-IC first stage: five F-1 engines, four fairings and fins. */
export const SIC: React.FC = () => {
  const m = M();
  const bell = useMemo(() => bellGeo(0.6, 1.85, 5.2), []);
  return (
    <group>
      <Cyl r0={R1} r1={R1} y0={0} y1={Y.sicTop} mat={m.sic} />
      <mesh position={[0, -0.2, 0]} material={m.black}><cylinderGeometry args={[R1, R1 * 0.96, 0.4, 48]} /></mesh>
      {F1.map(([x, , z], i) => (
        <group key={i} position={[x, -0.5, z]}>
          <mesh geometry={bell} material={m.engine} />
          <mesh position={[0, 0.25, 0]} material={m.black}><cylinderGeometry args={[0.9, 0.9, 0.8, 16]} /></mesh>
        </group>
      ))}
      {F1.slice(1).map(([x, , z], i) => {
        const a = Math.atan2(z, x);
        return (
          <group key={`f${i}`} rotation={[0, -a, 0]}>
            {/* engine fairing: a cone over the outboard engine */}
            <mesh position={[R1 + 0.2, 1.6, 0]} material={m.fin}><cylinderGeometry args={[0.55, 1.45, 6.4, 20]} /></mesh>
            {/* fin, black lower half */}
            <mesh position={[R1 + 2.5, 0.6, 0]} material={m.finBlack}><boxGeometry args={[2.6, 3.8, 0.22]} /></mesh>
            <mesh position={[R1 + 2.0, 2.9, 0]} rotation={[0, 0, 0.45]} material={m.fin}><boxGeometry args={[1.8, 2.2, 0.2]} /></mesh>
          </group>
        );
      })}
    </group>
  );
};

/** Everything above the S-IC. `sii` false drops the S-II and its interstage (for the S-IVB/CSM in orbit). */
export const Upper: React.FC<{ sii?: boolean; sla?: boolean; les?: boolean }> = ({ sii = true, sla = true, les = true }) => {
  const m = M();
  const j2 = useMemo(() => bellGeo(0.35, 1.0, 3.0), []);
  return (
    <group>
      {sii ? (
        <group>
          {/* aft interstage (ring dropped ~30 s after staging) + S-II */}
          <Cyl r0={R1} r1={R1} y0={Y.sicTop} y1={Y.sicTop + 5.5} mat={m.inter} />
          <Cyl r0={R1} r1={R1} y0={Y.sicTop + 5.5} y1={Y.sIITop} mat={m.sii} />
          {J2_II.map(([x, y, z], i) => <mesh key={i} geometry={j2} material={m.j2} position={[x, y + 3.0, z]} />)}
          <Cyl r0={R1} r1={R3} y0={Y.sIITop} y1={Y.ivbBase} mat={m.cone} />
        </group>
      ) : (
        <mesh geometry={j2} material={m.j2} position={[J2_IVB[0], J2_IVB[1] + 3.0, J2_IVB[2]]} />
      )}
      <Cyl r0={R3} r1={R3} y0={Y.ivbBase} y1={Y.ivbTop} mat={m.ivb} />
      {!sii ? <mesh position={[0, Y.ivbBase - 0.1, 0]} material={m.black}><cylinderGeometry args={[R3, R3 * 0.9, 0.3, 40]} /></mesh> : null}
      <Cyl r0={R3} r1={R3} y0={Y.ivbTop} y1={Y.iuTop} mat={m.iu} />
      {sla ? <Cyl r0={R3} r1={1.95} y0={Y.iuTop} y1={Y.slaTop} mat={m.sla} /> : null}
      <CSM base={Y.slaTop} bpc={les} les={les} engine={false} />
    </group>
  );
};

/** The spent S-II on its own, with the interstage cone that stays on it (second staging). */
export const SII: React.FC = () => {
  const m = M();
  const j2 = useMemo(() => bellGeo(0.35, 1.0, 3.0), []);
  return (
    <group>
      <Cyl r0={R1} r1={R1} y0={Y.sicTop + 5.5} y1={Y.sIITop} mat={m.sii} />
      {J2_II.map(([x, y, z], i) => <mesh key={i} geometry={j2} material={m.j2} position={[x, y + 3.0, z]} />)}
      <Cyl r0={R1} r1={R3} y0={Y.sIITop} y1={Y.ivbBase} mat={m.cone} />
      <mesh position={[0, Y.ivbBase - 0.1, 0]} material={m.black}><cylinderGeometry args={[R3 * 0.97, R3 * 0.97, 0.2, 40]} /></mesh>
    </group>
  );
};

/** Command + service module. base = bottom of the SM's visible skin. */
export const CSM: React.FC<{ base: number; bpc?: boolean; les?: boolean; engine?: boolean }> = ({ base, bpc = false, les = false, engine = true }) => {
  const m = M();
  const sps = useMemo(() => bellGeo(0.45, 1.25, 2.8), []);
  const smTop = base + 4.0;
  return (
    <group>
      <Cyl r0={1.95} r1={1.95} y0={base} y1={smTop} mat={m.sm} />
      {engine ? <mesh geometry={sps} material={m.j2} position={[0, base - 0.05, 0]} /> : null}
      {engine ? <mesh position={[0, base - 0.05, 0]} material={m.black}><cylinderGeometry args={[1.95, 1.7, 0.15, 40]} /></mesh> : null}
      {/* four RCS quads */}
      {[0, 1, 2, 3].map((k) => (
        <mesh key={k} position={[Math.cos(k * Math.PI / 2 + 0.3) * 2.0, smTop - 1.0, Math.sin(k * Math.PI / 2 + 0.3) * 2.0]} material={m.cmSilver}>
          <boxGeometry args={[0.4, 0.7, 0.4]} />
        </mesh>
      ))}
      {engine ? (
        <group position={[1.9, base + 0.9, 0]}>
          <mesh position={[0.85, -0.85, 0]} rotation={[0, 0, Math.PI / 4]} material={m.cmSilver} castShadow><cylinderGeometry args={[0.06, 0.06, 2.4, 8]} /></mesh>
          <group position={[1.75, -1.75, 0]} rotation={[0, 0, -Math.PI / 4]}>
            <mesh material={m.black} castShadow><boxGeometry args={[0.35, 0.3, 0.35]} /></mesh>
            {[[-0.42, -0.42], [0.42, -0.42], [-0.42, 0.42], [0.42, 0.42]].map(([a, b], k) => (
              <mesh key={k} position={[0.28, a, b]} rotation={[0, 0, -Math.PI / 2]} material={m.cmSilver} castShadow>
                <cylinderGeometry args={[0.4, 0.16, 0.2, 18, 1, true]} />
              </mesh>
            ))}
          </group>
        </group>
      ) : null}
      {/* command module: heat shield below, cone above */}
      <mesh position={[0, smTop + 0.12, 0]} material={m.heat}><cylinderGeometry args={[1.95, 1.95, 0.24, 40]} /></mesh>
      <mesh position={[0, smTop + 0.24 + 1.6, 0]} material={bpc ? m.bpc : m.cmSilver}><cylinderGeometry args={[0.42, 1.95, 3.2, 40]} /></mesh>
      <mesh position={[0, smTop + 0.24 + 3.35, 0]} material={bpc ? m.bpc : m.cmSilver}><cylinderGeometry args={[0.2, 0.42, 0.3, 20]} /></mesh>
      {les ? <LES base={smTop + 3.5} /> : null}
    </group>
  );
};

const LES: React.FC<{ base: number }> = ({ base }) => {
  const m = M();
  const h = 4.0;
  return (
    <group position={[0, base, 0]}>
      {[0, 1, 2, 3].map((k) => {
        const a = k * Math.PI / 2 + Math.PI / 4;
        return (
          <mesh key={k} position={[Math.cos(a) * 0.45, h / 2, Math.sin(a) * 0.45]} rotation={[Math.sin(a) * 0.12, 0, -Math.cos(a) * 0.12]} material={m.les}>
            <cylinderGeometry args={[0.07, 0.07, h, 6]} />
          </mesh>
        );
      })}
      {[0.8, 2.0, 3.2].map((y) => <mesh key={y} position={[0, y, 0]} material={m.les}><torusGeometry args={[0.42, 0.05, 6, 16]} /></mesh>)}
      <mesh position={[0, h + 2.4, 0]} material={m.lesMotor}><cylinderGeometry args={[0.33, 0.33, 4.8, 20]} /></mesh>
      <mesh position={[0, h + 0.3, 0]} material={m.black}><cylinderGeometry args={[0.36, 0.36, 0.6, 20]} /></mesh>
      <mesh position={[0, h + 5.3, 0]} material={m.lesMotor}><coneGeometry args={[0.33, 1.0, 20]} /></mesh>
      <mesh position={[0, h + 5.85, 0]} material={m.black}><sphereGeometry args={[0.1, 10, 8]} /></mesh>
    </group>
  );
};

/** Apollo command module alone (splashdown): heat shield down, scorched sides. */
export const CMOnly: React.FC = () => {
  const m = M();
  const scorch = useMemo(() => new THREE.MeshStandardMaterial({ color: "#7B6A58", roughness: 0.75, metalness: 0.35 }), []);
  return (
    <group>
      <mesh position={[0, 0.12, 0]} material={m.heat}><cylinderGeometry args={[1.95, 1.8, 0.3, 40]} /></mesh>
      <mesh position={[0, 0.27 + 1.6, 0]} material={scorch}><cylinderGeometry args={[0.42, 1.95, 3.2, 40]} /></mesh>
      <mesh position={[0, 0.27 + 3.35, 0]} material={scorch}><cylinderGeometry args={[0.25, 0.42, 0.3, 20]} /></mesh>
    </group>
  );
};

/** Apollo main parachute canopy (ringsail, orange and white gores). */
export const Canopy: React.FC<{ r: number }> = ({ r }) => {
  const tex = useMemo(() => canvasTex("canopy", 512, 128, (g, w, h) => {
    for (let k = 0; k < 24; k++) {
      g.fillStyle = k % 2 ? "#F2EFE8" : "#E8692A";
      g.fillRect((k * w) / 24, 0, w / 24 + 1, h);
    }
    g.fillStyle = "rgba(0,0,0,0.18)";
    for (let y = 10; y < h; y += 18) g.fillRect(0, y, w, 3);
  }, { srgb: true }), []);
  const mat = useMemo(() => new THREE.MeshStandardMaterial({ map: tex, side: THREE.DoubleSide, roughness: 0.85 }), [tex]);
  return (
    <mesh material={mat}>
      <sphereGeometry args={[r, 40, 12, 0, Math.PI * 2, 0, 1.15]} />
    </mesh>
  );
};


/** Ref callback: every lit mesh under the group casts and receives soft shadows (plumes and particles stay out). */
export const shadowRef = (g: THREE.Object3D | null): void => {
  if (!g) return;
  g.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (mesh.isMesh && (mesh.material as THREE.Material).type === "MeshStandardMaterial") {
      mesh.castShadow = true;
      mesh.receiveShadow = true;
    }
  });
};
