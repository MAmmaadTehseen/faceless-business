"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "./Toast";

type Note = { email?: string; login?: string; phone?: string; notes?: string; updated_at?: string };
const LABEL = { youtube: "YouTube", instagram: "Instagram", facebook: "Facebook" } as const;
const HINT = {
  youtube: "Google account that owns the brand channel",
  instagram: "Instagram login (email or phone)",
  facebook: "Facebook profile that manages the Page",
} as const;

/** Owner notes for one account: which email/login/phone, plus free text. Never passwords or codes. */
export function AccountNotesForm({ channel, platform, initial }: { channel: string; platform: keyof typeof LABEL; initial: Note }) {
  const router = useRouter();
  const [v, setV] = useState<Note>(initial);
  const [busy, setBusy] = useState(false);
  const dirty = (["email", "login", "phone", "notes"] as const).some((k) => (v[k] ?? "") !== (initial[k] ?? ""));
  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    const r = await fetch("/api/accounts", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ channel, platform, fields: { email: v.email ?? "", login: v.login ?? "", phone: v.phone ?? "", notes: v.notes ?? "" } }),
    }).catch(() => null);
    setBusy(false);
    if (r?.ok) { toast(`${LABEL[platform]} notes saved`); router.refresh(); }
    else toast((await r?.json().catch(() => null))?.error ?? "Save failed");
  }
  const input = (k: "email" | "login" | "phone", label: string, placeholder: string, type = "text") =>
    <label className="block text-xs text-muted">{label}
      <input type={type} value={v[k] ?? ""} placeholder={placeholder} autoComplete="off" maxLength={k === "phone" ? 40 : 200}
        onChange={(e) => setV({ ...v, [k]: e.target.value })} className="mt-1 w-full" />
    </label>;
  return <form onSubmit={save} className="space-y-2">
    <p className="text-xs text-muted">{HINT[platform]}</p>
    <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
      {input("email", "Email used", "name@gmail.com", "email")}
      {input("login", "Which login", platform === "youtube" ? "Google account / brand account" : "e.g. personal profile")}
      {input("phone", "Phone used", "+92 …", "tel")}
    </div>
    <label className="block text-xs text-muted">Notes
      <textarea value={v.notes ?? ""} maxLength={1000} rows={2} placeholder="Anything to remember (no passwords)"
        onChange={(e) => setV({ ...v, notes: e.target.value })} className="mt-1 w-full" />
    </label>
    <div className="flex items-center gap-3">
      <button className="btn" disabled={!dirty || busy}>{busy ? "Saving…" : "Save"}</button>
      {initial.updated_at && <span className="text-xs text-muted">Saved {new Date(initial.updated_at).toLocaleDateString()}</span>}
    </div>
  </form>;
}
