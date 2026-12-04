import { NextResponse } from "next/server";
import { db } from "@/lib/supabase";
import { isOwner } from "@/lib/role";
import { cleanNote, NOTES_KEY, AccountNotes } from "@/lib/accounts";

/** Owner-only: save the login notes (email, which login, phone, free text) for one channel account.
 * Never passwords or codes; the page says so and these fields are plain text in the settings table. */
export async function PUT(req: Request) {
  if (!(await isOwner())) return NextResponse.json({ error: "Owner only" }, { status: 403 });
  const edit = cleanNote(await req.json().catch(() => null));
  if (!edit) return NextResponse.json({ error: "Invalid note" }, { status: 400 });
  const { data, error } = await db().from("settings").select("value").eq("key", NOTES_KEY).maybeSingle();
  if (error) return NextResponse.json({ error: "Database error" }, { status: 500 });
  const notes = ((data?.value as AccountNotes) ?? {}) as AccountNotes;
  notes[edit.channel] = { ...(notes[edit.channel] ?? {}), [edit.platform]: { ...edit.note, updated_at: new Date().toISOString() } };
  const { error: saveError } = await db().from("settings").upsert({ key: NOTES_KEY, value: notes }, { onConflict: "key" });
  if (saveError) return NextResponse.json({ error: "Database error" }, { status: 500 });
  return NextResponse.json({ ok: true });
}
