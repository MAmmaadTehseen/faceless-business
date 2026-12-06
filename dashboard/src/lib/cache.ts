import "server-only";
import { cache } from "react";
import { revalidateTag, unstable_cache } from "next/cache";
import { after } from "next/server";
import { gunzipSync, gzipSync } from "node:zlib";

/** Sync refreshes metrics every 6 h; cached reads live that long unless a sync or a write revalidates them. */
export const DATA_TAG = "data";
const SIX_HOURS = 6 * 3600;

// React's cache() shares one in-flight read per request, so pages that ask twice (e.g. Home's list and analytics) read once.
// The data cache refuses entries over 2 MB (Vercel and next start alike), and the full content list
// with publications is ~2.5 MB, so it was silently re-read on every visit (~2.5 s). Large values are
// stored gzipped (~10x smaller); small ones as they are.
const ZIP_OVER = 256 * 1024;
// The data cache outlives deploys: bump when a cached loader's output changes so new code never reads old shapes.
const CACHE_VERSION = "3";
type Stored = { v: unknown } | { z: string };
export function cached<A extends unknown[], R>(name: string, fn: (...args: A) => Promise<R>) {
  return cache(async (...args: A): Promise<R> => {
    const stored = await unstable_cache(async (): Promise<Stored> => {
      const value = await fn(...args);
      const json = JSON.stringify(value);
      return json !== undefined && json.length > ZIP_OVER ? { z: gzipSync(json).toString("base64") } : { v: value };
    }, [name, CACHE_VERSION, JSON.stringify(args)], { revalidate: SIX_HOURS, tags: [DATA_TAG] })();
    return ("z" in stored ? JSON.parse(gunzipSync(Buffer.from(stored.z, "base64")).toString()) : stored.v) as R;
  });
}

/** Clears cached reads after a write, then re-renders the main pages in the background (/api/warm). */
export function refreshData() {
  revalidateTag(DATA_TAG);
  const host = process.env.VERCEL_PROJECT_PRODUCTION_URL;
  if (!host) return;
  try { after(() => fetch(`https://${host}/api/warm`, { cache: "no-store" }).then(() => undefined, () => undefined)); }
  catch { /* Outside a request (no after() scope): the next visit loads fresh instead. */ }
}
