import { feed } from '@/lib/feed';
export const revalidate = 21600;
export async function GET() { return feed(); }
