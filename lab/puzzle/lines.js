// lab/puzzle/lines.js: "Who gets the bone?": tangled lines run from the cast at the top to things at the bottom. A timer
// runs, then the line from the asked thing is traced back up to whoever holds it. Two levels (more lines in the second).
// window.P: {rounds: [{who: [cast...], items: [item...], ends: [bottom slot of line i], ask: bottom slot, pts: [[[x, y]...] per line], secs}], bg}
const P = window.P, REVEAL = 2.6, TRACE = 1.5, HY = 520, IY = 1505;
const R = []; { let t = 0; for (const r of P.rounds) { const ans = r.ends.indexOf(r.ask); R.push({ ...r, ans, t0: t, t1: t + r.secs, t2: t + r.secs + REVEAL, path: smooth(r.pts[ans]).reverse(), all: r.pts.map(smooth) }); t += r.secs + REVEAL; } }
const TEND = R[R.length - 1].t2;
window.DUR = Math.max(TEND + 2.6, (window.AUDIO_END || 0) + .5);
window.ANSWER = { levels: R.map(r => ({ ask: r.items[r.ask], who: r.who[r.ans] })), ends: R.map(r => +r.t2.toFixed(2)) };
window.KEY = [[.5, 'first second'], ...R.flatMap((r, i) => [[r.t0 + 2, `level ${i + 1}`], [r.t1 + .8, `level ${i + 1} tracing`], [r.t1 + TRACE + .4, `level ${i + 1} answer`]]), [TEND + 1.2, 'end']];
window.CUES = [{ t: .05, kind: 'chime' }, ...R.flatMap((r, i) => [...ticks(r.t0, r.secs), { t: r.t1, kind: 'sweep', dur: TRACE }, { t: r.t1 + TRACE, kind: 'hit', level: -10 },
  { t: r.t1 + TRACE + .05, kind: 'chime', level: -14 }, { t: r.t2 - .15, kind: 'whoosh', seed: i, dur: .3, level: -14 }]), { t: TEND + .1, kind: 'blip', pitch: 880 }];
function smooth(p) {   // Catmull-Rom through the waypoints -> dense polyline
  const q = [p[0], ...p, p[p.length - 1]], outp = [];
  for (let i = 1; i < q.length - 2; i++) for (let s = 0; s < 18; s++) { const u = s / 18, u2 = u * u, u3 = u2 * u;
    outp.push([0, 1].map(k => .5 * (2 * q[i][k] + (-q[i - 1][k] + q[i + 1][k]) * u + (2 * q[i - 1][k] - 5 * q[i][k] + 4 * q[i + 1][k] - q[i + 2][k]) * u2 + (-q[i - 1][k] + 3 * q[i][k] - 3 * q[i + 1][k] + q[i + 2][k]) * u3))); }
  outp.push(p[p.length - 1]); return outp;
}
function stroke(pts, col, lw, upto = 1) { const n = Math.max(2, Math.round(pts.length * upto)); g.beginPath(); for (let i = 0; i < n; i++) i ? g.lineTo(...pts[i]) : g.moveTo(...pts[i]);
  g.strokeStyle = col; g.lineWidth = lw; g.lineJoin = g.lineCap = 'round'; g.stroke(); }
const hx = (r, i) => 540 + (i - (r.who.length - 1) / 2) * (r.who.length > 3 ? 262 : 340);
function board(t, r) {
  const rev = t > r.t1 ? seg(t, r.t1, r.t1 + TRACE) : 0, done = t > r.t1 + TRACE;
  for (const p of r.all) stroke(p, '#fff', 26);
  for (const p of r.all) stroke(p, INK, 12);
  if (rev > 0) { stroke(r.path, INK, 34, ease(rev)); stroke(r.path, '#ffd23f', 20, ease(rev)); const e = r.path[Math.max(0, Math.round((r.path.length - 1) * ease(rev)))]; if (!done) ell(e[0], e[1], 22, 22, '#ffd23f', INK, 7); }
  r.who.forEach((w, i) => { const win = done && i === r.ans, dim = done && !win ? .35 : 1;
    at(hx(r, i), HY - 20, () => head(w, { ly: 6, mouth: win ? talking(t) : 0, smile: win ? .3 : .12 }), (r.who.length > 3 ? .56 : .68) * (win ? 1 + .15 * back(seg(t, r.t1 + TRACE, r.t1 + TRACE + .3)) : 1), 0, dim);
    if (win) ring(hx(r, i), HY - 20, 120, seg(t, r.t1 + TRACE, r.t1 + TRACE + .4), '#5fe37a', 14); });
  r.items.forEach((it, j) => { const x = 540 + (j - (r.items.length - 1) / 2) * (r.items.length > 3 ? 262 : 340), asked = j === r.ask;
    if (asked) { g.save(); g.shadowColor = '#ffcf33'; g.shadowBlur = 40; ell(x, IY + 10, 100, 100, 'rgba(255,210,63,.35)', '#ffd23f', 8); g.restore(); }
    itemAt(it, x, IY + 10, asked ? 1.25 : 1.1); });
}
function draw(t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
  const k = R.findIndex(r => t < r.t2), li = k < 0 ? R.length - 1 : k, r = R[li];
  dots(P.bg[li % P.bg.length]);
  if (t >= TEND) return endCard(t, TEND, R[0].who[0], 'DID YOU GET', 'BOTH?', 'TELL US IN THE COMMENTS!');
  const slide = li > 0 ? 1 - out(seg(t, r.t0, r.t0 + .3)) : 0; g.save(); g.translate(slide * W, 0); board(t, r); g.restore();
  const nm = NAMES[r.items[r.ask]];
  header(t, li, R.length, t > r.t1 + TRACE ? `${CAST[r.who[r.ans]].name}!` : `WHO GETS THE ${nm}?`);
  timer(t, r.t0, r.t1);
}
