// acting/Gallery.tsx: a check sheet for the cast library. Page 0: every action on a grid (cycling body types, skins,
// hair and outfits). Page 1: sets at day / dusk / night with props. Used only for review stills, never in a Short.
import React from "react";
import { useCurrentFrame } from "remotion";
import { useKitFont } from "../kit/text";
import { Character, Look, poseFor } from "./rig";
import { ActingLayer, GALLERY_ACTIONS, SceneP } from "./Scene";
import { SetView } from "./sets";

export const CAST: Look[] = [
  { body: "slim", skin: "light", hair: "short", hairColor: "#2B1B12", outfit: "shirt_tie", top: "#F5F7FA", bottom: "#2E3A59", tie: "#E03E3E" },
  { body: "regular", skin: "medium", hair: "bob", hairColor: "#1B1B1B", outfit: "suit", top: "#3B4A6B", bottom: "#2B3550" },
  { body: "broad", skin: "dark", hair: "bald", hairColor: "#1B1B1B", outfit: "overalls", top: "#E8833A", bottom: "#2F6FB0", hat: "hardhat" },
  { body: "tall", skin: "tan", hair: "ponytail", hairColor: "#6B3E1E", outfit: "labcoat", top: "#F5F7FA", bottom: "#4A5568", glasses: true },
  { body: "kid", skin: "fair", hair: "curly", hairColor: "#C8742E", outfit: "tshirt", top: "#3DDC84", bottom: "#2E86DE" },
  { body: "regular", skin: "brown", hair: "headscarf", hairColor: "#7B4BA8", outfit: "dress", top: "#E86A7A", bottom: "#E86A7A" },
  { body: "slim", skin: "fair", hair: "spiky", hairColor: "#F2C14E", outfit: "hoodie", top: "#7E57C2", bottom: "#37474F", hat: "none" },
  { body: "broad", skin: "light", hair: "long", hairColor: "#8B5A2B", outfit: "jacket", top: "#2E7D5B", bottom: "#3A3A48" },
];

export type GalleryProps = { page: number; frames: number };

export const ActingGallery: React.FC<GalleryProps> = ({ page }) => {
  useKitFont();
  const f = useCurrentFrame();
  const t = f / 30;
  if (page === 1) {
    const sets = ["office", "street", "home", "factory", "classroom", "nature", "station"];
    return (
      <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ background: "#0E1420" }}>
        {sets.map((s, i) => {
          const u = [0, 0.5, 1][i % 3];
          const x = (i % 2) * 540, y = Math.floor(i / 2) * 480;
          return (
            <g key={s} transform={`translate(${x} ${y}) scale(0.5 0.25)`}>
              <defs><clipPath id={`g${i}`}><rect x={0} y={0} width={1080} height={1920} /></clipPath></defs>
              <g clipPath={`url(#g${i})`}><SetView kind={s} id={`g${i}`} w={1080} u={u} t={t} seed={s} accent="#FFC300" /></g>
              <text x={30} y={140} fontFamily="Poppins ExtraBold" fontSize={110} fill="#FFF" stroke="#000" strokeWidth={8} paintOrder="stroke">{s} u={u}</text>
            </g>
          );
        })}
      </svg>
    );
  }
  if (page === 2) {
    // one full scene: office at dusk with a spinning clock and two workers, plus a split station scene
    const sc: SceneP = {
      from: 0, to: 120, u0: 0.1, u1: 1, camera: "push_in", focus: [540, 1000], seed: "g2",
      panels: [{ set: "office", x: 0, w: 1080, actors: [
        { id: "a", look: CAST[0], action: "type", x: 330, face: 1, s: 0.48, ground: 1300 },
        { id: "b", look: CAST[1], action: "walk", x: 1200, x2: 760, face: -1, s: 0.48, ground: 1330 },
      ], props: [{ kind: "clock", x: 900, y: 700, mode: "spin" }] }],
    };
    return (
      <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ background: "#0E1420" }}>
        <ActingLayer a={{ scenes: [sc] }} f={f} accent="#FFC300" accent2="#7FD3FF" />
      </svg>
    );
  }
  const cols = 4, cw = 270, rh = 270;
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ background: "#26324A" }}>
      {GALLERY_ACTIONS.map((a, i) => {
        const cx = (i % cols) * cw + cw / 2, gy = Math.floor(i / cols) * rh + rh - 30;
        return (
          <g key={a}>
            <rect x={(i % cols) * cw + 4} y={Math.floor(i / cols) * rh + 4} width={cw - 8} height={rh - 8} rx={14} fill="#33415E" />
            <Character look={CAST[i % CAST.length]} pose={poseOf(a, t)} x={cx - 20} y={gy} s={0.25} face={1} t={t} accent="#FFC300" />
            <text x={(i % cols) * cw + 14} y={Math.floor(i / cols) * rh + 40} fontFamily="Poppins ExtraBold" fontSize={28} fill="#FFF">{a}</text>
          </g>
        );
      })}
    </svg>
  );
};

const poseOf = (a: string, t: number) => poseFor(a, t, 1, 0, false);
