import "server-only";
import { db } from "./supabase";

/** Accounts directory, copied from channels/<key>/channel.json (handles) and setup notes (Page IDs).
 * Live names and links from the health check (settings.integration_health) override these. */
export type AccountChannel = {
  key: string; name: string; youtube: string; instagram: string; facebook: string; note?: string;
};

export const ACCOUNT_CHANNELS: AccountChannel[] = [
  { key: "escapevelocity", name: "Escape Velocity", youtube: "escapevelocitydaily", instagram: "escapevelocitydaily", facebook: "1332366579971138" },
  { key: "tentongues", name: "Ten Tongues", youtube: "tentongues", instagram: "ten.tongues", facebook: "" },
  { key: "worldinnumbers", name: "World in Numbers", youtube: "worldinnumbersexplained", instagram: "worldinnumbers.daily", facebook: "worldinnumbersexplained" },
  { key: "howitworksdrawn", name: "How It Works, Drawn", youtube: "howitworksdrawn", instagram: "howitworksdrawn", facebook: "61597044127613" },
  { key: "hiddenpowers", name: "Hidden Powers", youtube: "hiddenpowersdaily", instagram: "hiddenpowersdaily", facebook: "61597162022151" },
  { key: "whereitallbegan", name: "Where It All Began", youtube: "whereitallbegandaily", instagram: "whereitallbegandaily", facebook: "61597186171346" },
  { key: "islamheritage", name: "Islam Heritage Daily", youtube: "islamheritagedaily", instagram: "islamheritagedaily", facebook: "61596903763569" },
  { key: "filmreview", name: "Frame and Argument", youtube: "frameandargument", instagram: "frameandargument", facebook: "", note: "Film recaps" },
  { key: "futurework", name: "Future Work Explained", youtube: "futurework.explained", instagram: "futurework.explained", facebook: "1374834792385851", note: "Frozen" },
  { key: "tradewinds", name: "Trade Winds Report", youtube: "tradewindsreport", instagram: "tradewindsreport", facebook: "1310314432174777", note: "Frozen" },
];

export const PLATFORMS = ["youtube", "instagram", "facebook"] as const;
export type AccountPlatform = (typeof PLATFORMS)[number];
export const NOTE_FIELDS = ["email", "login", "phone", "notes"] as const;
export type NoteField = (typeof NOTE_FIELDS)[number];
export type AccountNote = Partial<Record<NoteField, string>> & { updated_at?: string };
export type AccountNotes = Record<string, Partial<Record<AccountPlatform, AccountNote>>>;

export type Status = "green" | "amber" | "red";
export type Check = {
  status: Status; detail: string; fix: string; checked_at: string;
  identity?: { title?: string; name?: string; username?: string; handle?: string; id?: string; link?: string };
  days_left?: number | null; missing?: string[];
  runs?: Record<string, { conclusion: string; at: string | null; url: string | null }>;
};
export type HealthReport = {
  checked_at: string; source: string; run_url: string | null;
  global: Record<string, Check>;
  channels: Record<string, { name: string; youtube: Check; instagram: Check; facebook: Check; secrets: Check }>;
};

export const NOTES_KEY = "account_directory";
export const HEALTH_KEY = "integration_health";
export const NOTE_LIMITS: Record<NoteField, number> = { email: 200, login: 200, phone: 40, notes: 1000 };

export async function getAccountsData(): Promise<{ health: HealthReport | null; notes: AccountNotes }> {
  const { data, error } = await db().from("settings").select("key,value").in("key", [NOTES_KEY, HEALTH_KEY]);
  if (error) throw new Error(error.message);
  const map = Object.fromEntries((data ?? []).map((r) => [r.key, r.value]));
  return { health: (map[HEALTH_KEY] as HealthReport) ?? null, notes: (map[NOTES_KEY] as AccountNotes) ?? {} };
}

export function youtubeUrl(handle: string) { return `https://www.youtube.com/@${handle}`; }
export function instagramUrl(handle: string) { return `https://www.instagram.com/${handle}/`; }
export function facebookUrl(idOrHandle: string) {
  return /^\d+$/.test(idOrHandle) ? `https://www.facebook.com/profile.php?id=${idOrHandle}` : `https://www.facebook.com/${idOrHandle}`;
}

/** A check older than this is shown amber whatever it said: the checker itself may be broken. */
export const STALE_HOURS = 13;
export function isStale(at: string | null | undefined, now = Date.now()) {
  return !at || now - Date.parse(at) > STALE_HOURS * 3600_000;
}

const RANK: Record<Status, number> = { green: 0, amber: 1, red: 2 };
/** Worst status of a set of checks; stale or missing checks count as amber. */
export function worst(checks: (Check | undefined)[], now = Date.now()): Status {
  let out: Status = "green";
  for (const c of checks) {
    const s: Status = !c ? "amber" : isStale(c.checked_at, now) && c.status === "green" ? "amber" : c.status;
    if (RANK[s] > RANK[out]) out = s;
  }
  return out;
}

/** Validates one owner edit. Plain text only, bounded length; unknown channels/platforms/fields are refused. */
export function cleanNote(body: unknown): { channel: string; platform: AccountPlatform; note: AccountNote } | null {
  if (!body || typeof body !== "object") return null;
  const b = body as Record<string, unknown>;
  if (typeof b.channel !== "string" || !ACCOUNT_CHANNELS.some((c) => c.key === b.channel)) return null;
  if (!PLATFORMS.includes(b.platform as AccountPlatform)) return null;
  const fields = (b.fields ?? {}) as Record<string, unknown>;
  if (typeof fields !== "object" || Object.keys(fields).some((k) => !NOTE_FIELDS.includes(k as NoteField))) return null;
  const note: AccountNote = {};
  for (const f of NOTE_FIELDS) {
    const v = fields[f];
    if (v == null) continue;
    if (typeof v !== "string") return null;
    const s = v.replace(/[\u0000-\u0009\u000b-\u001f\u007f]/g, "").trim();
    if (s.length > NOTE_LIMITS[f]) return null;
    if (s) note[f] = s;
  }
  return { channel: b.channel, platform: b.platform as AccountPlatform, note };
}
