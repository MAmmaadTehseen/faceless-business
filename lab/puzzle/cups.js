// lab/puzzle/cups.js: "Keep your eyes on the <item>". A fair cup game you can follow; meanwhile several things in the room
// change in plain sight (change blindness), the last one being the dealer. Everything comes from window.P (make.py):
// P.n cups, P.item, P.start (the cup with the item), P.swaps [[slot, slot]...], P.T1 (shuffle ends),
// P.changes {key: [t0, t1]} incl. 'dealer', P.dealer [before, after] cast keys, P.paint, P.lamp, P.wall.
const P = window.P, N = P.n, GAP = N === 5 ? 192 : 236, CX = i => 540 + (i - (N - 1) / 2) * GAP, CY = 1330, T0 = 1.75, T1 = P.T1;
const durs = P.swaps.map((_, i) => i > P.swaps.length - 4 ? .62 : lerp(.74, .42, Math.min(1, i / 9)));
const tot = durs.reduce((a, b) => a + b), K = (T1 - T0) / tot; let acc = T0;
const SW = P.swaps.map((s, i) => { const a = acc; acc += durs[i] * K; return { a: s[0], b: s[1], t0: a, t1: acc }; });
function slots(t) { // cup id -> {x, z}; at_[slot] = cup id
  const at_ = [...Array(N).keys()], pos = {};
  for (const s of SW) { if (t >= s.t1) { [at_[s.a], at_[s.b]] = [at_[s.b], at_[s.a]]; continue; }
    if (t >= s.t0) { const k = ease(seg(t, s.t0, s.t1)), z = Math.sin(k * Math.PI);
      pos[at_[s.a]] = { x: lerp(CX(s.a), CX(s.b), k), z: z }; pos[at_[s.b]] = { x: lerp(CX(s.b), CX(s.a), k), z: -z }; }
    break; }
  at_.forEach((c, i) => pos[c] = pos[c] || { x: CX(i), z: 0 });
  return { pos, slot: c => at_.indexOf(c) }; }
const ITEM = P.start, FINAL = slots(99).slot(ITEM), TA = T1 + .1, TR = T1 + 1.75, TZ = T1 + 2.85, TE = T1 + 4.85;
window.DUR = Math.max(TE + 2.4, (window.AUDIO_END || 0) + .5);
window.ANSWER = { cup: FINAL + 1, changes: Object.keys(P.changes).length };
window.KEY = [[.5, 'first second'], [T0 + .3, 'shuffle starts'], ...Object.entries(P.changes).flatMap(([k, [a, b]]) => [[a - .05, k + ' before'], [b + .05, k + ' after']]),
  [TA + .5, 'which cup'], [TR + .3, 'reveal'], [TZ + .6, 'dealer'], [TE + .8, 'end']];
window.CUES = [...SW.map((s, i) => ({ t: (s.t0 + s.t1) / 2, kind: 'whoosh', seed: i, dur: .2, level: -15 })), { t: .05, kind: 'chime' }, { t: 1.45, kind: 'hit', level: -14 },
  { t: TA, kind: 'blip', pitch: 660 }, { t: TA + 1, kind: 'blip', pitch: 660 }, { t: TR, kind: 'chime', level: -15 }, { t: TZ, kind: 'sweep', dur: .5 }, { t: TZ + .35, kind: 'hit', level: -9 },
  { t: TE, kind: 'blip', pitch: 990 }, { t: TE + .5, kind: 'rewind', dur: 1.2, level: -16 }];
const ch = (t, k) => P.changes[k] ? ease(seg(t, ...P.changes[k])) : 0;
const ITEMS = {
  bone() { g.beginPath(); g.roundRect(-46, -14, 92, 28, 12); for (const [x, y] of [[-48, -16], [-48, 16], [48, -16], [48, 16]]) { g.moveTo(x + 21, y); g.arc(x, y, 21, 0, 7); }
    g.strokeStyle = INK; g.lineWidth = 14; g.stroke(); g.shadowBlur = 0; g.fillStyle = '#ffd23f'; g.fill(); },
  fish() { poly([[40, 0], [80, -32], [80, 32]], '#ff8a3d', INK, 7); g.shadowBlur = 0; ell(-8, 0, 56, 34, '#ff8a3d', INK, 8); ell(-34, -8, 8, 8, INK, null); },
  star() { const p = []; for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, r = i % 2 ? 26 : 58; p.push([Math.cos(a) * r, Math.sin(a) * r]); } poly(p, '#ffd23f', INK, 8); },
  ball() { ell(0, 0, 46, 46, '#ff5a5a', INK, 8); g.shadowBlur = 0; g.save(); g.beginPath(); g.ellipse(0, 0, 46, 46, 0, 0, 7); g.clip(); g.fillStyle = '#fff'; g.fillRect(-50, 4, 100, 50); g.restore(); ell(0, 0, 46, 46, null, INK, 8); poly([[-46, 4], [46, 4]], null, INK, 7, false); ell(0, 4, 13, 13, '#fff', INK, 6); },
  cookie() { ell(0, 0, 50, 46, '#d99a52', INK, 8); g.shadowBlur = 0; for (const [x, y] of [[-18, -12], [14, -18], [20, 12], [-10, 16], [-26, 6]]) ell(x, y, 8, 7, '#5a3418', null); },
};
const NAMES = { bone: 'BONE', fish: 'FISH', star: 'STAR', ball: 'BALL', cookie: 'COOKIE' };
function item(s = 1) { at(0, 0, () => { g.shadowColor = '#ffcf33'; g.shadowBlur = 50; ITEMS[P.item](); g.shadowBlur = 0; }, s); }
function cup(hot) { ell(0, 4, 88, 22, 'rgba(0,0,0,.28)', null);
  poly([[-58, -178], [58, -178], [82, -4], [-82, -4]], hot ? '#ff5a4e' : '#e8443a'); g.save(); g.beginPath(); g.moveTo(-58, -178); g.lineTo(58, -178); g.lineTo(82, -4); g.lineTo(-82, -4); g.clip();
  g.fillStyle = 'rgba(255,255,255,.25)'; g.fillRect(-52, -180, 26, 190); g.fillStyle = 'rgba(60,0,20,.22)'; g.fillRect(34, -180, 60, 190); g.fillStyle = '#fff3dc'; g.fillRect(-90, -78, 180, 26); g.restore();
  poly([[-58, -178], [58, -178], [82, -4], [-82, -4]], null); ell(0, -178, 58, 14, '#ff8a78'); box(-90, -18, 180, 20, 10, '#ff6b5e'); }
const PAINT = {
  fish() { ell(-12, 0, 56, 34, '#ff8a3d', INK, 6); poly([[38, 0], [78, -30], [78, 30]], '#ff8a3d', INK, 6); ell(-40, -8, 6, 6, INK, null); },
  paw() { ell(0, 18, 34, 28, '#4b5a86', INK, 6); for (const a of [-42, -15, 15, 42]) ell(a, -22 - (Math.abs(a) < 20 ? 14 : 0), 12, 16, '#4b5a86', INK, 6); },
  sun() { for (let i = 0; i < 8; i++) at(0, 0, () => poly([[0, -46], [0, -68]], null, '#ff9a1f', 9, false), 1, i * Math.PI / 4); ell(0, 0, 36, 36, '#ffc531', INK, 6); },
  heart() { g.beginPath(); g.moveTo(0, 40); g.bezierCurveTo(-70, -6, -36, -60, 0, -26); g.bezierCurveTo(36, -60, 70, -6, 0, 40); paint('#e8445a', INK, 6); },
  boat() { poly([[-62, 4], [62, 4], [40, 34], [-40, 34]], '#3f7fe0', INK, 6); poly([[0, 4], [0, -54]], null, INK, 6, false); poly([[4, -50], [46, -2], [4, -2]], '#fff', INK, 5); },
  tree() { box(-10, 0, 20, 40, 4, '#8a5a2b', INK, 5); ell(0, -22, 44, 36, '#4fbf5b', INK, 6); },
};
function room(t) {
  const w = ch(t, 'wall'); g.fillStyle = mix(P.wall[0], P.wall[1], w); g.fillRect(0, -120, W, H);
  g.globalAlpha = .12; g.fillStyle = '#fff'; for (let i = 0; i < 9; i++) g.fillRect(i * 135, -120, 66, 1270); g.globalAlpha = 1;
  const n = ch(t, 'window'); box(50, 560, 250, 300, 18, mix('#8fd8ff', '#16204f', n)); g.save(); g.beginPath(); g.roundRect(54, 564, 242, 292, 14); g.clip();
  ell(175, lerp(650, 950, n), 48, 48, '#ffe066', null); ell(190, lerp(430, 655, n), 42, 42, '#f5f2dc', null); ell(208, lerp(420, 645, n), 36, 36, mix('#8fd8ff', '#16204f', n), null);
  ell(90, 860, 130, 70, mix('#5fbf62', '#1d4a44', n), null); ell(260, 870, 120, 80, mix('#4aa850', '#173c3a', n), null); g.restore(); box(50, 560, 250, 300, 18, null, '#fff3dc', 16); poly([[175, 560], [175, 860]], null, '#fff3dc', 12, false); poly([[50, 710], [300, 710]], null, '#fff3dc', 12, false);
  const p = ch(t, 'paint'); box(785, 560, 240, 200, 10, '#f7e8cc', '#8a5a2b', 18);
  at(905, 660, PAINT[P.paint[0]], 1, 0, 1 - p); at(905, 660, PAINT[P.paint[1]], 1, 0, p);
  // wall clock above the window: 3 o'clock becomes 9 o'clock
  const c = ch(t, 'clock'); at(175, 430, () => { ell(0, 0, 70, 70, '#fff8ea', INK, 9); for (let i = 0; i < 12; i++) at(0, 0, () => poly([[0, -56], [0, -48]], null, INK, 6, false), 1, i * Math.PI / 6);
    at(0, 0, () => poly([[0, 8], [0, -46]], null, INK, 9, false), 1, lerp(Math.PI / 2, -Math.PI / 2, c)); poly([[0, 8], [0, -36]], null, '#e8443a', 7, false); ell(0, 0, 8, 8, INK, null); });
  const l = ch(t, 'lamp'), lc = mix(P.lamp[0], P.lamp[1], l); poly([[540, -120], [540, 330]], null, INK, 10, false); const gr = g.createRadialGradient(540, 420, 20, 540, 420, 520); gr.addColorStop(0, 'rgba(255,240,190,.5)'); gr.addColorStop(1, 'rgba(255,240,190,0)'); g.fillStyle = gr; g.fillRect(0, 0, W, 1100); ell(540, 452, 34, 30, '#fff6c8', INK, 6); poly([[470, 330], [610, 330], [690, 446], [390, 446]], lc);
}
function plant(t) { const p = ch(t, 'plant'); const sway = Math.sin(t * 1.7) * .03;
  at(958, 1080, () => { at(0, 0, () => { for (const a of [-.8, -.35, 0, .35, .8]) at(0, -90, () => ell(0, -78, 26, 92, '#4fbf5b'), 1, a + sway); }, Math.max(.001, 1 - p)); at(0, 0, () => { box(-40, -240, 80, 170, 40, '#2f9e62'); box(-88, -190, 34, 80, 17, '#2f9e62'); box(54, -215, 34, 90, 17, '#2f9e62'); poly([[-70, -118], [-30, -118]], null, '#2f9e62', 26, false); poly([[30, -135], [70, -135]], null, '#2f9e62', 26, false); for (let i = 0; i < 4; i++) poly([[-10, -215 + i * 34], [10, -205 + i * 34]], null, '#d9ffd9', 5, false); }, Math.max(.001, p));
    poly([[-74, -84], [74, -84], [54, 26], [-54, 26]], '#d9743a'); }); }
function draw(t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
  const z = ease(seg(t, TZ - .05, TZ + .35)) - ease(seg(t, TE - .4, TE - .05)), sh = t > TZ + .35 && t < TZ + .6 ? Math.sin(t * 90) * 12 : 0;
  g.translate(W / 2 + sh, lerp(0, 960, z)); g.scale(1 + .75 * z, 1 + .75 * z); g.translate(-W / 2, lerp(95, -850, z));
  room(t); const Q = slots(t), bx = Q.pos[ITEM].x;
  // the dealer ducks under the table and comes back as someone else
  const dc = P.changes.dealer || [99, 100], d = seg(t, ...dc), down = d <= 0 || d >= 1 ? 0 : Math.sin(Math.PI * d), who = d >= .5 ? P.dealer[1] : P.dealer[0];
  const lx = clamp((bx - 540) / 22, -17, 17), look = t > TR + .6 ? [0, 0] : [lx, 17], bl = t < TZ && (t % 2.9) > 2.78 ? 1 : 0, bob = Math.sin(t * 5) * 6;
  at(540, 800 + ease(down) * 520 + bob, () => bust(who, { lx: look[0], ly: look[1], blink: bl, mouth: t < 1.6 ? .7 : 0, smile: t > TZ ? .3 : .12 }), CAST[who].kind === 'person' ? 1.08 : 1);
  plant(t);
  const tc = ch(t, 'table'), top = mix('#c98a4b', '#4f86d8', tc), front = mix('#8f5a28', '#2f5aa0', tc);
  g.fillStyle = INK; g.fillRect(-200, 1092, W + 400, 8); g.fillStyle = top; g.fillRect(-200, 1100, W + 400, 330); g.fillStyle = 'rgba(0,0,0,.08)'; for (let i = 0; i < 4; i++) g.fillRect(-200, 1170 + i * 78, W + 400, 5); g.fillStyle = front; g.fillRect(-200, 1430, W + 400, 800); g.fillStyle = INK; g.fillRect(-200, 1426, W + 400, 8);
  const lift0 = t < 1.2 ? 1 : 1 - out(seg(t, 1.2, 1.45)), lift1 = out(seg(t, TR - .15, TR + .15));
  const order = [...Array(N).keys()].sort((a, b) => Q.pos[a].z - Q.pos[b].z);
  for (const c of order) { const q = Q.pos[c], s = 1 + q.z * .13, y = CY + q.z * 74; const up = c === ITEM ? Math.max(lift0, lift1) : 0;
    if (c === ITEM && up > 0) at(q.x, y - 34, () => item(1 + .06 * Math.sin(t * 9)), s);
    at(q.x, y - up * 175, () => cup(c === ITEM && up > 0), s, up * .12);
    if (t > TA + .05 && t < TZ - .05) pop(t, TA + .05 + Q.slot(c) * .06, () => { ell(0, 0, 44, 44, c === ITEM && lift1 > 0 ? '#ffd23f' : '#fff', INK, 7); text(String(Q.slot(c) + 1), 0, 4, 54, INK, { line: 0 }); }, q.x, y - 92 - up * 175); }
  g.setTransform(1, 0, 0, 1, 0, 0);
  const nm = NAMES[P.item], dn = CAST[P.dealer[0]].name;
  if (t < TA) { text('KEEP YOUR EYES', 540, 180, 112); text(`ON THE ${nm}`, 540, 300, 112, '#ffd23f'); }
  else if (t < TR - .15) pop(t, TA, () => text('WHICH CUP?', 0, 0, 150, '#ffd23f'), 540, 235);
  else if (t < TZ - .05) pop(t, TR - .15, () => text(`CUP ${FINAL + 1}. EASY, RIGHT?`, 0, 0, 124), 540, 235);
  if (t > TZ + .4 && t < TE - .3) { pop(t, TZ + .4, () => text('THE DEALER', 0, 0, 130), 540, 190); pop(t, TZ + .7, () => text(`WAS ${dn}.`, 0, 0, 150, '#ffd23f'), 540, 335); }
  const nch = Object.keys(P.changes).length;
  if (t > TE - .05) { pop(t, TE - .05, () => text(`${nch} THINGS CHANGED.`, 0, 0, 124), 540, 180); pop(t, TE + .5, () => text(`FIND THE OTHER ${nch - 1}`, 0, 0, 128, '#ffd23f'), 540, 305); }
}
