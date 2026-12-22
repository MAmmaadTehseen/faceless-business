// lab/puzzle/race_out.js: "WHO GETS OUT FIRST?": four rooms, one cast member each with a trait label, a door at the end.
// Each moves the way its style says (race.py curve); the winner reaches the door, the door opens, the trophy pops.
// P.lanes: [{who, label, style, pts: [[u, p]], ev: [[u, kind]], bub: [[u, text]]}], P.winner, P.order
const TOP = 392, RH = 290, X0 = 150, XD = 936, WALLS = ['#6a5acd', '#2f8f83', '#c0653f', '#4a78c8'];
const L = P.lanes.map((ln, i) => ({ ...ln, i, y0: TOP + i * RH, bt: ln.bub.map(([u, s]) => [tOf(u), s]) }));
const firstOut = (() => { for (let u = 0; u <= 1; u += .001) { const w = L.find(ln => atU(ln.pts, u) >= .999); if (w) return { who: w.who, u }; } return { who: null, u: 1 }; })();
const TW = tOf(firstOut.u);
window.DUR = P.TE;
window.ANSWER = { winner: firstOut.who, order: [...L].sort((a, b) => (b.i === P.winner) - (a.i === P.winner) || atU(b.pts, 1) - atU(a.pts, 1)).map(l => l.who) };
window.KEY = [[.5, 'first second'], ...L.flatMap(ln => ln.bt.map(([t0, s]) => [t0 + .6, `${ln.label}: ${s}`])),
  ...L.flatMap(ln => ln.ev.map(([u, k]) => [tOf(u) + .3, `${ln.label} ${k}`])), [TW + .4, 'winner at the door'], [P.T1 + .7, 'places + twist'], [P.TF + 1.2, 'end card']];
window.CUES = [{ t: .05, kind: 'chime' }, ...clockTicks(P.c0, P.c1),
  ...L.flatMap(ln => ln.bt.map(([t0]) => ({ t: t0, kind: 'blip', pitch: 760 + ln.i * 90 }))),
  ...L.flatMap(ln => ln.ev.map(([u, k]) => k === 'back' ? { t: tOf(u), kind: 'whoosh', seed: ln.i, dur: .35 } : k === 'stuck' ? { t: tOf(u), kind: 'hit', level: -18 }
    : k === 'key' ? { t: tOf(u) + .45, kind: 'blip', pitch: 1200 } : k === 'wake' ? { t: tOf(u) + .5, kind: 'sweep', dur: .5 } : { t: tOf(u), kind: 'sweep', dur: .45 })),
  { t: TW - .25, kind: 'whoosh', seed: 9, dur: .4 }, { t: TW, kind: 'hit', level: -12 }, { t: TW + .05, kind: 'chime' },
  { t: P.T1 + .15, kind: 'hit', level: -13 }, ...[0, 1, 2, 3].map(k => ({ t: P.T1 + .5 + k * .22, kind: 'blip', pitch: 990 - k * 110 })),
  { t: P.TF - .15, kind: 'whoosh', seed: 4, dur: .4 }, { t: P.TF + .55, kind: 'chime', level: -16 }];
function door(ln, t) {
  const y = ln.y0, open = ln.i === P.winner ? seg(t, TW - .5, TW - .1) : 0;
  box(XD - 36, y + 34, 150, 228, 18, '#3a2a20', INK, 8);   // frame
  if (open > 0) { g.save(); g.beginPath(); g.roundRect(XD - 28, y + 34, 134, 198, 12); g.clip(); g.fillStyle = mix('#fff6c4', '#ffd23f', .3); g.globalAlpha = open; g.fillRect(XD - 30, y + 30, 140, 210); g.restore(); }
  const w = 128 * (1 - .78 * open);
  box(XD - 26, y + 36, w, 194, 12, '#9a6a3a', INK, 7); if (w > 60) { box(XD - 10, y + 54, w - 32, 70, 8, null, mix('#9a6a3a', '#000000', .3), 5); box(XD - 10, y + 140, w - 32, 70, 8, null, mix('#9a6a3a', '#000000', .3), 5); }
  if (open < .05) { ell(XD + 80, y + 140, 9, 9, '#ffd23f', INK, 5); at(XD + 38, y + 92, () => { g.beginPath(); g.arc(0, -16, 16, Math.PI, 0); paint(null, INK, 9); box(-24, -16, 48, 38, 8, '#ffd23f', INK, 6); ell(0, 2, 5, 6, INK, null); }); }
}
function lane(ln, t) {
  const y = ln.y0, u = U(t), p = atU(ln.pts, u), pv = atU(ln.pts, U(t - .12)), moving = Math.abs(p - pv) > .002;
  g.save(); g.beginPath(); g.roundRect(30, y + 6, 1020, RH - 12, 26); g.clip();
  g.fillStyle = WALLS[ln.i % 4]; g.fillRect(30, y, 1020, RH);
  g.globalAlpha = .13; for (let r = 0; r < 4; r++) for (let c = 0; c < 9; c++) box(30 + c * 120 + (r % 2) * 60, y + 10 + r * 50, 112, 42, 6, null, '#fff', 4); g.globalAlpha = 1;
  box(30, y + RH - 56, 1020, 60, 0, mix(WALLS[ln.i % 4], '#000000', .45), null, 0);
  door(ln, t);
  // steps already taken: little footprints on the floor
  g.globalAlpha = .35; for (let k = 0; k < Math.floor(p * 9); k++) ell(X0 + 40 + k * 82, y + RH - 30, 14, 7, '#fff', null); g.globalAlpha = 1;
  const won = ln.i === P.winner && t >= TW, x = won ? XD + 40 : lerp(X0, XD - 40, Math.min(1, p));
  const hop = won ? Math.abs(Math.sin((t - TW) * 8)) * 26 : moving ? Math.abs(Math.sin(t * 13)) * 12 : 0;
  const ev = k => ln.ev.find(e => e[1] === k), asleep = ln.style === 'sleep' && !(ev('wake') && u >= ev('wake')[0]);
  const stuck = ev('stuck') && u >= ev('stuck')[0], slid = ln.ev.some(([eu, k]) => k === 'back' && u >= eu && u < eu + .04);
  if (slid) { g.globalAlpha = .5; for (let k = 0; k < 3; k++) poly([[x + 80 + k * 30, y + 70 + k * 26], [x + 150 + k * 30, y + 70 + k * 26]], null, '#fff', 8, false); g.globalAlpha = 1; }
  at(x, y + 140 - hop, () => bust(ln.who, { blink: asleep ? 1 : 0, mouth: won ? .6 : talkingAt(t, ln.bt), smile: stuck ? -.12 : .14, lx: stuck ? -6 : 6, ly: asleep ? 4 : 0 }), .35, slid ? -.12 : 0);
  if (asleep) zzz(t, x + 40, y + 70);
  if (stuck && u < .97) sweat(t, x + 52, y + 80);
  const kev = ev('key');
  if (kev) { const tk = tOf(kev[0]); if (t >= tk && t < tk + 1.1) { const k = seg(t, tk, tk + .45); keyIcon(x + 10, lerp(y - 40, y + 60, out(k)), .9, (1 - k) * 3); if (t > tk + .45) pop(t, tk + .45, () => text('!', 0, 0, 90, '#ffd23f'), x + 70, y + 40); } }
  pill(ln.label, clamp(x, 130, 960), y + 34, 46);
  g.restore();
  if (won) { trophy(XD - 70, y + 134 - Math.abs(Math.sin((t - TW) * 4)) * 8, .62 * back(seg(t, TW, TW + .3))); confetti(t, TW, XD, y + 100, 22); }
  if (t > P.T1 + .5) { const r = P.order.indexOf(ln.i); if (r > 0) pop(t, P.T1 + .5 + r * .22, () => medal(0, 0, r), clamp(x + 130, 260, 820), y + 146); }
}
function draw(t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
  if (t >= P.TF) return raceEnd(t, L[P.winner].who, L[P.winner].label + ' WINS!');
  bg(t, P.bg[0], P.bg[1]);
  for (const ln of L) lane(ln, t);
  for (const ln of L) for (const [t0, s] of ln.bt) bubble(t, t0, s, ln.i === P.winner && t >= TW ? XD + 40 : lerp(X0, XD - 40, Math.min(1, atU(ln.pts, U(t)))), ln.y0 + 140, atU(ln.pts, U(t)) > .55 ? -1 : 1, 2.5, -52, 76);
  raceHeader(t); counterBox(P.counter, counterAt(t));
  crowd(t, 1770, t > TW ? 1 : 0);
}
