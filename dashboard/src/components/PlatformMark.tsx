/** Small brand-coloured platform glyph (YouTube, Instagram, Facebook) to sit beside a platform name.
 * Decorative: the name next to it carries the meaning. Unknown platforms render nothing. */
const BRAND: Record<string, string> = { youtube: "#ff0033", instagram: "#e1306c", facebook: "#1877f2" };

export function PlatformGlyph({ platform, size = 20, color = "currentColor" }: { platform: string; size?: number; color?: string }) {
  if (!(platform in BRAND)) return null;
  return <svg aria-hidden="true" viewBox="0 0 24 24" width={size} height={size} fill={color} style={{ flex: "none" }}>
    {platform === "youtube" ? <>
      <rect x="2" y="5" width="20" height="14" rx="4" />
      <path d="m10 9 6 3-6 3z" fill="#fff" />
    </> : platform === "instagram" ? <>
      <rect x="3" y="3" width="18" height="18" rx="5" fill="none" stroke={color} strokeWidth="2" />
      <circle cx="12" cy="12" r="4" fill="none" stroke={color} strokeWidth="2" />
      <circle cx="17.5" cy="6.5" r="1.2" />
    </> : <>
      <circle cx="12" cy="12" r="10" />
      <path d="M13.2 19.9v-6.1h2.1l.3-2.5h-2.4V9.8c0-.7.2-1.2 1.2-1.2h1.3V6.4c-.2 0-1-.1-1.9-.1-1.9 0-3.1 1.1-3.1 3.2v1.8H8.6v2.5h2.1v6.1z" fill="#fff" />
    </>}
  </svg>;
}

export function PlatformMark({ platform, size = 14 }: { platform: string; size?: number }) {
  return <PlatformGlyph platform={platform} size={size} color={BRAND[platform]} />;
}

/** Name of a platform with its mark, inline. */
export function PlatformName({ platform, label, size = 14 }: { platform: string; label?: string; size?: number }) {
  const text = label ?? ({ youtube: "YouTube", instagram: "Instagram", facebook: "Facebook" } as Record<string, string>)[platform] ?? platform;
  return <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}><PlatformMark platform={platform} size={size} />{text}</span>;
}
