import { Count } from "@/components/Count";
import { scopedSearch } from "@/lib/server-scope";
import { videoShorts } from "@/lib/video-detail";
import { AutoFilters } from "@/components/AutoFilters";
import { CHANNELS, parseChannelFilter, ACTIVE_CHANNELS, channelMeta } from "@/lib/channels";
import { ActionButton } from "@/components/ActionButton";
import { getIdeas } from "@/lib/ideas";
import { DismissIdea } from "@/components/IdeaRow";
import { RelativeTime } from "@/components/RelativeTime";
import { FilterSheet } from "@/components/FilterSheet";
import { ReplaceLink as Link } from "@/components/ReplaceLink";
import { db } from "@/lib/supabase";
import { isOwner } from "@/lib/role";
import { Comment } from "@/lib/types";
import { InboxItem } from "@/components/InboxItem";
import { getChannelFilter } from "@/lib/channel-filter";
import { PageHeader } from "@/components/PageHeader";
import { PlatformName } from "@/components/PlatformMark";

const PLATFORMS = ["youtube", "instagram", "facebook"];

export default async function InboxPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string>>;
}) {
  const sp = await scopedSearch(await searchParams);
  const { platform = "", tab = "pending", days = "all" } = sp;
  if (tab === "ideas") return <IdeasView owner={await isOwner()} channel={parseChannelFilter(sp.channel)} tabs={tabLinks(sp, tab)} />;
  const channel = parseChannelFilter(sp.channel);
  // Channel lives on content, two joins away; over-fetch when filtering and trim in code.
  let q = db()
    .from("comments")
    .select("*")
    .order("posted_at", { ascending: false, nullsFirst: false })
    .limit(channel === "all" ? 200 : 600);
  if (tab === "pending") q = q.in("reply_status", ["new", "drafted"]);
  if (tab === "held") q = q.in("reply_status", ["drafted", "approved"]);
  if (tab === "replied") q = q.eq("reply_status", "sent");
  if (tab === "flagged") q = q.eq("flagged", true);
  if ([1, 7, 30].includes(Number(days))) q = q.gte("posted_at", new Date(Date.now() - Number(days) * 86400000).toISOString());
  if (sp.video) {
    const children = await videoShorts(sp.video);
    const {data: videoPubs, error: videoError} = await db().from("publications").select("id").in("content_id", [sp.video,...children.map(c=>c.id)]);
    if(videoError) throw videoError;
    q = q.in("publication_id", (videoPubs ?? []).map(p=>p.id));
  }
  const owner = await isOwner();
  const urls = new Map<number, string>();
  if (platform) q = q.eq("platform", platform);
  const [{ data, error }, translationsRes] = await Promise.all([q, db().from("settings").select("value").eq("key", "comment_translations").maybeSingle()]);
  const translations = (translationsRes.data?.value ?? {}) as Record<string, { comment_en?: string | null; reply_en?: string | null }>;
  if (error) return <p className="text-alert-fg">DB error: {error.message}</p>;
  let comments = (data ?? []) as Comment[];

  // Resolve video titles and channels: publication -> content.
  const pubIds = [
    ...new Set(
      comments
        .map((c) => c.publication_id)
        .filter((x): x is number => x != null),
    ),
  ];
  const videoIds = new Map<number, string>();
  const titles = new Map<number, string>();
  const channels = new Map<number, string | null>();
  if (pubIds.length) {
    const { data: pubs } = await db()
      .from("publications")
      .select("id,content_id,url,platform,platform_id,content(title,channel)")
      .in("id", pubIds);
    type C = { title: string; channel: string | null };
    for (const p of pubs ?? []) {
      const content = p.content as unknown as C | C[] | null;
      const row = Array.isArray(content) ? content[0] : content;
      const url =
        p.platform === "youtube" && p.platform_id
          ? `https://www.youtube.com/watch?v=${encodeURIComponent(p.platform_id)}`
          : p.url;
      if (url) urls.set(p.id, url);
      videoIds.set(p.id, p.content_id);
      titles.set(p.id, row?.title ?? p.content_id);
      channels.set(p.id, row?.channel ?? null);
    }
  }
  if (channel !== "all") {
    comments = comments
      .filter(
        (c) =>
          c.publication_id != null &&
          channels.get(c.publication_id) === channel,
      )
      .slice(0, 200);
  }

  if (sp.q?.trim()) comments = comments.filter(c => `${c.author ?? ""} ${c.text} ${titles.get(c.publication_id ?? 0) ?? ""}`.toLowerCase().includes(sp.q.trim().toLowerCase()));
  return (
    <div>
      <PageHeader
        title="Inbox"
        action={
          tabLinks(sp, tab)
        }
      />
<div className="hero"><p className="hero-label">{tab === "held" ? "Held replies: approve or skip" : tab === "pending" ? "Awaiting a reply" : "Conversations in this view"}</p><p className="hero-value">{<Count value={comments.length}/>}</p></div>
      {tab === "held" && owner && <div className="card mb-4 flex flex-wrap items-center justify-between gap-3 text-sm">
        <span>Drafts the engine held (hardship, Islam Heritage). Approve posts the reply from that channel&apos;s account on the next comments run (every 6 h).</span>
        <ActionButton action="engage" label="Send approved now" configured={!!process.env.GITHUB_TOKEN} />
      </div>}
      <FilterSheet count={[platform, sp.q, days !== "all", channel !== "all"].filter(Boolean).length}><AutoFilters key={JSON.stringify({ ...sp, q: undefined })} className="filter-bar mb-4">
        {sp.video && <><input type="hidden" name="video" value={sp.video}/><span className="text-xs text-muted">Filtered to this video and its Shorts</span></>}
        <select name="channel" aria-label="Channel" defaultValue={channel}><option value="all">All channels</option>{ACTIVE_CHANNELS.map(c => <option key={c.key} value={c.key}>{c.short}</option>)}</select>
        <input name="q" aria-label="Search comments" placeholder="Search comments…" defaultValue={sp.q ?? ""} />
        <select name="platform" aria-label="Platform" defaultValue={platform}><option value="">All platforms</option>{PLATFORMS.map(p => <option key={p}>{p}</option>)}</select>
        <select name="days" aria-label="Date range" defaultValue={days}>{[["1", "Last 24 hours"], ["7", "7 days"], ["30", "30 days"], ["all", "All time"]].map(([v,l]) => <option key={v} value={v}>{l}</option>)}</select>
        <span className="badge">{[platform, sp.q, days !== "all", channel !== "all"].filter(Boolean).length} active</span><Link prefetch={false} className="badge" scroll={false} href={`/inbox?channel=all&platform=all&tab=${tab}`}>Clear</Link>
      </AutoFilters></FilterSheet>
      {comments.length === 0 && (
        <div className="card text-sm text-ok-fg">
          No comments in this view.<Link prefetch={false} className="btn ml-2" href={`/inbox?channel=${channel}&tab=all`}>All conversations →</Link>
        </div>
      )}
      <div className="space-y-3">
        {comments.map((c) => (
          <InboxItem
            key={c.id}
            comment={c}
            owner={owner}
            contentId={videoIds.get(c.publication_id ?? 0)}
            channel={channels.get(c.publication_id ?? 0)}
            url={urls.get(c.publication_id ?? 0)}
            held={tab === "held"}
            channelName={channelMeta(channels.get(c.publication_id ?? 0))?.short ?? channels.get(c.publication_id ?? 0) ?? undefined}
            translation={translations[String(c.id)]}
            videoTitle={
              c.publication_id != null
                ? (titles.get(c.publication_id) ?? "")
                : ""
            }
          />
        ))}
      </div>
    </div>
  );
}

const TABS = ["held", "pending", "replied", "flagged", "all", "ideas"];
function tabLinks(sp: Record<string, string>, tab: string) {
  return <div className="flex flex-wrap gap-2">
    {TABS.map((t) => (
      <Link prefetch={false} className={`btn ${tab === t ? "bg-card-2 text-fg" : "text-muted"}`} key={t} scroll={false}
        href={`?${new URLSearchParams({ ...sp, tab: t })}`}>
        {t[0].toUpperCase() + t.slice(1)}
      </Link>
    ))}
  </div>;
}

/** Viewers' video ideas taken from comments by the comments engine. */
async function IdeasView({ owner, channel, tabs }: { owner: boolean; channel: string; tabs: React.ReactNode }) {
  const ideas = (await getIdeas().catch(() => [])).filter((i) => channel === "all" || i.channel === channel);
  const open = ideas.filter((i) => i.status === "new");
  return <div>
    <PageHeader title="Inbox" action={tabs} />
    <div className="hero"><p className="hero-label">Video ideas from viewers&apos; comments</p><p className="hero-value"><Count value={open.length} /></p></div>
    {ideas.length === 0 && <div className="card text-sm text-muted">No ideas yet. The comments engine saves one when a viewer suggests a topic.</div>}
    <div className="space-y-3">
      {ideas.map((i) => <div key={`${i.source}-${i.ref}`} className="card space-y-1 text-sm" style={i.status === "new" ? undefined : { opacity: 0.6 }}>
        <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <b className="text-base">{i.topic}</b>
          <span className="text-xs text-muted">{channelMeta(i.channel)?.short ?? i.channel}{i.platform ? <> · <PlatformName platform={i.platform} size={12} /></> : null}</span>
          <span className="text-xs text-muted"><RelativeTime value={i.at} /></span>
          <span className="flex-1" />
          {i.status !== "new" ? <span className="text-xs text-muted">{i.status}</span>
            : owner && <DismissIdea source={i.source} refId={i.ref} channel={i.channel} topic={i.topic} />}
        </div>
        {i.comment && <p className="text-muted">&ldquo;{i.comment}&rdquo;</p>}
      </div>)}
    </div>
  </div>;
}
