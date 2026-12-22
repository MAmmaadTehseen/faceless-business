"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "@/components/Toast";

type Job = {
  id: number; run: number; workflow: string; name: string; url: string; status: string;
  step: string; stepNo: number; steps: number; startedAt: string | null; pct: number; etaSec: number | null;
};
type Ev =
  | { type: "ping" }
  | { type: "jobs"; jobs: Job[] }
  | { type: "db"; table: string; event: string; row: Record<string, unknown> };

const PLATFORM: Record<string, string> = { youtube: "YouTube", instagram: "Instagram", facebook: "Facebook" };

function eta(sec: number | null) {
  if (sec === null) return "";
  if (sec < 60) return "under a minute left";
  const m = Math.round(sec / 60);
  return m < 60 ? `~${m} min left` : `~${Math.floor(m / 60)} h ${m % 60} min left`;
}

// Live view of running jobs plus instant refresh when something posts or changes.
// `filter` limits the cards to one channel key (matched in the job name).
// `stream` is false on Vercel (CPU limit): jobs load once on page open and with the Refresh
// button; no open stream, no timers, no page refresh on database events.
export function LiveRuns({ filter, stream = true }: { filter?: string; stream?: boolean }) {
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [connected, setConnected] = useState(false);
  const [loading, setLoading] = useState(false);
  const router = useRouter();
  const refreshTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const loadOnce = useCallback(async () => {
    setLoading(true);
    try {
      const r = await fetch("/api/live?once=1", { cache: "no-store" });
      const j = r.ok ? await r.json() : null;
      setJobs(Array.isArray(j?.jobs) ? j.jobs : []);
      setConnected(r.ok);
    } catch { setJobs(prev => prev ?? []); setConnected(false); }
    setLoading(false);
  }, []);

  useEffect(() => {
    if (!stream) { loadOnce(); return; }
    const es = new EventSource("/api/live");
    es.onopen = () => setConnected(true);
    es.onerror = () => setConnected(false);
    es.onmessage = m => {
      let e: Ev;
      try { e = JSON.parse(m.data); } catch { return; }
      if (e.type === "jobs") setJobs(e.jobs);
      if (e.type === "db") {
        const r = e.row;
        if (e.table === "publications" && ["live", "published"].includes(String(r.status)) && e.event === "UPDATE")
          toast(`Uploaded to ${PLATFORM[String(r.platform)] ?? r.platform}: ${String(r.content_id ?? "").replace(/^[a-z]+-\d{4}-\d\d-\d\d-/, "")}`);
        if (e.table === "publications" && r.status === "failed")
          toast(`${PLATFORM[String(r.platform)] ?? r.platform} upload failed: ${String(r.content_id ?? "")}`);
        // Debounced: a burst of row changes becomes one refresh of the server data.
        if (refreshTimer.current) clearTimeout(refreshTimer.current);
        refreshTimer.current = setTimeout(() => router.refresh(), 2500);
      }
    };
    return () => { es.close(); if (refreshTimer.current) clearTimeout(refreshTimer.current); };
  }, [router, stream, loadOnce]);

  const shown = (jobs ?? []).filter(j => !filter || filter === "all" || j.name.toLowerCase().includes(filter) || j.workflow.toLowerCase().includes(filter));
  return (
    <div>
      <p className="cr-sub" style={{ display: "flex", alignItems: "center", gap: 6 }}>
        <span aria-hidden style={{ width: 8, height: 8, borderRadius: 4, background: connected ? "var(--ok, #22c55e)" : "var(--border)", display: "inline-block" }} />
        {jobs === null ? (stream ? "Connecting to live updates…" : "Loading runs…") : shown.length ? `${shown.length} ${shown.length === 1 ? "job" : "jobs"} running` : "No runs in flight."}
        {!stream && <button type="button" className="cr-link" style={{ marginLeft: "auto" }} onClick={loadOnce} disabled={loading}>{loading ? "Refreshing…" : "Refresh"}</button>}
      </p>
      {shown.map(j => (
        <a key={j.id} href={j.url} target="_blank" rel="noreferrer" className="card" style={{ display: "block", marginTop: 8, padding: "10px 12px" }}>
          <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
            <b style={{ minWidth: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{j.workflow} · {j.name}</b>
            <span className="cr-sub">{j.pct}%</span>
          </div>
          <div role="progressbar" aria-valuenow={j.pct} aria-valuemin={0} aria-valuemax={100} aria-label={`${j.name} progress`}
            style={{ height: 6, borderRadius: 3, background: "var(--border)", marginTop: 6, overflow: "hidden" }}>
            <div style={{ width: `${j.pct}%`, height: "100%", background: "var(--accent)", transition: "width 1s linear" }} />
          </div>
          <p className="cr-sub" style={{ marginTop: 4 }}>
            {j.status === "queued" ? "Waiting for a runner" : `Step ${j.stepNo} of ${j.steps}: ${j.step}`}{j.etaSec !== null && j.status !== "queued" ? ` · ${eta(j.etaSec)}` : ""}
          </p>
        </a>
      ))}
    </div>
  );
}
