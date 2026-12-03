p = 'motion/src/lab/Chant.tsx'
s = open(p).read()
def rep(a, b):
    global s
    assert a in s, a[:60]
    s = s.replace(a, b)

rep('import { Grain, Vignette } from "./kit/world";',
    'import { Grain, Vignette } from "./kit/world";\nimport { Backdrop, Person, Look, Splash, Motif, lastHit, popAt, skyStops, Scene, Hit } from "./ChantR2";')
rep('type Card = { f: number; kind: "intro" | "lang" | "fast"; li: number; pop: boolean; showNative: number };',
    'type Card = { f: number; kind: "intro" | "lang" | "round"; li: number; pop: boolean; showNative: number; echo: number };')
rep('cards: Card[]; mouthA: number[];', 'cards: Card[]; scenes: Scene[]; hits: Hit[]; roundBeats: number[]; gestA: number[]; gestB: number[];\n  wordUpper: string; wordSize: number; mouthA: number[];')
rep('nativeSize: number; guideSize: number; nameSize: number };', 'nativeSize: number; guideSize: number; nameSize: number; rowNativeSize: number; rowNameSize: number; scene: string };')
# sky palette per scene
rep('''          <stop offset="0" stopColor="#1C3F8C" />
          <stop offset="0.45" stopColor="#3D7BD9" />
          <stop offset="0.8" stopColor="#F7B267" />
          <stop offset="1" stopColor="#FFD9A0" />''', '''          <stop offset="0" stopColor={st[0]} />
          <stop offset="0.45" stopColor={st[1]} />
          <stop offset="0.8" stopColor={st[2]} />
          <stop offset="1" stopColor={st[3]} />''')
rep('  const sunX = 540, sunY = horizon - 40;', '  const sunX = 540, sunY = horizon - 40;\n  const st = skyStops(f, p.scenes);')
# far hills -> per-language silhouette
rep('''      <path d={`M0 ${horizon - 30} Q 180 ${horizon - 170} 380 ${horizon - 50} T 760 ${horizon - 70} T 1080 ${horizon - 120} L1080 ${horizon + 80} L0 ${horizon + 80} Z`} fill="#7A9BC9" />''',
    '''      <Backdrop f={f} N={p.frames} scenes={p.scenes} hz={horizon} />''')
# picture: pop + splash on spoken words
rep('''  const sc = (pic.w / 200) * (1 + (fast ? 0.06 : 0.03) * k);''', '''  const h = lastHit(f, p.hits);
  const hk = h ? Math.exp(-h.age / 5) * (h.age < 2 ? h.age / 2 : 1) : 0;
  const sc = (pic.w / 200) * (1 + (fast ? 0.05 : 0.03) * k + 0.14 * hk);''')
rep('''        <PictureShapes shapes={p.picture.shapes} f={f} N={p.frames} />
      </g>''', '''        <PictureShapes shapes={p.picture.shapes} f={f} N={p.frames} />
      </g>
      {h ? <Splash cx={cx} cy={cy - 40} age={h.age} color={p.langs[h.li].color} seed={h.f} /> : null}''')
# remove old Person + looks
a = s.index('// ---------- characters'); b = s.index('// ---------- the word card')
s = s[:a] + '''// ---------- characters (original, flat-shaded; drawn in ChantR2.tsx) ----------
const LOOK_A: Look = { skin: "#F2C29B", skinD: "#D99F78", hair: "#3B2416", top: "#F0803C", topD: "#C9612A", legs: "#2D4A7A", shoe: "#F5F5F5" };
const LOOK_B: Look = { skin: "#8D5A3B", skinD: "#6E4129", hair: "#1A1210", top: "#14A3A3", topD: "#0E7C7C", legs: "#3A3350", shoe: "#FFCF3F", hat: "#FFCF3F" };

''' + s[b:]
# card: language card never empty, roundup stack
a = s.index('      ) : (\n        (() => {\n          const L = p.langs[cur.li];'); b = s.index('const Pips:')
s = s[:a] + '''      ) : cur.kind === "round" ? (
        <g>
          {p.langs.map((L, i) => {
            const rowH = 84, gap = 8, y = card.y + 24 + i * (rowH + gap);
            const on = f >= p.roundBeats[i];
            const rp = on ? popAt(f, p.roundBeats[i], 6, 2.4) : 1;
            const rx = card.x + 40, rw = card.w - 80;
            return (
              <g key={i} transform={`translate(${cx} ${y + rowH / 2}) scale(${on ? 0.9 + 0.1 * rp : 1}) translate(${-cx} ${-(y + rowH / 2)})`}>
                <rect x={rx} y={y} width={rw} height={rowH} rx={rowH / 2} fill={on ? L.color : "#EEF0F4"} stroke={on ? "none" : "#C9CED8"} strokeWidth={4} />
                <text x={rx + 40} y={y + rowH / 2 + L.rowNameSize * 0.36} fontFamily={SANS} fontWeight={800} fontSize={L.rowNameSize} fill={on ? INK : "#9AA3B2"}>{L.name.toUpperCase()}</text>
                {on ? <text x={rx + rw - 40} y={y + rowH / 2 + L.rowNativeSize * 0.36} fontFamily={L.font} fontWeight={800} fontSize={L.rowNativeSize} fill={INK} textAnchor="end">{L.native}</text>
                  : <text x={rx + rw - 40} y={y + rowH / 2 + 14} fontFamily={SANS} fontWeight={800} fontSize={40} fill="#B4BBC8" textAnchor="end">{L.guide}</text>}
              </g>
            );
          })}
        </g>
      ) : (
        (() => {
          const L = p.langs[cur.li];
          const show = f >= cur.showNative;
          const np = popAt(f, cur.showNative);
          const ep = cur.echo && f >= cur.echo ? Math.exp(-(f - cur.echo) / 5) : 0;
          const chipW = Math.min(480, L.nameSize * (L.name.length * 0.68) + 90);
          const nb = card.y + 322;
          return (
            <g>
              <rect x={cx - chipW / 2} y={card.y + 28} width={chipW} height={L.nameSize + 30} rx={(L.nameSize + 30) / 2} fill={L.color} />
              <text x={cx} y={card.y + 28 + L.nameSize + 2} fontFamily={SANS} fontWeight={800} fontSize={L.nameSize} fill={INK} textAnchor="middle">{L.name.toUpperCase()}</text>
              <text x={card.x + 48} y={card.y + 76} fontFamily={SANS} fontWeight={800} fontSize={p.wordSize} fill="#7A8496">{p.wordUpper}</text>
              <text x={card.x + card.w - 48} y={card.y + 76} fontFamily={SANS} fontWeight={800} fontSize={44} fill="#7A8496" textAnchor="end">{cur.li + 1}/{p.langs.length}</text>
              {show ? (
                <g transform={`translate(${cx} ${nb - 70}) scale(${np * (1 + 0.1 * ep)}) translate(${-cx} ${-(nb - 70)})`}>
                  <text x={cx} y={nb} fontFamily={L.font} fontWeight={800} fontSize={L.nativeSize} fill={INK} textAnchor="middle">{L.native}</text>
                </g>
              ) : (
                <Motif cx={cx} cy={card.y + 240} color={L.color} f={f} beatLen={p.beatLen} />
              )}
              <rect x={card.x + 80} y={card.y + 372} width={card.w - 160} height={L.guideSize + 36} rx={(L.guideSize + 36) / 2}
                fill={show ? rgba(L.color, 0.22 + 0.3 * ep) : "#EEF0F4"} />
              <text x={cx} y={card.y + 372 + L.guideSize + 6} fontFamily={SANS} fontWeight={800} fontSize={L.guideSize}
                fill={show ? mix(L.color, INK, 0.55) : "#A9B0BD"} textAnchor="middle">{L.guide}</text>
            </g>
          );
        })()
      )}
    </g>
  );
};

''' + s[b:]
rep('const reached = cur.kind === "fast" ||', 'const reached = cur.kind === "round" ||')
# main: poses
a = s.index('  const bobA = -14 * pulse(f, p);'); b = s.index('  const fast = f >= p.fastFrom && f < p.fastTo;')
s = s[:a] + '''  const mA = p.mouthA[f] ?? 0, mB = p.mouthB[f] ?? 0;
  const sA = p.speakA[f] ?? 0, sB = p.speakB[f] ?? 0;
  // claps on beats 1 and 3 of each bar (not during the closing roll), by whoever is not speaking
  let clapK = 0;
  p.beats.forEach((bt, i) => { if (i % 4 % 2 === 1 && i < 29) clapK = Math.max(clapK, Math.exp(-((f - bt) ** 2) / (2 * 2.2 * 2.2))); });
  const sway = 2.5 * Math.sin((2 * Math.PI * f * 16) / N);
  const pose = (m: number, s_: number, other: number, g: number, blink: boolean, side: number) => ({
    mouth: m, talk: s_, blink, beat: k, sway: side * sway, gest: g,
    clap: s_ > 0.4 ? 0 : clapK, nod: s_ > 0.4 ? 0 : other * Math.max(0, Math.sin((2 * Math.PI * f) / p.beatLen)),
    listen: s_ > 0.4 ? 0 : other });
  const poseA = pose(mA, sA, sB, p.gestA[f] ?? 0, (f + 7) % 83 < 4, 1);
  const poseB = pose(mB, sB, sA, p.gestB[f] ?? 0, (f + 41) % 97 < 4, -1);
''' + s[b:]
a = s.index('          <Person x={p.L.charA.x}'); b = s.index('        </g>\n        <Vignette')
s = s[:a] + '''          <Person x={p.L.charA.x} y={p.L.charA.y} s={p.L.charA.s} look={LOOK_A} face={1} isB={false} p={poseA} />
          <Person x={p.L.charB.x} y={p.L.charB.y} s={p.L.charB.s} look={LOOK_B} face={-1} isB p={poseB} />
''' + s[b:]
open(p, 'w').write(s)
print('ok')
