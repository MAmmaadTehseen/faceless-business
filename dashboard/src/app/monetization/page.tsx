import Link from "next/link";
import { notFound } from "next/navigation";
import { isOwner } from "@/lib/role";
import { PageHeader } from "@/components/PageHeader";
import { RelativeTime } from "@/components/RelativeTime";
import { PlatformMark } from "@/components/PlatformMark";
import { ACTIVE_CHANNELS, accentCss } from "@/lib/channels";
import { getMonetization } from "@/lib/monetization-data";
import { RULES_CHECKED, type Program } from "@/lib/monetization-rules";
import {
  type ChannelSnap, type HistoryPoint, type PathProgress, type ReqProgress,
  etaLabel, programProgress, programsFor, short,
} from "@/lib/monetization";

export const dynamic = "force-dynamic";

const PLATFORM_ORDER: { key: Program["platform"]; label: string; count: (s: ChannelSnap) => string }[] = [
  { key: "youtube", label: "YouTube", count: (s) => s.youtube?.subscribers != null ? `${short(Number(s.youtube.subscribers))} subscribers` : "" },
  { key: "facebook", label: "Facebook", count: (s) => s.facebook?.followers != null ? `${short(Number(s.facebook.followers))} followers` : "" },
  { key: "instagram", label: "Instagram", count: (s) => s.instagram?.followers != null ? `${short(Number(s.instagram.followers))} followers` : "" },
];

function Bar({ r }: { r: ReqProgress }) {
  const color = r.met ? "var(--ok)" : "var(--highlight)";
  return <div className="space-y-1">
    <div className="flex flex-wrap items-baseline justify-between gap-x-3 text-sm">
      <span>{r.req.label}</span>
      <span className="mono">
        {r.current == null ? "—" : short(r.current)} / {short(r.req.target)}
        <span className="text-muted"> · {Math.floor(r.pct)}%</span>
      </span>
    </div>
    <div role="progressbar" aria-valuenow={Math.floor(r.pct)} aria-valuemin={0} aria-valuemax={100} aria-label={r.req.label}
      style={{ height: 10, borderRadius: 5, background: "var(--border)", overflow: "hidden" }}>
      <div style={{ width: `${Math.max(r.pct, r.current ? 1.5 : 0)}%`, height: "100%", background: color, borderRadius: 5 }} />
    </div>
    <div className="text-xs" style={{ color: r.met ? "var(--ok-fg)" : "var(--muted)" }}>{r.note}</div>
  </div>;
}

function PathBlock({ path, now }: { path: PathProgress; now: number }) {
  return <div className="space-y-3">
    {path.reqs.map((r) => <Bar key={r.req.metric} r={r} />)}
    <p className="text-sm"><b>ETA at current pace:</b> {etaLabel(path.etaDays, now)}</p>
  </div>;
}

function ProgramBlock({ program, snap, history, now }: { program: Program; snap: ChannelSnap; history: HistoryPoint[]; now: number }) {
  const unavailable = program.pakistan !== "yes";
  const p = programProgress(program, snap, history, now);
  return <div className="space-y-3 border-t pt-3" style={{ borderColor: "var(--border)" }}>
    <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
      <h4 className="font-bold">{program.name}</h4>
      {unavailable ? <span className="status-chip badge-warn">{program.pakistan === "no" ? "Not in Pakistan" : "Pakistan unclear"}</span>
        : p.met ? <span className="status-chip badge-ok" style={{ color: "var(--ok-fg)" }}>Eligible: apply</span>
          : <span className="status-chip">{Math.floor(p.best?.pct ?? 0)}% there</span>}
    </div>
    <p className="text-sm text-muted">{program.what}</p>
    {unavailable ? <p className="text-sm">{program.pakistanNote}</p> : <>
      {program.pakistanNote && <p className="text-xs text-muted">{program.pakistanNote}</p>}
      {p.paths.map((path, i) => <div key={i} className="space-y-2">
        {i > 0 && <div className="text-xs font-bold uppercase text-muted">or</div>}
        <PathBlock path={path} now={now} />
      </div>)}
    </>}
    {program.extra.length > 0 && <ul className="list-disc pl-5 text-xs text-muted">
      {program.extra.map((e) => <li key={e}>{e}</li>)}
    </ul>}
    <div className="text-xs text-muted">Source: {program.sources.map((s, i) => <span key={s.url}>{i > 0 && " · "}<a className="underline" href={s.url} target="_blank" rel="noreferrer">{s.label}</a></span>)}</div>
  </div>;
}

export default async function MonetizationPage({ searchParams }: { searchParams: Promise<Record<string, string>> }) {
  if (!(await isOwner())) notFound();
  const sp = await searchParams;
  const state = await getMonetization().catch(() => null);
  const ch = ACTIVE_CHANNELS.find((c) => c.key === (sp.ch ?? sp.channel)) ?? ACTIVE_CHANNELS[0];
  const snap: ChannelSnap = state?.channels?.[ch.key] ?? {};
  const history = state?.history?.[ch.key] ?? [];
  const now = state?.updated_at ? Date.parse(state.updated_at) : Date.now();

  return <div className="space-y-5">
    <PageHeader title="Monetization" blurb="How far each channel is from earning, per platform. Numbers refresh with every sync (every 6 hours)." />
    <p className="text-sm text-muted">
      {state?.updated_at ? <>Updated <RelativeTime value={state.updated_at} /></> : "No numbers yet: they arrive with the next sync."}
      {" · "}Rules checked {RULES_CHECKED}
    </p>

    <nav className="flex flex-wrap gap-2" aria-label="Channel">
      {ACTIVE_CHANNELS.map((c) => {
        const on = c.key === ch.key;
        return <Link key={c.key} href={`/monetization?ch=${c.key}`} prefetch={false} aria-current={on ? "page" : undefined}
          className="rounded-full border px-3 py-1 text-sm"
          style={on ? { background: c.brand.bg, color: c.brand.fg, borderColor: accentCss(c) } : { borderColor: "var(--border)" }}>
          {c.short}
        </Link>;
      })}
    </nav>

    <div className="grid gap-4 lg:grid-cols-3">
      {PLATFORM_ORDER.map((pl) => {
        const ps = snap[pl.key];
        return <article key={pl.key} className="card space-y-3">
          <header className="flex flex-wrap items-center gap-2">
            <PlatformMark platform={pl.key} size={22} />
            <h3 className="text-lg font-bold">{pl.label}</h3>
            <span className="flex-1" />
            <span className="mono text-sm">{pl.count(snap)}</span>
          </header>
          {ps?.error && <p className="text-xs" style={{ color: "var(--warn-fg)" }}>
            Last read failed{ps.at ? ", showing older numbers" : ""}: {String(ps.error)}
          </p>}
          {programsFor(pl.key).map((p) => <ProgramBlock key={p.id} program={p} snap={snap} history={history} now={now} />)}
        </article>;
      })}
    </div>
    <p className="text-xs text-muted">
      ETA assumes the last 28 days&apos; pace continues. YouTube watch hours count long videos only (not Shorts);
      Shorts views come from YouTube Analytics, which may differ a little from YouTube&apos;s &quot;valid public&quot; count and lags 2-3 days.
      Facebook and Instagram pace needs about a week of daily numbers before an ETA appears.
    </p>
  </div>;
}
