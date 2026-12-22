"use client";
import { useEffect, useRef } from "react";

/** On Vercel every request is billed CPU: nothing polls faster than once a minute there. */
export const ON_VERCEL = process.env.NEXT_PUBLIC_ON_VERCEL === "1";
export const pollMs = (ms: number) => (ON_VERCEL ? Math.max(60_000, ms) : ms);

/**
 * Calls `fn` every `ms` while `active` and the tab is visible. A hidden tab sends nothing;
 * coming back runs one call at once (if a period has passed) and resumes.
 */
export function usePoll(fn: () => void | Promise<void>, ms: number, active: boolean) {
  const saved = useRef(fn);
  saved.current = fn;
  useEffect(() => {
    if (!active) return;
    const every = pollMs(ms);
    let timer: ReturnType<typeof setInterval> | null = null;
    let last = Date.now();
    const tick = () => { last = Date.now(); void saved.current(); };
    const start = () => { if (!timer && !document.hidden) timer = setInterval(tick, every); };
    const stop = () => { if (timer) clearInterval(timer); timer = null; };
    const visibility = () => {
      if (document.hidden) return stop();
      if (Date.now() - last >= every) tick();
      start();
    };
    start();
    document.addEventListener("visibilitychange", visibility);
    return () => { stop(); document.removeEventListener("visibilitychange", visibility); };
  }, [ms, active]);
}
