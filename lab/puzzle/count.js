// lab/puzzle/count.js: "How many bones?": things float gently around the screen; count the asked ones before the timer
// ends. Then each one gets its number. Two levels: an item first, then a cast member hidden among the others.
// window.P: {rounds: [{ask: {kind: 'item'|'cast', key, label}, things: [{kind, key, x, y, r, ph}], secs}], bg}
const P = window.P, REVEAL = 2.9, STEP = .13;
const R = []; { let t = 0; for (const r of P.rounds) { const hits = r.things.map((o, i) => [o, i]).filter(([o]) => o.kind === r.ask.kind && o.key === r.ask.key)
  .sort((a, b) => a[0].y - b[0].y || a[0].x - b[0].x).map(([, i]) => i); R.push({ ...r, hits, t0: t, t1: t + r.secs, t2: t + r.secs + REVEAL }); t += r.secs + REVEAL; } }
const TEND = R[R.length - 1].t2;
window.DUR = Math.max(TEND + 2.6, (window.AUDIO_END || 0) + .5);
window.ANSWER = { levels: R.map(r => ({ ask: r.ask.label, count: r.hits.length })), ends: R.map(r => +r.t2.toFixed(2)) };
window.KEY = [[.5, 'first second'], ...R.flatMap((r, i) => [[r.t0 + 2.5, `level ${i + 1}`], [r.t1 + .25 + r.hits.length * STEP + .3, `level ${i + 1} answer`]]), [TEND + 1.2, 'end']];
window.CUES = [{ t: .05, kind: 'chime' }, ...R.flatMap((r, i) => [...ticks(r.t0, r.secs), { t: r.t1, kind: 'hit', level: -10 },
  ...r.hits.map((_, k) => ({ t: r.t1 + .25 + k * STEP, kind: 'blip', pitch: 520 + k * 60 })), { t: r.t1 + .3 + r.hits.length * STEP, kind: 'chime', level: -13 },
  { t: r.t2 - .15, kind: 'whoosh', seed: i, dur: .3, level: -14 }]), { t: TEND + .1, kind: 'blip', pitch: 880 }];
const pos = (o, t) => [o.x + Math.sin(t * .9 + o.ph) * 22, o.y + Math.cos(t * .75 + o.ph * 1.3) * 16];
function board(t, r) {
  const rev = t > r.t1 ? t - r.t1 : 0, hit = new Set(r.hits);
  r.things.forEach((o, i) => { const [x, y] = pos(o, t), dim = rev > .2 && !hit.has(i) ? .3 : 1;
    if (o.kind === 'item') at(x, y, () => ITEMS[o.key](), 1.0, o.r + Math.sin(t * .8 + o.ph) * .12, dim);
    else at(x, y, () => head(o.key, { ly: 3, smile: .14 }), .4, 0, dim); });
  r.hits.forEach((i, k) => { const t0 = r.t1 + .25 + k * STEP; if (t < t0) return; const [x, y] = pos(r.things[i], t);
    pop(t, t0, () => { ell(0, 0, 40, 40, '#ffd23f', INK, 7); text(String(k + 1), 0, 4, 52, INK, { line: 0 }); }, x + 56, y - 56); });
}
function draw(t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
  const k = R.findIndex(r => t < r.t2), li = k < 0 ? R.length - 1 : k, r = R[li];
  dots(P.bg[li % P.bg.length]);
  if (t >= TEND) return endCard(t, TEND, P.host, 'DID YOU GET', 'BOTH?', 'TELL US YOUR NUMBERS!');
  const slide = li > 0 ? 1 - out(seg(t, r.t0, r.t0 + .3)) : 0; g.save(); g.translate(slide * W, 0); board(t, r); g.restore();
  const done = t > r.t1 + .3 + r.hits.length * STEP;
  header(t, li, R.length, done ? `${r.hits.length} ${r.ask.label}!` : `HOW MANY ${r.ask.label}?`);
  timer(t, r.t0, r.t1);
}
