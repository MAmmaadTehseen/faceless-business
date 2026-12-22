// Builds the knowledge index (migration 024) from the repo checkout and the database. Run by knowledge.yml on a
// GitHub runner (on pushes that change notes, and daily for strategist reports and post history), never on Vercel.
// Only new or changed pieces are embedded; pieces that disappeared are deleted.
//   SUPABASE_URL=… SUPABASE_SERVICE_KEY=… npx tsx src/index-knowledge.ts [--dry-run] [--repo ..]
import { readdirSync, readFileSync, statSync, existsSync } from "node:fs";
import { join, relative } from "node:path";
import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import { jarvisLoaders, LAB_LIKE } from "../../dashboard/src/lib/jarvis-loaders";
import { chunkMarkdown, lessonPieces, localEmbedder, postPiece, strategyPieces, syncIndex, type Piece, type PostRow } from "./knowledge";

const MAX_FILE = 400_000;

function walk(dir: string): string[] {
  if (!existsSync(dir)) return [];
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    return statSync(p).isDirectory() ? walk(p) : [p];
  });
}

/** Repo notes: AGENTS.md, docs/**, persona/*.md, channels/<key>/{beliefs,style}.md. */
export function repoFiles(repo: string): string[] {
  const md = (f: string) => f.endsWith(".md") && statSync(f).size <= MAX_FILE;
  return [join(repo, "AGENTS.md"), ...walk(join(repo, "docs")), ...walk(join(repo, "persona")),
    ...walk(join(repo, "channels")).filter((f) => /[\\/](beliefs|style)\.md$/.test(f))]
    .filter((f) => existsSync(f) && md(f)).sort();
}

export function channelNames(repo: string): Map<string, string> {
  const names = new Map<string, string>();
  for (const key of existsSync(join(repo, "channels")) ? readdirSync(join(repo, "channels")) : []) {
    try { names.set(key, String(JSON.parse(readFileSync(join(repo, "channels", key, "channel.json"), "utf8")).name ?? key)); } catch { /* not a channel */ }
  }
  return names;
}

async function dbPieces(db: SupabaseClient, names: Map<string, string>): Promise<Piece[]> {
  const name = (k: string) => names.get(k) ?? k;
  const out: Piece[] = [];
  const { data: settings, error } = await db.from("settings").select("key,value").or("key.like.strategy_*,key.like.retention_lessons_*");
  if (error) throw error;
  for (const s of settings ?? []) {
    const v = s.value as Record<string, unknown> | null;
    if (!v || typeof v !== "object") continue;
    const key = String(s.key);
    if (key.startsWith("strategy_")) out.push(...strategyPieces(key.slice(9), name(key.slice(9)), v));
    else out.push(...lessonPieces(key.slice(18), name(key.slice(18)), v));
  }
  const page = async <T>(table: string, cols: string): Promise<T[]> => {
    const rows: T[] = [];
    for (let from = 0; ; from += 1000) {
      const { data, error: e } = await db.from(table).select(cols).like(table === "content" ? "id" : "content_id", LAB_LIKE).order("id").range(from, from + 999);
      if (e) throw e;
      rows.push(...((data ?? []) as T[]));
      if ((data ?? []).length < 1000) return rows;
    }
  };
  const content = await page<Omit<PostRow, "views">>("content", "id,channel,title,topic,status,created_at");
  const pubs = await page<{ id: number; content_id: string; platform: string }>("publications", "id,content_id,platform");
  const latest = await jarvisLoaders(() => db).latestMetrics(pubs.map((p) => p.id));
  const viewsByPub = new Map(latest.map((m) => [m.publication_id, Number(m.views ?? 0)]));
  const views = new Map<string, Record<string, number>>();
  for (const p of pubs) {
    const v = views.get(p.content_id) ?? {};
    v[p.platform] = (v[p.platform] ?? 0) + (viewsByPub.get(p.id) ?? 0);
    views.set(p.content_id, v);
  }
  for (const c of content) out.push(postPiece({ ...c, views: views.get(c.id) ?? {} }, name(c.channel)));
  return out;
}

async function main() {
  const args = process.argv.slice(2);
  const dryRun = args.includes("--dry-run");
  const repo = args.includes("--repo") ? args[args.indexOf("--repo") + 1] : join(import.meta.dirname ?? ".", "..", "..");
  const url = process.env.SUPABASE_URL, key = process.env.SUPABASE_SERVICE_KEY;
  if (!url || !key) throw new Error("SUPABASE_URL and SUPABASE_SERVICE_KEY are required");
  const db = createClient(url, key, { auth: { persistSession: false } });
  const files = repoFiles(repo);
  const pieces: Piece[] = files.flatMap((f) => chunkMarkdown(relative(repo, f), readFileSync(f, "utf8")));
  const fromDb = await dbPieces(db, channelNames(repo));
  console.log(`${files.length} files -> ${pieces.length} doc pieces; ${fromDb.length} pieces from the database`);
  const started = Date.now();
  const r = await syncIndex(db, [...pieces, ...fromDb], localEmbedder(process.env.KNOWLEDGE_MODEL_DIR), { dryRun });
  console.log(`${dryRun ? "dry run: would add" : "added"} ${r.added}, ${dryRun ? "would remove" : "removed"} ${r.removed}, total ${r.total} (${Math.round((Date.now() - started) / 1000)} s)`);
}

if (process.argv[1] && /index-knowledge\.(ts|mjs|js)$/.test(process.argv[1])) {
  main().catch((e) => { console.error(e instanceof Error ? e.message : e); process.exit(1); });
}
