// lab/puzzle/ui.js: shared by the puzzle scenes: the items, the header, the timer bar, the host and the end card.
const ITEMS = {
  bone() { g.beginPath(); g.roundRect(-46, -14, 92, 28, 12); for (const [x, y] of [[-48, -16], [-48, 16], [48, -16], [48, 16]]) { g.moveTo(x + 21, y); g.arc(x, y, 21, 0, 7); }
    g.strokeStyle = INK; g.lineWidth = 14; g.stroke(); g.shadowBlur = 0; g.fillStyle = '#ffd23f'; g.fill(); },
  fish() { poly([[40, 0], [80, -32], [80, 32]], '#ff8a3d', INK, 7); g.shadowBlur = 0; ell(-8, 0, 56, 34, '#ff8a3d', INK, 8); ell(-34, -8, 8, 8, INK, null); },
  star() { const p = []; for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, r = i % 2 ? 26 : 58; p.push([Math.cos(a) * r, Math.sin(a) * r]); } poly(p, '#ffd23f', INK, 8); },
  ball() { ell(0, 0, 46, 46, '#ff5a5a', INK, 8); g.shadowBlur = 0; g.save(); g.beginPath(); g.ellipse(0, 0, 46, 46, 0, 0, 7); g.clip(); g.fillStyle = '#fff'; g.fillRect(-50, 4, 100, 50); g.restore(); ell(0, 0, 46, 46, null, INK, 8); poly([[-46, 4], [46, 4]], null, INK, 7, false); ell(0, 4, 13, 13, '#fff', INK, 6); },
  cookie() { ell(0, 0, 50, 46, '#d99a52', INK, 8); g.shadowBlur = 0; for (const [x, y] of [[-18, -12], [14, -18], [20, 12], [-10, 16], [-26, 6]]) ell(x, y, 8, 7, '#5a3418', null); },
};
const NAMES = { bone: 'BONE', fish: 'FISH', star: 'STAR', ball: 'BALL', cookie: 'COOKIE' };
function itemAt(name, x, y, s = 1, r = 0) { at(x, y, () => ITEMS[name](), s, r); }
// header: small LEVEL line and the big question
function header(t, li, n, title, sub) {
  if (n > 1) text(`LEVEL ${li + 1}/${n}`, 540, 112, 80, '#ffd23f');
  text(title, 540, n > 1 ? 214 : 170, 108, '#fff', { max: 1000 });
  if (sub) text(sub, 540, 300, 72, '#ffd23f', { max: 1000 });
}
// timer: bar plus seconds left, red in the last third
function timer(t, t0, t1, y = 318) {
  const left = 1 - seg(t, t0, t1); box(140, y - 24, 800, 48, 24, 'rgba(0,0,0,.35)', INK, 7);
  if (left > 0) box(146, y - 18, Math.max(36, 788 * left), 36, 18, left < .34 ? '#ff4d4d' : '#5fe37a', null, 0);
  text(t > t1 ? '0' : String(Math.ceil(t1 - t)), 990, y, 70, '#fff');
}
function ticks(t0, secs) { return Array.from({ length: Math.floor(secs) }, (_, k) => ({ t: t0 + k + 1, kind: 'tick', level: k >= secs - 3 ? -12 : -18 })); }
// talking while a voice line plays (window.TL from build.py)
function talking(t) { for (const k in (window.TL || {})) { const l = window.TL[k]; if (t >= l.start && t <= l.end) return Math.abs(Math.sin(t * 17)) * .7; } return 0; }
// key: one cast key, or two (both levels' characters side by side)
function endCard(t, T, key, l1, l2, l3) {
  const keys = [].concat(key).filter((k, i, a) => a.indexOf(k) === i), s = lerp(.6, 1, back(seg(t, T, T + .3)));
  if (keys.length > 1) keys.slice(0, 2).forEach((k, i) => at(i ? 790 : 290, 900, () => head(k, { mouth: talking(t), ly: 2, lx: i ? -6 : 6 }), 1.12 * s));
  else at(540, 900, () => head(keys[0], { mouth: talking(t), ly: 2 }), 1.6 * s);
  pop(t, T, () => text(l1, 0, 0, 150), 540, 280); pop(t, T + .12, () => text(l2, 0, 0, 140, '#ffd23f'), 540, 430);
  if (l3) pop(t, T + .6, () => text(l3, 0, 0, 92), 540, 1400);
}
function ring(x, y, r, k, col = '#ff2d55', lw = 14) { if (k <= 0) return; g.save(); g.beginPath(); g.arc(x, y, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * out(clamp(k))); g.strokeStyle = col; g.lineWidth = lw; g.lineCap = 'round'; g.stroke(); g.restore(); }
function dots(col) { g.fillStyle = col; g.fillRect(0, 0, W, H); g.globalAlpha = .1; for (let i = -2; i < 14; i++) for (let j = -2; j < 24; j++) if ((i + j) % 2 === 0) ell(i * 90 + (j % 2) * 45, j * 90, 10, 10, '#fff', null); g.globalAlpha = 1; }
const PAINT = {
  fish() { ell(-12, 0, 56, 34, '#ff8a3d', INK, 6); poly([[38, 0], [78, -30], [78, 30]], '#ff8a3d', INK, 6); ell(-40, -8, 6, 6, INK, null); },
  paw() { ell(0, 18, 34, 28, '#4b5a86', INK, 6); for (const a of [-42, -15, 15, 42]) ell(a, -22 - (Math.abs(a) < 20 ? 14 : 0), 12, 16, '#4b5a86', INK, 6); },
  sun() { for (let i = 0; i < 8; i++) at(0, 0, () => poly([[0, -46], [0, -68]], null, '#ff9a1f', 9, false), 1, i * Math.PI / 4); ell(0, 0, 36, 36, '#ffc531', INK, 6); },
  heart() { g.beginPath(); g.moveTo(0, 40); g.bezierCurveTo(-70, -6, -36, -60, 0, -26); g.bezierCurveTo(36, -60, 70, -6, 0, 40); paint('#e8445a', INK, 6); },
  boat() { poly([[-62, 4], [62, 4], [40, 34], [-40, 34]], '#3f7fe0', INK, 6); poly([[0, 4], [0, -54]], null, INK, 6, false); poly([[4, -50], [46, -2], [4, -2]], '#fff', INK, 5); },
  tree() { box(-10, 0, 20, 40, 4, '#8a5a2b', INK, 5); ell(0, -22, 44, 36, '#4fbf5b', INK, 6); },
};
