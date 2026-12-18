// Pin tumbler lock you can solve: key pin length + key height must equal 6 units, the shear line. Only key C does that on all five pins.
const T = window.TL, s_ = k => T[k].start, e_ = k => T[k].end, U = 30, L = [3, 1, 4, 2, 3], KEYS = { A: [5, 3, 4, 2, 3], B: [3, 5, 4, 2, 3], C: [3, 5, 2, 4, 3] }, BADKEY = [4, 5, 2, 5, 3];
const BASE = 985, SH = BASE - 6 * U, PX = i => 330 + i * 122, tr = s_('try'), tl = s_('long'), tq = s_('q');
window.DUR = T.q.end + 2.6;
window.CUES = [{ t: .02, kind: 'hit', level: -10 }, ...[0, .12, .24].map(d => ({ t: .5 + d, kind: 'blip', pitch: 420 + d * 900, level: -16 })), { t: s_('line') + .9, kind: 'blip', pitch: 700, level: -14 }, { t: tr, kind: 'sweep', dur: .9, level: -14 }, ...[0, 1, 2, 3, 4].map(i => ({ t: tr + .25 + i * .14, kind: 'tick', level: -13 })), { t: tr + 1.35, kind: 'hit', level: -9 }, { t: tr + 1.7, kind: 'hit', level: -12 }, { t: e_('try') + .1, kind: 'whoosh', dur: .4, level: -14 }, ...[0, .6, 1.2, 1.8].map(d => ({ t: e_('q') + .1 + d, kind: 'tick', level: -13 }))];
// blade height in units at x, measured from pin 0; the key head is on the left, the tip is right of pin 4
function prof(h, x) { const p = [[-110, 5.4], ...h.map((v, i) => [[i * 122 - 24, v], [i * 122 + 24, v]]).flat(), [4 * 122 + 80, 0]]; if (x <= p[0][0]) return 5.4; for (let i = 1; i < p.length; i++) if (x <= p[i][0]) return lerp(p[i - 1][1], p[i][1], (x - p[i - 1][0]) / (p[i][0] - p[i - 1][0])); return 0; }
function key(h, col) { const p = [[-190, 22], [-190, -5.4 * U], [-110, -5.4 * U]]; h.forEach((v, i) => p.push([i * 122 - 24, -v * U], [i * 122 + 24, -v * U])); p.push([4 * 122 + 80, 0], [4 * 122 + 60, 22]); ell(-285, -70, 128, 128, col, INK, 10); poly(p, col, INK, 10); ell(-310, -70, 40, 40, '#1d2b3a', INK, 9); g.fillStyle = 'rgba(255,255,255,.35)'; g.fillRect(-170, -18, 600, 10); }
function draw(t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.fillStyle = '#1d4e6b'; g.fillRect(0, 0, W, H); g.strokeStyle = 'rgba(255,255,255,.08)'; g.lineWidth = 3; for (let i = 0; i < 28; i++) { g.strokeRect(i * 80 - 20, -10, 80, 1960); g.strokeRect(-10, i * 80 - 20, 1100, 80); }
  const jam = t > tr + 1.35 && t < e_('try') ? Math.sin(t * 60) * 7 * (.5 + .5 * Math.sin(t * 9)) : 0, inn = ease(seg(t, tr, tr + 1.0)) - ease(seg(t, e_('try') + .05, e_('try') + .6)), kx = lerp(-1150, 0, inn);
  g.save(); g.translate(jam, 0);
  // body, plug, keyway
  box(195, 545, 760, 560, 46, '#f0a63c', INK, 12); box(195, SH, 760, 250, 30, '#ffd68a', INK, 10); g.fillStyle = '#3a2a1c'; g.fillRect(189, SH + 42, 712, 168); g.strokeStyle = INK; g.lineWidth = 8; g.strokeRect(189, SH + 42, 712, 168);
  for (let i = 0; i < 5; i++) { g.fillStyle = '#3a2a1c'; g.fillRect(PX(i) - 37, 580, 74, SH - 535); }
  if (inn > 0) at(330 + kx, BASE, () => key(BADKEY, '#cfd8e3'));
  for (let i = 0; i < 5; i++) { const x = PX(i), hgt = inn > 0 ? prof(BADKEY, x - 330 - kx) : 0, idle = inn > 0 ? 0 : Math.max(0, Math.sin(t * 5 + i * 1.1)) * 6 * (t < s_('pins') ? 1 : .2), by = BASE - hgt * U - idle, ty = by - L[i] * U, off = inn > .98 && Math.abs(ty - SH) > 6, hot = t > tl && t < tq ? .5 + .5 * Math.sin((t - tl) * 7 - i) : 0;
    const c = off ? '#ff4d4d' : mix('#ff8a3d', '#ffe14d', hot); g.beginPath(); g.moveTo(x - 31, ty + 4); g.lineTo(x + 31, ty + 4); g.lineTo(x + 31, by - 18); g.lineTo(x, by); g.lineTo(x - 31, by - 18); g.closePath(); paint(c, INK, 8); box(x - 31, ty - 72, 62, 70, 6, '#5fb7ff', INK, 8); g.beginPath(); const y0 = 588, y1 = ty - 76; for (let k = 0; k <= 12; k++) g[k ? 'lineTo' : 'moveTo'](x + (k % 2 ? 22 : -22), lerp(y0, y1, k / 12)); paint(null, '#e8eef5', 7); if (off) at(x, 515, () => text('✕', 0, 0, 84, '#ff6b5e', { font: 'sans-serif' }), 1 + .1 * Math.sin(t * 20)); }
  const ln = t > s_('line') + .7 ? ease(seg(t, s_('line') + .7, s_('line') + 1.2)) : 0; if (ln > 0) { g.setLineDash([34, 18]); poly([[170, SH], [lerp(170, 990, ln), SH]], null, '#fff', 11 + 3 * Math.sin(t * 10), false); g.setLineDash([]); }
  g.restore();
  // the three keys to choose from
  ['A', 'B', 'C'].forEach((k, i) => { const n = seg(t, .45 + i * .12, .75 + i * .12), big = t > tq ? 1 + .05 * Math.sin(t * 9 + i * 2) : 1; if (n > 0) at(540, 1192 + i * 130, () => { at(40, 25, () => key(KEYS[k], ['#b9f27c', '#ffb3d1', '#c9b6ff'][i]), .54); ell(-350, 0, 45, 45, '#fff', INK, 8); text(k, -350, 3, 62, INK, { line: 0 }); }, lerp(.5, 1.06, back(n)) * big); });
  if (t < s_('pins')) { ttl(t, -.15, 'WHICH KEY', 180, 180); ttl(t, .25, 'OPENS IT?', 365, 180, '#ffd23f'); }
  else if (t < s_('line')) ttl(t, s_('pins'), '5 PINS, CUT IN TWO', 260, 130, '#ffd23f');
  else if (t < tr + .9) ttl(t, s_('line'), 'ALL CUTS ON THE LINE', 260, 124, '#ffd23f');
  else if (t < tl) ttl(t, tr + .9, '2 TOO HIGH. STUCK!', 260, 135, '#ff8a78');
  else if (t < tq) ttl(t, tl, 'LONG PIN = DEEP CUT', 260, 128, '#ffd23f');
  else { ttl(t, tq, 'A, B OR C?', 215, 190, '#ffd23f'); const n = 1 - seg(t, tq + .8, window.DUR - .1); box(190, 365, 700, 32, 16, '#3b2418', INK, 6); box(190, 365, Math.max(32, 700 * n), 32, 16, '#ffd23f', null); }
  g.translate(0, 45); caption(t); g.translate(0, -45);
}
