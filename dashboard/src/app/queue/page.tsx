import { Count } from "@/components/Count";
import { scopedSearch } from "@/lib/server-scope";
import { ReplaceLink as Link } from "@/components/ReplaceLink";
import { AutoFilters } from "@/components/AutoFilters";
import { FilterSheet } from "@/components/FilterSheet";
import { CHANNELS, parseChannelFilter, ACTIVE_CHANNELS } from "@/lib/channels";
import { ScheduledTopic } from "@/components/ScheduledTopic";
import { Section } from "@/components/Section";
import { isOwner } from "@/lib/role";
import { db } from "@/lib/supabase";
import { getPlatformContent } from "@/lib/content-data";
import { TopicQueueRow } from "@/lib/types";
import { AddTopicForm, QueueRowActions } from "@/components/QueueControls";
import { fmtDate } from "@/lib/format";
import { getChannelFilter } from "@/lib/channel-filter";
import { ChannelBadge } from "@/components/ChannelBadge";
import { PageHeader } from "@/components/PageHeader";
import { PlatformName } from "@/components/PlatformMark";
import { showOld } from "@/lib/old-style";

export default async function QueuePage({ searchParams }: { searchParams: Promise<Record<string, string>> }) {
  const sp = await scopedSearch(await searchParams);
  const owner = await isOwner();
  const channel = parseChannelFilter(sp.channel);
  let q = db()
    .from("topic_queue")
    .select("*")
    .eq("status", "queued")
    .order("priority", { ascending: false })
    .order("created_at", { ascending: true })
    .order("id", { ascending: true });
  if (channel !== "all") q = q.eq("channel", channel);
  const allRows: TopicQueueRow[] = [];
  // topic_queue feeds only the paused old-style pipeline: hidden with the old videos.
  const old = await showOld();
  for (let offset = 0; old; offset += 500) {
    const { data, error } = await q.range(offset, offset + 499);
    if (error) return <p className="text-alert-fg">DB error: {error.message}</p>;
    allRows.push(...((data ?? []) as TopicQueueRow[]));
    if ((data ?? []).length < 500) break;
  }
  const scheduled = (await getPlatformContent(channel, undefined, sp.platform)).flatMap(c => c.publications.map(p => ({...p,title:c.title}))).filter(p => p.status !== "failed" && p.publish_at && Date.parse(p.publish_at) > Date.now()).sort((a,b) => Date.parse(a.publish_at!) - Date.parse(b.publish_at!));
  const schedules: Record<string, { days: number[]; hour: number }> = { futurework: { days: [1,3,5], hour: 6 }, tradewinds: { days: [2,4,6], hour: 11 }, escapevelocity: { days: [1,4,0], hour: 16 }, tentongues: { days: [0,1,2,3,4,5,6], hour: 7 } };
  const positions = new Map<string, number>();
  const slots = new Map<number, { at: string; run: number }>();
  const now = Date.now();
  for (const row of allRows) {
    const run = (positions.get(row.channel) ?? 0) + 1;
    positions.set(row.channel, run);
    const schedule = schedules[row.channel];
    if (!schedule) continue;
    const date = new Date(now); date.setUTCHours(schedule.hour, 0, 0, 0);
    let found = 0;
    while (true) { if (date.getTime() > now && schedule.days.includes(date.getUTCDay())) { found++; if (found === run) break; } date.setUTCDate(date.getUTCDate() + 1); }
    slots.set(row.id, { at: date.toISOString(), run });
  }
  const rows = allRows.filter(r => (!sp.source || r.added_by === sp.source) && (!sp.q || r.topic.toLowerCase().includes(sp.q.trim().toLowerCase())));
  const count = [channel !== "all", sp.source, sp.q?.trim()].filter(Boolean).length;

  return (
    <div className="space-y-5">
      <p className="text-xs text-muted">Topics apply to all platforms; scheduled publications follow the selected scope.</p>
      <section><h2>Scheduled publications</h2>{scheduled.length ? <>{scheduled.slice(0, 40).map(p => <p key={p.id}>{p.title} · <PlatformName platform={p.platform} size={12} /> · {fmtDate(p.publish_at!)}</p>)}{scheduled.length > 40 && <p className="text-muted">+{scheduled.length - 40} more later (Content page lists them all)</p>}</> : <p className="text-muted">Nothing scheduled for this scope.</p>}</section>
      <PageHeader
        title="Topic queue"
        blurb="Topics the pipeline will turn into videos, highest priority first. +5 bumps a topic up; Kill drops it."
      />
      <div className="hero"><p className="hero-label">Topics ready for production</p><p className="hero-value">{<Count value={rows.length}/>}</p></div>
      <section aria-label="Next seven days" className="schedule-strip">{Array.from({length:7},(_,i)=>{const date=new Date(now+i*86400000);const day=date.toISOString().slice(0,10);const dayRows=rows.filter(r=>slots.get(r.id)?.at.slice(0,10)===day);return <div className="schedule-day" key={day}><p>{date.toLocaleDateString("en-US",{weekday:"short",day:"numeric",timeZone:"UTC"})}</p><strong>{<Count value={dayRows.length}/>}</strong><span className="text-xs text-muted"> planned</span>{dayRows.slice(0,2).map(r=><a href={`#topic-${r.id}`} key={r.id}>{r.topic}</a>)}</div>})}</section><details className="text-xs text-muted"><summary>Schedule details</summary><p>Estimates use each channel’s next UTC cron slots, one topic per run. Priority changes can move dates; these are topic plans, not confirmed publications.</p></details>
      <FilterSheet count={count}><AutoFilters key={JSON.stringify({ ...sp, q: undefined })}><select name="channel" aria-label="Channel" defaultValue={channel}><option value="all">All channels</option>{ACTIVE_CHANNELS.map(c => <option key={c.key} value={c.key}>{c.short}</option>)}</select><select name="source" aria-label="Source" defaultValue={sp.source ?? ""}><option value="">All sources</option>{[...new Set(allRows.map(r => r.added_by))].map(v => <option key={v}>{v}</option>)}</select><input name="q" aria-label="Search topics" placeholder="Search topics…" defaultValue={sp.q ?? ""}/><span className="badge">{count} active</span><Link prefetch={false} href="/queue?channel=all&platform=all" scroll={false} className="badge">Clear</Link></AutoFilters></FilterSheet>
      {owner && (
        <details><summary className="btn">+ Add topic</summary><Section title="New topic">
          <AddTopicForm
            key={channel}
            defaultChannel={channel === "all" ? undefined : channel}
          />
        </Section></details>
      )}
      {rows.length === 0 && (
        <div className="card border-warn/50 text-sm text-warn-fg">
          No topics in this view.<Link prefetch={false} className="btn ml-2" href="/queue?channel=all&platform=all">View all topics →</Link>
        </div>
      )}
      <ol className="card divide-y divide-border">
        {rows.map((r, i) => (
          <li
            key={r.id}
            id={`topic-${r.id}`}
            className="py-3 flex flex-wrap items-start justify-between gap-3"
          >
            <div className="flex min-w-0 flex-1 items-start gap-3">
              <span className="mt-0.5 w-6 shrink-0 text-right font-mono text-xs text-faint">
                {i + 1}
              </span>
              <div className="min-w-0 flex-1">
                <div className="queue-main flex flex-wrap items-center gap-2">
                  <span className="queue-title font-semibold">{r.topic}</span>
                  {channel === "all" && (
                    <span className="series-dot" title={CHANNELS.find(c=>c.key===r.channel)?.name} style={{background:CHANNELS.find(c=>c.key===r.channel)?.brand.fg}}/>
                  )}

                  {slots.has(r.id) && <ScheduledTopic {...slots.get(r.id)!} />}


                </div>
                <details className="row-details"><summary>Details</summary><p>Priority {r.priority} · Added by {r.added_by}</p>
                  {r.source_headline && <span>{r.source_headline} · </span>}
                  {r.source_url && (
                    <a
                      href={r.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-accent-fg underline"
                    >
                      source
                    </a>
                  )}
                  {r.source_url && " · "}
                  {fmtDate(r.created_at)}
                </details>
              </div>
            </div>
            {owner && <QueueRowActions id={r.id} />}
          </li>
        ))}
      </ol>
    </div>
  );
}
