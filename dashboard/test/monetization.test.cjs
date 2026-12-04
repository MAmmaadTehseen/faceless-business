const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const ts = require('typescript');
const Module = require('node:module');
const path = require('node:path');
function compile(file, mocks = {}) {
  const m = new Module(file, module); m.filename = file; m.paths = module.paths;
  m.require = name => name in mocks ? mocks[name] : require(name);
  m._compile(ts.transpileModule(fs.readFileSync(file, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText, file);
  return m.exports;
}
const rules = compile(path.resolve('src/lib/monetization-rules.ts'));
const m = compile(path.resolve('src/lib/monetization.ts'), { './monetization-rules': rules });
const NOW = Date.parse('2026-12-04T12:00:00Z');

const subs = { metric: 'yt_subs', target: 1000, label: 'Subscribers' };
const shorts = { metric: 'yt_shorts_90d', target: 10_000_000, label: 'Shorts views', window: 90 };

test('running total: ETA from history slope, green when met', () => {
  const hist = [{ d: '2026-11-20', yt_subs: 100 }, { d: '2026-12-04', yt_subs: 240 }]; // +10/day
  const r = m.requirementProgress(subs, { youtube: { subscribers: 240 } }, hist, NOW);
  assert.equal(r.rate, 10); assert.equal(r.etaDays, 76); assert.equal(Math.round(r.pct), 24); assert.equal(r.met, false);
  const done = m.requirementProgress(subs, { youtube: { subscribers: 1200 } }, [], NOW);
  assert.equal(done.met, true); assert.equal(done.pct, 100); assert.equal(done.etaDays, 0);
});

test('YouTube subscribers fall back to the 28-day Analytics net when history is short', () => {
  const r = m.requirementProgress(subs, { youtube: { subscribers: 20, subscribers_net_28d: 28 } }, [{ d: '2026-12-04', yt_subs: 20 }], NOW);
  assert.equal(r.rate, 1); assert.equal(r.etaDays, 980);
});

test('no pace without data; shrinking counts say so', () => {
  assert.equal(m.requirementProgress({ metric: 'fb_followers', target: 5000, label: 'f' }, { facebook: { followers: 3 } }, [], NOW).etaDays, null);
  const hist = [{ d: '2026-11-25', fb: 10 }, { d: '2026-12-04', fb: 8 }];
  assert.equal(m.requirementProgress({ metric: 'fb_followers', target: 5000, label: 'f' }, { facebook: { followers: 8 } }, hist, NOW).etaDays, Infinity);
  assert.equal(m.requirementProgress(subs, {}, [], NOW).note, 'No data yet');
});

test('rolling window: too slow says the needed daily pace; fast enough gives an ETA', () => {
  const slow = m.requirementProgress(shorts, { youtube: { shorts_views_90d: 4000, shorts_views_28d: 2800 } }, [], NOW);
  assert.equal(slow.etaDays, Infinity); assert.match(slow.note, /needs 111k\/day, now 100\/day/);
  const fast = m.requirementProgress(shorts, { youtube: { shorts_views_90d: 9_000_000, shorts_views_28d: 5_600_000 } }, [], NOW);
  // 200k/day coming in, ~100k/day dropping out of the window: 1M left / 100k net = 10 days
  assert.equal(fast.etaDays, 10);
});

test('program takes the best path; path ETA is its slowest requirement', () => {
  const program = { id: 'x', platform: 'youtube', name: 'x', what: '', pakistan: 'yes', pakistanNote: '', extra: [], sources: [],
    paths: [[subs, { metric: 'yt_hours_365d', target: 4000, label: 'h', window: 365 }], [subs, shorts]] };
  const snap = { youtube: { subscribers: 1000, watch_hours_365d: 10, watch_hours_28d: 0, shorts_views_90d: 9_000_000, shorts_views_28d: 5_600_000 } };
  const p = m.programProgress(program, snap, [], NOW);
  assert.equal(p.paths[0].etaDays, Infinity);
  assert.equal(p.best, p.paths[1]); assert.equal(p.best.etaDays, 10); assert.equal(p.met, false);
});

test('eta labels', () => {
  assert.equal(m.etaLabel(0, NOW), 'Reached');
  assert.equal(m.etaLabel(null, NOW), 'ETA unknown');
  assert.equal(m.etaLabel(Infinity, NOW), 'Not at current pace');
  assert.equal(m.etaLabel(10, NOW), '~14 Dec 2026 (10 days)');
});

test('every configured program has a source URL and positive targets', () => {
  for (const p of rules.PROGRAMS) {
    assert.ok(p.sources.length && p.sources.every((s) => s.url.startsWith('https://')), p.id);
    for (const path of p.paths) for (const r of path) assert.ok(r.target > 0, p.id);
    if (p.pakistan !== 'yes') assert.ok(p.pakistanNote.length > 10, p.id);
  }
});
