import { refreshData } from "@/lib/cache";
import { NextResponse } from "next/server";
import { db } from "@/lib/supabase";
import { isOwner } from "@/lib/role";

/** Approve a reply. The dashboard does not post it: Vercel only holds one channel's tokens and replies
 * must go under the thread root with the right channel's account. engage.py (every 6 h, or "Send approved
 * now") posts every reply_status='approved' row from draft_reply and marks it sent. */
export async function POST(req: Request, ctx: { params: Promise<{ id: string }> }) {
  if (!(await isOwner())) return NextResponse.json({ error: "Owner only" }, { status: 403 });
  const { id } = await ctx.params;
  if (!/^\d+$/.test(id)) return NextResponse.json({ error: "bad id" }, { status: 400 });
  const body = await req.json().catch(() => ({}));
  const text = typeof body.text === "string" ? body.text.trim() : "";
  if (!text) return NextResponse.json({ error: "text required" }, { status: 400 });
  if (text.length > 2000) return NextResponse.json({ error: "reply too long" }, { status: 400 });
  const { data, error } = await db()
    .from("comments")
    .update({ reply_status: "approved", draft_reply: text, flagged: false })
    .eq("id", id)
    .in("reply_status", ["new", "drafted", "failed", "approved"])
    .select("id");
  if (error) return NextResponse.json({ error: "Database error" }, { status: 500 });
  if (!data?.length) return NextResponse.json({ error: "Already sent or skipped" }, { status: 409 });
  refreshData();
  return NextResponse.json({ ok: true });
}
