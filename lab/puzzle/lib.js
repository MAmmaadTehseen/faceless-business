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
function pop(t, t0, f, x, y) { if (t < t0) return; at(x, y, f, lerp(.6, 1, back(seg(t, t0, t0 + .22)))); }
// shared by the second batch
const CAPY = 1545;
function caption(t, hide) { const c = (window.CAPS || []).find(e => t >= e.s && t < e.e); if (c && !hide) text(c.w.map(w => w.t).join(' ').toUpperCase(), 540, CAPY, 90, '#fff', { max: 900 }); }
function ttl(t, t0, s, y, size, fill) { pop(t, t0, () => text(s, 0, 0, size, fill), 540, y); }
const say = (k, t) => { const l = window.TL[k]; return l && t >= l.start && t <= l.end ? Math.abs(Math.sin(t * 17)) : 0; };
// a simple cartoon person, feet at 0,0; o: skin, top, hair, w, h, mouth 0..1, lid, look, arms(side, shoulderX, shoulderY) draws its own arms
function person(t, o) { const w = o.w || 190, h = o.h || 330, r = o.r || 104, hy = -h - r * .82; box(-w * .36, -70, w * .28, 78, 12, o.legs || '#2f3557'); box(w * .08, -70, w * .28, 78, 12, o.legs || '#2f3557'); if (o.back) o.back(); box(-w / 2, -h, w, h - 46, 44, o.top); if (o.mid) o.mid();
  at(0, hy, () => { ell(0, 0, r, r * .96, o.skin || '#e6b48a'); for (const s of [-1, 1]) { ell(s * r * .6, r * .32, r * .17, r * .1, 'rgba(240,110,110,.35)', null); const ex = s * r * .31, ey = -r * .06, q = r * .31, bl = o.sleep || ((t + (o.seed || 0)) % 3.3) > 3.18; if (bl) poly([[ex - q, ey], [ex + q, ey]], null, INK, 7, false); else { ell(ex, ey, q, q * 1.08, '#fff', INK, 7); ell(ex + (o.look || 0), ey + (o.lookY || 2), q * .42, q * .48, INK, null); } }
    ell(0, r * .26, r * .13, r * .1, o.skin || '#e6b48a', INK, 6); const m = o.mouth || 0; if (m > .04) ell(0, r * .6, r * .2, r * (.05 + .2 * m), '#6b1d27', INK, 7); else { g.beginPath(); g.moveTo(-r * .2, r * .58); g.quadraticCurveTo(0, r * (.58 + (o.smile || 0)), r * .2, r * .58); paint(null, INK, 7); } if (o.head) o.head(r); }); }
function arm(x0, y0, x1, y1, skin, bend = 40) { g.beginPath(); g.moveTo(x0, y0); g.quadraticCurveTo((x0 + x1) / 2 + bend, (y0 + y1) / 2 + Math.abs(bend), x1, y1); paint(null, INK, 46); paint(null, skin, 32); ell(x1, y1, 29, 29, skin); }
