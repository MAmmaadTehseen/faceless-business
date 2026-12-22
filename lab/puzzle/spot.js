// lab/puzzle/spot.js: "Spot the difference": two copies of a room with a cast member; the lower one has a few changes.
// Two levels (more changes in the second), a timer, then every change is circled on both pictures.
// window.P: {rounds: [{who, diffs: [key...], face: cast diff, secs, look: {wall, lamp:[a,b], paint:[a,b], item:[a,b], collar}}], bg: [..]}
const P = window.P, REVEAL = 2.4, PY = [392, 1004], PH = 596, PS = 1040 / 1080;
const R = []; { let t = 0; for (const r of P.rounds) { R.push({ ...r, t0: t, t1: t + r.secs, t2: t + r.secs + REVEAL }); t += r.secs + REVEAL; } }
const TEND = R[R.length - 1].t2;
window.DUR = Math.max(TEND + 2.6, (window.AUDIO_END || 0) + .5);
window.ANSWER = { levels: R.map(r => ({ who: r.who, diffs: r.diffs })), ends: R.map(r => +r.t2.toFixed(2)) };
window.KEY = [[.5, 'first second'], ...R.flatMap((r, i) => [[r.t0 + 2, `level ${i + 1}`], [r.t1 + REVEAL - .3, `level ${i + 1} answer`]]), [TEND + 1.2, 'end']];
window.CUES = [{ t: .05, kind: 'chime' }, ...R.flatMap((r, i) => [...ticks(r.t0, r.secs), { t: r.t1, kind: 'hit', level: -10 },
  ...r.diffs.map((_, k) => ({ t: r.t1 + .25 + k * .3, kind: 'blip', pitch: 660 + k * 110 })), { t: r.t2 - .15, kind: 'whoosh', seed: i, dur: .3, level: -14 }]),
  { t: TEND + .1, kind: 'blip', pitch: 880 }];
// where each change sits in the picture (panel coordinates, 1080 x 596) and how big its circle is
const SPOT = { moon: [160, 165, 118], clock: [395, 118, 74], lamp: [540, 92, 80], paint: [910, 155, 122], face: [540, 322, 110],
  collar: [540, 440, 82], plant: [968, 420, 108], item: [165, 498, 82], mug: [758, 500, 72], books: [318, 492, 92] };
function room(r, ch) {   // ch: set of changed things (empty for the top picture)
  const L = r.look, on = k => ch.has(k);
  g.fillStyle = L.wall; g.fillRect(0, 0, 1080, PH); g.globalAlpha = .12; g.fillStyle = '#fff'; for (let i = 0; i < 9; i++) g.fillRect(i * 135, 0, 66, PH); g.globalAlpha = 1;
  // window: day, or night with a moon
  const night = on('moon'); box(50, 50, 220, 230, 16, night ? '#16204f' : '#8fd8ff'); g.save(); g.beginPath(); g.roundRect(54, 54, 212, 222, 12); g.clip();
  if (night) { ell(170, 130, 40, 40, '#f5f2dc', null); ell(188, 120, 34, 34, '#16204f', null); for (const [x, y] of [[90, 90], [230, 200], [110, 220]]) ell(x, y, 5, 5, '#fff', null); }
  else ell(160, 130, 42, 42, '#ffe066', null);
  ell(90, 280, 120, 60, night ? '#1d4a44' : '#5fbf62', null); ell(240, 285, 110, 70, night ? '#173c3a' : '#4aa850', null); g.restore();
  box(50, 50, 220, 230, 16, null, '#fff3dc', 14); poly([[160, 50], [160, 280]], null, '#fff3dc', 10, false); poly([[50, 165], [270, 165]], null, '#fff3dc', 10, false);
  // clock: 3 o'clock, or 9 o'clock
  at(395, 118, () => { ell(0, 0, 58, 58, '#fff8ea', INK, 8); for (let i = 0; i < 12; i++) at(0, 0, () => poly([[0, -46], [0, -39]], null, INK, 5, false), 1, i * Math.PI / 6);
    at(0, 0, () => poly([[0, 6], [0, -38]], null, INK, 8, false), 1, on('clock') ? -Math.PI / 2 : Math.PI / 2); poly([[0, 6], [0, -30]], null, '#e8443a', 6, false); ell(0, 0, 7, 7, INK, null); });
  // lamp
  poly([[540, 0], [540, 56]], null, INK, 8, false); poly([[476, 56], [604, 56], [650, 140], [430, 140]], on('lamp') ? L.lamp[1] : L.lamp[0]); ell(540, 146, 22, 14, '#fff6c8', INK, 5);
  // painting
  box(795, 62, 230, 186, 10, '#f7e8cc', '#8a5a2b', 16); at(910, 155, PAINT[on('paint') ? L.paint[1] : L.paint[0]], .95);
  // the cast member
  const c = CAST[r.who], orig = { collar: c.collar, shirt: c.shirt };
  if (on('collar')) { if (c.kind === 'person') c.shirt = L.collar; else c.collar = c.collar ? L.collar : '#e8445a'; }
  try { at(540, 330, () => bust(r.who, { ly: 4, diff: on('face') ? r.face : '', smile: .14 }), .6); } finally { c.collar = orig.collar; c.shirt = orig.shirt; }
  // plant
  if (!on('plant')) at(968, 470, () => { for (const a of [-.8, -.35, 0, .35, .8]) at(0, -10, () => ell(0, -62, 20, 70, '#4fbf5b'), 1, a); poly([[-50, -14], [50, -14], [38, 64], [-38, 64]], '#d9743a'); });
  // table and what stands on it
  g.fillStyle = INK; g.fillRect(0, 528, 1080, 7); g.fillStyle = '#c98a4b'; g.fillRect(0, 535, 1080, PH - 535);
  itemAt(on('item') ? L.item[1] : L.item[0], 165, 492, .78);
  const nb = on('books') ? 2 : 3; for (let i = 0; i < nb; i++) box(258 + (i % 2) * 8, 506 - i * 26, 120, 26, 6, ['#3f7fe0', '#e8445a', '#2f9e62'][i], INK, 5);
  if (!on('mug')) at(758, 500, () => { box(-30, -28, 60, 58, 10, '#fff3dc', INK, 6); g.beginPath(); g.arc(34, 2, 16, -1.3, 1.3); paint(null, INK, 8); });
}
function panel(r, k, ch, reveal) {
  const y0 = PY[k];
  g.save(); at(20, y0, () => { g.save(); g.beginPath(); g.rect(0, 0, 1080, PH); g.clip(); room(r, ch);
    r.diffs.forEach((d, i) => { const [x, y, rr] = SPOT[d]; ring(x, y, rr, (reveal - .25 - i * .3) / .35, '#ff2d55', 15); });
    g.restore(); }, PS); g.restore();
  box(20, y0, 1040, PH * PS, 26, null, INK, 10);
}
function draw(t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
  const k = R.findIndex(r => t < r.t2), li = k < 0 ? R.length - 1 : k, r = R[li];
  dots(P.bg[li % P.bg.length]);
  if (t >= TEND) return endCard(t, TEND, R.map(r => r.who), 'HOW MANY', 'DID YOU FIND?', `${R.reduce((a, r) => a + r.diffs.length, 0)} IN ALL. COMMENT!`);
  const slide = li > 0 ? 1 - out(seg(t, r.t0, r.t0 + .3)) : 0; g.save(); g.translate(slide * W, 0);
  const rev = t > r.t1 ? t - r.t1 : 0, ch = new Set(r.diffs);
  panel(r, 0, new Set(), rev); panel(r, 1, ch, rev);
  g.restore();
  header(t, li, R.length, `SPOT ${r.diffs.length} DIFFERENCES`);
  timer(t, r.t0, r.t1);
  if (rev > 0) { const found = Math.min(r.diffs.length, Math.max(0, Math.floor((rev - .25) / .3) + 1)); pop(t, r.t1 + .2, () => text(`${found}/${r.diffs.length}`, 0, 0, 96, '#ffd23f'), 540, 1690); }
}
