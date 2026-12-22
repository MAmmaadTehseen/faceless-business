import { createHash, timingSafeEqual } from 'node:crypto';
import { revalidateTag } from 'next/cache';
import { articleTag, listTag, validSlug } from '@/lib/articles';
import { channelKeys } from '@/lib/channels';

// The pipeline calls this once when articles are published or edited (pipeline/site_cache.py):
//   POST {"articles": [{"slug": "...", "channel": "..."}]}   Authorization: Bearer $CACHE_TOKEN
// It only marks cached data as stale and renders nothing. Cleared: each article's own page and
// share image, its channel's lists, and the shared lists (home, main feed, sitemap).
// Other articles and other channels' pages are untouched.
export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

function authorized(header: string | null, token: string | undefined) {
  if (!token || !header?.startsWith('Bearer ')) return false;
  const digest = (v: string) => createHash('sha256').update(v).digest();
  return timingSafeEqual(digest(header.slice(7)), digest(token)); // constant time
}

export async function POST(req: Request) {
  const headers = {'Cache-Control': 'private, no-store'};
  if (!authorized(req.headers.get('authorization'), process.env.CACHE_TOKEN)) return Response.json({error: 'unauthorized'}, {status: 401, headers});
  let items: unknown = [];
  try { const text = await req.text(); if (text.length > 20000) throw new Error('too large'); items = JSON.parse(text).articles; }
  catch { return Response.json({error: 'bad request'}, {status: 400, headers}); }
  if (!Array.isArray(items) || !items.length || items.length > 100) return Response.json({error: 'bad request'}, {status: 400, headers});
  const tags = new Set<string>();
  for (const item of items as {slug?: unknown; channel?: unknown}[]) {
    if (typeof item?.slug === 'string' && validSlug(item.slug)) tags.add(articleTag(item.slug));
    if (typeof item?.channel === 'string' && channelKeys.includes(item.channel)) tags.add(listTag(item.channel));
  }
  if (!tags.size) return Response.json({error: 'bad request'}, {status: 400, headers});
  tags.add(listTag());
  for (const tag of tags) revalidateTag(tag);
  return Response.json({revalidated: [...tags].sort()}, {headers});
}
