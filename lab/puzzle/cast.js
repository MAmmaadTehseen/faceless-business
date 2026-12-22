// lab/puzzle/cast.js: the two shows' characters as heads and busts, drawn in code (colours from lab/toon/series, looks.json).
// head(key, o) draws a head centred on 0,0 at about radius 160; bust(key, o) adds the shoulders below it.
// o: {lx, ly} pupils, blink 0..1, mouth 0..1 (talking), smile, diff: one small change for the odd-one-out puzzle.
const CAST = {
  biscuit: { kind: 'dog', body: '#E2A85A', dark: '#B57A34', belly: '#F7E6C8', collar: '#3F7FE0', name: 'BISCUIT' },
  waffles: { kind: 'dog', body: '#C98F52', dark: '#8A5A2E', belly: '#F7EAD6', collar: '#E0453A', name: 'WAFFLES' },
  pepper: { kind: 'cat', body: '#A7B3C2', dark: '#7E8A9B', belly: '#F2F4F7', nose: '#E58A9A', eye: '#D7F070', name: 'PEPPER' },
  sal: { kind: 'person', skin: '#E3B08E', hair: '#DADDE2', style: 'short', shirt: '#7B5EA7', glasses: true, tache: '#F4F4F4', name: 'GRANDPA SAL' },
  zoe: { kind: 'person', skin: '#A9714E', hair: '#1E1410', style: 'pony', shirt: '#F07FA6', name: 'ZOE' },
  leo: { kind: 'person', skin: '#E8B48A', hair: '#4A2F1E', style: 'spiky', shirt: '#3F7FE0', stripe: '#F5C63F', name: 'LEO' },
  mia: { kind: 'person', skin: '#F0C29E', hair: null, style: 'beanie', shirt: '#F07FA6', beanie: '#F3C443', name: 'MIA' },
  dad: { kind: 'person', skin: '#C98E6A', hair: '#3A2A20', style: 'short', shirt: '#E0653F', glasses: true, tache: '#3A2A20', name: 'DAD' },
  mum: { kind: 'person', skin: '#D9A07A', hair: '#2B1B14', style: 'bun', shirt: '#2FA58C', name: 'MUM' },
};
// eyes with an optional coloured iris and a lid that can close (lid colour in eyes.lid)
function eyes(x, y, r, iris, lx, ly, blink, lid = 0, only = 0) {
  for (const s of [-1, 1]) {
    const ex = x + s * r * .93; ell(ex, y, r, r * 1.08, '#fff', INK, 8);
    if (iris) ell(ex, y, r * .93, r, iris, null);
    ell(ex + lx, y + ly, r * .45, r * .5, INK, null); ell(ex + lx + r * .15, y + ly - r * .18, r * .13, r * .13, '#fff', null);
    const shut = only === s ? 1 : Math.max(lid, blink);
    if (shut > 0) { g.save(); g.beginPath(); g.ellipse(ex, y, r, r * 1.08, 0, 0, 7); g.clip(); g.fillStyle = eyes.lid; g.fillRect(ex - r - 4, y - r * 1.2, 2 * r + 8, r * 2.3 * shut);
      g.strokeStyle = INK; g.lineWidth = 7; g.beginPath(); g.moveTo(ex - r, y - r * 1.2 + r * 2.3 * shut); g.lineTo(ex + r, y - r * 1.2 + r * 2.3 * shut); g.stroke(); g.restore(); ell(ex, y, r, r * 1.08, null); }
  }
}
function dogHead(c, o) {
  const d = o.diff || '';
  for (const s of [-1, 1]) {   // floppy ears; diff 'ear': the right one flips up
    if ((d === 'ear' && s === 1) || (d === 'earL' && s === -1)) { poly([[s * 70, -125], [s * 205, -235], [s * 150, -60]], c.dark); continue; }
    g.beginPath(); g.moveTo(s * 120, -120); g.bezierCurveTo(s * 245, -130, s * 235, 90, s * 178, 128); g.bezierCurveTo(s * 130, 110, s * 120, 20, s * 112, -40); paint(c.dark);
  }
  ell(0, 0, 165, 160, c.body);
  if (d === 'spot') ell(-48, -46, 82, 76, mix(c.dark, '#000000', .38), null);   // dark enough to see at phone size
  if (d === 'tuft') poly([[-58, -146], [-34, -252], [-6, -156], [24, -264], [56, -148]], c.dark);   // a tuft of hair on top
  ell(0, 72, 92, 66, c.belly, INK, 7); ell(0, 34, 32, 22, d === 'nose' ? '#ef7f9a' : INK, null); ell(-9, 27, 9, 6, '#fff', null);
  const m = o.mouth || 0; g.beginPath(); g.moveTo(-46, 84); g.quadraticCurveTo(0, 112 + m * 30, 46, 84); paint(m > .2 ? '#6b1d27' : null, INK, 8);
  if (d === 'tongue') { box(-18, 92, 36, 48, 18, '#f0708a', INK, 6); poly([[0, 100], [0, 128]], null, INK, 4, false); }
  eyes.lid = c.body; eyes(0, -46, 50, d === 'eyes' ? '#5aa8ff' : null, o.lx || 0, o.ly || 0, o.blink || 0, .12, d === 'wink' ? 1 : 0);
}
function catHead(c, o) {
  const d = o.diff || '';
  for (const s of [-1, 1]) {
    if ((d === 'ear' && s === 1) || (d === 'earL' && s === -1)) { poly([[s * 60, -118], [s * 222, -96], [s * 160, -40]], c.body); continue; }   // the ear folds out sideways
    if (d === 'bigears') { poly([[s * 60, -118], [s * 182, -310], [s * 160, -40]], c.body); poly([[s * 92, -112], [s * 160, -240], [s * 142, -72]], c.nose, null, 0); continue; }   // both ears much taller
    poly([[s * 60, -118], [s * 168, -218], [s * 160, -40]], c.body); poly([[s * 92, -112], [s * 148, -172], [s * 142, -72]], c.nose, null, 0);
  }
  ell(0, 0, 165, 150, c.body);
  if (d !== 'stripes') for (const k of [-1, 0, 1]) poly([[k * 34, -148], [k * 26, -100]], null, c.dark, 12, false);
  for (const s of [-1, 1]) { if (d === 'whiskers' && s === 1) continue; for (const k of [0, 1, 2]) poly([[s * 150, 40 + k * 14], [s * 235, 22 + k * 30]], null, INK, 4, false); }
  ell(0, 68, 74, 50, c.belly, INK, 7); poly([[-16, 36], [16, 36], [0, 54]], d === 'nose' ? INK : c.nose, INK, 5);
  const m = o.mouth || 0;
  if (m > .2) ell(0, 84, 22, 8 + 18 * m, '#6b1d27', INK, 6);
  else { g.beginPath(); g.moveTo(-42, 72); g.quadraticCurveTo(-18, 94, 0, 76); g.quadraticCurveTo(18, 94, 42, 72); paint(null, INK, 7); }
  eyes.lid = c.dark; eyes(0, -40, 48, d === 'eyes' ? '#6cc4ff' : c.eye, o.lx || 0, o.ly || 0, o.blink || 0, .2, d === 'wink' ? 1 : 0);
}
function personHead(c, o) {
  const d = o.diff || '', r = 140, hair = d === 'bald' ? null : d === 'hair' ? '#d8452f' : c.hair;
  const style = d === 'spiky' && c.style === 'short' ? 'spiky' : d === 'flat' && c.style === 'spiky' ? 'short' : d === 'nopony' && c.style === 'pony' ? 'short' : d === 'nobun' && c.style === 'bun' ? 'short' : c.style;
  if (d === 'ears') for (const s of [-1, 1]) ell(s * r * .98, r * .06, r * .2, r * .26, c.skin);
  if (style === 'pony' && hair) ell(r * .98, -r * .1, r * .32, r * .62, hair, INK, 8, .35);
  if (style === 'bun' && hair) ell(0, -r * 1.02, r * .38, r * .32, hair);
  ell(0, 0, r, r * .96, c.skin);
  for (const s of [-1, 1]) ell(s * r * .6, r * .32, r * .17, r * .1, 'rgba(240,110,110,.35)', null);
  if (d === 'freckles') for (const s of [-1, 1]) for (let i = 0; i < 4; i++) ell(s * (r * .5 + (i % 2) * 16), r * .2 + Math.floor(i / 2) * 14, 4, 4, '#9a5a3a', null);
  for (const s of [-1, 1]) {
    const ex = s * r * .31, ey = -r * .06, q = r * .26, bl = o.blink || 0;
    if (bl > .5 || (d === 'wink' && s === 1)) { poly([[ex - q, ey], [ex + q, ey]], null, INK, 7, false); continue; }
    ell(ex, ey, q, q * 1.08, '#fff', INK, 7); ell(ex + (o.lx || 0) * .6, ey + 2 + (o.ly || 0) * .4, q * .45, q * .5, INK, null);
  }
  if (d === 'brows') for (const s of [-1, 1]) poly([[s * r * .14, -r * .36], [s * r * .5, -r * .46]], null, INK, 9, false);   // cross brows
  const glasses = d === 'glasses' ? !c.glasses : c.glasses;
  if (glasses) { for (const s of [-1, 1]) ell(s * r * .31, -r * .06, r * .31, r * .3, null, INK, 7); poly([[-r * .02, -r * .08], [r * .02, -r * .08]], null, INK, 7, false); }
  ell(0, r * .26, r * .13, r * .1, c.skin, INK, 6);
  if (c.tache) { const tc = d === 'tache' ? INK : c.tache; g.beginPath(); g.moveTo(-r * .55, r * .5); g.quadraticCurveTo(0, r * .2, r * .55, r * .5); g.quadraticCurveTo(0, r * .42, -r * .55, r * .5); paint(tc, INK, 7); }
  const m = o.mouth || 0;
  if (m > .04) ell(0, r * .62, r * .2, r * (.05 + .2 * m), '#6b1d27', INK, 7);
  else { g.beginPath(); g.moveTo(-r * .2, r * .62); g.quadraticCurveTo(0, r * (.62 + (o.smile ?? .12)), r * .2, r * .62); paint(null, INK, 7); }
  if (style === 'spiky' && hair) poly([[-r * 1.07, r * .05], [-r * 1.12, -r * .78], [-r * .8, -r * .6], [-r * .55, -r * 1.33], [-r * .23, -r * .88], [r * .11, -r * 1.48], [r * .44, -r * .9], [r * .82, -r * 1.27], [r * .91, -r * .63], [r * 1.12, -r * .74], [r * 1.07, r * .05], [r * .67, -r * .5], [-r * .67, -r * .5]], hair);
  if ((style === 'short' || style === 'bun' || style === 'pony') && hair) { g.beginPath(); g.moveTo(-r * 1.02, -r * .08); g.bezierCurveTo(-r * 1.08, -r * 1.17, r * 1.08, -r * 1.17, r * 1.02, -r * .08); g.quadraticCurveTo(r * .67, -r * .68, 0, -r * .67); g.quadraticCurveTo(-r * .67, -r * .68, -r * 1.02, -r * .08); paint(hair); }
  if (c.style === 'beanie') {
    const b = d === 'beanie' ? '#5fcf6b' : c.beanie; g.beginPath(); g.arc(0, -r * .36, r * 1.06, Math.PI, 0); g.closePath(); paint(b); box(-r * 1.2, -r * .6, r * 2.4, r * .42, r * .2, mix(b, '#000000', .12));
    if (d !== 'pompom') ell(0, -r * 1.52, r * .32, r * .32, '#fff0c4');
  }
  if (d === 'earring') ell(r * .98, r * .3, 12, 12, '#ffd23f', INK, 5);
  if (d === 'hat') { const top = c.style === 'beanie' ? -r * 1.78 : c.style === 'spiky' ? -r * 1.42 : -r * .98; poly([[-r * .42, top + r * .1], [r * .42, top + r * .1], [0, top - r * .9]], '#e8445a'); ell(0, top - r * .92, r * .13, r * .13, '#ffd23f'); }
}
function head(key, o = {}) { const c = CAST[key]; ({ dog: dogHead, cat: catHead, person: personHead })[c.kind](c, o); }
// shoulders below the head; the head sits at 0,0
function bust(key, o = {}) {
  const c = CAST[key];
  if (c.kind === 'dog' || c.kind === 'cat') {
    g.beginPath(); g.moveTo(-220, 420); g.bezierCurveTo(-220, 170, -115, 130, 0, 130); g.bezierCurveTo(115, 130, 220, 170, 220, 420); paint(c.body); ell(0, 330, 88, 150, c.belly, null);
    if (c.collar) { box(-118, 138, 236, 34, 17, c.collar); ell(0, 182, 22, 22, '#ffd23f', INK, 6); }
  } else {
    g.beginPath(); g.moveTo(-230, 460); g.bezierCurveTo(-230, 200, -120, 150, 0, 150); g.bezierCurveTo(120, 150, 230, 200, 230, 460); paint(c.shirt);
    if (c.stripe) { g.save(); g.beginPath(); g.moveTo(-230, 460); g.bezierCurveTo(-230, 200, -120, 150, 0, 150); g.bezierCurveTo(120, 150, 230, 200, 230, 460); g.clip(); g.fillStyle = c.stripe; g.fillRect(-240, 300, 480, 36); g.restore(); }
    ell(0, 150, 60, 22, c.skin);
  }
  head(key, o);
}
