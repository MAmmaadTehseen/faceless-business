"""Self-critique round 1 fixes (caption highlight, staged verdict, seam order, top atmosphere, glow)."""
import re

def sub(path, old, new, count=1):
    s = open(path).read()
    assert old in s, (path, old[:60])
    s = s.replace(old, new, count)
    open(path, 'w').write(s)

T = 'motion/src/lab/kit/text.tsx'
# caption: the spoken word turns dark only once the yellow box is (mostly) under it
sub(T, '''  const bw = ws[prevK] + (ws[k] - ws[prevK]) * m;''', '''  const bw = ws[prevK] + (ws[k] - ws[prevK]) * m;
  const dark = m >= 0.5 ? k : prevK;''')
sub(T, '''fill={i === k ? C.bg : C.text}
          stroke={i === k ? undefined : C.ink} strokeWidth={i === k ? undefined : 10}''',
    '''fill={i === dark ? C.bg : C.text}
          stroke={i === dark ? undefined : C.ink} strokeWidth={i === dark ? undefined : 10}''')

W = 'motion/src/lab/kit/world.tsx'
sub(W, '''    {[[2.6, 0.04], [1.9, 0.07], [1.4, 0.12], [1, 0.2]].map(([m, a], i) => (''',
    '''    {[[2.8, 0.025], [2.4, 0.03], [2.0, 0.04], [1.7, 0.05], [1.4, 0.07], [1.2, 0.09], [1, 0.12]].map(([m, a], i) => (''')

S = 'motion/src/lab/kit/space.tsx'
sub(S, '''        <stop offset="0" stopColor={SPACE.skyTop} />''', '''        <stop offset="0" stopColor="#0C1433" />''')

P = 'motion/src/lab/Planet.tsx'
# seam: card leaves in 10 frames, chips return only after it has gone
sub(P, '''  const cardOut = clamp01((frame - ev.seam) / 14);''', '''  const cardOut = clamp01((frame - ev.seam) / 10);
  const chipsBack = frame >= ev.seam ? clamp01((frame - ev.seam - 10) / 8) : 1;''')
sub(P, '''  const dimA = 0.35 * card;''', '''  const dimA = 0.35 * card;
  const ui = card > 0 ? 0 : chipsBack;   // stage text is hidden while the card is up
  const reveal = (at: number) => moveEase(prog(frame, at, 8));''')
sub(P, '<g opacity={1 - card}>', '<g opacity={ui}>', 2)
sub(P, '<TopDim to={600} max={0.55} />', '''<TopDim to={600} max={0.3} />
        <Glow x={180} y={110} r={240} color="#4B3FA8" k={0.55} />
        <Glow x={900} y={60} r={200} color="#1F5FA8" k={0.5} />''')
# tracks stay lit (drawn after the dim) during the verdict: the race result stays visible
s = open(P).read()
a = s.index('        {/* foreground: running-average race tracks')
b = s.index('        {dimA > 0 ?')
tracks = s[a:b]
s = s[:a] + s[b:]
dim_line = s[s.index('        {dimA > 0 ?'):]
dim_line = dim_line[:dim_line.index('\n') + 1]
s = s.replace(dim_line, dim_line + tracks.replace('<g opacity={1 - 0.5 * card}>', '<g>'))
open(P, 'w').write(s)
# staged verdict card: each line arrives with the voice
for old, at in [
    ('<Num x={vc.x + 40} y={vc.y + 318}', 'ev.card + 6'),
    ('<T x={vc.x + 52 + numW(String(p.final.M), 150)}', 'ev.card + 6'),
    ('<T x={vc.x + 44} y={vc.y + 392}', 'ev.num'),
    ('<Num x={vc.x + 54 + textW("Venus:", 48)}', 'ev.num'),
    ('<T x={vc.x + 44} y={vc.y + 486}', 'ev.loop - 20'),
    ('<T x={vc.x + 54 + textW("Closest pass:", 40)}', 'ev.loop - 20'),
    ('<Num x={vc.x + 66 + textW("Closest pass: Venus", 40)}', 'ev.loop - 20'),
    ('<T x={vc.x + 44} y={vc.y + 556}', 'ev.loop + 4'),
    ('<T x={vc.x + 44} y={vc.y + 602}', 'ev.loop + 4'),
]:
    s = open(P).read()
    i = s.index(old)
    j = s.index('\n', i)
    line = s[i:j]
    s = s[:i] + f'<g opacity={{reveal({at})}} transform={{`translate(0 ${{18 * (1 - reveal({at}))}})`}}>' + line + '</g>' + s[j:]
    open(P, 'w').write(s)
sub(P, '<g opacity={clamp01((frame - ev.card - 8) / 6)}>', '<g opacity={reveal(ev.v170 + 4)}>')
print('ok')
