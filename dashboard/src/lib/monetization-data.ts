import "server-only";
import { db } from "./supabase";
import { cached } from "./cache";
import type { MonetizationState } from "./monetization";

/** One settings row written by pipeline/monetization.py at the end of every sync (~20-80 KB). */
export const getMonetization = cached("monetization", async (): Promise<MonetizationState | null> => {
  const { data, error } = await db().from("settings").select("value").eq("key", "monetization_stats").maybeSingle();
  if (error) throw new Error(error.message);
  return (data?.value as MonetizationState) ?? null;
});
