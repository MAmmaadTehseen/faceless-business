import { notFound } from 'next/navigation';
import { article } from '@/lib/articles';
import { getChannel } from '@/lib/channels';
import { ogImage } from '@/lib/og';
export const alt = 'Plainsight Media article';
export const size = {width:1200,height:630};
export const contentType = 'image/png';
// 30 days: the image shows only the title and channel, and drawing one costs ~225 ms of CPU.
export const revalidate = 2592000;
// Cached per slug for a day instead of drawn on every request (crawlers fetch share images a lot).
export const dynamic = 'force-static';
export function generateStaticParams() { return []; }
export default async function Image({params}: {params: Promise<{slug:string}>}) {
  // Unknown slugs stop here: one cached lookup, no image is drawn.
  const a = await article((await params).slug); if (!a) notFound();
  const c = getChannel(a.channel); return ogImage(a.title, c?.name, c?.color);
}
