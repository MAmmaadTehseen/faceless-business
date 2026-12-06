# Plainsight Media: AdSense and Search Console checklist (owner)

Status 2026-12-06: the hub is ready to apply, but do not apply yet. No AdSense account exists and no ads run.

## Apply when all of these are true
- [ ] At least 30 published articles with real, original text (the lab Short articles count; each is 800-1,100 words with sources).
- [ ] Search Console shows most articles indexed (Pages report), no manual actions.
- [ ] Steady traffic: roughly 50+ visitors a day for a few weeks (dashboard Analytics > Hub). AdSense does not publish a minimum, but thin, unvisited sites are often rejected as "low value content".
- [ ] `/about`, `/editorial` (how we work), `/contact` and `/privacy` load and are linked in the footer (done).
- [ ] Contact: set Vercel env `HUB_CONTACT_EMAIL` (hub project) to an address you read, then redeploy. The page works without it (channel links only), but reviewers prefer an email.

## Applying (owner only)
1. Sign up at https://adsense.google.com with your Google account, site `hub.ammaad.online`, country Pakistan, payment details yourself.
2. AdSense gives a publisher id `pub-XXXXXXXXXXXXXXXX`. Set Vercel env `ADSENSE_PUBLISHER_ID` to it (hub project) and redeploy: https://hub.ammaad.online/ads.txt then serves `google.com, pub-..., DIRECT, f08c47fec0942fa0` (404 until set).
3. Verification: choose the ads.txt or meta-tag method. If AdSense asks for its script tag, tell an agent: it must be added to `hub/src/app/layout.tsx` only, then the privacy page's "Cookies and advertising" section must be updated to say ads are live, and a consent banner (Google certified CMP, required for EEA/UK visitors) must be turned on in AdSense > Privacy & messaging.
4. Wait for review (days to weeks). Do not click your own ads.

## Instagram bio links (owner, phone)
Daily Short captions on Instagram now end with "Full story: link in bio". Set each Instagram profile's website link to its hub channel page (Edit profile > Links; the Instagram web site cannot edit links, use the phone app): worldinnumbers.daily -> https://hub.ammaad.online/c/worldinnumbers, howitworksdrawn -> /c/howitworksdrawn, hiddenpowersdaily -> /c/hiddenpowers, whereitallbegandaily -> /c/whereitallbegan, islamheritagedaily -> /c/islamheritage, escapevelocity.daily -> /c/escapevelocity, ten.tongues -> /c/tentongues.

## Search Console (sitemap refresh)
- Property: URL prefix `https://hub.ammaad.online` (HTML-tag method uses Vercel env `GOOGLE_SITE_VERIFICATION`, see hub/README.md) or a Domain property via DNS TXT.
- Sitemaps > submit (or re-submit) `https://hub.ammaad.online/sitemap.xml`. It now lists 9 channel pages, about/privacy/contact/editorial and every article; it refreshes every 10 minutes, so one submission is enough. Re-submit only after big changes.
- Per-channel RSS feeds (`/c/<key>/feed.xml`) can also be added as sitemaps.
- URL Inspection > Request indexing for a few new articles per day (Google limits this).
- Bing Webmaster Tools: import from Search Console; new articles are also pinged through IndexNow automatically.

## Checked 2026-12-06 (agent)
- Pages: about, editorial standards, contact, privacy (cookies/advertising, children, your choices), all in footer and sitemap.
- SEO basics: canonical URLs, sitemap, robots.txt (allows all except /api), RSS per channel, Article/Breadcrumb/Video JSON-LD, Open Graph images, meta descriptions on every article.
- Speed: static/ISR pages, local fonts, lazy YouTube facade (iframe loads only on click), channel logos 160 px WebP.
