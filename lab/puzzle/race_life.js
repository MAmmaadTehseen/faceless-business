// lab/puzzle/race_life.js: a life on three floors. One character at three ages, an AGE counter and a TOTAL counter; each
// floor's jar gets `per` a year while that floor is lived (jar = per x years so far), and the TOTAL adds all three jars.
// P.floors: [{from, to, per, bub, start, end}] (race.py), P.who, P.habit, P.unit, P.item, P.total
const F = P.floors, FT = [470, 790, 1110], FH = 320, JX = 650, JW = 250, COLS = ['#f2c14e', '#9fd3c7', '#f4a9a8'];
const YRS = F.map(f => f.to - f.from + 1), OWN = F.map((f, i) => f.per * YRS[i]), MAXOWN = Math.max(...OWN);
const stage = u => Math.min(2, Math.floor(u * 3));
// age on floor s at progress u: from .. to, one step per year; the jar always shows per x (age - from + 1)
function ageAt(u) { if (u >= 1) return F[2].to; const s = stage(u), k = u * 3 - s; return F[s].from + Math.min(YRS[s] - 1, Math.floor(k * YRS[s])); }
function countAt(u, f) { if (u >= 1) return OWN[f]; const s = stage(u); if (f < s) return OWN[f]; if (f > s) return 0; return F[f].per * (ageAt(u) - F[f].from + 1); }
const totalAt = u => [0, 1, 2].reduce((a, f) => a + countAt(u, f), 0);
const BT = F.map((f, i) => [tOf((i + .42) / 3), f.bub]);
const TP = [1, 2].map(i => tOf(i / 3));
window.DUR = P.TE;
window.ANSWER = { total: totalAt(1) };
window.KEY = [[.5, 'first second'], ...BT.map(([t0, s], i) => [t0 + .6, `floor ${i + 1}: ${s}`]), ...TP.map((t0, i) => [t0 + .25, `floor ${i + 2} starts`]),
  [P.T1 - .3, 'final jar'], [P.T1 + .7, 'twist'], [P.TF + 1.2, 'end card']];
window.CUES = [{ t: .05, kind: 'chime' }, ...BT.map(([t0], i) => ({ t: t0, kind: 'blip', pitch: 760 + i * 120 })),
  ...TP.flatMap(t0 => [{ t: t0, kind: 'sweep', dur: .5, up: false }, ...[0, 1, 2, 3, 4].map(k => ({ t: t0 + .08 + k * .1, kind: 'blip', pitch: 900 - k * 70, level: -26 }))]),
  ...Array.from({ length: 24 }, (_, k) => ({ t: tOf((k + .5) / 24), kind: 'tick', level: -31 })),
  { t: P.T1 + .15, kind: 'hit', level: -12 }, { t: P.T1 + .2, kind: 'chime' }, { t: P.TF - .15, kind: 'whoosh', seed: 4, dur: .4 }, { t: P.TF + .55, kind: 'chime', level: -16 }];
const look = i => i === 2 ? P.who + '_old' : P.who;
function jar(i, n, t) {
  const y = FT[i] + 42, h = 244, fill = MAXOWN ? Math.sqrt(n / MAXOWN) : 0, ih = (h - 30) * fill;
  box(JX, y, JW, h, 34, 'rgba(255,255,255,.35)', INK, 9);
  if (ih > 2) { g.save(); g.beginPath(); g.roundRect(JX + 8, y + 8, JW - 16, h - 16, 28); g.clip(); g.fillStyle = mix(COLS[i], '#ffd23f', .5); g.fillRect(JX, y + h - 12 - ih, JW, ih + 12);
    const nI = Math.min(9, Math.ceil(fill * 9)); for (let k = 0; k < nI; k++) at(JX + 40 + (k % 3) * 85, y + h - 40 - Math.floor(k / 3) * 70, () => ITEMS[P.item](), .45, rnd(k + i) - .5); g.restore(); }
  box(JX - 10, y - 18, JW + 20, 30, 12, '#8a5a2b', INK, 7);
  text(n.toLocaleString('en-US'), JX + JW / 2, y + 96, 84, '#fff', { max: JW - 30 }); text(P.unit, JX + JW / 2, y + 166, 40, '#ffd23f', { max: JW - 30 });
}
function floor(i, t, u) {
  const y = FT[i], s = u >= 1 ? 2 : stage(u), live = i === s, reached = i <= s;
  box(40, y, 1000, FH - 8, 0, COLS[i], INK, 8);
  g.globalAlpha = .18; for (let k = 0; k < 5; k++) box(80 + k * 200, y + 30, 120, 90, 10, '#fff', null, 0); g.globalAlpha = 1;   // windows
  box(40, y + FH - 26, 1000, 26, 0, '#8a5a2b', INK, 7);
  if (!reached) { g.globalAlpha = .8; box(40, y, 1000, FH - 8, 0, '#151226', null, 0); g.globalAlpha = 1;
    pill(`AGE ${F[i].from}-${F[i].to}`, 540, y + 70, 46); text('?', 540, y + 190, 150, '#ffd23f'); return; }
  const hop = live && u < 1 ? Math.abs(Math.sin(t * 6)) * 6 : 0;
  at(220, y + 180 - hop, () => bust(look(i), { blink: 0, mouth: talkingAt(t, [BT[i]]), smile: .3, ly: 2, lx: 6 }), .36);
  pill(`AGE ${F[i].from}-${F[i].to}`, 220, y + 40, 44);
  text(P.habit, 480, y + 150, 50, INK, { line: 0, max: 270 });
  text(`+${F[i].per} A YEAR`, 480, y + 222, 48, '#fff', { max: 270 });
  jar(i, countAt(u, i), t);
  if (live && u < 1) box(40, y, 1000, FH - 8, 0, null, '#ffd23f', 12);
}
function draw(t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
  if (t >= P.TF) return raceEnd(t, P.who + '_old', `${P.habit} ${P.total.toLocaleString('en-US')} ${P.unit}`);
  bg(t, P.bg[0], P.bg[1]);
  const u = U(t);
  poly([[20, 474], [540, 374], [1060, 474]], '#c0503f', INK, 9);
  for (let i = 0; i < 3; i++) floor(i, t, u);
  if (t > P.T1 + .2) { box(560, 228, 460, 136, 40, null, '#ffd23f', 12); confetti(t, P.T1 + .2, 790, 296, 30); }
  BT.forEach(([t0, s], i) => bubble(t, t0, s, 220, FT[i] + 110, 1, 2.6, -40, 70));
  raceHeader(t); counterBox('AGE', ageAt(u), 290); counterBox('TOTAL', totalAt(u).toLocaleString('en-US'), 790);
  crowd(t, 1720, t > P.T1 ? 1 : 0);
}
