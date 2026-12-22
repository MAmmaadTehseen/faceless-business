// lab/puzzle/race_stack.js: 1 VS 4: one big glass tube against four small ones. Items drop in as the counter runs; the
// big tube climbs fast, then cracks and spills, and the four small ones together end far ahead.
// P.model: {break, peak, after, rates[4]}; P.left {who, label, bub}; P.right {who, labels[4], bub}; P.item, P.unit
const M = P.model, TB = 560, TH = 760, LT = [130, 410], RX = [612, 730, 848, 966], RW = 96, IT = 62;
const leftAt = u => u < M.break ? Math.round(M.peak * u / M.break) : u < M.break + .05 ? 0 : Math.round(M.after * clamp((u - M.break - .05) / (1 - M.break - .05)));
const rightAt = (u, k) => Math.round(M.rates[k] * u);
const TBK = tOf(M.break);
const LB = P.left.bub.map(([u, s]) => [tOf(u), s]), RB = P.right.bub.map(([u, s]) => [tOf(u), s]);
window.DUR = P.TE;
window.ANSWER = { left: leftAt(1), right: M.rates.reduce((a, k, i) => a + rightAt(1, i), 0), peak: M.peak };
window.KEY = [[.5, 'first second'], [tOf(M.break * .9), 'big tube high'], [TBK + .35, 'big tube breaks'], [TBK + 1.2, 'after the break'],
  ...LB.map(([t0, s]) => [t0 + .6, `left: ${s}`]), ...RB.map(([t0, s]) => [t0 + .6, `right: ${s}`]), [P.T1 - .3, 'final totals'], [P.T1 + .7, 'twist'], [P.TF + 1.2, 'end card']];
window.CUES = [{ t: .05, kind: 'chime' }, ...clockTicks(P.c0, P.c1, Math.max(1, Math.round((P.c1 - P.c0) / 40))),
  ...[...LB, ...RB].map(([t0], i) => ({ t: t0, kind: 'blip', pitch: 760 + i * 80 })),
  ...Array.from({ length: M.peak }, (_, k) => ({ t: tOf((k + 1) / M.peak * M.break), kind: 'blip', pitch: 500 + k * 14, level: -27 })),
  { t: TBK, kind: 'hit', level: -10 }, { t: TBK + .05, kind: 'rewind', dur: .7 }, { t: P.T1 + .15, kind: 'hit', level: -13 }, { t: P.T1 + .2, kind: 'chime' },
  { t: P.TF - .15, kind: 'whoosh', seed: 4, dur: .4 }, { t: P.TF + .55, kind: 'chime', level: -16 }];
function tube(x0, w, n, t, cracked) {
  box(x0, TB, w, TH, 26, 'rgba(255,255,255,.14)', INK, 9);
  const per = Math.max(1, Math.floor(w / (IT + 22))), s = w > 150 ? .62 : .55, cw = w / per;
  for (let k = 0; k < n; k++) { const c = k % per, r = Math.floor(k / per); at(x0 + cw * (c + .5), TB + TH - 44 - r * IT, () => ITEMS[P.item](), s, (rnd(k + x0) - .5) * .5); }
  g.globalAlpha = .35; box(x0 + 12, TB + 20, 16, TH - 60, 8, '#fff', null, 0); g.globalAlpha = 1;
  if (cracked) poly([[x0 + w * .3, TB + TH * .35], [x0 + w * .55, TB + TH * .45], [x0 + w * .4, TB + TH * .55], [x0 + w * .7, TB + TH * .68], [x0 + w * .5, TB + TH * .8]], null, INK, 7, false);
}
function falling(t, x0, w, n, t0, per = 4) { if (t < t0 || t > t0 + 1.6) return; const k = t - t0;
  for (let i = 0; i < n; i++) { const c = i % per, r = Math.floor(i / per); at(x0 + w * (c + .5) / per + (rnd(i) - .5) * 300 * k, TB + TH - 44 - r * IT + 900 * k * k * (1 + rnd(i * 3)), () => ITEMS[P.item](), .62, k * (rnd(i) - .5) * 9); } }
function draw(t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
  if (t >= P.TF) return raceEnd(t, P.right.who, `${window.ANSWER.right} VS ${window.ANSWER.left} ${P.unit}`);
  bg(t, P.bg[0], P.bg[1]);
  const u = U(t), nl = leftAt(u), nr = M.rates.map((_, k) => rightAt(u, k)), sr = nr.reduce((a, b) => a + b, 0), shake = t > TBK - .15 && t < TBK + .3 ? Math.sin(t * 90) * 10 : 0;
  box(40, 400, 470, 122, 30, 'rgba(0,0,0,.35)', INK, 7); box(570, 400, 470, 122, 30, 'rgba(0,0,0,.35)', INK, 7);
  at(112, 461, () => head(P.left.who, { mouth: talkingAt(t, LB), smile: t > TBK ? -.12 : .16, ly: t > TBK && t < TBK + 3 ? 6 : 0 }), .34);
  at(642, 461, () => head(P.right.who, { mouth: t > P.T1 ? .6 : talkingAt(t, RB), smile: .16 }), .34);
  text(String(nl), 300, 452, 104, t > TBK && t < TBK + 2 ? '#ff6b6b' : '#fff', { max: 180 }); text(P.unit, 440, 470, 40, '#ffd23f', { max: 120 });
  text(String(sr), 830, 452, 104, t > P.T1 ? '#ffd23f' : '#fff', { max: 180 }); text(P.unit, 970, 470, 40, '#ffd23f', { max: 120 });
  at(shake, 0, () => tube(LT[0], LT[1] - LT[0], nl, t, t >= TBK));
  falling(t, LT[0], LT[1] - LT[0], M.peak, TBK, 3);
  RX.forEach((x, k) => tube(x - RW / 2, RW, nr[k], t, false));
  if (t >= TBK && t < TBK + 2.6) pop(t, TBK, () => { box(-210, -54, 420, 108, 30, '#e8445a', INK, 8); text(P.breaktext, 0, 4, 64, '#fff', { max: 390 }); }, 270, 960);
  pill(P.left.label, 270, 1376, 46);
  RX.forEach((x, k) => text(P.right.labels[k], x, 1376, 42, '#fff', { max: 112, line: 8 }));
  text('1', 270, 1462, 70, '#ffd23f'); text('4', 790, 1462, 70, '#ffd23f');
  at(540, 1000, () => { ell(0, 0, 60, 60, '#e8445a', INK, 8); text('VS', 0, 4, 56, '#fff', { line: 9 }); });
  if (t > P.T1 + .2) { pop(t, P.T1 + .2, () => text('WINNER!', 0, 0, 64, '#ffd23f'), 790, 600); confetti(t, P.T1 + .2, 790, 800, 30); }
  for (const [t0, s] of LB) bubble(t, t0, s, 112, 470, 1, 2.5, 110, 40);
  for (const [t0, s] of RB) bubble(t, t0, s, 642, 470, 1, 2.5, 110, 40);
  raceHeader(t); counterBox(P.counter, counterAt(t));
  crowd(t, 1740, t > P.T1 ? 1 : 0);
}
