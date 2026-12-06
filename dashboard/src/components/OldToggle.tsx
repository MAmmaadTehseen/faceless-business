"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "./Toast";

/** Show or hide old-style videos (before daily Shorts) across the whole dashboard. */
export function OldToggle({ on, owner }: { on: boolean; owner: boolean }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  if (!owner) return on ? <span className="text-xs text-muted">Old videos included</span> : null;
  return <label className="flex items-center gap-2 text-sm" title="Old-style videos: everything before the daily Shorts started (4 Dec 2026)">
    <input type="checkbox" checked={on} disabled={busy} onChange={async (e) => {
      setBusy(true);
      const r = await fetch("/api/show-old", { method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ show: e.target.checked }) }).catch(() => null);
      setBusy(false);
      if (r?.ok) { toast(e.target.checked ? "Old videos shown everywhere" : "Old videos hidden"); router.refresh(); }
      else toast("Could not change it");
    }} />
    {busy ? "Updating…" : "Show old videos"}
  </label>;
}
