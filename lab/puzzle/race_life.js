// lab/puzzle/race_life.js: a life on three floors. One character at three ages, an AGE counter; each floor adds a small
// habit to a jar, and when the next stage starts the jar pours down the pipe into the floor below, so it keeps adding up.
// P.floors: [{from, to, per, bub, start, end}] (race.py), P.who, P.habit, P.unit, P.item, P.total
const F = P.floors, FT = [470, 790, 1110], FH = 320, JX = 650, JW = 250, POUR = .12, COLS = ['#f2c14e', '#9fd3c7', '#f4a9a8'];
const stage = u => Math.min(2, Math.floor(u * 3));
function countAt(u, f) {
  if (u >= 1) return f === 2 ? P.total : 0;
  const s = stage(u), v = u * 3 - s;
  if (f > s) return 0;
  if (f < s) return s === f + 1 && v < POUR ? Math.round(F[f].end * (1 - v / POUR)) : 0;
  if (f > 0 && v < POUR) return Math.round(F[f].start * v / POUR);
  const k = f > 0 ? (v - POUR) / (1 - POUR) : v;
  return Math.round(F[f].start + (F[f].end - F[f].start) * k);
}
function ageAt(u) { if (u >= 1) return F[2].to; const s = stage(u), v = u * 3 - s, k = s > 0 ? clamp((v - POUR) / (1 - POUR)) : v;
  return Math.min(F[s].to, F[s].from + Math.floor((F[s].to - F[s].from + 1) * k)); }
const BT = F.map((f, i) => [tOf((i + .42) / 3), f.bub]);
const TP = [1, 2].map(i => tOf(i / 3));
window.DUR = P.TE;
window.ANSWER = { total: countAt(1, 2) };
window.KEY = [[.5, 'first second'], ...BT.map(([t0, s], i) => [t0 + .6, `floor ${i + 1}: ${s}`]), ...TP.map((t0, i) => [t0 + .25, `pour ${i + 1} -> ${i + 2}`]),
  [P.T1 - .3, 'final jar'], [P.T1 + .7, 'twist'], [P.TF + 1.2, 'end card']];
window.CUES = [{ t: .05, kind: 'chime' }, ...BT.map(([t0], i) => ({ t: t0, kind: 'blip', pitch: 760 + i * 120 })),
  ...TP.flatMap(t0 => [{ t: t0, kind: 'sweep', dur: .5, up: false }, ...[0, 1, 2, 3, 4].map(k => ({ t: t0 + .08 + k * .1, kind: 'blip', pitch: 900 - k * 70, level: -26 }))]),
  ...Array.from({ length: 24 }, (_, k) => ({ t: tOf((k + .5) / 24), kind: 'tick', level: -31 })),
  { t: P.T1 + .15, kind: 'hit', level: -12 }, { t: P.T1 + .2, kind: 'chime' }, { t: P.TF - .15, kind: 'whoosh', seed: 4, dur: .4 }, { t: P.TF + .55, kind: 'chime', level: -16 }];
const look = i => i === 2 ? P.who + '_old' : P.who;
function jar(i, n, t) {
  const y = FT[i] + 42, h = 244, fill = P.total ? Math.sqrt(n / P.total) : 0, ih = (h - 30) * fill;
  box(JX, y, JW, h, 34, 'rgba(255,255,255,.35)', INK, 9);
  if (ih > 2) { g.save(); g.beginPath(); g.roundRect(JX + 8, y + 8, JW - 16, h - 16, 28); g.clip(); g.fillStyle = mix(COLS[i], '#ffd23f', .5); g.fillRect(JX, y + h - 12 - ih, JW, ih + 12);
    const nI = Math.min(9, Math.ceil(fill * 9)); for (let k = 0; k < nI; k++) at(JX + 40 + (k % 3) * 85, y + h - 40 - Math.floor(k / 3) * 70, () => ITEMS[P.item](), .45, rnd(k + i) - .5); g.restore(); }
  box(JX - 10, y - 18, JW + 20, 30, 12, '#8a5a2b', INK, 7);
  text(n.toLocaleString('en-US'), JX + JW / 2, y + 96, 84, '#fff', { max: JW - 30 }); text(P.unit, JX + JW / 2, y + 166, 40, '#ffd23f', { max: JW - 30 });
}
function pipe(i, t) {
  const x = JX + JW / 2 + 80, y0 = FT[i] + 42 + 244 - 30, y1 = FT[i + 1] + 30;
  box(x - 22, y0, 44, y1 - y0, 12, '#9aa3b5', INK, 7);
  const t0 = TP[i]; if (t >= t0 && t < t0 + RUN / 3 * POUR + .3) for (let k = 0; k < 4; k++) { const q = ((t - t0) * 2.2 + k / 4) % 1; at(x, lerp(y0, y1, q), () => ITEMS[P.item](), .32, q * 6); }
}
function floor(i, t, u) {
  const y = FT[i], s = u >= 1 ? 2 : stage(u), live = i === s;
  box(40, y, 1000, FH - 8, 0, COLS[i], INK, 8);
  g.globalAlpha = .18; for (let k = 0; k < 5; k++) box(80 + k * 200, y + 30, 120, 90, 10, '#fff', null, 0); g.globalAlpha = 1;   // windows
  box(40, y + FH - 26, 1000, 26, 0, '#8a5a2b', INK, 7);
  const sc = i === 0 ? .27 : .3, hop = live && u < 1 ? Math.abs(Math.sin(t * 6)) * 6 : 0;
  at(230, y + 156 - hop, () => bust(look(i), { blink: 0, mouth: talkingAt(t, [BT[i]]), smile: .16, ly: 2, lx: 6 }), sc);
  pill(`AGE ${F[i].from}-${F[i].to}`, 230, y + 36, 38);
  text(`+${F[i].per} A YEAR`, 470, y + 236, 44, '#fff', { max: 250 });
  text(P.habit, 470, y + 176, 46, INK, { line: 0, max: 250 });
  jar(i, countAt(u, i), t);
  if (i > s) { g.globalAlpha = .72; box(40, y, 1000, FH - 8, 0, '#151226', null, 0); g.globalAlpha = 1; text('?', 540, y + FH / 2, 150, '#ffd23f'); }
  if (live && u < 1) box(40, y, 1000, FH - 8, 0, null, '#ffd23f', 12);
}
function draw(t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
  if (t >= P.TF) return raceEnd(t, P.who + '_old', `${P.habit} ${P.total.toLocaleString('en-US')} ${P.unit}`);
  bg(t, P.bg[0], P.bg[1]);
  const u = U(t);
  poly([[20, 474], [540, 374], [1060, 474]], '#c0503f', INK, 9);
  for (let i = 0; i < 3; i++) floor(i, t, u);
  for (let i = 0; i < 2; i++) pipe(i, t);
  if (t > P.T1 + .2) { box(JX - 14, FT[2] + 28, JW + 28, 272, 40, null, '#ffd23f', 12); confetti(t, P.T1 + .2, JX + JW / 2, FT[2] + 120, 30); }
  BT.forEach(([t0, s], i) => bubble(t, t0, s, 230, FT[i] + 150, 1, 2.6, -46, 70));
  raceHeader(t); counterBox('AGE', ageAt(u));
  crowd(t, 1640, t > P.T1 ? 1 : 0);
}
