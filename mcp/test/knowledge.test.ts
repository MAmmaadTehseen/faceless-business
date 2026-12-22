import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { tmpdir } from "node:os";
import { chunkMarkdown, lessonPieces, postPiece, roughly, rowId, searchKnowledge, split, strategyPieces, syncIndex, QUERY_PREFIX } from "../src/knowledge";
import { channelNames, repoFiles } from "../src/index-knowledge";
import { buildTools } from "../src/tools";

test("markdown pieces carry their heading path and skip empty sections", () => {
  const md = "# Title\nintro that is long enough to keep as its own piece of text here.\n## Hard rules\n- never print secrets, never commit them, keep them in env only\n### Tiny\nx\n```\n# not a heading inside a fence, keep this line with its block of text\n```\n";
  const p = chunkMarkdown("AGENTS.md", md);
  assert.deepEqual(p.map((x) => x.heading), ["AGENTS.md > Title", "AGENTS.md > Title > Hard rules", "AGENTS.md > Title > Hard rules > Tiny"]);
  assert.ok(p[2].body.includes("# not a heading"));
});

test("long sections split under the size cap and ids are stable", () => {
  const body = Array.from({ length: 60 }, (_, i) => `Paragraph ${i} ` + "word ".repeat(40)).join("\n\n");
  const parts = split(body);
  assert.ok(parts.length > 3 && parts.every((x) => x.length <= 1400));
  const a = chunkMarkdown("docs/x.md", "## A\n" + body), b = chunkMarkdown("docs/x.md", "## A\n" + body);
  assert.deepEqual(a.map(rowId), b.map(rowId));
  assert.match(rowId(a[0]), /^docs\/x\.md#[0-9a-f]{16}$/);
});

test("pieces that look like credentials are never stored", () => {
  const p = chunkMarkdown("docs/x.md", "## Keys\nthe token was ghp_" + "a".repeat(30) + " which is long enough text to index normally\n## Fine\nthis section has normal words and nothing secret at all in it");
  assert.deepEqual(p.map((x) => x.heading), ["docs/x.md > Fine"]);
});

test("strategy, lesson and post pieces read as plain sentences", () => {
  const s = strategyPieces("pets", "Biscuit & Pepper", { updated_at: "2026-12-21T06:00:00Z", winners: [{ family: "food heist", ratio: 2.1, n: 3 }], queued: [{ topic: "Laser pointer", family: "toys", score: 1.2, comment: "trend" }], notes: ["quiet week"] });
  assert.equal(s[0].source, "setting:strategy_pets");
  assert.match(s[0].body, /Winning topic families: food heist \(ratio 2\.1, n 3\)/);
  assert.match(s[0].body, /Queued idea: Laser pointer/);
  const l = lessonPieces("tradewinds", "Trade Winds", { at: "2026-12-15", short: { best: { title: "Bid", drop: 0.08, drop_at_s: 5, left_during: "goods", opening: "Roughly" }, worst: [] } });
  assert.match(l[0].body, /Best short: "Bid": viewers dropped 0\.08 at 5 s/);
  const p = postPiece({ id: "pets-lab-1", channel: "pets", title: "Cat wins", topic: "cats", status: "published", created_at: "2026-12-20T10:00:00Z", views: { youtube: 12345, instagram: 0 } }, "Biscuit & Pepper");
  assert.equal(p.body, 'Biscuit & Pepper Short pets-lab-1, made 2026-12-20: "Cat wins". Topic: cats. Status: published. Views: youtube 12000.');
  assert.equal(roughly(87), 87);
  assert.equal(roughly(1549), 1500);
});

test("repo files: AGENTS.md, docs, persona and channel notes only", () => {
  const root = mkdtempSync(join(tmpdir(), "kn-"));
  for (const d of ["docs/research", "persona", "channels/pets", "dashboard"]) mkdirSync(join(root, d), { recursive: true });
  for (const f of ["AGENTS.md", "docs/a.md", "docs/research/b.md", "docs/c.html", "persona/formulas.md", "channels/pets/beliefs.md", "channels/pets/notes.md", "dashboard/README.md"]) writeFileSync(join(root, f), "x");
  writeFileSync(join(root, "channels/pets/channel.json"), JSON.stringify({ name: "Biscuit & Pepper" }));
  assert.deepEqual(repoFiles(root).map((f) => f.slice(root.length + 1)), ["AGENTS.md", "channels/pets/beliefs.md", "docs/a.md", "docs/research/b.md", "persona/formulas.md"]);
  assert.equal(channelNames(root).get("pets"), "Biscuit & Pepper");
});

// Minimal stand-in for the supabase-js calls syncIndex and searchKnowledge make.
function fakeDb(existing: string[], rpcRows: unknown[] = []) {
  const calls: { upserts: unknown[][]; deletes: string[][]; rpc: unknown[] } = { upserts: [], deletes: [], rpc: [] };
  const db = {
    from: () => ({
      select: () => ({ order: () => ({ range: async () => ({ data: existing.map((id) => ({ id })), error: null }) }) }),
      upsert: async (rows: unknown[]) => { calls.upserts.push(rows); return { error: null }; },
      delete: () => ({ in: async (_c: string, ids: string[]) => { calls.deletes.push(ids); return { error: null }; } }),
    }),
    rpc: async (_name: string, args: unknown) => { calls.rpc.push(args); return { data: rpcRows, error: null }; },
  };
  return { db: db as never, calls };
}

test("sync embeds only new pieces and deletes the ones that are gone", async () => {
  const keep = { source: "a.md", kind: "doc" as const, heading: "a.md", body: "kept" };
  const fresh = { source: "a.md", kind: "doc" as const, heading: "a.md", body: "new" };
  const { db, calls } = fakeDb([rowId(keep), "a.md#old"]);
  const seen: string[] = [];
  const r = await syncIndex(db, [keep, fresh], async (t) => { seen.push(...t); return t.map(() => Array(384).fill(0.1)); });
  assert.deepEqual(r, { total: 2, added: 1, removed: 1 });
  assert.deepEqual(seen, ["a.md\nnew"]);
  assert.equal((calls.upserts[0][0] as { id: string }).id, rowId(fresh));
  assert.match((calls.upserts[0][0] as { embedding: string }).embedding, /^\[0\.100000,/);
  assert.deepEqual(calls.deletes, [["a.md#old"]]);
});

test("search embeds the question with the query prefix and passes filters to the RPC", async () => {
  const { db, calls } = fakeDb([], [{ source: "AGENTS.md", kind: "doc", heading: "AGENTS.md > Hard rules", body: "Keep it.", score: 0.0327868 }]);
  let asked: string[] = [];
  const embed = async (t: string[], q?: boolean) => { asked = t.map((x) => (q ? QUERY_PREFIX + x : x)); return [Array(384).fill(0)]; };
  const hits = await searchKnowledge(db, embed, "banned titles", { kinds: ["doc"], limit: 3 });
  assert.deepEqual(hits, [{ source: "AGENTS.md", kind: "doc", heading: "AGENTS.md > Hard rules", text: "Keep it.", score: 0.0328 }]);
  assert.ok(asked[0].startsWith(QUERY_PREFIX));
  assert.deepEqual({ ...(calls.rpc[0] as object), q_embedding: "…" }, { q_embedding: "…", q_text: "banned titles", match_count: 3, kinds: ["doc"] });
});

test("search_knowledge tool exists and fails clearly without an embedder", async () => {
  const tool = buildTools((() => ({})) as never).find((t) => t.name === "search_knowledge")!;
  await assert.rejects(tool.run({ query: "x", limit: 6 }, new Date()), /not set up/);
});
