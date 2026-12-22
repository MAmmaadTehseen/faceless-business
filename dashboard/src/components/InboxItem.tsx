"use client";
import Link from "./ScopeLink";
import { toast } from "./Toast";
import { RelativeTime } from "./RelativeTime";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Comment } from "@/lib/types";
import { fmtDate } from "@/lib/format";
import { PlatformName } from "@/components/PlatformMark";

export function InboxItem({
  comment,
  videoTitle,
  owner,
  channel,
  url,
  contentId,
  held = false,
  channelName,
  translation,
}: {
  comment: Comment;
  videoTitle: string;
  owner: boolean;
  channel?: string | null;
  url?: string;
  contentId?: string;
  /** Held-replies view: show the draft inline with one-tap Approve/Skip. */
  held?: boolean;
  channelName?: string;
  /** English translations from setting comment_translations (null/absent = already English). */
  translation?: { comment_en?: string | null; reply_en?: string | null };
}) {
  const [open, setOpen] = useState(false);
  const drawer = useRef<HTMLElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    function keyboard(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
      if (e.key === "Tab") {
        const focusable = drawer.current?.querySelectorAll<HTMLElement>('button:not(:disabled), textarea, a[href]');
        if (!focusable?.length) return;
        const first = focusable[0], last = focusable[focusable.length-1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    }
    const viewport = window.visualViewport;
    const resize = () => { if(drawer.current && viewport) {drawer.current.style.setProperty("--reply-height", `${viewport.height}px`);drawer.current.style.setProperty("--reply-top", `${viewport.offsetTop}px`);} };
    resize(); viewport?.addEventListener("resize",resize); viewport?.addEventListener("scroll",resize);
    document.addEventListener("keydown", keyboard);
    return () => {viewport?.removeEventListener("resize",resize);viewport?.removeEventListener("scroll",resize);document.body.style.overflow = previous; document.removeEventListener("keydown",keyboard); opener.current?.focus();};
  }, [open]);
  const [text, setText] = useState(comment.draft_reply ?? "");
  const replyEn = translation?.reply_en ?? null;
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [done, setDone] = useState<string | null>(null);
  const router = useRouter();
  const [liked, setLiked] = useState(comment.liked);

  async function call(action: "reply" | "skip" | "like") {
    setBusy(action);
    setError("");
    try {
      const res = await fetch(`/api/comments/${comment.id}/${action}`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: action === "reply" ? JSON.stringify({ text }) : undefined,
      });
      setBusy(null);
      const json = await res.json().catch(() => ({}));
      if (!res.ok) return setError(json.error ?? `Failed (${res.status})`);
      toast(
        action === "reply"
          ? "Approved: sends on the next comments run"
          : action === "skip"
            ? "Comment skipped"
            : "Comment liked",
      );
      if (action === "like") setLiked(true);
      else { setOpen(false); setDone(action === "reply" ? "approved" : "skipped"); }
      router.refresh(); // drop pages kept in the browser so the change shows everywhere
    } catch {
      setError("Could not reach the server. Try again.");
      toast("Action failed. Try again.");
    } finally {
      setBusy(null);
    }
  }

  if (done) return null;

  return (
    <div className={`inbox-conversation ${comment.reply_status === "sent" ? "inbox-replied" : ""}`}><span className="avatar" aria-hidden>{(comment.author ?? "A").slice(0,1).toUpperCase()}</span><div className="conversation-copy">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted">
        <span className="series-dot" title={comment.platform} style={{background:"var(--muted)"}}/>
        <span className="truncate font-medium text-fg">
          {comment.author ?? "Viewer"}
        </span>
        <RelativeTime value={comment.posted_at} />
        <PlatformName platform={comment.platform} />
        {contentId && <Link prefetch={false} className="btn" href={`/content/${encodeURIComponent(contentId)}`}>View video →</Link>}
        {comment.flagged && (
          <details><summary className="status-chip badge-alert">needs review</summary><p>{comment.flag_reason || "Review this reply before sending."}</p></details>
        )}
        {url && <details className="row-details"><summary>Details</summary><p>{videoTitle || "Unknown video"}</p>
          <a
            className="text-muted"
            href={
              comment.platform === "youtube"
                ? `${url}&lc=${encodeURIComponent(comment.platform_comment_id)}`
                : url
            }
            target="_blank"
            rel="noreferrer"
          >
            Open on platform
          </a></details>
        }
      </div>
      <p className="text-sm conversation-preview">
        {comment.text}
      </p>
      {translation?.comment_en && <p className="text-xs text-muted">Translation: {translation.comment_en}</p>}
      {owner && held && comment.reply_status === "drafted" ? (
        <div className="space-y-2">
          <p className="text-xs text-muted">{[channelName, videoTitle].filter(Boolean).join(" · ")}</p>
          <textarea className="w-full text-sm" rows={3} value={text} onChange={(e) => setText(e.target.value)} aria-label="Draft reply" />
          {replyEn && text === (comment.draft_reply ?? "") && <p className="text-xs text-muted">Translation: {replyEn}</p>}
          {error && <p className="text-xs text-alert-fg">{error}</p>}
          <div className="flex flex-wrap gap-2">
            <button className="btn btn-primary" disabled={!!busy || !text.trim()} onClick={() => call("reply")}>{busy === "reply" ? "Approving..." : "Approve"}</button>
            <button className="btn" disabled={!!busy} onClick={() => call("skip")}>Skip</button>
          </div>
        </div>
      ) : comment.reply_status === "approved" ? (
        <div className="border-l border-border pl-3 text-sm">
          <p>{comment.draft_reply}</p>
          {replyEn && <p className="text-xs text-muted">Translation: {replyEn}</p>}
          <span className="text-xs text-muted">approved · posts on the next comments run</span>
        </div>
      ) : comment.reply_status === "sent" ? (
        <div className="border-l border-border pl-3 text-sm">
          <p>{comment.reply_text || comment.draft_reply || "replied automatically"}</p>
          {replyEn && <p className="text-xs text-muted">Translation: {replyEn}</p>}
          <span className="text-xs text-muted">
            replied {fmtDate(comment.reply_sent_at ?? null)} ·{" "}
            {comment.reply_text ? "owner" : "auto"}
          </span>
        </div>
      ) : owner &&
        ["new", "drafted", "failed"].includes(comment.reply_status) ? (
        <>
          <button ref={opener} className="btn" onClick={() => setOpen(true)}>Reply →</button>
          {open && <div className="reply-backdrop" onClick={() => setOpen(false)}><section ref={drawer} className="reply-drawer" role="dialog" aria-modal="true" aria-label="Reply to comment" onClick={e => e.stopPropagation()}><button autoFocus className="btn float-right" onClick={() => setOpen(false)}>Close ×</button><h2 className="text-base font-semibold">{comment.author ?? "Viewer"}</h2><p className="text-muted text-sm mt-6">{comment.text}</p>
          <div className="reply-composer"><textarea
            className="w-full"
            rows={3}
            value={text}
            placeholder="Reply..."
            onChange={(e) => setText(e.target.value)}
          />
          {error && <p className="text-xs text-alert-fg">{error}</p>}
          <div className="flex flex-wrap gap-2">
            <button
              className="btn btn-primary"
              disabled={!!busy || !text.trim()}
              onClick={() => call("reply")}
            >
              {busy === "reply" ? "Approving..." : "Approve"}
            </button>
            <button
              className="btn"
              disabled={!!busy}
              onClick={() => call("skip")}
            >
              Dismiss
            </button>
            <button
              className="btn"
              disabled={!!busy || comment.platform !== "facebook" || liked}
              onClick={() => call("like")}
            >
              {busy === "like" ? "..." : liked ? "Liked" : "Like"}
            </button>
          </div></div></section></div>}
        </>
      ) : null}
    </div></div>
  );
}
