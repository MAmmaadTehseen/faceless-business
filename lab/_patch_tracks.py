"""One-off patch: bigger race tracks + Sun-distance marker (kept for the record)."""
p = 'motion/src/lab/kit/data.tsx'
s = open(p).read()
a = s.index('export const RaceTrack')
b = s.index('/** A row of n progress dots')
new = '''export const RaceTrack: React.FC<{
  y: number; x0: number; x1: number; max: number; color: string; tick?: number;
  value: number; now: number; lo: number; hi: number; show: number; flash: number; k?: number;
}> = ({ y, x0, x1, max, color, value, now, lo, hi, show, flash, tick = 50, k = 1.5 }) => {
  const px = (v: number) => x0 + (x1 - x0) * clamp01(v / max);
  const t = tones(color);
  const fillTo = x0 + (px(value) - x0) * clamp01(show);
  const th = 26 * k, bh = 46 * k, fh = 16 * k, ir = 20 * k;
  return (
    <g>
      <rect x={px(lo)} y={y - bh / 2} width={Math.max(0, px(hi) - px(lo))} height={bh} rx={12} fill={rgba(color, 0.16)} />
      <rect x={x0 - th / 2} y={y - th / 2} width={x1 - x0 + th} height={th} rx={th / 2} fill="#121A2E" stroke="#2A3850" strokeWidth={3} />
      {Array.from({ length: Math.floor(max / tick) + 1 }, (_, i) => (
        <rect key={i} x={px(i * tick) - 1.5} y={y + th / 2 + 4} width={3} height={i % 2 ? 8 : 14} fill="#2A3850" />
      ))}
      <rect x={px(lo) - 2.5} y={y - bh / 2} width={5} height={bh} rx={2} fill={rgba(color, 0.6)} />
      <rect x={px(hi) - 2.5} y={y - bh / 2} width={5} height={bh} rx={2} fill={rgba(color, 0.6)} />
      {show > 0 ? (
        <g>
          <rect x={x0 - fh / 2} y={y - fh / 2} width={Math.max(0, fillTo - x0 + fh / 2)} height={fh} rx={fh / 2} fill={t.lit} />
          <rect x={x0} y={y - fh / 2 + 2} width={Math.max(0, fillTo - x0)} height={4} rx={2} fill={rgba(t.rim, 0.7)} />
          <circle cx={fillTo} cy={y} r={ir * 1.6 * easeOutBack(show)} fill={rgba(color, 0.18)} />
          <circle cx={fillTo} cy={y} r={ir * easeOutBack(show)} fill={t.lit} stroke={C.ink} strokeWidth={4} />
          <circle cx={fillTo - ir * 0.3} cy={y - ir * 0.3} r={ir * 0.35 * clamp01(show)} fill={rgba(t.rim, 0.9)} />
        </g>
      ) : null}
      <path d={`M${px(now) - 13},${y - bh / 2 - 22} L${px(now) + 13},${y - bh / 2 - 22} L${px(now)},${y - bh / 2 - 4} Z`} fill={t.rim} />
      {flash > 0 ? <rect x={x0 - th / 2} y={y - th / 2} width={x1 - x0 + th} height={th} rx={th / 2} fill={rgba("#FFFFFF", 0.6 * flash)} /> : null}
    </g>
  );
};

'''
s = s[:a] + new + s[b:]
open(p, 'w').write(s)

p = 'motion/src/lab/Planet.tsx'
s = open(p).read()
SX = "110 + 860 * 149.6 / 270"
s = s.replace('''          <RaceTrack y={1520} x0={110} x1={970} max={270} color={C.A}''',
              '          {/* the Sun\'s distance (1 AU) marked between the tracks: a tiny sun, no text */}\n'
              f'          <line x1={{{SX}}} y1={{1530}} x2={{{SX}}} y2={{1700}} stroke={{rgba("#F0E442", 0.35)}} strokeWidth={{3}} strokeDasharray="8 8" />\n'
              f'          <Glow x={{{SX}}} y={{1615}} r={{14}} color="#FFB000" k={{0.9}} />\n'
              f'          <circle cx={{{SX}}} cy={{1615}} r={{12}} fill="#F0E442" />\n'
              '          <RaceTrack y={1555} x0={110} x1={970} max={270} color={C.A}')
s = s.replace('<RaceTrack y={1612} x0={110} x1={970} max={270} color={C.B}',
              '<RaceTrack y={1675} x0={110} x1={970} max={270} color={C.B}')
open(p, 'w').write(s)
print("patched")
