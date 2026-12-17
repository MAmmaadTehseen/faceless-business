// Channel metadata, copied from channels/<key>/channel.json so the dashboard
// needs no filesystem access at runtime. Keep in sync when a channel.json changes.

export type ChannelKey = "futurework" | "tradewinds" | "escapevelocity" | "tentongues" | "filmreview"
  | "worldinnumbers" | "howitworksdrawn" | "hiddenpowers" | "whereitallbegan" | "islamheritage"
  | "aishift" | "leomia" | "pets";
export type ChannelFilter = "all" | ChannelKey;

export type ChannelMeta = {
  key: ChannelKey;
  name: string;
  /** Short label for tight spaces (stat tiles, mobile pills). */
  short: string;
  handle: string;
  /** style.accent RGB */
  accent: [number, number, number];
  /** Brand palette used for badges: background from style.bg, text from style.accent. */
  brand: { bg: string; fg: string };
  schedule: string;
  /** Daily-Shorts lab channel (daily-shorts.yml): no long videos, no produce/shorts workflow buttons. */
  lab?: boolean;
};

export const CHANNELS: ChannelMeta[] = [
  {
    key: "futurework", name: "Future Work Explained", short: "Future Work", handle: "futurework.explained",
    accent: [251, 191, 36], brand: { bg: "#172448", fg: "#fbbf24" }, schedule: "Mon · Wed · Fri 06:00 UTC",
  },
  {
    key: "tradewinds", name: "Trade Winds Report", short: "Trade Winds", handle: "tradewindsreport",
    accent: [231, 196, 122], brand: { bg: "#3a1a22", fg: "#e7c47a" }, schedule: "Tue · Thu · Sat 11:00 UTC",
  },
  {
    key: "escapevelocity", name: "Escape Velocity", short: "Escape Velocity", handle: "escapevelocitydaily",
    accent: [34, 211, 238], brand: { bg: "#0a1220", fg: "#22d3ee" }, schedule: "Mon · Thu · Sun 16:00 UTC",
  },
  {
    key: "tentongues", name: "Ten Tongues", short: "Ten Tongues", handle: "tentongues",
    accent: [167, 139, 250], brand: { bg: "#140e24", fg: "#a78bfa" }, schedule: "Daily 07:00 UTC + 10 Shorts",
  },
  {
    key: "filmreview", name: "Frame and Argument", short: "Frame & Argument", handle: "frameandargument",
    accent: [232, 93, 117], brand: { bg: "#0f172a", fg: "#e85d75" }, schedule: "Film recaps, as approved",
  },
  {
    key: "worldinnumbers", name: "World in Numbers", short: "World in Numbers", handle: "worldinnumbersexplained",
    accent: [52, 211, 153], brand: { bg: "#0a1816", fg: "#34d399" }, schedule: "Daily Short", lab: true,
  },
  {
    key: "howitworksdrawn", name: "How It Works, Drawn", short: "How It Works", handle: "howitworksdrawn",
    accent: [251, 146, 60], brand: { bg: "#1c120a", fg: "#fb923c" }, schedule: "Daily Short", lab: true,
  },
  {
    key: "hiddenpowers", name: "Hidden Powers", short: "Hidden Powers", handle: "hiddenpowersdaily",
    accent: [232, 121, 249], brand: { bg: "#180a1e", fg: "#e879f9" }, schedule: "Daily Short", lab: true,
  },
  {
    key: "whereitallbegan", name: "Where It All Began", short: "Where It Began", handle: "whereitallbegandaily",
    accent: [250, 204, 21], brand: { bg: "#1a1408", fg: "#facc15" }, schedule: "Daily Short", lab: true,
  },
  {
    key: "islamheritage", name: "Islam Heritage Daily", short: "Islam Heritage", handle: "islamheritagedaily",
    accent: [45, 212, 191], brand: { bg: "#081a1c", fg: "#2dd4bf" }, schedule: "Daily Short (review period)", lab: true,
  },
  {
    key: "aishift", name: "AI Shift Today", short: "AI Shift", handle: "aishifttoday",
    accent: [190, 242, 100], brand: { bg: "#0b0d10", fg: "#bef264" }, schedule: "Daily Short", lab: true,
  },
  {
    key: "leomia", name: "The Leo & Mia Show", short: "Leo & Mia", handle: "theleoandmiashow",
    accent: [255, 201, 60], brand: { bg: "#2ec4b6", fg: "#ffc93c" }, schedule: "Daily cartoon Short", lab: true,
  },
  {
    key: "pets", name: "Biscuit & Pepper", short: "Biscuit & Pepper", handle: "biscuitandpeppertoons",
    accent: [255, 201, 60], brand: { bg: "#9b5de5", fg: "#ffc93c" }, schedule: "Daily cartoon Short", lab: true,
  },
];

/** Owner dropped these on 2026-12-04. Old links and history still resolve; pickers, tiles and chips hide them. */
export const RETIRED_CHANNELS = new Set<string>(["futurework", "tradewinds", "filmreview"]);
export const ACTIVE_CHANNELS = CHANNELS.filter((c) => !RETIRED_CHANNELS.has(c.key));

export const CHANNEL_KEYS = CHANNELS.map((c) => c.key) as ChannelKey[];
export const DEFAULT_CHANNEL: ChannelKey = "futurework";
export const CHANNEL_COOKIE = "fb_channel";

export function isChannelKey(v: unknown): v is ChannelKey {
  return typeof v === "string" && (CHANNEL_KEYS as string[]).includes(v);
}

export function parseChannelFilter(v: unknown): ChannelFilter {
  return isChannelKey(v) ? v : "all";
}

export function channelMeta(key: string | null | undefined): ChannelMeta | null {
  return CHANNELS.find((c) => c.key === key) ?? null;
}

export function accentCss(meta: ChannelMeta): string {
  const [r, g, b] = meta.accent;
  return `rgb(${r}, ${g}, ${b})`;
}
