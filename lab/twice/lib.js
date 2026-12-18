// lab/twice/lib.js: small deterministic canvas kit. Every scene is draw(t): same t, same picture.
const W = 1080, H = 1920, INK = '#231d1a';
const cv = document.getElementById('c'); cv.width = W; cv.height = H;
const g = cv.getContext('2d');
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, k) => a + (b - a) * k;
const seg = (t, a, b) => clamp((t - a) / (b - a));
const ease = k => k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
const out = k => 1 - Math.pow(1 - k, 3);
const back = k => 1 + 2.7 * Math.pow(k - 1, 3) + 1.7 * Math.pow(k - 1, 2);
const rnd = s => { const x = Math.sin(s * 127.1 + 11.7) * 43758.5453; return x - Math.floor(x); };
const mix = (a, b, k) => { const p = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)); const A = p(a), B = p(b);
  return `rgb(${A.map((v, i) => Math.round(lerp(v, B[i], k))).join(',')})`; };
function at(x, y, f, s = 1, r = 0, a = 1) { g.save(); g.translate(x, y); g.rotate(r); g.scale(s, s); g.globalAlpha *= a; f(); g.restore(); }
function paint(fill, stroke = INK, lw = 8) { if (fill) { g.fillStyle = fill; g.fill(); } if (stroke && lw) { g.strokeStyle = stroke; g.lineWidth = lw; g.lineJoin = g.lineCap = 'round'; g.stroke(); } }
function ell(x, y, rx, ry, fill, stroke = INK, lw = 8, r = 0) { g.beginPath(); g.ellipse(x, y, Math.max(0, rx), Math.max(0, ry), r, 0, 7); paint(fill, stroke, lw); }
function box(x, y, w, h, r, fill, stroke = INK, lw = 8) { g.beginPath(); g.roundRect(x, y, w, h, r); paint(fill, stroke, lw); }
function poly(p, fill, stroke = INK, lw = 8, close = true) { g.beginPath(); p.forEach((q, i) => i ? g.lineTo(...q) : g.moveTo(...q)); if (close) g.closePath(); paint(fill, stroke, lw); }
function text(s, x, y, size, fill = '#fff', o = {}) {
  g.save(); g.font = `${size}px ${o.font || 'Head'}`; g.textAlign = o.align || 'center'; g.textBaseline = 'middle'; g.lineJoin = 'round';
  const w = g.measureText(s).width, max = o.max || 960; if (w > max) { g.translate(x, y); g.scale(max / w, max / w); x = y = 0; }
  if (o.line !== 0) { g.strokeStyle = o.ink || INK; g.lineWidth = o.line || size * .2; g.strokeText(s, x, y); }
  g.fillStyle = fill; g.fillText(s, x, y); g.restore(); }
function pop(t, t0, f, x, y) { if (t < t0) return; at(x, y, f, Math.max(.01, back(seg(t, t0, t0 + .28)))); }
