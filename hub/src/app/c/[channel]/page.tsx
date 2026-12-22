import { pageMetadata, absolute } from '@/lib/seo';
import { notFound } from 'next/navigation';
import { channels, getChannel } from '@/lib/channels';
import ChannelView from '@/components/ChannelView';
export const revalidate = 21600;
export function generateStaticParams() { return channels.map(c => ({channel:c.key})); }
export async function generateMetadata({params}: {params: Promise<{channel:string}>}) {
  const c = getChannel((await params).channel); if (!c) notFound();
  const meta = pageMetadata(c.name, c.tagline, `/c/${c.key}`);
  return {...meta, alternates: {...meta.alternates, types: {'application/rss+xml': absolute(`/c/${c.key}/feed.xml`)}}};
}
export default async function Channel({params}: {params: Promise<{channel:string}>}) {
  return <ChannelView channel={(await params).channel} page={1}/>;
}
