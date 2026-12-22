import "server-only";
import { db } from "@/lib/supabase";

// One shared live feed per server process. It only works while someone is watching:
// a Supabase Realtime subscription (publications, content, runs) and a GitHub Actions
// poll of running jobs. Both stop a minute after the last viewer leaves.

export type LiveJob = {
  id: number; run: number; workflow: string; name: string; url: string;
  status: string; step: string; stepNo: number; steps: number;
  startedAt: string | null; pct: number; etaSec: number | null;
};
export type LiveEvent =
  | { type: "jobs"; jobs: LiveJob[] }
  | { type: "db"; table: string; event: string; row: Record<string, unknown> };

const REPO = "MAmmaadTehseen/faceless-business";
const POLL_MS = 15_000;
const JOBS_MS = 30_000;
const IDLE_STOP_MS = 60_000;
const ROW_FIELDS: Record<string, string[]> = {
  publications: ["id", "content_id", "platform", "status", "url", "publish_at", "published_at"],
  content: ["id", "channel", "title", "status", "kind"],
  runs: ["id", "workflow", "channel", "status", "started_at", "finished_at"],
};

type Sub = (e: LiveEvent) => void;
type State = {
  subs: Set<Sub>; timer: ReturnType<typeof setInterval> | null; stopAt: number;
  channel: ReturnType<ReturnType<typeof db>["channel"]> | null;
  etags: Map<string, { etag: string; body: unknown }>;
  jobs: Map<number, { at: number; jobs: LiveJob[] }>;
  medians: Map<string, { at: number; sec: number | null }>;
  last: LiveJob[];
};
const g = globalThis as unknown as { __live?: State };
const S: State = (g.__live ??= {
  subs: new Set(), timer: null, stopAt: 0, channel: null,
  etags: new Map(), jobs: new Map(), medians: new Map(), last: [],
});

function emit(e: LiveEvent) { for (const s of S.subs) { try { s(e); } catch { /* closed stream */ } } }

// Conditional requests: a 304 does not count against GitHub's rate limit.
async function gh<T>(path: string): Promise<T | null> {
  const token = process.env.GITHUB_TOKEN;
  if (!token) return null;
  const url = `https://api.github.com/repos/${REPO}/${path}`;
  const cached = S.etags.get(url);
  const res = await fetch(url, {
    cache: "no-store",
    headers: {
      Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
      ...(cached ? { "If-None-Match": cached.etag } : {}),
    },
  }).catch(() => null);
  if (!res) return (cached?.body as T) ?? null;
  if (res.status === 304 && cached) return cached.body as T;
  if (!res.ok) return (cached?.body as T) ?? null;
  const body = await res.json();
  const etag = res.headers.get("etag");
  if (etag) S.etags.set(url, { etag, body });
  return body as T;
}

type GhRun = { id: number; name: string; path: string; status: string; html_url: string; run_started_at: string; updated_at: string; workflow_id: number };
type GhJob = { id: number; name: string; status: string; html_url: string; started_at: string | null; steps?: { name: string; status: string; number: number }[] };

// Median minutes of the last successful runs of this workflow, cached for 30 minutes.
async function medianSec(workflowId: number): Promise<number | null> {
  const key = String(workflowId), hit = S.medians.get(key);
  if (hit && Date.now() - hit.at < 30 * 60_000) return hit.sec;
  const r = await gh<{ workflow_runs: GhRun[] }>(`actions/workflows/${workflowId}/runs?status=success&per_page=15`);
  const d = (r?.workflow_runs ?? []).map(x => (Date.parse(x.updated_at) - Date.parse(x.run_started_at)) / 1000).filter(x => x > 30).sort((a, b) => a - b);
  const sec = d.length ? d[Math.floor(d.length / 2)] : null;
  S.medians.set(key, { at: Date.now(), sec });
  return sec;
}

const SKIP_STEPS = /^(Set up job|Complete job|Post |Run actions\/)/;

async function poll() {
  if (!S.subs.size && Date.now() > S.stopAt) return stop();
  emit({ type: "jobs", jobs: await jobsNow() });
}

/** One read of the running jobs, no timers or subscriptions (the only live data on Vercel). */
export async function jobsNow(): Promise<LiveJob[]> {
  const [running, queued] = await Promise.all([
    gh<{ workflow_runs: GhRun[] }>("actions/runs?status=in_progress&per_page=30"),
    gh<{ workflow_runs: GhRun[] }>("actions/runs?status=queued&per_page=30"),
  ]);
  const runs = [...(running?.workflow_runs ?? []), ...(queued?.workflow_runs ?? [])];
  const out: LiveJob[] = [];
  for (const run of runs) {
    const median = await medianSec(run.workflow_id);
    let cached = S.jobs.get(run.id);
    if (!cached || Date.now() - cached.at > JOBS_MS) {
      const j = await gh<{ jobs: GhJob[] }>(`actions/runs/${run.id}/jobs?per_page=50`);
      const jobs: LiveJob[] = (j?.jobs ?? []).filter(x => x.status !== "completed").map(x => {
        const steps = (x.steps ?? []).filter(s => !SKIP_STEPS.test(s.name));
        const cur = steps.find(s => s.status === "in_progress") ?? steps.find(s => s.status === "queued");
        const done = steps.filter(s => s.status === "completed").length;
        return {
          id: x.id, run: run.id, workflow: run.name, name: x.name, url: x.html_url, status: x.status,
          step: cur?.name ?? (x.status === "queued" ? "Waiting for a runner" : "Starting"),
          stepNo: done + (cur ? 1 : 0), steps: steps.length, startedAt: x.started_at, pct: 0, etaSec: null,
        };
      });
      cached = { at: Date.now(), jobs };
      S.jobs.set(run.id, cached);
    }
    for (const job of cached.jobs) {
      const elapsed = job.startedAt ? (Date.now() - Date.parse(job.startedAt)) / 1000 : 0;
      const byTime = median ? Math.min(0.97, elapsed / median) : 0;
      const bySteps = job.steps ? Math.max(0, job.stepNo - 1) / job.steps : 0;
      out.push({ ...job, pct: Math.round(100 * Math.max(byTime, bySteps)), etaSec: median && job.startedAt ? Math.max(0, Math.round(median - elapsed)) : null });
    }
  }
  for (const id of S.jobs.keys()) if (!runs.some(r => r.id === id)) S.jobs.delete(id);
  S.last = out;
  return out;
}

function start() {
  if (!S.timer) {
    S.timer = setInterval(() => { poll().catch(() => {}); }, POLL_MS);
    poll().catch(() => {});
  }
  if (!S.channel) {
    try {
      let ch = db().channel("dashboard-live");
      for (const table of Object.keys(ROW_FIELDS)) {
        ch = ch.on("postgres_changes", { event: "*", schema: "public", table }, (p: { eventType: string; new: Record<string, unknown>; old: Record<string, unknown> }) => {
          const src = p.new && Object.keys(p.new).length ? p.new : p.old;
          const row = Object.fromEntries(ROW_FIELDS[table].filter(k => k in (src ?? {})).map(k => [k, src[k]]));
          emit({ type: "db", table, event: p.eventType, row });
        });
      }
      S.channel = ch.subscribe();
    } catch { S.channel = null; }
  }
}

function stop() {
  if (S.timer) clearInterval(S.timer);
  S.timer = null;
  if (S.channel) { db().removeChannel(S.channel).catch(() => {}); S.channel = null; }
  S.jobs.clear();
}

export function subscribe(fn: Sub): () => void {
  S.subs.add(fn);
  start();
  if (S.last.length) fn({ type: "jobs", jobs: S.last });
  return () => { S.subs.delete(fn); S.stopAt = Date.now() + IDLE_STOP_MS; };
}
