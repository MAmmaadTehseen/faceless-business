import Link from 'next/link';
import Image from 'next/image';
import { notFound } from 'next/navigation';
import { withArticleImages } from '@/lib/article-image';
import { getChannel } from '@/lib/channels';
import { articles } from '@/lib/articles';
import Articles from '@/components/Articles';

export const PER_PAGE = 12;
/** Page 1 is /c/<channel>; later pages are static paths, never ?page= (a query string makes the page render on every visit). */
export const pageHref = (channel: string, page: number) => page <= 1 ? `/c/${channel}` : `/c/${channel}/page/${page}`;

export default async function ChannelView({channel, page}: {channel: string; page: number}) {
  const c = getChannel(channel); if (!c) notFound();
  const all = await articles(c.key);
  const pages = Math.max(1, Math.ceil(all.length / PER_PAGE));
  if (page > pages) notFound();
  const stories = await withArticleImages(all.slice((page-1)*PER_PAGE,page*PER_PAGE));
  return <div className="channel-page" data-hub="" data-channel={c.key}><section className="channel-header" style={{borderTopColor:c.color}}><div className="channel-ident"><Image className="channel-logo" src={c.logo} alt={`${c.name} logo`} width={72} height={72} priority/><p className="eyebrow channel-label" style={{'--label-accent':c.color} as React.CSSProperties}>A PLAINSIGHT MEDIA CHANNEL</p></div><h1>{c.name}</h1><p>{c.tagline}</p><nav className="socials" aria-label="Channel links"><a href={`https://www.youtube.com/@${c.handle}?sub_confirmation=1`}>Subscribe on YouTube ↗</a>{c.links.filter(l => l.label !== 'YouTube').map(l => <a key={l.label} href={l.url} rel="noopener noreferrer">{l.label} ↗</a>)}<a href={`/c/${c.key}/feed.xml`}>RSS feed ↗</a></nav></section><section aria-label="Stories"><Articles items={stories}/></section>{pages > 1 && <nav className="archive-pagination" aria-label="Archive pages">{page > 1 && <Link rel="prev" href={pageHref(c.key, page-1)}>← Newer stories</Link>}<span>Page {page} of {pages}</span>{page < pages && <Link rel="next" href={pageHref(c.key, page+1)}>Older stories →</Link>}</nav>}</div>;
}
