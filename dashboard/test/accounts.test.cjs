const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const ts = require('typescript');
const Module = require('node:module');
function compile(file, mocks = {}) {
  const m = new Module(file, module); m.filename = file; m.paths = module.paths;
  m.require = name => name in mocks ? mocks[name] : require(name);
  m._compile(ts.transpileModule(fs.readFileSync(file, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText, file);
  return m.exports;
}
const a = compile('src/lib/accounts.ts', { 'server-only': {}, './supabase': { db: () => { throw new Error('no db in tests'); } } });

test('cleanNote accepts known channel/platform/fields and trims', () => {
  const r = a.cleanNote({ channel: 'tentongues', platform: 'youtube', fields: { email: ' me@x.com ', phone: '', notes: 'brand acct' } });
  assert.deepEqual(r, { channel: 'tentongues', platform: 'youtube', note: { email: 'me@x.com', notes: 'brand acct' } });
});
test('cleanNote refuses unknown channel, platform, field, non-string and over-long values', () => {
  assert.equal(a.cleanNote({ channel: 'nope', platform: 'youtube', fields: {} }), null);
  assert.equal(a.cleanNote({ channel: 'tentongues', platform: 'tiktok', fields: {} }), null);
  assert.equal(a.cleanNote({ channel: 'tentongues', platform: 'youtube', fields: { password: 'x' } }), null);
  assert.equal(a.cleanNote({ channel: 'tentongues', platform: 'youtube', fields: { email: 5 } }), null);
  assert.equal(a.cleanNote({ channel: 'tentongues', platform: 'youtube', fields: { phone: '1'.repeat(41) } }), null);
  assert.equal(a.cleanNote(null), null);
});
test('worst status: red beats amber, stale green and missing count as amber', () => {
  const now = Date.parse('2026-12-04T12:00:00Z');
  const fresh = s => ({ status: s, detail: '', fix: '', checked_at: '2026-12-04T11:00:00Z' });
  assert.equal(a.worst([fresh('green'), fresh('green')], now), 'green');
  assert.equal(a.worst([fresh('green'), fresh('amber')], now), 'amber');
  assert.equal(a.worst([fresh('amber'), fresh('red')], now), 'red');
  assert.equal(a.worst([fresh('green'), undefined], now), 'amber');
  assert.equal(a.worst([{ ...fresh('green'), checked_at: '2026-12-03T00:00:00Z' }], now), 'amber');
});
test('every account channel has handles and links build', () => {
  assert.equal(a.ACCOUNT_CHANNELS.length, 10);
  assert.equal(a.facebookUrl('123'), 'https://www.facebook.com/profile.php?id=123');
  assert.equal(a.facebookUrl('worldinnumbersexplained'), 'https://www.facebook.com/worldinnumbersexplained');
  assert.equal(a.youtubeUrl('tentongues'), 'https://www.youtube.com/@tentongues');
});
