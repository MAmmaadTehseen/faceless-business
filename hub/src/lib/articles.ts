import 'server-only';
import {previewEnabled, previewArticles} from './preview';
import { createClient } from '@supabase/supabase-js';
import { unstable_cache } from 'next/cache';
import { gunzipSync, gzipSync } from 'node:zlib';


/** What lists, cards, feeds, the sitemap and "related" need. No article body: the full archive must stay small. */
export type Listed = {
  thumbnail_path?: string | null;
  resolved_image?: {sources:string[];real:boolean};
  updated_at: string | null;
  id: string; content_id: string; channel: string; slug: string; title: string;
  primary_keyword: string | null; entities: string[] | null;
  excerpt: string; youtube_id: string | null; published_at: string;
  read_minutes: number;
};
export type Article = Listed & {
  summary_for_og: string | null;
  meta_title: string | null; meta_description: string | null;
  faqs: {question: string; answer: string}[] | null;
  quick_answer: string | null; takeaways: string[] | null;
  body_md: string;
};

// Vercel CPU rules (AGENTS.md): the pipeline's POST /api/revalidate clears exactly what a new or
// edited article touches, at once. Timers are only the safety net: lists rebuild at most every
// 6 hours, article pages every 7 days, share images every 30 days.
const WEEK = 604800;
const MONTH = 2592000;
/** Tags: lists read `list:all` or `list:<channel>`; an article page reads `article:<slug>` only. */
export const listTag = (channel?: string) => `list:${channel || 'all'}`;
export const articleTag = (slug: string) => `article:${slug}`;
/** Slugs are lowercase words and hyphens. Anything else is a 404 without a database read. */
export const validSlug = (slug: string) => /^[a-z0-9][a-z0-9-]{0,119}$/.test(slug);

const minutes = (body: string | null | undefined) => Math.max(1, Math.ceil((body || '').split(/\s+/).length / 220));
const LIST_COLS = 'id,content_id,channel,slug,title,primary_keyword,entities,excerpt,youtube_id,thumbnail_path,published_at,updated_at,body_md';

const configured = () => Boolean(process.env.SUPABASE_URL && process.env.SUPABASE_SERVICE_KEY);
function db() {
  const url = process.env.SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_KEY;
  if (!url || !key) return null;
  // Every read below sits inside unstable_cache, which owns freshness; the request itself is never cached.
  return createClient(url, key, {
    auth: { persistSession: false, autoRefreshToken: false },
    global: { fetch: (input, init) => fetch(input, { ...init, cache: 'no-store' }) },
  });
}

/**
 * Every dated article, future-dated ones included, newest first. The time filter is applied when a
 * page renders (see `live`), never in the query: a query with "now" in it can never be cached,
 * and a cached "published before now" answer would hide scheduled articles until it expired.
 */
async function loadListed(channel?: string): Promise<string> {
  const client = db();
  if (!client) throw new Error('Database is not configured');   // never cache an empty archive for a day
  const result: Listed[] = [];
  // PostgREST caps responses; page explicitly so sitemap and RSS include the archive.
  for (let offset = 0; ; offset += 500) {
    let query = client.from('articles').select(LIST_COLS).not('published_at', 'is', null)
      .order('published_at', { ascending: false }).order('id', { ascending: true }).range(offset, offset + 499);
    if (channel) query = query.eq('channel', channel);
    const { data, error } = await query;
    if (error) throw new Error('Unable to load articles');
    for (const row of data as (Listed & {body_md?: string})[]) {
      const { body_md, ...rest } = row;
      result.push({ ...rest, read_minutes: minutes(body_md) });
    }
    if (data.length < 500) break;
  }
  // The data cache refuses entries over 2 MB; gzip keeps years of archive well under it.
  return gzipSync(JSON.stringify(result)).toString('base64');
}
const unzip = (stored: string) => JSON.parse(gunzipSync(Buffer.from(stored, 'base64')).toString()) as Listed[];
const live = <T extends {published_at: string}>(rows: T[]) => { const now = Date.now(); return rows.filter(a => Date.parse(a.published_at) <= now); };
const preview = () => previewArticles.map(a => ({...a, read_minutes: minutes(a.body_md)}));

/** For lists (home, channel pages, feeds, sitemap): refreshed by the revalidate call, or after a week. */
export async function articles(channel?: string): Promise<Listed[]> {
  if (previewEnabled) return preview().filter(a => !channel || a.channel === channel);
  if (!configured()) return [];
  return live(unzip(await unstable_cache(() => loadListed(channel), ['listed-v1', channel || 'all'], { revalidate: WEEK, tags: [listTag(channel)] })()));
}
/**
 * For "related" and previous/next on article pages. Deliberately NOT tagged: a tag here would tie
 * every article page to every publish, and each new article would make all of them rebuild.
 */
export async function archive(): Promise<Listed[]> {
  if (previewEnabled) return preview();
  if (!configured()) return [];
  return live(unzip(await unstable_cache(() => loadListed(), ['archive-v1'], { revalidate: WEEK })()));
}
async function loadArticle(slug: string): Promise<Article | null> {
  const client = db();
  if (!client) throw new Error('Database is not configured');
  const { data, error } = await client.from('articles').select('*').eq('slug', slug).not('published_at', 'is', null).maybeSingle();
  if (error) throw new Error('Unable to load article');
  return data ? { ...(data as Article), read_minutes: minutes((data as Article).body_md) } : null;
}
/** One article, or null when the slug is unknown or its publish time has not come yet. */
export async function article(slug: string): Promise<Article | null> {
  if (!validSlug(slug)) return null;
  if (previewEnabled) return preview().find(a => a.slug === slug) || null;
  if (!configured()) return null;
  const row = await unstable_cache(() => loadArticle(slug), ['article-v1', slug], { revalidate: MONTH, tags: [articleTag(slug)] })();
  return row && Date.parse(row.published_at) <= Date.now() ? row : null;
}
