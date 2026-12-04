import { NextResponse } from "next/server";
import { db } from "@/lib/supabase";
import { isOwner } from "@/lib/role";
import { refreshData } from "@/lib/cache";

/** Dismiss one viewer idea. Settings list items are matched by channel + topic (index can shift as
 * engage appends); topic_queue rows by id, and only while still queued. */
export async function POST(req: Request) {
  if (!(await isOwner())) return NextResponse.json({ error: "Owner only" }, { status: 403 });
  const b = await req.json().catch(() => ({}));
  if (b.source === "queue") {
    if (!/^\d+$/.test(String(b.ref))) return NextResponse.json({ error: "bad id" }, { status: 400 });
    const { error } = await db().from("topic_queue").update({ status: "killed" }).eq("id", b.ref).eq("added_by", "comment").eq("status", "queued");
    if (error) return NextResponse.json({ error: "Database error" }, { status: 500 });
  } else if (b.source === "setting") {
    if (typeof b.channel !== "string" || !/^[a-z]{2,40}$/.test(b.channel) || typeof b.topic !== "string")
      return NextResponse.json({ error: "bad idea" }, { status: 400 });
    const key = `topic_suggestions_${b.channel}`;
    const { data, error } = await db().from("settings").select("value").eq("key", key).maybeSingle();
    if (error || !Array.isArray(data?.value)) return NextResponse.json({ error: "Not found" }, { status: 404 });
    const list = (data.value as { topic?: string; status?: string }[]).map((s) =>
      s?.topic === b.topic && (s.status ?? "new") === "new" ? { ...s, status: "dismissed" } : s);
    const { error: e2 } = await db().from("settings").update({ value: list }).eq("key", key);
    if (e2) return NextResponse.json({ error: "Database error" }, { status: 500 });
  } else return NextResponse.json({ error: "bad source" }, { status: 400 });
  refreshData();
  return NextResponse.json({ ok: true });
}
