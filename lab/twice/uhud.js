// Uhud, Sahih al-Bukhari 3039: the viewer has to choose before seeing the outcome. No people are drawn, only bows,
// banners, tents, birds and dust.
const T = window.TL, s_ = k => T[k].start, e_ = k => T[k].end, tc = s_('choose'), tw = s_('went'), tt = s_('turn'), tf = s_('forgive'), tq = s_('q');
window.DUR = T.q.end + .9;
window.CUES = [{ t: .02, kind: 'hit', level: -12 }, { t: s_('hill') + .6, kind: 'sweep', dur: .7, level: -16 }, { t: s_('win'), kind: 'whoosh', dur: .6, level: -12 }, { t: tc, kind: 'hit', level: -12 }, ...[0, .45, .9, 1.35].map(d => ({ t: e_('choose') + .1 + d, kind: 'tick', level: -14 })), { t: tw, kind: 'whoosh', dur: .5, level: -13 }, { t: tt + .1, kind: 'hit', level: -8 }, { t: tf, kind: 'chime', level: -20 }, { t: tq, kind: 'blip', pitch: 520 }];
const BOWS = Array.from({ length: 50 }, (_, i) => { const row = Math.floor(i / 10), c = i % 10; return { x: (c - 4.5) * (58 + row * 13) + (row % 2) * 26, y: -245 + row * 40 + Math.pow((c - 4.5) / 4.5, 2) * 44, go: i % 5 !== 2, d: rnd(i) * 1.5, s: .8 + row * .07 }; });
function bow(s) { g.save(); g.scale(s, s); ell(0, 6, 22, 7, 'rgba(60,20,0,.3)', null); g.beginPath(); g.moveTo(-8, 0); g.quadraticCurveTo(34, -52, -8, -104); paint(null, INK, 13); paint(null, '#7a3f1c', 7); poly([[-8, 0], [-8, -104]], null, '#fff6df', 3, false); poly([[-30, -52], [22, -52]], null, INK, 5, false); poly([[22, -60], [38, -52], [22, -44]], '#e8e2d2', INK, 3); g.restore(); }
function tent(x, y, s, c) { at(x, y, () => { poly([[-70, 0], [0, -78], [70, 0]], c, INK, 6); poly([[-16, 0], [0, -44], [16, 0]], '#3b2418', null, 0); }, s); }
function flag(x, y, s, c, t) { at(x, y, () => { poly([[0, 0], [0, -120]], null, INK, 8, false); const w = Math.sin(t * 7 + x) * 9; g.beginPath(); g.moveTo(0, -120); g.quadraticCurveTo(40, -132 + w, 78, -112 + w); g.lineTo(78, -68 + w); g.quadraticCurveTo(40, -86 + w, 0, -72); g.closePath(); paint(c, INK, 6); }, s); }
function dust(x, y, k, seed) { for (let i = 0; i < 14; i++) ell(x + (rnd(seed + i) - .5) * 330 * k, y - rnd(seed + i + 30) * 80 * k, 26 + 48 * rnd(seed + i + 60), 20 + 34 * rnd(seed + i + 60), `rgba(236,196,140,${.5 * (1 - Math.abs(k - .5))})`, null); }
// camera: in the battle first, back to the hill, then wherever the story looks
const CAM = [[0, 600, 985, 1.9], [T.hook.end * .55, 600, 985, 1.7], [T.hook.end, 540, 900, 1], [s_('order'), 540, 930, 1.06], [s_('order') + 2, 480, 900, 1.18], [e_('order'), 470, 890, 1.24], [s_('win') + .9, 690, 950, 1.16], [s_('booty') - .1, 700, 960, 1.2], [s_('booty') + .7, 690, 1060, 1.45], [tc - .1, 690, 1060, 1.55], [tc + .4, 540, 930, 1.03], [tw, 540, 960, 1.14], [tw + .7, 560, 1040, 1.16], [tt, 560, 1060, 1.22], [tt + 1.1, 540, 1030, 1.08], [tf, 540, 1060, 1.12], [tf + 1.6, 540, 1230, 1.3], [T.q.end + .9, 540, 1240, 1.4]];
function cam(t) { for (let i = 1; i < CAM.length; i++) if (t <= CAM[i][0]) { const a = CAM[i - 1], b = CAM[i], k = ease(seg(t, a[0], b[0])); return [1, 2, 3].map(j => lerp(a[j], b[j], k)); } return CAM[CAM.length - 1].slice(1); }
function arrows(t) { const a = 1 - seg(t, s_('win') + .2, s_('win') + .9); if (a > 0) for (let i = 0; i < 16; i++) { const u = t * .85 + i / 16 + .3 * rnd(i), k = u % 1, x0 = 200 + rnd(i) * 600, x1 = 560 + rnd(i + 40) * 440, pt = q => [lerp(x0, x1, q), lerp(1200, 930, q) - Math.sin(q * Math.PI) * (330 + 90 * rnd(i + 9))], [x, y] = pt(k), [x2, y2] = pt(k + .01); at(x, y, () => { poly([[-46, 0], [26, 0]], null, INK, 8, false); poly([[22, -9], [44, 0], [22, 9]], '#e8e2d2', INK, 4); poly([[-46, 0], [-60, -11]], null, '#fff6df', 5, false); poly([[-46, 0], [-60, 11]], null, '#fff6df', 5, false); }, .8, Math.atan2(y2 - y, x2 - x), a); } }
function draw(t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; const dark = ease(seg(t, tt, tt + .5)) * (1 - .55 * ease(seg(t, tf, tf + 1)));
  g.save(); const [cx, cy, z] = cam(t), fight = 1 - seg(t, s_('win'), s_('win') + .4), sh = t > tt && t < tt + .4 ? Math.sin(t * 85) * 14 : 0; g.translate(540 + sh, 900); g.scale(z, z); g.translate(-cx, -cy);
  const sky = g.createLinearGradient(0, 0, 0, 800); sky.addColorStop(0, '#f2a65a'); sky.addColorStop(1, '#ffe2ab'); g.fillStyle = sky; g.fillRect(-200, -200, 1500, 1100); ell(820, 500 + 260 * seg(t, s_('hill'), tc), 78, 78, '#fff3c9', null);
  poly([[-200, 800], [-60, 600], [90, 660], [250, 480], [400, 590], [560, 450], [730, 600], [880, 520], [1030, 640], [1300, 560], [1300, 900], [-200, 900]], '#a8482f', INK, 8); poly([[250, 480], [400, 590], [360, 780], [190, 760]], 'rgba(60,10,10,.2)', null, 0); poly([[560, 450], [730, 600], [700, 790], [520, 770]], 'rgba(60,10,10,.2)', null, 0);
  g.fillStyle = '#eab676'; g.fillRect(-200, 800, 1500, 1400); g.fillStyle = INK; g.fillRect(-200, 796, 1500, 7); for (let i = 0; i < 40; i++) ell(rnd(i) * 1080, 850 + rnd(i + 70) * 900, 9 + 12 * rnd(i + 9), 5, 'rgba(120,70,30,.35)', null);
  // the enemy camp (red banners) pulls back, then comes again
  const run = ease(seg(t, s_('win'), s_('win') + 1.6)), ret = ease(seg(t, tt, tt + 1.1)); const ex = run * (1 - ret) * 620, ey = ret * 120;
  tent(740, 905, .9, '#d9c19a'); tent(880, 930, 1.1, '#c9ab7d'); tent(620, 890, .7, '#d9c19a');
  for (let i = 0; i < 9; i++) flag(lerp(470 + i * 62 + ex + Math.sin(t * 3.1 + i) * 26 * fight, 90 + i * 108, ret), lerp(930 + (i % 3) * 34, 1105 + (i % 3) * 28, ret) - Math.abs(Math.sin(t * 9 + i)) * 16 * (run > 0 && run < 1 || ret > 0 ? 1 : fight), lerp(.78, 1.05, ret), '#c8372d', t);
  for (let i = 0; i < 7; i++) flag(60 + i * 58 + run * (1 - ret) * 230 - ret * 40 + Math.sin(t * 3.4 + i * 2) * 26 * fight, 955 + (i % 3) * 34 - Math.abs(Math.sin(t * 8 + i)) * 14 * fight, .78, '#1f8a5b', t);
  if (fight > 0) for (let i = 0; i < 3; i++) { const k = (t * .7 + i / 3) % 1; dust(430 + i * 90, 1010, Math.max(.05, k), 50 + i * 7); }
  if (run > 0 && run < 1) dust(650 + run * 400, 1000, run, 3); if (ret > 0 && ret < 1) dust(600, 1060, ret, 9);
  // booty left behind
  const b = ease(seg(t, s_('booty') - .2, s_('booty') + .4)); for (const [x, y, k] of [[560, 1075, 1], [690, 1095, 1.1], [820, 1070, .9]]) at(x, y, () => { g.shadowColor = '#ffd23f'; g.shadowBlur = 40; box(-40, -40, 80, 46, 8, '#8a5a2b', INK, 6); g.shadowBlur = 0; ell(0, -42, 34, 13, '#ffd23f', INK, 5); }, k * Math.max(.01, b), 0, b);
  // birds over the battlefield, while the order is spoken
  const bd = seg(t, s_('order') + 2, s_('order') + 2.6) * (1 - seg(t, s_('win') + .2, s_('win') + .9)); for (let i = 0; i < 9; i++) { const a = t * 1.2 + i * .7, f = Math.sin(t * 13 + i) * 22; at(430 + Math.cos(a) * 270, 760 + Math.sin(a) * 78 - i * 8, () => { g.beginPath(); g.moveTo(-46, -f); g.quadraticCurveTo(-18, -16, 0, 6); g.quadraticCurveTo(18, -16, 46, -f); paint(null, INK, 12); }, .9, 0, bd); }
  // the hill with fifty bows
  g.beginPath(); g.moveTo(-160, 1720); g.bezierCurveTo(30, 1230, 260, 1170, 540, 1165); g.bezierCurveTo(820, 1170, 1050, 1230, 1240, 1720); g.lineTo(1240, 2300); g.lineTo(-160, 2300); g.closePath(); paint('#9c6a3e'); for (let i = 0; i < 26; i++) ell(80 + rnd(i + 5) * 920, 1330 + rnd(i + 90) * 560, 26 + 30 * rnd(i), 13 + 10 * rnd(i), 'rgba(70,35,15,.35)', null);
  for (const q of BOWS) { const k = q.go ? ease(seg(t, tw + q.d * .7, tw + q.d * .7 + 1.3)) : 0; const x = 540 + q.x, y = 1480 + q.y, hop = Math.abs(Math.sin(k * 22)) * 14 * (k > 0 && k < 1 ? 1 : 0); at(lerp(x, 590 + q.x * .95, k), lerp(y, 1085 + rnd(q.x) * 80, k) - hop, () => bow(q.s * 1.05), lerp(1, .62, k), 0, ease(seg(t, -1, 0)) * (1 - seg(t, tt + .3, tt + 1) * (q.go ? 1 : 0))); }
  arrows(t);
  if (dark > 0) { g.fillStyle = `rgba(35,8,20,${.62 * dark})`; g.fillRect(-300, -300, 1700, 2600); } g.restore();
  // words
  if (t < s_('hill')) { const h = T.hook.end; if (t < h * .36) pop(t, -.15, () => text('YOU’RE WINNING.', 0, 0, 165, '#7be0a0'), 540, 270); else { pop(t, h * .36, () => text('ORDER: DON’T MOVE', 0, 0, 135, '#ffd23f'), 540, 235); pop(t, h * .72, () => text('WOULD YOU STAY?', 0, 0, 125), 540, 385); } }
  else if (t < s_('order')) { pop(t, s_('hill'), () => text('50 ARCHERS', 0, 0, 160, '#ffd23f'), 540, 270); }
  else if (t < s_('win')) { pop(t, s_('order'), () => text('THE ORDER', 0, 0, 130, '#ffd23f'), 540, 210); text('“till I send for you”', 540, 330, 66); }
  else if (t < s_('booty')) pop(t, s_('win') + .4, () => text('VICTORY?', 0, 0, 170, '#7be0a0'), 540, 270);
  else if (t < tc) pop(t, s_('booty') + .5, () => text('“THE BOOTY!”', 0, 0, 150, '#ffd23f'), 540, 270);
  else if (t < tw) { text('CHOOSE NOW', 540, 225, 140); const n = 1 - seg(t, tc + .8, tw); box(190, 330, 700, 30, 15, '#3b2418', INK, 6); box(190, 330, Math.max(30, 700 * n), 30, 15, '#ffd23f', null); const pu = 1 + .04 * Math.sin(t * 12); pop(t, tc, () => at(0, 0, () => { box(-210, -80, 420, 160, 34, '#1f8a5b', INK, 10); text('STAY', 0, 4, 112); }, pu), 285, 520); pop(t, tc + .25, () => at(0, 0, () => { box(-210, -80, 420, 160, 34, '#c8372d', INK, 10); text('GO', 0, 4, 112); }, 2 - pu), 795, 520); }
  else if (t < tt) pop(t, tw, () => text('MANY WENT', 0, 0, 150, '#ffd23f'), 540, 270);
  else if (t < tf) { pop(t, tt, () => text('THE BATTLE TURNED', 0, 0, 120, '#ff8a78'), 540, 225); }
  else if (t < tq) { text('“He has already forgiven you”', 540, 235, 78); text('QURAN 3:152', 540, 340, 60, '#ffd23f'); }
  else { pop(t, tq, () => text('STAY OR GO?', 0, 0, 150, '#ffd23f'), 540, 230); pop(t, tq + .5, () => text('BE HONEST IN THE COMMENTS', 0, 0, 74), 540, 355); }
  if (t > s_('order') && t < tf && !(t > tc && t < tw)) text('Sahih al-Bukhari 3039', 540, 425, 46, '#fff', { line: 9 });
  const c = (window.CAPS || []).find(e => t >= e.s && t < e.e); if (c && t > s_('hill') && !(t > tc && t < tt) && t < tq) text(c.w.map(w => w.t).join(' ').toUpperCase(), 540, 1545, 92, '#fff', { max: 900 });
}
