import "server-only";
import { cache } from "react";
import { revalidateTag, unstable_cache } from "next/cache";
import { gunzipSync, gzipSync } from "node:zlib";

/** Sync refreshes metrics every 6 h; cached reads live that long unless a sync or a write revalidates them. */
export const DATA_TAG = "data";
// Two halves of the same cache, so the frequent refresh is the cheap one (Vercel CPU rules, AGENTS.md):
// - "base": content, publications, settings and other slow-changing rows (about 3 MB to reload).
// - "metrics": anything that carries view/like/comment numbers. The 5-minute stats job changes only
//   these, so its refresh clears METRICS_TAG alone and the big base reads stay cached.
// Every entry also carries DATA_TAG: a sync, a new post or a dashboard write clears everything.
export const BASE_TAG = "data:base";
export const METRICS_TAG = "data:metrics";
const SIX_HOURS = 6 * 3600;

// React's cache() shares one in-flight read per request, so pages that ask twice (e.g. Home's list and analytics) read once.
// The data cache refuses entries over 2 MB (Vercel and next start alike), and the full content list
// with publications is ~2.5 MB, so it was silently re-read on every visit (~2.5 s). Large values are
// stored gzipped (~10x smaller); small ones as they are.
const ZIP_OVER = 256 * 1024;
// The data cache outlives deploys: bump when a cached loader's output changes so new code never reads old shapes.
const CACHE_VERSION = "3";
type Stored = { v: unknown } | { z: string };
export function cached<A extends unknown[], R>(name: string, fn: (...args: A) => Promise<R>, kind: "base" | "metrics" = "metrics") {
  return cache(async (...args: A): Promise<R> => {
    const stored = await unstable_cache(async (): Promise<Stored> => {
      const value = await fn(...args);
      const json = JSON.stringify(value);
      return json !== undefined && json.length > ZIP_OVER ? { z: gzipSync(json).toString("base64") } : { v: value };
    }, [name, CACHE_VERSION, JSON.stringify(args)], { revalidate: SIX_HOURS, tags: [DATA_TAG, kind === "base" ? BASE_TAG : METRICS_TAG] })();
    return ("z" in stored ? JSON.parse(gunzipSync(Buffer.from(stored.z, "base64")).toString()) : stored.v) as R;
  });
}

/**
 * Clears cached reads after a write. Nothing is rendered here: the next visit loads fresh data.
 * (The old /api/warm re-rendered 23 pages per call and used up Vercel's CPU allowance, 2026-12-12.)
 */
export function refreshData() {
  revalidateTag(DATA_TAG);
}
