export const revalidate = 600;
import { pageMetadata } from '@/lib/seo';
import { channels } from '@/lib/channels';
export const metadata = pageMetadata('Contact', 'How to reach Plainsight Media for corrections, questions and privacy requests.', '/contact');
export default function Contact() {
  const email = process.env.HUB_CONTACT_EMAIL;
  return <article className="reading prose"><p className="eyebrow">CONTACT</p><h1>Get in touch.</h1><p>Corrections, questions and privacy requests are welcome. We read every message and reply when we can.</p>{email && <><h2>Email</h2><p><a href={`mailto:${email}`}>{email}</a></p></>}<h2>Message a channel</h2><p>You can also comment on any video or message the channel directly:</p><ul>{channels.map(c => <li key={c.key}><strong>{c.name}</strong>: {c.links.map((l, i) => <span key={l.label}>{i > 0 && ' · '}<a href={l.url} rel="noopener noreferrer">{l.label}</a></span>)}</li>)}</ul><p>Please do not send passwords, payment details or other sensitive information.</p></article>;
}
