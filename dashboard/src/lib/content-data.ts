import "server-only";
import { filterPublications } from "./scope";
import { db } from "./supabase";
import { Content, Publication, Metric } from "./types";
import { ChannelFilter } from "./channels";
import { cached } from "./cache";
import { NEW_STYLE_LIKE, showOld } from "./old-style";

const CONTENT_COLS = "id,channel,kind,parent_id,thumbnail_path,tags,topic,title,qa_status,status,claude_cost_usd,created_at";
const PUB_COLS = "id,content_id,platform,platform_id,url,privacy,status,publish_at,published_at,error";
const METRIC_COLS = "id,publication_id,captured_at,views,likes,comments,shares,ctr,avg_view_duration_sec,impressions";
export type ContentItem = Content & {
  publications: (Publication & { metric: Metric | null })[];
};
const getContentCached = cached("content", loadContent);
/** Hides old-style videos unless the owner turned dashboard_show_old on (see old-style.ts). */
export async function getContent(channel: ChannelFilter, includeMetrics = true, days?: string): Promise<ContentItem[]> {
  return getContentCached(channel, includeMetrics, days, await showOld());
}
async function loadContent(
  channel: ChannelFilter,
  includeMetrics = true,
  days?: string,
  old = false,
): Promise<ContentItem[]> {
  const items = await getContentBase(channel, days, old);
  if (!includeMetrics) return items;
  const latest = new Map<number, Metric>();
  for (const m of await latestMetrics(items.flatMap((c) => c.publications.map((p) => p.id)))) latest.set(m.publication_id, m);
  return items.map((c) => ({ ...c, publications: c.publications.map((p) => ({ ...p, metric: latest.get(p.id) ?? null })) }));
}

/** Content with its publications but no metrics; shared by the list (which adds latest metrics) and analytics. */
const getContentBase = cached("content-base", loadContentBase, "base");
async function loadContentBase(channel: ChannelFilter, days?: string, old = false): Promise<ContentItem[]> {
  let q = db()
    .from("content")
    .select(CONTENT_COLS)
    .order("created_at", { ascending: false });
  if (channel !== "all") q = q.eq("channel", channel);
  if (!old) q = q.like("id", NEW_STYLE_LIKE);
  if ([1, 7, 28, 30, 90].includes(Number(days)))
    q = q.gte(
      "created_at",
      new Date(Date.now() - Number(days) * 86400000).toISOString(),
    );
  // Unfiltered lists cover nearly every publication, so read that table in pages, alongside content.
  const everyPublication = channel === "all" && !days ? allPublications(old) : null;
  const rows: Content[] = [];
  for (let offset = 0; ; offset += 1000) {
    const { data, error } = await q.range(offset, offset + 999);
    if (error) throw error;
    rows.push(...((data ?? []) as Content[]));
    if ((data ?? []).length < 1000) break;
  }
  if (!rows.length) return [];
  const pubChunks = everyPublication ? [await everyPublication] : await Promise.all(
    Array.from({ length: Math.ceil(rows.length / 100) }, async (_, i) => {
      const { data: pubs, error: pe } = await db()
        .from("publications")
        .select(PUB_COLS)
        .in("content_id", rows.slice(i * 100, i * 100 + 100).map((c) => c.id));
      if (pe) throw pe;
      return (pubs ?? []) as Publication[];
    }),
  );
  const byContent = new Map<string, ContentItem["publications"]>();
  for (const p of pubChunks.flat()) byContent.set(p.content_id, [...(byContent.get(p.content_id) ?? []), { ...p, metric: null }]);
  return rows.map((c) => ({ ...c, publications: byContent.get(c.id) ?? [] }));
}

async function allPublications(old: boolean): Promise<Publication[]> {
  const out: Publication[] = [];
  for (let offset = 0; ; offset += 1000) {
    let q = db().from("publications").select(PUB_COLS);
    if (!old) q = q.like("content_id", NEW_STYLE_LIKE);
    const { data, error } = await q.order("id").range(offset, offset + 999);
    if (error) throw error;
    out.push(...((data ?? []) as Publication[]));
    if ((data ?? []).length < 1000) return out;
  }
}

/** Newest snapshot per publication via migration 017's latest_metrics (one row each); scans snapshots if it is missing. */
export async function latestMetrics(ids: number[]): Promise<Metric[]> {
  const chunks = Array.from({ length: Math.ceil(ids.length / 500) }, (_, i) => ids.slice(i * 500, i * 500 + 500));
  const parts = await Promise.all(chunks.map(async (chunk) => {
    const { data, error } = await db().rpc("latest_metrics", { p_ids: chunk }).select(METRIC_COLS);
    if (!error) return (data ?? []) as Metric[];
    if (error.code !== "PGRST202") throw error;
    const latest = new Map<number, Metric>();
    for (let offset = 0; ; offset += 1000) {
      const { data: ms, error: me } = await db().from("metrics").select(METRIC_COLS).in("publication_id", chunk)
        .order("captured_at", { ascending: false }).order("id", { ascending: false }).range(offset, offset + 999);
      if (me) throw me;
      for (const m of (ms ?? []) as Metric[]) if (!latest.has(m.publication_id)) latest.set(m.publication_id, m);
      if ((ms ?? []).length < 1000) break;
    }
    return [...latest.values()];
  }));
  return parts.flat();
}

/** Hub articles are publications in the articles table, rather than social uploads. */
export async function getPlatformContent(channel: ChannelFilter, days?: string, platform?: string): Promise<ContentItem[]> {
  const items = await getContent(channel, true, days);
  if (platform !== "hub") return items.map(c => ({...c, publications: filterPublications(c.publications, platform ?? "")})).filter(c => !platform || platform === "all" || c.publications.length > 0);
  let query = db().from("articles").select("id,content_id,slug,published_at").not("published_at", "is", null);
  if (channel !== "all") query = query.eq("channel", channel);
  const { data, error } = await query;
  if (error) throw error;
  const { getHubAnalytics } = await import("./hub-analytics");
  const analytics = await getHubAnalytics(channel, [1,7,28,30,90].includes(Number(days)) ? Number(days) : 28, days === "all");
  const base = (process.env.NEXT_PUBLIC_HUB_URL ?? "https://hub.ammaad.online").replace(/\/$/, "");
  return items.flatMap(c => {
    const articles = (data ?? []).filter(a => a.content_id === c.id);
    if (!articles.length) return [];
    return [{ ...c, publications: articles.map((a, i) => {
      const stat = analytics?.articles.find(r => r.slug === a.slug);
      return { id: -(i + 1), content_id: c.id, platform: "hub", platform_id: a.id, url: `${base}/a/${encodeURIComponent(a.slug)}`, privacy: "public", status: "published", published_at: a.published_at, error: null, metric: stat ? { id: 0, publication_id: -(i + 1), captured_at: new Date().toISOString(), views: stat.views, likes: 0, comments: 0, shares: 0, ctr: null, avg_view_duration_sec: null, impressions: null } : null };
    }) }];
  });
}
