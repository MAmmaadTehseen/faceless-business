import "server-only";
import { cache } from "react";
import { db } from "./supabase";

/** Owner decision 2026-12-05: the dashboard counts only new-style daily Shorts (daily-shorts.yml, content ids
 * containing "-lab-"). Old-style videos (Future Work, Trade Winds, Film Review, and Escape Velocity / Ten Tongues
 * before 2026-12-04) stay in the database and come back when setting `dashboard_show_old` is true
 * (toggle on the Analytics page). The Monetization page reads YouTube's real channel totals and is unaffected. */
export const SHOW_OLD_KEY = "dashboard_show_old";
export const NEW_STYLE_LIKE = "%-lab-%";
export const isNewStyle = (contentId: string | null | undefined) => !!contentId && contentId.includes("-lab-");

/** Read once per request (not data-cached, so a toggle shows at once). */
export const showOld = cache(async (): Promise<boolean> => {
  const { data, error } = await db().from("settings").select("value").eq("key", SHOW_OLD_KEY).maybeSingle();
  if (error) return false;
  return data?.value === true;
});
