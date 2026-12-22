import "server-only";
import { unstable_cache } from "next/cache";
import { DATA_TAG, METRICS_TAG } from "./cache";

/**
 * Jarvis reads these endpoints on timers (morning summary, weekly/monthly reports, and as a
 * fallback every few minutes when the pushed stats are stale). On Vercel each uncached answer
 * costs billed CPU, so one answer per exact question is reused for up to 30 minutes there:
 * a retry storm costs a cache lookup, not a database read. On our own server nothing is cached.
 */
const HALF_HOUR = 1800;
export function jarvisCached<T>(name: string, key: string, compute: () => Promise<T>): Promise<T> {
  if (!process.env.VERCEL) return compute();
  return unstable_cache(compute, ["jarvis", name, key], { revalidate: HALF_HOUR, tags: [DATA_TAG, METRICS_TAG] })();
}
