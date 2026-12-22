import "server-only";
import { showOld } from "./old-style";
import { db } from "./supabase";
import { jarvisLoaders } from "./jarvis-loaders";
import type { JarvisQuery, QueryRows } from "./jarvis-query";

// Database reads for /api/jarvis/query and /api/jarvis/summary. The queries live in jarvis-loaders.ts,
// shared with the faceless MCP server (mcp/), so Jarvis gets the same numbers either way.
const loaders = jarvisLoaders(db);

export const snapshotsAt = loaders.snapshotsAt;

export async function loadQueryRows(q: JarvisQuery, now = new Date()): Promise<QueryRows> {
  return loaders.loadQueryRows(q, await showOld(), now);
}

export async function loadSummaryRows(window: "1h" | "24h", now = new Date()) {
  return loaders.loadSummaryRows(window, await showOld(), now);
}
