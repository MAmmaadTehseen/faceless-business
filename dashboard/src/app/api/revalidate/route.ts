import { NextRequest, NextResponse } from "next/server";
import { revalidateTag } from "next/cache";
import { DATA_TAG, METRICS_TAG } from "@/lib/cache";
import { authorized } from "@/lib/jarvis-summary";

// Called by the pipeline after a sync (and by the stats job at most once an hour, only when
// numbers changed). It only marks cached reads as stale and renders nothing: the next visit reloads.
export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(req: NextRequest) {
  const headers = { "Cache-Control": "private, no-store" };
  // authorized() compares SHA-256 digests with timingSafeEqual (constant time).
  if (!authorized(req.headers.get("authorization"), process.env.CACHE_TOKEN)) return NextResponse.json({ error: "unauthorized" }, { status: 401, headers });
  // {"scope":"metrics"}: only the numbers changed (5-minute stats job). Anything else clears everything.
  const scope = await req.json().then((b) => (b?.scope === "metrics" ? "metrics" : "all"), () => "all");
  revalidateTag(scope === "metrics" ? METRICS_TAG : DATA_TAG);
  return NextResponse.json({ revalidated: scope }, { headers });
}
