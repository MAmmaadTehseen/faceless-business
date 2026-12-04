"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "./Toast";

export function DismissIdea({ source, refId, channel, topic }: { source: string; refId: string; channel: string; topic: string }) {
  const [gone, setGone] = useState(false);
  const [busy, setBusy] = useState(false);
  const router = useRouter();
  if (gone) return <span className="text-xs text-muted">dismissed</span>;
  return <button className="btn" disabled={busy} onClick={async () => {
    setBusy(true);
    const r = await fetch("/api/ideas", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ source, ref: refId, channel, topic }) }).catch(() => null);
    setBusy(false);
    if (r?.ok) { setGone(true); toast("Idea dismissed"); router.refresh(); } else toast("Dismiss failed");
  }}>Dismiss</button>;
}
