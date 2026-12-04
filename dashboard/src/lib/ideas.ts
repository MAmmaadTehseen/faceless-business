import "server-only";
import { db } from "./supabase";

/** Viewers' video ideas from comments (pipeline/engage.py): lab/words channels keep them in
 * settings topic_suggestions_<key>; long-video channels add topic_queue rows (added_by 'comment'). */
export type Idea = {
  source: "setting" | "queue"; channel: string; topic: string; comment: string;
  platform: string; at: string | null; status: string; ref: string;
};
type Suggestion = { topic?: string; comment_id?: number | string; platform?: string; comment?: string; at?: string; status?: string };

export async function getIdeas(): Promise<Idea[]> {
  const [sets, queue] = await Promise.all([
    db().from("settings").select("key,value").like("key", "topic_suggestions_%"),
    db().from("topic_queue").select("id,channel,topic,source_headline,status,created_at").eq("added_by", "comment")
      .order("created_at", { ascending: false }).limit(200),
  ]);
  if (sets.error) throw new Error(sets.error.message);
  if (queue.error) throw new Error(queue.error.message);
  const out: Idea[] = [];
  for (const row of sets.data ?? []) {
    const channel = String(row.key).slice("topic_suggestions_".length);
    const list = Array.isArray(row.value) ? (row.value as Suggestion[]) : [];
    list.forEach((s, i) => {
      if (!s?.topic) return;
      out.push({ source: "setting", channel, topic: s.topic, comment: s.comment ?? "", platform: s.platform ?? "",
        at: s.at ?? null, status: s.status ?? "new", ref: `${channel}:${i}:${s.topic}` });
    });
  }
  for (const q of queue.data ?? []) {
    out.push({ source: "queue", channel: q.channel, topic: q.topic, comment: q.source_headline ?? "", platform: "",
      at: q.created_at, status: q.status === "queued" ? "new" : q.status, ref: String(q.id) });
  }
  return out.sort((a, b) => (b.at ?? "").localeCompare(a.at ?? ""));
}
