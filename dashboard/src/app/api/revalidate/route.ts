import { NextRequest, NextResponse } from "next/server";
import { revalidateTag } from "next/cache";
import { DATA_TAG } from "@/lib/cache";
import { authorized } from "@/lib/jarvis-summary";

// Called by the pipeline after a sync (and by the stats job at most once per 30 minutes, only when
// numbers changed). It only marks cached reads as stale and renders nothing: the next visit reloads.
export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(req: NextRequest) {
  const headers = { "Cache-Control": "private, no-store" };
  // authorized() compares SHA-256 digests with timingSafeEqual (constant time).
  if (!authorized(req.headers.get("authorization"), process.env.CACHE_TOKEN)) return NextResponse.json({ error: "unauthorized" }, { status: 401, headers });
  revalidateTag(DATA_TAG);
  return NextResponse.json({ revalidated: true }, { headers });
}
