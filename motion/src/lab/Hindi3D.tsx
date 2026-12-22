// Hindi3D.tsx: a hand-written 3D Short with Hindi type (2026-12-22). The 3D shots come from hindi3d/scenes.tsx and use
// the Explain3D look (image light, soft key, depth of field, grade). Hindi words are laid out by the browser (HTML),
// because the kit's width tables only know Latin letters.
import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { FONT, W, H, clamp01, easeOutBack, prog } from "./kit/core";
import { useKitFont } from "./kit/text";
import { CamRig, Cine, Hdri, Key } from "./explain3d/look";
import { Lib, Needs, useLib } from "./explain3d/lib";
import { SHOTS } from "./hindi3d/scenes";

export type H3Shot = { name: string; from: number; to: number };
export type H3Cap = { from: number; to: number; w: { t: string; from: number }[] };
export type H3Callout = { t: string; from: number; to: number; y?: number; strike?: boolean };
export type Hindi3DProps = {
  frames: number; accent: string; shots: H3Shot[]; captions: H3Cap[]; callouts: H3Callout[];
  hook?: { lines: string[]; from: number; to: number }; end?: { text: string; handle: string; from: number }; needs: Needs; rs?: number;
};
const INK = "#0b0612";

const World: React.FC<{ L: Lib; s: H3Shot; f: number; accent: string }> = ({ L, s, f, accent }) => {
  const def = SHOTS[s.name] ?? SHOTS.dash;
  const gl = useThree((x) => x.gl), scene = useThree((x) => x.scene);
  const m = useMemo(() => def.build(L, accent), [def, L, accent]);
  const t = (f - s.from) / 30, D = Math.max(0.5, (s.to - s.from) / 30);
  const fr = def.frame(m as never, t, D, f / 30);
  gl.toneMapping = THREE.NeutralToneMapping;
  gl.toneMappingExposure = def.exposure;
  scene.background = new THREE.Color(def.bg);
  scene.fog = def.fog ? new THREE.Fog(def.fog[0], def.fog[1], def.fog[2]) : null;
  return (
    <>
      <Hdri tex={L.hdr[def.hdr] ?? null} intensity={def.env} />
      <hemisphereLight args={["#ffffff", "#40362c", 0.12]} />
      <Key dir={fr.key.dir} target={fr.key.target} intensity={fr.key.int} color={fr.key.color} span={fr.key.span} />
      <primitive object={m.g} />
      <CamRig c={fr.cam} />
      <Cine frame={f} o={{ focus: fr.cam.focus, ...def.post }} />
    </>
  );
};

const type: React.CSSProperties = { fontFamily: FONT, fontWeight: 800, lineHeight: 1.34 };

const Caps: React.FC<{ ev: H3Cap[]; f: number; accent: string }> = ({ ev, f, accent }) => {
  const e = ev.find((x) => f >= x.from && f < x.to);
  if (!e) return null;
  let k = 0;
  e.w.forEach((w, i) => { if (f >= w.from) k = i; });
  const pop = 0.9 + 0.1 * easeOutBack(prog(f, e.from, 5));
  return (
    <div style={{ position: "absolute", left: 50, right: 50, top: 1262, display: "flex", justifyContent: "center", flexWrap: "wrap", columnGap: 28,
      transform: `scale(${pop})`, ...type, fontSize: 94, WebkitTextStroke: `18px ${INK}`, paintOrder: "stroke fill" }}>
      {e.w.map((w, i) => <span key={i} style={{ color: i === k ? accent : "#ffffff" }}>{w.t}</span>)}
    </div>
  );
};

const Hook: React.FC<{ h: { lines: string[]; from: number; to: number }; f: number; accent: string }> = ({ h, f, accent }) => {
  if (f < h.from || f >= h.to) return null;
  const a = easeOutBack(prog(f, h.from, 8)), out = clamp01((h.to - f) / 6);
  return (
    <div style={{ position: "absolute", left: 60, right: 60, top: 190, display: "flex", justifyContent: "center", opacity: out, transform: `scale(${0.86 + 0.14 * a})` }}>
      <div style={{ background: "rgba(11,6,18,0.88)", border: `6px solid ${accent}`, borderRadius: 32, padding: "16px 46px 26px", textAlign: "center", ...type, fontSize: 88 }}>
        {h.lines.map((l, i) => <div key={i} style={{ color: i === h.lines.length - 1 ? accent : "#ffffff" }}>{l}</div>)}
      </div>
    </div>
  );
};

const Call: React.FC<{ c: H3Callout; f: number; accent: string }> = ({ c, f, accent }) => {
  if (f < c.from || f >= c.to) return null;
  const a = easeOutBack(prog(f, c.from, 8)), out = clamp01((c.to - f) / 6), cut = clamp01(prog(f, c.from + 9, 6));
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: c.y ?? 520, display: "flex", justifyContent: "center", opacity: out }}>
      <div style={{ position: "relative", background: "rgba(11,6,18,0.86)", borderRadius: 26, padding: "8px 44px 18px", transform: `scale(${0.6 + 0.4 * a}) rotate(${-3 + 3 * a}deg)`,
        ...type, fontSize: 104, color: c.strike ? "#ffffff" : accent, borderBottom: c.strike ? "none" : `10px solid ${accent}` }}>
        {c.t}
        {c.strike ? <div style={{ position: "absolute", left: "5%", top: "50%", width: `${90 * cut}%`, height: 14, borderRadius: 7, background: "#ff3b5c", transform: "rotate(-5deg)" }} /> : null}
      </div>
    </div>
  );
};

const End: React.FC<{ e: { text: string; handle: string; from: number }; f: number; accent: string }> = ({ e, f, accent }) => {
  if (f < e.from) return null;
  const a = easeOutBack(prog(f, e.from, 9));
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: 640, display: "flex", flexDirection: "column", alignItems: "center", gap: 26, transform: `scale(${0.8 + 0.2 * a})`, opacity: clamp01(prog(f, e.from, 5)) }}>
      <div style={{ background: accent, color: INK, borderRadius: 30, padding: "10px 52px 22px", ...type, fontSize: 96 }}>{e.text}</div>
      <div style={{ background: "rgba(11,6,18,0.86)", color: "#ffffff", borderRadius: 22, padding: "8px 34px 12px", ...type, fontSize: 50 }}>{e.handle}</div>
    </div>
  );
};

export const Hindi3D: React.FC<Hindi3DProps> = (p) => {
  useKitFont();
  const f = useCurrentFrame();
  const L = useLib(p.needs);
  const idx = Math.max(0, p.shots.findIndex((s) => f >= s.from && f < s.to));
  const s = p.shots[idx] ?? p.shots[p.shots.length - 1];
  const endOn = !!p.end && f >= p.end.from;
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      {!L || !s ? null : (
        <ThreeCanvas key={`h${idx}`} width={W} height={H} shadows="soft" dpr={p.rs ?? 2 / 3} gl={{ antialias: false, preserveDrawingBuffer: true }}
          camera={{ fov: 38, near: 0.05, far: 900, position: [0, 1.5, 5] }}>
          <World L={L} s={s} f={f} accent={p.accent} />
        </ThreeCanvas>
      )}
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(0,0,0,0.38) 0%, rgba(0,0,0,0) 20%, rgba(0,0,0,0) 58%, rgba(0,0,0,0.5) 100%)" }} />
      {p.hook && !endOn ? <Hook h={p.hook} f={f} accent={p.accent} /> : null}
      {!endOn ? p.callouts.map((c, i) => <Call key={i} c={c} f={f} accent={p.accent} />) : null}
      <Caps ev={p.captions} f={f} accent={p.accent} />
      {p.end ? <End e={p.end} f={f} accent={p.accent} /> : null}
    </AbsoluteFill>
  );
};
