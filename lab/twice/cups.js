// "Keep your eyes on the bone": the cup game is fair and you get it right. Meanwhile six things in the room change in
// plain sight (change blindness). The end sends you back to the start to find them.
const N = 5, CX = i => 156 + i * 192, CY = 1330, T0 = 1.75, T1 = 13.1;
const SWAPS = [[2,3],[0,1],[3,4],[1,2],[4,2],[0,3],[2,1],[1,4],[3,0],[4,3],[0,2],[3,1],[2,4],[1,0],[0,3],[4,1],[3,2],[1,2],[2,4],[0,1],[4,3]];
// each swap gets shorter, then the last three slow down so the eye can just keep up
const durs = SWAPS.map((_, i) => i > SWAPS.length - 4 ? .62 : lerp(.74, .42, Math.min(1, i / 9)));
const tot = durs.reduce((a, b) => a + b), K = (T1 - T0) / tot; let acc = T0;
const SW = SWAPS.map((s, i) => { const a = acc; acc += durs[i] * K; return { a: s[0], b: s[1], t0: a, t1: acc }; });
function slots(t) { // cup id -> {x, lift in depth}
  const at_ = [0, 1, 2, 3, 4], pos = {}; // at_[slot] = cup
  for (const s of SW) { if (t >= s.t1) { [at_[s.a], at_[s.b]] = [at_[s.b], at_[s.a]]; continue; }
    if (t >= s.t0) { const k = ease(seg(t, s.t0, s.t1)), z = Math.sin(k * Math.PI);
      pos[at_[s.a]] = { x: lerp(CX(s.a), CX(s.b), k), z: z }; pos[at_[s.b]] = { x: lerp(CX(s.b), CX(s.a), k), z: -z }; }
    break; }
  at_.forEach((c, i) => pos[c] = pos[c] || { x: CX(i), z: 0 });
  return { pos, slot: c => at_.indexOf(c) }; }
const BONE = 2, FINAL = slots(99).slot(BONE);
// when each thing changes: always in the middle of a fast swap
const CH = { paint: [3.6, 4.1], lamp: [4.6, 5.9], dealer: [6.2, 7.5], wall: [5.0, 11.5], plant: [8.3, 8.9], window: [9.2, 10.6] };
window.DUR = 20.4;
window.CUES = [...SW.map((s, i) => ({ t: (s.t0 + s.t1) / 2, kind: 'whoosh', seed: i, dur: .2, level: -15 })), { t: .05, kind: 'chime' }, { t: 1.45, kind: 'hit', level: -14 },
  { t: 13.25, kind: 'blip', pitch: 660 }, { t: 14.25, kind: 'blip', pitch: 660 }, { t: 15.0, kind: 'chime', level: -15 }, { t: 16.0, kind: 'sweep', dur: .5 }, { t: 16.35, kind: 'hit', level: -9 }, { t: 18.0, kind: 'blip', pitch: 990 }, { t: 18.5, kind: 'rewind', dur: 1.2, level: -16 }];
const ch = (t, k) => ease(seg(t, ...CH[k]));
function bone(s = 1) { at(0, 0, () => { g.shadowColor = '#ffcf33'; g.shadowBlur = 50;
  g.beginPath(); g.roundRect(-46, -14, 92, 28, 12); for (const [x, y] of [[-48, -16], [-48, 16], [48, -16], [48, 16]]) { g.moveTo(x + 21, y); g.arc(x, y, 21, 0, 7); }
  g.strokeStyle = INK; g.lineWidth = 14; g.stroke(); g.shadowBlur = 0; g.fillStyle = '#ffd23f'; g.fill(); }, s); }
function cup(hot) { ell(0, 4, 88, 22, 'rgba(0,0,0,.28)', null);
  poly([[-58, -178], [58, -178], [82, -4], [-82, -4]], hot ? '#ff5a4e' : '#e8443a'); g.save(); g.beginPath(); g.moveTo(-58, -178); g.lineTo(58, -178); g.lineTo(82, -4); g.lineTo(-82, -4); g.clip();
  g.fillStyle = 'rgba(255,255,255,.25)'; g.fillRect(-52, -180, 26, 190); g.fillStyle = 'rgba(60,0,20,.22)'; g.fillRect(34, -180, 60, 190); g.fillStyle = '#fff3dc'; g.fillRect(-90, -78, 180, 26); g.restore();
  poly([[-58, -178], [58, -178], [82, -4], [-82, -4]], null); ell(0, -178, 58, 14, '#ff8a78'); box(-90, -18, 180, 20, 10, '#ff6b5e'); }
function eyes(x, y, r, iris, lx, ly, blink, lid = 0) { for (const s of [-1, 1]) { const ex = x + s * r * .93; ell(ex, y, r, r * 1.08, '#fff', INK, 8);
    if (iris) ell(ex, y, r * .93, r, iris, null); ell(ex + lx, y + ly, r * .45, r * .5, INK, null); ell(ex + lx + r * .15, y + ly - r * .18, r * .13, r * .13, '#fff', null);
    const l = Math.max(lid, blink); if (l > 0) { g.save(); g.beginPath(); g.ellipse(ex, y, r, r * 1.08, 0, 0, 7); g.clip(); g.fillStyle = eyes.lid; g.fillRect(ex - r - 4, y - r * 1.2, 2 * r + 8, r * 2.3 * l); g.strokeStyle = INK; g.lineWidth = 7; g.beginPath(); g.moveTo(ex - r, y - r * 1.2 + r * 2.3 * l); g.lineTo(ex + r, y - r * 1.2 + r * 2.3 * l); g.stroke(); g.restore(); ell(ex, y, r, r * 1.08, null); } } }
function hat() { poly([[-105, 0], [-82, -70], [82, -70], [105, 0]], '#1f7a5c'); box(-135, -12, 270, 28, 14, '#2a9c76'); g.fillStyle = '#ffd23f'; g.fillRect(-92, -34, 184, 20); }
function dog(lx, ly, b, m) { // head at 0,0, shoulders below
  g.beginPath(); g.moveTo(-230, 420); g.bezierCurveTo(-230, 170, -120, 130, 0, 130); g.bezierCurveTo(120, 130, 230, 170, 230, 420); paint('#e0a85a'); ell(0, 330, 95, 150, '#f7e8cc', null);
  for (const s of [-1, 1]) { g.beginPath(); g.moveTo(s * 120, -120); g.bezierCurveTo(s * 245, -130, s * 235, 90, s * 178, 128); g.bezierCurveTo(s * 130, 110, s * 120, 20, s * 112, -40); paint('#b67a35'); }
  ell(0, 0, 165, 160, '#e0a85a'); ell(0, 72, 92, 66, '#f7e8cc', INK, 7); ell(0, 34, 32, 22, INK, null); ell(-9, 27, 9, 6, '#fff', null);
  g.beginPath(); g.moveTo(-46, 84); g.quadraticCurveTo(0, 112 + m * 30, 46, 84); paint(m > .2 ? '#6b1d27' : null, INK, 8); eyes.lid = '#e0a85a'; eyes(0, -46, 50, null, lx, ly, b, .12);
  box(-118, 138, 236, 34, 17, '#d23f5b'); ell(0, 182, 22, 22, '#ffd23f', INK, 6); at(0, -118, hat, 1, -.05); }
function cat(lx, ly, b, m) {
  g.beginPath(); g.moveTo(-205, 420); g.bezierCurveTo(-200, 180, -110, 130, 0, 130); g.bezierCurveTo(110, 130, 200, 180, 205, 420); paint('#a7b3c2'); ell(0, 330, 80, 150, '#f3f5f9', null);
  for (const s of [-1, 1]) { poly([[s * 60, -118], [s * 168, -218], [s * 160, -40]], '#a7b3c2'); poly([[s * 92, -112], [s * 148, -172], [s * 142, -72]], '#e58a9c', null, 0); }
  ell(0, 0, 165, 150, '#a7b3c2'); for (const s of [-1, 1]) for (const k of [0, 1, 2]) poly([[s * 150, 40 + k * 14], [s * 235, 22 + k * 30]], null, INK, 4, false);
  ell(0, 68, 74, 50, '#f3f5f9', INK, 7); poly([[-16, 36], [16, 36], [0, 54]], '#e58a9c', INK, 5); g.beginPath(); g.moveTo(-42, 72); g.quadraticCurveTo(-18, 94, 0, 76); g.quadraticCurveTo(18, 94, 42, 72); paint(null, INK, 7);
  eyes.lid = '#8e9aab'; eyes(0, -40, 48, '#d8f070', lx, ly, b, lerp(.12, .42, m)); box(-112, 136, 224, 32, 16, '#d23f5b'); ell(0, 178, 20, 20, '#ffd23f', INK, 6); at(0, -108, hat, 1, .05); }
function room(t) {
  const w = ch(t, 'wall'); g.fillStyle = mix('#7a4fd0', '#1f8f8a', w); g.fillRect(0, -120, W, H);
  g.globalAlpha = .12; g.fillStyle = '#fff'; for (let i = 0; i < 9; i++) g.fillRect(i * 135, -120, 66, 1270); g.globalAlpha = 1;
  // window
  const n = ch(t, 'window'); box(50, 560, 250, 300, 18, mix('#8fd8ff', '#16204f', n)); g.save(); g.beginPath(); g.roundRect(54, 564, 242, 292, 14); g.clip();
  ell(175 , lerp(650, 950, n), 48, 48, '#ffe066', null); ell(190, lerp(430, 655, n), 42, 42, '#f5f2dc', null); ell(208, lerp(420, 645, n), 36, 36, mix('#8fd8ff', '#16204f', n), null);
  ell(90, 860, 130, 70, mix('#5fbf62', '#1d4a44', n), null); ell(260, 870, 120, 80, mix('#4aa850', '#173c3a', n), null); g.restore(); box(50, 560, 250, 300, 18, null, '#fff3dc', 16); poly([[175, 560], [175, 860]], null, '#fff3dc', 12, false); poly([[50, 710], [300, 710]], null, '#fff3dc', 12, false);
  // painting
  const p = ch(t, 'paint'); box(785, 560, 240, 200, 10, '#f7e8cc', '#8a5a2b', 18);
  at(905, 660, () => { ell(-12, 0, 56, 34, '#ff8a3d', INK, 6); poly([[38, 0], [78, -30], [78, 30]], '#ff8a3d', INK, 6); ell(-40, -8, 6, 6, INK, null); }, 1, 0, 1 - p);
  at(905, 660, () => { ell(0, 18, 34, 28, '#4b5a86', INK, 6); for (const a of [-42, -15, 15, 42]) ell(a, -22 - (Math.abs(a) < 20 ? 14 : 0), 12, 16, '#4b5a86', INK, 6); }, 1, 0, p);
  // lamp
  const l = ch(t, 'lamp'), lc = mix('#ff5a5a', '#4aa8ff', l); poly([[540, -120], [540, 330]], null, INK, 10, false); const gr = g.createRadialGradient(540, 420, 20, 540, 420, 520); gr.addColorStop(0, 'rgba(255,240,190,.5)'); gr.addColorStop(1, 'rgba(255,240,190,0)'); g.fillStyle = gr; g.fillRect(0, 0, W, 1100); ell(540, 452, 34, 30, '#fff6c8', INK, 6); poly([[470, 330], [610, 330], [690, 446], [390, 446]], lc);
}
function plant(t) { const p = ch(t, 'plant'); const sway = Math.sin(t * 1.7) * .03;
  at(958, 1080, () => { at(0, 0, () => { for (const a of [-.8, -.35, 0, .35, .8]) at(0, -90, () => ell(0, -78, 26, 92, '#4fbf5b'), 1, a + sway); }, Math.max(.001, 1 - p)); at(0, 0, () => { box(-40, -240, 80, 170, 40, '#2f9e62'); box(-88, -190, 34, 80, 17, '#2f9e62'); box(54, -215, 34, 90, 17, '#2f9e62'); poly([[-70, -118], [-30, -118]], null, '#2f9e62', 26, false); poly([[30, -135], [70, -135]], null, '#2f9e62', 26, false); for (let i = 0; i < 4; i++) poly([[-10, -215 + i * 34], [10, -205 + i * 34]], null, '#d9ffd9', 5, false); }, Math.max(.001, p));
    poly([[-74, -84], [74, -84], [54, 26], [-54, 26]], '#d9743a'); }); }
function draw(t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
  // 16.0: snap up to the dealer, the punchline
  const z = ease(seg(t, 15.95, 16.35)) - ease(seg(t, 17.6, 17.95)), sh = t > 16.35 && t < 16.6 ? Math.sin(t * 90) * 12 : 0;
  g.translate(W / 2 + sh, lerp(0, 960, z)); g.scale(1 + .75 * z, 1 + .75 * z); g.translate(-W / 2, lerp(95, -850, z));
  room(t); const P = slots(t), bx = P.pos[BONE].x;
  // dealer ducks under the table and comes back as someone else
  const d = seg(t, ...CH.dealer), down = d <= 0 || d >= 1 ? 0 : Math.sin(Math.PI * d), isCat = d >= .5, lx = clamp((bx - 540) / 22, -17, 17);
  const look = t > 15.6 ? [0, 0] : [lx, 17], bl = t < 15.9 && (t % 2.9) > 2.78 ? 1 : 0, bob = Math.sin(t * 5) * 6;
  at(540, 800 + ease(down) * 520 + bob, () => isCat ? cat(...look, bl, seg(t, 16, 16.4)) : dog(...look, bl, t < 1.6 ? .7 : .2));
  plant(t);
  // table
  g.fillStyle = INK; g.fillRect(-200, 1092, W + 400, 8); g.fillStyle = '#c98a4b'; g.fillRect(-200, 1100, W + 400, 330); g.fillStyle = '#b87838'; for (let i = 0; i < 4; i++) g.fillRect(-200, 1170 + i * 78, W + 400, 5); g.fillStyle = '#8f5a28'; g.fillRect(-200, 1430, W + 400, 800); g.fillStyle = INK; g.fillRect(-200, 1426, W + 400, 8);
  // cups, far ones first
  const lift0 = t < 1.2 ? 1 : 1 - out(seg(t, 1.2, 1.45)), lift1 = out(seg(t, 14.85, 15.15));
  const order = [0, 1, 2, 3, 4].sort((a, b) => P.pos[a].z - P.pos[b].z);
  for (const c of order) { const q = P.pos[c], s = 1 + q.z * .13, y = CY + q.z * 74; const up = c === BONE ? Math.max(lift0, lift1) : 0;
    if (c === BONE && up > 0) at(q.x, y - 34, () => bone(1 + .06 * Math.sin(t * 9)), s);
    at(q.x, y - up * 175, () => cup(c === BONE && up > 0), s, up * .12);
    if (t > 13.2 && t < 15.9) pop(t, 13.2 + P.slot(c) * .06, () => { ell(0, 0, 44, 44, c === BONE && lift1 > 0 ? '#ffd23f' : '#fff', INK, 7); text(String(P.slot(c) + 1), 0, 4, 54, INK, { line: 0 }); }, q.x, y - 92 - up * 175); }
  g.setTransform(1, 0, 0, 1, 0, 0);
  // words
  if (t < 13.15) { text('KEEP YOUR EYES', 540, 180, 112); text('ON THE BONE', 540, 300, 112, '#ffd23f'); }
  else if (t < 14.85) { pop(t, 13.15, () => text('WHICH CUP?', 0, 0, 150, '#ffd23f'), 540, 235); }
  else if (t < 15.95) pop(t, 14.85, () => text(`CUP ${FINAL + 1}. EASY, RIGHT?`, 0, 0, 124), 540, 235);
  if (t > 16.4 && t < 17.7) { pop(t, 16.4, () => text('THE DEALER', 0, 0, 130), 540, 190); pop(t, 16.7, () => text('WAS A DOG.', 0, 0, 150, '#ffd23f'), 540, 335); }
  if (t > 17.95) { pop(t, 17.95, () => text('6 THINGS CHANGED.', 0, 0, 124), 540, 180); pop(t, 18.5, () => text('FIND THE OTHER 5', 0, 0, 128, '#ffd23f'), 540, 305); }
}
