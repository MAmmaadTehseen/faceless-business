import { feed } from '@/lib/feed';
import { channels, getChannel } from '@/lib/channels';
export const revalidate = 21600;
// Prebuilt per channel and kept for six hours, like the main feed (without this the route runs on every request).
export function generateStaticParams() { return channels.map(c => ({channel:c.key})); }
export async function GET(_: Request, {params}: {params: Promise<{channel:string}>}) { const {channel} = await params; return getChannel(channel) ? feed(channel) : new Response('Not found', {status:404}); }
