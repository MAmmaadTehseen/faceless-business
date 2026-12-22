import type { NextConfig } from "next";
const nextConfig: NextConfig = {
  devIndicators: false,
  // Client code reads this to slow or stop polling on Vercel (see src/lib/poll.ts).
  env: { NEXT_PUBLIC_ON_VERCEL: process.env.VERCEL ? "1" : "" },
  // Pages read cached data that changes every few hours; keep visited pages in the browser for
  // 5 minutes so going back to a page is instant. Every write calls router.refresh(), which skips this.
  experimental: { staleTimes: { dynamic: 300, static: 300 } },
  distDir: process.env.DASHBOARD_QA_DIST || ".next",
  async headers() {
    return [{ source: "/sw.js", headers: [{ key: "Cache-Control", value: "no-cache, no-store, must-revalidate" }] }];
  },
};
export default nextConfig;
