// toon/sets_family.tsx: 2D painted sets of the family cartoon series (living, yard, playground). World = 1920x1080
// stage, feet line y=900; everything is painted well past the stage (x -700..2620, y -1000..1700) because the portrait
// camera sees far above and below it. Surfaces match the series JSON: sofa seat 760 (x 720..1200), yard bench 760
// (540..700), playground bench 770 (680..840), slide top 560 (200..320), climbing frame 560 (1380..1540).
import React from "react";
import { tone } from "./rigs_family";

type SP = { set: string; weather: string; frame: number; pal: Record<string, string> };
const X0 = -700, W = 3320, TOP = -1000, BOT = 1700;
const OL = 6;
const S = (ink: string, w = OL) => ({ stroke: ink, strokeWidth: w, strokeLinejoin: "round" as const, strokeLinecap: "round" as const });
const rnd = (i: number) => { const v = Math.sin(i * 127.1 + 11.7) * 43758.5453; return v - Math.floor(v); };

const Cloud: React.FC<{ x: number; y: number; s: number }> = ({ x, y, s }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M -110 20 C -150 20 -150 -30 -104 -32 C -96 -78 -30 -84 -12 -50 C 14 -84 78 -66 78 -28 C 124 -32 130 20 92 20 Z" fill="#FFFFFF" />
    <path d="M -110 20 C -130 20 -138 6 -134 -8 C -100 8 60 10 116 -8 C 116 10 108 20 92 20 Z" fill="#D5E9F3" />
  </g>
);

const Plant: React.FC<{ x: number; y: number; s: number; ink: string; frame: number }> = ({ x, y, s, ink, frame }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    {[-58, -32, -8, 18, 44, 66].map((a, i) => (
      <g key={i} transform={`translate(0 -70) rotate(${a + Math.sin(frame * 0.04 + i) * 1.5})`}>
        <path d="M 0 0 C -30 -50 -22 -120 0 -150 C 22 -120 30 -50 0 0 Z" fill={i % 2 ? "#4E9E58" : "#3C8549"} {...S(ink, 5)} />
        <path d="M 0 -10 L 0 -125" stroke="#2F6B3A" strokeWidth={4} />
      </g>
    ))}
    <path d="M -46 -76 L 46 -76 L 34 0 L -34 0 Z" fill="#D0754A" {...S(ink)} />
    <path d="M -46 -76 L -22 -76 L -16 0 L -34 0 Z" fill="#AF5C37" />
    <rect x={-54} y={-92} width={108} height={22} rx={6} fill="#DE8A5E" {...S(ink)} />
  </g>
);

const Picture: React.FC<{ x: number; y: number; w: number; h: number; ink: string; kind: number }> = ({ x, y, w, h, ink, kind }) => (
  <g transform={`translate(${x} ${y})`}>
    <rect x={8} y={12} width={w} height={h} fill="#000000" opacity={0.13} />
    <rect width={w} height={h} rx={4} fill="#9A6238" {...S(ink)} />
    <rect x={13} y={13} width={w - 26} height={h - 26} fill={kind ? "#BFE3F2" : "#FCE9C0"} {...S(ink, 3)} />
    {kind ? (
      <g>
        <path d={`M 14 ${h - 14} L ${w * 0.4} ${h * 0.38} L ${w * 0.62} ${h * 0.68} L ${w * 0.74} ${h * 0.52} L ${w - 14} ${h - 14} Z`} fill="#5C8F6B" />
        <circle cx={w * 0.74} cy={h * 0.3} r={w * 0.075} fill="#F5C542" />
      </g>
    ) : (
      <g>
        <path d={`M ${w * 0.5} ${h * 0.74} C ${w * 0.12} ${h * 0.48} ${w * 0.3} ${h * 0.18} ${w * 0.5} ${h * 0.4} C ${w * 0.7} ${h * 0.18} ${w * 0.88} ${h * 0.48} ${w * 0.5} ${h * 0.74} Z`} fill="#E36D5C" />
      </g>
    )}
  </g>
);

// ------------------------------------------------------------------------------------------------ living room
const Living: React.FC<SP> = ({ frame, pal }) => {
  const ink = pal.ink, wall = pal.wall, wd = pal.wall_dark, sofa = pal.rug, sd = tone(sofa, 0.8), sl = tone(sofa, 1.16);
  const BASE = 836;
  return (
    <g>
      <rect x={X0} y={TOP} width={W} height={BASE - TOP} fill="url(#fwall)" />
      {Array.from({ length: 28 }, (_, i) => <rect key={i} x={X0 + i * 120} y={TOP} width={56} height={BASE - TOP} fill={wd} opacity={0.2} />)}
      {/* floor: planks converge a little towards the wall */}
      {/* below the drawn planks: a deep pull-back showed a white strip under the floor (2026-12-18) */}
      <rect x={X0} y={BOT - 4} width={W} height={2000} fill={tone(pal.floor, 0.8)} />
      <rect x={X0} y={BASE} width={W} height={BOT - BASE} fill="url(#ffloor)" />
      {[878, 936, 1016, 1124, 1268, 1456].map((y) => <line key={y} x1={X0} y1={y} x2={X0 + W} y2={y} stroke={tone(pal.floor, 0.72)} strokeWidth={4} />)}
      {Array.from({ length: 34 }, (_, i) => {
        const rows = [BASE, 878, 936, 1016, 1124, 1268, 1456, BOT], r = i % 7, x = X0 + rnd(i) * W;
        return <line key={i} x1={x} y1={rows[r]} x2={x + (x - 960) * 0.03} y2={rows[r + 1]} stroke={tone(pal.floor, 0.72)} strokeWidth={4} />;
      })}
      <rect x={X0} y={BASE - 30} width={W} height={32} fill="#FFFDF6" {...S(ink, 5)} />
      {/* window */}
      <g>
        <rect x={752} y={196} width={416} height={322} fill="url(#fsky)" {...S(ink)} />
        <clipPath id="fwin"><rect x={755} y={199} width={410} height={316} /></clipPath>
        <g clipPath="url(#fwin)">
          <Cloud x={860 + ((frame * 0.25) % 480)} y={290} s={0.62} />
          <path d="M 740 520 C 800 420 880 430 940 474 C 1000 410 1100 420 1180 500 L 1180 530 L 740 530 Z" fill={pal.grass} {...S(ink, 4)} />
          <path d="M 780 190 L 850 190 L 760 520 L 740 520 L 740 350 Z M 900 190 L 930 190 L 830 520 L 800 520 Z" fill="#FFFFFF" opacity={0.28} />
        </g>
        <path d="M 960 196 V 518 M 752 352 H 1168" stroke={ink} strokeWidth={20} />
        <path d="M 960 199 V 515 M 755 352 H 1165" stroke="#FFFDF6" strokeWidth={10} />
        <rect x={752} y={196} width={416} height={322} fill="none" stroke={ink} strokeWidth={24} />
        <rect x={752} y={196} width={416} height={322} fill="none" stroke="#FFFDF6" strokeWidth={13} />
        <rect x={724} y={516} width={472} height={24} rx={5} fill="#FFFDF6" {...S(ink)} />
        {[-1, 1].map((d) => (
          <g key={d} transform={`translate(960 0) scale(${d} 1)`}>
            <path d="M 148 166 L 292 166 C 290 300 300 440 286 566 Q 262 580 244 564 Q 226 580 210 562 C 226 440 176 330 148 166 Z" fill={pal.accent} {...S(ink)} />
            <path d="M 186 172 C 206 320 240 430 232 556 M 226 172 C 240 320 264 430 258 560" fill="none" stroke={tone(pal.accent, 0.76)} strokeWidth={8} strokeLinecap="round" />
          </g>
        ))}
        <path d="M 640 164 H 1280" stroke={ink} strokeWidth={24} strokeLinecap="round" />
        <path d="M 640 164 H 1280" stroke={pal.wood} strokeWidth={12} strokeLinecap="round" />
      </g>
      {/* mirror on the left wall, pictures */}
      <ellipse cx={308} cy={468} rx={106} ry={146} fill="#000000" opacity={0.12} />
      <ellipse cx={300} cy={456} rx={106} ry={146} fill={pal.wood} {...S(ink)} />
      <ellipse cx={300} cy={456} rx={82} ry={122} fill="#CBE6EE" {...S(ink, 4)} />
      <path d="M 254 470 L 320 360 M 276 506 L 352 384" stroke="#FFFFFF" strokeWidth={13} strokeLinecap="round" opacity={0.8} />
      <Picture x={468} y={300} w={130} h={160} ink={ink} kind={0} />
      <Picture x={1330} y={270} w={196} h={146} ink={ink} kind={1} />
      {/* door */}
      <rect x={1752} y={330} width={216} height={506} fill="#FFFDF6" {...S(ink)} />
      <rect x={1774} y={352} width={172} height={484} fill={pal.wood} {...S(ink)} />
      {[376, 606].map((y) => <rect key={y} x={1798} y={y} width={124} height={y === 376 ? 200 : 206} rx={5} fill={tone(pal.wood, 0.86)} {...S(ink, 4)} />)}
      <circle cx={1792} cy={592} r={11} fill={pal.accent} {...S(ink, 4)} />
      {/* TV on its stand */}
      <path d="M 1516 724 H 1726 V 856 H 1700 V 838 H 1542 V 856 H 1516 Z" fill={pal.wood} {...S(ink)} />
      <path d="M 1621 728 V 834" stroke={ink} strokeWidth={4} />
      <circle cx={1606} cy={782} r={6} fill={ink} /><circle cx={1636} cy={782} r={6} fill={ink} />
      <rect x={1510} y={562} width={222} height={148} rx={16} fill="#3B3F4C" {...S(ink)} />
      <rect x={1526} y={576} width={190} height={118} rx={10} fill="#6E8FA6" {...S(ink, 4)} />
      <path d="M 1544 676 L 1598 584 M 1574 684 L 1632 584" stroke="#FFFFFF" strokeWidth={10} opacity={0.25} strokeLinecap="round" />
      <path d="M 1594 724 L 1604 710 H 1638 L 1648 724 Z" fill="#2B2E38" {...S(ink, 4)} />
      {/* floor lamp and plants */}
      <path d="M 610 846 V 420" stroke={ink} strokeWidth={18} /><path d="M 610 846 V 420" stroke={pal.wood_dark} strokeWidth={7} />
      <ellipse cx={610} cy={850} rx={48} ry={12} fill={pal.wood_dark} {...S(ink)} />
      <path d="M 572 350 L 648 350 L 684 446 L 536 446 Z" fill="#FFE7A3" {...S(ink)} />
      <circle cx={610} cy={430} r={230} fill="url(#flamp)" />
      <Plant x={1330} y={862} s={1.15} ink={ink} frame={frame} />
      {/* rug */}
      <ellipse cx={960} cy={930} rx={470} ry={62} fill={tone(pal.accent, 0.86)} {...S(ink)} />
      <ellipse cx={960} cy={926} rx={420} ry={50} fill="#FFF3D6" />
      <ellipse cx={960} cy={924} rx={350} ry={38} fill={pal.accent} />
      {/* sofa: seat top at 760 */}
      <ellipse cx={960} cy={890} rx={330} ry={22} fill="#000000" opacity={0.18} />
      {[690, 1216].map((x) => <path key={x} d={`M ${x} 858 h 26 l -5 34 h -16 Z`} fill={pal.wood_dark} {...S(ink)} />)}
      <path d="M 690 800 C 676 640 690 586 760 580 Q 960 560 1160 580 C 1230 586 1244 640 1230 800 Z" fill={sofa} {...S(ink)} />
      <path d="M 960 572 V 752" stroke={sd} strokeWidth={8} />
      <path d="M 742 604 Q 850 588 936 590 M 986 590 Q 1080 590 1172 602" fill="none" stroke={sl} strokeWidth={11} strokeLinecap="round" />
      <path d="M 706 744 H 1214 V 862 H 706 Z" fill={sd} {...S(ink)} />
      <rect x={712} y={748} width={247} height={58} rx={20} fill={sl} {...S(ink)} />
      <rect x={961} y={748} width={247} height={58} rx={20} fill={sl} {...S(ink)} />
      {[-1, 1].map((d) => (
        <g key={d} transform={`translate(960 0) scale(${d} 1)`}>
          <path d="M 236 866 V 700 C 236 650 316 650 316 700 V 866 Z" fill={sofa} {...S(ink)} />
          <path d="M 294 700 V 858" stroke={sd} strokeWidth={15} strokeLinecap="round" />
        </g>
      ))}
      {/* window light falling into the room */}
      <path d="M 760 540 L 1160 540 L 1420 1060 L 800 1060 Z" fill="#FFF6D0" opacity={0.13} />
    </g>
  );
};

// ------------------------------------------------------------------------------------------------ outdoors
const Sky: React.FC<SP> = ({ frame, pal }) => (
  <g>
    <rect x={X0} y={TOP} width={W} height={1900} fill="url(#fsky)" />
    <circle cx={1560} cy={120} r={150} fill="#FFF3B0" opacity={0.35} />
    <circle cx={1560} cy={120} r={84} fill="#FFE27A" />
    {[[100, 170, 1.15], [900, 70, 0.85], [1800, 260, 1.0], [500, -240, 1.4], [1400, -330, 1.2]].map(([x, y, s], i) => (
      <Cloud key={i} x={((x + frame * (0.25 + i * 0.05) + 500) % 3000) - 500} y={y} s={s} />
    ))}
    <path d={`M ${X0} 700 C -300 560 60 600 320 650 C 640 530 900 580 1160 640 C 1500 540 1800 570 2100 640 C 2300 580 2500 600 2620 640 L 2620 900 L ${X0} 900 Z`} fill={tone(pal.grass, 1.35)} />
  </g>
);

const Grass: React.FC<{ pal: Record<string, string>; y: number }> = ({ pal, y }) => (
  <g>
    <rect x={X0} y={BOT - 4} width={W} height={2000} fill={pal.grass_dark} />
    <rect x={X0} y={y} width={W} height={BOT - y} fill="url(#fgrass)" />
    <path d={`M ${X0} ${y} H ${X0 + W}`} stroke={pal.ink} strokeWidth={5} />
    {Array.from({ length: 90 }, (_, i) => {
      const gy = y + 24 + rnd(i) * 640, gx = X0 + rnd(i + 200) * W, s = 0.7 + (gy - y) / 420;
      return <path key={i} d={`M ${gx} ${gy} l ${-8 * s} ${-18 * s} M ${gx} ${gy} l 0 ${-24 * s} M ${gx} ${gy} l ${9 * s} ${-17 * s}`} stroke={pal.grass_dark} strokeWidth={4.5} strokeLinecap="round" />;
    })}
    {Array.from({ length: 16 }, (_, i) => {
      const gy = y + 110 + rnd(i + 50) * 420, gx = X0 + rnd(i + 90) * W;
      return <g key={i}><circle cx={gx} cy={gy} r={8} fill={i % 2 ? "#FFFFFF" : "#F7A8C0"} {...S(pal.ink, 3)} /><circle cx={gx} cy={gy} r={3} fill="#F5C542" /></g>;
    })}
  </g>
);

const Bush: React.FC<{ x: number; y: number; s: number; c: string; ink: string }> = ({ x, y, s, c, ink }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M -120 0 C -160 -40 -120 -90 -80 -76 C -70 -130 10 -136 24 -88 C 70 -120 124 -80 104 -42 C 136 -30 130 0 112 0 Z" fill={c} {...S(ink)} />
    <path d="M -78 -38 q 16 -22 36 -12 M 10 -54 q 18 -20 38 -8 M -20 -20 q 14 -16 30 -8" fill="none" stroke={tone(c, 0.76)} strokeWidth={6} strokeLinecap="round" />
  </g>
);

const Tree: React.FC<{ x: number; y: number; s: number; pal: Record<string, string>; frame: number }> = ({ x, y, s, pal, frame }) => {
  const sw = Math.sin(frame * 0.03) * 5, leaf = pal.grass_dark;
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <path d="M -52 0 C -30 -60 -34 -240 -44 -380 L -120 -470 L -84 -490 L -16 -420 L 10 -520 L 44 -510 L 36 -410 L 130 -480 L 150 -450 L 46 -350 C 36 -220 34 -60 60 0 Z" fill={pal.wood} {...S(pal.ink)} />
      <path d="M -52 0 C -30 -60 -34 -240 -44 -380 L -18 -360 C -12 -220 -12 -70 -22 0 Z" fill={pal.wood_dark} opacity={0.75} />
      <path d="M 8 -250 q 14 40 2 80 M 14 -120 q 8 30 0 60" fill="none" stroke={pal.wood_dark} strokeWidth={6} strokeLinecap="round" />
      <g transform={`translate(${sw} 0)`}>
        <path d="M -250 -430 C -340 -470 -320 -590 -230 -600 C -250 -710 -110 -770 -40 -710 C 10 -800 160 -780 178 -690 C 290 -700 330 -570 262 -520 C 300 -440 200 -390 140 -420 C 90 -370 -20 -370 -60 -420 C -110 -370 -220 -370 -250 -430 Z" fill={leaf} {...S(pal.ink)} />
        <path d="M -190 -560 C -200 -650 -90 -700 -40 -650 C 10 -730 130 -710 140 -630 C 60 -600 -60 -590 -190 -560 Z" fill={tone(leaf, 1.2)} />
        {[[-150, -480], [-40, -500], [80, -490], [180, -560], [-200, -530], [20, -590]].map(([a, b], i) => <path key={i} d={`M ${a} ${b} q 18 -20 38 -4`} fill="none" stroke={tone(leaf, 0.74)} strokeWidth={7} strokeLinecap="round" />)}
      </g>
    </g>
  );
};

const Bench: React.FC<{ x0: number; x1: number; top: number; pal: Record<string, string> }> = ({ x0, x1, top, pal }) => (
  <g>
    <ellipse cx={(x0 + x1) / 2} cy={892} rx={(x1 - x0) / 2 + 24} ry={12} fill="#000000" opacity={0.18} />
    {[x0 + 14, x1 - 28].map((x) => <rect key={x} x={x} y={top - 96} width={14} height={892 - top + 96} fill="#4A4F5C" {...S(pal.ink, 5)} />)}
    {[top - 96, top - 58].map((y) => <rect key={y} x={x0 - 8} y={y} width={x1 - x0 + 16} height={26} rx={6} fill={pal.wood} {...S(pal.ink)} />)}
    <rect x={x0 - 14} y={top} width={x1 - x0 + 28} height={24} rx={6} fill={tone(pal.wood, 1.14)} {...S(pal.ink)} />
  </g>
);

const Fence: React.FC<{ x0: number; x1: number; y: number; c: string; ink: string }> = ({ x0, x1, y, c, ink }) => (
  <g>
    {[y - 104, y - 46].map((v) => <rect key={v} x={x0} y={v} width={x1 - x0} height={18} fill={tone(c, 0.9)} {...S(ink, 5)} />)}
    {Array.from({ length: Math.ceil((x1 - x0) / 58) }, (_, i) => {
      const x = x0 + i * 58;
      return <path key={i} d={`M ${x} ${y} V ${y - 126} L ${x + 18} ${y - 152} L ${x + 36} ${y - 126} V ${y} Z`} fill={c} {...S(ink, 5)} />;
    })}
  </g>
);

const Yard: React.FC<SP> = (p) => {
  const { pal, frame } = p, ink = pal.ink, sw = Math.sin(frame * 0.04) * 4;
  return (
    <g>
      <Sky {...p} />
      <Fence x0={640} x1={X0 + W} y={842} c={pal.fence} ink={ink} />
      <Bush x={1420} y={846} s={1.0} c={pal.grass_dark} ink={ink} />
      <Bush x={1960} y={846} s={1.25} c={tone(pal.grass_dark, 0.9)} ink={ink} />
      <Grass pal={pal} y={838} />
      {/* house front: wall, roof, door at x 330, window */}
      <rect x={X0} y={170} width={1170} height={680} fill="url(#fwall)" {...S(ink)} />
      {Array.from({ length: 11 }, (_, i) => <line key={i} x1={X0} y1={230 + i * 56} x2={470} y2={230 + i * 56} stroke={pal.wall_dark} strokeWidth={5} />)}
      <path d={`M ${X0} -120 L 360 -120 L 560 190 L ${X0} 190 Z`} fill={pal.roof} {...S(ink)} />
      {[-50, 30, 110].map((y, r) => Array.from({ length: 15 }, (_, i) => <path key={`${r}-${i}`} d={`M ${X0 + i * 84 + (r % 2) * 42} ${y} q 38 34 76 0`} fill="none" stroke={tone(pal.roof, 0.74)} strokeWidth={6} strokeLinecap="round" />))}
      <rect x={X0} y={186} width={1270} height={26} fill="#FFFDF6" {...S(ink)} />
      <rect x={222} y={426} width={216} height={424} fill="#FFFDF6" {...S(ink)} />
      <rect x={246} y={450} width={168} height={400} fill={tone(pal.accent, 0.92)} {...S(ink)} />
      {[474, 664].map((y) => <rect key={y} x={270} y={y} width={120} height={160} rx={6} fill={tone(pal.accent, 0.76)} {...S(ink, 4)} />)}
      <circle cx={392} cy={656} r={11} fill="#FFF3C4" {...S(ink, 4)} />
      <rect x={-90} y={420} width={230} height={210} fill="#A9DBEE" {...S(ink)} />
      <path d="M 25 420 V 630 M -90 525 H 140" stroke={ink} strokeWidth={16} /><path d="M 25 422 V 628 M -88 525 H 138" stroke="#FFFDF6" strokeWidth={7} />
      <rect x={-104} y={630} width={258} height={40} fill={pal.wood} {...S(ink)} />
      {[-70, -20, 30, 80, 122].map((x, i) => <circle key={x} cx={x} cy={622} r={17} fill={["#E36D5C", "#F5C542", "#F7A8C0"][i % 3]} {...S(ink, 4)} />)}
      {/* doorstep and path */}
      <path d="M 232 866 H 428 L 520 1180 H 180 Z" fill={pal.path} {...S(ink, 5)} />
      <rect x={206} y={842} width={248} height={30} rx={5} fill="#C9C3B8" {...S(ink)} />
      <Tree x={1060} y={872} s={1.12} pal={pal} frame={frame} />
      {/* rope swing */}
      <g transform={`rotate(${sw} 1226 360)`}>
        <path d="M 1196 372 V 728 M 1284 360 V 728" stroke={ink} strokeWidth={9} /><path d="M 1196 372 V 728 M 1284 360 V 728" stroke="#D9B07A" strokeWidth={4} />
        <rect x={1178} y={722} width={124} height={20} rx={5} fill={pal.wood} {...S(ink)} />
      </g>
      <Bench x0={540} x1={700} top={760} pal={pal} />
    </g>
  );
};

const Playground: React.FC<SP> = (p) => {
  const { pal, frame } = p, ink = pal.ink;
  return (
    <g>
      <Sky {...p} />
      <Tree x={90} y={850} s={0.82} pal={pal} frame={frame} />
      <Tree x={1860} y={850} s={0.92} pal={pal} frame={frame + 40} />
      <Fence x0={X0} x1={X0 + W} y={842} c={pal.fence} ink={ink} />
      <Grass pal={pal} y={838} />
      {/* slide: platform 200..320 at y 560, chute down to x 480 */}
      <path d="M 206 890 V 440 M 314 890 V 440" stroke={ink} strokeWidth={26} strokeLinecap="round" /><path d="M 206 890 V 440 M 314 890 V 440" stroke="#4F8FD6" strokeWidth={13} strokeLinecap="round" />
      {[640, 710, 780, 850].map((y) => <g key={y}><path d={`M 206 ${y} H 314`} stroke={ink} strokeWidth={20} /><path d={`M 206 ${y} H 314`} stroke="#F5C542" strokeWidth={9} /></g>)}
      <rect x={188} y={560} width={146} height={24} rx={6} fill={pal.wood} {...S(ink)} />
      <path d="M 190 440 L 260 366 L 330 440 Z" fill="#F5C542" {...S(ink)} />
      <path d="M 320 548 C 400 600 400 820 520 862 L 560 862 L 556 894 L 500 894 C 350 850 370 640 316 590 Z" fill="#E5483A" {...S(ink)} />
      <path d="M 334 572 C 396 640 396 820 512 874" fill="none" stroke="#F58A7C" strokeWidth={9} strokeLinecap="round" />
      <Bench x0={680} x1={840} top={770} pal={pal} />
      {/* climbing frame, top at 560 */}
      {[1380, 1460, 1540].map((x) => <g key={x}><path d={`M ${x} 890 V 566`} stroke={ink} strokeWidth={24} strokeLinecap="round" /><path d={`M ${x} 890 V 566`} stroke="#E5483A" strokeWidth={12} strokeLinecap="round" /></g>)}
      {[566, 674, 782].map((y) => <g key={y}><path d={`M 1372 ${y} H 1548`} stroke={ink} strokeWidth={24} strokeLinecap="round" /><path d={`M 1372 ${y} H 1548`} stroke="#4F8FD6" strokeWidth={12} strokeLinecap="round" /></g>)}
      {/* sandbox */}
      <path d="M 830 884 H 1130 L 1170 960 H 790 Z" fill={pal.wood} {...S(ink)} />
      <path d="M 850 894 H 1110 L 1136 944 H 824 Z" fill="#F2D49B" {...S(ink, 4)} />
      <path d="M 1010 930 l 34 -34 l 34 34 Z" fill="#E6C07F" {...S(ink, 4)} />
    </g>
  );
};

export const FamilySet2D: React.FC<SP> = (p) => {
  const { pal } = p;
  return (
    <g>
      <defs>
        <linearGradient id="fwall" x1="0" y1="0" x2="0" y2="1"><stop offset="0.3" stopColor={pal.wall_dark} /><stop offset="0.85" stopColor={pal.wall} /></linearGradient>
        <linearGradient id="ffloor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={tone(pal.floor, 1.1)} /><stop offset="0.6" stopColor={tone(pal.floor, 0.8)} /></linearGradient>
        <linearGradient id="fsky" x1="0" y1="0" x2="0" y2="1"><stop offset="0.2" stopColor={p.weather === "evening" ? "#F59E6C" : pal.sky_top} /><stop offset="0.95" stopColor={p.weather === "evening" ? "#FFE2AE" : pal.sky_bottom} /></linearGradient>
        <linearGradient id="fgrass" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={pal.grass} /><stop offset="0.7" stopColor={pal.grass_dark} /></linearGradient>
        <radialGradient id="flamp"><stop offset="0" stopColor="#FFE9A8" stopOpacity={0.5} /><stop offset="1" stopColor="#FFE9A8" stopOpacity={0} /></radialGradient>
      </defs>
      {p.set === "living" ? <Living {...p} /> : p.set === "playground" ? <Playground {...p} /> : <Yard {...p} />}
      {p.weather === "evening" || p.weather === "night" ? <rect x={X0} y={TOP} width={W} height={BOT - TOP + 2000} fill={p.weather === "night" ? "#2A2F6B" : "#F08A3C"} opacity={p.weather === "night" ? 0.4 : 0.12} /> : null}
    </g>
  );
};
