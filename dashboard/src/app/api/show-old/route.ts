import { NextResponse } from "next/server";
import { db } from "@/lib/supabase";
import { isOwner } from "@/lib/role";
import { refreshData } from "@/lib/cache";
import { SHOW_OLD_KEY } from "@/lib/old-style";

/** Owner toggle: include old-style videos in every dashboard total, chart and list again. */
export async function POST(req: Request) {
  if (!(await isOwner())) return NextResponse.json({ error: "Owner only" }, { status: 403 });
  const b = await req.json().catch(() => ({}));
  if (typeof b.show !== "boolean") return NextResponse.json({ error: "show must be true or false" }, { status: 400 });
  const { error } = await db().from("settings").upsert({ key: SHOW_OLD_KEY, value: b.show }, { onConflict: "key" });
  if (error) return NextResponse.json({ error: "Database error" }, { status: 500 });
  refreshData();
  return NextResponse.json({ ok: true, show: b.show });
}
