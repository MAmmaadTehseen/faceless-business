const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const ts = require('typescript');
const Module = require('node:module');
function compile(file) {
  const m = new Module(file, module); m.filename = file; m.paths = module.paths;
  m._compile(ts.transpileModule(fs.readFileSync(file, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText, file);
  return m.exports;
}
const s = compile('src/lib/pub-status.ts');
const NOW = Date.parse('2026-12-06T12:00:00Z');
// The owner's case: public on YouTube and Instagram, Facebook Reel scheduled for its peak slot.
const watermelon = [
  { platform: 'youtube', status: 'live', privacy: 'public', publish_at: '2026-12-06T04:02:29Z' },
  { platform: 'instagram', status: 'live', privacy: 'public', publish_at: null },
  { platform: 'facebook', status: 'live', privacy: 'public', publish_at: '2026-12-07T01:00:00Z' },
];
test('a Facebook Reel waiting for its slot does not make the video "scheduled"', () => {
  assert.equal(watermelon.some(p => s.isLiveNow(p, NOW)), true);
  assert.equal(s.isLiveNow(watermelon[2], NOW), false);
  assert.equal(s.isScheduled(watermelon[2], NOW), true);
  assert.equal(s.platformHint(watermelon, NOW), 'YT ✓ · IG ✓ · FB 7 Dec 01:00 UTC');
});
test('no hint when every platform agrees; failed is never scheduled', () => {
  assert.equal(s.platformHint(watermelon.slice(0, 2), NOW), '');
  assert.equal(s.isScheduled({ platform: 'youtube', status: 'failed', publish_at: '2026-12-08T00:00:00Z' }, NOW), false);
  assert.equal(s.platformHint([{ ...watermelon[0], publish_at: '2026-12-06T18:00:00Z' }, watermelon[1]], NOW), 'YT 18:00 UTC · IG ✓');
});
