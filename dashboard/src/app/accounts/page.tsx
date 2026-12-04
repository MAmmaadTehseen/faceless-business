import { notFound } from "next/navigation";
import { PlatformName } from "@/components/PlatformMark";
import { isOwner } from "@/lib/role";
import { PageHeader } from "@/components/PageHeader";
import { Section } from "@/components/Section";
import { RelativeTime } from "@/components/RelativeTime";
import { ActionButton } from "@/components/ActionButton";
import { AccountNotesForm } from "@/components/AccountNotesForm";
import {
  ACCOUNT_CHANNELS, AccountNotes, PLATFORMS, Check, Status, facebookUrl, getAccountsData, instagramUrl, isStale, worst, youtubeUrl,
} from "@/lib/accounts";

export const dynamic = "force-dynamic";

const GLOBAL_LABEL: Record<string, string> = {
  supabase: "Supabase database", claude: "Claude API", lunaroute: "LunaRoute", github: "GitHub Actions",
  homelab: "Home-server store", drive: "Google Drive (stockpile)",
};
const CHIP: Record<Status, [string, string]> = { green: ["badge-ok", "OK"], amber: ["badge-warn", "Check"], red: ["badge-alert", "Broken"] };

function Chip({ status }: { status: Status }) {
  const [cls, label] = CHIP[status];
  return <span className={`status-chip ${cls}`} style={{ minWidth: 64 }}>{label}</span>;
}

function CheckRow({ label, check, platform }: { label: string; check?: Check; platform?: string }) {
  const name = platform ? <PlatformName platform={platform} label={label} /> : label;
  if (!check) return <div className="flex gap-3 py-1 text-sm"><Chip status="amber" /><b className="w-36 shrink-0">{name}</b><span className="text-muted">Not checked yet.</span></div>;
  const stale = isStale(check.checked_at);
  const status: Status = stale && check.status === "green" ? "amber" : check.status;
  return <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 py-1 text-sm">
    <Chip status={status} />
    <b className="w-36 shrink-0">{name}</b>
    <span className="min-w-0 flex-1">
      {check.detail}
      {check.fix && check.status !== "green" && <span className="block text-muted">Fix: {check.fix}</span>}
      {stale && <span className="block text-muted">This result is old: the health check has not run for a while.</span>}
      {check.runs && <span className="block text-xs text-muted">
        {Object.entries(check.runs).map(([wf, r]) => <span key={wf} className="mr-3">
          {r.url ? <a href={r.url} target="_blank" rel="noreferrer" className="underline">{wf.replace(".yml", "")}</a> : wf.replace(".yml", "")}: {r.conclusion}
        </span>)}
      </span>}
    </span>
    <span className="text-xs text-muted"><RelativeTime value={check.checked_at} /></span>
  </div>;
}

export default async function AccountsPage() {
  if (!(await isOwner())) notFound();
  const { health, notes } = await getAccountsData().catch(() => ({ health: null, notes: {} as AccountNotes }));
  const configured = !!process.env.GITHUB_TOKEN;
  const all = Object.values(health?.channels ?? {}).flatMap((c) => [c.youtube, c.instagram, c.facebook, c.secrets]);
  const counts = { green: 0, amber: 0, red: 0 } as Record<Status, number>;
  for (const c of [...Object.values(health?.global ?? {}), ...all]) counts[worst([c])]++;

  return <div className="space-y-6">
    <PageHeader title="Accounts" blurb="Every channel's accounts and whether each login and service works. Checked every 6 hours."
      action={<ActionButton action="health" label="Check now" configured={configured} />} />

    <div className="card" style={{ borderColor: "var(--warn)" }}>
      <p className="text-sm"><b>No passwords here.</b> Passwords, 2-step codes and tokens belong in your password manager.
        This page only keeps which email, login and phone each account uses.</p>
    </div>

    {health ? <p className="text-sm text-muted">
      Last check <RelativeTime value={health.checked_at} /> ({health.source === "github" ? "GitHub" : "local run"})
      {health.run_url && <> · <a className="underline" href={health.run_url} target="_blank" rel="noreferrer">run log</a></>}
      {" · "}<span style={{ color: "var(--ok-fg)" }}>{counts.green} OK</span>, <span style={{ color: "var(--warn-fg)" }}>{counts.amber} to check</span>, <span style={{ color: "var(--alert-fg)" }}>{counts.red} broken</span>
    </p> : <p className="text-sm text-muted">No health check has run yet. Press Check now.</p>}

    <Section title="Services">
      {Object.keys(GLOBAL_LABEL).map((k) => <CheckRow key={k} label={GLOBAL_LABEL[k]} check={health?.global?.[k]} />)}
    </Section>

    <section className="space-y-3">
      <h2 className="cr-sechead" style={{ margin: 0, font: "800 22px/1 var(--display)", textTransform: "uppercase" }}>Channels</h2>
      {ACCOUNT_CHANNELS.map((ch) => {
        const h = health?.channels?.[ch.key];
        const status = worst([h?.youtube, h?.instagram, h?.facebook, h?.secrets]);
        const fb = h?.facebook?.identity;
        const yt = h?.youtube?.identity;
        const ig = h?.instagram?.identity;
        const ytHandle = yt?.handle || ch.youtube;
        const fbLink = fb?.link || (ch.facebook ? facebookUrl(ch.facebook) : "");
        const chNotes = notes[ch.key] ?? {};
        const filled = PLATFORMS.filter((p) => chNotes[p]?.email).length;
        return <article key={ch.key} className="card space-y-2">
          <header className="flex flex-wrap items-baseline gap-3">
            <h3 className="text-lg font-bold">{ch.name}</h3>
            {ch.note && <span className="text-xs text-muted">{ch.note}</span>}
            <span className="flex-1" />
            <Chip status={status} />
          </header>
          <div className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
            <a className="underline" href={youtubeUrl(ytHandle)} target="_blank" rel="noreferrer"><PlatformName platform="youtube" label={`YouTube @${ytHandle}`} /></a>
            <a className="underline" href={instagramUrl(ig?.username || ch.instagram)} target="_blank" rel="noreferrer"><PlatformName platform="instagram" label={`Instagram @${ig?.username || ch.instagram}`} /></a>
            {fbLink ? <a className="underline" href={fbLink} target="_blank" rel="noreferrer"><PlatformName platform="facebook" label={`Facebook: ${fb?.name || ch.name}`} /></a>
              : <span className="text-muted">Facebook Page: unknown</span>}
          </div>
          <div>
            <CheckRow platform="youtube" label="YouTube login" check={h?.youtube} />
            <CheckRow platform="instagram" label="Instagram token" check={h?.instagram} />
            <CheckRow platform="facebook" label="Facebook Page" check={h?.facebook} />
            <CheckRow label="GitHub secrets" check={h?.secrets} />
          </div>
          <details>
            <summary className="cursor-pointer text-sm font-semibold">Login notes <span className="font-normal text-muted">({filled}/3 emails filled)</span></summary>
            <div className="mt-3 space-y-4">
              {PLATFORMS.map((p) => <div key={p} className="space-y-1">
                <b className="text-sm"><PlatformName platform={p} label={p === "youtube" ? "YouTube / Google" : undefined} /></b>
                <AccountNotesForm channel={ch.key} platform={p} initial={chNotes[p] ?? {}} />
              </div>)}
            </div>
          </details>
        </article>;
      })}
    </section>
  </div>;
}
