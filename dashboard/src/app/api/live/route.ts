import { jobsNow, subscribe, type LiveEvent } from "@/lib/live";

// Server-sent events for the dashboard's live view. Login is enforced by middleware.
// The stream closes after ~4.5 minutes; the browser's EventSource reconnects by itself.
export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 300;

// On Vercel an open stream is billed as CPU for as long as it lives, so there is none:
// ?once=1 returns the running jobs once, and the stream answers 204, which makes
// EventSource stop instead of reconnecting. On our own server (AWS) the stream works as before.
export async function GET(req: Request) {
  if (new URL(req.url).searchParams.get("once") === "1")
    return Response.json({ jobs: await jobsNow().catch(() => []) }, { headers: { "Cache-Control": "private, no-store" } });
  if (process.env.VERCEL) return new Response(null, { status: 204, headers: { "Cache-Control": "no-store" } });
  const enc = new TextEncoder();
  let cleanup = () => {};
  const stream = new ReadableStream({
    start(ctrl) {
      let open = true;
      const send = (e: LiveEvent | { type: "ping" }) => {
        if (!open) return;
        try { ctrl.enqueue(enc.encode(`data: ${JSON.stringify(e)}\n\n`)); } catch { close(); }
      };
      const unsub = subscribe(send);
      const ping = setInterval(() => send({ type: "ping" }), 25_000);
      const end = setTimeout(() => close(), 270_000);
      function close() {
        if (!open) return;
        open = false;
        clearInterval(ping); clearTimeout(end); unsub();
        try { ctrl.close(); } catch { /* already closed */ }
      }
      cleanup = close;
      req.signal.addEventListener("abort", close);
      ctrl.enqueue(enc.encode("retry: 3000\n\n"));
      send({ type: "ping" });
    },
    cancel() { cleanup(); },
  });
  return new Response(stream, {
    headers: {
      "Content-Type": "text/event-stream; charset=utf-8",
      "Cache-Control": "no-store, no-transform",
      Connection: "keep-alive",
      "X-Accel-Buffering": "no",
    },
  });
}
