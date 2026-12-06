// ads.txt for Google AdSense. Empty (404) until the owner sets ADSENSE_PUBLISHER_ID (pub-XXXXXXXXXXXXXXXX) on Vercel.
export const dynamic = 'force-static';
export function GET() {
  const id = (process.env.ADSENSE_PUBLISHER_ID || '').trim();
  if (!/^pub-\d{10,20}$/.test(id)) return new Response('Not found', {status: 404});
  return new Response(`google.com, ${id}, DIRECT, f08c47fec0942fa0\n`, {headers: {'content-type': 'text/plain; charset=utf-8'}});
}
