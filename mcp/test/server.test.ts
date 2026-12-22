import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { z } from "zod";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import { handler, PATH, authorized } from "../src/server.ts";
import { buildTools, type Tool } from "../src/tools.ts";

const TOKEN = "t".repeat(32);
const tools: Tool[] = [
  { name: "echo", description: "echo", input: { n: z.number().default(1) }, run: async ({ n }) => ({ n }) },
  { name: "boom", description: "fails", input: {}, run: async () => { throw new Error("db down"); } },
];

async function serve() {
  const server = createServer(handler({ tools, token: TOKEN }));
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
  return { server, url: `http://127.0.0.1:${(server.address() as AddressInfo).port}` };
}

test("token check is exact and refuses short or missing tokens", () => {
  assert.equal(authorized(`Bearer ${TOKEN}`, TOKEN), true);
  assert.equal(authorized(`Bearer ${TOKEN}x`, TOKEN), false);
  assert.equal(authorized(undefined, TOKEN), false);
  assert.equal(authorized("Bearer short", "short"), false);
});

test("HTTP edges: 401 without token, 405 on GET, 404 elsewhere", async () => {
  const { server, url } = await serve();
  try {
    assert.equal((await fetch(url + PATH, { method: "POST", body: "{}" })).status, 401);
    assert.equal((await fetch(url + PATH, { headers: { authorization: `Bearer ${TOKEN}` } })).status, 405);
    assert.equal((await fetch(url + "/other")).status, 404);
    assert.equal((await fetch(url + "/healthz")).status, 200);
  } finally { server.close(); }
});

test("an MCP client lists and calls tools; a failing tool is an error result, not a crash", async () => {
  const { server, url } = await serve();
  const client = new Client({ name: "test", version: "1" });
  try {
    await client.connect(new StreamableHTTPClientTransport(new URL(url + PATH), { requestInit: { headers: { authorization: `Bearer ${TOKEN}` } } }));
    const list = await client.listTools();
    assert.deepEqual(list.tools.map((t) => t.name).sort(), ["boom", "echo"]);
    assert.equal(list.tools[0].annotations?.readOnlyHint, true);
    const r = await client.callTool({ name: "echo", arguments: { n: 3 } });
    assert.deepEqual(JSON.parse((r.content as { text: string }[])[0].text), { n: 3 });
    const bad = await client.callTool({ name: "boom", arguments: {} });
    assert.equal(bad.isError, true);
    assert.match((bad.content as { text: string }[])[0].text, /db down/);
  } finally { await client.close(); server.close(); }
});

test("tools read settings only by exact allow-listed keys (the table also holds tokens)", async () => {
  const keys: string[] = [];
  const chain: any = new Proxy({}, { get: (_, op) => op === "then" ? (res: any) => res({ data: [], error: null, count: 0 })
    : op === "maybeSingle" ? async () => ({ data: null, error: null })
    : (...args: any[]) => { if (op === "eq" && args[0] === "key") keys.push(args[1]); if (op === "like" || op === "ilike") assert.notEqual(args[0], "key"); return chain; } });
  const db = () => ({ from: () => chain, rpc: () => chain }) as any;
  const now = new Date("2026-12-23T00:00:00Z");
  for (const t of buildTools(db).filter((x) => x.name !== "search_knowledge")) { // reads no settings; covered in knowledge.test.ts
    const args = t.name === "topics" ? { channel: "tentongues", status: "new" } : t.name === "post" ? { content_id: "x" } : t.name === "query" ? { hours: 2, by: "channel", top: 5 } : {};
    const shape = Object.fromEntries(Object.entries(t.input).map(([k, v]) => [k, (v as z.ZodType).parse((args as any)[k])]));
    await t.run({ ...shape, ...args }, now);
  }
  const allowed = new Set(["dashboard_show_old", "monthly_budget_usd", "shorts_budget_usd", "engage_budget_usd", "lab_held", "owner_todos", "integration_health", "topic_suggestions_tentongues"]);
  assert.ok(keys.length > 0);
  for (const k of keys) assert.ok(allowed.has(k), `unexpected settings key ${k}`);
});
