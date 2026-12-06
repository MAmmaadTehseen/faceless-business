// DRAFT for main (not wired): server-only read of one go_pages row (same client pattern as lib/articles.ts).
import 'server-only';
import { createClient } from '@supabase/supabase-js';

export type GoPage = {
  slug: string; channel: string; keyword: string; title: string; summary: string[];
  how_to_try: string | null; who: string | null;
  official_links: { label: string; url: string }[];
  sources: { url: string; quote: string; publisher: string }[];
  source_date: string | null; as_of: string; not_affiliated: string;
  youtube_id: string | null; correction: string | null; published: boolean; updated_at: string;
};

const OFFICIAL = /^https:\/\/([a-z0-9-]+\.)*(openai\.com|anthropic\.com|claude\.com|blog\.google|deepmind\.google|ai\.google\.dev|huggingface\.co|github\.com)\//;

export async function goPage(slug: string): Promise<GoPage | null> {
  if (!/^[a-z0-9]+(-[a-z0-9]+){1,7}$/.test(slug)) return null;
  const url = process.env.SUPABASE_URL, key = process.env.SUPABASE_SERVICE_KEY;
  if (!url || !key) return null;
  const client = createClient(url, key, { auth: { persistSession: false, autoRefreshToken: false } });
  const { data, error } = await client.from('go_pages').select('*').eq('slug', slug).eq('published', true).maybeSingle();
  if (error || !data) return null;
  // defence in depth: only company pages are ever rendered as links
  data.official_links = (data.official_links || []).filter((l: { url: string }) => OFFICIAL.test(l.url));
  data.sources = (data.sources || []).filter((s: { url: string }) => OFFICIAL.test(s.url));
  return data as GoPage;
}

export async function relatedGo(channel: string, slug: string): Promise<Pick<GoPage, 'slug' | 'title' | 'as_of'>[]> {
  const url = process.env.SUPABASE_URL, key = process.env.SUPABASE_SERVICE_KEY;
  if (!url || !key) return [];
  const client = createClient(url, key, { auth: { persistSession: false, autoRefreshToken: false } });
  const { data } = await client.from('go_pages').select('slug,title,as_of').eq('channel', channel).eq('published', true)
    .neq('slug', slug).order('created_at', { ascending: false }).limit(3);
  return data || [];
}
