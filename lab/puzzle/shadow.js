// lab/puzzle/shadow.js: "Find the real shadow": a cast member in colour and four black shadows A-D; three of them are
// a little different (an ear, a hat, the hair). A timer runs, then the wrong ones are crossed out. Two levels.
// window.P: {rounds: [{who, opts: [diff or '' for A..D], secs}], bg}
const P = window.P, REVEAL = 2.3, LET = 'ABCD', CELL = [[290, 1075], [790, 1075], [290, 1445], [790, 1445]];
const R = []; { let t = 0; for (const r of P.rounds) { R.push({ ...r, ans: r.opts.indexOf(''), t0: t, t1: t + r.secs, t2: t + r.secs + REVEAL }); t += r.secs + REVEAL; } }
const TEND = R[R.length - 1].t2;
window.DUR = Math.max(TEND + 2.6, (window.AUDIO_END || 0) + .5);
window.ANSWER = { levels: R.map(r => ({ who: r.who, answer: LET[r.ans], opts: r.opts })), ends: R.map(r => +r.t2.toFixed(2)) };
window.KEY = [[.5, 'first second'], ...R.flatMap((r, i) => [[r.t0 + 2, `level ${i + 1}`], [r.t1 + 1.1, `level ${i + 1} answer`]]), [TEND + 1.2, 'end']];
window.CUES = [{ t: .05, kind: 'chime' }, ...R.flatMap((r, i) => [...ticks(r.t0, r.secs), { t: r.t1, kind: 'hit', level: -10 },
  ...[0, 1, 2].map(k => ({ t: r.t1 + .15 + k * .18, kind: 'blip', pitch: 440 })), { t: r.t1 + .8, kind: 'chime', level: -13 }, { t: r.t2 - .15, kind: 'whoosh', seed: i, dur: .3, level: -14 }]),
  { t: TEND + .1, kind: 'blip', pitch: 880 }];
function shade(key, diff) { g.save(); g.filter = 'brightness(0)'; head(key, { diff }); g.restore(); }
// how different each wrong shadow really is: pixels that differ from the right one's outline, as a share of its area
// (the daily check refuses a level where a wrong shadow is almost the same shape)
// each shadow is drawn once into its own small canvas (a brightness filter on every frame made renders 5x slower)
function outline(r, i) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, H); at(540, 900, () => shade(r.who, r.opts[i]), 1);
  const c = document.createElement('canvas'); c.width = c.height = 800; c.getContext('2d').drawImage(cv, 140, 500, 800, 800, 0, 0, 800, 800);
  (r.sil = r.sil || [])[i] = c;
  const d = g.getImageData(0, 0, W, H).data, m = new Uint8Array(W * H); for (let i = 0; i < m.length; i++) m[i] = d[i * 4 + 3] > 128 ? 1 : 0; return m;
}
window.ANSWER.diff = R.map(r => { const m = r.opts.map((d, i) => outline(r, i)), a = m[r.ans]; let area = 0; for (const v of a) area += v;
  return r.opts.map((d, i) => { if (i === r.ans) return 0; let n = 0; const b = m[i]; for (let j = 0; j < a.length; j++) n += a[j] ^ b[j]; return +(n / area).toFixed(3); }); });
g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, H);
function board(t, r) {
  // the real one, in colour
  const pp = CAST[r.who].kind === 'person';
  at(540, 690, () => head(r.who, { ly: 4, mouth: t < r.t1 ? talking(t) : 0, smile: .2 }), pp ? 1.15 : .98);
  let wrong = 0;
  r.opts.forEach((d, i) => { const [x, y] = CELL[i], right = i === r.ans, k = right ? seg(t, r.t1 + .7, r.t1 + 1.1) : seg(t, r.t1 + .15 + wrong * .18, r.t1 + .35 + wrong * .18);
    if (!right) wrong++;
    const dim = !right && k > 0 ? lerp(1, .45, k) : 1;
    at(x, y, () => { box(-228, -172, 456, 344, 40, right && k > 0 ? '#e9ffe9' : '#fff8ea', INK, 8); text(LET[i], -182, -124, 76, '#ffd23f');
      at(0, pp ? 58 : 18, () => g.drawImage(r.sil[i], -400, -400, 800, 800), pp ? .62 : .64); }, right ? 1 + .08 * back(k) : 1, 0, dim);
    if (!right && k > 0) at(x, y, () => { const s = out(k); poly([[-120 * s, -120 * s], [120 * s, 120 * s]], null, '#ff2d55', 22, false); poly([[120 * s, -120 * s], [-120 * s, 120 * s]], null, '#ff2d55', 22, false); });
    if (right && k > 0) { g.save(); g.globalAlpha = k; box(x - 240, y - 184, 480, 368, 48, null, '#5fe37a', 18); g.restore(); } });
}
function draw(t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
  const k = R.findIndex(r => t < r.t2), li = k < 0 ? R.length - 1 : k, r = R[li];
  dots(P.bg[li % P.bg.length]);
  if (t >= TEND) return endCard(t, TEND, R.map(r => r.who), 'DID YOU GET', 'BOTH?', 'A, B, C OR D? COMMENT!');
  const slide = li > 0 ? 1 - out(seg(t, r.t0, r.t0 + .3)) : 0; g.save(); g.translate(slide * W, 0); board(t, r); g.restore();
  header(t, li, R.length, t > r.t1 + .7 ? `IT'S ${LET[r.ans]}!` : `FIND ${CAST[r.who].name}'S SHADOW`);
  timer(t, r.t0, r.t1);
}
