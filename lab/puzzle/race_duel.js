// lab/puzzle/race_duel.js: A vs B: two hills side by side, the same goal at the top of both. Each climber moves the way
// its style says (race.py curve); the first to the top plants the flag and gets the trophy.
// P.lanes: two lanes {who, label, style, pts, ev, bub}, P.winner, P.goal
const BASE = 1395, PEAK = 700, CX = [275, 805];
const L = P.lanes.map((ln, i) => ({ ...ln, i, bt: ln.bub.map(([u, s]) => [tOf(u), s]),
  path: (() => { const x = CX[i], pts = [[x - 170, BASE - 30]]; for (let k = 1; k <= 6; k++) pts.push([x + (k % 2 ? 150 : -150) * (1 - k / 7), lerp(BASE - 30, PEAK + 40, k / 6)]); pts.push([x, PEAK + 10]); return pts; })() }));
for (const ln of L) { ln.len = [0]; for (let k = 1; k < ln.path.length; k++) ln.len.push(ln.len[k - 1] + Math.hypot(ln.path[k][0] - ln.path[k - 1][0], ln.path[k][1] - ln.path[k - 1][1])); }
function along(ln, p) { const d = clamp(p) * ln.len[ln.len.length - 1]; for (let k = 1; k < ln.path.length; k++) if (d <= ln.len[k]) { const f = (d - ln.len[k - 1]) / (ln.len[k] - ln.len[k - 1]); return [lerp(ln.path[k - 1][0], ln.path[k][0], f), lerp(ln.path[k - 1][1], ln.path[k][1], f)]; } return ln.path[ln.path.length - 1]; }
const firstOut = (() => { for (let u = 0; u <= 1; u += .001) { const w = L.find(ln => atU(ln.pts, u) >= .999); if (w) return { who: w.who, u }; } return { who: null, u: 1 }; })();
const TW = tOf(firstOut.u);
window.DUR = P.TE;
window.ANSWER = { winner: firstOut.who, order: [...L].sort((a, b) => (b.i === P.winner) - (a.i === P.winner) || atU(b.pts, 1) - atU(a.pts, 1)).map(l => l.who) };
window.KEY = [[.5, 'first second'], ...L.flatMap(ln => ln.bt.map(([t0, s]) => [t0 + .6, `${ln.label}: ${s}`])),
  ...L.flatMap(ln => ln.ev.map(([u, k]) => [tOf(u) + .3, `${ln.label} ${k}`])), [TW + .5, 'winner at the top'], [P.T1 + .7, 'twist'], [P.TF + 1.2, 'end card']];
window.CUES = [{ t: .05, kind: 'chime' }, ...clockTicks(P.c0, P.c1),
  ...L.flatMap(ln => ln.bt.map(([t0]) => ({ t: t0, kind: 'blip', pitch: 760 + ln.i * 160 }))),
  ...L.flatMap(ln => ln.ev.map(([u, k]) => k === 'back' ? { t: tOf(u), kind: 'whoosh', seed: ln.i, dur: .45 } : k === 'stuck' ? { t: tOf(u), kind: 'hit', level: -18 }
    : k === 'key' ? { t: tOf(u) + .45, kind: 'blip', pitch: 1200 } : k === 'wake' ? { t: tOf(u) + .5, kind: 'sweep', dur: .5 } : { t: tOf(u), kind: 'sweep', dur: .45 })),
  { t: TW, kind: 'hit', level: -12 }, { t: TW + .05, kind: 'chime' }, { t: P.T1 + .15, kind: 'hit', level: -13 },
  { t: P.TF - .15, kind: 'whoosh', seed: 4, dur: .4 }, { t: P.TF + .55, kind: 'chime', level: -16 }];
function hill(ln, t) {
  const x = CX[ln.i], col = ln.i ? '#3fa66a' : '#4f8fd0';
  poly([[x - 262, BASE + 20], [x - 40, PEAK - 10], [x + 40, PEAK - 10], [x + 262, BASE + 20]], col, INK, 9);
  g.save(); g.beginPath(); g.moveTo(x - 262, BASE + 20); g.lineTo(x - 40, PEAK - 10); g.lineTo(x + 40, PEAK - 10); g.lineTo(x + 262, BASE + 20); g.closePath(); g.clip();
  g.globalAlpha = .18; for (let k = 0; k < 7; k++) ell(x - 200 + rnd(k + ln.i * 9) * 400, PEAK + 120 + rnd(k * 3 + ln.i) * 700, 50, 26, '#fff', null); g.globalAlpha = 1; g.restore();
  g.setLineDash([2, 34]); poly(ln.path, null, 'rgba(255,255,255,.75)', 14, false); g.setLineDash([]);
}
// the flag at the top, beside the climber's spot so nobody hides it: grey until the winner plants it
function flag(ln, t) {
  const x = CX[ln.i] + 105, planted = ln.i === P.winner && t >= TW; poly([[x, PEAK - 10], [x, PEAK - 190]], null, INK, 10, false);
  poly([[x, PEAK - 190], [x + (planted ? 110 : 80), PEAK - 160], [x, PEAK - 130]], planted ? '#ffd23f' : '#9aa3b5', INK, 7);
}
function climber(ln, t) {
  const u = U(t), p = atU(ln.pts, u), pv = atU(ln.pts, U(t - .12)), moving = Math.abs(p - pv) > .002, [x, y] = along(ln, p);
  const won = ln.i === P.winner && t >= TW, hop = won ? Math.abs(Math.sin((t - TW) * 8)) * 30 : moving ? Math.abs(Math.sin(t * 13)) * 12 : 0;
  const ev = k => ln.ev.find(e => e[1] === k), asleep = ln.style === 'sleep' && !(ev('wake') && u >= ev('wake')[0]);
  const stuck = ev('stuck') && u >= ev('stuck')[0], slid = ln.ev.some(([eu, k]) => k === 'back' && u >= eu && u < eu + .04);
  if (slid) { g.globalAlpha = .55; for (let k = 0; k < 3; k++) poly([[x - 40 + k * 40, y - 190], [x - 40 + k * 40, y - 120]], null, '#fff', 8, false); g.globalAlpha = 1; }
  at(x, y - 160 - hop, () => bust(ln.who, { blink: asleep ? 1 : 0, mouth: won ? .6 : talkingAt(t, ln.bt), smile: stuck ? -.12 : .14, ly: asleep ? 4 : -4 }), .36, slid ? .14 : 0);
  if (asleep) zzz(t, x + 40, y - 190);
  if (stuck && u < .97) sweat(t, x + 52, y - 180);
  const kev = ev('key');
  if (kev) { const tk = tOf(kev[0]); if (t >= tk && t < tk + 1.1) { const k = seg(t, tk, tk + .45); keyIcon(x + 10, lerp(y - 420, y - 200, out(k)), .9, (1 - k) * 3); if (t > tk + .45) pop(t, tk + .45, () => text('!', 0, 0, 90, '#ffd23f'), x + 70, y - 230); } }
  if (won) { trophy(x + (ln.i ? -170 : 170), y - 120, .7 * back(seg(t, TW, TW + .3))); confetti(t, TW, x, y - 200, 28); }
  return [x, y - 160 - hop];
}
function draw(t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
  if (t >= P.TF) return raceEnd(t, L[P.winner].who, L[P.winner].label + ' WINS!');
  bg(t, P.bg[0], P.bg[1]);
  ell(540, 1520, 700, 160, '#2f6a45', INK, 9);
  pill(P.goal, 540, 440, 62, '#fff', 'rgba(232,68,90,.95)');
  for (const ln of L) hill(ln, t);
  const heads = L.map(ln => climber(ln, t));
  for (const ln of L) flag(ln, t);
  for (const ln of L) pill(ln.label, CX[ln.i], 1462, 50);
  at(540, 1462, () => { ell(0, 0, 64, 64, '#e8445a', INK, 9); text('VS', 0, 4, 62, '#fff', { line: 10 }); }, 1 + .05 * Math.sin(t * 4));
  if (t > P.T1 + .5) L.forEach(ln => { const r = P.order.indexOf(ln.i); if (r > 0) pop(t, P.T1 + .5, () => medal(0, 0, r), heads[ln.i][0] + (ln.i ? -130 : 130), heads[ln.i][1] + 40); });
  L.forEach((ln, i) => { for (const [t0, s] of ln.bt) bubble(t, t0, s, heads[i][0], heads[i][1] - 30, i ? -1 : 1, 2.5, -70, 10); });
  raceHeader(t); counterBox(P.counter, counterAt(t));
  crowd(t, 1770, t > TW ? 1 : 0);
}
