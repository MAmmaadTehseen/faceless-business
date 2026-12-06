# New channel ideas: wordless cartoon series and AI/tech updates (research, 2026-12-06)

Research only. Nothing was built, created or posted. Sources are listed per section with the date
checked (all 2026-12-06 unless noted). Figures from third-party trackers (vidIQ, Social Blade,
Tubefilter, news sites) are estimates; anything not confirmed on an official page is marked
"unverified".

## Summary and recommendation

| | A: wordless cartoon series | B: AI/tech updates + comment-to-DM |
|---|---|---|
| Verdict | Promising, biggest upside, hardest to build | Good fit, fastest to build, crowded niche |
| Reuses our stack | Partly (Remotion, sfx.py, judge loop); new character rig + animation engine needed | Mostly (lab/explain sources + two fact checks + judge, hub, comment poll) |
| Build effort | ~2-3 weeks to a reliable daily pipeline | ~3-5 days |
| Cost per Short | ~$0.05-0.20 (story on free GLM, one paid vision judge) | ~$0.20-0.35 (like explain Shorts: fact checks + judge) |
| Main risk | "Made for kids" classification + YouTube's repetitive/template rule | Accuracy on fast news, trademark misuse, being slower than human creators |

**Build B first**, then run a small A pilot (one cast, 3-5 test episodes) before committing.
Reasons: B reuses almost everything we have (sourced facts, two-model fact check, judge, hub pages,
10-minute comment poll, Instagram tokens that already carry the messaging scope), it feeds the hub
(AdSense) with real clicks, and tech audiences pay higher ad rates. A has the bigger view ceiling (the
most-viewed channel on YouTube in 2025 is a wordless slapstick Shorts channel), but it needs a new
animation engine and a careful audience decision, and a weak first version would teach the algorithm
the wrong thing. A pilot answers "is it funny enough?" for very little money.

## Owner decisions (2026-12-06)
1. Build both channels at the same time (not B first).
2. Cartoon audience: general audience (family-friendly comedy), YouTube "not made for kids".
3. Cartoon test: two series, **Crab Watch** and **Night Kettle**; keep the one that performs better.
4. Money: Shorts budget $90 -> **$95/month**; Ten Tongues cap 8 -> **5 per day**; cartoon and tech
   channels post **every 2 days** to start (~$5-6/month together). Explain channels unchanged.
5. Tech channel name: **AI Shift Daily** (handle availability still to check).
Still open: the cartoon channel name (after the two-series test).

---

## A. Wordless cartoon series (music + sound effects only)

### A1. What works now
- **KIMPRO** (South Korea, live action, not animated): Mr. Bean-style physical comedy, no dialogue,
  retro cartoon sound effects, bright colours, plain backgrounds; about 2 Shorts a day; #1 channel
  worldwide by 2025 views (~77.5B views in 2025 per PLAYBOARD via Korea Herald; ~1.3B views a week in
  Oct 2025 per Tubefilter; ~100-128M subscribers). Proves the format: no language = global audience.
- **Frame Order** (NL studio): wordless animated skits with dark humour, 700+ videos, ~3B views,
  ~10M subscribers (secondary blog, unverified). Aimed at adults, not kids.
- **Simon's Cat**: wordless 2D cat comedy for adults and families, ~6.4-6.6M subscribers, makes Shorts.
- **Pencilmation**: ~20.5M subscribers, ~12B views, near-wordless pencil-line slapstick.
- **Animanimals** (Julia Ocker): short dialogue-free animal episodes, ~2M subscribers.
- Kids giants (Pinkfong ~85M subs) are song/education channels, not wordless slapstick.
- Patterns: 15-45 s; conflict visible in the first second; one character + one obstacle; 2-3
  escalations, a twist, then a "button" gag; loop-friendly last frame; same cast every episode;
  posting 1-2 per day. (Patterns are our reading of these channels, not measured data.)

### A2. "Made for kids" (YouTube) - the key decision
- Audience is set per video/channel by the creator; YouTube says don't rely on its systems to do it.
  FTC factors: subject matter, visuals, animated characters, child-oriented activities, music, ages of
  people shown, evidence about the real audience. **Animation alone does not make it "for kids"**:
  YouTube's own example of "not made for kids" includes an animated programme that appeals to everyone.
- Made for kids (MFK) means: no comments, no personalised ads (lower revenue), no notification bell,
  no miniplayer/save to playlist/cards/end screens, and the video is recommended next to other kids
  videos. Our comment engine and comment-to-DM would do nothing there.
- Getting it wrong is expensive: Disney paid a $10M FTC penalty (Sept 2025) for kids videos uploaded as
  "not made for kids"; YouTube had warned them about 300+ videos. Google/YouTube paid $170M in 2019.
- YouTube Kids app limits AI-made content to a small set of vetted channels and requires AI disclosure;
  200+ child-safety groups asked Google in 2026 to pull AI videos from kids' recommendations. Do not
  plan on the YouTube Kids app.
- **How to stay "general audience" honestly:** design the humour for teens/adults who also enjoy it
  with kids (Simon's Cat / Frame Order territory): deadpan timing, everyday-adult situations (cooking,
  work, waiting, neighbours, pets, bills), irony; no nursery rhymes, no toys/unboxing, no ABC/counting,
  no "for kids/toddlers" in titles, tags or hashtags, no baby palette. If the owner really wants a
  channel *for children*, it must be marked MFK, and we accept no comments and lower ad revenue. The
  label is an honest content decision, not a growth trick: we must not mark kid-targeted videos as
  general audience.

### A3. Meta (Instagram/Facebook)
- Users must be 13+; there is no kids-content programme or kids monetisation. Meta filters teen feeds
  to roughly a "13+ film" standard. A family-friendly general cartoon is fine; a channel aimed at
  under-13s does not fit these platforms.
- Instagram's "AI-generated profile" label (Aug 2026) and the Dec 2026 rule on unlabelled realistic AI
  content target AI *people* and photo-realistic fakes. A stylised vector cartoon is not realistic,
  so no label is required; we still say "animated" in the bio.
- Facebook payouts: in Pakistan only Stars are open (Content Monetization is invite-only).

### A4. What we can make automatically (and what not)
Automatic with our stack (no paid video AI):
- **Characters as vector rigs in Remotion**: each character is an SVG built from parts (body, eyes,
  pupils, brows, mouth set, arms/legs as bendable paths) with a fixed palette. Code-driven animation =
  identical look every episode (this solves "character consistency", which AI video still struggles
  with). Squash-and-stretch, anticipation, overshoot, smear frames and camera shake are all easing
  functions.
- **Pose/expression library**: ~12 poses (idle, walk, run, jump, fall, push, pull, hold, point, sneak,
  sit, celebrate) x ~10 expressions (happy, angry, shocked, smug, sleepy, scared, determined, sad,
  suspicious, dizzy). Props and 3-4 fixed sets per series.
- **Story from a model**: the model writes a beat sheet in a strict JSON grammar using only library
  verbs (`walk_to`, `jump`, `slip`, `grab`, `throw`, `chase`, `hide`, `react(expression)`,
  `prop_break`, `sfx`, `camera_zoom`), 6-10 beats, 20-40 s. Free GLM drafts; a code validator rejects
  impossible beats; renderer is deterministic.
- **Sound**: `pipeline/sfx.py` already synthesises whooshes/hits; add boing, slide-whistle, pop,
  footsteps, crash from synthesis or CC0 packs (Kenney, OpenGameArt CC0, Freesound with CC0 filter;
  check each file's licence). Music: one synthesised leitmotif per character (xylophone/pizzicato/
  chiptune made in code) so Content ID never claims us. Characters "speak" only in grunts/gibberish
  sounds made by pitch-shifting synthetic blips (no language).
- **Quality gate**: render a 6-frame keyframe sheet -> one vision judge: "Can a viewer understand the
  joke with no words? Is the first second clear? Is it funny?" Score >= threshold or skip the slot
  (same rule as today: nothing unchecked is posted).

Needs paid AI video or a human: fluid, painterly character acting, complex crowd/camera moves, lip
sync. Paid image-to-video tools cost real money per second (estimate: several dollars per Short,
unverified) and keep drifting off-model across episodes. Not recommended for v1.

Remotion licence: free for individuals/companies of up to 3 people, unlimited commercial use (we fit).

### A5. Three original series concepts
All original characters and worlds; none copies an existing show.

**1. "Crab Watch" - a lighthouse crab vs. a thieving gull (best first pick)**
A tiny, very serious hermit crab keeps a seaside snack kiosk under a lighthouse; a fat, shameless
seagull steals from it every day. Crab = careful planner, gull = chaos. Adults like the deadpan
"small business vs. freeloader" energy; kids like the chase.
1. The crab builds a "gull-proof" lid; the gull just takes the whole kiosk.
2. Fake fries as bait; the gull eats the fake ones and is still smug.
3. Crab tries a scarecrow made of shells; the gull moves in and sleeps on it.
4. Rain day: both shelter under one umbrella; truce lasts 4 seconds.
5. A bigger bird steals from the gull; the crab, for once, helps him get it back.

**2. "Shape Street" - simple shapes, real physics**
A square who wants to roll, a circle who can't stop rolling, a triangle who keeps tipping over, on a
street of slopes, ramps and doors. Physics gags, satisfying loops, minimal and clean (cheapest to
animate procedurally; strong "satisfying" appeal for adults).
1. Square tries to roll down a hill; gives up and slides with style.
2. Circle needs to stop at a red light.
3. Triangle tries to fit through a round door.
4. Everyone tries to stack themselves to reach a balloon.
5. Rain fills the street; the shapes discover which of them float.

**3. "Night Kettle" - a grumpy kettle and a sleepy kitchen**
At 3 a.m. an old dented kettle wants silence; a hyper toaster, a dripping tap and a moth keep
waking it. Night palette, small sounds, slow-burn reactions; very relatable to adults ("can't
sleep"), harmless for kids.
1. The tap drips; the kettle's fixes get louder than the drip.
2. The moth loves the kettle's light; the kettle tries to switch it off.
3. The toaster pops every 10 seconds for no reason.
4. A fly lands on the kettle's lid at the exact moment it boils.
5. Morning finally comes; the alarm clock rings and everyone else falls asleep.

### A6. Production design (if built)
- Folder `lab/toon/` on shorts-test, one series per channel config: cast (SVG rigs), sets, palette,
  leitmotifs, verb list, banned beats.
- Per Short: topic seed from an episode bank (dedupe like `used.json`) -> beat sheet (free GLM) ->
  validator -> Remotion render 1080x1920, 20-40 s -> keyframe judge (one paid vision call, ~$0.03-0.10)
  -> one repair round -> publish. Same "skip, never post unchecked" rule.
- Variation to stay clear of YouTube's "generic or repetitive" rule (July 2025, clarified July 2026:
  template-based, near-identical videos with little variation are not monetised, channel-wide): every
  episode a new situation and gag, recurring cast/world only; no reused animation sequences back to
  back; a running list of used gags.
- Titles in emoji-light plain English that work without reading (e.g. "He built a gull-proof lid").
- Cost: ~$0.05-0.20 per Short (estimate). One-off design work: cast rigs and sets in code, about a
  week; owner approves the look before anything posts.

### A7. Risks
- Wrong audience label (legal), or right label (MFK) killing comments/revenue.
- Humour quality: a model-written gag that isn't funny is worse than no post; the judge must be strict.
- Repetitive-content demonetisation if episodes feel templated.
- Stylised vector animation looks "cheap" next to studio work; slapstick timing must carry it.

### A8. What the owner must do
Decide: general-audience comedy (recommended) or a true kids channel (MFK). Pick one concept. Create
the YouTube channel + Instagram + Facebook Page (and set the audience in Studio). Approve the
character look and 3 pilot episodes.

---

## B. AI/tech updates channel + "comment KEYWORD for the link"

### B1. What works now
- Big creators (e.g. Matt Wolfe / Future Tools) post daily Shorts mostly clipped from long videos;
  one of his Shorts got ~3M views / 12K subs but earned ~$400, while a 1.2M-view long video earned
  ~$13.5K (2025 interview, anecdotal). Shorts in this niche are a funnel, not the money.
- Common formats (our observation, not measured): 20-40 s "X just shipped Y: what it does, who it's
  for, how to try it"; "3 tools that..." lists; "stop doing X, use this Claude/ChatGPT feature"; real
  screen recordings; "comment KEYWORD and I'll DM you the link" on Instagram. Speed matters for pure
  news (first hours); evergreen how-to tips keep getting views for weeks.
- Our angle: verified, sourced, fast-enough updates + practical how-tos, each with a hub page holding
  the official links. We won't win the first-hour race against humans; we can win on "correct + useful
  + linked".

### B2. Sources we can monitor automatically and legally
Official, low-frequency polling (respect robots.txt, cache, a few requests per hour):
- OpenAI news RSS `https://openai.com/news/rss.xml` and release notes RSS
  `https://openai.com/products/release-notes/rss.xml` (listed by feed directories; confirm on first
  fetch).
- Anthropic: no official news RSS (anthropic.com/news/rss.xml is 404) -> poll the news page and diff.
  Release notes: `https://platform.claude.com/docs/en/release-notes/overview` (API),
  `https://support.claude.com/en/articles/12138966-release-notes` (apps),
  `https://code.claude.com/docs/en/changelog.md` (Claude Code, generated from GitHub CHANGELOG.md).
- GitHub releases Atom feeds (`https://github.com/<owner>/<repo>/releases.atom`) for major open tools
  (e.g. anthropics/claude-code, openai/codex, google-gemini/gemini-cli), PyPI release RSS.
- Google/DeepMind, Hugging Face, Meta AI blogs (RSS).
- Not: scraping X/Twitter, paywalled news, or copying other creators' videos/screenshots.

### B3. Accuracy for fast news
- Only claim what a **primary source** (the company's own page/changelog) says; every fact stores its
  URL and quote, like lab/explain today. No primary source -> no video.
- Same two-model fact check (GLM flash + Sonnet) and judge; extra rules: no prices, dates, regions or
  "free" claims unless the source states them; say "rolling out" when the source says so; no
  speculation, no "leaked".
- Date-stamp every video and hub page ("as of 6 Dec 2026"); a correction line on the hub page if
  anything changes; delete/replace a wrong Short fast.
- Cost: ~$0.20-0.35 per Short (same shape as explain Shorts). At 1/day that's ~$6-10/month, which would
  come out of the $90 Shorts budget (e.g. from the weakest explain channel) unless the owner raises it.

### B4. Trademarks and brand use
- We may name products factually ("Claude", "ChatGPT") to describe them (nominative use). We may not:
  use their logos (Anthropic: only with prior written approval; OpenAI: only where directly related and
  never implying endorsement), make the channel name/handle contain Claude/ChatGPT/GPT/OpenAI/
  Anthropic (OpenAI forbids GPT/model names in product/company names), show their marks bigger than
  ours, or imply partnership. Add "Independent channel, not affiliated with any AI company" to bios
  and hub pages.
- No fake screenshots or mock UIs presented as real. Use our own motion graphics, quote text from the
  official page with a link, or real screen recordings we capture ourselves of public pages.

### B5. Comment-to-DM: what the official APIs allow
- **Instagram (Instagram API with Instagram Login, which we already use):** a "private reply" is
  `POST graph.instagram.com/<ver>/me/messages` with `recipient: {comment_id}`. Rules: one private
  reply per comment, within 7 days of the comment (Live: only during the broadcast); the DM shows a
  link to the post. If the person replies, a normal 24-hour messaging window opens. Rate limit: 750
  private-reply calls per hour per account (Meta's Messenger rate-limit page); the "200 DMs/hour" often
  quoted online is not in Meta's docs.
- Permissions: `instagram_business_basic` + `instagram_business_manage_comments` +
  `instagram_business_manage_messages`. Our auth URL already asks for all three
  (`docs/setup/channel-setup-brief.md`). **Standard Access is enough for accounts we own/manage; App
  Review + Business Verification are only needed to serve other people's accounts.** So no app review.
- Trigger: our 10-minute `comment_poll` already reads new IG comments, well inside the 7-day window,
  so webhooks are optional.
- **Facebook Pages:** same idea, `POST /<PAGE-ID>/messages` with `recipient: {comment_id}`, one
  message, within 7 days; needs `pages_messaging` on the Page token (our Page tokens likely lack it; the
  owner regenerates the token once).
- Policy: send only what the person asked for (the link), once; no follow-gating, no unrelated promos,
  no bulk DMs to people who didn't comment.
- **ManyChat-style tools:** ManyChat Free = 25 active contacts; Pro = $29/month for 2,500 active
  contacts, then pay per contact (pricing changed 2 Mar 2026; older $15 plans are legacy). Not needed:
  we can do the same with our own code for free.
- YouTube has no DMs: use a pinned comment + description link to the same hub page.

### B6. Hub landing pages
- One page per post: `hub.ammaad.online/go/<keyword-or-slug>` with the 3-line summary, the official
  link(s) (direct, no affiliate tricks), the embedded Short, the date and sources, and 3 related pages.
- The DM text: "Here's the link: https://hub.ammaad.online/go/<slug>?src=ig_dm".
- Track page views and click-outs in the existing `hub_events` table (migration 008), split by `src`
  (ig_dm, fb_dm, yt_desc, bio). These pages also count for AdSense and search.

### B7. Risks
- A wrong fact in AI news spreads fast and hurts trust; strict primary-source rule is mandatory.
- Very crowded niche; automated news may look generic -> repetitive-content risk. Mix news with
  hands-on how-tos and keep a clear voice.
- Trademark complaints if logos/fake UIs slip in.
- Instagram may treat aggressive "comment for link" as engagement bait if the DM doesn't deliver.

### B8. What the owner must do
Pick a channel name (no brand names in it). Create YouTube + Instagram + Facebook Page; add the IG
account as a tester and run the usual token step; regenerate the Facebook Page token with
`pages_messaging`. Approve the budget share (~$6-10/month at 1/day).

---

## Sources (checked 2026-12-06)

YouTube kids/COPPA
- Determining if content is made for kids: https://support.google.com/youtube/answer/9528076
- Made-for-kids FAQ: https://support.google.com/youtube/answer/9684541
- Features unavailable on made-for-kids content: https://support.google.com/youtube/answer/9632097
- Ads on made-for-kids content: https://support.google.com/youtube/answer/9713557
- FTC on Disney settlement (Sept 2025): https://www.ftc.gov/business-guidance/blog/2025/09/protecting-children-watching-youtube-videos-lessons-learned-ftcs-settlement-disney
- Malwarebytes on Disney $10M: https://www.malwarebytes.com/blog/privacy/2026/01/disney-fined-10m-for-mislabeling-kids-youtube-videos-and-violating-privacy-law
- Android Authority, AI kids videos letter: https://www.androidauthority.com/google-warned-ai-videos-for-kids-on-youtube-3654082

YouTube monetisation policy
- Channel monetisation policies (inauthentic/repetitive): https://support.google.com/youtube/answer/1311392
- Tubefilter, July 2026 clarification: https://www.tubefilter.com/2026-07-13/youtube-inauthentic-content-monetization-policy-update/
- TechCrunch, July 2026: https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/

Wordless channels
- KIMPRO 2025 #1: https://en.fnnews.com/news/202601070624147107 ; https://www.thestar.com.my/aseanplus/aseanplus-news/2026/01/21/how-a-south-korean-youtuber-racked-up-100-million-subscribers-without-saying-a-word ; https://www.tubefilter.com/2025/10/06/top-50-most-viewed-youtube-channels-week-of-10-06-2025/
- Frame Order (unverified figures): https://animatornow.kit.com/posts/this-studio-made-700-cartoons-and-gets-paid-for-all-of-them
- Animanimals: https://www.shortoftheweek.com/news/three-animanimals-julia-ocker/
- Simon's Cat: https://socialblade.com/youtube/handle/simonscat
- Pencilmation: https://vidiq.com/youtube-stats/channel/@pencilmation/ ; https://socialblade.com/youtube/handle/pencilmation/achievements
- Pinkfong: https://vidiq.com/youtube-stats/top/500

Meta
- Teen age-appropriate content: https://transparency.meta.com/policies/age-appropriate-content
- Instagram AI-generated profile label: https://creators.instagram.com/blog/ai-generated-profile-label ; https://techcrunch.com/2026/12/02/instagram-cracks-down-on-undisclosed-realistic-ai-generated-content/
- Instagram private replies: https://developers.facebook.com/docs/instagram-platform/private-replies/
- Instagram app review (Standard vs Advanced): https://developers.facebook.com/docs/instagram-platform/app-review
- Messenger/IG rate limits: https://developers.facebook.com/docs/messenger-platform/overview/rate-limiting
- Facebook Page private replies: https://developers.facebook.com/docs/messenger-platform/discovery/private-replies
- Messaging policy: https://developers.facebook.com/docs/messenger-platform/policy/policy-overview
- ManyChat pricing: https://manychat.com/pricing ; change note: https://www.chatbot.com/blog/manychat-pricing/
- Facebook monetisation in Pakistan: https://propakistani.pk/2025/03/17/facebook-quietly-tightens-monetization-policy-in-pakistan/

Tech sources and brands
- OpenAI brand guidelines: https://openai.com/brand/
- Anthropic trademark guidelines: https://www.anthropic.com/legal/trademark-guidelines
- OpenAI feeds: https://community.openai.com/t/openai-website-rss-feed-inquiry/733747 ; https://openai.com/products/release-notes/rss.xml
- Claude release notes: https://platform.claude.com/docs/en/release-notes/overview ; https://support.claude.com/en/articles/12138966-release-notes ; https://code.claude.com/docs/en/changelog.md
- Matt Wolfe Shorts vs long economics (interview): https://player.captivate.fm/episode/ff5b4409-c66a-4d48-82a2-1b6b3572d92e

Production
- Remotion licence: https://www.remotion.dev/docs/license/pricing ; https://www.remotion.dev/docs/license/faq
- CC0 sound: https://opengameart.org/content/cc0-sound-effects ; https://www.gamingonlinux.com/2020/02/working-on-games-and-need-some-interface-sounds-kenney-saves-the-day-again
