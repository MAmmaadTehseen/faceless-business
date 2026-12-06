/** Per-platform publication state, shared by the content list, filters and tests (client-safe).
 * One content item can be public on YouTube/Instagram while its Facebook Reel waits for a peak-time
 * slot (status live + publish_at in the future, since 2026-12-05): it counts as live, with a hint. */
type Pub = { platform: string; status: string; privacy?: string | null; publish_at?: string | null };

export function isLiveNow(p: Pub, now = Date.now()): boolean {
  return ["live", "published"].includes(p.status) && p.privacy === "public" && (!p.publish_at || Date.parse(p.publish_at) <= now);
}
export function isScheduled(p: Pub, now = Date.now()): boolean {
  if (["failed", "killed", "queued"].includes(p.status)) return false;
  return p.status === "scheduled" || p.privacy === "scheduled" || (!!p.publish_at && Date.parse(p.publish_at) > now);
}

const SHORT: Record<string, string> = { youtube: "YT", instagram: "IG", facebook: "FB", hub: "Hub" };
const hhmm = (iso: string, now: number) => {
  const d = new Date(iso), sameDay = d.toISOString().slice(0, 10) === new Date(now).toISOString().slice(0, 10);
  const t = d.toISOString().slice(11, 16);
  return sameDay ? `${t} UTC` : `${d.toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" })} ${t} UTC`;
};

/** "YT ✓ IG ✓ FB 7 Dec 01:00 UTC": one entry per platform; only when platforms disagree. */
export function platformHint(pubs: Pub[], now = Date.now()): string {
  const parts = pubs.filter((p) => p.platform !== "hub").map((p) =>
    isLiveNow(p, now) ? `${SHORT[p.platform] ?? p.platform} ✓`
      : isScheduled(p, now) && p.publish_at ? `${SHORT[p.platform] ?? p.platform} ${hhmm(p.publish_at, now)}`
        : `${SHORT[p.platform] ?? p.platform} ${p.status}`);
  const live = pubs.filter((p) => isLiveNow(p, now)).length;
  return live > 0 && live < pubs.filter((p) => p.platform !== "hub").length ? parts.join(" · ") : "";
}
