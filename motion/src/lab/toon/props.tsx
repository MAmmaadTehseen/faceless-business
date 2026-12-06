// toon/props.tsx: props drawn in code. Origin = bottom centre. st: 0 normal, 1 broken, 2 switched on, 3 being eaten.
import React from "react";

const OL = 6;
type PP = { st: number; ink: string; frame: number; pal: Record<string, string> };

const Kiosk: React.FC<PP> = ({ st, ink, frame, pal }) => {
  const red = pal.accent ?? "#E5533D";
  if (st === 1) {
    return (
      <g>
        <path d="M -190 0 L -150 -120 L 160 -96 L 196 0 Z" fill="#F4EBDD" stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
        {[-120, -40, 40, 120].map((x) => <path key={x} d={`M ${x} -6 L ${x + 14} -100`} stroke={red} strokeWidth={34} opacity={0.85} />)}
        <path d="M -190 0 L -150 -120 L 160 -96 L 196 0 Z" fill="none" stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
        <rect x={-200} y={-150} width={170} height={20} rx={6} fill={pal.wood} stroke={ink} strokeWidth={OL} transform="rotate(-14 -120 -140)" />
        <rect x={20} y={-190} width={200} height={20} rx={6} fill={pal.wood} stroke={ink} strokeWidth={OL} transform="rotate(22 120 -180)" />
        <path d="M -210 -110 Q -100 -210 40 -170 Q 140 -140 210 -190 L 220 -150 Q 120 -90 30 -126 Q -100 -160 -200 -70 Z" fill={red} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
      </g>
    );
  }
  const scallops = [];
  for (let i = 0; i < 8; i++) {
    const x = -200 + i * 50;
    scallops.push(<path key={i} d={`M ${x} -418 Q ${x + 25} -384 ${x + 50} -418 Z`} fill={i % 2 ? "#FFF6E8" : red} stroke={ink} strokeWidth={OL * 0.7} strokeLinejoin="round" />);
  }
  return (
    <g>
      {[-160, 160].map((x) => <rect key={x} x={x - 9} y={-430} width={18} height={180} fill={pal.wood_dark} stroke={ink} strokeWidth={OL} />)}
      <path d="M -214 -418 L -180 -470 L 180 -470 L 214 -418 Z" fill={red} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
      {[-120, -40, 40, 120].map((x) => <path key={x} d={`M ${x - 22} -470 L ${x + 22} -470 L ${x + 30} -418 L ${x - 30} -418 Z`} fill="#FFF6E8" />)}
      <path d="M -214 -418 L -180 -470 L 180 -470 L 214 -418 Z" fill="none" stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
      {scallops}
      {/* menu board: a fries picture and a fish picture, no words */}
      <rect x={-60} y={-410} width={120} height={70} rx={8} fill="#2E3B3A" stroke={ink} strokeWidth={OL * 0.7} />
      <path d="M -40 -352 L -30 -386 L -10 -386 L -20 -352 Z" fill={red} />
      {[-34, -27, -20].map((x) => <rect key={x} x={x} y={-400} width={5} height={18} fill="#F6C445" />)}
      <path d="M 10 -372 Q 30 -392 48 -372 Q 30 -352 10 -372 Z M 48 -372 L 58 -382 L 58 -362 Z" fill="#BFD3DF" />
      {/* counter box */}
      <rect x={-180} y={-265} width={360} height={265} fill="#FFF6E8" stroke={ink} strokeWidth={OL} />
      {[-135, -45, 45, 135].map((x) => <rect key={x} x={x - 22} y={-258} width={44} height={258} fill={red} opacity={0.9} />)}
      <rect x={-180} y={-265} width={360} height={265} fill="none" stroke={ink} strokeWidth={OL} />
      <rect x={-196} y={-282} width={392} height={26} rx={8} fill={pal.wood} stroke={ink} strokeWidth={OL} />
      <rect x={-180} y={-20} width={360} height={20} fill={pal.wood_dark} stroke={ink} strokeWidth={OL * 0.7} />
    </g>
  );
};

const Fries: React.FC<PP & { fake?: boolean }> = ({ ink, fake, pal, frame }) => {
  const stick = fake ? "#8A5A2E" : "#F6C445";
  const cone = fake ? "#B9875A" : (pal.accent ?? "#E5533D");
  return (
    <g>
      {[-22, -10, 2, 14, 24].map((x, i) => (
        <g key={i} transform={`rotate(${x / 4} ${x} -40)`}>
          <rect x={x - 6} y={-96 - (i % 2) * 10} width={fake ? 14 : 12} height={64} rx={fake ? 1 : 3} fill={stick} stroke={ink} strokeWidth={4} />
          {fake && <>
            <path d={`M ${x - 2} ${-88 - (i % 2) * 10} q 4 12 0 24 q -3 10 2 22`} fill="none" stroke="#5A3A1C" strokeWidth={2.5} />
            <circle cx={x + 2} cy={-70 - (i % 2) * 10} r={2.6} fill="#5A3A1C" />
            <path d={`M ${x - 6} ${-96 - (i % 2) * 10} l 7 -7 l 7 7`} fill={stick} stroke={ink} strokeWidth={3} />
          </>}
        </g>
      ))}
      <path d="M -34 -56 L 34 -56 L 22 0 L -22 0 Z" fill={cone} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
      {fake
        ? <><path d="M -26 -46 L 26 -46 M -22 -30 L 22 -30 M -18 -14 L 18 -14" stroke="#7C5233" strokeWidth={3} /><circle cx={0} cy={-24} r={5} fill="#9AA8B3" stroke={ink} strokeWidth={2} /></>
        : <path d="M -28 -40 L 28 -40" stroke="#FFFFFF" strokeWidth={5} opacity={0.8} />}
      {!fake && [0, 1].map((i) => (
        <path key={i} d={`M ${-12 + i * 22} -110 q 8 -12 0 -24 q -8 -12 0 -24`} fill="none" stroke="#FFFFFF" strokeWidth={4} strokeLinecap="round"
          opacity={0.5 + 0.3 * Math.sin(frame * 0.15 + i)} transform={`translate(0 ${-((frame * 0.8 + i * 10) % 16)})`} />
      ))}
    </g>
  );
};

const Fish: React.FC<PP> = ({ ink }) => (
  <g>
    <path d="M -50 -26 Q -10 -60 34 -26 Q -10 8 -50 -26 Z" fill="#BFD3DF" stroke={ink} strokeWidth={OL} />
    <path d="M 30 -26 L 56 -46 L 56 -6 Z" fill="#9AB0BF" stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
    {[-30, -16, -2].map((x) => <path key={x} d={`M ${x} -40 L ${x + 8} -14`} stroke="#7A5A3A" strokeWidth={5} />)}
    <circle cx={-36} cy={-30} r={4} fill={ink} />
  </g>
);

const Lid: React.FC<PP> = ({ st, ink }) => (
  <g transform={st === 1 ? "rotate(-18) translate(0 6)" : undefined}>
    <path d="M -64 -6 Q -64 -84 0 -84 Q 64 -84 64 -6 Z" fill="#C9D3DB" stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
    <path d="M -40 -30 Q -40 -66 -6 -72" fill="none" stroke="#FFFFFF" strokeWidth={8} strokeLinecap="round" opacity={0.7} />
    <rect x={-72} y={-10} width={144} height={14} rx={7} fill="#9AA8B3" stroke={ink} strokeWidth={OL} />
    <circle cx={0} cy={-92} r={12} fill="#556270" stroke={ink} strokeWidth={OL * 0.8} />
    {st === 1 && <path d="M -20 -80 L -6 -50 L -18 -30" fill="none" stroke={ink} strokeWidth={4} />}
  </g>
);

const Sign: React.FC<PP> = ({ st, ink, pal }) => (
  <g transform={st === 1 ? "rotate(28 0 0)" : undefined}>
    <rect x={-8} y={-140} width={16} height={140} fill={pal.wood_dark ?? "#7C5233"} stroke={ink} strokeWidth={OL} />
    <rect x={-74} y={-222} width={148} height={110} rx={10} fill="#FFF6E8" stroke={ink} strokeWidth={OL} />
    {/* gull silhouette crossed out */}
    <path d="M -30 -160 Q -10 -196 14 -176 Q 30 -190 40 -170 L 24 -168 Q 14 -146 -14 -150 Z" fill="#6F7D8B" />
    <circle cx={0} cy={-167} r={42} fill="none" stroke={pal.accent ?? "#E5533D"} strokeWidth={10} />
    <line x1={-30} y1={-197} x2={30} y2={-137} stroke={pal.accent ?? "#E5533D"} strokeWidth={10} />
    {st === 1 && <path d="M -74 -150 L -40 -170 L -10 -140 L 20 -175 L 74 -150 L 74 -112 L -74 -112 Z" fill={pal.sand ?? "#F2D49B"} stroke={ink} strokeWidth={OL} />}
  </g>
);

const Umbrella: React.FC<PP> = ({ st, ink, frame }) => {
  const segs = 6;
  const flip = st === 1;
  return (
    <g>
      <rect x={-6} y={-320} width={12} height={320} fill="#E8E2D6" stroke={ink} strokeWidth={OL * 0.8} />
      <g transform={flip ? "translate(0 -330) scale(1 -1) translate(0 330)" : undefined}>
        {Array.from({ length: segs }).map((_, i) => {
          const x0 = -190 + (380 * i) / segs, x1 = -190 + (380 * (i + 1)) / segs;
          return <path key={i} d={`M 0 -330 L ${x0} -250 Q ${(x0 + x1) / 2} -236 ${x1} -250 Z`} fill={i % 2 ? "#FFF6E8" : "#E5533D"} stroke={ink} strokeWidth={OL * 0.8} strokeLinejoin="round" />;
        })}
        <circle cx={0} cy={-334} r={10} fill="#E5533D" stroke={ink} strokeWidth={4} />
      </g>
      {flip && <path d={`M -20 -300 l -30 ${-20 + 4 * Math.sin(frame)} M 20 -310 l 26 -24`} stroke={ink} strokeWidth={4} />}
    </g>
  );
};

const Scarecrow: React.FC<PP> = ({ st, ink, pal }) => {
  if (st === 1) {
    return (
      <g>
        {[[-80, -20, 30], [0, -24, 38], [80, -18, 28], [30, -12, 22]].map(([x, y, r], i) => (
          <ellipse key={i} cx={x} cy={y} rx={r} ry={r * 0.7} fill={i % 2 ? "#F0C7B0" : "#E9DCC4"} stroke={ink} strokeWidth={OL} />
        ))}
        <rect x={-120} y={-12} width={100} height={10} fill={pal.wood_dark ?? "#7C5233"} transform="rotate(12 -70 -8)" />
      </g>
    );
  }
  return (
    <g>
      <rect x={-6} y={-200} width={12} height={200} fill={pal.wood_dark ?? "#7C5233"} stroke={ink} strokeWidth={OL * 0.7} />
      <rect x={-90} y={-200} width={180} height={12} rx={6} fill={pal.wood_dark ?? "#7C5233"} stroke={ink} strokeWidth={OL * 0.7} />
      {[[0, -60, 52], [0, -140, 44]].map(([x, y, r], i) => (
        <g key={i}>
          <ellipse cx={x} cy={y} rx={r} ry={r * 0.8} fill={i ? "#F0C7B0" : "#E9DCC4"} stroke={ink} strokeWidth={OL} />
          <path d={`M ${x - r * 0.6} ${y} Q ${x} ${y - r * 0.6} ${x + r * 0.6} ${y}`} fill="none" stroke={ink} strokeWidth={3} opacity={0.5} />
        </g>
      ))}
      <path d="M -40 -250 Q 0 -320 40 -250 Z" fill="#E9DCC4" stroke={ink} strokeWidth={OL} />
      <circle cx={0} cy={-232} r={34} fill="#F6EAD8" stroke={ink} strokeWidth={OL} />
      <circle cx={-11} cy={-236} r={6} fill={ink} />
      <circle cx={11} cy={-236} r={6} fill={ink} />
      <path d="M -12 -216 L 12 -216" stroke={ink} strokeWidth={4} strokeLinecap="round" />
    </g>
  );
};

const Bucket: React.FC<PP> = ({ ink }) => (
  <g>
    <path d="M -44 -86 L 44 -86 L 34 0 L -34 0 Z" fill="#3B82C4" stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
    <path d="M -40 -86 Q 0 -140 40 -86" fill="none" stroke={ink} strokeWidth={5} />
    <rect x={-46} y={-92} width={92} height={12} rx={5} fill="#5FA3DE" stroke={ink} strokeWidth={4} />
  </g>
);

const Mug: React.FC<PP> = ({ st, ink }) =>
  st === 1 ? (
    <g>
      <path d="M -40 0 L -30 -30 L -10 -10 L 0 -40 L 10 -6 Z" fill="#F2A541" stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
      <path d="M 20 0 L 40 -24 L 46 0 Z" fill="#F2A541" stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
    </g>
  ) : (
    <g>
      <path d="M 30 -66 Q 66 -60 62 -40 Q 58 -20 30 -26" fill="none" stroke={ink} strokeWidth={16} />
      <path d="M 30 -66 Q 66 -60 62 -40 Q 58 -20 30 -26" fill="none" stroke="#F2A541" strokeWidth={8} />
      <rect x={-38} y={-86} width={72} height={86} rx={12} fill="#F2A541" stroke={ink} strokeWidth={OL} />
      <rect x={-26} y={-60} width={14} height={40} rx={7} fill="#FFFFFF" opacity={0.35} />
    </g>
  );

const Spoon: React.FC<PP> = ({ ink }) => (
  <g transform="rotate(-12)">
    <rect x={-7} y={-70} width={14} height={70} rx={7} fill="#C9D3DB" stroke={ink} strokeWidth={4} />
    <ellipse cx={0} cy={-98} rx={30} ry={36} fill="#C9D3DB" stroke={ink} strokeWidth={5} />
    <ellipse cx={-6} cy={-104} rx={14} ry={18} fill="#FFFFFF" opacity={0.6} />
  </g>
);

const TeaTowel: React.FC<PP> = ({ ink }) => {
  const cells = [];
  for (let i = 0; i < 4; i++) for (let j = 0; j < 3; j++) if ((i + j) % 2) cells.push(<rect key={`${i}${j}`} x={-66 + i * 33} y={-116 + j * 36} width={33} height={36} fill="#D9483B" opacity={0.75} />);
  return (
    <g>
      <path d="M -70 0 Q -76 -60 -60 -116 Q 0 -128 60 -116 Q 76 -60 70 0 Q 0 10 -70 0 Z" fill="#F4EBDD" stroke={ink} strokeWidth={OL} />
      {cells}
      <path d="M -70 0 Q -76 -60 -60 -116 Q 0 -128 60 -116 Q 76 -60 70 0 Q 0 10 -70 0 Z" fill="none" stroke={ink} strokeWidth={OL} />
    </g>
  );
};

const Sponge: React.FC<PP> = ({ ink }) => (
  <g>
    <rect x={-44} y={-48} width={88} height={30} rx={8} fill="#F6D54A" stroke={ink} strokeWidth={OL} />
    <rect x={-44} y={-22} width={88} height={22} rx={6} fill="#3BB273" stroke={ink} strokeWidth={OL} />
    {[-24, 0, 22].map((x) => <circle key={x} cx={x} cy={-34} r={4} fill="#D4B12E" />)}
  </g>
);

const Toast: React.FC<PP> = ({ ink }) => (
  <g>
    <path d="M -38 0 L -38 -56 Q -44 -82 -18 -80 Q 0 -96 18 -80 Q 44 -82 38 -56 L 38 0 Z" fill="#C98A47" stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
    <path d="M -28 -6 L -28 -54 Q -30 -70 -12 -68 Q 0 -80 12 -68 Q 30 -70 28 -54 L 28 -6 Z" fill="#E9BE7C" />
  </g>
);

const Clock: React.FC<PP> = ({ st, ink, frame }) => {
  const ring = st === 2 ? 5 * Math.sin(frame * 2.2) : 0;
  return (
    <g transform={`rotate(${ring} 0 -60)`}>
      {[-36, 36].map((x) => <circle key={x} cx={x} cy={-106} r={18} fill="#C9D3DB" stroke={ink} strokeWidth={OL} />)}
      <rect x={-6} y={-122} width={12} height={20} fill="#556270" />
      {[-30, 30].map((x) => <path key={x} d={`M ${x} -20 L ${x * 1.4} 0`} stroke={ink} strokeWidth={8} strokeLinecap="round" />)}
      <circle cx={0} cy={-58} r={50} fill="#D9483B" stroke={ink} strokeWidth={OL} />
      <circle cx={0} cy={-58} r={38} fill="#FFF6E8" stroke={ink} strokeWidth={4} />
      {Array.from({ length: 12 }).map((_, i) => {
        const a = (i / 12) * Math.PI * 2;
        return <line key={i} x1={Math.sin(a) * 30} y1={-58 - Math.cos(a) * 30} x2={Math.sin(a) * 34} y2={-58 - Math.cos(a) * 34} stroke={ink} strokeWidth={3} />;
      })}
      <line x1={0} y1={-58} x2={0} y2={-84} stroke={ink} strokeWidth={5} strokeLinecap="round" />
      <line x1={0} y1={-58} x2={20} y2={-50} stroke={ink} strokeWidth={5} strokeLinecap="round" />
      {st === 1 && <path d="M 30 -80 q 20 -10 10 -24 q -10 -14 10 -24 q 20 -10 10 -24" fill="none" stroke="#C9D3DB" strokeWidth={5} />}
    </g>
  );
};

const Lamp: React.FC<PP> = ({ st, ink, pal, frame }) => (
  <g>
    {st === 2 && (
      <>
        <path d="M -40 -190 L -170 40 L 170 40 L 40 -190 Z" fill={pal.glow ?? "#FFD98A"} opacity={0.18 + 0.02 * Math.sin(frame * 0.3)} />
        <circle cx={0} cy={-170} r={90} fill={pal.glow ?? "#FFD98A"} opacity={0.22} />
      </>
    )}
    <ellipse cx={0} cy={-8} rx={56} ry={14} fill="#3E4A5C" stroke={ink} strokeWidth={OL} />
    <path d="M 0 -10 L 30 -110 L -10 -170" fill="none" stroke={ink} strokeWidth={16} strokeLinecap="round" strokeLinejoin="round" />
    <path d="M 0 -10 L 30 -110 L -10 -170" fill="none" stroke="#5B6B80" strokeWidth={8} strokeLinecap="round" strokeLinejoin="round" />
    <rect x={20} y={-20} width={24} height={12} rx={4} fill={st === 2 ? "#3BB273" : "#8A94A6"} stroke={ink} strokeWidth={3} />
    <g transform={st === 1 ? "rotate(30 -10 -170)" : undefined}>
      <path d="M -60 -150 L -40 -220 L 30 -220 L 46 -150 Z" fill={st === 2 ? "#FFE7A8" : "#2F8F83"} stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
      {st === 2 && <ellipse cx={-6} cy={-150} rx={40} ry={10} fill="#FFF6D6" />}
      {st === 1 && <path d="M -30 -200 L -10 -180 L -24 -160" fill="none" stroke={ink} strokeWidth={4} />}
    </g>
  </g>
);

const Slipper: React.FC<PP> = ({ ink }) => (
  <g>
    <path d="M -64 0 Q -70 -40 -30 -44 L 40 -40 Q 70 -30 66 0 Z" fill="#B7A6D6" stroke={ink} strokeWidth={OL} />
    <path d="M -20 -40 Q 10 -64 40 -40" fill="#F4EBDD" stroke={ink} strokeWidth={OL} />
  </g>
);

const Cork: React.FC<PP> = ({ ink }) => (
  <g>
    <path d="M -26 0 L -30 -58 L 30 -58 L 26 0 Z" fill="#E2B57A" stroke={ink} strokeWidth={OL} strokeLinejoin="round" />
    <ellipse cx={0} cy={-58} rx={30} ry={8} fill="#F0CD98" stroke={ink} strokeWidth={4} />
    {[[-12, -30], [10, -18], [6, -42]].map(([x, y]) => <circle key={`${x}${y}`} cx={x} cy={y} r={4} fill="#A9744A" />)}
  </g>
);

export const PROPS: Record<string, React.FC<PP>> = {
  kiosk: Kiosk, fries: (p) => <Fries {...p} />, fake_fries: (p) => <Fries {...p} fake />, fish: Fish, lid: Lid, sign: Sign,
  umbrella: Umbrella, scarecrow: Scarecrow, bucket: Bucket, mug: Mug, spoon: Spoon, tea_towel: TeaTowel, sponge: Sponge,
  toast: Toast, alarm_clock: Clock, lamp: Lamp, slipper: Slipper, cork: Cork,
};
