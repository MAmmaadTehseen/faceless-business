// lab/puzzle/race_kit.js: shared by the race scenes (race_out, race_duel, race_stack, race_life): the run clock, the
// counter, tiny speech bubbles, the fans with commenter name tags, place badges, the trophy, confetti and the end card.
// window.P comes from race.py: {title, twist, question, names, T0, T1, TF, TE, bg, counter, c0, c1, ...}
const P = window.P, RUN = P.T1 - P.T0;
const U = t => clamp((t - P.T0) / RUN);
const tOf = u => P.T0 + u * RUN;
function atU(pts, u) { for (let i = 1; i < pts.length; i++) { const [u0, p0] = pts[i - 1], [u1, p1] = pts[i]; if (u <= u1) return p0 + (p1 - p0) * clamp((u - u0) / ((u1 - u0) || 1)); } return pts[pts.length - 1][1]; }
const FANS = [
  { kind: 'person', skin: '#F0C29E', hair: '#7A4A2A', style: 'short', shirt: '#5FCF6B' },
  { kind: 'person', skin: '#A9714E', hair: '#1E1410', style: 'pony', shirt: '#FFD23F' },
  { kind: 'person', skin: '#E3B08E', hair: '#D8452F', style: 'spiky', shirt: '#4AA8FF' },
  { kind: 'person', skin: '#C98E6A', hair: '#2B1B14', style: 'bun', shirt: '#FF8A3D' },
];
FANS.forEach((f, i) => { CAST['fan' + i] = { ...f, name: 'FAN' }; });
// an older look for the life timeline: grey hair and glasses on people, a greyer coat on pets
for (const k of Object.keys(CAST)) { const c = CAST[k]; if (k.startsWith('fan')) continue;
  CAST[k + '_old'] = c.kind === 'person' ? { ...c, hair: c.hair ? '#D9DCE1' : null, glasses: true, beanie: c.beanie ? '#C9B27A' : c.beanie }
    : { ...c, body: mix(c.body, '#C8C8C8', .45), dark: mix(c.dark, '#9A9A9A', .5) }; }
function bg(t, top, bot) { const gr = g.createLinearGradient(0, 0, 0, H); gr.addColorStop(0, top); gr.addColorStop(1, bot); g.fillStyle = gr; g.fillRect(0, 0, W, H);
  g.globalAlpha = .07; for (let i = 0; i < 14; i++) ell(rnd(i + P.seed) * W, rnd(i * 3.1 + P.seed) * H, 60 + rnd(i * 7) * 90, 60 + rnd(i * 7) * 90, '#fff', null); g.globalAlpha = 1; }
function counterBox(label, value, x = 540, y = 296) { box(x - 220, y - 58, 440, 116, 34, 'rgba(0,0,0,.5)', INK, 8); text(label, x - 105, y + 2, 66, '#ffd23f', { max: 190 }); text(String(value), x + 100, y + 2, 98, '#fff', { max: 210 }); }
const counterAt = t => Math.round(lerp(P.c0, P.c1, U(t)));
// title at full size from the very first frame; the twist line takes its place when the race is decided
function raceHeader(t) {
  if (t < P.T1 + .1) return text(P.title, 540, 150, 108, '#fff', { max: 1010 });
  at(540, 150, () => text(P.twist, 0, 0, 108, '#ffd23f', { max: 1010 }), lerp(.5, 1, back(seg(t, P.T1 + .1, P.T1 + .4))));
}
// a tiny speech bubble over a head at hx, hy; side +1 opens to the right
function bubble(t, t0, s, hx, hy, side = 1, dur = 2.5, dy = -118, dx = 24) {
  if (t < t0 || t > t0 + dur) return;
  g.save(); g.font = '46px Head'; const w = Math.min(560, g.measureText(s).width + 50), h = 78; g.restore();
  const cx = clamp(hx + side * (w / 2 + dx), w / 2 + 14, W - w / 2 - 14), cy = hy + dy;
  const k = back(seg(t, t0, t0 + .22)), a = 1 - seg(t, t0 + dur - .25, t0 + dur);
  at(cx, cy, () => { const tx = clamp(hx - cx, -w / 2 + 26, w / 2 - 26);
    const e = dy > 0 ? -1 : 1;   // the tail points at the head: down when the bubble is above it, up when below
    poly([[tx - 16, e * (h / 2 - 6)], [tx + 16, e * (h / 2 - 6)], [tx * .9 + (hx - cx) * .1, e * (h / 2 + 34)]], '#fff', INK, 7);
    box(-w / 2, -h / 2, w, h, 34, '#fff', INK, 7); poly([[tx - 13, e * (h / 2 - 4)], [tx + 13, e * (h / 2 - 4)]], null, '#fff', 9, false);
    text(s, 0, 3, 46, INK, { line: 0, max: w - 36 }); }, lerp(.55, 1, k), 0, a);
}
const talkingAt = (t, bubs) => bubs.some(([t0]) => t >= t0 && t <= t0 + 1.2) ? Math.abs(Math.sin(t * 15)) * .7 : 0;
function pill(s, x, y, size = 42, fill = '#ffd23f', bgc = 'rgba(20,16,30,.82)') {
  g.save(); g.font = `${size}px Head`; const w = Math.min(470, g.measureText(s).width + 40); g.restore();
  box(x - w / 2, y - size * .62, w, size * 1.24, size * .62, bgc, INK, 6); text(s, x, y + 2, size, fill, { line: 0, max: w - 26 });
}
// the fans: commenters' names on tags (owner 2026-12-23: "your comment adds a player"), "YOU?" on the empty ones
function crowd(t, y = 1610, cheer = 0) {
  for (let i = 0; i < 4; i++) { const x = 165 + i * 250, hop = cheer ? Math.abs(Math.sin(t * 9 + i * 1.3)) * 26 * cheer : Math.abs(Math.sin(t * 2.2 + i)) * 6;
    at(x, y - hop, () => bust('fan' + i, { smile: .2, mouth: cheer ? .5 + .4 * Math.abs(Math.sin(t * 9 + i)) : 0, ly: -2 }), .24);
    const nm = P.names[i]; pill(nm ? '@' + nm : 'YOU?', x, y - 96 - hop, nm ? 34 : 38, nm ? '#fff' : '#ffd23f', nm ? 'rgba(63,127,224,.92)' : 'rgba(20,16,30,.82)'); }
}
function medal(x, y, rank, s = 1) { const col = ['#ffd23f', '#d9dde3', '#e0965a', '#9aa3b5'][rank] || '#9aa3b5';
  at(x, y, () => { poly([[-26, -70], [-6, -20], [6, -20], [26, -70]], '#e8445a', INK, 6); ell(0, 0, 50, 50, col, INK, 8); text(['1ST', '2ND', '3RD', '4TH'][rank], 0, 3, 38, INK, { line: 0 }); }, s); }
function trophy(x, y, s = 1) { at(x, y, () => { g.beginPath(); g.arc(-62, -46, 30, Math.PI * .5, Math.PI * 1.5); paint(null, INK, 14); g.beginPath(); g.arc(62, -46, 30, -Math.PI * .5, Math.PI * .5); paint(null, INK, 14);
  g.beginPath(); g.arc(-62, -46, 30, Math.PI * .5, Math.PI * 1.5); paint(null, '#ffd23f', 7); g.beginPath(); g.arc(62, -46, 30, -Math.PI * .5, Math.PI * .5); paint(null, '#ffd23f', 7);
  poly([[-66, -90], [66, -90], [44, 6], [-44, 6]], '#ffd23f', INK, 8); box(-14, 4, 28, 34, 6, '#e0b020', INK, 6); box(-48, 36, 96, 26, 8, '#8a5a2b', INK, 7); text('1', 0, -42, 56, '#fff', { line: 9 }); }, s); }
function confetti(t, t0, x, y, n = 26) { if (t < t0 || t > t0 + 2.4) return; const k = t - t0; const cols = ['#ffd23f', '#e8445a', '#4aa8ff', '#5fcf6b', '#fff'];
  for (let i = 0; i < n; i++) { const a = rnd(i + t0) * 6.28, v = 300 + rnd(i * 2.7) * 500; at(x + Math.cos(a) * v * k, y + Math.sin(a) * v * k * .6 + 520 * k * k, () => box(-9, -5, 18, 10, 3, cols[i % 5], null, 0), 1, k * 7 + i, 1 - seg(t, t0 + 1.6, t0 + 2.4)); } }
function zzz(t, x, y) { for (let i = 0; i < 3; i++) { const k = ((t * .7 + i / 3) % 1); text('Z', x + k * 50 + i * 8, y - k * 110, 34 + 26 * k, '#fff', { line: 7 }); } }
function sweat(t, x, y) { const k = (t * 1.5) % 1; at(x, y + k * 40, () => { g.beginPath(); g.moveTo(0, -18); g.quadraticCurveTo(14, 4, 0, 12); g.quadraticCurveTo(-14, 4, 0, -18); paint('#8fd3ff', INK, 5); }, 1, 0, 1 - k); }
function keyIcon(x, y, s = 1, r = 0) { at(x, y, () => { ell(-30, 0, 22, 22, null, INK, 16); ell(-30, 0, 22, 22, null, '#ffd23f', 8); box(-10, -8, 70, 16, 6, '#ffd23f', INK, 5); box(40, 6, 12, 18, 3, '#ffd23f', INK, 4); box(22, 6, 10, 14, 3, '#ffd23f', INK, 4); }, s, r); }
// end card: winner big with the trophy, the question, the call to comment, the fans cheering
function raceEnd(t, who, sub) {
  const T = P.TF, s = lerp(.6, 1, back(seg(t, T, T + .3)));
  bg(t, P.bg[0], P.bg[1]);
  pop(t, T, () => text(P.question, 0, 0, 112, '#fff', { max: 1010 }), 540, 200);
  if (sub) pop(t, T + .1, () => text(sub, 0, 0, 70, '#ffd23f', { max: 980 }), 540, 330);
  at(540, 760, () => bust(who, { mouth: .25 + .25 * Math.abs(Math.sin(t * 6)), smile: .25, ly: 2 }), 1.05 * s);
  if (t > T + .3) trophy(820, 640, .95 * back(seg(t, T + .3, T + .55)));
  pop(t, T + .55, () => { box(-470, -112, 940, 224, 44, '#e8445a', INK, 9); text('COMMENT TO JOIN', 0, -46, 88, '#fff', { max: 880 }); text('THE NEXT RACE!', 0, 52, 88, '#ffd23f', { max: 880 }); }, 540, 1300);
  crowd(t, 1640, 1);
  confetti(t, T + .3, 540, 560, 34);
}
// sound cues shared by the scenes
function clockTicks(c0, c1, every = 1) { const cues = []; let last = -1; for (let v = c0; v <= c1; v += every) { const tt = P.T0 + (v - c0) / ((c1 - c0) || 1) * RUN; if (tt - last > .3) { cues.push({ t: tt, kind: 'tick', level: -31 }); last = tt; } } return cues; }
