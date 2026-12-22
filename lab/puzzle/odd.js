// lab/puzzle/odd.js: "Find the odd one out": three levels, each a grid of the same character with ONE copy that is different
// (a wink, a missing whisker...). A timer runs; then the odd one is circled and the next, harder level starts.
// window.P: {rounds: [{who, cols, rows, odd: index, diff, secs}], bg: [colour, colour, colour]}
const P = window.P, TOP = 430, BOT = 1560, INTRO = 0, REVEAL = 1.35;
const R = []; { let t = INTRO; for (const r of P.rounds) { R.push({ ...r, t0: t, t1: t + r.secs, t2: t + r.secs + REVEAL }); t += r.secs + REVEAL; } }
const TEND = R[R.length - 1].t2;
window.DUR = Math.max(TEND + 2.6, (window.AUDIO_END || 0) + .5);
window.ANSWER = { levels: R.length, odd: R.map(r => r.odd), ends: R.map(r => +r.t2.toFixed(2)) };
window.KEY = [[.5, 'first second'], ...R.flatMap((r, i) => [[r.t0 + 1.2, `level ${i + 1}`], [r.t1 + .7, `level ${i + 1} answer`]]), [TEND + 1.2, 'end']];
window.CUES = [{ t: .05, kind: 'chime' }, ...R.flatMap((r, i) => [
  ...Array.from({ length: Math.floor(r.secs) }, (_, k) => ({ t: r.t0 + k + 1, kind: 'tick', level: k >= r.secs - 3 ? -12 : -18 })),
  { t: r.t1, kind: 'hit', level: -10 }, { t: r.t1 + .05, kind: 'chime', level: -14 }, { t: r.t2 - .15, kind: 'whoosh', seed: i, dur: .3, level: -14 }]),
  { t: TEND + .1, kind: 'blip', pitch: 880 }];
function cell(r, i) { const cw = W / r.cols, ch_ = (BOT - TOP) / r.rows; return [cw * (i % r.cols + .5), TOP + ch_ * (Math.floor(i / r.cols) + .5), Math.min(cw / 470, ch_ / 430)]; }
function grid(t, r, reveal) {
  const n = r.cols * r.rows, bob = Math.sin(t * 3) * 3;
  for (let i = 0; i < n; i++) {
    const [x, y, s] = cell(r, i), odd = i === r.odd, dim = reveal > 0 && !odd ? lerp(1, .25, reveal) : 1;
    const big = odd && reveal > 0 ? 1 + .35 * back(seg(reveal, 0, .5)) - .35 * seg(reveal, .5, 1) * 0 : 1;
    at(x, y + bob, () => head(r.who, { diff: odd ? r.diff : '', ly: 2 }), s * big, 0, dim);
  }
  if (reveal > 0) { const [x, y, s] = cell(r, r.odd), rr = 250 * s * (1 + .35); g.save(); g.globalAlpha = Math.min(1, reveal * 3);
    g.beginPath(); g.arc(x, y + bob, rr, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * out(seg(reveal, 0, .45))); g.strokeStyle = '#ff2d55'; g.lineWidth = 16; g.lineCap = 'round'; g.stroke(); g.restore(); }
}
function draw(t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
  const k = R.findIndex(r => t < r.t2), r = R[k < 0 ? R.length - 1 : k], li = k < 0 ? R.length - 1 : k;
  g.fillStyle = P.bg[li % P.bg.length]; g.fillRect(0, 0, W, H);
  g.globalAlpha = .1; g.fillStyle = '#fff'; for (let i = -2; i < 14; i++) for (let j = -2; j < 24; j++) if ((i + j) % 2 === 0) ell(i * 90 + (j % 2) * 45, j * 90, 10, 10, '#fff', null); g.globalAlpha = 1;
  // slide in from the right at each new level
  const slide = li > 0 ? 1 - out(seg(t, r.t0, r.t0 + .3)) : 0; g.save(); g.translate(slide * W, 0);
  if (t < TEND) grid(t, r, t > r.t1 ? seg(t, r.t1, r.t1 + .6) : 0);
  g.restore();
  if (t < TEND) {
    text(`LEVEL ${li + 1}/${R.length}`, 540, 120, 84, '#ffd23f');
    text(t > r.t1 ? 'FOUND IT?' : 'FIND THE ODD ONE', 540, 225, 112);
    // timer bar
    const left = 1 - seg(t, r.t0, r.t1); box(140, 310, 800, 48, 24, 'rgba(0,0,0,.35)', INK, 7);
    if (left > 0) box(146, 316, Math.max(36, 788 * left), 36, 18, left < .34 ? '#ff4d4d' : '#5fe37a', null, 0);
    text(t > r.t1 ? '0' : String(Math.ceil(r.t1 - t)), 990, 334, 70, '#fff');
  } else {
    at(540, 860, () => head(R[0].who, { mouth: Math.abs(Math.sin(t * 9)) * .5, ly: 2 }), 1.6 * lerp(.6, 1, back(seg(t, TEND, TEND + .3))));
    pop(t, TEND + .1, () => text('HOW MANY', 0, 0, 150), 540, 260); pop(t, TEND + .25, () => text('DID YOU GET?', 0, 0, 150, '#ffd23f'), 540, 420);
    pop(t, TEND + .6, () => text(`0, 1, 2 OR ${R.length}? COMMENT!`, 0, 0, 96), 540, 1380);
  }
}
