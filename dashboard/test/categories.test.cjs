const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const ts = require('typescript');
const Module = require('node:module');

// category() uses one precompiled pattern per category (a RegExp per keyword per video cost ~0.7 s of
// CPU per uncached page load). It must give exactly what the keyword-by-keyword version gave.
function load() {
  const m = new Module('categories');
  m._compile(ts.transpileModule(fs.readFileSync('src/lib/categories.ts', 'utf8'), { compilerOptions: { module: 'commonjs', target: 'es2020' } }).outputText, 'categories.js');
  return m.exports;
}
test('category(): same answers as the keyword-by-keyword version, for every keyword', () => {
  const { category, CATEGORY_MAP } = load();
  const old = (c) => {
    const text = `${c.topic} ${c.title} ${(c.tags ?? []).join(' ')}`.toLowerCase();
    return Object.entries(CATEGORY_MAP[c.channel] ?? {}).find(([, words]) => words.some((w) => new RegExp(`\\b${w}`, 'i').test(text)))?.[0] ?? 'Other';
  };
  let cases = 0;
  for (const [channel, map] of Object.entries(CATEGORY_MAP)) for (const words of Object.values(map)) for (const w of words)
    for (const topic of [w, `the ${w}s of it`, `x${w}`, `${w.toUpperCase()} story`, 'nothing here', `un${w} and more`, `two ${w} ai oil moon`]) {
      const c = { channel, topic, title: 'A title', tags: ['tag'] };
      assert.equal(category(c), old(c), `${channel}: ${topic}`);
      assert.equal(category(c), old(c), 'second call (remembered answer)');
      cases++;
    }
  assert.ok(cases > 100);
  assert.equal(category({ channel: 'no-such-channel', topic: 'ai', title: 't' }), 'Other');
});
