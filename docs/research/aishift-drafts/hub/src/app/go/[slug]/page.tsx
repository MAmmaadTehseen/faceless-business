// DRAFT for main (not wired): hub.ammaad.online/go/<slug>, the page the "comment KEYWORD" DM links to.
// Summary, official links, the embedded Short, sources with their quotes, dates, "not affiliated". No logos.
import Link from 'next/link';
import { notFound } from 'next/navigation';
import Video from '@/components/Video';
import { pageMetadata } from '@/lib/seo';
import { goPage, relatedGo } from '@/lib/go';

export const revalidate = 600;
export function generateStaticParams() { return []; }

const day = (d: string | null) => d ? new Date(d + 'T00:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }) : '';

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }) {
  const g = await goPage((await params).slug);
  if (!g) return {};
  return { ...pageMetadata(g.title, g.summary.join(' '), `/go/${g.slug}`), title: { absolute: `${g.title} | AI Shift Daily` } };
}

export default async function GoPageView({ params }: { params: Promise<{ slug: string }> }) {
  const g = await goPage((await params).slug); if (!g) notFound();
  const related = await relatedGo(g.channel, g.slug);
  return (
    <main className="go" data-hub data-slug={`go/${g.slug}`} data-channel={g.channel}>
      {g.correction && <p className="go-correction"><strong>Correction:</strong> {g.correction}</p>}
      <p className="go-date">As of {day(g.as_of)}{g.source_date ? ` · official page dated ${day(g.source_date)}` : ''}</p>
      <h1>{g.title}</h1>
      <ul className="go-summary">{g.summary.map((s, i) => <li key={i}>{s}</li>)}</ul>
      {g.how_to_try && <p><strong>How to try it:</strong> {g.how_to_try}</p>}
      {g.who && <p><strong>Who gets it:</strong> {g.who}</p>}
      <h2>Official links</h2>
      <ul className="go-links">
        {g.official_links.map(l => <li key={l.url}><a href={l.url} rel="noopener" target="_blank">{l.label}</a></li>)}
      </ul>
      {g.youtube_id && /^[\w-]{11}$/.test(g.youtube_id) && <Video id={g.youtube_id} title={g.title} vertical />}
      <h2>Sources</h2>
      <ol className="go-sources">
        {g.sources.map((s, i) => <li key={i}>&ldquo;{s.quote}&rdquo; ({s.publisher}, <a href={s.url} rel="noopener" target="_blank">source</a>)</li>)}
      </ol>
      <p className="go-note">{g.not_affiliated} Product names belong to their owners and are used only to describe them.</p>
      {related.length > 0 && <>
        <h2>More from AI Shift Daily</h2>
        <ul>{related.map(r => <li key={r.slug}><Link href={`/go/${r.slug}`}>{r.title}</Link> <span>({day(r.as_of)})</span></li>)}</ul>
      </>}
    </main>
  );
}
