// Root: registers all compositions. Every composition reads width/height/seconds
// from input props via calculateMetadata, so one composition renders portrait
// 1080x1920 and landscape 1920x1080. Defaults make `npx remotion studio` work.
import React from "react";
import { Composition, registerRoot } from "remotion";
import { Chart } from "./Chart";
import { Map } from "./Map";
import { KineticText } from "./KineticText";
import { Timeline } from "./Timeline";
import { Scale } from "./Scale";
import { Orbit } from "./Orbit";
import { WordReveal } from "./WordReveal";
import { Duel, DuelProps } from "./lab/Duel";
import { Explain, ExplainProps } from "./lab/Explain";
import { ActingGallery, GalleryProps } from "./lab/acting/Gallery";
import { Chant, ChantProps } from "./lab/Chant";
import { Broll, BrollProps } from "./lab/Broll";
import { People3D, People3DProps } from "./lab/People3D";
import { Launch3D, Launch3DProps } from "./lab/Launch3D";
import { Explain3D, Explain3DProps } from "./lab/Explain3D";
import { Hindi3D, Hindi3DProps } from "./lab/Hindi3D";
import { Story2D, Story2DProps } from "./lab/Story2D";
import { Brand, FPS } from "./lib";

const BRAND_TW: Brand = { accent: [231, 196, 122], bg: [14, 18, 26] };
const BRAND_EV: Brand = { accent: [34, 211, 238], bg: [10, 14, 24] };
const BRAND_TT: Brand = { accent: [167, 139, 250], bg: [20, 14, 36] };

interface DimensionsProps {
  width?: number;
  height?: number;
  seconds?: number;
}

/** Portrait 1080x1920 by default; the Python wrapper always passes explicit props. */
const calcMeta = <P extends DimensionsProps>(
  props: P,
): { width: number; height: number; durationInFrames: number } => ({
  width: props.width ?? 1080,
  height: props.height ?? 1920,
  durationInFrames: Math.max(1, Math.round((props.seconds ?? 3) * FPS)),
});

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="Chart"
        component={Chart}
        schema={undefined}
        fps={FPS}
        defaultProps={{
          title: "War risk premium, % of ship value",
          items: [
            { label: "Before", value: 0.05, shown: "0.05%" },
            { label: "After", value: 0.5, shown: "0.5%" },
          ],
          brand: BRAND_TW,
          width: 1080,
          height: 1920,
          seconds: 3,
        }}
        calculateMetadata={({ props }) => calcMeta(props)}
      />
      <Composition
        id="Map"
        component={Map}
        fps={FPS}
        defaultProps={{
          countries: ["Iran", "Oman", "United Arab Emirates"],
          label: "Strait of Hormuz",
          brand: BRAND_TW,
          width: 1080,
          height: 1920,
          seconds: 3,
        }}
        calculateMetadata={({ props }) => calcMeta(props)}
      />
      <Composition
        id="KineticText"
        component={KineticText}
        fps={FPS}
        defaultProps={{
          text: "Watch the insurers, not the navies",
          brand: BRAND_TW,
          width: 1080,
          height: 1920,
          seconds: 3,
        }}
        calculateMetadata={({ props }) => calcMeta(props)}
      />
      <Composition
        id="Timeline"
        component={Timeline}
        fps={FPS}
        defaultProps={{
          title: "Voyager",
          events: [
            { when: "1977", label: "Launch" },
            { when: "1979", label: "Jupiter" },
            { when: "1980", label: "Saturn" },
            { when: "1990", label: "Pale Blue Dot" },
            { when: "2012", label: "Interstellar space" },
          ],
          brand: BRAND_EV,
          width: 1080,
          height: 1920,
          seconds: 3,
        }}
        calculateMetadata={({ props }) => calcMeta(props)}
      />
      <Composition
        id="Scale"
        component={Scale}
        fps={FPS}
        defaultProps={{
          title: "Earth vs Jupiter",
          items: [
            { label: "Earth", value: 12742, shown: "12,742 km" },
            { label: "Jupiter", value: 139820, shown: "139,820 km" },
          ],
          brand: BRAND_EV,
          width: 1080,
          height: 1920,
          seconds: 3,
        }}
        calculateMetadata={({ props }) => calcMeta(props)}
      />
      <Composition
        id="Orbit"
        component={Orbit}
        fps={FPS}
        defaultProps={{
          bodies: ["Earth", "Mars"],
          label: "Transfer to Mars",
          brand: BRAND_EV,
          width: 1080,
          height: 1920,
          seconds: 3,
        }}
        calculateMetadata={({ props }) => calcMeta(props)}
      />
      <Composition
        id="WordReveal"
        component={WordReveal}
        fps={FPS}
        defaultProps={{
          native: "水",
          romanisation: "shuǐ",
          language: "Chinese",
          script: "cjk",
          direction: "ltr",
          brand: BRAND_TT,
          width: 1080,
          height: 1920,
          seconds: 3,
        }}
        calculateMetadata={({ props }) => calcMeta(props)}
      />
      <Composition
        id="Duel"
        component={Duel}
        fps={FPS}
        width={1080}
        height={1920}
        durationInFrames={30}
        defaultProps={{ frames: 30 } as unknown as DuelProps}
        calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, props.frames ?? 30) })}
      />
      <Composition
        id="ActingGallery"
        component={ActingGallery}
        fps={FPS}
        width={1080}
        height={1920}
        durationInFrames={120}
        defaultProps={{ page: 0, frames: 120 } as GalleryProps}
        calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, props.frames ?? 120) })}
      />
      <Composition
        id="Broll"
        component={Broll}
        fps={FPS}
        width={1080}
        height={1920}
        durationInFrames={30}
        defaultProps={{ frames: 30 } as unknown as BrollProps}
        calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, props.frames ?? 30) })}
      />
      <Composition
        id="People3D"
        component={People3D}
        fps={FPS}
        width={1080}
        height={1920}
        durationInFrames={30}
        defaultProps={{ frames: 30 } as unknown as People3DProps}
        calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, props.frames ?? 30) })}
      />
      <Composition
        id="Explain3D"
        component={Explain3D}
        fps={FPS}
        width={1080}
        height={1920}
        durationInFrames={30}
        defaultProps={{ frames: 30 } as unknown as Explain3DProps}
        calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, props.frames ?? 30) })}
      />
      <Composition
        id="Hindi3D"
        component={Hindi3D}
        fps={FPS}
        width={1080}
        height={1920}
        durationInFrames={30}
        defaultProps={{ frames: 30 } as unknown as Hindi3DProps}
        calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, props.frames ?? 30) })}
      />
      <Composition
        id="Story2D"
        component={Story2D}
        fps={FPS}
        width={1080}
        height={1920}
        durationInFrames={30}
        defaultProps={{ frames: 30 } as unknown as Story2DProps}
        calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, props.frames ?? 30) })}
      />
      <Composition
        id="Launch3D"
        component={Launch3D}
        fps={FPS}
        width={1080}
        height={1920}
        durationInFrames={30}
        defaultProps={{
          frames: 9 * 60, seed: "launch3d", accent: "#22D3EE", captions: [], callouts: [], cap: { y: 1300, size: 84 },
          shots: ["ignition", "tower", "ascent", "staging", "orbit", "translunar", "lunarorbit", "earthrise", "splashdown"]
            .map((kind, i) => ({ kind, from: i * 60, to: (i + 1) * 60 })),
        } as Launch3DProps}
        calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, props.frames ?? 30) })}
      />
      <Composition
        id="Explain"
        component={Explain}
        fps={FPS}
        width={1080}
        height={1920}
        durationInFrames={30}
        defaultProps={{ frames: 30 } as unknown as ExplainProps}
        calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, props.frames ?? 30) })}
      />
      <Composition
        id="Chant"
        component={Chant}
        fps={FPS}
        width={1080}
        height={1920}
        durationInFrames={30}
        defaultProps={{ frames: 30 } as unknown as ChantProps}
        calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, props.frames ?? 30) })}
      />
    </>
  );
};

registerRoot(RemotionRoot);
