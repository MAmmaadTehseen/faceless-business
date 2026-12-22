import { NextRequest, NextResponse } from "next/server";
import { authorized, summarize } from "@/lib/jarvis-summary";
import { loadSummaryRows } from "@/lib/jarvis-data";
import { jarvisCached } from "@/lib/jarvis-cache";
export const dynamic = "force-dynamic";
export const runtime = "nodejs";

export async function GET(req: NextRequest) {
  const headers = { "Cache-Control": "private, no-store" };
  if (!authorized(req.headers.get("authorization"), process.env.JARVIS_READ_TOKEN)) return NextResponse.json({ error: "unauthorized" }, { status: 401, headers });
  const window = req.nextUrl.searchParams.get("window") ?? "1h";
  if (window !== "1h" && window !== "24h") return NextResponse.json({ error: "invalid window" }, { status: 400, headers });
  try {
    return NextResponse.json(await jarvisCached("summary", window, async () => {
      const now = new Date();
      return summarize(await loadSummaryRows(window, now), window, now);
    }), { headers });
  } catch {
    return NextResponse.json({ error: "summary unavailable" }, { status: 503, headers });
  }
}
