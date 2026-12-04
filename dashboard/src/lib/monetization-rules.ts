// Monetization thresholds per platform. ONE place to update when YouTube or Meta change their rules.
// Every number has its official source URL. RULES_CHECKED is the date the pages were last read.
// A program not open to creators in Pakistan gets pakistan: "no" and the page shows that instead of a bar.

export const RULES_CHECKED = "2026-12-04";

export type Metric = "yt_subs" | "yt_hours_365d" | "yt_shorts_90d" | "yt_uploads_90d" | "ig_followers" | "fb_followers";
export type Requirement = { metric: Metric; target: number; label: string; /** rolling window in days */ window?: number };
export type Program = {
  id: string;
  platform: "youtube" | "facebook" | "instagram";
  name: string;
  /** What the program pays or unlocks, plain words. */
  what: string;
  pakistan: "yes" | "no" | "unclear";
  pakistanNote: string;
  /** Alternatives: the program is reached when every requirement of ANY one path is met. */
  paths: Requirement[][];
  /** Conditions the dashboard cannot measure. */
  extra: string[];
  sources: { label: string; url: string }[];
};

export const PROGRAMS: Program[] = [
  {
    id: "ypp", platform: "youtube", name: "YouTube Partner Program (ad revenue)",
    what: "Share of ad and Premium revenue on long videos and Shorts.",
    pakistan: "yes",
    pakistanNote: "From 1 Feb 2027 NEW applicants need 8,000 watch hours or 20M Shorts views (members already in are not affected), so applying before then matters.",
    paths: [
      [{ metric: "yt_subs", target: 1000, label: "Subscribers" },
       { metric: "yt_shorts_90d", target: 10_000_000, label: "Shorts views, last 90 days", window: 90 }],
      [{ metric: "yt_subs", target: 1000, label: "Subscribers" },
       { metric: "yt_hours_365d", target: 4000, label: "Long-video watch hours, last 12 months", window: 365 }],
    ],
    extra: ["2-Step Verification on the Google account", "One AdSense account linked", "No active Community Guidelines strikes", "Advanced features enabled (phone verification)"],
    sources: [
      { label: "YPP overview", url: "https://support.google.com/youtube/answer/72851" },
      { label: "YPP countries (Pakistan listed)", url: "https://support.google.com/youtube/answer/7101720?hl=en" },
      { label: "2027 changes", url: "https://support.google.com/youtube/answer/12843009?hl=en" },
    ],
  },
  {
    id: "ypp-fan", platform: "youtube", name: "Fan funding tier (500 subscribers)",
    what: "Super Thanks, memberships and Shopping before full YPP.",
    pakistan: "no",
    pakistanNote: "Not offered in Pakistan: Pakistan is not on the expanded-YPP country list, so the channel goes straight to the full 1,000-subscriber tier above.",
    paths: [], extra: [],
    sources: [{ label: "Expanded YPP countries", url: "https://support.google.com/youtube/answer/13429240?hl=en" }],
  },
  {
    id: "fb-stars", platform: "facebook", name: "Facebook Stars",
    what: "Viewers buy Stars and send them on Reels and videos; Meta pays the Page for them.",
    pakistan: "yes",
    pakistanNote: "Pakistan is on the Stars country list. Not confirmed on an official page: whether payouts reach a Pakistani account (minimum payout USD 25).",
    paths: [[{ metric: "fb_followers", target: 500, label: "Page followers (held for 30 days)" }]],
    extra: ["Followers must stay at 500+ for 30 days in a row", "Age 18+, payout account and tax info", "Follow Partner and Content Monetization policies"],
    sources: [
      { label: "Stars eligibility", url: "https://www.facebook.com/business/help/300444652164185" },
      { label: "Stars countries", url: "https://www.facebook.com/business/help/1007929749018586" },
      { label: "Payouts", url: "https://www.facebook.com/business/help/194187525195870" },
    ],
  },
  {
    id: "fb-content", platform: "facebook", name: "Content Monetization (ads on Reels and videos)",
    what: "Meta's ad-revenue program; replaced in-stream ads and Reels ads on 31 Aug 2025.",
    pakistan: "no",
    pakistanNote: "Not available in Pakistan (not on the 70-country list), and invite-only everywhere. The old 5,000 followers / 60,000 minutes rule no longer applies.",
    paths: [], extra: [],
    sources: [
      { label: "Eligibility", url: "https://www.facebook.com/business/help/1049081556813520" },
      { label: "Countries", url: "https://www.facebook.com/business/help/267128784014981" },
    ],
  },
  {
    id: "fb-subs", platform: "facebook", name: "Facebook Subscriptions",
    what: "Monthly fan subscriptions.",
    pakistan: "no",
    pakistanNote: "Not available in Pakistan (invite-only outside 37 listed countries). Needs 10,000 followers where offered.",
    paths: [], extra: [],
    sources: [{ label: "Subscriptions", url: "https://creators.facebook.com/tools/subscriptions/" }],
  },
  {
    id: "ig-gifts", platform: "instagram", name: "Instagram Gifts",
    what: "Viewers send gifts on Reels.",
    pakistan: "no",
    pakistanNote: "Not available in Pakistan (not on the country list). Needs 500 followers where offered.",
    paths: [], extra: [],
    sources: [{ label: "Gifts", url: "https://help.instagram.com/738469380549477" }],
  },
  {
    id: "ig-subs", platform: "instagram", name: "Instagram Subscriptions",
    what: "Monthly fan subscriptions.",
    pakistan: "no",
    pakistanNote: "Not available in Pakistan. Needs 10,000 followers where offered.",
    paths: [], extra: [],
    sources: [{ label: "Subscriptions", url: "https://help.instagram.com/478012211024479" }],
  },
  {
    id: "ig-other", platform: "instagram", name: "Ads, bonuses, badges",
    what: "Instagram has no creator ad-revenue share. Bonuses are invite-only tests; Badges pay on Live only.",
    pakistan: "unclear",
    pakistanNote: "Nothing open to automated Reels from Pakistan. Instagram is reach for now: it feeds YouTube and Facebook.",
    paths: [], extra: [],
    sources: [{ label: "Instagram earning tools", url: "https://help.instagram.com/427415519366046" }],
  },
];
