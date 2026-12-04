// Monetization progress: pure maths over the `monetization_stats` setting (written by pipeline/monetization.py
// at the end of every sync) and the thresholds in monetization-rules.ts. No external API calls here.
import { PROGRAMS, type Metric, type Program, type Requirement } from "./monetization-rules";

export type HistoryPoint = { d: string; yt_subs?: number; yt_hours?: number; yt_shorts90?: number; ig?: number; fb?: number };
export type PlatformSnap = Record<string, unknown> & { at?: string; error?: string; error_at?: string };
export type ChannelSnap = { youtube?: PlatformSnap; instagram?: PlatformSnap; facebook?: PlatformSnap };
export type MonetizationState = {
  updated_at?: string;
  channels?: Record<string, ChannelSnap>;
  history?: Record<string, HistoryPoint[]>;
};

export type ReqProgress = {
  req: Requirement;
  current: number | null;
  pct: number; // 0-100
  met: boolean;
  /** per day; null when unknown */
  rate: number | null;
  /** days from now, 0 when met, null when unknown, Infinity when the current pace never gets there */
  etaDays: number | null;
  note: string;
};
export type PathProgress = { reqs: ReqProgress[]; met: boolean; pct: number; etaDays: number | null };
export type ProgramProgress = { program: Program; paths: PathProgress[]; best: PathProgress | null; met: boolean };

const DAY = 86_400_000;
const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);

/** Current value of a metric from a channel snapshot. */
export function currentValue(snap: ChannelSnap, metric: Metric): number | null {
  const yt = snap.youtube ?? {}, ig = snap.instagram ?? {}, fb = snap.facebook ?? {};
  switch (metric) {
    case "yt_subs": return num(yt.subscribers);
    case "yt_hours_365d": return num(yt.watch_hours_365d);
    case "yt_shorts_90d": return num(yt.shorts_views_90d);
    case "yt_uploads_90d": return num(yt.public_uploads_90d);
    case "ig_followers": return num(ig.followers);
    case "fb_followers": return num(fb.followers);
  }
}

const HISTORY_KEY: Partial<Record<Metric, keyof HistoryPoint>> = { yt_subs: "yt_subs", ig_followers: "ig", fb_followers: "fb" };

/** Growth per day of a running total from the stored daily history (oldest point within 28 days vs newest). */
export function slope(history: HistoryPoint[], key: keyof HistoryPoint, now: number): number | null {
  const pts = history.filter((h) => typeof h[key] === "number" && now - Date.parse(h.d) <= 29 * DAY);
  if (pts.length < 2) return null;
  const a = pts[0], b = pts[pts.length - 1];
  const days = (Date.parse(b.d) - Date.parse(a.d)) / DAY;
  if (days < 3) return null; // too short to say anything
  return ((b[key] as number) - (a[key] as number)) / days;
}

/** Per-day rate for a metric. Running totals use history (YouTube subscribers fall back to Analytics' 28-day net);
 * rolling windows use the last 28 days' amount / 28. */
export function rateFor(metric: Metric, snap: ChannelSnap, history: HistoryPoint[], now: number): number | null {
  const yt = snap.youtube ?? {};
  if (metric === "yt_hours_365d") { const v = num(yt.watch_hours_28d); return v == null ? null : v / 28; }
  if (metric === "yt_shorts_90d") { const v = num(yt.shorts_views_28d); return v == null ? null : v / 28; }
  if (metric === "yt_uploads_90d") return null;
  const key = HISTORY_KEY[metric];
  const fromHistory = key ? slope(history, key, now) : null;
  if (fromHistory != null) return fromHistory;
  if (metric === "yt_subs") { const v = num(yt.subscribers_net_28d); return v == null ? null : v / 28; }
  return null;
}

const fmt = (n: number) => n >= 1e6 ? `${+(n / 1e6).toFixed(n >= 1e7 ? 0 : 1)}M` : n >= 1e4 ? `${Math.round(n / 1e3)}k` : n >= 1000 ? `${+(n / 1e3).toFixed(1)}k` : `${+n.toFixed(n < 10 && n % 1 ? 1 : 0)}`;
export const short = fmt;

export function requirementProgress(req: Requirement, snap: ChannelSnap, history: HistoryPoint[], now: number): ReqProgress {
  const current = currentValue(snap, req.metric);
  if (current == null) return { req, current, pct: 0, met: false, rate: null, etaDays: null, note: "No data yet" };
  const met = current >= req.target;
  const pct = Math.max(0, Math.min(100, (current / req.target) * 100));
  const rate = rateFor(req.metric, snap, history, now);
  if (met) return { req, current, pct, met, rate, etaDays: 0, note: "Done" };
  const left = req.target - current;
  if (req.metric === "yt_uploads_90d") return { req, current, pct, met, rate, etaDays: null, note: `Post ${left} more public video${left === 1 ? "" : "s"}` };
  if (rate == null) return { req, current, pct, met, rate, etaDays: null, note: "Pace unknown: needs a few more days of data" };
  if (req.window) {
    // Rolling window: at today's pace the window holds rate × window days. Old days drop out at about current/window per day.
    const needed = req.target / req.window;
    if (rate * req.window < req.target) {
      return { req, current, pct, met, rate, etaDays: Infinity, note: `Not at this pace: needs ${fmt(needed)}/day, now ${fmt(rate)}/day` };
    }
    const net = rate - current / req.window;
    return { req, current, pct, met, rate, etaDays: Math.ceil(left / net), note: `${fmt(rate)}/day` };
  }
  if (rate <= 0) return { req, current, pct, met, rate, etaDays: Infinity, note: "Not growing right now" };
  return { req, current, pct, met, rate, etaDays: Math.ceil(left / rate), note: `+${fmt(rate)}/day` };
}

export function programProgress(program: Program, snap: ChannelSnap, history: HistoryPoint[], now: number): ProgramProgress {
  const paths: PathProgress[] = program.paths.map((reqs) => {
    const rs = reqs.map((r) => requirementProgress(r, snap, history, now));
    const met = rs.every((r) => r.met);
    const pct = rs.length ? Math.min(...rs.map((r) => r.pct)) : 0;
    const etas = rs.map((r) => r.etaDays);
    const etaDays = met ? 0 : etas.some((e) => e == null) ? null : Math.max(...(etas as number[]));
    return { reqs: rs, met, pct, etaDays };
  });
  // Best path: met first, then soonest known ETA, then highest percent.
  const rank = (p: PathProgress) => p.met ? -1 : p.etaDays == null ? 1e9 : p.etaDays === Infinity ? 1e10 : p.etaDays;
  const best = [...paths].sort((a, b) => rank(a) - rank(b) || b.pct - a.pct)[0] ?? null;
  return { program, paths, best, met: !!best?.met };
}

export function etaLabel(days: number | null, now: number): string {
  if (days == null) return "ETA unknown";
  if (days === 0) return "Reached";
  if (!Number.isFinite(days)) return "Not at current pace";
  if (days > 3650) return "More than 10 years at current pace";
  const d = new Date(now + days * DAY);
  return `~${d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" })} (${days < 60 ? `${days} days` : days < 730 ? `${Math.round(days / 30)} months` : `${+(days / 365).toFixed(1)} years`})`;
}

export function programsFor(platform: Program["platform"]) {
  return PROGRAMS.filter((p) => p.platform === platform);
}
