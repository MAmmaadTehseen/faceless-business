import 'server-only';
import futurework from '../../../channels/futurework/channel.json';
import tradewinds from '../../../channels/tradewinds/channel.json';
import escapevelocity from '../../../channels/escapevelocity/channel.json';
import tentongues from '../../../channels/tentongues/channel.json';
import worldinnumbers from '../../../channels/worldinnumbers/channel.json';
import howitworksdrawn from '../../../channels/howitworksdrawn/channel.json';
import hiddenpowers from '../../../channels/hiddenpowers/channel.json';
import whereitallbegan from '../../../channels/whereitallbegan/channel.json';
import islamheritage from '../../../channels/islamheritage/channel.json';
import aishift from '../../../channels/aishift/channel.json';

type ChannelConfig = {key: string; name: string; handle: string; tagline: string; instagram_handle?: string;
  facebook_url?: string; youtube_url?: string; style: {accent: number[]}};

// Daily Shorts channels first (current production), then the paused long-video channels.
const configs: ChannelConfig[] = [tentongues, escapevelocity, worldinnumbers, howitworksdrawn, hiddenpowers,
  whereitallbegan, islamheritage, aishift, futurework, tradewinds];
export const channelKeys = configs.map(c => c.key);

export const channels = configs.map(c => ({
  ...c, color: `rgb(${c.style.accent.join(',')})`, logo: `/channels/${c.key}.webp`,
  links: [
    { label: 'YouTube', url: `https://www.youtube.com/@${c.handle}` },
    { label: 'Instagram', url: `https://www.instagram.com/${c.instagram_handle || c.handle}/` },
    { label: 'Facebook', url: process.env[`HUB_FACEBOOK_URL_${c.key.toUpperCase()}`] || c.facebook_url },
  ].filter((link): link is {label: string; url: string} => Boolean(link.url)),
}));
export const getChannel = (key: string) => channels.find(c => c.key === key);
