"""Round 1b: caption box snaps with a pop; chips reset while hidden at the seam."""
def sub(path, old, new):
    s = open(path).read()
    assert old in s, (path, old[:70])
    open(path, 'w').write(s.replace(old, new, 1))

T = 'motion/src/lab/kit/text.tsx'
sub(T, '''  const m = k === 0 ? 1 : moveEase(prog(frame, startF - 2, 8));''',
    '''  const m = 1;  // snap: a sliding box left long words half-covered (dark text on dark)''')
sub(T, '''      <rect x={bx - 14} y={y - size * 0.78} width={bw + 28} height={size * 1.1} rx={12} fill={C.hi} />''',
    '''      <g transform={`translate(${bx + bw / 2} ${y - size * 0.23}) scale(${1 + 0.06 * Math.sin(Math.PI * prog(frame, startF - 1, 5))}) translate(${-(bx + bw / 2)} ${-(y - size * 0.23)})`}>
        <rect x={bx - 14} y={y - size * 0.78} width={bw + 28} height={size * 1.1} rx={12} fill={C.hi} />
      </g>''')
P = 'motion/src/lab/Planet.tsx'
sub(P, '''  const swap = moveEase(prog(frame, ev.cross + 3, 12)) * (1 - seamT);''',
    '''  const swap = frame >= ev.seam ? 0 : moveEase(prog(frame, ev.cross + 3, 12));  // reset while hidden''')
sub(P, '''  const avgOn = thumb || (frame >= ev.avg && frame < ev.seam + 12);''',
    '''  const avgOn = thumb || (frame >= ev.avg && frame < ev.seam);''')
print('ok')
