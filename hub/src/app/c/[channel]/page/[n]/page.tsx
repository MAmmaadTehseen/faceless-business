import { notFound, permanentRedirect } from 'next/navigation';
import { pageMetadata } from '@/lib/seo';
import { getChannel } from '@/lib/channels';
import ChannelView from '@/components/ChannelView';
// Archive pages are static paths built on first visit and kept for six hours (ISR), like page 1.
export const revalidate = 21600;
export function generateStaticParams() { return []; }
const pageNumber = (n: string) => /^[1-9]\d{0,3}$/.test(n) ? Number(n) : 0;
export async function generateMetadata({params}: {params: Promise<{channel:string; n:string}>}) {
  const {channel, n} = await params;
  const c = getChannel(channel); const page = pageNumber(n);
  if (!c || page < 2) return {};
  return pageMetadata(`${c.name}: page ${page}`, c.tagline, `/c/${c.key}/page/${page}`);
}
export default async function ChannelArchivePage({params}: {params: Promise<{channel:string; n:string}>}) {
  const {channel, n} = await params;
  const page = pageNumber(n);
  if (!page || !getChannel(channel)) notFound();
  if (page === 1) permanentRedirect(`/c/${channel}`);
  return <ChannelView channel={channel} page={page}/>;
}
