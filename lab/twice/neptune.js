// "Left for Neptune when the Great Pyramid was finished": the windscreen shows the road, the mirror shows history.
// Planets lined up, shortest route, 100 km/h = 876,600 km a year. Distances beyond Earth's orbit in AU.
const KMY = 876600, AU = 149597871, START = -2559; // 2560 BC, astronomical year
const YR = au => START + au * AU / KMY, T = window.TL || {}, S = (id, d) => T[id] ? T[id].start : d, E_ = (id, d) => T[id] ? T[id].end : d;
const P = [ // passing year on the road, and when the voice names it
  { k: 'moon', y: START + 384400 / KMY, t: S('moon', 8.4), c: ['#d9d9d6', '#8d8d8c'], r: 210, side: 1 }, { k: 'jup', y: YR(4.2), t: S('jup', 10.6), c: ['#e7c49a', '#a0683f'], r: 520, side: -1 },
  { k: 'sat', y: YR(8.54), t: S('sat', 13), c: ['#f0dba8', '#b08d52'], r: 400, side: 1 }, { k: 'ura', y: YR(18.2), t: S('ura', 18), c: ['#c9f3f2', '#5fb4bd'], r: 380, side: -1 } ];
const NOW = 2026, ARR = YR(29.07), tv = S('voy', 21), tn = S('today', 25.5), ta = S('arrive', 29), tq = S('q', 32.5);
window.DUR = (T.q ? T.q.end : 35) + .9;
const KEYS = [[0, START], [S('go', 5), START], ...P.flatMap(p => [[p.t + .5, p.y], [p.t + (p.k === 'ura' ? 1.7 : 1.15), p.y]]), [tv + .9, 1988], [tn + .2, NOW], [ta + .3, NOW], [ta + 1.9, ARR], [999, ARR]];
KEYS.sort((a, b) => a[0] - b[0]);
function year(t) { for (let i = 1; i < KEYS.length; i++) if (t <= KEYS[i][0]) { const [a, y0] = KEYS[i - 1], [b, y1] = KEYS[i]; return lerp(y0, y1, ease(seg(t, a, b))); } return ARR; }
const lab = y => { const r = Math.round(y); return r <= 0 ? [`${1 - r}`, 'BC'] : [`${r}`, 'AD']; };
window.CUES = [{ t: .02, kind: 'hit', level: -12 }, { t: S('go', 5), kind: 'sweep', dur: .8, level: -14 }, ...P.map((p, i) => ({ t: p.t + .75, kind: 'whoosh', seed: i, dur: .7, level: -9 })), { t: tv + 1.0, kind: 'whoosh', seed: 9, dur: .35, level: -7 }, { t: tn, kind: 'hit', level: -10 }, { t: ta + .3, kind: 'rewind', dur: 1.5, level: -17 }, { t: ta + 1.9, kind: 'chime', level: -13 }, { t: tq, kind: 'blip', pitch: 500 }];
const VX = 540, VY = 905, go = t => .35 + .65 * ease(seg(t, S('go', 5), S('go', 5) + 1.2)) - ease(seg(t, ta + 1.2, ta + 2));
function ball(x, y, r, c, o = {}) { const gr = g.createRadialGradient(x - r * .4, y - r * .4, r * .05, x, y, r); gr.addColorStop(0, '#fff'); gr.addColorStop(.18, c[0]); gr.addColorStop(1, c[1]);
  if (o.ring === 1) ring(x, y, r, Math.PI, 2 * Math.PI); g.save(); g.beginPath(); g.arc(x, y, r, 0, 7); g.clip(); g.fillStyle = gr; g.fillRect(x - r, y - r, 2 * r, 2 * r);
  if (o.k === 'jup') { for (const [a, h, s] of [[-.62, .13, .25], [-.3, .16, .35], [.08, .14, .3], [.42, .2, .28]]) { g.fillStyle = `rgba(120,60,30,${s})`; g.fillRect(x - r, y + a * r, 2 * r, h * r); } ell(x + r * .3, y + r * .28, r * .2, r * .11, '#c4512d', null); }
  if (o.k === 'sat') for (const a of [-.5, -.15, .25]) { g.fillStyle = 'rgba(130,95,40,.22)'; g.fillRect(x - r, y + a * r, 2 * r, r * .14); }
  if (o.k === 'moon') for (let i = 0; i < 9; i++) ell(x + (rnd(i) - .5) * 1.5 * r, y + (rnd(i + 20) - .5) * 1.5 * r, r * (.06 + .12 * rnd(i + 40)), r * (.06 + .1 * rnd(i + 40)), 'rgba(80,80,85,.3)', null);
  if (o.k === 'nep') { for (const a of [-.4, .1, .5]) { g.fillStyle = 'rgba(255,255,255,.10)'; g.fillRect(x - r, y + a * r, 2 * r, r * .08); } }
  const sh = g.createRadialGradient(x - r * .5, y - r * .5, r * .5, x - r * .2, y - r * .2, r * 1.5); sh.addColorStop(0, 'rgba(0,0,0,0)'); sh.addColorStop(1, 'rgba(0,0,15,.75)'); g.fillStyle = sh; g.fillRect(x - r, y - r, 2 * r, 2 * r); g.restore(); if (o.ring === 1) ring(x, y, r, 0, Math.PI); }
function ring(x, y, r, a, b) { for (const [q, c, w] of [[1.45, '#d9bf86', .16], [1.75, '#f0dba8', .2], [2.02, '#b5965c', .1]]) { g.beginPath(); g.ellipse(x, y, r * q, r * q * .28, -.2, a, b); g.strokeStyle = c; g.lineWidth = r * w; g.lineCap = 'butt'; g.stroke(); } }
function space(t) {
  const sky = g.createLinearGradient(0, 0, 0, 1300); sky.addColorStop(0, '#070a1f'); sky.addColorStop(1, '#1b1f52'); g.fillStyle = sky; g.fillRect(0, 0, W, H);
  const trav = speedInt(t); for (let i = 0; i < 170; i++) { const z = 1 - ((rnd(i) + trav * .55) % 1), a = rnd(i + 300) * 6.283, d = 60 / (z + .04) * (.4 + rnd(i + 600)), x = VX + Math.cos(a) * d, y = VY + Math.sin(a) * d, len = 1 + go(t) * .1;
    poly([[x, y], [VX + (x - VX) * len, VY + (y - VY) * len]], null, `rgba(255,255,255,${.25 + .7 * (1 - z)})`, 2 + 4 * (1 - z), false); } }
function speedInt(t) { const u = Math.min(t, ta + 2), b = seg(t, ta + 1, ta + 2); return u * .3 + Math.max(0, u - S('go', 5)) * .6 - b * b * .25; }
function road(t) { const tr = speedInt(t) * 2.2; poly([[VX - 14, VY], [VX + 14, VY], [1350, 1700], [-270, 1700]], '#2b2f52', '#ffd23f', 8);
  for (let i = 0; i < 12; i++) { const a = ((i / 12 + tr) % 1), b = a + .045, f = k => Math.pow(k, 2.6); const y0 = lerp(VY, 1700, f(a)), y1 = lerp(VY, 1700, f(b)), w0 = 3 + 46 * f(a), w1 = 3 + 46 * f(b); poly([[VX - w0 / 2, y0], [VX + w0 / 2, y0], [VX + w1 / 2, y1], [VX - w1 / 2, y1]], '#fff', null, 0); } }
function planets(t) {
  // Neptune: the dot you are driving at, the whole time
  const y = year(t), left = Math.max(.0, (ARR - y) / (ARR - START)), arr = ease(seg(t, ta + .3, ta + 1.9)), nr = lerp(lerp(26, 50, 1 - left), 600, arr); ball(VX, VY - lerp(nr * .55 + 20, 40, arr), nr, ['#6f9bff', '#1d3fb8'], { k: 'nep' });
  for (const p of P) { const k = seg(t, p.t - .9, p.t + 1.05); if (k <= 0 || k >= 1) continue; const e = Math.pow(k, 2.4), x = VX + p.side * (60 + e * 1300), yy = VY - 60 - e * 300; ball(x, yy, 14 + e * p.r, p.c, { k: p.k, ring: p.k === 'sat' ? 1 : 0 }); }
  // Voyager 2 comes from behind (first in the mirror) and leaves you standing
  const v = seg(t, tv + .9, tv + 2.5); if (v > 0 && v < 1) { const e = 1 - out(v); at(VX + 120 + e * 420, VY - 40 - e * 330, () => voyager(), .12 + e * 1.5, -.2 + e * .2); } }
function voyager() { poly([[0, 30], [-190, 110]], null, '#cfd6e6', 10, false); poly([[0, 30], [210, 70]], null, '#cfd6e6', 10, false); box(-52, 10, 104, 62, 10, '#d7a93a'); ell(0, -20, 128, 62, '#f3f5fb'); ell(0, -24, 84, 36, '#d4dae8', null); poly([[0, -20], [0, -92]], null, INK, 8, false); ell(0, -94, 12, 12, '#ff5a4e'); box(-222, 92, 60, 40, 8, '#8c95ad'); box(180, 52, 62, 40, 8, '#8c95ad'); }
// what the mirror shows
function desert(sky) { g.fillStyle = sky; g.fillRect(-400, -130, 800, 260); g.fillStyle = '#e0a85a'; g.fillRect(-400, 55, 800, 90); }
const M = { pyr() { desert('#ffb45e'); ell(250, -50, 40, 40, '#fff0b0', null); for (const [x, s] of [[-40, 1], [190, .55]]) { poly([[x - 150 * s, 62], [x, 62 - 165 * s], [x + 150 * s, 62]], '#f1cd85', INK, 6); poly([[x, 62 - 165 * s], [x + 150 * s, 62], [x + 30 * s, 62]], '#c79650', null, 0); } },
  earth() { g.fillStyle = '#0a0e28'; g.fillRect(-400, -130, 800, 260); ball(0, 10, 88, ['#57b4ff', '#12509e']); ell(-24, -10, 34, 24, '#58b368', null); ell(32, 34, 26, 18, '#58b368', null); },
  tut() { g.fillStyle = '#4a3220'; g.fillRect(-400, -130, 800, 260); for (let i = 0; i < 6; i++) g.strokeStyle = '#6b4a2e', g.lineWidth = 4, g.strokeRect(-400 + i * 140, -130, 140, 90); at(0, 36, () => { poly([[-92, 80], [-76, -70], [-40, -112], [40, -112], [76, -70], [92, 80]], '#ffd23f', INK, 7); for (let i = 0; i < 5; i++) for (const s of [-1, 1]) poly([[s * 56, -62 + i * 30], [s * (82 + i * 1.5), -58 + i * 30]], null, '#2a5ca8', 11, false); ell(0, -24, 50, 62, '#ffdf6e', INK, 6); for (const s of [-1, 1]) { ell(s * 20, -34, 13, 7, '#fff', INK, 5); ell(s * 20, -34, 5, 6, INK, null); } poly([[-14, 10], [14, 10]], null, INK, 6, false); box(-10, 40, 20, 46, 6, '#2a5ca8', INK, 5); }); },
  rome(k) { g.fillStyle = mix('#8fd8ff', '#f08a5a', k); g.fillRect(-400, -130, 800, 260); g.fillStyle = '#86b35a'; g.fillRect(-400, 78, 800, 60); for (let i = 0; i < 6; i++) { const f = k * (30 + 90 * rnd(i + 3)) * (i % 2 ? 1 : .35), x = -225 + i * 90, h = 150 - f; box(x - 17, 78 - h, 34, h, 4, '#f3ead8', INK, 5); if (f < 25) box(x - 27, 62 - h, 54, 18, 4, '#fff8ea', INK, 5); } at(0, -82 + k * 135, () => poly([[-270, 0], [0, -52], [270, 0]], '#f3ead8', INK, 6), 1, k * .16); },
  voy(t) { g.fillStyle = '#0a0e28'; g.fillRect(-400, -130, 800, 260); for (let i = 0; i < 30; i++) ell((rnd(i) - .5) * 700, (rnd(i + 50) - .5) * 250, 2.5, 2.5, '#fff', null); at(0, 10, voyager, lerp(.06, .95, Math.pow(seg(t, tv, tv + 1), 2))); },
  skel(t) { g.fillStyle = '#272c55'; g.fillRect(-400, -130, 800, 260); box(-130, -40, 260, 240, 50, '#4b5285', INK, 6); at(0, 10, () => { box(-34, 62, 68, 60, 18, '#f4f1e4', INK, 6); ell(0, 0, 80, 76, '#f4f1e4', INK, 7); for (const s of [-1, 1]) { ell(s * 31, 0, 22, 25, INK, null); ell(s * 31 + 4, -4, 6, 6, '#ffd23f', null); } poly([[0, 24], [-9, 40], [9, 40]], INK, null, 0); box(-40, 52, 80, 24, 8, '#f4f1e4', INK, 5); for (let i = -2; i < 3; i++) poly([[i * 14, 53], [i * 14, 75]], null, INK, 4, false); g.beginPath(); g.arc(0, -4, 92, Math.PI, 0); paint(null, '#ff5a4e', 14); for (const s of [-1, 1]) box(s * 92 - 18, -26, 36, 58, 14, '#ff5a4e', INK, 6); }, 1, Math.sin(t * 8) * .09); } };
function mirrorView(t) { const st = S('sat', 13), rm = S('rome', 15.5), ur = S('ura', 18); if (t >= tn) return M.skel(t); if (t >= tv + 1) return M.earth(); if (t >= tv - .1) return M.voy(t); if (t >= rm - .1) return M.rome(ease(seg(t, rm + .9, rm + 1.8))); if (t >= st + .6) return M.tut(); if (t >= P[0].t - .3) return M.earth(); return M.pyr(); }
function cabin(t) {
  const j = go(t) * Math.sin(t * 31) * 3; g.save(); g.translate(0, j);
  // mirror
  poly([[540, 300], [540, 400]], null, '#14172e', 26, false); box(170, 385, 740, 275, 70, '#14172e', INK, 8); g.save(); g.beginPath(); g.roundRect(194, 408, 692, 228, 52); g.clip(); g.translate(540, 522); mirrorView(t); g.fillStyle = 'rgba(255,255,255,.10)'; poly([[-300, -130], [-190, -130], [-290, 130], [-400, 130]], 'rgba(255,255,255,.12)', null, 0); g.restore();
  // dashboard
  g.beginPath(); g.moveTo(-40, 1500); g.quadraticCurveTo(540, 1370, 1120, 1500); g.lineTo(1120, 1990); g.lineTo(-40, 1990); g.closePath(); paint('#23284a', INK, 10);
  g.beginPath(); g.moveTo(-40, 1530); g.quadraticCurveTo(540, 1400, 1120, 1530); paint(null, '#3b4275', 12);
  // wheel and hands
  const a = Math.sin(t * 1.9) * .06 * go(t), bones = t >= tn; at(540, 1830, () => { g.beginPath(); g.arc(0, 0, 300, 0, 7); paint(null, INK, 66); paint(null, '#4b5285', 46); box(-250, -26, 500, 52, 24, '#4b5285'); ell(0, 0, 82, 82, '#ffd23f'); text('HONK', 0, 4, 46, INK, { line: 0 });
    for (const s of [-1, 1]) at(s * 262, -150, () => { if (bones) { for (let i = 0; i < 4; i++) { box(-46, -44 + i * 26, 92, 17, 9, '#f4f1e4', INK, 5); } } else { box(-52, -52, 104, 108, 42, '#e8a37a'); for (let i = 1; i < 4; i++) poly([[-30, -52 + i * 27], [44, -52 + i * 27]], null, INK, 5, false); } }, 1, s * .35); }, 1, a); g.restore(); }
function draw(t) { g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; const z = ease(seg(t, tn + 1.5, tn + 1.8)) - ease(seg(t, tn + 2.9, tn + 3.2)); g.save(); g.translate(540, lerp(0, 700, z)); g.scale(1 + .45 * z, 1 + .45 * z); g.translate(-540, lerp(0, -522, z)); space(t); planets(t); road(t); cabin(t); g.restore();
  const [y, era] = lab(year(t));
  const q = t >= tq - .05;
  g.font = '170px Head'; text(`${y} ${era}`, 540, 205, 170, t >= tn && t < ta ? '#ff6b5e' : '#ffd23f');
  const km = Math.min(29.07 * AU, Math.max(0, (year(t) - START) * KMY)) / 1e6; box(330, 1440, 420, 78, 22, '#0b0e22', INK, 8); text(km < 5 ? `${Math.round(km * 1e6).toLocaleString('en-US')} KM` : `${Math.round(km).toLocaleString('en-US')} MILLION KM`, 540, 1482, 42, '#8ff0c0', { line: 0, max: 380 });
  if (t < S('go', 5)) { const h = E_('hook', 3.5) * .68; if (t < h) pop(t, -.15, () => text('DRIVING TO NEPTUNE', 0, 0, 118), 540, 765); else pop(t, h, () => text('THERE YET?', 0, 0, 150, '#ffd23f'), 540, 765); }
  for (const p of P) if (t > p.t && t < p.t + 1.3) pop(t, p.t, () => text({ moon: 'THE MOON', jup: 'JUPITER', sat: 'SATURN', ura: 'URANUS' }[p.k], 0, 0, 130), 540, 770);
  if (t > tv + 1 && t < tn - .1) pop(t, tv + 1, () => text('VOYAGER 2', 0, 0, 120), 540, 770);
  if (t > tq) pop(t, tq, () => text('WHAT’S ON THE RADIO?', 0, 0, 112, '#ffd23f'), 540, 770);
  // captions
  const c = (window.CAPS || []).find(e => t >= e.s && t < e.e); if (c) { const s = c.w.map(w => w.t).join(' ').toUpperCase(); text(s, 540, 1235, 92, '#fff', { max: 900 }); }
  text('100 km/h, no stops, planets lined up, shortest route', 540, 300, 34, 'rgba(255,255,255,.85)', { line: 6 });
}
