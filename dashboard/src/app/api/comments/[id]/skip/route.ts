import { refreshData } from "@/lib/cache";
import { NextResponse } from "next/server";
import { db } from "@/lib/supabase";
import { isOwner } from "@/lib/role";

export async function POST(_req: Request, ctx: { params: Promise<{ id: string }> }) {
  if (!(await isOwner())) return NextResponse.json({ error: "Owner only" }, { status: 403 });
  const { id } = await ctx.params;
  const { error } = await db().from("comments").update({ reply_status: "skipped" }).eq("id", id).neq("reply_status", "sent");
  if (error) return NextResponse.json({ error: error.message }, { status: 500 });
  refreshData();
  return NextResponse.json({ ok: true });
}
