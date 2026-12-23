// Knowledge search (RAG) over the project's own notes: repo Markdown, strategist reports, retention lessons and one
// line per daily Short. Embeddings come from the free local model bge-small-en-v1.5 (384 numbers, ONNX, CPU), so no
// paid API is involved. Rows live in Supabase table knowledge_chunks (migration 024); search_knowledge() mixes the
// vector ranking with Postgres full-text ranking. The indexer (index-knowledge.ts) and the MCP tool share this file,
// so documents and questions are always embedded by the same model.
import { createHash } from "node:crypto";
import type { SupabaseClient } from "@supabase/supabase-js";

export const MODEL = "Xenova/bge-small-en-v1.5";
export const DIMS = 384;
/** bge models want this prefix on questions (not on documents). */
export const QUERY_PREFIX = "Represent this sentence for searching relevant passages: ";
export const KINDS = ["doc", "strategy", "lesson", "post"] as const;
export type Kind = (typeof KINDS)[number];
export type Piece = { source: string; kind: Kind; heading: string; body: string };
export type Row = Piece & { id: string };
export type Embed = (texts: string[], query?: boolean) => Promise<number[][]>;

const MAX_CHARS = 900; // small pieces keep one topic each, so a question matches the right one
// Never store anything that looks like a credential, even if a note quoted one by mistake.
const SECRETISH = /(eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}|sk-ant-[A-Za-z0-9_-]{10,}|gh[pousr]_[A-Za-z0-9]{20,}|EAA[A-Za-z0-9]{40,}|IGAA[A-Za-z0-9]{40,}|-----BEGIN [A-Z ]*PRIVATE KEY|AKIA[0-9A-Z]{16}|xox[abpr]-[A-Za-z0-9-]{10,})/;

export const rowId = (p: Piece) => `${p.source}#${createHash("sha256").update(`${p.kind}\n${p.heading}\n${p.body}`).digest("hex").slice(0, 16)}`;

/** Split text into pieces of at most MAX_CHARS, on paragraph, then line, then sentence boundaries. */
export function split(text: string, max = MAX_CHARS): string[] {
  const out: string[] = [];
  let cur = "";
  const push = () => { if (cur.trim()) out.push(cur.trim()); cur = ""; };
  const units = text.split(/\n{2,}/).flatMap((para) => para.length <= max ? [para]
    : para.split(/\n/).flatMap((line) => line.length <= max ? [line] : line.match(new RegExp(`[^.!?]{1,${max}}[.!?]*\\s*`, "g")) ?? [line]));
  for (const u of units) {
    if (cur && cur.length + u.length + 2 > max) push();
    cur = cur ? `${cur}\n\n${u}` : u;
  }
  push();
  return out;
}

/** Markdown -> pieces under their heading path ("AGENTS.md > Hard rules"). Code fences stay whole where they fit. */
export function chunkMarkdown(source: string, text: string): Piece[] {
  const pieces: Piece[] = [];
  const path: string[] = [];
  let buf: string[] = [];
  let fence = false;
  const flush = () => {
    const body = buf.join("\n").trim();
    buf = [];
    if (body.replace(/[#\s|:-]/g, "").length < 40) return;
    const heading = [source, ...path.filter(Boolean)].join(" > ");
    for (const part of split(body)) pieces.push({ source, kind: "doc", heading, body: part });
  };
  for (const line of text.replace(/\r\n/g, "\n").split("\n")) {
    if (/^\s*(```|~~~)/.test(line)) fence = !fence;
    const h = !fence && /^(#{1,4})\s+(.+?)\s*#*\s*$/.exec(line);
    if (h) {
      flush();
      const level = h[1].length;
      path.length = level - 1;
      path[level - 1] = h[2].replace(/[*_`]/g, "");
      continue;
    }
    buf.push(line);
  }
  flush();
  return pieces.filter((p) => !SECRETISH.test(p.body));
}

type Json = Record<string, unknown>;
const list = (v: unknown): Json[] => (Array.isArray(v) ? v.filter((x): x is Json => !!x && typeof x === "object") : []);
const str = (v: unknown) => (typeof v === "string" ? v : v == null ? "" : JSON.stringify(v));

/** One weekly strategist report (setting strategy_<key>) as readable text. */
export function strategyPieces(channel: string, name: string, v: Json): Piece[] {
  const lines: string[] = [`Weekly strategist report for ${name} (${channel}), updated ${str(v.updated_at).slice(0, 10)}.`];
  const fam = (xs: unknown) => list(xs).map((f) => `${str(f.family)} (${["ratio", "n", "median"].filter((k) => f[k] != null).map((k) => `${k} ${str(f[k])}`).join(", ")})`).join("; ");
  if (list(v.winners).length) lines.push(`Winning topic families: ${fam(v.winners)}.`);
  if (list(v.losers).length) lines.push(`Losing topic families: ${fam(v.losers)}.`);
  if (v.channel_median != null) lines.push(`Channel median views per Short: ${str(v.channel_median)}.`);
  for (const q of list(v.queued)) lines.push(`Queued idea: ${str(q.topic)} [family ${str(q.family)}, score ${str(q.score)}]. ${str(q.comment)}`);
  for (const s of list(v.season)) lines.push(`Season: ${str(s.event)} on ${str(s.date)}.`);
  for (const n of Array.isArray(v.notes) ? v.notes : []) lines.push(`Note: ${str(n)}`);
  for (const d of list(v.dismissed)) lines.push(`Dismissed idea: ${str(d.topic)} (${str(d.reason ?? d.family)})`);
  for (const r of list(v.rejected).slice(0, 15)) lines.push(`Rejected idea: ${str(r.topic)} (${str(r.reason)})`);
  for (const c of list(v.competitors).slice(0, 8)) lines.push(`Competitor Short: "${str(c.title)}" ${c.views != null ? `${str(c.views)} views` : ""}`.trim());
  const source = `setting:strategy_${channel}`;
  return split(lines.join("\n")).map((body) => ({ source, kind: "strategy" as const, heading: `Strategist report > ${name} (${channel})`, body }));
}

/** Retention lessons (setting retention_lessons_<key>): where viewers left long videos and Shorts. */
export function lessonPieces(channel: string, name: string, v: Json): Piece[] {
  const lines: string[] = [`Retention lessons for ${name} (${channel}), measured ${str(v.at).slice(0, 10)}.`];
  for (const fmt of ["short", "long"]) {
    const x = v[fmt] as Json | undefined;
    if (!x || typeof x !== "object") continue;
    const one = (r: Json) => `"${str(r.title)}": viewers dropped ${str(r.drop)} at ${str(r.drop_at_s)} s while hearing "${str(r.left_during)}"; opening "${str(r.opening)}"`;
    if (x.best && typeof x.best === "object") lines.push(`Best ${fmt}: ${one(x.best as Json)}.`);
    for (const w of list(x.worst)) lines.push(`Weak ${fmt}: ${one(w)}.`);
  }
  return split(lines.join("\n")).map((body) => ({ source: `setting:retention_lessons_${channel}`, kind: "lesson" as const, heading: `Retention lessons > ${name} (${channel})`, body }));
}

/** Views rounded to two significant figures, so a post is re-embedded only when its numbers really move. */
export const roughly = (n: number) => (n < 100 ? Math.round(n) : Number(n.toPrecision(2)));

export type PostRow = { id: string; channel: string; title: string | null; topic: string | null; status: string | null; created_at: string; views: Record<string, number> };
export function postPiece(p: PostRow, name: string): Piece {
  const views = Object.entries(p.views).filter(([, n]) => n > 0).map(([pf, n]) => `${pf} ${roughly(n)}`).join(", ");
  const body = [`${name} Short ${p.id}, made ${p.created_at.slice(0, 10)}: "${p.title ?? "untitled"}".`,
    p.topic && p.topic !== p.title ? `Topic: ${p.topic}.` : "", `Status: ${p.status ?? "unknown"}.`, views ? `Views: ${views}.` : "No views recorded."]
    .filter(Boolean).join(" ");
  return { source: `post:${p.id}`, kind: "post", heading: `Post history > ${name} (${p.channel})`, body };
}

/** Write pieces: embed and insert only new ids, delete ids that are gone. Returns counts. */
export async function syncIndex(db: SupabaseClient, pieces: Piece[], embed: Embed, opts: { dryRun?: boolean; batch?: number } = {}) {
  const rows = new Map<string, Row>();
  for (const p of pieces) rows.set(rowId(p), { ...p, id: rowId(p) });
  const have = new Set<string>();
  for (let from = 0; ; from += 1000) {
    const { data, error } = await db.from("knowledge_chunks").select("id").order("id").range(from, from + 999);
    if (error) throw error;
    for (const r of data ?? []) have.add(r.id as string);
    if ((data ?? []).length < 1000) break;
  }
  const add = [...rows.values()].filter((r) => !have.has(r.id));
  const drop = [...have].filter((id) => !rows.has(id));
  if (opts.dryRun) return { total: rows.size, added: add.length, removed: drop.length };
  const size = opts.batch ?? 8; // 32 at once peaked at 1.5 GB; 8 keeps the indexer near 0.5 GB
  for (let i = 0; i < add.length; i += size) {
    const part = add.slice(i, i + size);
    const vecs = await embed(part.map((r) => `${r.heading}\n${r.body}`));
    const { error } = await db.from("knowledge_chunks").upsert(part.map((r, j) => ({
      id: r.id, source: r.source, kind: r.kind, heading: r.heading, body: r.body, embedding: `[${vecs[j].map((x) => x.toFixed(6)).join(",")}]`, updated_at: new Date().toISOString(),
    })));
    if (error) throw error;
  }
  for (let i = 0; i < drop.length; i += 200) {
    const { error } = await db.from("knowledge_chunks").delete().in("id", drop.slice(i, i + 200));
    if (error) throw error;
  }
  return { total: rows.size, added: add.length, removed: drop.length };
}

/** Lazy local embedder (downloads the ~34 MB quantised model once into cacheDir, then works offline). */
export function localEmbedder(cacheDir?: string): Embed {
  let ready: Promise<(texts: string[], o: object) => Promise<{ tolist(): number[][] }>> | null = null;
  const load = async () => {
    const t = await import("@huggingface/transformers");
    if (cacheDir) t.env.cacheDir = cacheDir;
    t.env.allowRemoteModels = true;
    return (await t.pipeline("feature-extraction", MODEL, { dtype: "q8" })) as unknown as (texts: string[], o: object) => Promise<{ tolist(): number[][] }>;
  };
  return async (texts, query = false) => {
    if (!texts.length) return [];
    ready ??= load().catch((e) => { ready = null; throw e; });
    const run = await ready;
    const out = (await run(texts.map((t) => (query ? QUERY_PREFIX + t : t)), { pooling: "cls", normalize: true })).tolist();
    if (out.length !== texts.length || out.some((v) => v.length !== DIMS)) throw new Error("embedding model returned an unexpected shape");
    return out;
  };
}

export type Hit = { source: string; kind: string; heading: string; text: string; score: number };
export async function searchKnowledge(db: SupabaseClient, embed: Embed, query: string, opts: { kinds?: Kind[]; limit?: number } = {}): Promise<Hit[]> {
  const [vec] = await embed([query], true);
  const { data, error } = await db.rpc("search_knowledge", {
    q_embedding: `[${vec.map((x) => x.toFixed(6)).join(",")}]`, q_text: query, match_count: opts.limit ?? 6, kinds: opts.kinds?.length ? opts.kinds : null,
  });
  if (error) throw error;
  return ((data ?? []) as { source: string; kind: string; heading: string; body: string; score: number }[])
    .map((r) => ({ source: r.source, kind: r.kind, heading: r.heading, text: r.body, score: Math.round(r.score * 10000) / 10000 }));
}
